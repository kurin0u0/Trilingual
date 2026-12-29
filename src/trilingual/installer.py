"""Multi-agent installer for the Trilingual Agent Skill and companion presets."""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .resources import resource_root

# Keep "all" on its original destinations. Native Gemini CLI and Cursor Skills
# are opt-in so upgrades never write to additional project or user directories.
_DEFAULT_TARGETS = ("antigravity", "claude", "codex", "cursor")
INSTALL_TARGETS = (*_DEFAULT_TARGETS, "gemini", "cursor-skill", "all")

# A checkout can contain private, untracked files. Only ship the Skill itself.
# The wheel smoke test compares an installed Skill with a clean checkout.
# Keep this tuple literal so sync_skill.py can read it without importing the runtime.
_SKILL_FILES = (
    "LICENSE",
    "SKILL.md",
    "agents/openai.yaml",
    "examples/dialogues.md",
    "references/agent-tools.md",
    "references/dictation.md",
    "references/edge-cases.md",
    "references/grammar-spec.md",
    "references/prompt-recipes.md",
    "references/translation.md",
    "scripts/dictate.py",
    "scripts/trilingual_tool.py",
    "scripts/_bundle/src/trilingual/__init__.py",
    "scripts/_bundle/src/trilingual/__main__.py",
    "scripts/_bundle/src/trilingual/agent_tools.py",
    "scripts/_bundle/src/trilingual/cli.py",
    "scripts/_bundle/src/trilingual/converter.py",
    "scripts/_bundle/src/trilingual/drills.py",
    "scripts/_bundle/src/trilingual/evaluator.py",
    "scripts/_bundle/src/trilingual/installer.py",
    "scripts/_bundle/src/trilingual/lexicon.py",
    "scripts/_bundle/src/trilingual/linter.py",
    "scripts/_bundle/src/trilingual/models.py",
    "scripts/_bundle/src/trilingual/readings.py",
    "scripts/_bundle/src/trilingual/resources.py",
    "scripts/_bundle/src/trilingual/segmenter.py",
    "scripts/_bundle/src/trilingual/tts.py",
    "scripts/_bundle/data/lexicons/false_friends.json",
    "scripts/_bundle/data/lexicons/jukujikun_kun.json",
    "scripts/_bundle/data/lexicons/kango_onyomi.json",
    "scripts/_bundle/data/lexicons/kanji_onyomi_chars.json",
    "scripts/_bundle/data/lexicons/katakana_english.json",
    "scripts/_bundle/data/lexicons/katakana_keep_ja.json",
    "scripts/_bundle/data/lexicons/mixed_readings.json",
)


@dataclass(frozen=True)
class InstallAction:
    target: str
    source: Path
    destination: Path
    kind: str  # skill_dir | rule_file
    status: str  # planned | installed | skipped


def resolve_destinations(
    target: str,
    scope: str = "project",
    project_dir: Path | None = None,
) -> list[tuple[str, str, Path]]:
    """Return (target_name, kind, destination_path) tuples for requested AI coding agents."""
    if scope not in ("project", "user"):
        raise ValueError(f"Unsupported scope: {scope!r}. Use 'project' or 'user'.")

    if scope == "user" and target == "cursor":
        raise ValueError("Cursor rules require --scope project.")
    base = Path.home().resolve() if scope == "user" else (project_dir or Path.cwd()).resolve()

    mapping: dict[str, tuple[str, Path]] = {
        "antigravity": (
            "skill_dir",
            base / ".agents" / "skills" / "trilingual"
            if scope == "project"
            else base / ".gemini" / "config" / "skills" / "trilingual",
        ),
        "claude": ("skill_dir", base / ".claude" / "skills" / "trilingual"),
        "codex": ("skill_dir", base / ".agents" / "skills" / "trilingual"),
        "gemini": ("skill_dir", base / ".gemini" / "skills" / "trilingual"),
        "cursor-skill": ("skill_dir", base / ".cursor" / "skills" / "trilingual"),
    }
    if scope == "project":
        mapping["cursor"] = ("rule_file", base / ".cursor" / "rules" / "trilingual.mdc")

    if target == "all":
        selected = [name for name in _DEFAULT_TARGETS if name in mapping]
    elif target in mapping:
        selected = [target]
    else:
        raise ValueError(f"Unsupported target: {target!r}. Choose from {', '.join(INSTALL_TARGETS)}.")

    # Deduplicate identical destination paths (e.g. antigravity & codex share .agents/skills/trilingual in project scope)
    seen: set[Path] = set()
    results: list[tuple[str, str, Path]] = []
    for name in selected:
        kind, dest = mapping[name]
        if dest in seen:
            continue
        seen.add(dest)
        results.append((name, kind, dest))
    return results


def _install_files(src: Path, dest: Path, kind: str, overwrite: bool) -> list[tuple[Path, Path]]:
    """Preflight the whole target before writing, including on a dry run."""
    if src.is_symlink() or src.is_relative_to(dest) or dest.is_relative_to(src):
        return []
    if any(p.is_symlink() or (p.exists() and not p.is_dir()) for p in dest.parents):
        return []
    if dest.is_symlink() or (dest.exists() and not overwrite):
        return []

    files = [(src / name, dest / name) for name in _SKILL_FILES] if kind == "skill_dir" else [(src, dest)]
    for item, path in files:
        if not item.is_file() or item.is_symlink() or path.is_symlink():
            return []
        if path.exists() and not path.is_file():
            return []
        for parent in item.relative_to(src).parents:
            directory = dest / parent
            if (src / parent).is_symlink() or directory.is_symlink():
                return []
            if directory.exists() and not directory.is_dir():
                return []
    return files


def _copy_file(src: Path, dest: Path, overwrite: bool) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if overwrite:
        # Replace just this entry, leaving other files and hard links untouched.
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staged = Path(tmp) / src.name
            shutil.copy2(src, staged)
            staged.replace(dest)
    else:
        with src.open("rb") as source, dest.open("xb") as target:
            shutil.copyfileobj(source, target)
        shutil.copymode(src, dest)


def install_skill(
    target: str = "all",
    scope: str = "project",
    project_dir: Path | None = None,
    dry_run: bool = False,
    overwrite: bool = False,
) -> list[InstallAction]:
    """Skip existing installations unless explicitly updating the shipped files."""
    root = resource_root()
    skill_src = root / "skills" / "trilingual"
    cursor_src = root / "presets" / "cursor-rule.mdc"
    actions: list[InstallAction] = []

    for name, kind, dest in resolve_destinations(target=target, scope=scope, project_dir=project_dir):
        src = skill_src if kind == "skill_dir" else cursor_src
        files = _install_files(src, dest, kind, overwrite)
        if not files:
            status = "skipped"
        elif dry_run:
            status = "planned"
        else:
            for item, path in files:
                _copy_file(item, path, overwrite)
            status = "installed"
        actions.append(InstallAction(name, src, dest, kind, status))

    return actions
