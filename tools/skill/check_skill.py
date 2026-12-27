#!/usr/bin/env python3
"""Validate the Trilingual Agent Skill structure, frontmatter, links, and standalone bundle.

Usage: python3 tools/skill/check_skill.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "trilingual"
SKILL_MD = SKILL_DIR / "SKILL.md"
MAX_SKILL_LINES = 220

LINK_RE = re.compile(r"\[[^\]]+\]\((\./[^)#\s]+)\)")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None
    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    data: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []
    for raw in fm_lines:
        if re.match(r"^[a-zA-Z0-9_-]+\s*:", raw):
            if current_key is not None:
                data[current_key] = " ".join(buf).strip()
            key, _, val = raw.partition(":")
            current_key = key.strip()
            val = val.strip()
            buf = [] if val in (">", ">-", "|", "|-") else [val]
        elif current_key is not None:
            buf.append(raw.strip())
    if current_key is not None:
        data[current_key] = " ".join(buf).strip()
    return data, body


def main() -> int:
    errors: list[str] = []
    if not SKILL_MD.is_file():
        print(f"ERROR: missing {SKILL_MD}")
        return 1

    text = SKILL_MD.read_text(encoding="utf-8")
    line_count = len(text.splitlines())
    if line_count > MAX_SKILL_LINES:
        errors.append(
            f"SKILL.md has {line_count} lines (limit {MAX_SKILL_LINES} for progressive disclosure)"
        )

    parsed = parse_frontmatter(text)
    if parsed is None:
        errors.append("SKILL.md is missing valid YAML frontmatter delimited by ---")
    else:
        fm, body = parsed
        name = fm.get("name", "")
        desc = fm.get("description", "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            errors.append(f"SKILL.md frontmatter 'name' must be lowercase hyphenated, got {name!r}")
        if name != SKILL_DIR.name:
            errors.append(f"SKILL.md name {name!r} does not match directory name {SKILL_DIR.name!r}")
        if len(desc) < 40:
            errors.append("SKILL.md frontmatter 'description' is too short to trigger reliably")
        for target in LINK_RE.findall(body):
            resolved = (SKILL_DIR / target).resolve()
            if not resolved.exists():
                errors.append(f"SKILL.md broken relative link: {target}")

    tool_script = SKILL_DIR / "scripts" / "trilingual_tool.py"
    if not tool_script.is_file():
        errors.append("Missing scripts/trilingual_tool.py")

    # Verify standalone bundle sync
    sync_proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "skill" / "sync_skill.py"), "--check"],
        capture_output=True,
        text=True,
    )
    if sync_proc.returncode != 0:
        errors.append(sync_proc.stdout.strip() or sync_proc.stderr.strip() or "skill bundle out of sync")

    if errors:
        print(f"skill check: {len(errors)} problem(s)")
        for err in errors:
            print(f"  {err}")
        return 1

    print(f"skill check: ok ({line_count} lines in SKILL.md, bundle synced)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
