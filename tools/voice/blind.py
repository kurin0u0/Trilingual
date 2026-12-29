"""Make two counterbalanced listening forms or decode a listener's exported answers."""

from __future__ import annotations

import argparse
from array import array
from collections import Counter
import json
import math
from pathlib import Path
import secrets
import sys
import wave

if __package__:
    from . import blind_page
else:
    import blind_page

RATINGS = ("voice", "flow", "pause", "overall")


def design(count, rng):
    if not count or count % 2:
        raise ValueError("A nonempty, even number of pairs is required.")
    sides = ["A", "B"] * (count // 2)
    rng.shuffle(sides)
    for _ in range(2):
        order = list(range(count))
        rng.shuffle(order)
        yield [(i, sides[i]) for i in order]
        sides = ["B" if s == "A" else "A" for s in sides]


def read_audio(folder, name):
    path = (folder / name).resolve()
    if path.parent != folder or path.suffix != ".wav":
        raise ValueError("Expected a WAV inside the recording directory.")
    with wave.open(str(path), "rb") as src:
        if src.getparams()[:3] != (1, 2, 24000):
            raise ValueError("Expected mono 16-bit PCM at 24 kHz.")
        samples = array("h", src.readframes(src.getnframes()))
        if len(samples) != src.getnframes() or not samples:
            raise ValueError("Empty or truncated recording.")
    if sys.byteorder != "little":
        samples.byteswap()
    return samples


def level_pair(left, right):
    """Match pair RMS by attenuating the louder one, never amplifying or limiting."""
    powers = [sum(s * s for s in clip) / len(clip) for clip in (left, right)]
    if not min(powers):
        raise ValueError("Silent recording.")
    for samples, power in zip((left, right), powers):
        gain = math.sqrt(min(powers) / power)
        yield array("h", (round(s * gain) for s in samples))


def create_forms(manifest, out):
    items = json.loads(manifest.read_text(encoding="utf-8"))["items"]
    folder = manifest.resolve().parent
    out.mkdir(exist_ok=False)
    media = []
    for item in items:
        pair = [read_audio(folder, item[version]["file"]) for version in ("before", "after")]
        media.append([blind_page.embed(clip) for clip in level_pair(*pair)])
    sessions = {}
    for number, order in enumerate(design(len(items), secrets.SystemRandom()), 1):
        session = secrets.token_hex(12)
        key, questions = {}, []
        for q, (index, enhanced) in enumerate(order, 1):
            ident = f"Q{q:02}"
            a, b = media[index]
            if enhanced == "A":
                a, b = b, a
            questions.append(dict(id=ident, a=a, b=b))
            reference = items[index]
            key[ident] = {k: reference[k] for k in
                          ("id", "source", "focus", "expected", "negative", "category")}
            key[ident]["enhanced"] = enhanced
        sessions[session] = key
        (out / f"listen-{number}.html").write_text(blind_page.page(session, questions), encoding="utf-8")
    (out / "key.json").write_text(json.dumps(sessions, indent=2, ensure_ascii=False), encoding="utf-8")


def score(keys, response):
    """Map votes to conditions, keeping missing and inconclusive ratings distinct."""
    session = response["session"]
    if session not in keys:
        raise ValueError("Response and key are from different sessions.")
    key = keys[session]
    rows = response["answers"]
    if len(rows) != len(key) or {r["id"] for r in rows} != set(key):
        raise ValueError("Expected exactly one response entry per question.")
    totals = {k: Counter(before=0, after=0, tie=0, unsure=0, missing=0) for k in RATINGS}
    review = []
    for row in rows:
        ref = key[row["id"]]
        after = ref["enhanced"]
        before = "A" if after == "B" else "B"
        labels = {after: "after", before: "before", "tie": "tie", "unsure": "unsure", "": "missing"}
        decoded = {}
        for k in RATINGS:
            if row[k] not in labels:
                raise ValueError(f"Invalid {k} vote.")
            decoded[k] = labels[row[k]]
            totals[k][decoded[k]] += 1
        review.append(dict(**ref, question=row["id"], votes=decoded, notes=row["notes"],
                           heard_before=row[f"heard{before}"], heard_after=row[f"heard{after}"]))
    return dict(session=session, totals=totals, manual_review=review)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("make")
    make.add_argument("manifest", type=Path)
    make.add_argument("out", type=Path, help="A new directory. Keep key.json separate from listeners.")
    report = sub.add_parser("score")
    report.add_argument("key", type=Path)
    report.add_argument("answers", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "make":
            create_forms(args.manifest, args.out)
        else:
            result = score(json.loads(args.key.read_text(encoding="utf-8")),
                           json.loads(args.answers.read_text(encoding="utf-8")))
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, KeyError, TypeError, ValueError, wave.Error, EOFError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
