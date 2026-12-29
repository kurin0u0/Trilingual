"""Create a dedicated sibling worktree from origin's current main and print its path."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path


def git(*args: str) -> str:
    return os.fsdecode(subprocess.check_output(["git", *args]))


def start_work(branch: str) -> Path:
    if not re.fullmatch(r"(feat|fix|docs|test|ci|chore|refactor)/[a-z0-9]+(?:-[a-z0-9]+)*-[a-z][a-z0-9]*", branch):
        raise ValueError("Expected a branch like feat/31-voice-panel-opus")

    # Hooks and IDEs can point even the new checkout at the caller's index.
    # Refuse before any Git operation, including discovery of the repository.
    for key in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE",
                "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE"):
        if key in os.environ:
            raise ValueError(f"{key} is set. Start from a normal shell in the repository.")

    # Use the primary checkout's parent even when invoked from a linked worktree.
    primary = git("worktree", "list", "--porcelain", "-z").split("\0", 1)[0]
    root = Path(primary.removeprefix("worktree "))
    target = root.with_name(root.name + "-" + branch.replace("/", "-"))
    if target.exists() or target.is_symlink():
        raise ValueError(f"Destination already exists: {target}")
    if git("branch", "--list", branch):
        raise ValueError(f"Local branch already exists: {branch}")

    # Pin the advertised commit. Parallel invocations need not share FETCH_HEAD
    # or update the same remote-tracking ref to decide which commit to use.
    ref = "refs/heads/" + branch
    refs = git("ls-remote", "--heads", "origin", "refs/heads/main", ref)
    heads = {name: sha for sha, name in (line.split("\t") for line in refs.splitlines())}
    if ref in heads:
        raise ValueError(f"Remote branch already exists: {branch}")
    if "refs/heads/main" not in heads:
        raise ValueError("origin has no main branch")
    base = heads["refs/heads/main"]
    git("fetch", "--no-tags", "--no-write-fetch-head", "origin", base)
    git("worktree", "add", "--no-track", "-b", branch, str(target), base)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch", help="New short branch, e.g. feat/31-voice-panel-opus")
    args = parser.parse_args()
    try:
        print(start_work(args.branch))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Cannot start work: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
