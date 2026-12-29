"""Check paired English word hits with local SenseVoice, both in context and in fixed windows."""

from __future__ import annotations

import argparse
from array import array
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
import wave

if not __package__:
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "src")]

from skills.trilingual.scripts import dictate
from tools.voice.blind import read_audio
from tools.voice.local_runtime import disable_telemetry
from trilingual.readings import _INITIALISMS

SIDES = ("before", "after")
WINDOWS = {"isolated": (0, 0), "lead55_tail50": (55, 50), "lead100_tail100": (100, 100)}
PAD_MS = 150
MS = 24  # Samples per millisecond at the input rate.


# Broad text cues only. A cue can refer to another clause, and ASR can paraphrase or drop cues.
NEG_CUE = re.compile(
    r"(?:ません(?:でした)?|じゃな(?:い|かった)|ではな(?:い|かった)|"
    r"な(?:い|く(?:て)?|かった|ければ|かろう)|ずに|せず|できず|禁止|"
    r"無い|無く|無かった|ダメ|駄目|いかん|あかん|"
    r"没(?:有)?|沒(?:有)?|不(?:要|是|能|会|會)?|别|別|勿|未|无|無|甭|莫|非|"
    r"(?<![a-z])(?:not|no|never|none|nobody|nothing|nowhere|neither|nor|cannot|without|"
    r"(?:is|are|was|were|do|does|did|ca|wo|would|should|could|must|have|has|had|ai|need)n['’]?t)"
    r"(?![a-z]))", re.I)


def cues(text):
    return NEG_CUE.findall(unicodedata.normalize("NFKC", text))


def negation_flags(rows):
    """Count only explicitly negative items. These text cues cannot establish meaning."""
    labelled = [row for row in rows if row["negative"] is True]
    result = dict(total=len(labelled))
    for side in SIDES:
        missed = [row["id"] for row in labelled if not cues(row[side]["whole"]["text"])]
        result[side] = dict(present=len(labelled) - len(missed), missing=missed)
    return result


def words(text):
    """Preserve word boundaries and keep a barrier at other scripts."""
    value = unicodedata.normalize("NFKD", text.casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"(?<=[a-z])['’‘ʼ](?=[a-z])", "", value)
    for token in re.findall(r"[a-z0-9]+|[^\W_a-z0-9]+", value):
        yield token if re.fullmatch("[a-z0-9]+", token) else None


def english_key(text):
    parts = tuple(words(text))
    if not parts or None in parts:
        raise ValueError("Expected an English reference with Latin words or numbers.")
    # Allow "pd f" or "u rl" only for known initialisms, never for ordinary words.
    uppercase = re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text))
    return parts, uppercase in _INITIALISMS


def matches(key, text):
    """Match contiguous whole words, allowing extra words outside the target."""
    parts, spelled = key
    tokens = tuple(words(text))
    if not spelled:
        return any(tokens[i:i + len(parts)] == parts for i in range(len(tokens)))
    key = "".join(parts)
    for start in range(len(tokens)):
        found = ""
        for token in tokens[start:]:
            if token is None:
                break
            found += token
            if not key.startswith(found):
                break
            if found == key:
                return True
    return False


def english_index(item):
    before, after = (item[side]["segments"] for side in SIDES)
    if not before or len(before) != len(after):
        raise ValueError("Expected matching nonempty speech plans.")
    index = None
    fields = ("lang", "text", "source_start", "source_end", "phonemes")
    for i, (a, b) in enumerate(zip(before, after)):
        if a["lang"] not in ("zh-CN", "en-US", "ja-JP") or not isinstance(a["text"], str):
            raise ValueError("Expected text with a supported speech language.")
        if any(a.get(k) != b.get(k) for k in fields):
            raise ValueError("The speech plans differ.")
        if a["lang"] == "en-US":
            if index is not None:
                raise ValueError("At most one English span per sentence is supported.")
            index = i
    return index


def decode(engine, samples, key):
    # No input paths reach ffmpeg. Both input and output use the host's PCM byte order.
    fmt = "s16le" if sys.byteorder == "little" else "s16be"
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", fmt, "-ar", "24000", "-ac", "1", "-i", "pipe:0",
         "-ar", "16000", "-f", fmt, "pipe:1"],
        input=samples.tobytes(), capture_output=True, check=True)
    text, hint = dictate.decode(engine, array("h", result.stdout))
    return dict(text=text, language_hint=hint, hit=matches(key, text) if key else None)


def measure(clip, folder, index, key, auto, en):
    samples = read_audio(folder, clip["file"])
    result = dict(whole=decode(auto, samples, key))
    if index is None:
        return result
    segment = clip["segments"][index]
    start, end = segment["start_ms"], segment["end_ms"]
    duration = (len(samples) + MS - 1) // MS
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= duration:
        raise ValueError("English start and end must be millisecond offsets inside the recording.")
    pad = array("h", [0]) * (PAD_MS * MS)
    for mode, (lead, tail) in WINDOWS.items():
        a, b = max(0, start - lead), min(duration, end + tail)
        chunk = pad + samples[a * MS:b * MS] + pad
        result[mode] = dict(start_ms=a, end_ms=b, **decode(en, chunk, key))
    return result


def stats(rows, mode):
    pairs = [(row["before"][mode]["hit"], row["after"][mode]["hit"]) for row in rows]
    changes = [dict(id=row["id"], text=row["text"], change="gained" if b else "lost")
               for row, (a, b) in zip(rows, pairs) if a != b]
    result = dict(total=len(rows), both=sum(a and b for a, b in pairs),
                  gained=sum(not a and b for a, b in pairs), lost=sum(a and not b for a, b in pairs),
                  neither=sum(not a and not b for a, b in pairs), changes=changes)
    for i, side in enumerate(SIDES):
        hits = sum(pair[i] for pair in pairs)
        result[side] = dict(hits=hits, rate=hits / len(rows) if rows else None)
    return result


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def check(manifest, models):
    manifest = manifest.resolve()
    data = manifest.read_bytes()
    items = json.loads(data)["items"]
    if not items or len({item["id"] for item in items}) != len(items):
        raise ValueError("Expected a nonempty set of distinct pairs.")
    disable_telemetry()
    auto, en = (dictate.load_recognizer(models, language=lang) for lang in ("auto", "en"))
    rows = []
    for item in items:
        index = english_index(item)
        text = item["before"]["segments"][index]["text"].strip() if index is not None else None
        key = english_key(text) if text is not None else None
        row = dict(id=item["id"], text=text, negative=item.get("negative"))
        if row["negative"] is not None and type(row["negative"]) is not bool:
            raise ValueError("Expected a Boolean negative label.")
        for side in SIDES:
            row[side] = measure(item[side], manifest.parent, index, key, auto, en)
        rows.append(row)
    eligible = [row for row in rows if row["text"] is not None]
    summary = {mode: stats(eligible, mode) for mode in ("whole", *WINDOWS)}
    method = dict(windows_ms=WINDOWS, pad_ms=PAD_MS, whole_language="auto", window_language="en",
                  sherpa_onnx=version("sherpa-onnx"), manifest_sha256=hashlib.sha256(data).hexdigest(),
                  model_sha256=digest(models / "model.int8.onnx"), tokens_sha256=digest(models / "tokens.txt"),
                  ffmpeg=subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0])
    return dict(method=method, summary=summary, negative_cues=negation_flags(rows), items=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--models", required=True, type=Path, help="Trusted local SenseVoice directory")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.manifest, args.models), ensure_ascii=False, indent=2))
    except (EOFError, KeyError, OSError, TypeError, ValueError, wave.Error, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
