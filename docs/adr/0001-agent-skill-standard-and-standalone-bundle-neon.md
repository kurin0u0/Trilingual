# ADR 0001：采用开放 Agent Skill 标准与独立脚本包

- 状态：定了，2026-12-27
- 节点：`trilingual-v1`

## 背景

用户需要把 Trilingual 装进 Antigravity、Claude Code、Codex、Cursor 等不同 AI 工具里。很多用户只会复制 `skills/trilingual/` 这一个目录到 `~/.claude/skills/trilingual` 或 `.agents/skills/trilingual`，不会把整个代码仓库一起带着。

## 选项

1. 只写一个裸 `SKILL.md`，不带可执行工具。
2. `SKILL.md` 引用仓库根目录的 `src/trilingual`，脱离仓库后脚本失效。
3. 遵循开放 Agent Skill 标准（`SKILL.md` + `references/` + `examples/` + `scripts/`），并用 `tools/skill/sync_skill.py` 在 `scripts/_bundle/` 同步零依赖运行时副本，CI 用 `--check` 防止漂移；仓库根目录再通过 `.agents/skills.json` 注册 `skills/` 实现零复制自动发现。

## 决定

选 3。`SKILL.md` 保持在 100 行以内，详细语法、避坑表和示例按需加载；`scripts/trilingual_tool.py` 在仓库内优先使用 `src/trilingual`，复制到外部独立目录后无缝回落到 `scripts/_bundle/`。

## 后果

- 改了 `src/trilingual/` 或 `data/lexicons/` 后必须运行 `python3 tools/skill/sync_skill.py`；CI 的 `repo-hygiene` 会自动拦截漏同步。
- 任意 Agent 只要拥有该目录，就能在无网络、无 pip 安装的环境下直接运行 `convert`、`lint`、`lookup`、`ssml` 和 `drill`。
