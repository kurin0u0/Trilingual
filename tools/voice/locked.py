"""Paired Kokoro diagnostics with one reference timeline. No edits to files."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib

import numpy as np

if __package__:
    from . import prosody, synthesize
    from .word_frames import Grid, edit
else:
    import prosody
    import synthesize
    from word_frames import Grid, edit


VOICES_SHA256 = "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"
SPEED = 0.95
SPEAKER_WEIGHTS = (2, 5, 1)


def _decoder(data):
    """Replace only the pitch gain and the two independent random sources."""
    import onnx
    from onnx import TensorProto, helper

    model = onnx.load_model_from_string(data)
    graph = model.graph
    shapes = {"Mul": [1, None], "RandomUniformLike": [1, 9], "RandomNormalLike": [1, None, 9]}
    gain = next(arg for arg in graph.input if arg.name == "pitch_gain")
    graph.input.remove(gain)
    names = {}
    for node in list(graph.node):
        op = node.op_type
        if op not in shapes or (op == "Mul" and "pitch_gain" not in node.input):
            continue
        if op in names:
            raise ValueError("Unexpected duplicate Kokoro control.")
        names[op] = node.output[0]
        graph.input.append(helper.make_tensor_value_info(names[op], TensorProto.FLOAT, shapes[op]))
        graph.node.remove(node)
    if names.keys() != shapes.keys() or names["Mul"] != "/If_output_0":
        raise ValueError("Unexpected Kokoro decoder controls.")
    return model.SerializeToString(), names


def load(folder):
    voices = folder / "voices-v1.0.bin"
    if hashlib.sha256(voices.read_bytes()).hexdigest() != VOICES_SHA256:
        raise ValueError("Unsupported voices-v1.0.bin. Check the voice table hash.")
    synthesize.disable_telemetry()
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    decoder, predictor = prosody.session_bytes(folder / "kokoro-v1.0.onnx", clarity=True)
    decoder, controls = _decoder(decoder)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2

    def session(graph):
        return ort.InferenceSession(graph, sess_options=options, providers=["CPUExecutionProvider"])

    model = Kokoro.from_session(session(decoder), str(voices))
    model.controls = controls
    model.pitch_predictor = session(predictor)
    return model


def _tokens(model, sequence):
    tokens = model.tokenizer.tokenize(sequence)
    if not 0 < len(sequence) <= 510 or len(tokens) != len(sequence):
        raise ValueError("Expected 1 to 510 supported Kokoro symbols.")
    return np.array([[0, *tokens, 0]], dtype=np.int64)


@dataclass
class Plan:
    spans: list[Grid]
    separators: tuple[int, ...]  # includes both pads
    style: np.ndarray
    pitch: np.ndarray
    reasons: list[str]

    def sequence(self):
        return " ".join(g.phones for g in self.spans)

    def duration(self):
        frames = [self.separators[0]]
        for grid, end in zip(self.spans, self.separators[1:], strict=True):
            frames.extend(grid.frames)
            frames.append(end)
        return np.array(frames, dtype=np.int64)

    def trace(self):
        return dict(phones=[g.phones for g in self.spans], frames=[g.frames for g in self.spans],
                    separators=self.separators, reasons=self.reasons,
                    pitch_sha256=hashlib.sha256(self.pitch.tobytes()).hexdigest(),
                    speaker_sha256=hashlib.sha256(self.style[:, :128].tobytes()).hexdigest(),
                    prosody_sha256=hashlib.sha256(self.style[:, 128:].tobytes()).hexdigest())


def _tables(model):
    return [model.get_voice_style(n) for n in synthesize.DEFAULT_VOICE.split("+")]


def predict(model, parts):
    """Compute the phase-four reference once, before any word or voice edits."""
    sequence = " ".join(s["phonemes"] for s in parts)
    ids = _tokens(model, sequence)
    joins = prosody.boundaries(parts)
    tables = _tables(model)
    row = prosody.anchored_style(np.mean(tables, axis=0), len(sequence))
    anchor = prosody.anchored_style(tables[1], len(sequence))
    row[:, :128] = (row[:, :128] + anchor[:, :128]) * 0.5
    inputs = dict(input_ids=ids, speed=np.array([SPEED], np.float32), style=row,
                  duration_cap=prosody.duration_caps(len(sequence), joins, SPEED),
                  duration_floor=np.ones(len(sequence) + 2, dtype=np.int64))
    initial = model.pitch_predictor.run(["duration"], inputs)[0]
    inputs["duration_floor"] = prosody.english_floor(parts, initial, SPEED)
    duration, pitch = model.pitch_predictor.run(["duration", "predicted_pitch"], inputs)
    pitch = pitch * prosody.pitch_gain(pitch.ravel(), duration, joins)
    spans, start = [], 1
    for s in parts:
        end = start + len(s["phonemes"])
        spans.append(Grid(s["phonemes"], tuple(duration[start:end].tolist())))
        start = end + 1
    separators = tuple(int(duration[i]) for i in [0, *(b.index for b in joins), -1])
    result = Plan(spans, separators, row, pitch, ["reference"] * len(spans))
    if not np.array_equal(result.duration(), duration):
        raise ValueError("Invalid reference grid.")
    return result


def change(model, parts, base, mode, engine, weights=SPEAKER_WEIGHTS):
    row = base.style.copy()
    if mode == "speaker":
        anchors = [prosody.anchored_style(t, 1)[:, :128] for t in _tables(model)]
        row[:, :128] = np.average(anchors, axis=0, weights=weights)
        return Plan(base.spans, base.separators, row, base.pitch, ["speaker"] * len(parts))
    edits = [edit(p, g, mode, engine) for p, g in zip(parts, base.spans, strict=True)]
    grids, reasons = map(list, zip(*edits))
    candidate = Plan(grids, base.separators, row, base.pitch, reasons)
    if len(candidate.sequence()) > 510:
        return Plan(base.spans, base.separators, row, base.pitch, ["symbol_limit"] * len(parts))
    return candidate


def decode(model, plan, seed):
    ids = _tokens(model, plan.sequence())
    frames = plan.duration()
    total = int(frames.sum())
    if (plan.pitch.shape != (1, 2 * total) or not np.isfinite(plan.pitch).all()
            or not np.isfinite(plan.style).all() or (frames < 1).any()):
        raise ValueError("Invalid locked inputs.")
    inputs = dict(input_ids=ids, speed=np.array([SPEED], np.float32), style=plan.style,
                  duration_cap=frames, duration_floor=frames)
    rng = np.random.default_rng(seed)
    inputs[model.controls["Mul"]] = plan.pitch
    inputs[model.controls["RandomUniformLike"]] = rng.random((1, 9), dtype=np.float32)
    inputs[model.controls["RandomNormalLike"]] = rng.standard_normal((1, total * 600, 9), dtype=np.float32)
    audio, actual = model.sess.run(["waveform", "duration"], inputs)
    if not np.array_equal(actual, frames) or audio.size != total * 600 or not np.isfinite(audio).all():
        raise ValueError("Unexpected waveform or timing change.")
    return audio.ravel()


def timeline(parts, plan, raw):
    from kokoro_onnx.pauses import insert
    from kokoro_onnx.sliding import timings, token_edges
    from kokoro_onnx.trim import trim

    audio, (head, _) = trim(raw)
    edges = token_edges(plan.duration(), len(raw))[1:]
    times = timings(plan.sequence(), np.clip(edges - head, 0, len(audio)), 24000)
    padded, times = insert(audio, times, 24000, sentence=0.25, clause=0.1)
    # insert() only adds zeros. Verify that invariant and index every nonzero
    # source sample once. Original zeros and all inserted zeros stay silent.
    src, dst = np.flatnonzero(audio), np.flatnonzero(padded)
    if not np.array_equal(audio[src], padded[dst]) or (np.diff(dst - src) < 0).any():
        raise ValueError("Unexpected pause transformation.")
    spans = []
    offset = 0
    for p in parts:
        stop = offset + len(p["phonemes"])
        start, end = round(1000 * times[offset].start), round(1000 * times[stop-1].end)
        if not 0 <= start < end <= len(padded) / 24 + 1:
            raise ValueError("Invalid locked segment.")
        spans.append(dict(p, start_ms=start, end_ms=end))
        offset = stop + 1
    return spans, padded, (head + src, dst)


def combine(spans, original, index, alternative, reasons):
    """Only blend inside edited spans. Keep exact gaps and a 10 ms edge ramp."""
    src, dst = index
    aligned = original.copy()
    aligned[dst] = alternative[src]
    out = original.copy()
    for span, reason in zip(spans, reasons, strict=True):
        if reason not in ("speaker", "edited"):
            continue
        a, b = span["start_ms"] * 24, min(len(out), span["end_ms"] * 24)
        window = np.arange(b - a)
        gain = np.sin(np.minimum(np.minimum(window, window[::-1]), 240) * (np.pi / 480)) ** 2
        out[a:b] += gain * (aligned[a:b] - original[a:b])
    return out


def pcm(audio, spans):
    for span in spans:
        clip = audio[span["start_ms"]*24:span["end_ms"]*24]
        if not len(clip) or np.max(np.abs(clip)) < 0.001:
            raise ValueError("Silent output segment.")
    return np.rint(np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
