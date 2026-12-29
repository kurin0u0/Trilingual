"""Render paired WAVs from plain text, without supplying any pronunciation hints."""

import argparse
import json
from pathlib import Path

import synthesize as speech

# Titles and listening cues are display metadata only.
CASES = (
    ("repay", "同一句里的两个「还」", "我还要去银行还款。", "还",
     "前一个表示还有事要做，后一个表示归还。听第二个字音有没有变化。", "hái · huán"),
    ("asr", "英文缩写", "今天我们测试 ＡＳＲ 模型。", "ＡＳＲ",
     "留意「测试」后面能否听清三个英文字母。原文用的是全角字母。", "A · S · R"),
    ("particle", "英语后面的日语助词", "今日のミーティングはまだです。", "は",
     "听 meeting 后面。这里的「は」是助词，「まだ」表示还没开始。", "wa mada"),
    ("complete", "词库里的整词读音", "今日のテストは完了しました。", "完了",
     "听 test 之后的「完了」。这个词在 Trilingual 词库里表示完成。", "wánliǎo"),
    ("day", "日期和时长", "今年の四月一日は、一日だけ休みます。", "一日",
     "第一个「一日」指四月一号，第二个表示只休一天。留意后半句。", "ついたち · いちにち"),
    ("time", "一句话切换三种语言", "明天的 code review は何時ですか？", "何時",
     "听 code review 后面的提问。这里问的是几点，「何時」应该连起来读。", "なんじ"),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New directory for clips and manifest")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    model, engines = speech.load_model(args.models), speech.frontends()
    voice, speed = speech.DEFAULT_VOICE, 0.95
    pairs = []
    for key, title, text, focus, note, decision in CASES:
        pair = dict(title=title, source=text, focus=focus, note=note)
        previous = None
        for version in ("before", "after"):
            spans = speech.plan("auto", text, baseline=version == "before")
            parts = speech.phonemize(spans, engines, model.tokenizer.vocab)
            phones = " ".join(p["phonemes"] for p in parts)
            if phones == previous:
                raise ValueError(f"Expected a change of pronunciation for {key}.")
            previous = phones
            timed, pcm = speech.render(parts, model, voice, speed)
            filename = f"{key}-{version}.wav"
            speech.save_wav(args.out / filename, pcm)
            pair[version] = dict(file=filename, segments=timed)
        pair["after"]["decision"] = decision
        pairs.append(pair)
    manifest = dict(voice=voice, speed=speed, sample_rate=24000, pairs=pairs)
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
