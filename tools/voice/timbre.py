"""Optional, time-preserving tone and level alignment for one 24 kHz PCM16 recording."""

BANDS = (0, 150, 300, 600, 1200, 2400, 4800, 8500, 12000)


def profiles(samples, segments):
    """Measure broad-band colour and active level without using phonetic or ASR labels."""
    import numpy as np

    bins = np.fft.rfftfreq(960, 1 / 24000)
    previous = 0
    for segment in segments:
        start, end = segment["start_ms"], segment["end_ms"]
        if (type(start) is not int or type(end) is not int or
                not previous <= start < end <= (len(samples) + 23) // 24):
            raise ValueError("Expected ordered millisecond spans inside a 24 kHz recording.")
        previous = end
        a, b = start * 24, min(end * 24, len(samples))
        if b - a < 1920:  # Do not equalize fragments shorter than 80 ms.
            continue
        frames = np.lib.stride_tricks.sliding_window_view(samples[a:b], 960)[::240]
        power = abs(np.fft.rfft(frames * np.hanning(960))) ** 2
        energy = power.sum(axis=1)
        if energy.max() < 1:
            continue
        active = power[energy > 0.01 * energy.max()].mean(axis=0)
        db = 10 * np.log10([1 + active[(bins >= lo) & (bins < hi)].mean()
                            for lo, hi in zip(BANDS, BANDS[1:])])
        yield (a, b), segment["lang"], db - db[1:6].mean(), 10 * np.log10(active.sum())


def align(segments, pcm: bytes) -> bytes:
    """Move each segment halfway toward the sentence mean. Never resample or hard clip."""
    import numpy as np

    x = np.frombuffer(pcm, dtype="<i2").astype(float)
    if not x.size or not segments:
        raise ValueError("Expected a nonempty timed recording.")
    measured = list(profiles(x, segments))
    if len({lang for _, lang, _, _ in measured}) < 2:
        return pcm
    spans, _, colours, levels = zip(*measured)
    tone = np.clip(0.5 * (np.mean(colours, axis=0) - colours), -2, 2)
    volume = np.clip(0.5 * (np.mean(levels) - levels), -2, 2)
    centres = (np.array(BANDS[:-1]) + BANDS[1:]) / 2
    freqs = np.fft.rfftfreq(192, 1 / 24000)
    ramp = np.sin(np.linspace(0, np.pi / 2, 480)) ** 2
    out = x.copy()
    for (a, b), db, level in zip(spans, tone, volume):
        # Odd-length symmetric FIR, centred convolution. Taper only the difference.
        response = 10 ** (np.interp(freqs, centres, db) / 20)
        kernel = np.fft.fftshift(np.fft.irfft(response))[1:] * np.hanning(191)
        block = x[a:b]
        y = np.convolve(block, kernel, "same")
        y *= np.linalg.norm(block) / np.linalg.norm(y)
        y *= 10 ** (level / 20)
        change = y - block
        change[:480] *= ramp
        change[-480:] *= ramp[::-1]
        out[a:b] += change
    if not np.isfinite(out).all() or np.max(abs(out)) > 32767:
        return pcm
    return np.rint(out).astype("<i2").tobytes()
