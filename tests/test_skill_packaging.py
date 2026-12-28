"""Contract test proving skills/trilingual/ runs standalone outside the repository."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_SRC = ROOT / "skills" / "trilingual"


class StandaloneSkillPackagingTests(unittest.TestCase):
    def test_copied_skill_runs_completely_outside_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            isolated_skill = Path(tmp) / ".agents" / "skills" / "trilingual"
            shutil.copytree(SKILL_SRC, isolated_skill)
            tool = isolated_skill / "scripts" / "trilingual_tool.py"

            # A project with a same-named Python package must not shadow the Skill.
            other = Path(tmp) / ".agents" / "src" / "trilingual"
            other.mkdir(parents=True)
            (other / "__init__.py").write_text("raise AssertionError('wrong runtime')")

            def run(*args: str) -> str:
                return subprocess.check_output(
                    [sys.executable, "-I", str(tool), *args], cwd=tmp, encoding="utf-8"
                ).strip()

            natural = run("convert", "今日のミーティングで計画を確認します。")
            self.assertEqual(natural, "今日の meeting で计划を确认します。")
            payload = json.loads(run("lint", "--json", natural))
            self.assertTrue(payload["passed"])
            self.assertGreaterEqual(payload["score"], 95)
            self.assertEqual(json.loads(run("lookup", "今日"))["category"], "jukujikun_kun")
            self.assertIn("きょう", run("ssml", "今日だ。"))
            self.assertIn("[B1]", run("drill", "--level", "basic", "--count", "1"))


if __name__ == "__main__":
    unittest.main()
