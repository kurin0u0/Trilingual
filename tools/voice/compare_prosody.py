"""Render phase 2 vs 3, or phase 3 vs 4, sharing the same speech plan within each pair."""

import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from . import synthesize as speech
else:
    import synthesize as speech

HOLDOUT = "b6c1b4bd072303b8f191f4c6c5f16d0afba86b31d10bd5156867bbc5e278e001"
CLARITY = "cc610900f34729480b1140b8dfb6ec6d822c624e845c7dc669f90a5ea8f5576e"


def load_cases(path: Path, digest: str = HOLDOUT):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected holdout digest.")
    return json.loads(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--clarity", action="store_true", help="Compare phase 3 and 4 on 24 new sentences")
    args = parser.parse_args()
    filename, digest = ("clarity_cases.json", CLARITY) if args.clarity else ("holdout.json", HOLDOUT)
    cases = load_cases(Path(__file__).with_name(filename), digest)
    args.out.mkdir(exist_ok=False)
    enhanced = speech.load_model(args.models, prosody=True, clarity=args.clarity)
    model = speech.load_model(args.models, prosody=args.clarity)
    engines = speech.frontends()
    manifest = dict(voice=speech.DEFAULT_VOICE, speed=0.95, sample_rate=24000,
                    holdout_sha256=digest, items=cases)
    if args.clarity:
        manifest.update(before="prosody", after="clarity", speaker_weights=dict(before=[1, 1, 1], after=[1, 4, 1]))
    for item in cases:
        parts = speech.phonemize(speech.plan("auto", item["source"]), engines, model.tokenizer.vocab)
        for mode, backend in [("before", model), ("after", enhanced)]:
            timed, pcm = speech.render(parts, backend, manifest["voice"], manifest["speed"],
                                       prosody=args.clarity or mode == "after")
            filename = f"{item['id']}-{mode}.wav"
            speech.save_wav(args.out / filename, pcm)
            item[mode] = dict(file=filename, segments=timed)
        print(item["id"], flush=True)
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
