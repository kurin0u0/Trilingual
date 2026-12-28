# Trilingual v1：接口说明（API）（Neon）

- 节点：`trilingual-v1`

## 1. CLI 接口（`trilingual` / `python3 -m trilingual`）

| 子命令 | 作用 | 主要参数 | 退出码 |
| --- | --- | --- | --- |
| `convert` | 日语原文转三语 | `[text]`, `-f/--file`, `--format`, `--false-friends`, `--script`, `--mixed`, `--wasei`, `--pinyin`, `--no-space-en`, `--lexicon` | `0` 成功 |
| `lint` | 审核三语文本并打分 | `[text]`, `-f/--file`, `--lexicon`, `--json` | `0` PASS，`1` FAIL |
| `lookup` | 查询单词的语种归类 | `<word>`, `--lexicon` | `0` 命中，`1` 未命中 |
| `ssml` | 导出 W3C SSML 或分段 JSON | `[text]`, `-f/--file`, `--false-friends`, `--script`, `--mixed`, `--wasei`, `--rate`, `--segments` | `0` 成功 |
| `drill` | 输出分级三语练习 | `--level all\|basic\|intermediate\|tricky`, `--count N`, `--false-friends` | `0` 成功 |
| `eval` | 运行黄金评测回归集 | `--path`, `--json` | `0` 全通过，`1` 有失败 |
| `install-skill` | 安装 Skill 或项目规则 | `--target antigravity\|claude\|codex\|cursor\|gemini\|cursor-skill\|all`, `--scope project\|user`, `--project-dir`, `--dry-run`, `--overwrite` 或 `--no-overwrite` | `0` 完成计划（含跳过），`2` 参数或文件错误 |
| `serve` | 本地启动离线 Studio | `--host`（默认 `127.0.0.1`）, `--port`（默认 `8765`） | `0` 正常退出 |

`doctor` 在本机验证五类能力，返回 JSON（`version`、`passed`、`checks`）。检查失败返回 1，依赖或用法错误返回 2。`mcp` 启动可选 stdio 服务。普通语言命令不依赖 SDK。

### 安装与更新

- 已有文件或目录默认显示 `[skipped]`。`--no-overwrite` 保留兼容性。使用 `--overwrite` 只替换分发包内的同名文件，保留额外文件。请先备份对分发文件的本地修改。
- `--dry-run` 执行同一套预检，显示 `[planned]` 或 `[skipped]`，不写磁盘。遇到目标路径中的符号链接或文件类型冲突时，跳过该目标。
- `--scope project` 下 Antigravity 和 Codex 共用一份 Skill。`--scope user --target all` 安装到 Antigravity、Claude 和 Codex 的用户目录。旧目标 `cursor` 只有项目规则，显式请求 `--scope user --target cursor` 返回退出码 2。

- 新目标 `gemini` 写入 `.gemini/skills/trilingual/`，`cursor-skill` 写入 `.cursor/skills/trilingual/`。两者支持项目或用户范围，均需显式选择。旧目标 `all` 不新增写入位置。

## 2. Python 公共 API（`import trilingual`）

- `convert(text: str, options: ConvertOptions | None = None, lexicon: Lexicon | None = None) -> ConvertResult`
- `segment(text: str, options: ConvertOptions | None = None, lexicon: Lexicon | None = None) -> list[Token]`
- `lint(text: str, lexicon: Lexicon | None = None) -> LintReport`
- `to_tts_segments(text: str, options: ConvertOptions | None = None, lexicon: Lexicon | None = None) -> list[TtsSegment]`
- `to_ssml(text: str, options: ConvertOptions | None = None, lexicon: Lexicon | None = None, rate: str = "100%") -> str`
- `Lexicon.load(lexicon_dir=None, override_path=None) -> Lexicon`

## 3. 词库与自定义覆盖 JSON Schema（`data/lexicons/`）

- 词条表（`jukujikun_kun.json`、`mixed_readings.json`、`false_friends.json`、`kango_onyomi.json`、`katakana_english.json`、`katakana_keep_ja.json`）：顶层包含 `version`、`description`、`entries`（每条必填 `surface`）。
- 常用汉字后备表（`kanji_onyomi_chars.json`）：顶层包含 `chars: { "<kanji>": ["<zh_simp>", "<pinyin>"] }`。
- 自定义覆盖文件（`--lexicon my_words.json`）：顶层可按需包含上述任意分类数组和 `kanji_chars` 对象，同名 `surface` 直接覆盖内置词库。

### 混读词

`--mixed split` 只转换音读语素，`keep-ja` 保留整词的日语读音，`literal-on` 将混读词中有中文标注的汉字都按中文读。三者对 `職場` 的口语输出分别是 `zhí ば`、`しょくば` 和 `zhí chǎng`。选用 `shinjitai` 只影响字形。

`mixed_readings` 的 `parts` 可为 `kun` 语素补充 `zh_simp` 和 `pinyin`。只有 `literal-on` 使用这些标注。该模式还可选用 `literal_parts` 分离汉字与假名，如 `朝ご飯` 中的 `ご` 单独标为 `kana`，始终使用日语语音。未提供中文标注的自定义训读语素继续使用日语，无需迁移。

## 4. SSML 与 TTS 分段契约

- `to_tts_segments()` 返回 `[{"lang": "ja-JP"|"zh-CN"|"en-US", "text": "...", "bucket": "ja"|"zh"|"en"}]`。
- `to_ssml()` 返回 UTF-8 XML 1.0 文档，根元素为 `<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="ja-JP">`，内部按 `<lang xml:lang="...">` 依次切换语种。
- 朗读时日语优先使用标注假名，中文优先使用简体字，包括混合词中的每个语素。`rate` 支持百分比（如 `95%`、`+10%`）和 `x-slow`、`slow`、`medium`、`fast`、`x-fast`、`default`。无效速率或 XML 1.0 禁止的字符触发 `ValueError`，CLI 返回 2。

开头连续标点和空格归入第一个有声语种。全标点输入在 SSML 中原样保留，播放器跳过。已转换的等长简体音读词（普通音读表的 `zh_simp` 与同形异义表的 `literal_zh`）可以再次朗读，要求匹配唯一且不覆盖已有词条。

## 5. 独立 Skill 和 MCP

`scripts/trilingual_tool.py` 提供 `convert`、`lint`、`lookup`、`ssml`、`drill`、`doctor` 和可选的 `mcp`。需要 `serve`、`eval` 或 `install-skill` 时使用完整 CLI。转换的 JSON 响应中 `rendered` 对应自然版，`natural`、`ruby`、`spoken` 为独立视图。查词支持唯一简体音读别名。

MCP 客户端可通过标准输入输出发现五个只读工具。详见[配置和请求示例](../../skills/trilingual/references/agent-tools.md)。工具的 `passed=false` 和 `found=false` 是正常业务结果。输入无效时检查 MCP 的 `isError`。
