# Trilingual v1：详细设计（LLD）（Neon）

- 节点：`trilingual-v1`

## 1. 数据模型（`src/trilingual/models.py`）

- `Stratum`（11 种细粒度语种标签）：
  - 日语桶（`ja`）：`ja_grammar`、`ja_kun`、`ja_jukujikun`、`ja_kata_native`
  - 中文桶（`zh`）：`zh_onyomi`、`zh_false_friend`
  - 英语桶（`en`）：`en_katakana`、`en_wasei`、`foreign_latin`
  - 特殊桶：`mixed_reading`（含 `subtokens` 按语素展开）、`punct`
- `ConvertOptions`（不可变 dataclass，带 `validate()`）：
  - `format`: `natural | ruby | spoken | breakdown | html | json`
  - `false_friends`: `literal | semantic`
  - `script`: `simplified | shinjitai`
  - `mixed`: `split | keep-ja | literal-on`
  - `wasei`: `natural | literal`
  - `pinyin`: `auto | inline | none`
  - `space_en`: `bool`（默认 `True`）
- `Token`、`StratumStats`、`ConvertResult`、`LintIssue`、`LintReport`、`TtsSegment`。

## 2. 分词与边界守卫（`src/trilingual/segmenter.py`）

- **片假名整段优先与 DP 复合拆分**：先读出完整连续片假名段，避免把 `バスケットボール` 错劈成 `bus + ケットボール`。仅当 100% 字符均可由 ≥2 字词条无缝覆盖时才触发 DP 拆分（如 `コードレビュー` → `code` + `review`）。
- **片假名拟声词守卫**：先查 `katakana_keep_ja.json`（含 `サクッと` 这类带后续平假名的条目），精确匹配的外来词也优先于启发式判断。对未命中整词的片假名先跑 `ABAB` / `ABCABC` / `AッBリ` 启发式规则，再考虑复合拆分，防止把 `フルフル` 拆成两个 `full`。
- **送假名守卫（`_starts_with_grammar_follower`）**：单字汉字或未登录多字汉字后紧跟平假名时，先排除以助词字开头的动词送假名（`がった`/`がる`/`なった`/`かった`/`わった`/`った`/`って`/`てる`），确保 `下がった`、`飲みながら`、`見直す` 全部归入 `ja_kun`。
- **单字音读动词白名单**：显式支持 `信じる`、`感じる`、`訳す`、`関する`、`対する`、`達する`、`要する`、`愛する`、`化する` 等 23 个高频单字音读动词词干。

混读词在 `literal-on` 模式下优先取 `literal_parts`，缺省时使用 `parts`。其中带有简体和拼音的训读语素可进入中文桶，假名单独保留在日语桶。默认切分和全日语模式沿用原始词条。该规则仅用于混读词，不改全局单字后备表。质检只对词形和每段注音都匹配的完整混读词免除训读误标检查，单独的 `手(shǒu)` 或标错邻接音节的 `手[shǒu]顺[shūn]` 仍会报错。

遇到 `話します`、`通す`、`見直そう` 等活用时，优先识别サ行五段动词词干，保留名词 `話` 和音读动词 `通じる` 的独立读法。转换与质检共用词尾判断。`しか` 和 `さえ` 可接名词，`話しかける` 等明确动词活用另行识别。音读词库以整词匹配 `開発中`，不影响 `中に入る`。连续片假名能完全由日语保留表覆盖时使用日语语音。

## 3. 排版与空格规则（`src/trilingual/converter.py`）

- `_LATIN_CHARS` 同时覆盖 ASCII 字母数字与带声调拼音字母（`āáǎà...ǖǘǚǜü`），并兼容 Ruby 格式中的 Markdown 粗体标记 `**...**`。
- 仅在拉丁/拼音与相邻中日文或相邻拉丁词之间插入单个半角空格，绝不在全角标点（`、。，．！？「」『』（）【】・：；`）前后加多余空格。

## 4. Linter 扣分规则（`src/trilingual/linter.py`）

- 初始 100 分，裁剪到 `[0, 100]`：
  - `error`（每条扣 25 分，直接判 `passed=False`）：`EMPTY_INPUT`、`MISSING_JA_BACKBONE`、`LEAKED_KATAKANA_LOANWORD`、`WRONG_JUKUJIKUN_PINYIN`。
  - `warning`（每条扣 8 分）：`SHINJITAI_UNANNOTATED_KANGO`、`LOW_TRILINGUAL_DENSITY`。
  - `info`（不扣分）：`FALSE_FRIEND_NOTE`。

## 5. 长串、质检与朗读

- 片假名只在最长词条的范围内尝试下一段，按前驱位置回溯词数最少的完整切分。转换和质检共用同一判定，每个未转的完整复合词只扣一次分。未知残段不拆分。汉字段向前扫描到下一个已知词，按字表合并可读的后缀。
- 单独的 `だ` 和紧跟汉字的动词或形容词词尾也可构成短句的日语骨架，如 `今日だ。`、`行く。` 和 `寒い。`。
- Studio 从同一组语种片段生成朗读队列和 SSML。修改输入会取消朗读并刷新导出。结束和错误回调只推进仍在播放的语句，旧回调不能重启队列。
- 设备模式预检整个队列，只使用浏览器报告 `localService === true` 的音色，识别 `cmn` 和下划线标签，排除粤语。列表异步更新时不自动播放。缺少音色可导入可选合成器，或导出 SSML。
- 播放器按 Unicode 码点切分长句，每段最多 80 个码点。混读语素有独立的高亮索引。每段重新读取语速，停止、编辑、切换模式或超时后旧回调失效。
- eSpeak NG 日语输入需要假名。`下がった` 在该引擎中读作 `さがった`，保留原有分词及 SSML 契约。其他未识别日语汉字会在播放前提示改用假名。
- 质检按最长匹配识别新字体词，按出现位置排除已有注音的词，再按词面去重。独立出现的短词仍然检查。
- 对已有词干的三字以上「中」结尾词条，后接汉字时先保留下一复合词的「中」。例如「会議中止」切成「会議 / 中止」，「会議中です」保留「会議中」。质检和等长简体词回读使用相同的边界。

## Agent 工具

`agent_tools.py` 将转换、质检、词库查询、SSML 和练习包装为结构化结果。启动 `mcp` 时才注册五个只读、幂等工具。练习通过固定编号选择，默认只返回题干、编号与难度，显式揭晓才返回答案。普通转换默认省略分词表，要求分析时用 `include_tokens`。查询简体别名返回对应原词条，遵守已有的歧义排除规则。安装器仍以原四个目标处理 `all`，按目标路径去重。
