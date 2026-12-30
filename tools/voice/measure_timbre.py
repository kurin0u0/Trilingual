"""Audit cross-language levels and how sensitive pooled cosines are to any one sentence pair."""

import argparse
import json
from math import log10
from pathlib import Path
from statistics import fmean

if __package__:
    from . import measure_speaker as speaker
    from .check_contrast import validate
else:
    import measure_speaker as speaker
    from check_contrast import validate


def active_db(samples):
    """Mean energy of active 10 ms frames relative to full scale, including short final frames."""
    frames = [samples[i:i+240] for i in range(0, len(samples), 240)]
    powers = [sum(x*x for x in frame) / len(frame) for frame in frames]
    peak = max(powers, default=0)
    if not peak:
        raise ValueError("Silent or empty span.")
    return 10 * log10(fmean(p for p in powers if p >= peak * 0.01) / 32768**2)


def changes(item, folder):
    clips = [item[side] for side in speaker.VERSIONS]
    waves = [speaker.read_audio(folder, clip["file"]) for clip in clips]
    if len(waves[0]) != len(waves[1]) or clips[0]["segments"] != clips[1]["segments"]:
        raise ValueError("Expected the same sample count and time markers.")
    previous_end, previous_lang, previous_levels = 0, None, None
    rows = []
    for span in clips[0]["segments"]:
        a, b = span["start_ms"], span["end_ms"]
        if type(a) is not int or type(b) is not int or not previous_end <= a < b <= (len(waves[0])+23)//24:
            raise ValueError("Invalid timing.")
        gap = slice(previous_end*24, a*24)
        if waves[0][gap] != waves[1][gap]:
            raise ValueError("Unexpected waveform change outside a speech span.")
        levels = [active_db(w[a*24:b*24]) for w in waves]
        if previous_lang and span["lang"] != previous_lang:
            rows.append(dict(id=item["id"], offset_ms=a, languages=[previous_lang, span["lang"]],
                             **{s: abs(x-y) for s, x, y in zip(speaker.VERSIONS, previous_levels, levels)}))
        previous_end, previous_lang, previous_levels = b, span["lang"], levels
    if waves[0][previous_end*24:] != waves[1][previous_end*24:]:
        raise ValueError("Unexpected waveform change after the final span.")
    return rows


def measure(manifest, extractor):
    items = json.loads(manifest.read_bytes())["items"]
    validate(items)
    folder = manifest.resolve().parent
    joins = [row for item in items for row in changes(item, folder)]
    if len(items) < 4 or not joins:
        raise ValueError("At least two pairs with language switches are required.")
    omitted = []
    for i in range(0, len(items), 2):
        kept = items[:i] + items[i+2:]
        scores = speaker.pool_languages(folder, kept, extractor)["cosine"]
        omitted.append(dict(excluded=[r["id"] for r in items[i:i+2]], cosine=scores))
    return dict(level_gap_db=speaker.summarize([(r["before"], r["after"]) for r in joins]),
                smaller=sum(r["before"] > r["after"] for r in joins), switches=joins,
                leave_one_pair_out=omitted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--model", type=Path, required=True, help="Trusted local CAM++ model")
    args = parser.parse_args()
    model, version = speaker.load_extractor(args.model)
    print(json.dumps(dict(model_sha256=speaker.SHA256, sherpa_onnx=version,
                          **measure(args.manifest, model)), indent=2))
