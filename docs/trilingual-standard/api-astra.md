# 接口说明 · 0.2.0 的比较边界

[统一规格](spec-astra.md) · [v1 接口说明](../trilingual-v1/api-neon.md) · [Agent 工具示例](../../skills/trilingual/references/agent-tools.md)

**保留接口结构。** 保留 CLI 参数、Python 类型、MCP 工具、词库格式、SSML 结构与安装范围。下文说明如何对照现有结果。修改输出值按高风险单处理。

**#8 的返回值变化**　未解析片假名在转换结果中仍为 `en_katakana` 且 `unresolved=true`，在语音结果中回退到 `ja-JP`，可与相邻日语合并。C17 的 `segments` 由两项变为 `[{"lang":"ja-JP","text":"バスケットボールを見る。","bucket":"ja"}]`。调用方应以实际分段选择音色，不能根据词条分类或旧段数定位。

**#9 的质检面板**　Studio 新增 `LOW_TRILINGUAL_DENSITY` 警告和 `FALSE_FRIEND_NOTE` 信息。前者影响分数，两者均不改变通过状态。脚本、Python 和 MCP 的返回值不变。

**#10 的读法提示**　Studio 的页面提示与 Python 转换结果中的歧义警告使用相同的触发条件。提示属于展示层，复制内容、语音计划、SSML 和各端接口保持原样。

## 入口与能力

| 任务 | Python / 完整 CLI | 独立 Skill 脚本 / MCP | 离线 Studio |
| --- | --- | --- | --- |
| 转换 | `convert`，CLI 支持 natural、ruby、spoken、breakdown、html、json | 脚本同 CLI 转换。MCP 的 `trilingual_convert` 默认给三种文本、warnings、unresolved，按需给 tokens | 看注音和词表，用 Copy Natural / Copy Spoken 取纯文本 |
| 质检 | `lint` / `lint --json` | 脚本同 CLI。MCP 用 `trilingual_lint` | 看质检面板的结论、分数和逐项诊断 |
| 查词 | `Lexicon.lookup` / `lookup` | `lookup` / `trilingual_lookup` | 边界词检索，覆盖范围独立 |
| 朗读 | `to_tts_segments`、`to_ssml` / `ssml --segments`、`ssml` | 脚本同 CLI。MCP 的 `trilingual_speech` 给 segments 和 ssml | 导出 SSML，并在本地音色可用时播放 |
| 练习 | CLI 的 `drill` 可选难度和数量，含答案 | 脚本同 CLI。MCP 的 `trilingual_drill` 默认隐藏答案和考点，`reveal=true` 才揭晓 | 无对应的分级练习接口 |
| 诊断与分发 | `doctor`、`eval`、`install-skill`、`serve`、可选 `mcp` | 脚本提供 `doctor` 和可选 `mcp`。五个 MCP 工具均只读 | 无需运行服务即可打开页面 |

## 可比较字段

- **输入**使用同版本内置词库和相同语言选项。CLI 与脚本会去掉文本首尾空白。通用比较传入无首尾空白的原文，内部换行、标点、空格必须保留。空白质检单独测。自定义词库、CLI 专属格式、拼音排版与 `--no-space-en` 另测。
- **转换**对照 `natural`、`spoken`。有 Markdown 注音的入口还对照 `ruby`。CLI 的 `convert --format json` 解析一次后取值，内层 `rendered` 对应自然版。Python 可直接读结果对象上的视图字段。未解析项从 `tokens[].unresolved` 为真的 `surface` 取出，按出现顺序与 MCP 的 `unresolved` 比较。诊断文案可本地化。
- **质检**比较 `passed`、`score`、按码排序且保留重复次数的 `issues[].code`。Studio 从面板读取相应值，具体错误的定位另查 `span`。空输入单测 `EMPTY_INPUT`。
- **语音**按 XML 命名空间提取每个 `lang` 元素的 `xml:lang` 和文本，与 `segments` 的 `lang`、`text` 逐段比较。语速单独比较 `prosody`。MCP 语音工具无 `script` 参数，字形检查放在转换工具，语音继续以读音为准。

## 业务结果与错误

| 操作 | 正常业务结果 | 无效输入或环境问题 |
| --- | --- | --- |
| 质检、查词 | CLI 或脚本通过、命中返回 0，未通过、未命中返回 1。MCP 中 `passed=false`、`found=false` 都能正常解析 | 无效选项由 CLI 报参数错误，MCP 工具调用检查 `isError` |
| 转换、语音 | 未解析词保留原文，转换对象可查警告。语音计划不代表已出声 | MCP 转换、语音拒绝空白输入。非法 SSML 语速或 XML 禁止字符使 Python 导出抛出 `ValueError`，CLI 导出返回 2 |
| 本地运行 | `doctor` 的 `passed` 表示自检结果。安装默认跳过既有目标 | 可选 MCP SDK 缺失时使用普通语言命令。缺本地音色时提供跟读或导出，禁止静默切换远程音色 |

Agent 传递正文时使用标准输入或结构化参数，不能把原文拼成命令。安装先预览范围。对用户长期配置的覆盖须遵循[安装与更新约定](../trilingual-v1/api-neon.md#安装与更新)及高危操作审批。

## 开发工具 · 独立工作目录

在已有仓库中运行 `python3 tools/repo/start_work.py feat/31-voice-panel-opus`。参数是一个未占用的分支名，使用贡献指南中的类型、小写字母或数字组成的主题和模型后缀，以短横线分词。需要 Git 支持 `worktree list --porcelain -z` 且能访问 `origin`。若编辑器或钩子设置了覆盖索引、仓库、工作目录、对象库或命名空间的环境变量（如 `GIT_INDEX_FILE`），工具在运行 Git 前停止。请从仓库中的普通终端开工。成功返回 0，标准输出只给新目录路径。失败返回非零，诊断写入标准错误。工具不提交、不推送、不创建 PR，也不自动删除目录。产品 CLI 与 Skill 不增加命令。
