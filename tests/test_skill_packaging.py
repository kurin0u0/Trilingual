"""Contract test proving skills/trilingual/ runs standalone outside the repository."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from trilingual.installer import _SKILL_FILES

ROOT = Path(__file__).resolve().parents[1]
SKILL_SRC = ROOT / "skills" / "trilingual"


class StandaloneSkillPackagingTests(unittest.TestCase):
    def test_copied_skill_runs_completely_outside_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            isolated_skill = Path(tmp) / ".agents" / "skills" / "trilingual"
            shutil.copytree(SKILL_SRC, isolated_skill)
            self.assertEqual((isolated_skill / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
            tool = isolated_skill / "scripts" / "trilingual_tool.py"

            # A project with a same-named Python package must not shadow the Skill.
            other = Path(tmp) / ".agents" / "src" / "trilingual"
            other.mkdir(parents=True)
            (other / "__init__.py").write_text("raise AssertionError('wrong runtime')")

            def run(*args: str) -> str:
                return subprocess.check_output(
                    [sys.executable, "-I", str(tool), *args], cwd=tmp, encoding="utf-8"
                ).strip()

            help_text = run("--help")
            for cmd in ("eval", "serve", "install-skill"):
                self.assertNotIn(cmd, help_text)
            natural = run("convert", "今日のミーティングで計画を確認します。")
            self.assertEqual(natural, "今日の meeting で计划を确认します。")
            payload = json.loads(run("lint", "--json", natural))
            self.assertTrue(payload["passed"])
            self.assertGreaterEqual(payload["score"], 95)
            self.assertEqual(json.loads(run("lookup", "今日"))["category"], "jukujikun_kun")
            self.assertIn("きょう", run("ssml", "今日だ。"))
            self.assertIn("[B1]", run("drill", "--level", "basic", "--count", "1"))


class SkillSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.skill = self.root / "skills" / "trilingual"
        self.bundle = self.skill / "scripts" / "_bundle"
        self.script = self.root / "tools" / "skill" / "sync_skill.py"
        runtime = (
            item.removeprefix("scripts/_bundle/") for item in _SKILL_FILES
            if item.startswith("scripts/_bundle/")
        )
        for name in ("LICENSE", "tools/skill/sync_skill.py", *runtime):
            dest = self.root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, dest)

    def run_sync(self, *args: str, success: bool = True) -> str:
        result = subprocess.run(
            [sys.executable, "-I", str(self.script), *args], cwd=self.root,
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_manifest_only_and_license_drift(self) -> None:
        for name in ("src/trilingual/debug.py", "data/lexicons/notes.json"):
            (self.root / name).write_text("local")
        self.run_sync("--check", success=False)
        self.assertFalse(self.skill.exists())
        self.run_sync()
        expected = {name for name in _SKILL_FILES if name.startswith("scripts/_bundle/")}
        actual = {p.relative_to(self.skill).as_posix() for p in self.skill.rglob("*") if p.is_file()}
        self.assertEqual(actual, expected | {"LICENSE"})
        self.run_sync("--check")
        (self.skill / "LICENSE").write_text("stale")
        self.assertIn("LICENSE", self.run_sync("--check", success=False))
        self.run_sync()
        self.assertEqual((self.skill / "LICENSE").read_bytes(), (self.root / "LICENSE").read_bytes())

    def test_extras_are_preserved_and_reported_except_for_bytecode(self) -> None:
        self.run_sync()
        cache = self.bundle / "src" / "trilingual" / "__pycache__"
        cache.mkdir()
        (cache / "models.pyc").write_bytes(b"bytecode")
        self.run_sync("--check")
        notes = cache / "notes.md"
        notes.write_text("local")
        self.run_sync()
        self.assertEqual(notes.read_text(), "local")
        self.assertIn("notes.md", self.run_sync("--check", success=False))

    def test_unlisted_source_links_are_ignored_and_bundle_links_are_reported(self) -> None:
        link = self.root / "data" / "lexicons" / "extra.json"
        try:
            link.symlink_to(self.root / "LICENSE")
        except OSError as exc:
            self.skipTest(f"Symlinks unavailable: {exc}")
        self.run_sync()
        self.run_sync("--check")
        (self.bundle / "extra.pyc").symlink_to(self.root / "missing")
        self.assertIn("extra.pyc", self.run_sync("--check", success=False))

    def test_links_in_sources_or_destinations_block_the_entire_sync(self) -> None:
        self.run_sync()
        license_file = self.skill / "LICENSE"
        license_file.write_text("unchanged until all paths pass")
        for path in (
            self.root / "src" / "trilingual" / "__init__.py",
            self.root / "data" / "lexicons",
            self.bundle / "src" / "trilingual" / "cli.py",
            self.bundle / "data",
            self.skill / "scripts",
        ):
            with self.subTest(path=path):
                target = self.root / "outside"
                path.rename(target)
                try:
                    path.symlink_to(target, target_is_directory=target.is_dir())
                except OSError as exc:
                    self.skipTest(f"Symlinks unavailable: {exc}")
                self.run_sync("--check", success=False)
                self.run_sync(success=False)
                self.assertTrue(path.is_symlink())
                self.assertEqual(license_file.read_text(), "unchanged until all paths pass")
                path.unlink()
                target.rename(path)


if __name__ == "__main__":
    unittest.main()
