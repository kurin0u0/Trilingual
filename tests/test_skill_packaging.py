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
            isolated_skill = Path(tmp) / "trilingual"
            shutil.copytree(SKILL_SRC, isolated_skill)
            tool = isolated_skill / "scripts" / "trilingual_tool.py"

            # Execute from tmp with clean PYTHONPATH so repo src/ cannot be imported accidentally
            env = {"PATH": "/usr/bin:/bin:/usr/local/bin"}
            conv = subprocess.run(
                [sys.executable, str(tool), "convert", "今日のミーティングで計画を確認します。"],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(conv.stdout.strip(), "今日の meeting で计划を确认します。")

            lint_proc = subprocess.run(
                [sys.executable, str(tool), "lint", "--json", "今日の meeting で计划を确认します。"],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(lint_proc.stdout)
            self.assertTrue(payload["passed"])
            self.assertGreaterEqual(payload["score"], 95)


if __name__ == "__main__":
    unittest.main()
