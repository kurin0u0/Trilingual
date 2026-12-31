"""Replay the documented Japanese drafts, independently of the host's translation."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from trilingual import to_tts_segments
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
            languages = set()
            views = set()

            # Columns are language, original, host draft, requested view, result.
            table = next(block for block in examples.split("\n\n") if block.startswith("| Source |"))
            for row in table.splitlines()[2:]:
                language, original, draft, view, expected = (
                    cell.strip() for cell in row.strip("|").split("|")
                )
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
