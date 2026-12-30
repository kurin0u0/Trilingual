# 文档目录

文档按开发流程环节分文件夹，编号即阅读顺序。每个环节先读“规范 / 定稿”，再按需看提案与评审。

| 文件夹 | 环节 | 放什么 |
| --- | --- | --- |
| [00-workflow](00-workflow/) | 协作流程 | 角色分工、每张单的流程、发布审批，Agent 分支、提交、PR 规则 |
| [01-requirements](01-requirements/) | 需求与规划 | PRD、User Story 和验收标准；数据报告放 `data-reports/` |
| [02-design](02-design/) | 方案设计 | 各方向的设计提案、合成方案与设计稿 |
| `03-specs` | 规范与契约 | 已定稿、可据以实现和验收的规范（语言学规范现同步随 Skill 放在 `skills/trilingual/references/`） |
| `04-reviews` | 评审 | 代码与方案的同行评审记录 |
| `05-delivery` | 开发、交付与部署 | 本地开发、CI/CD、发布要求；发布报告放 `releases/` |
| `06-post-launch` | 上线后 | 上线后的数据分析和复盘 |
| [trilingual-v1](trilingual-v1/) | 节点文档 | `trilingual-v1` 的 Spec、AC、TDD、HLD、LLD、API 说明 |
| [trilingual-standard](trilingual-standard/spec-astra.md) | 候选节点 | Trilingual 统一规格草案、跨端验收和协作交付流程 |
| [voice-input](voice-input/spec-astra.md) | 候选节点 | 中英日混说听写、局部复听与只收到文字时的校对 |
| [voice-output](voice-output/spec-astra.md) | 本地实验 | 从词库和语境选择读音，同音色合成短句 |
| [text-translation](text-translation/spec-astra.md) | 节点文档 | 中文、英文、日文翻译成一份三语并用文本 |
| [adr](adr/) | 技术决策 | 四位递增编号的架构与语言学策略决策记录 |
| [images](images/) | — | 三语 README 用的动画 Hero SVG |

没有链接的文件夹还没建，写第一份文档时再建。

## 00 协作流程

- [多 Agent 协作流程 v2（Neon）](00-workflow/collaboration-process-neon.md)：角色泳道、什么时候找 Owner、需求到上线后的六个阶段、每张单的合并闭环；原图 [collaboration-flow.webp](00-workflow/collaboration-flow.webp)
- [Agent 分支、提交与文档命名规则](00-workflow/agent-workflow.md)，包括[并行开工与成果对照](00-workflow/agent-workflow.md#并行开发与成果链接)、[ADR 0010](adr/0010-parallel-worktrees-astra.md) 和三语 README 同步规则
- 边界用例反馈、需求、数据需求单、派活单用 GitHub Issue 模板，PR 用 [PR 模板](../.github/pull_request_template.md)

## 01 需求与规划

- [PRD（Neon）](01-requirements/prd-neon.md)：背景、目标、不做的事、8 个 User Story 和 26 条可验证验收标准

## 02 方案设计

- [Trilingual v1：Agent Skill 与配套体系技术方案（Neon）](02-design/trilingual-v1-proposal-neon.md)：三层语种架构、零依赖引擎 + LLM Skill 协同、多语 SSML、离线 Studio 与独立打包设计
- [Trilingual 统一规格的可行性与工作量（Astra）](02-design/trilingual-standard-feasibility-astra.md)

- [三语混说听写的可行性与工作量（Astra）](02-design/voice-input-feasibility-astra.md)

- [中英日文本翻译到 Trilingual 的可行性与工作量（Astra）](02-design/text-translation-feasibility-astra.md)

- [从 Trilingual 读音到一句连续的中英日语音（Astra）](02-design/voice-output-feasibility-astra.md) · [短句合成实验](../tools/voice/README.md)

## 三语短句自动读音

[第四轮英文与说话人实测](voice-output/locked-astra.md) · [ADR 0017](adr/0017-locked-speech-astra.md)

[第三轮混读辨识与音色](voice-output/contrast-astra.md) · [ADR 0016](adr/0016-speech-contrast-astra.md)

[第二轮中日音色与时长](voice-output/balance-astra.md) · [ADR 0015](adr/0015-speech-balance-astra.md)

[第四阶段英文清晰度与音色](voice-output/clarity-astra.md) · [第三阶段回识变化](voice-output/english-windows-astra.md) · [ADR 0014](adr/0014-english-clarity-astra.md)

[第三阶段实验结果与限制](voice-output/prosody-astra.md) · [韵律控制决策](adr/0013-speech-prosody-astra.md) · [生成盲听卷](../tools/voice/README.md)

[Spec](voice-output/spec-astra.md) · [验收](voice-output/ac-astra.md) · [测试设计](voice-output/tdd-astra.md) · [概要设计](voice-output/hld-astra.md) · [详细设计](voice-output/lld-astra.md) · [接口](voice-output/api-astra.md) · [ADR 0012](adr/0012-voice-readings-astra.md)

## 中英日文本翻译

[Spec](text-translation/spec-astra.md) · [验收](text-translation/ac-astra.md) · [测试设计](text-translation/tdd-astra.md) · [概要设计](text-translation/hld-astra.md) · [详细设计](text-translation/lld-astra.md) · [接口](text-translation/api-astra.md) · [ADR 0009](adr/0009-translation-in-host-astra.md)

## 混说听写（候选）

[Spec](voice-input/spec-astra.md) · [验收](voice-input/ac-astra.md) · [测试设计](voice-input/tdd-astra.md) · [概要设计](voice-input/hld-astra.md) · [详细设计](voice-input/lld-astra.md) · [接口](voice-input/api-astra.md) · [ADR 0008](adr/0008-dictation-evidence-astra.md) · [ADR 0011 短窗复听](adr/0011-grammar-probes-astra.md)

## Trilingual 统一规格（草案）

从 [Spec](trilingual-standard/spec-astra.md) 开始，按同一句话核对各入口的转换、质检和朗读。基线为 0.2.0，草案与三语更新记录的交付见[派活单 #6](https://github.com/kurin0u0/Trilingual/issues/6)。

- [20 组例句与详细设计](trilingual-standard/lld-astra.md) · [验收表](trilingual-standard/ac-astra.md) · [测试设计与复现命令](trilingual-standard/tdd-astra.md)
- [概要设计与拆单建议](trilingual-standard/hld-astra.md) · [接口边界](trilingual-standard/api-astra.md) · [ADR 0007 提案](adr/0007-cross-client-conformance-astra.md)
- [作者自查与待办](trilingual-standard/review-resolution-astra.md)

## Trilingual v1（节点 `trilingual-v1`）

- [Spec](trilingual-v1/spec-neon.md)：范围、核心语言学契约、目录和负责人
- [验收表](trilingual-v1/ac-neon.md)、[测试清单](trilingual-v1/tdd-neon.md)
- [概要设计](trilingual-v1/hld-neon.md)、[详细设计](trilingual-v1/lld-neon.md)、[接口说明](trilingual-v1/api-neon.md)
- 技术决策：[0001 采用开放 Agent Skill 标准与独立脚本包](adr/0001-agent-skill-standard-and-standalone-bundle-neon.md)、[0002 零依赖词库引擎配合 LLM Skill](adr/0002-zero-dependency-lexicon-engine-plus-llm-skill-neon.md)、[0003 三语语种分层与边界策略](adr/0003-trilingual-strata-and-edge-case-policy-neon.md)、[0004 安装包的资源与更新边界](adr/0004-runtime-resources-astra.md)、[0005 本地语音与可选合成器](adr/0005-offline-voices-astra.md)、[0006 跨客户端调用 Trilingual](adr/0006-portable-agent-tools-astra.md)
- [0.2.0 发布验收报告](05-delivery/releases/2026-12-28-trilingual-0.2.0-astra.md)
- [0.1.0 发布验收报告](05-delivery/releases/2026-12-28-trilingual-0.1.0-astra.md)

## 新文档放哪里

节点文档按[规则 4](00-workflow/agent-workflow.md#规则-4开发节点按需求算) 放在 `docs/<node>/`，技术决策统一放在 `docs/adr/`。各阶段产出放哪里见[协作流程第 10 节](00-workflow/collaboration-process-neon.md#10-产出放哪里)，其他材料按下列步骤归档。

1. 先判断环节：数据报告放 `01-requirements/data-reports/`；提案和设计稿放 `02-design/`；定稿规范放 `03-specs/`；评审记录放 `04-reviews/`；发布报告放 `05-delivery/releases/`；上线后复盘放 `06-post-launch/`。
2. 文件名保留模型后缀（`-opus`、`-neon`、`-astra`），见 [Agent 规则](00-workflow/agent-workflow.md)。
3. 新增或移动文档时同步更新本页，并运行 `python3 tools/docs/check_docs.py` 检查相对链接。
