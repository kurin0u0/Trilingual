"""Compare whole and local decodes of a short WAV using an existing SenseVoice installation."""

from __future__ import annotations

import argparse
from array import array
import json
from pathlib import Path
import sys
import wave

RATE = 16_000
MS = RATE // 1000
FRAME = 20 * MS
PAUSE = 600 * MS
CONTEXT = 200 * MS
PROBE = 4 * RATE


def read_audio(path: Path, window: tuple[int, int] | None) -> tuple[array, int]:
    if not path.is_file():
        raise ValueError("Supply a local WAV file.")
    with wave.open(str(path), "rb") as wav:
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
    samples = array("h", raw[start * MS * 2 : end * MS * 2])
    if sys.byteorder != "little":
        samples.byteswap()
    return samples, start * MS


def review_ranges(samples: array) -> tuple[str, list[tuple[int, int]]]:
    """Find separated runs of activity, or overlap probes for continuous speech."""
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


def load_recognizer(directory: Path):
    weights = directory / "model.int8.onnx"
    tokens = directory / "tokens.txt"
    if not weights.is_file() or not tokens.is_file():
        raise ValueError("Expected a trusted SenseVoice folder with model.int8.onnx and tokens.txt.")
    try:
        import sherpa_onnx
    except ImportError as exc:
        raise ValueError("Use a Python environment with sherpa-onnx or the host's audio input.") from exc
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(weights), tokens=str(tokens), language="auto", use_itn=False, num_threads=2,
    )


def decode(engine, samples: array) -> tuple[str, str | None]:
    stream = engine.create_stream()
    stream.accept_waveform(RATE, array("f", (sample / 32768 for sample in samples)))
    engine.decode_stream(stream)
    result = stream.result
    hint = result.lang.removeprefix("<|").removesuffix("|>")
    return result.text.strip(), hint if hint in {"zh", "ja", "en", "ko", "yue"} else None


def transcribe(audio: Path, model: Path, window: tuple[int, int] | None = None) -> dict:
    samples, offset = read_audio(audio, window)
    strategy, ranges = review_ranges(samples)
    if not ranges:
        return dict(status="no_speech", strategy="none", whole="", segments=[])

    engine = load_recognizer(model)
    whole, hint = decode(engine, samples)
    segments = []
    for start, end in ranges:
        text, lang = (whole, hint) if strategy == "single" else decode(engine, samples[start:end])
        segments.append(dict(start_ms=(offset + start) // MS, end_ms=(offset + end + MS - 1) // MS,
                             language_hint=lang, text=text))
    status = "ok" if whole or any(s["text"] for s in segments) else "unrecognized"
    return dict(status=status, strategy=strategy, whole=whole, segments=segments)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="local mono 16 kHz PCM16 WAV, at most 30 seconds")
    parser.add_argument("model", type=Path, help="trusted local folder with model.int8.onnx and tokens.txt")
    parser.add_argument("--window-ms", type=int, nargs=2, metavar=("START", "END"))
    args = parser.parse_args()
    try:
        report = transcribe(args.audio, args.model, args.window_ms)
    except (wave.Error, EOFError):
        parser.error("Invalid or incomplete PCM WAV.")
    except OSError:
        parser.error("Could not read the local audio or model files.")
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
