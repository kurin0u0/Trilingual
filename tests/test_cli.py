"""End-to-end CLI and multi-agent skill installer tests."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from trilingual.cli import main


class CliTests(unittest.TestCase):
    def _run(self, argv: list[str]) -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(argv)
        return code, buf.getvalue()

    def test_convert_lookup_ssml_drill(self) -> None:
        code, out = self._run(["convert", "今日のミーティングを確認します。"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "今日の meeting を确认します。")

        code, out = self._run(["lookup", "勉強"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["category"], "false_friends")

        code, out = self._run(["ssml", "--segments", "今日のミーティングを確認する。"])
        self.assertEqual(code, 0)
        segs = json.loads(out)
        self.assertTrue(any(s["lang"] == "en-US" for s in segs))

        code, out = self._run(["drill", "--level", "basic", "--count", "2"])
        self.assertEqual(code, 0)
        self.assertIn("[B1]", out)
        self.assertIn("[B2]", out)
        self.assertNotIn("[B3]", out)

    def test_lint_exit_codes_and_json(self) -> None:
        code, out = self._run(["lint", "--json", "今日の meeting で schedule を确认します。"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["passed"])

        code, out = self._run(["lint", "--json", "今日(jīnrì)のミーティングを確認する。"])
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["passed"])

    def test_install_skill_dry_run_and_isolated_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            code, out = self._run(["install-skill", "--target", "all", "--scope", "project", "--project-dir", str(proj), "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("[planned]", out)
            self.assertFalse((proj / ".agents" / "skills" / "trilingual").exists())

            code, out = self._run(["install-skill", "--target", "all", "--scope", "project", "--project-dir", str(proj)])
            self.assertEqual(code, 0)
            self.assertTrue((proj / ".agents" / "skills" / "trilingual" / "SKILL.md").is_file())
            self.assertTrue((proj / ".claude" / "skills" / "trilingual" / "SKILL.md").is_file())
            self.assertTrue((proj / ".cursor" / "rules" / "trilingual.mdc").is_file())


if __name__ == "__main__":
    unittest.main()
