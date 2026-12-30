# Trilingual

**保留日语语法，音读全念中文，片假名外来词全念英语。**

<img src="docs/images/hero.zh-CN.svg" width="880" alt="日语语法、中文音读、英语片假名外来词三条脉络交织成一句三语并用的表达">

[English](README.md) · 简体中文 · [日本語](README.ja.md)

现代日语本身就由三层词汇构成：本土语法与和语（**和語**）、汉语借词与音读（**漢語**）、片假名外来词（**外来語**）。Trilingual 把这层隐藏结构显性化，做成一种可以直接说、可以直接写、也能让 AI 稳定进入的「三语并用」状态——日语语法骨架原封不动，汉字音读全部转成中文，片假名外来词全部转成英语。

> **日语原句：**
> 今日のミーティングで、新しいプロジェクトのスケジュールを確認して、重大なバグの解決方法を説明する予定です。ちょっとバタバタしてるけど、コーヒーを飲みながら準備すれば大丈夫かな。
>
> **三语自然版（Natural）：**
> 今日の meeting で、新しい project の schedule を确认して、重大な bug の解决方法を说明する预定です。ちょっとバタバタしてるけど、coffee を飲みながら准备すれば大丈夫かな。
>
> **三语口语提词版（Spoken）：**
> きょうの meeting で、あたらしい project の schedule を quèrèn して、zhòngdà な bug の jiějué fāngfǎ を shuōmíng する yùdìng です。ちょっとバタバタしてるけど、coffee をのみながら zhǔnbèi すれば dàzhàngfu かな。

## 让 AI 直接使用

> 用 $trilingual 把「今日のミーティングで確認します。」改成三语并用，给自然版和跟读版。

```text
今日の meeting で确认します。
きょうの meeting で quèrèn します。
```

**普通聊天**　复制[通用指令卡](presets/system-prompt.trilingual.md)到对话或自定义指令，再发上面的请求。没有工具也能用。说「以后都用三语并用」可在当前对话持续开启，说「退出三语模式」恢复。

**支持 Skill 的 Agent**　在目标项目里运行下方命令，按提示选择客户端。需要 Node.js 22.20+。也可下载 [Skill ZIP](https://github.com/kurin0u0/Trilingual/releases/latest)，将完整的 `trilingual/` 目录放进客户端的 Skills 目录。重新加载客户端后，在 Codex 用 `$trilingual`，在 Claude Code 用 `/trilingual`，也可以直接说「用三语并用」。

```sh
npx skills@1.12.2 add kurin0u0/Trilingual --skill trilingual
```

**翻成三语并用**　试试「用 $trilingual 把『今天的会上能确认吗？』翻成三语并用」。你会得到类似 `今日の meeting で确认できますか？` 的译文，原文的问句仍是问句。仓库里的 Skill 支持中文、英文、日文及三者混写，默认只给一份自然版。想看读音可以指定注音版或跟读版。语义翻译由 Agent 完成，命令行转换器仍以日文为输入。见[带格式的翻译示例](skills/trilingual/references/translation.md)。

**混说听写（预览）**　在能读取录音的 Agent 中使用本分支的 Skill，附上录音并说「用 $trilingual 按原话听写，保留中英日混说，标出听不清的词」。例如「明天的 code review は何時ですか？」应保留三种文字和原先的语序。如果键盘只把听写稿交给 Agent，它只能提示疑点，无法回听原音。已有本地 SenseVoice 的用户还可以用[听写指南](skills/trilingual/references/dictation.md)里的可选 WAV 脚本，不需要部署服务。如果说话时用的是日语语法，可以补充「请回听日语助词和句尾」，即使大部分词是中文也可以。

**支持本地 MCP 的客户端**　在仓库根目录的 Python 3.10+ 虚拟环境里运行 `python3 -m pip install ".[mcp]"`。将已安装的 `trilingual` 可执行文件的绝对路径设为命令，参数为 `["mcp"]`。可按需调用转换、质检、查词、朗读分段和练习。见[工具参数与配置示例](skills/trilingual/references/agent-tools.md)。朗读工具只返回分段和 SSML，实际试听使用 Studio。

## 包含什么

- **跨平台 Agent Skill（[`skills/trilingual/`](skills/trilingual/SKILL.md)）。** 让 Antigravity、Claude Code、Codex、Cursor 直接以三语并用状态思考、对话、转换和自检，自带渐进式披露语法规范、避坑表和可独立运行的辅助脚本。
- **零依赖引擎与命令行（[`src/trilingual/`](src/trilingual/)）。** 把日语原文一键转成 `natural`、`ruby`、`spoken`、`breakdown`、`html`、`json` 六种视图；内置 0–100 分的三语 Linter 与分级朗读练习。
- **多语种语音分段与 SSML。** 自动切分 `ja-JP` / `zh-CN` / `en-US` 片段并导出 W3C SSML，让语音合成在句中无缝切换三种语言。
- **离线交互工作室（[`studio/index.html`](studio/index.html)）。** 直接用浏览器打开（或运行 `trilingual serve`），即可体验三色注音实时转换、浏览器多语朗读、AI 输出质检、陷阱词库检索与系统提示词生成。
- **即插即用预设（[`presets/`](presets/)）。** 附带可直接粘贴到 ChatGPT / Claude Projects / Gemini Gems 的系统提示词、Cursor `.mdc` 规则和 Claude Code `/trilingual` 命令模板。

## 不会做什么

- **不破坏日语语法。** 助词（`は・が・を・に・で・と`）、动词和形容词活用、句尾语气词始终保持日语，不飘成中文或英语语序。
- **不把日语训读和熟字训误念成中文。** `今日`、`部屋`、`友達`、`笑顔`、`手紙`、`気持ち`、`食べ物`、`飲みながら` 全部保留日语。
- **不把日语拟声词和强调片假名硬翻成英语。** `ドキドキ`、`バタバタ`、`スッキリ`、`マジ`、`ダメ`、`ヤバい` 等原生日语片假名保持日语。
- **不依赖付费 API 或云端服务。** Skill 打包、命令行、词库、质检器和网页工作室全部只靠 Python 3.10+ 标准库即可本地运行。

## 怎么做到的

| 词汇层级（語種） | 处理方式 | 边界与避坑机制 |
| --- | --- | --- |
| 日语语法、训读、熟字训、拟声词 | **保留日语** | 精选熟字训/训读阻断表 + 动词送假名守卫（`下がった`、`飲みながら`、`見直す`）+ 片假名 `ABAB` 拟声词识别 |
| 汉字音读（漢語・音読み） | **转成中文** | 350+ 高频汉语音读词库 + 627 字常用汉字后备映射 + 同形异义词（`勉強`、`大丈夫`、`残業`）支持 `literal` 直读与 `semantic` 意译切换 |
| 片假名外来词（外来語・カタカナ語） | **转成英语** | 390+ 外来词词库 + 整词动态规划复合拆分（`コードレビュー` → `code review`）+ 和制英语与非英语外来词（`スマホ`、`パン`、`アルバイト`）+ `-る` 动词词干保留活用（`ググってみた` → `google ってみた`） |

完整的用户故事与验收标准见 [PRD](docs/01-requirements/prd-neon.md) 和 [v1 节点文档](docs/trilingual-v1/spec-neon.md)。

## 快速开始

在仓库根目录使用 Python 3.10 或更高版本运行下方示例。要在任意目录使用命令行工具，激活虚拟环境后在这里运行 `python3 -m pip install .`。安装后可将示例中的 `PYTHONPATH=src python3 -m trilingual` 换成 `trilingual`。

**1. 用自带安装器配置 Antigravity、Claude Code、Codex 或 Cursor**

```bash
PYTHONPATH=src python3 -m trilingual install-skill --target all --scope project --dry-run
PYTHONPATH=src python3 -m trilingual install-skill --target all --scope project
```

默认跳过已有安装。更新 Skill 或 Cursor 规则前，先备份对随包文件所做的修改，用 `--overwrite --dry-run` 预览，再用 `--overwrite` 更新。自己添加的文件会保留。Cursor 规则仅支持项目级安装。

将 `all` 换成 `gemini` 可安装 Gemini CLI 原生 Skill，换成 `cursor-skill` 可安装 Cursor 原生 Skill。这两个目录单独启用，`all` 沿用原来的四个目标。项目内 Codex 和 Antigravity 共用一份 Skill。可在项目根运行 `python3 -I .agents/skills/trilingual/scripts/trilingual_tool.py doctor` 自检。

**2. 在终端里转换、质检或导出多语 SSML：**

```bash
PYTHONPATH=src python3 -m trilingual convert "今日のミーティングで、新しいプロジェクトのスケジュールを確認します。" --format breakdown
PYTHONPATH=src python3 -m trilingual lint "今日の meeting で、新しい project の schedule を确认します。"
PYTHONPATH=src python3 -m trilingual ssml "部屋でコーヒーを飲みながら、日本語を勉強すれば大丈夫かな。"
PYTHONPATH=src python3 -m trilingual drill --level tricky
```

混读词默认按语素读，`--mixed split` 把 `職場` 读作 `zhí ば`。`--mixed keep-ja` 读作 `しょくば`，`--mixed literal-on` 读作 `zhí chǎng`。三种模式都保留 `朝ご飯` 中的日语假名 `ご`。

**3. 打开本地交互工作室：**

```bash
PYTHONPATH=src python3 -m trilingual serve --port 8765
# 也可以直接用浏览器打开 studio/index.html
```

点 **Test voices** 试听「今日のミーティングで確認する。」，不会替换输入。浏览器必须把所需音色都标记为本地。展开 **Offline voices** 查看缺少的语言，在设备上安装日语、普通话和英语离线音色后刷新。

如果设备没有合适的音色，可在 **Offline voices** 手动下载一次可选的 [eSpeak NG 0.3.5 语音包](https://registry.npmjs.org/@echogarden/espeak-ng-emscripten/-/espeak-ng-emscripten-0.3.5.tgz)。在 Studio 选择未解压的 `.tgz`，再点 **Test voices**。Studio 校验文件后在当前标签页内合成，文本留在本机。合成音有机械感，词库未覆盖的日语汉字需改用假名。建议用新版浏览器访问本机服务，也可导出 SSML。

## 进度

- [x] **核心 Agent Skill 与独立包。** 完成 `SKILL.md`、语法规范、避坑指南、提示词配方、多场景示例与独立运行脚本包。
- [x] **零依赖引擎、Linter 与 SSML。** 完成精选词库、多格式转换器、三语质检器、黄金评测集与命令行工具。
- [x] **交互工作室与预设模板。** 完成离线网页工作室（三色注音 + 多语朗读）及主流 AI 工具的即插即用预设。
- [ ] **可选 MeCab / Sudachi 形态素后端。** 接入可选日语分词器，覆盖生僻汉字词与上下文多音词（如 `一日`、`上手`）。
- [ ] **语音合成管线对接。** 把 SSML 与多语分段直接接到本地神经 TTS 引擎，生成自然无缝的三语语音。

## 现在就能帮上忙

遇到读错音读/训读的词、漏掉的片假名外来词、好玩的同形异义词，或者被误转的拟声词？[提交一条边界用例反馈](https://github.com/kurin0u0/Trilingual/issues/new?template=0-edge-case-report.yml)，写上原句和期望读法就行。

想一起补充词库、评测集或写代码，先看[参与开发](CONTRIBUTING.md)。

## 许可证

采用 [MIT](LICENSE) 许可证。

## 更新记录

### 2026-12-30 · 英文重音和整句音色对照（Astra）

[本地试听工具](tools/voice/README.md)可以用同一句话分别试听缩写重音、短词内的时长调整和模型里的整句音色配比。三项共用原来的音高输入和停顿。默认读法保持不变。 [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-30 · 听清混读里的英文和否定词（Astra）

[本地试听工具](tools/voice/README.md)新增 8 组肯定和否定句，可以单听英文、比较切换语言时的音色与音量。日语稿中的 don’t 等缩写不再把 t 拆开读。 [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-29 · 混读时长和音色对照（Astra）

[本地试听工具](tools/voice/README.md)新增 18 组短句，可对比缩短英文补时和首尾留白后的声音。另有 12 组取自同一次合成，只缩短首尾留白，保留句内发音和停顿。 [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-29 · 混读时听清英文（Astra）

[本地合成工具](tools/voice/README.md)可以给短促的英文发音多留一点时间，整句沿用同一套音色配比。可用 24 组新句做盲听对照。 [#30](https://github.com/kurin0u0/Trilingual/issues/30)

### 2026-12-29 · 跨语言衔接盲听（Astra）

[本地合成工具](tools/voice/README.md)可以在语言切换处调整音色参数、语调和停顿，并生成 30 组离线盲听题。局部复听沿用 [#28](https://github.com/kurin0u0/Trilingual/issues/28)

### 2026-12-29 · 短句自动选读音（Astra）

[本地合成实验](tools/voice/README.md)现在直接用词库里的整词读音，能拼读常见英文缩写，也会结合前后文处理日语助词。可从原文生成六组样音对比。「一日」的两种读法沿用 [#10](https://github.com/kurin0u0/Trilingual/issues/10)

### 2026-12-29 · 本地三语合成实验（Astra）

用本地 Kokoro 模型和[实验脚本](tools/voice/README.md)把三语短句读成一条 WAV，听听中文句子中的「code review」在两种处理方式下有什么区别。语种判定沿用 [#11](https://github.com/kurin0u0/Trilingual/pull/11)

### 2026-12-29 · 混说听写中的短词复听（Astra）

即使大部分词说的是中文，Skill 也会单独核对短词和句尾。如果你用的是日语语法，可以在听写要求里说明。 [#28](https://github.com/kurin0u0/Trilingual/issues/28)

### 2026-12-29 · 翻成三语并用（Astra）

可以把中文、英文、日文或混排文本交给 Skill，指定翻成三语并用。默认只给一份译文，保留代码、链接地址和占位符。 [#24](https://github.com/kurin0u0/Trilingual/issues/24)

### 2026-12-29 · 分开查看并行开发的版本（Astra）

在各自 PR 的 CI 摘要中查看源码或下载对应版本。将两份 ZIP 分别解压，打开各自的 `studio/index.html` 就能对照效果。 [#25](https://github.com/kurin0u0/Trilingual/issues/25)

### 2026-12-29 · 独立双审（Astra）

Antigravity 不可用时，提交改动的 Agent 会自动开启两个独立会话审阅。你可以在团队的 PR 里查看两份结论和后续修正。 [#19](https://github.com/kurin0u0/Trilingual/issues/19)

### 2026-12-29 · 文本翻译方案（Astra）

计划支持把中文、英文、日文原文译成一份三语并用文本。原文里的提问会保留为问句。 [#21](https://github.com/kurin0u0/Trilingual/issues/21)

### 2026-12-29 · 混说听写预览（Astra）

在能读取录音的 Agent 里附上音频，请它按原话听写。可选的 WAV 工具只接受本机文件路径，给出整句和短片段，方便核对漏词。 [#17](https://github.com/kurin0u0/Trilingual/issues/17)

### 2026-12-29 · 混说听写方案（Astra）

计划按说话顺序保留中文、英语和日语。只有听写稿时，先标出疑点，等你确认。 [#15](https://github.com/kurin0u0/Trilingual/issues/15)

### 2026-12-29 · 「一日」的两种读法（Astra）

单独输入「一日」时，跟读区会说明每月一号读「ついたち」，一天读「いちにち」。复制和朗读仍沿用默认读法。 [#10](https://github.com/kurin0u0/Trilingual/issues/10)

### 2026-12-29 · Studio 质检评分（Astra）

长句缺少中文或英语时，Studio 会提醒一次。遇到「勉强」等同形异义词会解释词义，不扣分。11 条用例的评分均与命令行一致。 [#9](https://github.com/kurin0u0/Trilingual/issues/9)

### 2026-12-29 · 未知片假名用日语朗读（Astra）

Studio 和语音导出会把未识别的片假名交给日语音色。试试「モフモフズです。」，只装日语音色也能朗读，未解析提示仍会保留。 [#8](https://github.com/kurin0u0/Trilingual/issues/8)

### 2026-12-29 · 三语 README 同步记录更新（Astra）

现在可以在每份 README 底部看到更新日期、负责模型和改动内容。每条记录末尾都有对应的 Issue 或 PR，方便追溯。 [#6](https://github.com/kurin0u0/Trilingual/issues/6)

### 2026-12-29 · 五种入口的对照示例（Astra）

[统一规格草案](docs/trilingual-standard/spec-astra.md)收录了 [20 组例句](docs/trilingual-standard/lld-astra.md)，可以在 Python、CLI、独立 Skill、MCP 和 Studio 中逐句对照。五种入口的自然版和跟读版全部一致。[测试记录](docs/trilingual-standard/tdd-astra.md)列出了评分和朗读选声仍需改进的地方。 [#5](https://github.com/kurin0u0/Trilingual/issues/5)

### 2026-12-28 · 按需启用 Skill 和五个 MCP 工具（Astra）

可以只转换一句，也可以让整段对话保持三语模式。五个本地工具支持转换、质检、查词、规划朗读和练习。0.2.0 还区分了日期「四月一日」和表示一整天的「一日中」。 [#4](https://github.com/kurin0u0/Trilingual/pull/4)

### 2026-12-28 · Studio 离线朗读（Astra）

0.1.0 增加了三语音色试听、可选的本地 eSpeak NG 朗读和随朗读进度移动的高亮。Skill、Studio 和 CLI 可以分别下载。 [#3](https://github.com/kurin0u0/Trilingual/pull/3)

### 2026-12-28 · 安装保护与混读修正（Astra）

重复安装默认跳过已有 Skill。Python 包在源码目录外也能使用，「職場」等混读词的显示和朗读会遵循所选策略。 [#2](https://github.com/kurin0u0/Trilingual/pull/2)

### 2026-12-27 · 首版三语工具集（Neon）

首次提供 Agent Skill、七份词库、Python 引擎、命令行工具和离线 Studio，配套 52 条回归用例，覆盖易错读音、外来词和日语语法。 [#1](https://github.com/kurin0u0/Trilingual/pull/1)
