"""Render the frozen 30 pairs. Materialize the exact same speech plan on both paths."""

import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from . import synthesize as speech
else:
    import synthesize as speech

HOLDOUT = "b6c1b4bd072303b8f191f4c6c5f16d0afba86b31d10bd5156867bbc5e278e001"


def load_cases(path: Path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != HOLDOUT:
        raise ValueError("Not the frozen phase 3 holdout.")
    return json.loads(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    cases = load_cases(Path(__file__).with_name("holdout.json"))
    args.out.mkdir(exist_ok=False)
    enhanced = speech.load_model(args.models, prosody=True)
    model = speech.load_model(args.models)
    engines = speech.frontends()
    manifest = dict(voice=speech.DEFAULT_VOICE, speed=0.95, sample_rate=24000,
                    holdout_sha256=HOLDOUT, items=cases)
    for item in cases:
        parts = speech.phonemize(speech.plan("auto", item["source"]), engines, model.tokenizer.vocab)
        for mode, backend in [("before", model), ("after", enhanced)]:
            timed, pcm = speech.render(parts, backend, manifest["voice"], manifest["speed"],
                                       prosody=mode == "after")
            filename = f"{item['id']}-{mode}.wav"
            speech.save_wav(args.out / filename, pcm)
            item[mode] = dict(file=filename, segments=timed)
        print(item["id"], flush=True)
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
