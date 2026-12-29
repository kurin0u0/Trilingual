"""Optional controls for one specific Kokoro export. Nothing is written to the model."""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
import re

if __package__:
    from .speech_edges import guarded_bounds
else:
    from speech_edges import guarded_bounds

_MODEL_SHA256 = "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a"
_MARKS = tuple(".,!?;:…。！？、，；：．")
_FRAMING = """ \t\n\r　"'“”‘’「」『』（）()"""
_PARTICLE = re.compile(r"^\s*(?:は|が|の|に|で|と|も|を|へ|から|まで|です|だっ|し[またて])")


@dataclass(frozen=True)
class Boundary:
    # Index of the language separator, including the model's leading pad.
    index: int
    kind: str


def boundaries(parts: list[dict]) -> list[Boundary]:
    result = []
    index = 0
    for left, right in zip(parts, parts[1:]):
        index += len(left["phonemes"]) + 1
        # External segment arrays can put the comma on either side of a
        # switch. Keep it even when a frontend drops it from the phonemes.
        if any(left.get(k, "").rstrip(_FRAMING).endswith(_MARKS)
               or right.get(k, "").lstrip(_FRAMING).startswith(_MARKS)
               for k in ("text", "reading", "phonemes")):
            kind = "punctuation"
        elif left["bucket"] == right["bucket"]:
            kind = "same"
        elif right["bucket"] == "ja" and _PARTICLE.match(right["text"]):
            kind = "attached"
        else:
            kind = "switch"
        result.append(Boundary(index, kind))
    return result


def session_bytes(path: Path, *, clarity: bool = False) -> tuple[bytes, bytes]:
    """Expose the pre-decoder pitch and limit only requested token durations."""
    import onnx
    from onnx import TensorProto, helper

    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != _MODEL_SHA256:
        raise ValueError("Unsupported prosody graph. Check the Kokoro v1.0 ONNX file hash.")
    model = onnx.load_model_from_string(data)
    del data
    graph = model.graph
    # The pinned export squeezes pitch to [1, frames] before both decoder
    # branches consume it. A gain of one retains the original contour.
    # Apply the floor before the cap. Keep the phase 3 graph intact when disabled.
    controls = [("duration", "uncapped_duration", "Min", "duration_cap", TensorProto.INT64)]
    if clarity:
        controls.append(("uncapped_duration", "raw_duration", "Max", "duration_floor", TensorProto.INT64))
    for target, raw, op, arg, dtype in (
        *controls,
        ("/If_output_0", "predicted_pitch", "Mul", "pitch_gain", TensorProto.FLOAT),
    ):
        pos = next(i for i, n in enumerate(graph.node) if target in n.output)
        node = graph.node[pos]
        node.output[list(node.output).index(target)] = raw
        graph.input.append(helper.make_tensor_value_info(arg, dtype, [None]))
        graph.node.insert(pos + 1, helper.make_node(op, [raw, arg], [target]))
    decoder = model.SerializeToString()
    # Stop the first graph at the pitch prediction. Some ORT builds execute
    # the whole decoder even when fetching only an intermediate output.
    del graph.node[pos + 1:]
    del graph.input[-1]  # pitch_gain
    del graph.output[0]  # waveform
    graph.output.append(helper.make_tensor_value_info("predicted_pitch", TensorProto.FLOAT, [1, None]))
    keep = {name for node in graph.node for name in node.input}
    for i in reversed(range(len(graph.initializer))):
        if graph.initializer[i].name not in keep:
            del graph.initializer[i]
    return decoder, model.SerializeToString()


def anchored_style(style, length: int):
    """Use a shared speaker reference, retaining the length-dependent prosody."""
    import numpy as np

    if style.shape != (510, 1, 256) or not np.isfinite(style).all():
        raise ValueError("Expected a finite Kokoro v1.0 style table.")
    row = style[length - 1].copy()
    row[:, :128] = style[39:80, :, :128].mean(axis=0)
    return row


def duration_caps(length: int, joins: list[Boundary], speed: float):
    import numpy as np

    caps = np.full(length + 2, np.iinfo(np.int64).max, dtype=np.int64)
    for boundary in joins:
        if boundary.kind in ("attached", "switch"):
            # Only the inter-language space has a cap. One frame is 25 ms.
            frames = 1 if boundary.kind == "attached" else 2
            caps[boundary.index] = max(1, round(frames * 0.95 / speed))
    return caps


def english_floor(parts: list[dict], duration, speed: float, *, balanced: bool = False):
    """Give the onset, stressed vowel and release of each English word room to sound."""
    import numpy as np

    expected = sum(len(p["phonemes"]) + 1 for p in parts) + 1
    if duration.shape != (expected,) or (duration < 1).any() or not 0.5 <= speed <= 2:
        raise ValueError("Invalid English duration grid or speed.")
    floor = np.ones_like(duration)
    base = 1
    for part in parts:
        phones = part["phonemes"]
        if part["bucket"] == "en":
            for word in re.finditer(r"[^\s.,?!:;\"“”()]+", phones):
                ids = [i for i in range(*word.span())
                       if phones[i].isalpha() and phones[i] not in "ˈˌː"]
                if not ids:
                    continue
                targets = {ids[0]: 3, ids[-1]: 3}
                for i in ids:
                    if i > word.start() and phones[i - 1] == "ˈ":
                        targets[i] = 4
                remaining = max(1, round((2 if balanced else 3) * 0.95 / speed))
                for i, target in sorted(targets.items()):
                    idx = base + i
                    extra = min(remaining, max(0, round(target * 0.95 / speed) - int(duration[idx])))
                    if extra:
                        floor[idx] = int(duration[idx]) + extra
                        remaining -= extra
        base += len(phones) + 1
    return floor


def pitch_gain(pitch, duration, joins: list[Boundary]):
    """Ease large register steps away from punctuation, preserving unvoiced frames."""
    import numpy as np

    if (pitch.ndim != 1 or len(pitch) != 2 * int(duration.sum())
            or not np.isfinite(pitch).all() or (duration < 1).any()):
        raise ValueError("Unexpected Kokoro pitch or duration grid.")
    shift = np.zeros_like(pitch)
    edges = np.r_[0, np.cumsum(duration)] * 2
    voiced = (pitch >= 65) & (pitch <= 400)
    for j, b in enumerate(joins):
        if b.kind not in ("attached", "switch"):
            continue
        # Bound each side by its own span, never look across the next comma.
        start, stop = edges[b.index:b.index+2]
        lo = max(start - 12, edges[joins[j-1].index + 1 if j else 1])
        hi = min(stop + 12, edges[joins[j+1].index if j+1 < len(joins) else -2])
        left = np.flatnonzero(voiced[lo:start]) + lo
        right = np.flatnonzero(voiced[stop:hi]) + stop
        if len(left) < 3 or len(right) < 3:
            continue
        jump = 12 * np.log2(np.median(pitch[right[:5]]) / np.median(pitch[left[-5:]]))
        if abs(jump) <= 2 or abs(jump) > 10:
            continue
        amount = np.sign(jump) * min(0.75, (abs(jump) - 2) * 0.25)
        for ids, delta, edge in ((left, amount, left[-1]), (right, -amount, right[0])):
            shift[ids] += delta * (0.5 + 0.5 * np.cos(np.pi * (ids - edge) / 12))
        # A separator can itself contain voicing. Bridge only those frames.
        gap = np.flatnonzero(voiced[start:stop]) + start
        shift[gap] += np.interp(gap, [left[-1], right[0]], [amount, -amount])
    return np.exp2(np.clip(shift, -0.75, 0.75) / 12).astype(np.float32)


def trim_edges(audio, times):
    """Remove quiet edges after internal pause placement, keeping times relative to sample zero."""
    start, stop = guarded_bounds(audio)
    if not start and stop == len(audio):
        return audio, times

    def shifted(t):
        return max(0.0, min(t - start / 24000, (stop - start) / 24000))

    updated = [replace(t, start=shifted(t.start), end=shifted(t.end)) for t in times]
    # Never remove a complete speech token just because the model predicts a low energy.
    if any(t.phoneme.isalpha() and t.end <= t.start for t in updated):
        return audio, times
    return audio[start:stop], updated


def create_timed(model, parts, sequence, style, speed, *, reference=None, balanced=False):
    """Predict timing and pitch before a single decode with the bounded contour."""
    import numpy as np
    from kokoro_onnx.pauses import insert
    from kokoro_onnx.sliding import timings, token_edges
    from kokoro_onnx.trim import trim

    tokens = model.tokenizer.tokenize(sequence)
    if len(tokens) != len(sequence) or not 0.5 <= speed <= 2:
        raise ValueError("Invalid prosody tokens or speed.")
    joins = boundaries(parts)
    inputs = {
        "input_ids": np.array([[0, *tokens, 0]], dtype=np.int64),
        "speed": np.array([speed], dtype=np.float32),
        "style": anchored_style(style, len(tokens)),
        "duration_cap": duration_caps(len(tokens), joins, speed),
    }
    if reference is not None:
        # Keep the length-dependent prosody half and one reference for all languages.
        row = inputs["style"]
        speaker = anchored_style(reference, len(tokens))[:, :128]
        row[:, :128] = speaker if balanced else (row[:, :128] + speaker) * 0.5
        inputs["duration_floor"] = np.ones(len(tokens) + 2, dtype=np.int64)
        natural = model.pitch_predictor.run(["duration"], inputs)[0]
        inputs["duration_floor"] = english_floor(parts, natural, speed, balanced=balanced)
    duration, pitch = model.pitch_predictor.run(["duration", "predicted_pitch"], inputs)
    if duration.shape != (len(tokens) + 2,):
        raise ValueError("Unexpected Kokoro token grid.")
    inputs["pitch_gain"] = pitch_gain(pitch.ravel(), duration, joins)
    waveform, actual = model.sess.run(["waveform", "duration"], inputs)
    if not np.array_equal(actual, duration):
        raise ValueError("Kokoro durations changed during decoding.")
    audio = waveform.ravel()
    edges = token_edges(actual, len(audio))[1:]
    audio, (head, _) = trim(audio)
    times = timings(sequence, np.clip(edges - head, 0, len(audio)), 24000)
    audio, times = insert(audio, times, 24000, sentence=0.25, clause=0.1)
    if balanced:
        audio, times = trim_edges(audio, times)
    return audio, 24000, times
