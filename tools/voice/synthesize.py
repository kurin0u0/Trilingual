"""Plan a short utterance or render it locally with one Kokoro v1.0 voice."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import wave
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    import prosody as phrasing
    from timbre import align
    from local_runtime import disable_telemetry
    from speech_edges import compact_recording
else:
    from . import prosody as phrasing
    from .timbre import align
    from .local_runtime import disable_telemetry
    from .speech_edges import compact_recording

from trilingual import ConvertOptions, Lexicon, to_reading_plan, to_tts_segments
from trilingual.readings import WIDTH, apply_readings

LANGS = {"zh-CN": "zh", "en-US": "en", "ja-JP": "ja"}
DEFAULT_VOICE = "zm_yunxi+am_michael+jm_kumo"
BALANCED_WEIGHTS = (1, 2, 1)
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


def check_terms(terms, text: str, bucket: str, index: int) -> None:
    if bucket != "zh" or not isinstance(terms, list) or not terms:
        raise ValueError(f"Span {index}: expected Mandarin word readings.")
    end = 0
    for term in terms:
        if not isinstance(term, dict) or term.keys() != {"start", "text", "pinyin"}:
            raise ValueError(f"Span {index}: invalid term.")
        start, word, marked = term["start"], term["text"], term["pinyin"]
        if (type(start) is not int or start < end or not isinstance(word, str)
                or not re.fullmatch("[一-鿿]+", word) or not text.startswith(word, start)
                or not isinstance(marked, str) or not marked.strip()
                or not re.fullmatch(r"[a-züāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜńňǹḿ'’\s]+", unicodedata.normalize("NFC", marked.lower()))):
            raise ValueError(f"Span {index}: invalid or misaligned Mandarin term.")
        end = start + len(word)


def plan(source: str, data: str, *, baseline: bool = False, options: ConvertOptions | None = None,
         lexicon: Lexicon | None = None) -> list[dict]:
    if source == "auto":
        source = "trilingual" if re.search("[ぁ-ゖァ-ヺ]", data) else "zh-en"
    if source == "segments":
        spans = json.loads(data)
        if isinstance(spans, dict):
            spans = spans.get("segments")  # MCP result. Never parse the SSML.
    elif source == "zh-en":
        spans = zh_en(data.translate(WIDTH))
        pos = 0
        for span in spans:
            end = pos + len(span["text"])
            span.update(surface=data[pos:end], source_start=pos, source_end=end)
            pos = end
    elif source == "trilingual":
        if baseline:
            spans = [s.to_dict() for s in to_tts_segments(data.translate(WIDTH), options, lexicon)]
        else:
            spans = to_reading_plan(data, options, lexicon)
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
        location = {"surface", "source_start", "source_end"}
        if span.keys() - location - {"lang", "bucket", "text", "reading", "pinyin", "terms", "warning"}:
            raise ValueError(f"Span {i}: unsupported fields.")
        if location.intersection(span):
            start, end, surface = span.get("source_start"), span.get("source_end"), span.get("surface")
            if (type(start) is not int or type(end) is not int or not isinstance(surface, str)
                    or start < 0 or end - start != len(surface)):
                raise ValueError(f"Span {i}: invalid source position.")
        if "warning" in span and not isinstance(span["warning"], str):
            raise ValueError(f"Span {i}: invalid warning.")
        text = span.get("text")
        reading = span.get("reading", text)
        if not isinstance(text, str) or not isinstance(reading, str):
            raise ValueError(f"Span {i}: text and reading must be strings.")
        check_text(text, bucket, i)
        if text != reading:
            check_text(reading, bucket, i)
        entry = {**span, "bucket": bucket}
        if "terms" in span:
            check_terms(span["terms"], text, bucket, i)
            if "reading" in span or "pinyin" in span:
                del entry["terms"]  # An explicit correction overrides automatic hints.
        if "pinyin" in span:
            # An optional pronunciation for one bare Mandarin word, never sent to English.
            py = span["pinyin"]
            if (bucket != "zh" or "reading" in span or not re.fullmatch("[一-鿿]+", text)
                    or not isinstance(py, str) or len(py.split()) != len(text)
                    or not all(re.fullmatch("[a-zü]+[1-5]", p) for p in py.split())):
                raise ValueError(f"Span {i}: supply one numbered syllable per Mandarin character.")
            entry["pinyin"] = py
        result.append(entry)
    return result if baseline or source == "trilingual" else apply_readings(result)


def numbered_pinyin(text: str, marked: str) -> str:
    """Find syllable boundaries with per-character candidates. Preserve lexicon tones."""
    from pypinyin import Style, pinyin
    from pypinyin.contrib.tone_convert import to_normal, to_tone3

    raw = re.sub(r"[\s'’]+", "", unicodedata.normalize("NFC", marked.lower()))
    # Only a unique full alignment is safe. None denotes more than one path.
    paths = {0: ()}
    for char in text:
        candidates = set(pinyin(char, style=Style.NORMAL, heteronym=True, v_to_u=True)[0])
        next_paths = {}
        for start, path in paths.items():
            for length in {len(c) for c in candidates}:
                end = start + length
                piece = raw[start:end]
                if end > len(raw) or to_normal(piece, v_to_u=True) not in candidates:
                    continue
                syllable = to_tone3(piece, neutral_tone_with_five=True, v_to_u=True)
                next_paths[end] = None if end in next_paths or path is None else (*path, syllable)
        paths = next_paths
    answer = paths.get(len(raw))
    if not answer:
        raise ValueError(f"Cannot align lexicon pinyin for {text!r}.")
    return " ".join(answer)


def frontends():
    """Use the matching set of phoneme symbols for Kokoro v1.0."""
    disable_telemetry()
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


def _mandarin(text, terms, engines):
    pieces = []
    pos = 0
    for term in terms:
        start = term["start"]
        gap = " ".join(text[pos:start].split())
        if gap:
            pieces.append(engines["zh"](gap)[0])
        syllables = numbered_pinyin(term["text"], term["pinyin"])
        pieces.append(engines["pinyin"](syllables)[0])
        pos = start + len(term["text"])
    tail = " ".join(text[pos:].split())
    if tail:
        pieces.append(engines["zh"](tail)[0])
    if not all(pieces):
        raise ValueError("Missing Mandarin phonemes.")
    return re.sub(r"\s+([.,?!:;])", r"\1", " ".join(pieces))


def phonemize(spans: list[dict], engines: dict, vocab: dict) -> list[dict]:
    parts = []
    for i, span in enumerate(spans, 1):
        raw = span.get("reading", span["text"]).translate(WIDTH).translate(PUNCT)
        text = " ".join(raw.replace("’", "'").split())
        try:
            if "pinyin" in span:
                symbols, _ = engines["pinyin"](span["pinyin"])
            elif "terms" in span:
                symbols = _mandarin(raw, span["terms"], engines)
            else:
                symbols, _ = engines[span["bucket"]](text)
        except Exception as error:
            raise ValueError(f"Span {i}: cannot determine pronunciation. Check the reading.") from error
        symbols = " ".join((symbols or "").split())
        if not any(c.isalpha() for c in symbols) or any(c not in vocab for c in symbols):
            raise ValueError(f"Span {i}: empty or unsupported phonemes. Check the reading.")
        parts.append({**span, "phonemes": symbols})
    return parts


def render(parts: list[dict], model, voice: str, speed: float, *, prosody: bool = False,
           balanced: bool = False):
    """One context, one voice. Fail if any phoneme or timed span goes missing."""
    import numpy as np

    sequence = " ".join(s["phonemes"] for s in parts)
    if len(sequence) > 510:
        raise ValueError("Exceeds 510 Kokoro symbols. Split at a sentence boundary.")
    names = voice.split("+")
    if len(names) > 3 or any(n not in model.voices for n in names):
        raise ValueError("Choose one to three installed Kokoro voices, separated by +.")
    # Mix style vectors once for the entire utterance. Never switch speaker at a language boundary.
    tables = [model.get_voice_style(n) for n in names]
    style = np.mean(tables, axis=0)
    clarity = getattr(model, "clarity", False)
    if balanced and not clarity:
        raise ValueError("Balanced mode requires the clarity model.")
    if clarity and (not prosody or voice != DEFAULT_VOICE):
        raise ValueError("Clarity requires prosody and the default speaker blend.")
    if prosody:
        reference = tables[1] if clarity else None
        if balanced:
            reference = np.average(tables, axis=0, weights=BALANCED_WEIGHTS).astype(style.dtype)
        audio, rate, times = phrasing.create_timed(model, parts, sequence, style, speed,
                                                  reference=reference, balanced=balanced)
    else:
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


def load_model(folder: Path, *, prosody: bool = False, clarity: bool = False):
    if clarity and not prosody:
        raise ValueError("Clarity requires prosody.")
    model_path, voices = folder / "kokoro-v1.0.onnx", folder / "voices-v1.0.bin"
    if not model_path.is_file() or not voices.is_file():
        raise ValueError("Expected kokoro-v1.0.onnx and voices-v1.0.bin in --models.")
    disable_telemetry()
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    if prosody:
        graph, predictor = phrasing.session_bytes(model_path, clarity=clarity)
    else:
        graph = str(model_path)
    try:
        session = ort.InferenceSession(graph, sess_options=options, providers=["CPUExecutionProvider"])
        model = Kokoro.from_session(session, str(voices))
        if prosody:
            model.clarity = clarity
            model.pitch_predictor = ort.InferenceSession(predictor, sess_options=options,
                                                        providers=["CPUExecutionProvider"])
        return model
    except Exception as error:
        raise ValueError("Check the local Kokoro files and runtime versions.") from error


def save_wav(path: Path, pcm: bytes) -> None:
    with path.open("xb") as file, wave.open(file, "wb") as output:
        output.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        output.writeframes(pcm)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("auto", "trilingual", "zh-en", "segments"), default="auto",
                        help="auto uses Trilingual for kana, otherwise Mandarin/English")
    parser.add_argument("--baseline", action="store_true", help="Skip automatic speech readings for comparison")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--clarity", action="store_true", help="Prosody plus English timing and a fixed 1:4:1 blend")
    controls.add_argument("--timbre", action="store_true", help="Clarity plus time-preserving tone and level alignment")
    controls.add_argument("--compact", action="store_true", help="Clarity with only excess quiet edges removed")
    controls.add_argument("--balanced", action="store_true", help="Test a shared speaker blend and shorter quiet edges")
    controls.add_argument("--prosody", action="store_true", help="Experimental speaker, pitch and timing controls")
    parser.add_argument("--mixed", choices=("split", "keep-ja", "literal-on"), default="split")
    parser.add_argument("--false-friends", choices=("literal", "semantic"), default="literal")
    parser.add_argument("--wasei", choices=("natural", "literal"), default="natural")
    parser.add_argument("--lexicon", help="Custom Trilingual lexicon overrides")
    parser.add_argument("--models", type=Path, help="Trusted local Kokoro v1.0 directory")
    parser.add_argument("--output", type=Path, help="New WAV path. Omit for a dependency-free plan.")
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="One voice or up to three joined with +")
    parser.add_argument("--speed", type=float, default=0.95)
    args = parser.parse_args()
    clarity = args.clarity or args.balanced or args.compact or args.timbre
    if clarity and (args.baseline or not args.output or args.voice != DEFAULT_VOICE):
        flag = next(f"--{key}" for key in ("balanced", "compact", "timbre", "clarity") if getattr(args, key))
        parser.error(f"{flag} requires --output and the default voice, and excludes --baseline.")
    if args.prosody and (args.baseline or not args.output):
        parser.error("--prosody requires --output and cannot be combined with --baseline.")
    try:
        data = sys.stdin.buffer.read(16385)
        if len(data) > 16384:
            parser.error("Short utterances only. Split input before 16 KiB.")
        options = ConvertOptions(mixed=args.mixed, false_friends=args.false_friends, wasei=args.wasei)
        lexicon = Lexicon.load(override_path=args.lexicon) if args.lexicon else None
        spans = plan(args.source, data.decode("utf-8"), baseline=args.baseline,
                     options=options, lexicon=lexicon)
        result = {"segments": spans}
        if args.output:
            if not args.models or not 0.5 <= args.speed <= 2:
                parser.error("Rendering requires --models and a speed between 0.5 and 2.")
            if args.output.exists():
                parser.error("Output exists. Choose a new WAV path.")
            prosody = args.prosody or clarity
            model = load_model(args.models, prosody=prosody, clarity=clarity)
            parts = phonemize(spans, frontends(), model.tokenizer.vocab)
            timed, pcm = render(parts, model, args.voice, args.speed, prosody=prosody, balanced=args.balanced)
            if args.compact:
                timed, pcm = compact_recording(timed, pcm)
            if args.timbre:
                pcm = align(timed, pcm)
            save_wav(args.output, pcm)
            result = {"voice": args.voice, "speed": args.speed, "sample_rate": 24000, "segments": timed}
            if prosody:
                result["prosody"] = True
            if args.balanced:
                result.update(balanced=True, speaker_weights=BALANCED_WEIGHTS)
            elif clarity:
                result.update(clarity=True, speaker_weights=[1, 4, 1])
                if args.compact:
                    result["compact"] = True
                if args.timbre:
                    result["timbre"] = True
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ImportError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
