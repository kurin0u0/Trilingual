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

    def test_ssml_help_displays_rates_and_readings(self):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit) as ctx:
            main(["ssml", "--help"])
        self.assertEqual(ctx.exception.code, 0)
        for literal in ("95%", "110%", "--readings", "--segments"):
            self.assertIn(literal, out.getvalue())
        self.assertNotIn("%%", out.getvalue())

    def test_speech_readings_are_opt_in_and_preserve_source_positions(self) -> None:
        text = "  今日のＡＳＲは完了しました。"
        code, out = self._run(["ssml", "--readings", text])
        self.assertEqual(code, 0)
        plan = json.loads(out)
        self.assertEqual(plan[1]["source_start"], 5)
        self.assertEqual(plan[1]["reading"], "A-S-R")
        self.assertEqual(plan[3]["terms"][0]["pinyin"], "wánliǎo")
        self.assertEqual("".join(p["surface"] for p in plan), text)
        _, out = self._run(["ssml", "--segments", "完了"])
        self.assertEqual(json.loads(out), [{"lang": "zh-CN", "bucket": "zh", "text": "完了"}])

    def test_reading_offsets_preserve_crlf_and_lone_cr(self):
        text = "明日\r\nPDFは来る？\r"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "example.txt")
            path.write_bytes(text.encode())
            code, out = self._run(["ssml", "--readings", "--file", str(path)])
        self.assertEqual(code, 0)
        plan = json.loads(out)
        self.assertEqual("".join(p["surface"] for p in plan), text)
        for span in plan:
            self.assertEqual(text[span["source_start"]:span["source_end"]], span["surface"])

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
