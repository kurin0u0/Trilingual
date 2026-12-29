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
