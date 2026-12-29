"""Exercise independent Git worktrees using only a disposable local remote."""

import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "tools/repo/start_work.py"


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", repo, *args], check=True, capture_output=True, text=True
    ).stdout.strip()


class StartWorkTests(unittest.TestCase):
    def setUp(self):
        # Never let a calling hook or IDE redirect the fixture into a real checkout.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        clean = patch.dict(os.environ, env, clear=True)
        clean.start()
        self.addCleanup(clean.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.remote = self.root / "upstream"
        self.repo = self.root / "my project"
        git(self.root, "init", "-b", "main", str(self.remote))
        git(self.remote, "config", "user.name", "Test")
        git(self.remote, "config", "user.email", "test@example.com")
        (self.remote / "shared").write_text("base")
        git(self.remote, "add", "shared")
        git(self.remote, "commit", "-m", "base")
        git(self.root, "clone", str(self.remote), str(self.repo))
        (self.remote / "shared").write_text("latest")
        git(self.remote, "commit", "-am", "update")

    def start(self, branch, repo=None):
        return subprocess.run([sys.executable, SCRIPT, branch], cwd=repo or self.repo,
                              capture_output=True, text=True)

    def test_parallel_writers_do_not_touch_the_original_checkout(self):
        original = git(self.repo, "rev-parse", "HEAD")
        (self.repo / "shared").write_text("staged")
        git(self.repo, "add", "shared")
        (self.repo / "shared").write_text("unstaged")
        branches = ["feat/31-a-astra", "feat/32-b-astra"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(self.start, branches))
        for branch, result in zip(branches, results):
            self.assertEqual(result.returncode, 0, result.stderr)
            work = Path(result.stdout.strip())
            self.assertEqual(work.parent, self.repo.parent)
            self.assertEqual(git(work, "branch", "--show-current"), branch)
            self.assertEqual(git(work, "rev-parse", "HEAD"), git(self.remote, "rev-parse", "HEAD"))
            self.assertEqual((work / "shared").read_text(), "latest")
            (work / "shared").write_text(branch)
            git(work, "add", "shared")
        for branch, result in zip(branches, results):
            self.assertEqual(git(result.stdout.strip(), "show", ":shared"), branch)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), original)
        self.assertEqual(git(self.repo, "branch", "--show-current"), "main")
        self.assertEqual(git(self.repo, "show", ":shared"), "staged")
        self.assertEqual((self.repo / "shared").read_text(), "unstaged")
        self.assertEqual(git(self.remote, "branch", "--format=%(refname:short)"), "main")

    def test_rejects_existing_branches_and_directories(self):
        git(self.remote, "branch", "feat/31-remote-astra")
        git(self.repo, "branch", "fix/32-local-astra")
        reserved = self.root / "my project-feat-33-draft-astra"
        reserved.mkdir()
        before = git(self.repo, "branch", "-v")
        for name in ["feat/31-remote-astra", "fix/32-local-astra", "feat/33-draft-astra",
                     "main", "feat/../bad", "-B", "fix/34-no-suffix/extra"]:
            with self.subTest(name=name):
                self.assertNotEqual(self.start(name).returncode, 0)
        self.assertEqual(git(self.repo, "branch", "-v"), before)
        self.assertEqual(list(reserved.iterdir()), [])

    def test_unreachable_origin_never_uses_stale_main(self):
        git(self.repo, "remote", "set-url", "origin", str(self.root / "missing"))
        self.assertNotEqual(self.start("feat/35-stale-astra").returncode, 0)
        self.assertEqual(git(self.repo, "branch", "--list", "feat/*"), "")

    def test_only_one_writer_can_acquire_the_same_branch(self):
        branch = "feat/36-same-astra"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(self.start, [branch, branch]))
        self.assertEqual(sum(r.returncode == 0 for r in results), 1)
        work = Path(next(r.stdout.strip() for r in results if r.returncode == 0))
        self.assertEqual(git(work, "branch", "--show-current"), branch)
        self.assertEqual((work / "shared").read_text(), "latest")

    def test_start_from_linked_worktree_still_creates_a_sibling(self):
        first = self.start("feat/37-first-astra")
        self.assertEqual(first.returncode, 0, first.stderr)
        second = self.start("fix/38-next-astra", Path(first.stdout.strip()))
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(Path(second.stdout.strip()), self.root / "my project-fix-38-next-astra")

    def test_inherited_index_cannot_replace_staged_changes(self):
        (self.repo / "shared").write_text("staged")
        git(self.repo, "add", "shared")
        (self.repo / "shared").write_text("unstaged")
        index = self.repo / ".git" / "index"
        before = index.read_bytes()
        with patch.dict(os.environ, GIT_INDEX_FILE=str(index)):
            result = self.start("feat/39-redirect-astra")
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual((self.repo / "shared").read_text(), "unstaged")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GIT_INDEX_FILE", result.stderr)
        self.assertEqual(git(self.repo, "branch", "--list", "feat/*"), "")
