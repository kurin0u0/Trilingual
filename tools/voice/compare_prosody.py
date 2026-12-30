"""Render paired experiments with a single speech plan per sentence."""

import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from . import synthesize as speech
else:
    import synthesize as speech

HOLDOUT = "b6c1b4bd072303b8f191f4c6c5f16d0afba86b31d10bd5156867bbc5e278e001"
CONTRAST = "4179db51f6e9acebad0587e16a61a58965de1c037f1ec23103af1d4e68fb3ce3"
COMPACT = "be6ab61d42b229857b52a463c72a27bee6d26973c40912b5352a45d014bb6c06"
BALANCE = "3f72485e2e99cba93fdae042b994595dac51459217fbbd550379e01f66f6133d"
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
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument("--timbre", action="store_true", help="Compare matched affirmative and negative sentences")
    experiment.add_argument("--compact", action="store_true", help="Compare the exact same speech before and after trimming")
    experiment.add_argument("--balanced", action="store_true", help="Compare clarity vs balanced on 18 new sentences")
    experiment.add_argument("--clarity", action="store_true", help="Compare phase 3 and 4 on 24 new sentences")
    args = parser.parse_args()
    filename, digest = "holdout.json", HOLDOUT
    if args.clarity:
        filename, digest = "clarity_cases.json", CLARITY
    elif args.balanced:
        filename, digest = "balance_cases.json", BALANCE
    elif args.compact:
        filename, digest = "compact_cases.json", COMPACT
    elif args.timbre:
        filename, digest = "contrast_cases.json", CONTRAST
    cases = load_cases(Path(__file__).with_name(filename), digest)
    args.out.mkdir(exist_ok=False)
    shared = args.balanced or args.compact or args.timbre
    controlled = args.clarity or shared
    enhanced = speech.load_model(args.models, prosody=True, clarity=controlled)
    model = enhanced if shared else speech.load_model(args.models, prosody=args.clarity)
    engines = speech.frontends()
    manifest = dict(voice=speech.DEFAULT_VOICE, speed=0.95, sample_rate=24000,
                    holdout_sha256=digest, items=cases)
    if args.clarity:
        manifest.update(before="prosody", after="clarity", speaker_weights=dict(before=[1, 1, 1], after=[1, 4, 1]))
    elif args.balanced:
        manifest.update(before="clarity", after="balanced",
                        speaker_weights=dict(before=[1, 4, 1], after=speech.BALANCED_WEIGHTS))
    elif args.compact or args.timbre:
        manifest.update(before="clarity", after="timbre" if args.timbre else "compact",
                        speaker_weights=dict(before=[1, 4, 1], after=[1, 4, 1]))
    for item in cases:
        parts = speech.phonemize(speech.plan("auto", item["source"]), engines, model.tokenizer.vocab)
        original = speech.render(parts, model, manifest["voice"], manifest["speed"], prosody=controlled)
        if args.compact:
            candidate = speech.compact_recording(*original)
        elif args.timbre:
            candidate = original[0], speech.align(*original)
        else:
            candidate = speech.render(parts, enhanced, manifest["voice"], manifest["speed"],
                                      prosody=True, balanced=args.balanced)
        for mode, (timed, pcm) in (("before", original), ("after", candidate)):
            filename = f"{item['id']}-{mode}.wav"
            speech.save_wav(args.out / filename, pcm)
            item[mode] = dict(file=filename, segments=timed)
        print(item["id"], flush=True)
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
