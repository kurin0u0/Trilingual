"""Measure the paired clips after rendering. Install praat-parselmouth==0.4.6 separately."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

import numpy as np
import parselmouth

if __package__:
    from .blind import read_audio
    from .prosody import boundaries
    from .speech_edges import activity_bounds
else:
    from blind import read_audio
    from prosody import boundaries
    from speech_edges import activity_bounds


def quiet_ms(quiet, start, stop):
    """Longest continuous low-energy run touching the separator or its 30 ms margin."""
    longest = count = 0
    for i, is_quiet in enumerate(quiet):
        count = count + 1 if is_quiet else 0
        if count and (i + 1) * 10 > start - 30 and (i + 1 - count) * 10 < stop + 30:
            longest = max(longest, count)
    return longest * 10


def analyze(samples, spans):
    pcm = np.asarray(samples, dtype=np.float64) / 32768
    frames = pcm[:len(pcm) // 240 * 240].reshape(-1, 240)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    quiet = rms <= rms.max() * 10 ** (-35 / 20)
    pitch = parselmouth.Sound(pcm, 24000).to_pitch(time_step=0.01, pitch_floor=65, pitch_ceiling=400)
    hz, ms = pitch.selected_array["frequency"], pitch.xs() * 1000
    for span in spans:
        start, end = span["start_ms"], span["end_ms"]
        if not (0 <= start < end <= len(pcm) / 24 + 1) or np.max(abs(pcm[start*24:end*24])) < 0.001:
            raise ValueError("Silent or mistimed speech span.")
    rows = []
    for left, right, b in zip(spans, spans[1:], boundaries(spans)):
        a, z = left["end_ms"], right["start_ms"]
        if a > z:
            raise ValueError("Overlapping speech spans.")
        prev = hz[(hz > 0) & (ms >= max(left["start_ms"], a - 150)) & (ms < a)][-5:]
        nxt = hz[(hz > 0) & (ms >= z) & (ms < min(right["end_ms"], z + 150))][:5]
        jump = None
        if min(len(prev), len(nxt)) >= 3:
            jump = float(abs(12 * np.log2(np.median(prev) / np.median(nxt))))
        rows.append(dict(kind=b.kind, separator_ms=z-a, quiet_ms=quiet_ms(quiet, a, z), semitones=jump))
    first, last = activity_bounds(pcm)
    return dict(seconds=len(pcm) / 24000, active_span_seconds=(last - first) / 24000,
                leading_ms=first / 24, trailing_ms=(len(pcm) - last) / 24,
                peak=float(np.max(abs(pcm))), joins=rows)


def stats(pairs):
    result = dict(total=len(pairs))
    for key in ("separator_ms", "quiet_ms", "semitones"):
        matched = [(a[key], b[key]) for a, b in pairs if a[key] is not None and b[key] is not None]
        summary = dict(paired=len(matched), shorter=sum(b < a for a, b in matched),
                       longer=sum(b > a for a, b in matched))
        for idx, label in enumerate(("before", "after")):
            vals = [p[idx] for p in matched]
            summary[label] = dict(valid=sum(p[idx][key] is not None for p in pairs),
                                  median=median(vals) if vals else None,
                                  mean=sum(vals)/len(vals) if vals else None)
        result[key] = summary
    return result


def measure(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    pairs, details = [], []
    counts = Counter()
    for item in data["items"]:
        row = dict(id=item["id"])
        original = None
        for version in ("before", "after"):
            clip = item[version]
            spans = clip["segments"]
            seq = [(s["lang"], s["text"], s["phonemes"]) for s in spans]
            if original is not None and original != seq:
                raise ValueError("The conditions do not share identical readings.")
            original = seq
            samples = read_audio(path.resolve().parent, clip["file"])
            row[version] = analyze(samples, spans)
            counts[version + "_spans"] += len(spans)
        pairs.extend(zip(row["before"]["joins"], row["after"]["joins"], strict=True))
        details.append(row)
    groups = {"unpunctuated": ("attached", "switch"), "particles": ("attached",),
              "other": ("switch",), "punctuation": ("punctuation",)}
    summary = {label: stats([(a, b) for a, b in pairs if a["kind"] in kinds])
               for label, kinds in groups.items()}
    # The first-to-last active span includes every internal pause.
    timing = {version: {key: sum(item[version][key] for item in details)
                        for key in ("seconds", "active_span_seconds", "leading_ms", "trailing_ms")}
              for version in ("before", "after")}
    return dict(summary=summary, counts=counts, timing=timing, items=details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    print(json.dumps(measure(parser.parse_args().manifest), indent=2))
