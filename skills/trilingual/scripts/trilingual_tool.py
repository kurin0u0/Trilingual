#!/usr/bin/env python3
"""Executable helper script bundled inside the Trilingual Agent Skill.

Works both inside the Trilingual repository checkout AND standalone after being
copied into an agent's skills directory (e.g. ~/.claude/skills/trilingual or
.agents/skills/trilingual) using the synced runtime bundle in scripts/_bundle/.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLE_SRC = HERE / "_bundle" / "src"

if not (BUNDLE_SRC / "trilingual" / "__init__.py").is_file():
    raise SystemExit(
        "Could not find the bundled trilingual runtime. "
        "Run `python3 tools/skill/sync_skill.py` from the repository root."
    )
sys.path.insert(0, str(BUNDLE_SRC))

from trilingual.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(standalone=True))
