# Changelog

一个需求从拍板到全量发布是一个开发节点（[规则 4](docs/00-workflow/agent-workflow.md#规则-4开发节点按需求算)）。每张单合并时在「未发布」末尾加一行；节点全量发布时，把属于它的行移到新的一节。不上线部署的节点（纯文档、流程或本地工具）合并时直接写在节点的标题下。格式：

```text
## 未发布
- <新增/变更/修复/移除>：<一句话>（#PR，节点 <node>）

## <日期> · <节点名> · <模型名>
- 新增 / 变更 / 修复 / 移除：……
- 节点文档：docs/<node>/
```

## 未发布

- 新增[中英日短句语音可行性稿](docs/02-design/voice-output-feasibility-astra.md)和独立的 [Kokoro 对照实验](tools/voice/README.md)。复用现有分段，支持局部指定读法、整句合成和分段时间检查。实验依赖与模型可选，默认入口不变。
- 新增 [Trilingual 统一规格草案](docs/trilingual-standard/spec-astra.md)、20 组跨端例句和三语 README 更新记录。文档检查核对日期、模型与来源，并在 PR 流程中区分作者自查、Codex bot 回执与邮件通知。[派活单 #6](https://github.com/kurin0u0/Trilingual/issues/6) 未改产品运行行为。
- 修复未解析片假名在 Python、独立 Skill、MCP 与 Studio 被分配给英语音色的问题。 [#8](https://github.com/kurin0u0/Trilingual/issues/8)（节点 trilingual-standard）
- 修复 Studio 漏报语种密度警告和同形异义词提示的问题。Python 与 Studio 共用 11 条精确评分和诊断次数断言。 [#9](https://github.com/kurin0u0/Trilingual/issues/9)（节点 trilingual-standard）
- 在 Studio 跟读区为单独的「一日」补充两种读法及含义，切换输入时同步隐藏，不改变复制、播放与 SSML。 [#10](https://github.com/kurin0u0/Trilingual/issues/10)（节点 trilingual-standard）
- 新增[混说听写候选契约](docs/voice-input/spec-astra.md)，区分宿主原音、可选本地识别和文本校对。 [#15](https://github.com/kurin0u0/Trilingual/issues/15)（节点 voice-input）
- 新增 [Skill 混说听写](skills/trilingual/references/dictation.md)、按停顿或重叠窗口对照的可选本地 WAV 入口与独立包测试。拒绝显式远程路径和不一致的 WAV 帧格式，统一处理词元表解码错误。无新增必装依赖。 [#17](https://github.com/kurin0u0/Trilingual/issues/17)（节点 voice-input）
- 新增[中英日文本翻译契约](docs/text-translation/spec-astra.md)，区分宿主翻译与日文转换，约定原文保护、单份输出和验收方法。 [#21](https://github.com/kurin0u0/Trilingual/issues/21)（节点 text-translation）
- 更新[团队审阅流程](docs/00-workflow/collaboration-process-neon.md#66-antigravity-不可用时的独立双会话)。调不到 Antigravity 时，作者自动开启两个独立会话，修改后交回两位复审，核对最新版本的批准和 CI 后直接合并。 [#19](https://github.com/kurin0u0/Trilingual/issues/19)（节点 trilingual-standard）
- 新增[并行开发规则](docs/00-workflow/agent-workflow.md#并行开发与成果链接)和独立工作目录命令。派活单、PR 模板和 CI 摘要支持按分支和提交对照成果。 [#25](https://github.com/kurin0u0/Trilingual/issues/25)（节点 trilingual-standard）
- 新增 [Skill 文本翻译](skills/trilingual/references/translation.md)，先按原意组织日语，再应用三语规则。同步短指令、Claude 命令、Cursor 规则、安装清单与 wheel，独立脚本回放六组日语稿。 [#24](https://github.com/kurin0u0/Trilingual/issues/24)（节点 text-translation）
- 改进[混说复听](skills/trilingual/references/dictation.md)，分开核对实词、日语助词和句尾。新增可选短窗和独立的日语提示候选，默认脚本输出不变。 [#28](https://github.com/kurin0u0/Trilingual/issues/28)（节点 voice-input）
- 新增[短句自动读音](docs/voice-output/spec-astra.md)。`ssml --readings` 保留原文位置、词库拼音和待确认项。本地实验按语境处理多音字、英文缩写和日语助词，可生成六组对照。旧 SSML 和精简分段格式保持兼容。日期语义沿用 [#10](https://github.com/kurin0u0/Trilingual/issues/10)（节点 voice-output）
- 新增[跨语言韵律实验和双卷盲听](docs/voice-output/prosody-astra.md)，保持默认合成路径。30 组配对结果同时报告基频、静音、音色与回识退步。局部回识参照 [#28](https://github.com/kurin0u0/Trilingual/issues/28)（节点 voice-output）
- 新增[第四阶段英文发音实验](docs/voice-output/clarity-astra.md)。可选模式延长偏短的英文音素，整句共享一套音色参考。增加英文截音复测、按语种比较音色和 24 组独立样本，默认入口保持原样。[#31](https://github.com/kurin0u0/Trilingual/pull/31)（节点 voice-output）
- 新增[第二轮音色与时长对照](docs/voice-output/balance-astra.md)。保留第四阶段开关，允许试用不同的说话人配比、英文补时和首尾裁边，分别测量发声区间及总时长。另增 12 组保留原声的裁边对照，修正日语助词和问时读音，在加载本地推理库前禁用遥测。[#31](https://github.com/kurin0u0/Trilingual/pull/31)（节点 voice-output）
- 新增[第三轮中英日对照](docs/voice-output/contrast-astra.md)。八组肯定与否定句用两个本地识别器检查英文和目标短语，复用第四阶段原声比较跨语种频带与音量。修正英文弯撇号、日语问时和助词边界，保留旧分段与 SSML。[#31](https://github.com/kurin0u0/Trilingual/pull/31)（节点 voice-output）
- 新增[第四轮本地对照](docs/voice-output/spec-astra.md)。沿用第四阶段音高输入、时标与间隔，分别测量英文重音、短词帧分配和模型内说话人配比。修复 SSML 帮助中的百分号显示。默认读音不变。 [#31](https://github.com/kurin0u0/Trilingual/pull/31)（节点 voice-output）

## 2026-12-28 · trilingual-v1 · v0.2.0 · Astra

- 新增：按需启动的跨平台 Skill、Codex 入口、纯文本指令卡、Gemini CLI 和 Cursor 原生 Skill 安装目标、本地 `doctor` 及五个可选 MCP 工具。
- 修复：在项目根目录找不到安装脚本、命令示例直接插入用户文本、JSON 转换字段为空和简体别名查词未命中。保留原有默认安装范围。
- 修复：MCP 初始化与调用项目的 `.env` 隔离。区分「四月一日」和「一日中」，单独转换「一日」时提示日期与时长两种读法。
- 节点文档：[跨端调用](docs/adr/0006-portable-agent-tools-astra.md) · [验收报告](docs/05-delivery/releases/2026-12-28-trilingual-0.2.0-astra.md)。

## 2026-12-28 · trilingual-v1 · v0.1.0 · Astra

- 新增：英/中/日三语 README、三语动画 Hero SVG、[PRD](docs/01-requirements/prd-neon.md)、[技术方案](docs/02-design/trilingual-v1-proposal-neon.md)、[v1 节点文档](docs/trilingual-v1/spec-neon.md)与三条 ADR、参考 [refiLLMe](https://github.com/kurin0u0/refiLLMe) 建立的多 Agent 协作流程、GitHub PR/Issue 模板与 CI 流水线（节点 trilingual-v1）
- 新增：七份三语词库（[`data/lexicons/`](data/lexicons/)：熟字训/训读阻断表、重箱/汤桶混合读音表、中日同形异义词表、高频音读汉语词表、627 字常用汉字后备映射、片假名英语/和制英语词表、片假名拟声词与原生日语阻断表）（节点 trilingual-v1）
- 新增：零依赖 Python 核心引擎与 CLI（[`src/trilingual/`](src/trilingual/)：形态分词与语种判定、6 种输出格式转换、三语 Linter 评分、多语 W3C SSML 导出、分级练习、黄金评测集运行器与多 Agent Skill 安装器）（节点 trilingual-v1）
- 新增：跨平台 `trilingual` Agent Skill 包（[`skills/trilingual/`](skills/trilingual/SKILL.md)）、[`.agents/skills.json`](.agents/skills.json) 自动发现清单、独立运行脚本同步器与校验器，以及 ChatGPT / Claude / Gemini / Cursor 即插即用预设（[`presets/`](presets/)）（节点 trilingual-v1）
- 新增：离线交互式 Trilingual Studio 网页工作室（[`studio/index.html`](studio/index.html)），支持三色注音实时转换、浏览器多语种 Web Speech 朗读、三语 Linter、陷阱词库检索与提示词生成器（节点 trilingual-v1）
- 新增：单元测试与 52 条黄金评测回归用例（[`tests/`](tests/)、[`eval/golden_cases.jsonl`](eval/golden_cases.jsonl)），以及仓库隐私检查、文档同步检查与 Skill 校验脚本（节点 trilingual-v1）
- 修复：wheel 离开源码目录后缺少资源、重复安装误删用户文件、长串分词卡顿、混读词 `literal-on` 缺失中文读音、复合外来词漏报与短句误判、日语动词词干及连续拟声词误读、Studio 误选远程音色、Studio 取消后继续朗读及 SSML 导出错误。新增安装包与离线页面回归检查（#2，节点 trilingual-v1）。
- 新增：Studio 设备音色检查、三语试听、可选本地 eSpeak NG 合成与浏览器音频录回测试。修复普通话选声、混读高亮、开头标点、长句、简体音读词回读、重复质检扣分和独立 Skill 同步范围，分发包附许可（节点 trilingual-v1）。
- 节点文档：[trilingual-v1](docs/trilingual-v1/spec-neon.md)。
