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
| `install-skill` | 安装 Agent Skill 到四大客户端 | `--target antigravity\|claude\|codex\|cursor\|all`, `--scope project\|user`, `--project-dir`, `--dry-run`, `--no-overwrite` | `0` 成功 |
| `serve` | 本地启动离线 Studio | `--host`（默认 `127.0.0.1`）, `--port`（默认 `8765`） | `0` 正常退出 |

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

## 4. SSML 与 TTS 分段契约

- `to_tts_segments()` 返回 `[{"lang": "ja-JP"|"zh-CN"|"en-US", "text": "...", "bucket": "ja"|"zh"|"en"}]`。
- `to_ssml()` 返回 UTF-8 XML 1.0 文档，根元素为 `<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="ja-JP">`，内部按 `<lang xml:lang="...">` 依次切换语种。
