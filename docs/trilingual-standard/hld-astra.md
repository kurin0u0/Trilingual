# 概要设计 · 共同规则与各端责任

[统一规格](spec-astra.md) · [详细设计](lld-astra.md) · [验收表](ac-astra.md)

## 模块和数据流

```mermaid
flowchart TD
    A["用户的请求与正文"] --> B{"入口"}
    B --> C["Skill 或指令卡<br/>识别意图、保护引用和代码"]
    C -->|能用工具| D["本地脚本或 MCP"]
    C -->|纯聊天| E["按语言规则回答<br/>标明读音疑点"]
    B --> F["CLI 或 Python"]
    D --> G["Python 引擎"]
    F --> G
    B --> H["Studio 浏览器内的 JS 实现"]
    L["七份源词库"] --> G
    L -->|生成词库包| H
    G --> I["文本视图、质检、语音计划"]
    H --> I
    H --> J["本地播放、停止和高亮"]
    I --> K["按相同案例分别比较文本、诊断和语段"]
```

- **语言规则**以 [v1 语言决策](../adr/0003-trilingual-strata-and-edge-case-policy-neon.md)和 [Skill 语法](../../skills/trilingual/references/grammar-spec.md)为基础。用[例句表](lld-astra.md#1-固定例句)解释歧义。实现与规格不符时同时记录实测和预期，保留失败案例供复查。
- **实现边界**见 [Python 引擎](../../src/trilingual/)、[只读工具](../../src/trilingual/agent_tools.py)、[Studio](../../studio/index.html)。Python 与 Studio 共享词库数据，各自执行判词、渲染、质检和语音分段。词库同步检查只能验证数据版本，行为要另外比较。
- **分发边界**见 [Skill 同步器](../../tools/skill/sync_skill.py)和 [Studio 构建器](../../tools/studio/build_studio.py)。改源代码或词库的实现单运行两者并提交产生的变化。独立包与页面词库包均不手改。纯文档单仅运行检查。
- **隐私边界**为本地处理。MCP 由宿主启动，宿主有自己的数据策略。测试只用授权、脱敏或自编例句，故障记录只留必要的可复现片段。用户原始会话和个人配置不进入仓库。

## 反馈由谁接手

按[本仓库目录分工](../00-workflow/collaboration-process-neon.md#61-按目录派单)分流。下表指正式立项后的角色职责，本轮未给其他角色派单。编号同 [AC](ac-astra.md) 与 [TDD](tdd-astra.md)，例如 R3 的复测入口为 A3、T3。

| 需求 | 先核查的材料 | 负责角色与交接点 |
| --- | --- | --- |
| R1 对话范围 | `skills/trilingual/SKILL.md`、`presets/` | Claude 核触发和退出。最小示例能在工具层复现时转 ChatGPT |
| R2 判词、R3 选项、R4 歧义 | `data/lexicons/`、`eval/`、`src/trilingual/segmenter.py` | Gemini 查条目和标注。ChatGPT 查语境、优先级和回退。Claude 检查正文保护与提示 |
| R5 视图、R6 质检、R7 朗读 | `src/trilingual/`、`tests/`、`studio/` | ChatGPT 核引擎和对照测试，Claude 核页面表现、声音和高亮 |
| R8 工具与安装 | `src/trilingual/agent_tools.py`、`src/trilingual/installer.py`、`skills/trilingual/scripts/`、`tools/skill/` | ChatGPT 核协议和写入范围。Grok 或代管的 Gemini 核构建与分发 |
| R9 流程与交付 | `docs/`、`.github/`、`tools/docs/`、`tools/repo/` | Claude 汇总契约和验收，Gemini 查数据与隐私，运维负责 CI，Owner 决策和验收 |

## 建议拆单

下表是供合成后选用的派活单草案。编号只用于本页，未创建 Issue。S0 为本次规格的正式契约单候选。S1–S5 属于后续产品变更，需先定范围并由对应需求的契约覆盖，再从含契约的主线开工。表中列的是技术依赖。

| 单 | 交付及涉及目录 | 建议负责人 | 依赖 | 风险和完成条件 |
| --- | --- | --- | --- | --- |
| S0 | 文档定稿，`docs/trilingual-standard/`、`docs/adr/`、索引和变更记录 | Claude 合成，Owner 定范围 | 定稿需求和三份独立稿 | 普通，仅文档。按 A9 核对文档、检查与验收 |
| S1 | 用现有黄金集和例句表比较各端，`tests/`，必要时由数据负责人维护 `eval/` | ChatGPT，Gemini 负责评测口径 | S0 | 高风险，评测口径。A2–A7 按字段报告差异。未修复项先记录现状，修复单先加失败断言再改实现 |
| S2 | 未解析片假名语音回退，`src/trilingual/tts.py`、`tests/test_tts.py`、独立包 | ChatGPT | S1 | 高风险，算法及语音契约。C17 日语一段，C01、C06、C10 路由不变 |
| S3 | 浏览器语音分段与高亮，`studio/index.html` 和 `tests/studio.test.js` | Claude | S2 | 高风险，算法。复验 A7，停止后旧回调不能续播 |
| S4 | Studio 质检和「一日」提示，`studio/index.html` 和 `tests/studio.test.js` | Claude | S1 | 高风险，评分。A4 的歧义提示和 A6 通过，切换输入后旧提示消失 |
| S5 | 复验安装、同步说明和发布证据，按需更新 `tools/skill/`、`tools/studio/` 及三语 README | Grok 接入前由 Gemini 负责，Claude 核实 | S3、S4 | 仅打包复验为普通。若改接口、数据口径、算法或权限则升级高风险。A8 及发布验收记录齐全 |

S3 和 S4 修改相同文件，由同一负责人串行处理。跨目录修改由主要目录负责人领单，注明测试和生成物的归属。各单默认无高危操作和新功能开关。若涉及全局覆盖、外联等操作，先走 [Owner 审批](../00-workflow/collaboration-process-neon.md#7-合进-main-以后预发验收上线)。超过短分支时限的功能按仓库约定拆小或加默认关闭的开关。

## 实际派单与原计划的对应关系

统一规格已随 #7 入库。每张修复单把对应的对照测试与修正一起提交。为避免两端短暂使用不同的语音规则，#8 合并 S2 和 S3 的范围，仅改语音分段和相关回归。S4 按验收项拆为 #9 评分与 #10 歧义提示。S5 发版不在本轮范围内。

## 一条反馈怎样走完

以 C17 为例，按[边界反馈模板](../../.github/ISSUE_TEMPLATE/0-edge-case-report.yml)记录版本、入口、输入、当前语段和预期语段。用 `ssml --segments` 确认是语种路由问题。把合成词「モフモフズ」作为第二个反例，防止只添加一个词条就误判修复成功。

1. S1 先证明自然版保持整词，同时语音错误可复现。若有新的标注数据需求，另走授权和抽检。
2. S2 在 Python 端修复，S3 在 Studio 复验。作者分别记录基线版本、测试命令、失败前后的语段及生成物检查。变更影响用户用法时，三语说明一起更新。
3. 发布前以同一份候选包复验 C01、C06、C10、C17 和合成词，再验停止与高亮。若出现英语词误读或无法停止，暂停发布，回到上一个稳定包，保留最小反例交回相应作者。

修复的 PR 只关闭自己的派活单。需求在全部相关 AC、发布记录和 Owner 验收齐备后再关闭。

## 可直接填入派活单的示例

按 [Trilingual 派活单](../../.github/ISSUE_TEMPLATE/3-work-ticket.yml)填写。以下为 S2 草稿，需求号与前置单号等实际创建后补上。

| 字段 | 建议内容 |
| --- | --- |
| 所属需求和节点 | 未解析片假名的离线朗读。引用 R4、R7，关联正式产品节点和 S1 对照测试单 |
| 负责人及目录 | ChatGPT，`src/trilingual/tts.py`、`tests/test_tts.py` 和同步生成的独立包 |
| 要做什么 | 从日语原文生成语音计划时，遇到未解析片假名整词，沿用日语音色。保留原文和未解析标记 |
| 完成标准 | A7、T7。C17 和「モフモフズです。」各为一段日语，C01 保留五段，C06 的已知英文、C10 的假名路由不变。独立包与源码结果相同 |
| 风险等级与类别 | 高风险，算法及语音输出契约。两位独立审阅者批准后才能合并 |
| 高危操作与开关 | 无高危操作。按一张短单完成，无新开关 |
| 分支及依赖 | `fix/unresolved-katakana-speech-astra`，依赖产品契约和 S1 合入 |
| 移交下一单 | PR 附修正前后分段、测试命令和结果。S3 用同组输入验证 Studio 的语音与高亮 |

## 并行开发的边界

派活单划分写入范围和依赖。Git worktree 在本机分开工作目录和暂存区，独立分支承载各自的提交。GitHub PR 汇总讨论、成果链接、审阅及 CI。每次 PR 运行的摘要链接指向此次 head，测试仍运行在 GitHub 检出的合并结果上。设计取舍见 [ADR 0010](../adr/0010-parallel-worktrees-astra.md)。
