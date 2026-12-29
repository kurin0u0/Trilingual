"""Plan a short utterance or render it locally with one Kokoro v1.0 voice."""

from __future__ import annotations

import argparse
import json
import re
import sys
import wave
from pathlib import Path

LANGS = {"zh-CN": "zh", "en-US": "en", "ja-JP": "ja"}
DEFAULT_VOICE = "zm_yunxi+am_michael+jm_kumo"
# Fold only full-width ASCII letters and digits, leaving Japanese text intact.
WIDTH = {ord(c) + 0xFEE0: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"}
PUNCT = str.maketrans("。、，！？：；「」『』（）", ".,,!?:;“”“”()")
SCRIPTS = {"zh": r"一-鿿", "ja": r"一-鿿々ぁ-ゖァ-ヺー", "en": r"A-Za-z"}
WORDS = re.compile(r"[A-Za-z0-9]+(?:['’.-][A-Za-z0-9]+)*|[一-鿿]+")


def zh_en(text: str) -> list[dict]:
    """Keep Mandarin wording. Route English, including adjacent words, separately."""
    spans = []
    start = 0
    lang = None
    for token in WORDS.finditer(text):
        current = "en-US" if re.search("[A-Za-z]", token[0]) else "zh-CN"
        if lang and current != lang:
            spans.append({"lang": lang, "text": text[start:token.start()]})
            start = token.start()
        lang = current
    if lang:
        spans.append({"lang": lang, "text": text[start:]})
    return spans


def check_text(text: str, bucket: str, index: int) -> None:
    script = SCRIPTS[bucket] + "0-9"
    marks = r'\s.,!?;:…"“”()' + ("'’-" if bucket == "en" else "")
    value = text.translate(WIDTH).translate(PUNCT)
    if not re.search(f"[{script}]", value) or re.search(f"[^{script}{marks}]", value):
        raise ValueError(f"Span {index}: unsupported text for {bucket}. Check language and spelling.")


def plan(source: str, data: str) -> list[dict]:
    if source == "segments":
        spans = json.loads(data)
        if isinstance(spans, dict):
            spans = spans.get("segments")  # MCP result. Never parse the SSML.
    elif source == "zh-en":
        spans = zh_en(data.translate(WIDTH))
    elif source == "trilingual":
        from trilingual import to_tts_segments

        if data.translate(PUNCT).strip(' \t\r\n.,!?;:…"“”()') == "一日":
            raise ValueError("Ambiguous 一日. Use segments with ついたち or いちにち as reading.")
        spans = [s.to_dict() for s in to_tts_segments(data.translate(WIDTH))]
    else:
        raise ValueError("Unknown input format.")
    if not isinstance(spans, list) or not spans:
        raise ValueError("Expected a non-empty array of speech segments.")
    result = []
    for i, span in enumerate(spans, 1):
        if not isinstance(span, dict) or not isinstance(span.get("lang"), str) or span["lang"] not in LANGS:
            raise ValueError(f"Span {i}: expected ja-JP, zh-CN or en-US.")
        lang = span["lang"]
        bucket = LANGS[lang]
        if span.get("bucket", bucket) != bucket:
            raise ValueError(f"Span {i}: bucket conflicts with lang.")
        if span.keys() - {"lang", "bucket", "text", "reading", "pinyin"}:
            raise ValueError(f"Span {i}: unsupported fields.")
        text = span.get("text")
        reading = span.get("reading", text)
        if not isinstance(text, str) or not isinstance(reading, str):
            raise ValueError(f"Span {i}: text and reading must be strings.")
        check_text(text, bucket, i)
        if text != reading:
            check_text(reading, bucket, i)
        entry = {"lang": lang, "bucket": bucket, "text": text}
        if text != reading:
            entry["reading"] = reading
        if "pinyin" in span:
            # An optional pronunciation for one bare Mandarin word, never sent to English.
            py = span["pinyin"]
            if (bucket != "zh" or "reading" in span or not re.fullmatch("[一-鿿]+", text)
                    or not isinstance(py, str) or len(py.split()) != len(text)
                    or not all(re.fullmatch("[a-zü]+[1-5]", p) for p in py.split())):
                raise ValueError(f"Span {i}: supply one numbered syllable per Mandarin character.")
            entry["pinyin"] = py
        result.append(entry)
    return result


def frontends():
    """Use the matching set of phoneme symbols for Kokoro v1.0."""
    from misaki.cutlet import Cutlet
    from misaki.espeak import EspeakFallback
    from misaki.token import MToken
    from misaki.zh import ZHG2P

    ja = Cutlet()
    en = EspeakFallback(british=False)

    def japanese(text):
        # Cutlet can silently drop unknown kanji while reading the rest.
        for word in ja.tagger(text):
            if word.is_unk and re.search("[一-鿿]", word.surface):
                raise ValueError("Unknown Japanese kanji. Supply a kana reading.")
        return ja(text)

    def pinyin(syllables):
        # Match the normalization in Misaki 0.9.4 ZHG2P.legacy_call.
        return "".join(ZHG2P.py2ipa(p) for p in syllables.split()).replace("\u032f", ""), None

    return {"ja": japanese, "zh": ZHG2P(), "pinyin": pinyin, "en": lambda s: en(MToken(s, "", ""))}


def phonemize(spans: list[dict], engines: dict, vocab: dict) -> list[dict]:
    parts = []
    for i, span in enumerate(spans, 1):
        raw = span.get("reading", span["text"]).translate(WIDTH).translate(PUNCT)
        text = " ".join(raw.replace("’", "'").split())
        try:
            if "pinyin" in span:
                symbols, _ = engines["pinyin"](span["pinyin"])
            else:
                symbols, _ = engines[span["bucket"]](text)
        except Exception as error:
            raise ValueError(f"Span {i}: cannot determine pronunciation. Check the reading.") from error
        symbols = " ".join((symbols or "").split())
        if not any(c.isalpha() for c in symbols) or any(c not in vocab for c in symbols):
            raise ValueError(f"Span {i}: empty or unsupported phonemes. Check the reading.")
        parts.append({**span, "phonemes": symbols})
    return parts


def render(parts: list[dict], model, voice: str, speed: float):
    """One context, one voice. Fail if any phoneme or timed span goes missing."""
    import numpy as np

    sequence = " ".join(s["phonemes"] for s in parts)
    if len(sequence) > 510:
        raise ValueError("Exceeds 510 Kokoro symbols. Split at a sentence boundary.")
    names = voice.split("+")
    if len(names) > 3 or any(n not in model.voices for n in names):
        raise ValueError("Choose one to three installed Kokoro voices, separated by +.")
    # Mix style vectors once for the entire utterance. Never switch speaker at a language boundary.
    style = np.mean([model.get_voice_style(n) for n in names], axis=0)
    audio, rate, times = model.create_timed(sequence, voice=style, speed=speed, is_phonemes=True)
    if "".join(t.phoneme for t in times) != sequence:
        raise ValueError("Incomplete timing data. Check the Kokoro version and vocabulary.")
    if audio.ndim != 1 or not np.isfinite(audio).all() or rate != 24000:
        raise ValueError("Expected finite mono audio at 24 kHz.")
    offset = 0
    timed = []
    for i, part in enumerate(parts, 1):
        stop = offset + len(part["phonemes"])
        start, end = times[offset].start, times[stop - 1].end
        if not 0 <= start < end <= len(audio) / rate + 1e-6:
            raise ValueError(f"Span {i}: invalid time range.")
        samples = audio[round(start * rate):round(end * rate)]
        if not len(samples) or np.max(np.abs(samples)) < 0.001:
            raise ValueError(f"Span {i}: silent output.")
        timed.append({**part, "start_ms": round(start * 1000), "end_ms": round(end * 1000)})
        offset = stop + 1  # one separator between the inputs
    pcm = np.rint(np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    return timed, pcm


def load_model(folder: Path):
    model_path, voices = folder / "kokoro-v1.0.onnx", folder / "voices-v1.0.bin"
    if not model_path.is_file() or not voices.is_file():
        raise ValueError("Expected kokoro-v1.0.onnx and voices-v1.0.bin in --models.")
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    try:
        session = ort.InferenceSession(str(model_path), sess_options=options, providers=["CPUExecutionProvider"])
        return Kokoro.from_session(session, str(voices))
    except Exception as error:
        raise ValueError("Check the local Kokoro files and runtime versions.") from error


def save_wav(path: Path, pcm: bytes) -> None:
    with path.open("xb") as file, wave.open(file, "wb") as output:
        output.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        output.writeframes(pcm)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("trilingual", "zh-en", "segments"), required=True)
    parser.add_argument("--models", type=Path, help="Trusted local Kokoro v1.0 directory")
    parser.add_argument("--output", type=Path, help="New WAV path. Omit for a dependency-free plan.")
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="One voice or up to three joined with +")
    parser.add_argument("--speed", type=float, default=0.95)
    args = parser.parse_args()
    try:
        data = sys.stdin.buffer.read(16385)
        if len(data) > 16384:
            parser.error("Short utterances only. Split input before 16 KiB.")
        spans = plan(args.source, data.decode("utf-8").strip())
        result = {"segments": spans}
        if args.output:
            if not args.models or not 0.5 <= args.speed <= 2:
                parser.error("Rendering requires --models and a speed between 0.5 and 2.")
            if args.output.exists():
                parser.error("Output exists. Choose a new WAV path.")
            model = load_model(args.models)
            parts = phonemize(spans, frontends(), model.tokenizer.vocab)
            timed, pcm = render(parts, model, args.voice, args.speed)
            save_wav(args.output, pcm)
            result = {"voice": args.voice, "speed": args.speed, "sample_rate": 24000, "segments": timed}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ImportError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
