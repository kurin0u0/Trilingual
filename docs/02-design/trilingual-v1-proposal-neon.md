# Trilingual v1：Agent Skill 与配套体系技术方案（Neon）

- 节点：`trilingual-v1`
- 来源：[PRD](../01-requirements/prd-neon.md)
- 日期：2026-12-27

## 1. 核心架构思路

单靠一段 system prompt 很难让 LLM 长时间稳定停留在「日语语法 + 音读中文 + 片假名英语」的三语状态：模型在长对话里容易飘向中文语序，或者把 `今日`/`部屋`/`ドキドキ` 这类高频陷阱读错。另一方面，单靠纯确定性词典也无法做开放域对话创作或处理未登录的生僻外来词。

因此 Trilingual v1 采用 **双轮驱动（Skill + Engine）** 架构：

1. **Agent Skill 层（`skills/trilingual/`）**：负责开放域三语思考、对话创作、语境消歧与语气控制；通过渐进式披露（96 行 `SKILL.md` + `references/` + `examples/`）避免撑爆上下文窗口。
2. **确定性词库引擎与 CLI 层（`src/trilingual/` + `data/lexicons/`）**：零外部依赖，负责精准切分、七类词库匹配、六种视图输出、三语 Linter 质检、W3C SSML 导出与黄金评测回归。
3. **打包同步与交互层（`tools/skill/` + `tools/studio/` + `studio/` + `presets/`）**：通过同步脚本让 `skills/trilingual/` 在复制到任意 Agent 目录后仍可独立运行，并把同一份词库编译进零 CDN 的离线 Trilingual Studio 网页工作室。

## 2. 模块边界

| 层 | 路径 | 职责 |
| --- | --- | --- |
| 语料词库 | `data/lexicons/*.json` | 熟字训/训读、混合读音、同形异义词、音读汉语、常用汉字后备表、片假名英语、片假名原生日语 |
| 核心引擎 | `src/trilingual/` | `models` / `lexicon` / `segmenter` / `converter` / `linter` / `tts` / `drills` / `evaluator` / `installer` / `cli` |
| Agent Skill | `skills/trilingual/` | `SKILL.md`、`references/`、`examples/`、`scripts/trilingual_tool.py` + `_bundle/` |
| 交互工作室 | `studio/` | 离线 HTML + 自动生成的 `lexicon_bundle.js`，含实时三色注音、Web Speech 多语朗读、Linter、词库检索与提示词生成 |
| 预设模板 | `presets/` | 通用 System Prompt、Cursor `.mdc`、Claude Code `/trilingual` 命令 |
| 仓库治理与 CI | `tools/`、`.github/` | 隐私检查、三语 README 与文档链接检查、Skill 校验、Studio 同步校验、单元测试、黄金评测回归 |

## 3. 关键技术取舍

1. 独立 Skill 打包策略见 [ADR 0001](../adr/0001-agent-skill-standard-and-standalone-bundle-neon.md)。
2. 零依赖标准库优先、形态素分析器留作可选扩展见 [ADR 0002](../adr/0002-zero-dependency-lexicon-engine-plus-llm-skill-neon.md)。
3. 同形异义词默认 `literal`、混合读音默认 `split`、熟字训与拟声词硬保护见 [ADR 0003](../adr/0003-trilingual-strata-and-edge-case-policy-neon.md)。
