"""Check paired affirmative/negative sentences with two local recognition backends."""

import argparse
from array import array
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

if __package__:
    from . import check_english as en
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_english as en

SIDES = ("before", "after")
MODES = ("auto", "forced", "local")


def normalize(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def verdict(text, target, opposite):
    """Compare full cues, never infer a negative from an unrelated single character."""
    target, opposite = normalize(target), normalize(opposite)
    if not target or not opposite or target == opposite:
        raise ValueError("Two distinct nonempty polarity cues are required.")
    pattern = "|".join(re.escape(s) for s in sorted([target, opposite], key=len, reverse=True))
    found = set(re.findall(pattern, normalize(text)))
    if len(found) == 2:
        return "conflict"
    if not found:
        return "unknown"
    return "target" if target in found else "opposite"


def validate(items):
    if not items or len(items) % 2 or len({row["id"] for row in items}) != len(items):
        raise ValueError("Expected distinct, complete contrast pairs.")
    for a, b in zip(items[::2], items[1::2]):
        if (a["category"] not in ("zh", "ja") or a["category"] != b["category"]
                or a["focus"] != b["focus"] or a["negative"] == b["negative"]
                or (a["cue"], a["opposite"]) != (b["opposite"], b["cue"])):
            raise ValueError("Expected adjacent opposite readings of one contrast.")
        for row in (a, b):
            i, k = en.english_index(row), row["cue_index"]
            parts = row["before"]["segments"]
            if (type(row["negative"]) is not bool or i is None or type(k) is not int
                    or not 0 <= k < len(parts) or parts[k]["lang"][:2] != row["category"]
                    or not en.matches(en.english_key(row["focus"]), parts[i]["text"])
                    or verdict(parts[k]["text"], row["cue"], row["opposite"]) != "target"):
                raise ValueError("References must correspond to the planned English and polarity spans.")
            for side in SIDES:
                if row[side]["segments"] != parts:
                    raise ValueError("Tone comparison requires identical plans and offsets.")


def cut(samples, span):
    a, b = span["start_ms"], span["end_ms"]
    if type(a) is not int or type(b) is not int or not 0 <= a < b <= (len(samples) + 23) // 24:
        raise ValueError("Invalid target interval.")
    pad = array("h", [0]) * (en.PAD_MS * en.MS)
    return pad + samples[a*en.MS:b*en.MS] + pad


class Whisper:
    """Set options on a new stream. Never pass a transcript as context."""

    def __init__(self, engine, language):
        self.engine = engine
        self.language = language

    def create_stream(self):
        stream = self.engine.create_stream()
        stream.set_option("max_tokens_per_second", "20")
        if self.language != "auto":
            stream.set_option("language", self.language)
        return stream

    def decode_stream(self, stream):
        self.engine.decode_stream(stream)


def engines(kind, models):
    en.disable_telemetry()
    import sherpa_onnx as sherpa

    langs = ("auto", "en", "zh", "ja")
    if kind == "whisper":
        files = {"encoder": "base-encoder.onnx", "decoder": "base-decoder.onnx", "tokens": "base-tokens.txt"}
        engine = sherpa.OfflineRecognizer.from_whisper(
            **{k: str(models / v) for k, v in files.items()}, language="", task="transcribe", num_threads=1)
        return {lang: Whisper(engine, lang) for lang in langs}, files.values()
    files = ["model.int8.onnx", "tokens.txt"]
    return {lang: en.dictate.load_recognizer(models, language=lang) for lang in langs}, files


def analyze(row, clip, samples, pool):
    results = {}
    whole = en.decode(pool["auto"], samples, None)["text"]
    for field, index, lang in (("english", en.english_index(row), "en"),
                               ("polarity", row["cue_index"], row["category"])):
        local = cut(samples, clip["segments"][index])
        group = {}
        for mode, text in (("auto", whole),
                           ("forced", en.decode(pool[lang], samples, None)["text"]),
                           ("local", en.decode(pool[lang], local, None)["text"])):
            score = (en.matches(en.english_key(row["focus"]), text) if field == "english"
                     else verdict(text, row["cue"], row["opposite"]))
            group[mode] = dict(text=text, score=score)
        results[field] = group
    return results


def summarize(rows):
    result = {}
    for side in SIDES:
        by_mode = {}
        for mode in MODES:
            english = [r[side]["english"][mode]["score"] for r in rows]
            cues = [r[side]["polarity"][mode]["score"] for r in rows]
            both = sum(a == b == "target" for a, b in zip(cues[::2], cues[1::2]))
            by_mode[mode] = dict(english=sum(english), polarity=Counter(cues), pairs=both)
        result[side] = by_mode
    return result


def check(manifest, models, kind):
    manifest = manifest.resolve()
    items = json.loads(manifest.read_bytes())["items"]
    validate(items)
    pool, files = engines(kind, models)
    method = dict(backend=kind, sherpa_onnx=version("sherpa-onnx"), manifest_sha256=en.digest(manifest),
                  models={name: en.digest(models / name) for name in files}, pad_ms=en.PAD_MS,
                  ffmpeg=subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0])
    if kind == "whisper":
        method["max_tokens_per_second"] = 20
    rows = []
    for item in items:
        row = {k: item[k] for k in ("id", "focus", "negative", "category", "cue", "opposite")}
        for side in SIDES:
            clip = item[side]
            samples = en.read_audio(manifest.parent, clip["file"])
            row[side] = analyze(item, clip, samples, pool)
            row[side]["wav_sha256"] = en.digest(manifest.parent / clip["file"])
        rows.append(row)
        print(row["id"], file=sys.stderr, flush=True)
    return dict(method=method, sentences=len(rows), summary=summarize(rows), items=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--models", type=Path, required=True, help="Trusted local recognizer directory")
    parser.add_argument("--backend", choices=("sensevoice", "whisper"), required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.manifest, args.models, args.backend), ensure_ascii=False, indent=2))
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.error(str(error))
