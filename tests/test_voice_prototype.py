"""Local speech feasibility probe. Only the end-to-end test needs the optional model."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from tools.voice import synthesize as speech
from trilingual import ConvertOptions, to_tts_segments
from trilingual.agent_tools import trilingual_speech


class VoiceTests(unittest.TestCase):
    def test_trilingual_uses_speech_segments(self):
        for text in ("今日のミーティングで確認します。", "手紙と職場で", "モフモフズです。",
                     "信じる。", "今日はドキドキした。", "ググってみた。", "四月一日中に確認します。"):
            with self.subTest(text=text):
                legacy = [s.to_dict() for s in to_tts_segments(text)]
                self.assertEqual(speech.plan("trilingual", text, baseline=True), legacy)
                spans = speech.plan("trilingual", text)
                self.assertEqual([{k: s[k] for k in ("lang", "bucket", "text")} for s in spans], legacy)
                self.assertEqual("".join(s["surface"] for s in spans), text)

    def test_no_pinyin_or_fullwidth_english_leak(self):
        result = speech.plan("trilingual", "開発ＴＴＳで確認します。")
        self.assertEqual([(s["bucket"], s["text"]) for s in result],
                         [("zh", "开发"), ("en", "TTS"), ("ja", "で"), ("zh", "确认"), ("ja", "します。")])
        with self.assertRaises(ValueError):
            speech.plan("trilingual", "きょうの meeting で quèrèn します。")
        for txt in ("一日", "「一日」。", "（一日）"):
            self.assertIn("いちにち", speech.plan("trilingual", txt)[0]["warning"])

    def test_ordinary_mandarin_with_english(self):
        for text in ("我们先做 code review，再决定是否发布。", "我们先做ｃｏｄｅ　ｒｅｖｉｅｗ，再决定是否发布。"):
            result = speech.plan("zh-en", text)
            self.assertEqual([s["bucket"] for s in result], ["zh", "en", "zh"])
            self.assertEqual("".join(s["text"] for s in result), text.translate(speech.WIDTH))
        self.assertEqual(speech.plan("zh-en", "我们开会。")[0]["text"], "我们开会。")
        self.assertEqual(speech.plan("zh-en", "V2 test")[0]["text"], "V2 test")
        parts = speech.plan("zh-en", "用3D打印和GPT-4.1模型，don’t 念错。")
        self.assertEqual([s["text"].strip() for s in parts if s["bucket"] == "en"],
                         ["3D", "GPT-4.1", "don’t"])
        with self.assertRaises(ValueError):
            speech.plan("zh-en", "明天的 review は？")

    def test_mcp_and_cli_segments_keep_conversion_options(self):
        mcp = trilingual_speech("今日のミーティングで確認します。")
        self.assertEqual(speech.plan("segments", json.dumps(mcp)), mcp["segments"])
        for policy in ("split", "keep-ja", "literal-on"):
            rows = [s.to_dict() for s in to_tts_segments("朝ご飯", ConvertOptions(mixed=policy))]
            self.assertEqual(speech.plan("segments", json.dumps(rows)), rows)

    def test_reading_is_local_to_one_occurrence(self):
        data = [{"lang": "ja-JP", "text": "一日", "reading": "ついたち"},
                {"lang": "ja-JP", "text": "一日", "reading": "いちにち"},
                {"lang": "zh-CN", "text": "朝", "pinyin": "zhao1"}]
        parts = speech.plan("segments", json.dumps(data))
        calls = []

        def speak(text):
            calls.append(text)
            return "ab", None

        speech.phonemize(parts, {"ja": speak, "pinyin": speak}, {"a": 1, "b": 2})
        self.assertEqual(calls, ["ついたち", "いちにち", "zhao1"])
        self.assertEqual(parts[0]["text"], "一日")

    def test_invalid_or_inconsistent_input_stops_before_synthesis(self):
        for item in (None, [], "en", {"lang": "fr-FR", "text": "test"},
                     {"lang": "zh-CN", "text": "中文abc"}, {"lang": "en-US", "text": "か"},
                     {"lang": "zh-CN", "text": "确认", "pinyin": "que4"},
                     {"lang": "zh-CN", "text": "确认", "reading": "meeting"},
                     {"lang": "en-US", "text": "meeting", "bucket": "zh"},
                     {"lang": "ja-JP", "text": "。"}, {"lang": "en-US", "text": "[[foo]]"},
                     {"lang": "zh-CN", "text": "你", "lang_hint": "en-US"}):
            with self.subTest(item=item), self.assertRaises(ValueError):
                speech.plan("segments", json.dumps([item]))

    def test_unsupported_phonemes_fail_instead_of_losing_words(self):
        for symbols in (None, "", "?", "ab!"):
            with self.subTest(symbols=symbols), self.assertRaises(ValueError):
                speech.phonemize(speech.plan("zh-en", "hello"),
                                 {"en": lambda text: (symbols, None)}, {"a": 1, "b": 2})

    def test_wav_never_replaces_existing_files(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "speech.wav")
            speech.save_wav(path, b"\x10\x01" * 120)
            with self.assertRaises(FileExistsError):
                speech.save_wav(path, b"")
            with wave.open(str(path)) as stream:
                self.assertEqual(stream.getparams()[:4], (1, 2, 24000, 120))

    @unittest.skipUnless(os.getenv("TRILINGUAL_KOKORO_DIR"), "optional local voice model")
    def test_real_model(self):
        model = speech.load_model(Path(os.environ["TRILINGUAL_KOKORO_DIR"]))
        engines = speech.frontends()
        for source, text in (("trilingual", "今日のミーティングで確認します。"),
                             ("zh-en", "我们先做 code review，再决定是否发布。"),
                             ("segments", '[{"lang":"zh-CN","text":"朝","pinyin":"zhao1"},'
                                          '{"lang":"ja-JP","text":"はまだ","reading":"は まだ"}]')):
            with self.subTest(text=text):
                parts = speech.phonemize(speech.plan(source, text), engines, model.tokenizer.vocab)
                timed, pcm = speech.render(parts, model, speech.DEFAULT_VOICE, 0.95)
                self.assertGreater(len(pcm), 4800)
                self.assertEqual([s["text"] for s in timed], [s["text"] for s in parts])
                self.assertTrue(all(s["start_ms"] < s["end_ms"] for s in timed))
                self.assertTrue(all(a["end_ms"] <= b["start_ms"] for a, b in zip(timed, timed[1:])))
                if source == "segments":
                    self.assertIn("→", parts[0]["phonemes"])
                    self.assertTrue(parts[1]["phonemes"].startswith("βa "))
                else:
                    self.assertIn("ˈ", parts[1]["phonemes"])

    @unittest.skipUnless(os.getenv("TRILINGUAL_KOKORO_DIR"), "optional local voice model")
    def test_standard_examples_render_in_order(self):
        """Replay C01–C20 from plain text and conversion options, without manual readings."""
        table = Path(__file__).resolve().parents[1] / "docs/trilingual-standard/lld-astra.md"
        model = speech.load_model(Path(os.environ["TRILINGUAL_KOKORO_DIR"]))
        engines = speech.frontends()
        cases = []
        for row in table.read_text(encoding="utf-8").splitlines():
            if not row.startswith("| C") or not row[3:5].isdigit():
                continue
            case, text, config = [field.strip() for field in row.split("|")[1:4]]
            cases.append(case)
            with self.subTest(case=case):
                fields = config.strip("`").split()
                opts = ConvertOptions(**dict(f.split("=") for f in fields if "=" in f))
                spans = speech.plan("trilingual", text, options=opts)
                if case == "C10":  # 朝ご飯, morning
                    self.assertEqual(spans[0]["text"], "朝")
                    self.assertEqual(spans[0]["terms"][0]["pinyin"], "zhāo")
                if case == "C14":  # first day of the month
                    self.assertEqual(spans[0]["text"], "ついたち")
                    self.assertIn("warning", spans[0])
                parts = speech.phonemize(spans, engines, model.tokenizer.vocab)
                timed, _ = speech.render(parts, model, speech.DEFAULT_VOICE, 0.95)
                self.assertEqual([s["text"] for s in timed], [s["text"] for s in spans])
                self.assertTrue(all(a["end_ms"] <= b["start_ms"] for a, b in zip(timed, timed[1:])))
        self.assertEqual(cases, [f"C{i:02d}" for i in range(1, 21)])
