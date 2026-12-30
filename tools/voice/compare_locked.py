"""Compare three independent interventions against the same phase-four reference."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__:
    from . import compare_prosody, synthesize as speech
else:
    import compare_prosody
    import synthesize as speech


CASES = "4b3ecf8c3f7a68c5ad3abb216020fb6dee9a5c7f23dcc18bc755c73a613584de"
MODES = ("stress", "duration", "speaker")


def cases(text):
    if text is None:
        return compare_prosody.load_cases(Path(__file__).with_name("locked_cases.json"), CASES)
    if not text.strip():
        raise ValueError("Expected a nonempty sentence.")
    return [{"id": "single", "source": text}]


def run(models, out, seed, text=None):
    if not 0 <= seed < 2**32:
        raise ValueError("Seed must fit an unsigned 32-bit integer.")
    items = cases(text)
    out.mkdir(exist_ok=False)
    if __package__:
        from . import locked
    else:
        import locked

    model = locked.load(models)
    engines = speech.frontends()
    folders = {mode: out / mode / "recordings" for mode in MODES}
    for folder in folders.values():
        folder.mkdir(parents=True)
    sets = {mode: [] for mode in MODES}
    for index, item in enumerate(items):
        parts = speech.phonemize(speech.plan("auto", item["source"]), engines, model.tokenizer.vocab)
        base = locked.predict(model, parts)
        raw = locked.decode(model, base, seed + index)
        spans, original, positions = locked.timeline(parts, base, raw)
        pcm = locked.pcm(original, spans)
        before = dict(file=item["id"] + "-before.wav", segments=spans, trace=base.trace())
        for mode, folder in folders.items():
            candidate = locked.change(model, parts, base, mode, engines["en"])
            changed = any(r in ("edited", "speaker") for r in candidate.reasons)
            if changed:
                decoded = locked.decode(model, candidate, seed + index)
                paired = locked.combine(spans, original, positions, decoded, candidate.reasons)
                audio = locked.pcm(paired, spans)
            else:
                audio = pcm
            after = dict(file=item["id"] + "-after.wav", segments=spans, trace=candidate.trace())
            speech.save_wav(folder / before["file"], pcm)
            speech.save_wav(folder / after["file"], audio)
            sets[mode].append(dict(item, before=before, after=after, seed=seed + index))
        print(item["id"], flush=True)
    for mode, folder in folders.items():
        weights = locked.SPEAKER_WEIGHTS if mode == "speaker" else (1, 4, 1)
        data = dict(voice=speech.DEFAULT_VOICE, speed=locked.SPEED, sample_rate=24000, seed=seed,
                    holdout_sha256=CASES if text is None else None, before="clarity", after=mode,
                    speaker_weights=dict(before=[1, 4, 1], after=weights),
                    alignment="segments are the reference timeline; trace contains actual decoder inputs",
                    items=sets[mode])
        (folder / "manifest.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="A new output directory")
    parser.add_argument("--seed", type=int, default=701)
    parser.add_argument("--text", help="Compare a single sentence instead of the held-out cases")
    args = parser.parse_args()
    try:
        run(args.models, args.out, args.seed, args.text)
    except (OSError, ValueError, ImportError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
