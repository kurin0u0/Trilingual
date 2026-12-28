"""Regression tests for the installer. All writes use disposable directories."""

from __future__ import annotations

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from trilingual.cli import main
from trilingual.installer import install_skill
from trilingual.resources import resource_root


class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve()
        self.skill = self.project / ".agents" / "skills" / "trilingual"
        self.rule = self.project / ".cursor" / "rules" / "trilingual.mdc"

    def test_default_and_explicit_upgrade(self) -> None:
        self.skill.mkdir(parents=True)
        custom = self.skill / "notes.md"
        custom.write_text("private notes")
        entry = self.skill / "SKILL.md"
        self.rule.parent.mkdir(parents=True)
        for target, path in [("codex", entry), ("cursor", self.rule)]:
            with self.subTest(target=target):
                path.write_text("custom")
                for dry_run in (True, False):
                    (action,) = install_skill(target, project_dir=self.project, dry_run=dry_run)
                    self.assertEqual(action.status, "skipped")
                args = ["install-skill", "--project-dir", str(self.project), "--target", target]
                for flags, status in [
                    ([], "skipped"),
                    (["--no-overwrite"], "skipped"),
                    (["--overwrite", "--dry-run"], "planned"),
                    (["--overwrite"], "installed"),
                ]:
                    with redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(main(args + flags), 0)
                    self.assertIn(f"[{status}]", out.getvalue())
                    if status != "installed":
                        self.assertEqual(path.read_text(), "custom")
                expected = action.source / "SKILL.md" if target == "codex" else action.source
                self.assertEqual(path.read_bytes(), expected.read_bytes())
                self.assertEqual(custom.read_text(), "private notes")

    def test_native_gemini_and_cursor_skills_are_opt_in(self) -> None:
        home = self.project / "user home"
        project = self.project / "sample project"
        with patch.object(Path, "home", return_value=home):
            for scope, base in (("project", project), ("user", home)):
                with self.subTest(scope=scope):
                    actions = install_skill("all", scope=scope, project_dir=project)
                    self.assertEqual(len(actions), 3)
                    self.assertFalse((base / ".gemini" / "skills").exists())
                    self.assertFalse((base / ".cursor" / "skills").exists())
            self.assertTrue((project / ".cursor" / "rules" / "trilingual.mdc").is_file())
            self.assertTrue((home / ".gemini" / "config" / "skills" / "trilingual" / "SKILL.md").is_file())

    def test_explicit_native_skill_targets_in_both_scopes(self) -> None:
        home = self.project / "user home"
        project = self.project / "sample project"
        with patch.object(Path, "home", return_value=home):
            for target, folder in (("gemini", ".gemini"), ("cursor-skill", ".cursor")):
                for scope, base in (("project", project), ("user", home)):
                    with self.subTest(target=target, scope=scope):
                        dest = base / folder / "skills" / "trilingual"
                        args = [
                            "install-skill", "--target", target, "--scope", scope,
                            "--project-dir", str(project),
                        ]
                        with redirect_stdout(io.StringIO()) as out:
                            self.assertEqual(main([*args, "--dry-run"]), 0)
                        self.assertIn(f"[planned] {target} (skill_dir): {dest}", out.getvalue())
                        self.assertFalse((base / folder).exists())
                        with redirect_stdout(io.StringIO()) as out:
                            self.assertEqual(main(args), 0)
                        self.assertIn(f"[installed] {target} (skill_dir): {dest}", out.getvalue())
                        self.assertTrue((dest / "SKILL.md").is_file())
                        scripts = dest / "scripts"
                        self.assertTrue((scripts / "trilingual_tool.py").is_file())
                        self.assertTrue((scripts / "_bundle" / "src" / "trilingual" / "cli.py").is_file())
                        (retry,) = install_skill(target, scope=scope, project_dir=project)
                        self.assertEqual(retry.status, "skipped")
            for base in (project, home):
                self.assertFalse((base / ".cursor" / "rules").exists())
                self.assertFalse((base / ".gemini" / "config").exists())

    def test_user_scope_never_writes_cursor_project_rules(self) -> None:
        home = self.project / "home"
        with patch.object(Path, "home", return_value=home):
            actions = install_skill("all", scope="user", project_dir=self.project)
            self.assertEqual({a.target for a in actions}, {"antigravity", "codex", "claude"})
            for action in actions:
                self.assertTrue(action.destination.is_relative_to(home))
                self.assertTrue((action.destination / "SKILL.md").is_file())
            existing = actions[0].destination / "SKILL.md"
            existing.write_text("custom")
            retry = install_skill("all", scope="user", project_dir=self.project)
            self.assertEqual([a.status for a in retry], ["skipped"] * 3)
            self.assertEqual(existing.read_text(), "custom")
            with self.assertRaisesRegex(ValueError, "Cursor"):
                install_skill("cursor", scope="user", project_dir=self.project)
        self.assertFalse((self.project / ".cursor").exists())

    def test_install_does_not_distribute_local_files_from_the_checkout(self) -> None:
        source = self.project / "checkout"
        skill = source / "skills" / "trilingual"
        shutil.copytree(resource_root() / "skills" / "trilingual", skill)
        (skill / "notes.md").write_text("source notes")
        (skill / "references" / "draft.md").write_text("draft")
        self.skill.mkdir(parents=True)
        (self.skill / "notes.md").write_text("personal notes")
        with patch("trilingual.installer.resource_root", return_value=source):
            (action,) = install_skill("codex", project_dir=self.project, overwrite=True)
        self.assertEqual(action.status, "installed")
        self.assertEqual((self.skill / "notes.md").read_text(), "personal notes")
        self.assertFalse((self.skill / "references" / "draft.md").exists())

    def test_symlink_conflict_skips_entire_target_even_on_upgrade(self) -> None:
        other = self.project / "other"
        other.mkdir()
        self.skill.mkdir(parents=True)
        self.rule.parent.mkdir(parents=True)
        notes = other / "notes.md"
        notes.write_text("keep")
        try:
            (self.skill / "scripts").symlink_to(other, target_is_directory=True)
            (self.project / ".claude").symlink_to(other, target_is_directory=True)
            self.rule.symlink_to(notes)
        except OSError as exc:
            self.skipTest(f"Symlinks unavailable: {exc}")
        for dry_run in (True, False):
            actions = install_skill("all", project_dir=self.project, overwrite=True, dry_run=dry_run)
            self.assertEqual([a.status for a in actions], ["skipped"] * 3)
        self.assertFalse((self.skill / "SKILL.md").exists())
        self.assertEqual(list(other.iterdir()), [notes])
        self.assertEqual(notes.read_text(), "keep")

    def test_path_type_conflicts_are_not_silently_replaced(self) -> None:
        self.skill.mkdir(parents=True)
        wrong_type = self.skill / "references"
        wrong_type.write_text("keep")
        self.rule.mkdir(parents=True)
        for target in ("codex", "cursor"):
            (action,) = install_skill(target, project_dir=self.project, overwrite=True)
            self.assertEqual(action.status, "skipped")
        self.assertEqual(wrong_type.read_text(), "keep")
        self.assertFalse((self.skill / "SKILL.md").exists())
        self.assertEqual(list(self.rule.iterdir()), [])

    def test_rule_upgrade_preserves_hard_linked_content(self) -> None:
        other = self.project / "other"
        other.write_text("keep")
        self.rule.parent.mkdir(parents=True)
        try:
            self.rule.hardlink_to(other)
        except OSError as exc:
            self.skipTest(f"Hard links unavailable: {exc}")
        (action,) = install_skill("cursor", project_dir=self.project, overwrite=True)
        self.assertEqual(action.status, "installed")
        self.assertEqual(self.rule.read_bytes(), action.source.read_bytes())
        self.assertEqual(other.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
