"""Replay the documented Japanese drafts, independently of the host's translation."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from trilingual import convert, to_tts_segments
from trilingual.installer import install_skill


class TranslationSkillTests(unittest.TestCase):
    def test_readings_follow_the_chosen_japanese_verbs(self):
        # A translated clause can use a native verb. Source Japanese keeps its wording.
        for draft, mandarin in (
            ("テストが終わったら、結果を送ってください。", ["结果"]),
            ("テストが終了したら、結果を送ってください。", ["终了", "结果"]),
            ("テストが終了したら、結果を送信してください。", ["终了", "结果", "送信"]),
        ):
            with self.subTest(draft=draft):
                spans = to_tts_segments(draft)
                self.assertEqual([s.text for s in spans if s.bucket == "zh"], mandarin)
                self.assertEqual([s.text for s in spans if s.bucket == "en"], ["test"])

    def test_register_examples_keep_the_action_and_its_reading(self):
        # Vary the surrounding wording, leaving the required check unchanged.
        for draft in ("お支払いの前に、金額をご確認ください。", "払う前に、金額を確認してね。"):
            with self.subTest(draft=draft):
                spans = to_tts_segments(draft)
                self.assertEqual([s.text for s in spans if s.bucket == "zh"], ["金额", "确认"])
                result = convert(draft)
                self.assertEqual(result.spoken.count("quèrèn"), 1)
                self.assertIn("前に", result.natural)
        for draft, ending in (
            ("このファイルはまだ送信しないでください。", "まだ送信しないでください。"),
            ("このファイルはまだ送らないでください。", "まだ送らないでください。"),
            ("このファイル、まだ送らないでね！", "まだ送らないでね！"),
        ):
            with self.subTest(draft=draft):
                result = convert(draft)
                self.assertIn("file", result.natural)
                self.assertTrue(result.natural.endswith(ending))

    def test_register_readings_beyond_the_natural_view(self):
        # A correct-looking natural view can still hide an incorrect voice.
        for draft, spoken, spans in [
            ("カジュアルな服でいいよ！", "casual な fú でいいよ！",
             [("en", "casual"), ("ja", "な"), ("zh", "服"), ("ja", "でいいよ！")]),
            ("審査が終わったら", "shěnchá が終わったら",
             [("zh", "审查"), ("ja", "が終わったら")]),
            ("土曜日に", "tǔyào びに", [("zh", "土曜"), ("ja", "びに")]),
            ("受取人を確認してね。", "うけとり rén を quèrèn してね。",
             [("ja", "うけとり"), ("zh", "人"), ("ja", "を"), ("zh", "确认"), ("ja", "してね。")]),
        ]:
            with self.subTest(draft=draft):
                self.assertEqual(convert(draft).spoken, spoken)
                self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(draft)], spans)
        self.assertEqual(convert("服部さんの服").ruby, "服部さんの服[fú]")
        self.assertEqual(convert("カジュアルな服でいいよ！").natural, "casual な服でいいよ！")

    def test_installed_translation_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            action, = install_skill("codex", project_dir=Path(tmp) / "翻訳 project")
            self.assertEqual(action.status, "installed")
            skill = action.destination
            entry = (skill / "SKILL.md").read_text(encoding="utf-8")
            guide = "references/translation.md"
            self.assertIn(f"](./{guide})", entry)
            examples = (skill / guide).read_text(encoding="utf-8")
            tool = skill / "scripts/trilingual_tool.py"
            # The installed speech command must describe and emit the same readings.
            speech = [sys.executable, "-ISB", "-X", "utf8", str(tool), "ssml"]
            help_text = subprocess.check_output([*speech, "--help"], cwd=tmp, encoding="utf-8")
            self.assertIn("95%, 110%", " ".join(help_text.split()))
            segments = subprocess.check_output(
                [*speech, "--segments", "カジュアルな服でいいよ！"], cwd=tmp, encoding="utf-8",
            )
            self.assertEqual(
                [(s["bucket"], s["text"]) for s in json.loads(segments)],
                [("en", "casual"), ("ja", "な"), ("zh", "服"), ("ja", "でいいよ！")],
            )
            languages = set()
            views = set()

            # Columns are language, original, host draft, requested view, result.
            table = next(block for block in examples.split("\n\n") if block.startswith("| Source |"))
            cases = [
                [cell.strip() for cell in row.strip("|").split("|")]
                for row in table.splitlines()[2:]
            ]
            # These are alternate drafts for the same question under explicit audience cues.
            invitations = next(block for block in examples.split("\n\n") if block.startswith("| Audience |"))
            readings = {}
            for row in invitations.splitlines()[2:]:
                audience, draft, natural = (v.strip() for v in row.strip("|").split("|"))
                self.assertNotIn(audience, readings)
                self.assertTrue(natural.endswith("？"))
                readings[audience] = convert(draft).spoken
                cases.append(["zh", audience, draft, "natural", natural])
            self.assertEqual(len(readings), 3)
            self.assertIn("zhòushí", readings["Hosting a guest"])
            self.assertIn("ひるご fàn", readings["Asking a colleague"])
            self.assertIn("lunch、pizza", readings["Making plans with a close friend"])

            for language, original, draft, view, expected in cases:
                with self.subTest(source=original, view=view):
                    self.assertTrue(original)
                    if language == "ja":
                        self.assertEqual(draft, original)
                    result = subprocess.run(
                        [sys.executable, "-ISB", "-X", "utf8", str(tool), "convert", "--format", "json"],
                        input=draft, cwd=tmp, capture_output=True, encoding="utf-8", check=True,
                    )
                    conversion = json.loads(result.stdout)
                    self.assertEqual(conversion[view], expected)
                    self.assertEqual(conversion["stats"]["unresolved_tokens"], 0)
                    languages.add(language)
                    views.add(view)
            self.assertEqual(languages, {"zh", "en", "ja", "mixed"})
            self.assertEqual(views, {"natural", "ruby", "spoken"})
