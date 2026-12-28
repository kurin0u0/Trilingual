#!/usr/bin/env python3
"""Sync the standalone Skill's LICENSE and bundled runtime from the checkout.

Usage:
  python3 tools/skill/sync_skill.py          # update managed files only
  python3 tools/skill/sync_skill.py --check  # check for missing, changed or extra files
"""

from __future__ import annotations

import argparse
import ast
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "trilingual"
BUNDLE = SKILL / "scripts" / "_bundle"


def _validate_file(path: Path, *, required: bool = True) -> None:
    """Check each path component before opening a file or creating its parents."""
    relative = path.relative_to(ROOT)
    if ".." in relative.parts:
        raise ValueError(f"Invalid path: {relative}")
    for parent in reversed(relative.parents):
        directory = ROOT / parent
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise ValueError(f"Expected a non-linked directory: {parent}")
    if path.is_symlink() or ((required or path.exists()) and not path.is_file()):
        raise ValueError(f"Expected a regular file: {relative}")


def _manifest() -> tuple[str, ...]:
    # Importing trilingual would execute source files before checking for links.
    installer = ROOT / "src" / "trilingual" / "installer.py"
    _validate_file(installer)
    for node in ast.parse(installer.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "_SKILL_FILES" for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError("Missing _SKILL_FILES in installer.py")


def _plan() -> dict[Path, Path]:
    """Preflight the entire copy before replacing even the first destination."""
    files = {}
    for name in _manifest():
        dest = SKILL / name
        if name == "LICENSE":
            source = ROOT / name
        elif dest.is_relative_to(BUNDLE):
            source = ROOT / dest.relative_to(BUNDLE)
        else:
            continue  # Hand-written Skill files are never generated here.
        _validate_file(source)
        _validate_file(dest, required=False)
        files[dest] = source
    return files


def sync() -> None:
    for dest, source in _plan().items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Replace a single directory entry without modifying hard-linked copies.
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staged = Path(tmp) / dest.name
            shutil.copy2(source, staged)
            staged.replace(dest)


def check() -> list[str]:
    files = _plan()
    errors = []
    for dest, source in files.items():
        if not dest.exists() or dest.read_bytes() != source.read_bytes():
            errors.append(f"Missing or out of sync: {dest.relative_to(ROOT)}")
    for path in sorted(BUNDLE.rglob("*")):
        if path in files:
            continue
        if not path.is_symlink() and (path.is_dir() or path.suffix in (".pyc", ".pyo")):
            continue
        errors.append(f"Unexpected bundle entry: {path.relative_to(ROOT)}")
    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="check bundle and license without writing")
    args = parser.parse_args(argv)
    try:
        if not args.check:
            sync()
            print(f"Synced runtime and license to {SKILL.relative_to(ROOT)}")
            return 0
        errors = check()
    except (OSError, SyntaxError, ValueError) as exc:
        errors = [str(exc)]
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print("skill bundle sync: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
