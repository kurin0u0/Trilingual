# Trilingual：PRD、User Story 和 AC

2026-12-27 · v1 基线 · [返回 README](../../README.zh-CN.md)

Trilingual 是一套用于稳定创造、切换、校验和朗读「三语并用状态」的开放 Agent Skill 与配套工具集：

> **日本語の文法はそのままで、音読みは全部中国語、カタカナ語は全部英語で読むやり方**

## 背景与问题

掌握中、日、英三语的人在日常思考或交流中，经常会自然地把三种语言混在一起——但直接让大模型“说三语”，结果往往很乱：

- **语法漂移**：模型很快滑向中文语序或英文语序，丢失日语助词、活用和句尾语气。
- **读音误伤**：把日语熟字训（`今日`、`部屋`、`友達`）或训读词（`手紙`、`気持ち`、`飲みながら`）错念成中文，甚至把 `今日` 标成 `jīnrì`。
- **片假名误译**：把日语拟声词（`ドキドキ`、`バタバタ`、`スッキリ`）和强调词（`マジ`、`ダメ`）硬翻译成英语，或漏掉真正的片假名外来词（`ミーティング`、`スマホ`、`パン`）。
- **缺少配套体验**：只有一段 prompt 不够——用户还需要一键装进各大 AI 编程 Agent 的 Skill、把日语长文精准转换/注音的 CLI、检查 AI 有没有跑偏的 Linter、能照着念出声的提词版/多语 SSML，以及开箱即用的网页工作室。

## 目标和不做的事

| 目标 | v1 要达到 |
| --- | --- |
| 跨 Agent 即装即用 | 符合开放 Agent Skill 规范（`SKILL.md` + 渐进式引用 + 独立脚本包），一键安装到 Antigravity / Claude Code / Codex / Cursor |
| 语言学准确率 | 52 条覆盖五大陷阱的黄金评测集通过率 ≥ 95%（目标 100%） |
| 零外部依赖 | Python 3.10+ 标准库即可完整运行核心引擎、CLI、Linter、SSML 与测试；Studio 单打开即用 |
| 可听可说 | 同时输出自然阅读版、注音版、口语提词版、拆解表与 W3C 多语 SSML，并在浏览器支持三语切换朗读 |

v1 不做这些：

- 需要付费 API key 或云端数据库才能使用的功能
- 破坏日语语法的任意三语混搭（例如中文语法插日语词）
- 自动爬取无授权的第三方词典或字幕语料
- 强制依赖重型原生编译库（如必须安装 MeCab C 库才能运行）

## User Story 和 AC

### US-1 跨平台 Agent Skill

作为使用 Antigravity、Claude Code、Codex 或 Cursor 的用户，我想装一个标准 Agent Skill，让 AI 在任何对话里都能直接用三语状态思考、回复和转换文本。

- [ ] 1.1 `skills/trilingual/SKILL.md` 包含合规 YAML frontmatter（`name: trilingual` 与中英日三语触发描述），控制在 220 行以内，重型文档拆分到 `references/` 和 `examples/`。
- [ ] 1.2 提供 `.agents/skills.json` 让 Antigravity 在本仓库自动发现该 Skill，并提供 `trilingual install-skill` 一键安装到 Antigravity、Claude Code、Codex、Cursor（支持 `--dry-run`）。
- [ ] 1.3 `skills/trilingual/` 复制到仓库外任意独立目录后，`scripts/trilingual_tool.py` 仍可零依赖独立运行 `convert`、`lint`、`lookup`、`ssml`、`drill`。

### US-2 高精度三语语种判定与转换

作为想把日语内容转换成三语状态的人，我希望工具严格遵守“日语语法 + 音读中文 + 片假名英语”，并且不踩常见语言陷阱。

- [ ] 2.1 熟字训（`今日`、`明日`、`部屋`、`友達`、`笑顔` 等）与训读复合词（`手紙`、`気持ち`、`食べ物` 等）始终保留日语，口语版输出正确假名读音。
- [ ] 2.2 带送假名的训读动词/形容词（`新しい`、`飲みながら`、`下がった`、`見直す`）不被误拆为单字音读；单字音读动词词干（`信じる`、`感じる`）正确转中文音读。
- [ ] 2.3 片假名拟声词（`ドキドキ`、`バタバタ`、`スッキリ` 及未知 `ABAB` 拟声词）和强调原生词（`マジ`、`ダメ`）保留日语。
- [ ] 2.4 片假名外来词正确转英语，支持整词复合拆分（`コードレビュー` → `code review`）、和制英语与非英语外来词（`スマホ`、`コンビニ`、`パン`、`アルバイト`、`テンション`）、片假名 `-る` 动词（`ググってみた` → `google ってみた`），且不发生部分截断（如不把未知词劈碎）。
- [ ] 2.5 重箱读与汤桶读（`職場`、`場所`、`荷物`、`番組`）支持 `split`（按语素切分）与 `keep-ja` 两种策略。
- [ ] 2.6 中日同形异义词（`勉強`、`大丈夫`、`遠慮`、`邪魔`、`残業`）支持 `literal`（严格音读直转，默认）与 `semantic`（中文意译自然版）两种策略。

### US-3 多格式输出与读音辅助

作为想阅读、学习或开口说三语的人，我希望同一句话能切换多种输出视图。

- [ ] 3.1 支持 `natural`、`ruby`、`spoken`、`breakdown`、`html`、`json` 六种输出格式。
- [ ] 3.2 支持 `--script simplified|shinjitai`、`--false-friends literal|semantic`、`--mixed split|keep-ja|literal-on`、`--wasei natural|literal`、`--lexicon <custom.json>`。
- [ ] 3.3 英语词及口语版带声调拼音与中日文相邻时自动加单个半角空格，且不紧贴全角标点插入多余空格。

### US-4 三语 Linter 与 AI 自检

作为调用 AI 生成三语内容的用户或 Agent，我希望有自动检查工具判断一段三语文本有没有跑偏。

- [ ] 4.1 缺少日语语法骨架（飘成纯中文或纯英文）时判 `FAIL` 并报 `MISSING_JA_BACKBONE`。
- [ ] 4.2 漏转片假名外来词时判 `FAIL` 并报 `LEAKED_KATAKANA_LOANWORD`，但不误报片假名拟声词。
- [ ] 4.3 把熟字训误标中文拼音（如 `今日(jīnrì)`）时判 `FAIL` 并报 `WRONG_JUKUJIKUN_PINYIN`。
- [ ] 4.4 输出 0–100 分的 Flow Score、三语命中统计，并支持 `--json` 供 Agent 脚本解析。

### US-5 多语语音分段与 SSML

作为想听见三语状态怎么念的人，我希望把句子导出为按语种切换的语音片段或标准 SSML。

- [ ] 5.1 自动合并相邻同语种片段，标点归属自然不打断语气。
- [ ] 5.2 导出的 W3C SSML 为合法 XML，包含 `ja-JP`、`zh-CN`、`en-US` 语言切换标签，并支持 `--rate` 语速设置。

### US-6 离线交互式 Trilingual Studio

作为不想敲命令行的用户，我希望打开一个网页就能实时玩转三语转换、朗读、质检、查陷阱词和复制提示词。

- [ ] 6.1 `studio/index.html` 零外部 CDN、离线可用，也可通过 `trilingual serve` 启动。
- [ ] 6.2 提供三色注音实时转换、浏览器 Web Speech API 三语顺序朗读（带当前片段高亮）、Linter 质检页、陷阱词检索页与提示词生成器。
- [ ] 6.3 `studio/lexicon_bundle.js` 由 `tools/studio/build_studio.py` 从 `data/lexicons/` 自动生成，CI 通过 `--check` 防止漂移。

### US-7 练习题与非 Skill 平台预设

作为想练习三语或使用网页版 ChatGPT / Claude / Gemini 的用户，我希望有分级练习题和即贴即用的提示词预设。

- [ ] 7.1 `trilingual drill` 提供 `basic` / `intermediate` / `tricky` 三档练习与解析。
- [ ] 7.2 `presets/` 提供通用系统提示词、Cursor `.mdc` 规则与 Claude Code `/trilingual` 命令模板。

### US-8 公开仓库卫生与自动化回归

作为遵循 `refiLLMe` 协作规范的团队，我希望每次提交都由自动化脚本守住质量与隐私红线。

- [ ] 8.1 `tools/repo/check_private.py` 拦截私人路径、邮箱、密钥与会话日志。
- [ ] 8.2 `tools/docs/check_docs.py` 校验所有 Markdown 相对链接/锚点、三语 README 结构一致性、流程文档与 Mermaid 图覆盖、PR/Issue 模板字段。
- [ ] 8.3 `tools/skill/check_skill.py`、`unittest` 与 `trilingual eval` 全部在 GitHub Actions CI 中自动执行。
