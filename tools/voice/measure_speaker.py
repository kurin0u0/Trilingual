"""Compare whole-utterance CAM++ embeddings. Requires sherpa-onnx==2.0.4."""

import argparse
from array import array
from collections import Counter, defaultdict
import hashlib
from itertools import combinations
import json
from math import fsum, hypot, isfinite
from pathlib import Path
from statistics import fmean
import wave

if __package__:
    from .blind import read_audio
    from .local_runtime import disable_telemetry
else:
    from blind import read_audio
    from local_runtime import disable_telemetry

MODEL = "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx"
SHA256 = "53cab20ba8f2eb2f6e2d89ecc18e88ef3222169b61b4419cbc13666744a4574b"
VERSIONS = ("before", "after")


def load_extractor(model):
    if model.stat().st_size != 28281165 or hashlib.sha256(model.read_bytes()).hexdigest() != SHA256:
        raise ValueError(f"Expected the pinned {MODEL}.")
    disable_telemetry()
    import sherpa_onnx as sherpa

    config = sherpa.SpeakerEmbeddingExtractorConfig(model=str(model), num_threads=1, provider="cpu")
    if not config.validate():
        raise ValueError("Invalid speaker extractor configuration.")
    return sherpa.SpeakerEmbeddingExtractor(config), sherpa.__version__


def embed(extractor, samples):
    if not any(samples):
        raise ValueError("Silent recording.")
    stream = extractor.create_stream()
    stream.accept_waveform(24000, [x / 32768.0 for x in samples])
    stream.input_finished()
    if not extractor.is_ready(stream):
        raise ValueError("Recording too short to estimate speaker similarity.")
    vector = extractor.compute(stream)
    norm = hypot(*vector)
    if len(vector) != 192 or not isfinite(norm) or not norm:
        raise ValueError("Invalid CAM++ embedding.")
    return tuple(x / norm for x in vector)


def summarize(pairs):
    if not pairs:
        return None
    before, after = (fmean(column) for column in zip(*pairs))
    return dict(pairs=len(pairs), before=before, after=after, after_minus_before=after - before)


def pool_languages(folder, items, extractor):
    """Exploratory only. Concatenate all spans per language in the original order."""
    pools = {v: defaultdict(lambda: array("h")) for v in VERSIONS}
    for item in items:
        reference = None
        for v in VERSIONS:
            clip = item[v]
            sequence = [(s["lang"], s["phonemes"]) for s in clip["segments"]]
            if not sequence or (reference is not None and sequence != reference):
                raise ValueError("Expected matching language and phoneme plans.")
            reference = sequence
            samples = read_audio(folder, clip["file"])
            last = 0
            for span in clip["segments"]:
                a, b = span["start_ms"], span["end_ms"]
                if type(a) is not int or type(b) is not int or not last <= a < b <= (len(samples) + 23) // 24:
                    raise ValueError("Invalid language span offsets.")
                pools[v][span["lang"]].extend(samples[a*24:b*24])
                last = b
    langs = sorted(pools["before"])
    if len(langs) < 2:
        raise ValueError("At least two languages are required.")
    vectors = {v: {lang: embed(extractor, pcm) for lang, pcm in pools[v].items()} for v in VERSIONS}
    pairs = []
    for a, b in combinations(langs, 2):
        scores = {v: fsum(x * y for x, y in zip(vectors[v][a], vectors[v][b])) for v in VERSIONS}
        pairs.append(dict(languages=[a, b], **scores))
    return dict(metric="One concatenation per language. Sensitive to cuts, content and language bias.",
                seconds={v: {lang: len(pcm) / 24000 for lang, pcm in pools[v].items()} for v in VERSIONS},
                cosine=pairs)


def measure(manifest, extractor, *, by_language=False):
    folder = manifest.resolve().parent
    items = json.loads(manifest.read_text(encoding="utf-8"))["items"]
    ids = [item["id"] for item in items]
    categories = [item["category"] for item in items]
    files = [(folder / item[v]["file"]).resolve() for item in items for v in VERSIONS]
    if not all(isinstance(key, str) and key.strip() for key in ids + categories):
        raise ValueError("Expected a nonempty ID and category for each sentence.")
    if len(ids) < 2 or len(set(ids)) != len(ids) or len(set(files)) != len(files):
        raise ValueError("Expected at least two distinct sentences with unique IDs and recording paths.")

    vectors = [[embed(extractor, read_audio(folder, item[v]["file"])) for v in VERSIONS] for item in items]
    by_group = defaultdict(list)
    within, across = [], []
    for i, j in combinations(range(len(items)), 2):
        # Compare different sentences within each version, never two versions of the same sentence.
        scores = tuple(fsum(x * y for x, y in zip(a, b)) for a, b in zip(vectors[i], vectors[j]))
        groups = tuple(sorted((categories[i], categories[j])))
        by_group[groups].append(scores)
        (within if groups[0] == groups[1] else across).append(scores)

    result = dict(metric="Mean whole-utterance cosine, a proxy only. The zh/en model is unvalidated for Japanese.",
                  category_counts=Counter(categories), whole_wav_count=len(files),
                  all_pairs=summarize(within + across), across_categories=summarize(across),
                  within_categories=summarize(within),
                  by_category_pair=[dict(categories=group, cosine=summarize(pairs))
                                    for group, pairs in sorted(by_group.items())])
    if by_language:
        result["pooled_languages"] = pool_languages(folder, items, extractor)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--model", type=Path, required=True, help=f"Trusted local {MODEL}")
    parser.add_argument("--by-language", action="store_true", help="Also compare pooled language spans")
    args = parser.parse_args()
    try:
        extractor, version = load_extractor(args.model)
        result = measure(args.manifest, extractor, by_language=args.by_language)
        result.update(model=MODEL, model_sha256=SHA256, sherpa_onnx=version)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ImportError, KeyError, TypeError, ValueError, RuntimeError, wave.Error, EOFError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
