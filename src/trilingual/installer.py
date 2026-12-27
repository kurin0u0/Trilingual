"""Multi-agent installer for the Trilingual Agent Skill and companion presets."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class InstallAction:
    target: str
    source: Path
    destination: Path
    kind: str  # skill_dir | rule_file
    status: str  # planned | installed | skipped


def repo_root() -> Path:
    here = Path(__file__).resolve()
    candidates = [here.parents[2], Path.cwd()]
    for base in candidates:
        if (base / "skills" / "trilingual" / "SKILL.md").is_file():
            return base
    raise FileNotFoundError("Could not locate skills/trilingual/SKILL.md from current installation.")


def resolve_destinations(
    target: str,
    scope: str = "project",
    project_dir: Path | None = None,
) -> list[tuple[str, str, Path]]:
    """Return (target_name, kind, destination_path) tuples for requested AI coding agents."""
    if scope not in ("project", "user"):
        raise ValueError(f"Unsupported scope: {scope!r}. Use 'project' or 'user'.")

    proj = (project_dir or Path.cwd()).resolve()
    home = Path.home()

    mapping: dict[str, tuple[str, Path]] = {
        "antigravity": (
            "skill_dir",
            proj / ".agents" / "skills" / "trilingual"
            if scope == "project"
            else home / ".gemini" / "config" / "skills" / "trilingual",
        ),
        "claude": (
            "skill_dir",
            proj / ".claude" / "skills" / "trilingual"
            if scope == "project"
            else home / ".claude" / "skills" / "trilingual",
        ),
        "codex": (
            "skill_dir",
            proj / ".agents" / "skills" / "trilingual"
            if scope == "project"
            else home / ".agents" / "skills" / "trilingual",
        ),
        "cursor": (
            "rule_file",
            proj / ".cursor" / "rules" / "trilingual.mdc",
        ),
    }

    if target == "all":
        selected = ["antigravity", "claude", "codex", "cursor"]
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


def install_skill(
    target: str = "all",
    scope: str = "project",
    project_dir: Path | None = None,
    dry_run: bool = False,
    overwrite: bool = True,
) -> list[InstallAction]:
    """Copy the Trilingual Agent Skill (and optional Cursor rule) into agent discovery folders."""
    root = repo_root()
    skill_src = root / "skills" / "trilingual"
    cursor_src = root / "presets" / "cursor-rule.mdc"
    actions: list[InstallAction] = []

    for name, kind, dest in resolve_destinations(target=target, scope=scope, project_dir=project_dir):
        src = skill_src if kind == "skill_dir" else cursor_src
        if not src.exists():
            actions.append(InstallAction(name, src, dest, kind, "skipped"))
            continue

        if dry_run:
            actions.append(InstallAction(name, src, dest, kind, "planned"))
            continue

        if kind == "skill_dir":
            if dest.resolve() == src.resolve():
                actions.append(InstallAction(name, src, dest, kind, "skipped"))
                continue
            if dest.exists():
                if not overwrite:
                    actions.append(InstallAction(name, src, dest, kind, "skipped"))
                    continue
                shutil.rmtree(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            actions.append(InstallAction(name, src, dest, kind, "installed"))
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() and not overwrite:
                actions.append(InstallAction(name, src, dest, kind, "skipped"))
                continue
            shutil.copy2(src, dest)
            actions.append(InstallAction(name, src, dest, kind, "installed"))

    return actions
