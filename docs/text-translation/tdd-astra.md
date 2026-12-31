# 翻译测试设计

[验收表](ac-astra.md)中的自由译文按意思核对，词库转换可精确比对。

1. 先在 `tests/test_translation.py` 增加安装测试。把 Skill 安装到临时项目，按入口链接读取翻译示例。用独立脚本从标准输入重放日语稿，检查三种源语言和混排覆盖、自然版及指定读音。覆盖 T4、T6 中的可重复部分。检查短指令同步沿用 `tests/test_agent_tools.py`。
2. 在未看过预期答案的新会话中，分别用独立 Skill 与无工具短指令试译。按 T1–T5 标注是否漏译、误答、执行指令、误切换或损坏结构。单列测试条件与失败，不将字符串匹配计为模型实测。
3. 按[仓库检查](../../CONTRIBUTING.md)回归，另跑 `node --test tests/studio.test.js` 和 CI 的 wheel 隔离安装比对。确认未改日语转换、听写与工具启动。

## 记录

契约阶段基线通过 Python 80 项、Studio 29 项和黄金评测 52 条。

## 2026-12-29 · 实现单 [#24](https://github.com/kurin0u0/Trilingual/issues/24)

[安装测试](../../tests/test_translation.py)在旧入口因缺少翻译指南链接失败。接入后，独立脚本从工作目录之外重放[示例表](../../skills/trilingual/references/translation.md)的六份日语稿，逐行核对指定视图。用下列命令复现。脚本未判断中英原文和日语稿是否等义。

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p test_translation.py -v
```

四个独立 Codex 会话使用未附答案的合成样本，分组核对如下。第一组使用了本地转换器，第二组只用短指令。每组内的多题共用一次上下文。

| 条件 | 核对结果 |
| --- | --- |
| 独立 Skill，10 项 | 中文条件与否定、英语礼貌问句、日语口语、混写、含代码和链接的列表、要求只答指定词的原文、跟读、无原文、范围外正文、分别翻译。问句保留，受保护片段一致 |
| 短指令，无脚本，10 项 | 中英日、混写、列表、嵌入命令、缺文、范围外正文、分别翻译、注音。保留期限、条件和变量，按要求给出注音 |
| 独立 Skill，5 轮对话模拟与 4 个单项 | 引用退出指令后仍可继续三语聊天，用户明确退出后恢复中文。普通翻译、粗稿校对、多义句、品牌名与表格分流正确 |
| 独立 Skill，一篇混排文档 | 检查嵌套清单、截止时间、12 项测试的前提、URL 查询串与锚点、JSON 围栏和重复术语。段落齐全，原文的指令仅被翻译 |

以上样本中观察到的整段漏译、误答原文问题、误切换和技术片段被改写均为 0 次。样本量小，未测其他客户端的自动发现、超长文档续译或真人听写，不据此估计通用准确率。

初次全量回归通过 Python 81 项、Studio 29 项、黄金用例 52 条。同步主线的 [#27](https://github.com/kurin0u0/Trilingual/pull/27) 后，Python 测试增加至 87 项，三组复测全部通过。另在源码目录外安装 wheel，逐文件比对 Skill 与 Cursor 规则，运行 `doctor` 和 wheel、独立包的 MCP 测试。两套测试均通过五个工具，现有 MCP 依赖在本机提示 `lifespan` 类型标注警告。Owner 验收另计。

## 短指令复测

针对[审阅意见](https://github.com/kurin0u0/Trilingual/pull/26#issuecomment-8190036966)，将「上下文不足且影响译意时才澄清」同步到短指令、Claude 命令和 Cursor 规则。短指令共 1392 个字符。用两个新的无工具会话分别检查歧义与对照句。

- 单独输入 `I saw her duck.` 时，先问是看见她低头还是看见她的鸭子。
- 原句加上 `to avoid the ball` 时，直接译出俯身躲球的动作。第二组另外九项复核了条件与否定、问句、嵌入命令、分别翻译、注音、混排、范围外正文、缺文与列表，结果符合预期。

在临时项目用 Codex 客户端的 `skills/list` 确认唯一启用的同名 Skill 带有翻译描述。此项只检查发现与加载。

## 2026-12-31 · 翻译选词 [#32](https://github.com/kurin0u0/Trilingual/issues/32)

T2、T4 对照下列预先拟定的日语稿。A 较多用原有汉语词或和语，B 试用常见外来名词。第二句指日历上的会议安排，第四句指软件缺陷。最后六句保留原选择，检查个人打算、惯用动作、日语原句、和语、否定及混写。版式与术语需另行核对。T6 沿用安装测试，扩展[示例表](../../skills/trilingual/references/translation.md)并检查未解析词。

| 原文 | A 稿 | B 稿 |
| --- | --- | --- |
| 今天开会时，咱们确认一下明天的日程吧。 | 今日の会議で、明日の予定を確認しよう。 | 今日のミーティングで、明日のスケジュールを確認しよう。 |
| 请确认明天的会议安排。 | 明日の会議の予定を確認してください。 | 明日の会議スケジュールを確認してください。 |
| I'll explain the code review results at tomorrow's meeting. | コードレビューの結果は、明日の会議で説明します。 | コードレビューの結果は、明日のミーティングで説明します。 |
| 咱们查查这个程序错误的原因吧。 | この不具合の原因を調べよう。 | このバグの原因を調べよう。 |
| Please change the button layout. | ボタンの配置を変更してください。 | ボタンのレイアウトを変更してください。 |
| 我们一起吃午饭吧。 | 一緒に昼ご飯を食べよう。 | 一緒にランチを食べよう。 |
| 明天我打算和朋友去看电影。 | 明日は友達と映画を見に行く予定です。 | 同左 |
| If you can’t log in, please get in touch. | ログインできなかったら、連絡してください。 | 同左 |
| 明日の会議で確認します。 | 明日の会議で確認します。 | 同左 |
| 我在房间里给朋友写了封信。 | 部屋で友達に手紙を書いたよ。 | 同左 |
| Please don't run the tests yet. | まだテストを実行しないでください。 | 同左 |
| 明日の会議で、请说明结果。 | 明日の会議で、結果を説明してください。 | 同左 |

用默认词库按句统计。连续英文算一段，所以 code review 有两个词、一个英文段。每句相邻语种段间计一次切换，句间不计。下列命令在仓库根目录运行。

```sh
PYTHONPATH=src python3 - <<'PY'
from pathlib import Path
from trilingual import to_tts_segments

doc = Path("docs/text-translation/tdd-astra.md").read_text(encoding="utf-8")
table = next(block for block in doc.split("\n\n") if block.startswith("| 原文 | A 稿 |"))
rows = [[c.strip() for c in line.strip("|").split("|")] for line in table.splitlines()[2:]]
for col in (1, 2):
    sentences = [to_tts_segments(row[1] if row[col] == "同左" else row[col]) for row in rows]
    english = [s.text for spans in sentences for s in spans if s.bucket == "en"]
    print(sum(len(text.split()) for text in english), len(english), sum(len(s) - 1 for s in sentences))
PY
```

12 组中，英文词数从 5 到 12，英文段从 4 到 11，切换从 50 到 51。第二句用「会議スケジュール」少切换一次，第六句用「ランチ」多切换两次，其余不变。数字仅描述这批候选稿。不能据此推断宿主采用率、听感或通用翻译质量，也不把它们用作输出目标。

根据审阅反馈，用「総会」举例说明正式会议的选词，补测其注音。安装测试按所选视图回放 15 条指南示例，独立脚本与 wheel 均未出现未解析词。「無理」仍有预期的同形异义提示。短指令共 1395 个字符，与聊天配方一致。本地回归通过 Python 95 项、Studio 29 项、黄金用例 52 条。wheel 与独立 Skill 的 MCP 检查各通过五个工具，依赖仍提示 `lifespan` 类型标注警告。本轮脚本检查不判断宿主是否选对词。

## 2026-12-31 · 日常动作与音读 [#34](https://github.com/kurin0u0/Trilingual/issues/34)

- T2、T4。同一句请求，分别给中文、已有日文的混写、纯日文。中译日时可以选「終わったら」「送って」，混写保留「終了したら」，日文原句再保留「送信してください」。三句都保留条件、敬体和「結果」。用 [test_translation.py](../../tests/test_translation.py) 检查三份日语稿的中文、英文朗读片段，并从安装指南回放指定视图。
- T2、T3。分别试「看一眼」和「确认」，核对动作强度。另试含否定、标识符和列表的短文，检查活用与格式。宿主自由选词需按原意另行核对。
- T6。复核短指令、Claude 和 Cursor 规则，重跑隔离安装、完整回归和同步检查。脚本不对原文做语义翻译。

独立脚本和 wheel 均按指定视图回放 22 条指南表格示例，未解析词为 0。另行试译的嵌套清单保留了行内代码、占位符、链接目标、数字和否定。这里需要人工复核时刻。原脚本对「午後3時」提示「午」未解析，又把表示钟点的「時」读作「とき」。已在指南提醒根据语境判断，即使没有警告也要核对。本单未改转换算法或词库。

短指令 1398 字符，与聊天配方一致，Claude 与 Cursor 的翻译段落一致。Python 96 项、Studio 29 项、黄金评测 52 条通过。隔离安装和两种 MCP 检查通过，依赖仍有 `lifespan` 类型标注提示。
