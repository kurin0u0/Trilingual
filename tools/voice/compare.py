"""Generate a controlled comparison on fixed, synthetic text, plus two trilingual examples."""

import argparse
import json
from pathlib import Path

import synthesize as speech

CN = "我们先做 code review，再决定是否发布。"
JP = "今日のミーティングで確認します。"
MIXED = [
    {"lang": "zh-CN", "text": "明天的 "},
    {"lang": "en-US", "text": "code review "},
    {"lang": "ja-JP", "text": "は何時ですか？", "reading": "は ナンジですか？"},
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="New directory")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    model = speech.load_model(args.models)
    engines = speech.frontends()

    # Only this fixed control bypasses language checks. The normal path rejects Latin in Mandarin.
    control = [{"lang": "zh-CN", "bucket": "zh", "text": CN, "phonemes": engines["zh"](CN)[0]}]
    routed = speech.phonemize(speech.plan("zh-en", CN), engines, model.tokenizer.vocab)
    expected = control[0]["phonemes"].replace("code review,", routed[1]["phonemes"])
    if expected != " ".join(part["phonemes"] for part in routed) or expected == control[0]["phonemes"]:
        raise ValueError("A/B inputs must differ only in the English pronunciation.")
    cases = [
        ("a-control", "整句交给中文发音器", CN, "听 code review。中文发音器保留了字母原串。", control),
        ("b-routed", "单独处理英文发音", CN, "中文部分保持原读法，英文用美式发音。", routed),
        ("c-trilingual", "从日语原文生成", JP, "留意 meeting 后的「で」，以及普通话的「确认」。",
         speech.phonemize(speech.plan("trilingual", JP), engines, model.tokenizer.vocab)),
        ("d-mixed", "照原话混读", "".join(s["text"] for s in MIXED),
         "保留中英日语序，指定「何時」读作「なんじ」。",
         speech.phonemize(speech.plan("segments", json.dumps(MIXED)), engines, model.tokenizer.vocab)),
    ]
    voice, speed = speech.DEFAULT_VOICE, 0.95
    clips = []
    for key, title, text, note, parts in cases:
        timed, pcm = speech.render(parts, model, voice, speed)
        name = f"{key}.wav"
        speech.save_wav(args.out / name, pcm)
        clips.append(dict(title=title, source=text, note=note, file=name, segments=timed))
    manifest = dict(voice=voice, speed=speed, sample_rate=24000, clips=clips)
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
