"""Measure low-energy edges of a mono 24 kHz utterance, without touching internal pauses."""

FRAME = 240  # 10 ms at 24 kHz


def activity_bounds(samples) -> tuple[int, int]:
    """Return the outermost audible frame bounds in samples, including a short final frame."""
    import numpy as np

    pcm = np.asarray(samples, dtype=np.float64)
    if pcm.ndim != 1 or not pcm.size or not np.isfinite(pcm).all():
        raise ValueError("Expected nonempty finite mono audio.")
    starts = np.arange(0, pcm.size, FRAME)
    power = np.add.reduceat(pcm * pcm, starts) / np.minimum(FRAME, pcm.size - starts)
    if not power.max():
        raise ValueError("Silent audio.")
    active = np.flatnonzero(power >= power.max() * 10 ** (-45 / 10))
    return int(starts[active[0]]), min(pcm.size, int(starts[active[-1]]) + FRAME)


def guarded_bounds(samples) -> tuple[int, int]:
    """Keep 60 ms before and 120 ms after activity. Remove at most 120 ms per edge."""
    first, last = activity_bounds(samples)
    left = min(12, max(0, first // FRAME - 6))
    right = min(12, max(0, (len(samples) - last) // FRAME - 12))
    return left * FRAME, len(samples) - right * FRAME


def compact_recording(segments: list[dict], pcm: bytes) -> tuple[list[dict], bytes]:
    """Make a shorter copy of an already rendered PCM16 utterance. No new inference."""
    import numpy as np

    samples = np.frombuffer(pcm, dtype="<i2")
    first, last = guarded_bounds(samples)
    if not segments:
        raise ValueError("Expected timed speech segments.")
    # Keep all inner boundaries, even when a time marker falls in a very quiet region.
    offset_ms = first // 24
    length_ms = round((last - first) / 24)
    if (segments[0]["end_ms"] <= offset_ms or
            segments[-1]["start_ms"] >= offset_ms + length_ms):
        return segments, pcm
    adjusted = []
    for segment in segments:
        a = max(0, segment["start_ms"] - offset_ms)
        b = min(length_ms, segment["end_ms"] - offset_ms)
        chunk = samples[first + a * 24:min(last, first + b * 24)]
        if a >= b or not len(chunk) or np.max(np.abs(chunk.astype(np.int32))) < 33:
            return segments, pcm
        adjusted.append(dict(segment, start_ms=a, end_ms=b))
    return adjusted, pcm[2 * first:2 * last]
