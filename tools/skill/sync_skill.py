#!/usr/bin/env python3
"""Sync src/trilingual and data/lexicons into skills/trilingual/scripts/_bundle.

This makes skills/trilingual/ 100% self-contained when copied into any agent's
skills directory (~/.claude/skills/trilingual, .agents/skills/trilingual, etc.).

Usage:
  python3 tools/skill/sync_skill.py          # update bundle
  python3 tools/skill/sync_skill.py --check  # fail if bundle is out of sync (CI)
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_PKG = ROOT / "src" / "trilingual"
SRC_LEX = ROOT / "data" / "lexicons"
BUNDLE_DIR = ROOT / "skills" / "trilingual" / "scripts" / "_bundle"


def _file_hashes(directory: Path) -> dict[str, str]:
    if not directory.is_dir():
        return {}
    result: dict[str, str] = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
            continue
        rel = path.relative_to(directory).as_posix()
        result[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def sync() -> None:
    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    (BUNDLE_DIR / "src").mkdir(parents=True, exist_ok=True)
    (BUNDLE_DIR / "data").mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        SRC_PKG,
        BUNDLE_DIR / "src" / "trilingual",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )
    shutil.copytree(SRC_LEX, BUNDLE_DIR / "data" / "lexicons")


def check() -> list[str]:
    errors: list[str] = []
    for label, src, dst in [
        ("src/trilingual", SRC_PKG, BUNDLE_DIR / "src" / "trilingual"),
        ("data/lexicons", SRC_LEX, BUNDLE_DIR / "data" / "lexicons"),
    ]:
        h_src = _file_hashes(src)
        h_dst = _file_hashes(dst)
        if h_src != h_dst:
            missing = sorted(set(h_src) - set(h_dst))
            extra = sorted(set(h_dst) - set(h_src))
            diff = sorted(k for k in (set(h_src) & set(h_dst)) if h_src[k] != h_dst[k])
            errors.append(
                f"{label} out of sync with skill bundle (missing={missing}, extra={extra}, diff={diff})"
            )
    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify bundle matches src/ and data/")
    args = parser.parse_args(argv)
    if args.check:
        errors = check()
        if errors:
            for e in errors:
                print(f"ERROR: {e}")
            print("Run `python3 tools/skill/sync_skill.py` to refresh the standalone skill bundle.")
            return 1
        print("skill bundle sync: ok")
        return 0
    sync()
    print(f"Synced standalone skill bundle to {BUNDLE_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
