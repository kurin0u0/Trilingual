"""Multi-agent installer for the Trilingual Agent Skill and companion presets."""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .resources import resource_root

# A checkout can contain private, untracked files. Only ship the Skill itself.
# The wheel smoke test compares an installed Skill with a clean checkout.
_SKILL_FILES = (
    "SKILL.md",
    "examples/dialogues.md",
    "references/edge-cases.md",
    "references/grammar-spec.md",
    "references/prompt-recipes.md",
    "scripts/trilingual_tool.py",
    *(f"scripts/_bundle/src/trilingual/{name}.py" for name in (
        "__init__", "__main__", "cli", "converter", "drills", "evaluator", "installer",
        "lexicon", "linter", "models", "resources", "segmenter", "tts",
    )),
    *(f"scripts/_bundle/data/lexicons/{name}.json" for name in (
        "false_friends", "jukujikun_kun", "kango_onyomi", "kanji_onyomi_chars",
        "katakana_english", "katakana_keep_ja", "mixed_readings",
    )),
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
    }
    if scope == "project":
        mapping["cursor"] = ("rule_file", base / ".cursor" / "rules" / "trilingual.mdc")

    if target == "all":
        selected = list(mapping)
    elif target in mapping:
        selected = [target]
    else:
        raise ValueError(f"Unsupported target: {target!r}. Choose from antigravity, claude, codex, cursor, all.")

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
