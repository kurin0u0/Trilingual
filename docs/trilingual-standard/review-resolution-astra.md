# Trilingual 统一规格 · 作者自查

2026-12-29 · ChatGPT（Astra）· [规格草案](spec-astra.md) · [基线与命令](tdd-astra.md)

**结论**　草案可供需求讨论。本页记录作者自查，不占独立审阅位。后续审阅与合并状态以[派活单 #6](https://github.com/kurin0u0/Trilingual/issues/6)关联的 PR 为准。以下记录区分文档中已经处理的问题和仍存在的产品差异。

## 第一轮 · 核对事实和流程

| 发现 | 处理 | 复查依据 |
| --- | --- | --- |
| 参考仓库与 Trilingual 对普通改动要求的审阅人数不同 | 保留本仓库双审及「待补审」条件。自查不得占位。参考仓库的 GitHub App 和规则集另列为可选需求 | [本库 §6.3](../00-workflow/collaboration-process-neon.md#63-合并闭环)及 [§6.5](../00-workflow/collaboration-process-neon.md#65-怎样叫到审阅方) |
| 单份独立方案无法代表三方合成或 Owner 定稿 | 可行性稿单独提交，配套材料标记为候选节点。先定需求优先级，等方案合成后再定范围和排期 | [方案阶段](../00-workflow/collaboration-process-neon.md#4-方案) |
| 黄金集全绿容易掩盖跨端差异 | 分别报告原评测、共同文本、精确质检和语音计划。例句表固定预期，不能只比端与端是否一致 | T5–T7、G48、G49、C17 |
| 「一日」的页面备注已经提及另一种读法 | 缩小差距描述。保留已有备注，只建议在跟读区并列说明两种含义和读法 | Node 控件回放 C14 → C15 → C16，核对词条和跟读区 |
| 纯聊天、独立脚本与 MCP 能力不同 | 把代码和姓名保护写为 Agent 或调用方职责。区分 CLI 练习含答案、MCP 默认隐藏答案、语音计划和真实播放 | [接口边界](api-astra.md)、[Skill](../../skills/trilingual/SKILL.md)、T8 |

## 第二轮 · 复核交付范围

- [Spec](spec-astra.md)、[AC](ac-astra.md)、[TDD](tdd-astra.md)、[HLD](hld-astra.md)、[LLD](lld-astra.md)、[ADR 提案](../adr/0007-cross-client-conformance-astra.md)及 [API 说明](api-astra.md)已串联。九项中的另两项为[变更记录](../../CHANGELOG.md)和用户 README。三份 README 保留原有正文，在许可证后同步补上日期、模型、变更摘要和来源。[文档索引](../README.md)已更新。
- R1–R9 各有对应的验收项和测试设计。20 组固定例句按表逐字复验，Studio 另执行 C07 → C08 → C07 的同页切换。基线检查结果见 [TDD](tdd-astra.md#回归命令与实测)。
- 文档与文档检查为普通风险，不涉及高危操作。新增更新记录检查与回归测试，未改动产品源码、生成物、词库、CI 权限或 GitHub 设置。

## 修正进展与待验项目

本批的作者自查、两份独立 Codex 技术复核、GitHub bot 回执和 CI 见各单关联的 PR。优先查找的 Antigravity 在执行环境不可用。两份技术复核与作者同属 Codex，不能作为 Gemini 或 Claude 的跨角色签字。#9 的首轮复核指出空白字符导致分数偏差，修正后按新提交重新审阅。

| 项目 | 证据与后续验收 |
| --- | --- |
| A4 · 歧义 | [#10](https://github.com/kurin0u0/Trilingual/issues/10) 已验证 C14 的两种含义、剪贴板与读音。C15 与 C16 不残留提示 |
| A6 · 评分与提示 | [#9](https://github.com/kurin0u0/Trilingual/issues/9) 在五端复验 11 条质检，分数和诊断次数一致。共用断言已纳入 CI |
| A7 · 朗读 | [#8](https://github.com/kurin0u0/Trilingual/issues/8) 已覆盖日语回退与已知英语路由。实体设备听验仍需另做 |
| A1、A4、A8 · 客户端 | 在目标宿主验证多轮开关、保护内容和发现能力，注明版本和未测项 |
| A9 · 后续产品需求 | 方案合成、Owner 决策、派单、PR 评审与 CI、合入及产品验收按阶段补证据 |

方案定稿时若调整目标，保留原测量值以供复查。
