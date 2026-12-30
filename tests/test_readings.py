"""Automatic speech decisions and their boundaries. Dry plans need no voice packages."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.voice import synthesize as speech
from trilingual import ConvertOptions, Lexicon, to_reading_plan, to_tts_segments


class ReadingTests(unittest.TestCase):
    def test_merged_words_offsets_and_json_round_trip(self):
        text = "  今日のＡＳＲで確認、完了しました。"
        spans = to_reading_plan(text)
        self.assertEqual("".join(s["surface"] for s in spans), text)
        for s in spans:
            self.assertEqual(text[s["source_start"]:s["source_end"]], s["surface"])
        self.assertEqual(spans[1]["reading"], "A-S-R")
        self.assertEqual(spans[3]["terms"], [
            {"start": 0, "text": "确认", "pinyin": "quèrèn"},
            {"start": 3, "text": "完了", "pinyin": "wánliǎo"},
        ])
        self.assertEqual(speech.plan("segments", json.dumps(spans)), spans)
        self.assertEqual(set(to_tts_segments("確認")[0].to_dict()), {"text", "lang", "bucket"})

    def test_conversion_policies_and_word_readings(self):
        self.assertEqual(to_reading_plan("朝ご飯")[0]["text"], "あさご")
        literal = to_reading_plan("朝ご飯", ConvertOptions(mixed="literal-on"))
        self.assertEqual(literal[0]["terms"][0]["pinyin"], "zhāo")
        semantic = to_reading_plan("職場で勉強する。", ConvertOptions(
            mixed="keep-ja", false_friends="semantic", script="shinjitai"))
        self.assertEqual(semantic[0]["text"], "しょくばで")
        self.assertEqual(semantic[1]["terms"][0]["pinyin"], "xuéxí")
        self.assertNotIn("terms", to_reading_plan("銀行")[0])
        self.assertEqual(to_reading_plan("パソコン")[0]["reading"], "P-C")
        self.assertEqual(to_reading_plan("パソコン", ConvertOptions(wasei="literal"))[0]["text"],
                         "personal computer")

    def test_custom_lexicon(self):
        with TemporaryDirectory() as folder:
            path = Path(folder, "extra.json")
            extra = {"surface": "銀行", "zh_simp": "银行", "pinyin": "yínháng", "reading": "ぎんこう"}
            path.write_text(json.dumps({"kango_onyomi": [extra]}), encoding="utf-8")
            lex = Lexicon.load(override_path=path)
        self.assertEqual(to_reading_plan("銀行", lexicon=lex)[0]["terms"][0]["pinyin"], "yínháng")
        lex.mixed_readings["職場"]["parts"].pop()
        with self.assertRaisesRegex(ValueError, "source"):
            to_reading_plan("職場で確認", lexicon=lex)

    def test_mandarin_and_english_do_not_use_japanese_compounds(self):
        spans = speech.plan("auto", "我还要去银行还款，工作做完了。")
        self.assertEqual(spans[0]["terms"], [{"start": 6, "text": "还", "pinyin": "huán"}])
        self.assertNotIn("terms", speech.plan("auto", "我已经做完了。")[0])
        mixed = speech.plan("auto", "我觉得我还得去银行还款。")[0]
        self.assertEqual([t["pinyin"] for t in mixed["terms"]], ["děi", "huán"])
        self.assertEqual(speech.plan("auto", "归还图书。")[0]["terms"][0]["start"], 1)
        self.assertEqual(speech.plan("auto", "今天我们测试 ＡＳＲ 模型。")[1]["reading"].strip(), "A-S-R")
        sentence = "NASA ASR TTS SOX SOS Ａ．Ｐ．Ｉ． ASR2 MyASR"
        row = speech.plan("zh-en", sentence)[0]
        self.assertEqual(row["reading"], "NASA A-S-R T-T-S SOX S-O-S A-P-I. ASR2 MyASR")
        self.assertIn("SOX", row["warning"])
        self.assertEqual(row["surface"], sentence)

    def test_particles_at_language_switches(self):
        for text in ("ミーティングはまだです。", "確認はまだです。", "Ａ．Ｓ．Ｒ．はまだです。"):
            self.assertEqual(speech.plan("auto", text)[-1]["reading"], "は まだです。")
        for text in ("はまだです。", "ASR。はまだです。", "ASRはまださんです。", "ASRへや",
                     "ASRはじめます。", "はなをみる。"):
            self.assertNotIn("reading", to_reading_plan(text)[-1])
        for text in ("駅へいこう。", "会社へはいります。", "会社へは行きません。"):
            self.assertTrue(to_reading_plan(text)[-1]["reading"].startswith("エ "))

    def test_day_and_time_are_local_to_the_occurrence(self):
        day = to_reading_plan("四月一日は、一日だけ休みます。")
        self.assertEqual(day[-1]["text"], "ついたちは、いちにちだけ休みます。")
        self.assertEqual(to_reading_plan("一日中雨でした。")[0]["terms"][0]["pinyin"], "yīrìzhōng")
        self.assertEqual(to_reading_plan("あと一日で完成します。")[0]["text"], "あといちにちで")
        clock = speech.plan("auto", "明天的 code review は何時ですか？")
        self.assertEqual([s["bucket"] for s in clock], ["zh", "en", "ja"])
        self.assertEqual(clock[-1]["reading"], "は ナンジですか？")
        self.assertEqual(to_reading_plan("何時も")[0]["text"], "いつも")

    def test_explicit_readings_even_if_equal_to_text(self):
        spans = to_reading_plan("完了しました。")
        spans[0]["pinyin"] = "wan2 le5"
        spans.extend([{"lang": "en-US", "text": "ASR", "reading": "ASR"},
                      {"lang": "ja-JP", "text": "はまだです。", "reading": "はまだです。"},
                      {"lang": "en-US", "text": "ASR"}])
        plan = speech.plan("segments", json.dumps(spans))
        self.assertNotIn("terms", plan[0])
        self.assertEqual(plan[0]["pinyin"], "wan2 le5")
        self.assertEqual([x["reading"] for x in plan[2:]], ["ASR", "はまだです。", "A-S-R"])

    def test_clock_before_start_and_end_stays_in_japanese(self):
        for text in ("会議は何時に始まりますか？", "meeting は何時に終わりますか？",
                     "授業は何時にはじまりますか？", "何時に開始しますか？", "何時に出発しますか？",
                     "会議は何時になりますか？", "何時に帰る？", "meeting は何時です？",
                     "ミーティングは何時でしたか？"):
            plan = to_reading_plan(text)
            self.assertEqual("".join(s["surface"] for s in plan), text)
            self.assertTrue(any("ナンジ" in s["text"] and s["bucket"] == "ja" for s in plan))
        for text in ("何時もありがとう。", "何時になく", "何時にか", "何時までも"):
            self.assertEqual(to_reading_plan(text)[0]["text"], text.replace("何時", "いつ"))

    def test_curly_contractions_keep_text_and_source_positions(self):
        for text in ("今日は don’t worry。", "明日は I can’t swim。", "今は ＤＯＮ’Ｔ stop。"):
            plans = [to_reading_plan(t) for t in (text, text.replace("’", "'"))]
            self.assertEqual([r["text"] for r in plans[0]], [r["text"] for r in plans[1]])
            self.assertEqual("".join(r["surface"] for r in plans[0]), text)
            for row in plans[0]:
                self.assertEqual(text[row["source_start"]:row["source_end"]], row["surface"])
        self.assertEqual(to_tts_segments("今日は don’t worry。")[-1].text, "don’ t worry。")
        self.assertEqual(to_reading_plan("今日は don’t worry。")[-1]["text"], "don't worry。")

    def test_casual_clock_and_topic_after_language_switch(self):
        for text in ("会議は何時でしょうか？", "バスは何時だっけ？", "今は何時だった？",
                     "何時なの？", "何時だ？"):
            plan = to_reading_plan(text)
            self.assertIn("ナンジ", plan[-1]["text"])
            self.assertEqual("".join(s["surface"] for s in plan), text)
        for text in ("何時でも", "何時だって"):
            self.assertEqual(to_reading_plan(text)[0]["text"], text.replace("何時", "いつ"))
        self.assertFalse(any("ナンジ" in s["text"] for s in to_reading_plan("何時間ですか？")))
        for text, want in (("会議は今朝です。", "わ けさです。"), ("テストはどれ？", "わ どれ？")):
            self.assertEqual(to_reading_plan(text)[-1]["reading"], want)
        self.assertNotIn("reading", to_reading_plan("はどれ？")[-1])
        given = [dict(lang="en-US", text="test"), dict(lang="ja-JP", text="はどれ？", reading="ハドレ？")]
        self.assertEqual(speech.plan("segments", json.dumps(given))[-1]["reading"], "ハドレ？")

    def test_mandarin_demonstratives_before_an_english_word(self):
        for word in ("这个", "那个", "这些", "那些", "那四个",
                     *("这" + n + "个" for n in "一二两三四五六七八九十")):
            text = word + " IP はまだ使えますか？"
            parts = speech.plan("auto", text)
            self.assertEqual([r["bucket"] for r in parts], ["zh", "en", "ja"])
            self.assertEqual(parts[0]["text"].strip(), word)
            self.assertEqual("".join(r["surface"] for r in parts), text)
            self.assertNotIn("warning", parts[0])

        # A lexicon match can leave an unknown character on either side.
        for word, term, pinyin, start in (("这三个", "三个", "sāngè", 1), ("这一个", "这一", "zhèyī", 0)):
            with TemporaryDirectory() as folder:
                path = Path(folder, "extra.json")
                extra = {"surface": term, "zh_simp": term, "pinyin": pinyin}
                path.write_text(json.dumps({"kango_onyomi": [extra]}), encoding="utf-8")
                lex = Lexicon.load(override_path=path)
            spans = to_reading_plan(word + " IP はどれ？", lexicon=lex)
            self.assertEqual([r["bucket"] for r in spans], ["zh", "en", "ja"])
            self.assertEqual(spans[0]["text"].strip(), word)
            self.assertEqual(spans[0]["terms"], [{"start": start, "text": term, "pinyin": pinyin}])

    def test_mandarin_evening_before_kana(self):
        for time in ("昨晚", "今晚", "昨天晚上"):
            row = to_reading_plan(time + "の concert は楽しかった。")[0]
            self.assertEqual((row["bucket"], row["text"]), ("zh", time))
            self.assertNotIn("warning", row)

    def test_topic_particle_and_standalone_interjection(self):
        for text in ("会議は？", "明日のテストは？", "GPU は？"):
            self.assertEqual(to_reading_plan(text)[-1]["reading"], "わ？")
        for text in ("は？", "会議。は？", "はじめは？", "PC はな？"):
            self.assertNotIn("reading", to_reading_plan(text)[-1])
        explicit = [dict(lang="zh-CN", text="预约"), dict(lang="ja-JP", text="は？", reading="は？")]
        self.assertEqual(speech.plan("segments", json.dumps(explicit))[-1]["reading"], "は？")

    def test_negative_need_after_a_foreign_noun(self):
        for text, expected in (("チケットはいらない。", "は いらない。"),
                               ("メールはいりません。", "は いりません。"),
                               ("確認はいらない。", "は いらない。"),
                               ("ミーティングの予約はいらないよ。", "は いらないよ。"),
                               ("予約はいりません。", "は いりません。"),
                               ("coffee はいらなかった。", "は いらなかった。")):
            plan = to_reading_plan(text)
            self.assertEqual(plan[-1]["reading"], expected)
            self.assertIn("入る", plan[-1]["warning"])
            self.assertEqual("".join(s["surface"] for s in plan), text)
        for text in ("ホテルにはいらない。", "チケットがはいらない。", "PC。はいらない。",
                     "箱にはいらないよ。", "はいらない。", "PC はいります。"):
            self.assertNotIn("reading", to_reading_plan(text)[-1])
        custom = [dict(lang="en-US", text="box"), dict(lang="ja-JP", text="はいらない。", reading="入らない。")]
        self.assertEqual(speech.plan("segments", json.dumps(custom))[-1]["reading"], "入らない。")

    def test_bad_annotations_are_rejected(self):
        term = {"start": 0, "text": "完了", "pinyin": "wánliǎo"}
        for terms in ([], [None], [term, term], [dict(term, start=-1)], [dict(term, start=True)],
                      [dict(term, pinyin="hello!")], [dict(term, text="完成")]):
            with self.subTest(terms=terms), self.assertRaises(ValueError):
                speech.plan("segments", json.dumps([dict(lang="zh-CN", text="完了", terms=terms)]))
        with self.assertRaises(ValueError):
            speech.plan("segments", json.dumps([dict(lang="en-US", text="ASR", terms=[term])]))

    @unittest.skipUnless(os.getenv("TRILINGUAL_KOKORO_DIR"), "optional local voice dependencies")
    def test_actual_phonemes_at_switches(self):
        speech.disable_telemetry()
        from kokoro_onnx.config import DEFAULT_VOCAB
        engines = speech.frontends()

        def phones(text):
            inputs = speech.plan("auto", text)
            return " ".join(x["phonemes"] for x in speech.phonemize(inputs, engines, DEFAULT_VOCAB))

        self.assertIn("xai↗", phones("我还要去银行还款。"))
        self.assertIn("xwa↗n", phones("我还要去银行还款。"))
        self.assertIn("tei↓", phones("我还得去银行还款。"))
        self.assertIn("wa↗n lɤ", phones("我做完了。"))
        self.assertIn("wa↗nljau↓", phones("今日のテストは完了しました。"))
        self.assertIn("ˈAˈɛsˈɑɹ", phones("今天我们测试 ASR 模型。"))
        self.assertIn("βaiɾanai", phones("チケットはいらない。"))
        self.assertIn("βaiɾanai", phones("確認はいらない。"))
        self.assertIn("βaiɾʲi", phones("予約はいりません。"))
        for text in ("今日は don’t worry。", "明日は I can’t swim。"):
            self.assertEqual(phones(text), phones(text.replace("’", "'")))
        self.assertIn("βa?", phones("会議は？"))
        self.assertRegex(phones("バスは何時だっけ？"), r"βa na[ɲɴ] *ʥi")
        self.assertRegex(phones("会議は今朝です。"), r"βa kesa")
        self.assertIn("βa doɾe?", phones("テストはどれ？"))
        self.assertIn("wa", phones("昨晚の concert は楽しかった。"))
        for word in ("这个", "这一个", "这三个", "那四个"):
            self.assertIn("pˈi", phones(word + " IP はまだ使えますか？"))
        self.assertIn("βa?", phones("明日のテストは？"))
        self.assertEqual(phones("は？"), "ha?")
        self.assertIn("βaiɾʲi", phones("メールはいりません。"))
        self.assertIn("βa mada", phones("ミーティングはまだです。"))
        self.assertIn("hamada", phones("はまださんです。"))
        self.assertIn("e hai", phones("会社へはいります。"))
        self.assertIn("e βa", phones("会社へは行きません。"))
        self.assertIn("maseɴ", phones("会社へは行きません。"))
        self.assertIn("tˈɛst o", phones("テストをします。"))
        self.assertRegex(phones("会議は何時に始まりますか？"), r"βa na[ɲɴ] *ʥi")
        self.assertIn("naɲʥi", phones("明天的 code review は何時ですか？"))
        with self.assertRaises(ValueError):
            speech.numbered_pinyin("确认", "wánliǎo")
