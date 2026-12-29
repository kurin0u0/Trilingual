"""Compare whole and local decodes of a short WAV using an existing SenseVoice installation."""

from __future__ import annotations

import argparse
from array import array
import json
from pathlib import Path
import re
from typing import BinaryIO
import wave

RATE = 16_000
MS = RATE // 1000
FRAME = 20 * MS
PAUSE = 600 * MS
CONTEXT = 200 * MS
PROBE = 4 * RATE
SWITCH_HOP = 1500 * MS
MODEL_ERROR = "SenseVoice failed. Check that model.int8.onnx and tokens.txt are complete and match."


def local_path(value: str | Path) -> Path:
    """Reject explicit URLs and network shares before even testing file existence."""
    name = str(value).replace("\\", "/")
    if name.startswith("//") or re.match(r"^[A-Za-z][A-Za-z0-9+.-]+:", name):
        raise ValueError("Supply local paths for the WAV and model, without URLs or UNC shares.")
    return Path(value)


def check_pcm_format(source: BinaryIO) -> None:
    """wave rounds bit depths up to bytes and incomplete frame counts down."""
    source.seek(12)  # Skip the RIFF header. wave checks the container and codec.
    while len(header := source.read(8)) == 8:
        tag, size = header[:4], int.from_bytes(header[4:], "little")
        if tag == b"data":
            if size % 2:
                raise ValueError("Incomplete 16-bit WAV sample.")
            source.seek(0)
            return
        next_chunk = source.tell() + size + size % 2
        if tag == b"fmt ":
            fmt = source.read(min(size, 20))
            byte_rate = int.from_bytes(fmt[8:12], "little")
            alignment = int.from_bytes(fmt[12:14], "little")
            if alignment != 2 or byte_rate != 2 * RATE:
                raise ValueError("Invalid frame alignment or byte rate for mono 16 kHz PCM16.")
            bits = int.from_bytes(fmt[14:16], "little")
            extended = int.from_bytes(fmt[:2], "little") == 0xFFFE
            if bits != 16 or (extended and int.from_bytes(fmt[18:20], "little") != 16):
                raise ValueError("Expected 16-bit PCM WAV.")
        source.seek(next_chunk)
    raise ValueError("Missing WAV data.")


def read_audio(path: Path, window: tuple[int, int] | None) -> tuple[array, int]:
    if not path.is_file():
        raise ValueError("Supply a local WAV file.")
    with path.open("rb") as source:
        check_pcm_format(source)
        with wave.open(source, "rb") as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, RATE):
                raise ValueError("Expected mono 16 kHz, 16-bit PCM WAV.")
            count = wav.getnframes()
            if not 0 < count <= 30 * RATE:
                raise ValueError("Supply a nonempty clip of at most 30 seconds.")
            raw = wav.readframes(count)
            if len(raw) != 2 * count:
                raise ValueError("Truncated WAV data.")

    start, end = window if window is not None else (0, (count + MS - 1) // MS)
    if not 0 <= start < end <= (count + MS - 1) // MS:
        raise ValueError("Choose a nonempty millisecond range inside the audio.")
    # wave.readframes already returns PCM in native byte order.
    samples = array("h", raw[start * MS * 2 : end * MS * 2])
    return samples, start * MS


def activity_runs(samples: array) -> list[tuple[int, int]]:
    runs = []
    for start in range(0, len(samples), FRAME):
        block = samples[start:start + FRAME]
        if sum(x * x for x in block) < len(block) * 150**2:
            continue
        end = start + len(block)
        if runs and start - runs[-1][1] < PAUSE:
            runs[-1] = (runs[-1][0], end)
        else:
            runs.append((start, end))
    # Keep very short user-selected clips, but avoid decoding isolated clicks as words.
    if len(samples) >= 100 * MS:
        runs = [(a, b) for a, b in runs if b - a > FRAME]
    return runs


def review_ranges(samples: array) -> tuple[str, list[tuple[int, int]]]:
    """Find separated runs of activity, or overlap probes for continuous speech."""
    runs = activity_runs(samples)
    if not runs:
        return "none", []
    if len(runs) > 1:
        return "pauses", [(max(0, a - CONTEXT), min(len(samples), b + CONTEXT)) for a, b in runs]
    if len(samples) <= PROBE:
        return "single", [(0, len(samples))]

    first, last = runs[0]
    windows = []
    for start in range(0, len(samples), PROBE // 2):
        end = min(start + PROBE, len(samples))
        if start < last and end > first:
            windows.append((start, end))
        if end == len(samples):
            break
    return "overlap", windows


def probe_ranges(samples: array) -> list[tuple[int, int]]:
    """Check for switches even inside a long pause-delimited utterance."""
    if len(samples) < SWITCH_HOP:
        return []
    # Fit two overlapping windows to short clips. Round the hop up so a
    # fractional last millisecond doesn't produce a third near-duplicate.
    hop = min(SWITCH_HOP, (len(samples) + 2) // 3)
    # Keep the selection's frame grid. Reframing at a fractional hop can
    # spread a filtered one-frame click across two apparently active frames.
    runs = activity_runs(samples)
    ranges = []
    for start in range(0, len(samples), hop):
        end = min(start + 2 * hop, len(samples))
        if any(min(end, b) - max(start, a) > FRAME for a, b in runs):
            ranges.append((start, end))
        if end == len(samples):
            break
    return ranges


def load_recognizer(directory: Path, *, language: str = "auto"):
    weights = directory / "model.int8.onnx"
    tokens = directory / "tokens.txt"
    if not weights.is_file() or not tokens.is_file():
        raise ValueError("Expected a trusted SenseVoice folder with model.int8.onnx and tokens.txt.")
    try:
        import sherpa_onnx
    except ImportError as exc:
        raise ValueError("Use a Python environment with sherpa-onnx or the host's audio input.") from exc
    try:
        return sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(weights), tokens=str(tokens), language=language, use_itn=False, num_threads=2,
        )
    except (LookupError, RuntimeError, ValueError) as exc:
        raise ValueError(MODEL_ERROR) from exc


def decode(engine, samples: array) -> tuple[str, str | None]:
    # A truncated token table can fail at decode time even if the model loaded.
    try:
        stream = engine.create_stream()
        stream.accept_waveform(RATE, array("f", (sample / 32768 for sample in samples)))
        engine.decode_stream(stream)
        result = stream.result
        hint = result.lang.removeprefix("<|").removesuffix("|>")
        text = result.text.strip()
    except (LookupError, RuntimeError, ValueError) as exc:
        raise ValueError(MODEL_ERROR) from exc
    return text, hint if hint in {"zh", "ja", "en", "ko", "yue"} else None


def automatic_readings(model: Path, samples: array, intervals: list[tuple[int, int]]):
    """Decode matching intervals once, then release the model before any prompted pass."""
    engine = load_recognizer(model)
    return {(a, b): decode(engine, samples[a:b]) for a, b in dict.fromkeys(intervals)}


def transcribe(audio: str | Path, model: str | Path, window: tuple[int, int] | None = None,
               *, probe: str | None = None) -> dict:
    if probe not in (None, "mixed", "ja-grammar"):
        raise ValueError("Expected mixed or ja-grammar for probe.")
    audio, model = local_path(audio), local_path(model)
    samples, offset = read_audio(audio, window)
    strategy, ranges = review_ranges(samples)
    report = dict(status="no_speech", strategy=strategy, whole="", segments=[])
    if probe:
        report["probes"] = []
    if not ranges:
        return report

    whole = (0, len(samples))
    extra = probe_ranges(samples) if probe else []
    results = automatic_readings(model, samples, [whole, *ranges, *extra])

    def candidate(start: int, end: int) -> dict:
        text, lang = results[start, end]
        return dict(start_ms=(offset + start) // MS, end_ms=(offset + end + MS - 1) // MS,
                    language_hint=lang, text=text)

    report["whole"] = results[whole][0]
    report["segments"] = [candidate(start, end) for start, end in ranges]
    if extra:
        report["probes"] = [candidate(start, end) for start, end in extra]
    report["status"] = "ok" if any(text for text, _ in results.values()) else "unrecognized"
    if extra and probe == "ja-grammar":
        # A prompted reading can invent Japanese. Keep it separate from all
        # automatic results, including status.
        japanese = load_recognizer(model, language="ja")
        for point, (start, end) in zip(report["probes"], extra):
            point["ja_candidate"], _ = decode(japanese, samples[start:end])
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", help="local mono 16 kHz PCM16 WAV, at most 30 seconds")
    parser.add_argument("model", help="trusted local folder with model.int8.onnx and tokens.txt")
    parser.add_argument("--window-ms", type=int, nargs=2, metavar=("START", "END"))
    parser.add_argument("--probe", choices=("mixed", "ja-grammar"),
                        help="Recheck short intervals, optionally with a separate Japanese reading")
    args = parser.parse_args()
    try:
        report = transcribe(args.audio, args.model, args.window_ms, probe=args.probe)
    except (wave.Error, EOFError):
        parser.error("Invalid or incomplete PCM WAV.")
    except OSError:
        parser.error("Could not read the local audio or model files.")
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc) or "Unable to decode audio.")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
