"""Skill behavior without an SDK, network, configuration, or a particular project layout."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree

from trilingual import __version__, convert
from trilingual.agent_tools import (
    trilingual_convert, trilingual_drill, trilingual_lint, trilingual_lookup, trilingual_speech,
)
from trilingual.drills import DRILLS
from trilingual.installer import install_skill
from trilingual.resources import resource_root

SAMPLE = "今日のミーティングで確認します。"


class AgentToolsTests(unittest.TestCase):
    def test_example_is_executable_in_each_view(self):
        response = trilingual_convert(SAMPLE)
        self.assertEqual(response["natural"], "今日の meeting で确认します。")
        self.assertEqual(response["ruby"], "今日の **meeting** で确认[quèrèn]します。")
        self.assertEqual(response["spoken"], "きょうの meeting で quèrèn します。")
        self.assertNotIn("tokens", response)
        self.assertTrue(trilingual_lint(response["natural"])["passed"])
        self.assertFalse(trilingual_lint("今日(jīnrì)のミーティング。")["passed"])
        root = resource_root()
        skill = root / "skills" / "trilingual"
        prompt = (root / "presets" / "system-prompt.trilingual.md").read_text(encoding="utf-8")
        recipes = (skill / "references" / "prompt-recipes.md").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"```text\n(.*?)```", recipes, re.S)[1], prompt)
        self.assertLessEqual(len(prompt), 1400)
        for text in (prompt, (skill / "SKILL.md").read_text(encoding="utf-8")):
            for view in ("natural", "ruby", "spoken"):
                self.assertIn(response[view], text)

    def test_conversion_options_and_word_ambiguity(self):
        result = trilingual_convert("職場で勉強する。", mixed="keep-ja", false_friends="semantic", include_tokens=True)
        self.assertEqual(result["natural"], "職場で学习する。")
        self.assertEqual(result["tokens"][0]["language"], "ja")
        unknown = trilingual_convert("モフモフズです。")
        self.assertTrue(unknown["warnings"])
        self.assertEqual(unknown["unresolved"], ["モフモフズ"])
        self.assertEqual(trilingual_lookup("今日")["entry"]["reading"], "きょう")
        self.assertFalse(trilingual_lookup("Unknown123")["found"])
        for word, alias in (("確認", "确认"), ("検討中", "检讨中")):
            self.assertEqual(trilingual_lookup(word), trilingual_lookup(alias))
        with self.assertRaises(ValueError):
            trilingual_convert("   ")

    def test_date_and_duration_readings(self):
        date = trilingual_convert("四月一日")
        self.assertEqual(date["spoken"], "sìyuè ついたち")
        self.assertEqual(date["warnings"], [])
        deadline = "四月一日中に確認します。"
        self.assertEqual(trilingual_convert(deadline)["spoken"], "sìyuè ついたち zhōng に quèrèn します。")
        self.assertIn('ja-JP">ついたち</lang>', trilingual_speech(deadline)["ssml"])
        self.assertEqual(trilingual_convert("四月一日中止")["spoken"], "sìyuè ついたち zhōngzhǐ")
        self.assertIn("いちにち", trilingual_convert("一日")["warnings"][0])
        self.assertEqual(trilingual_lookup("一日中")["entry"]["reading"], "いちにちじゅう")
        self.assertEqual(trilingual_convert("一日中雨でした。")["spoken"], "yīrìzhōng あめでした。")
        plan = trilingual_speech("一日中")
        self.assertEqual(plan["segments"][0]["lang"], "zh-CN")
        self.assertIn('zh-CN">一日中</lang>', plan["ssml"])

    def test_speech_and_drills(self):
        plan = trilingual_speech(SAMPLE, rate="90%")
        group = ElementTree.fromstring(plan["ssml"])[0]
        self.assertEqual(group.attrib["rate"], "90%")
        self.assertEqual([e.text for e in group], [s["text"] for s in plan["segments"]])
        self.assertEqual([s["lang"] for s in plan["segments"]],
                         ["ja-JP", "en-US", "ja-JP", "zh-CN", "ja-JP"])
        for item in DRILLS:
            cue = trilingual_drill(item.id)
            self.assertEqual(set(cue), {"exercise", "source", "level"})
            answer = trilingual_drill(item.id, reveal=True)
            self.assertEqual(answer["answer"]["natural"], convert(cue["source"]).natural)
        with self.assertRaises(ValueError):
            trilingual_drill("T0")

    def test_copy_is_independent_and_input_is_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            action, = install_skill("codex", project_dir=root / "新しい Project")
            tool = action.destination / "scripts" / "trilingual_tool.py"
            (root / "trilingual.py").write_text("raise AssertionError('shadowed')")
            command = [sys.executable, "-ISB", "-X", "utf8", str(tool)]

            def invoke(*args, text=None):
                return subprocess.run(
                    [*command, *args], cwd=root, input=text, capture_output=True, encoding="utf-8",
                )

            check = invoke("doctor")
            self.assertEqual(check.returncode, 0, check.stderr)
            info = json.loads(check.stdout)
            self.assertTrue(info["passed"])
            self.assertEqual(info["version"], __version__)
            original = '--help 確認 "quoted"\n今日のミーティングで確認します。'
            payload = json.loads(invoke("convert", "--format", "json", text=original).stdout)
            self.assertEqual(payload["source"], original)
            self.assertEqual(payload["rendered"], payload["natural"])
            self.assertTrue(payload["natural"].endswith("今日の meeting で确认します。"))
            failure = invoke("mcp")
            self.assertEqual(failure.returncode, 2)
            self.assertIn("optional SDK", failure.stderr)
            self.assertFalse(failure.stdout)


if __name__ == "__main__":
    unittest.main()
