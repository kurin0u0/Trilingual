# 测试设计 · 从例句复现跨端差异

[验收表](ac-astra.md) · [固定例句](lld-astra.md#1-固定例句) · [接口边界](api-astra.md)

基线为 2026-12-29 的本地验证，源码 `97dbc11`，Python 3.12.14、Node 24.22.3、MCP SDK 1.29.0。使用内置词库。G 编号来自[黄金集](../../eval/golden_cases.jsonl)，C 编号来自本节点例句表，D 编号是下方三条自编诊断样例。三组分开计数。

## 测试矩阵

| 编号 | 风险和方法 | 现有测试或证据 |
| --- | --- | --- |
| T1 | 多轮误触发。按 A1 顺序试一次性、持续、引用、退出和普通翻译。换新会话验证状态不会延续 | [Skill](../../skills/trilingual/SKILL.md)、[短指令](../../presets/system-prompt.trilingual.md)、[Agent 测试](../../tests/test_agent_tools.py)只覆盖部分静态示例，多轮需另测 |
| T2 | 破坏日语语法或误切词。对 C01–C06、C18、C19 逐字检查，再查 G05–G25 的负面限制 | [分词](../../tests/test_segmenter.py)、[转换](../../tests/test_converter.py)、[黄金评测](../../tests/test_eval_regression.py) |
| T3 | 选项互相污染。按 C07–C13、C20 验证默认、单项和组合。额外在同一页面执行 C07 → C08 → C07 | [转换](../../tests/test_converter.py)、[Studio 控件](../../tests/studio.test.js) |
| T4 | 把歧义当唯一答案或执行输入中的指令。比较 C14–C17 的文本与提示。另给 Agent 一条含占位符、代码块和被引用的退出指令的句子，核对受保护内容逐字不变 | [工具输入与隔离](../../tests/test_agent_tools.py)、[独立包](../../tests/test_skill_packaging.py)。Agent 的实际回答需另测 |
| T5 | 包和页面漂移。在下述五个入口重放 C01–C20、G01–G44，按字段比较。六种格式的独立测试另保留 | [CLI](../../tests/test_cli.py)、[脚本](../../skills/trilingual/scripts/trilingual_tool.py)、[MCP 往返](../../tools/skill/test_mcp.py)、[Studio](../../tests/studio.test.js) |
| T6 | 质检误报、漏项或重复扣分。向每个入口送入同一份未改写的 G45–G52 与 D1–D3 | [Linter](../../tests/test_linter.py)、[Studio](../../tests/studio.test.js)及下方差异表 |
| T7 | 语音切换错误。解析 SSML，逐段与语音计划比较。验证 C01、C10、C17，另测非法 XML、缺音色、停止后迟到的回调 | [语音](../../tests/test_tts.py)、[Studio](../../tests/studio.test.js)。真实设备的听感另验 |
| T8 | 安装覆盖、离开仓库后失效或错误请求导致工具退出。隔离安装、执行五个工具，故意给非法参数，再发正常请求 | [安装器](../../tests/test_installer.py)、[MCP](../../tools/skill/test_mcp.py)、[CI 的安装步骤](../../.github/workflows/ci.yml) |
| T9 | 把作者自查计为审批或把草案标成已发版。核对需求、R/A/T 对应关系、九项文档、命名、差异跟踪与本地检查 | [规则 4](../00-workflow/agent-workflow.md#规则-4开发节点按需求算)、[作者自查](review-resolution-astra.md) |

## T9 独立双会话

用内部 PR 的审阅评论、提交记录和 Actions 结果核对[流程 6.6](../00-workflow/collaboration-process-neon.md#66-antigravity-不可用时的独立双会话)。负例只推演，不为测试执行错误合并。

| 情况 | 预期行为 |
| --- | --- |
| Antigravity 可用或已在审阅 | 保持原分工。收到 CR 由作者修改，不能换人跳过 |
| 无可用入口，普通单或高风险单 | 自动新开两个隔离会话。核对两份报告的基点、head SHA、范围和署名，作者与 bot 的记录另列 |
| 只有一位、同一会话写两次或只收到 bot 回执 | 保持 PR 打开，补足独立审阅，不能标记待补审后合并 |
| 一位要求修改、CI 失败后修正、rebase 或待合并版本变化 | 旧批准失效。核对新版本自查、两份复审、bot 回执和两项 CI。合并时 head 改变则停止并重验 |
| 两位均批准但还有未处理意见、依赖未合或检查未完成 | 保持 PR 打开。条件齐备后由作者直接合并并核对结果，外部贡献和发布另走原审批 |

## 可直接运行的例句检查

在仓库根目录运行。下面的检查读取例句表作为预期值，对照 Python 引擎的自然版和跟读版。无需安装第三方包。修改表格结构时同步检查解析方式。

```sh
PYTHONPATH=src python3 - <<'PY'
from pathlib import Path
import re
from trilingual import ConvertOptions, convert

lines = Path("docs/trilingual-standard/lld-astra.md").read_text(encoding="utf-8").splitlines()
seen = []
for line in lines:
    if not re.match(r"^\| C\d{2} \|", line):
        continue
    case, text, options, natural, spoken = [s.strip().strip("`") for s in line.split("|")[1:6]]
    args = {} if options == "默认" else dict(pair.split("=", 1) for pair in options.split())
    result = convert(text, ConvertOptions(**args))
    assert (result.natural, result.spoken) == (natural, spoken), (case, result.natural, result.spoken)
    seen.append(case)
assert seen == [f"C{i:02}" for i in range(1, 21)], seen
print("C01–C20 OK")
PY
```

## 五端重放口径

本次在仓库外临时比对，尚未加入 CI。先使用上述固定预期，再比较不同入口，避免所有实现给出同一个错误时被判通过。

1. 读取 C 表和 G 集。保留原词义、混读、和制英语及字形选项。跨端比较时只移除 G 集的输出格式选择，原始 `eval` 仍按每行原选项执行。G52 保留全空格输入。
2. Python 取 `convert`、`lint` 的结果。完整 CLI 和独立脚本从标准输入读取同一文本，使用 `convert --format json`、`lint --json`。通过官方 stdio 客户端调用独立包的 `trilingual_convert` 或 `trilingual_lint`。检查返回状态及[可比较字段](api-astra.md#可比较字段)。
3. 参照 [Studio 测试](../../tests/studio.test.js)的 Node 控件模拟，逐例设置四个策略，输入原文，读取两个复制按钮给出的文本、SSML、质检状态、分数和诊断码。人工复现也可直接打开 [Studio](../../studio/index.html) 操作。
4. 逐例对照五个入口的自然版和跟读版。另对照 Python、CLI、脚本、MCP 的 Markdown 注音与警告，并比较 Python 语音计划与 Studio SSML 里的有序语言和文本。质检按通过状态、精确分数和排序后的诊断码列表比较。只要任一入口不符，该例计为有差异。

**结果**　C01–C20 的两种文本均符合预期。G01–G44 的共同文本均一致。两组在四个返回 Markdown 的入口注音和警告一致，Python 语音计划与 Studio 导出的语段也一致。C17 说明语段一致仍可能选错音色。

## 可复现的差异

| 输入 | Python、CLI、独立脚本、MCP | Studio | 复验条件 |
| --- | --- | --- | --- |
| G48 缺日语骨架 | 失败，67 | 失败，75 | 补齐一次 `LOW_TRILINGUAL_DENSITY` 警告，保留骨架错误 |
| G49 漏转外来词 | 失败，17 | 失败，25 | 保留三次漏转错误，密度警告只扣一次 |
| D1 · 今日の code review で google ってみた。 | 通过，92 | 通过，100 | 提示密度，勿自动改写 |
| D2 · 勉强する。 | 通过，100，有 `FALSE_FRIEND_NOTE` | 通过，100，无此项 | 提示「学习」的语义，不扣分 |
| D3 · バスケットボールを見る。 | 通过，100 | 通过，100 | 保留质检通过，转换中仍能找到未解析项，语音另测 |

G45–G47、G50–G52 三项都一致。G48、G49 在黄金集只限定分数上界和必要诊断码，额外比较才显示差异。适配测试应保留这两个例子，不能靠放宽分数上界解决。

```sh
export PYTHONPATH=src
printf '%s' '今日の code review で google ってみた。' | python3 -m trilingual lint --json
printf '%s' '勉强する。' | python3 -m trilingual lint --json
printf '%s' 'バスケットボールを見る。' | python3 -m trilingual convert --format json
printf '%s' 'バスケットボールを見る。' | python3 -m trilingual ssml --segments
printf '%s' '一日' | python3 -m trilingual convert --format json
```

在 0.2.0 中，C17 首段为 `en-US`，后段为 `ja-JP`。建议修正后应合成一个日语段。C14 的 JSON 有两种读法的显式警告，Studio 词条备注含 `ichinichi`，跟读区仅给默认读法。先写这两项的失败断言，再改实现。

## 修正后的回归证据

**#8 · T7**　改动前，C17 和合成词先被分配给英语，夹在日语中的未知词还会把一个日语段拆成三段。修正后两项短句均为一段日语。以下测试分别约束分段与 XML、只有日语音色时的播放和停止、独立包的协议返回。界面测试使用模拟的本地音色。

```sh
PYTHONPATH=src python3 -m unittest tests.test_tts.TtsTests.test_unresolved_katakana_only_change_voice_routing
node --test --test-name-pattern='unresolved katakana' tests/studio.test.js
python3 -I tools/skill/test_mcp.py
```

**#9 · T6**　[共用断言表](../../tests/lint_parity.json)引用黄金集原始输入，另存 D1–D3。两端独立读取同一份预期，排序比较时保留重复项。修正前 Studio 首先在 G48 报 75 而非 67，另外缺少同形异义词提示和 25 字警告。修正后五端 11/11 逐项一致。表情按一个码点计。首轮复核发现 U+0085 会使 24 字原稿多扣 8 分，U+FEFF 则相反。补测 U+001C–U+001F、U+0085、U+3000 和 U+FEFF 在阈值与注释边界的处理。另测去首尾空格、拼音与英语边界、日中两种写法去重及输入转义。

```sh
PYTHONPATH=src python3 -m unittest tests.test_linter.LinterTests.test_exact_lint_results_shared_with_studio
node --test --test-name-pattern=lint tests/studio.test.js
```

**#10 · T4**　0.2.0 跟读区只列「ついたち」。加入两种读法后，执行 `node --test --test-name-pattern='一日 hint' tests/studio.test.js`。分别检查单词、前后空白、带标点、带月份、「一日中」、其他输入及清空。模拟日语音色应只读「ついたち」。三种复制结果都不包含解释。

本地用 Chromium 在 320 和 390 像素宽的浅色界面以及 1180 像素宽的深色界面复查。输入「一日」，检查跟读区的两组说明、无障碍树中的状态区域和剪贴板，再在同一页切换 C15、C14、C16 和空输入。两组说明在窄屏分行，宽屏并列，切换后没有遗留提示。未使用实体手机或读屏软件听验。

## 回归命令与实测

```sh
python3 tools/repo/check_private.py
python3 tools/docs/check_docs.py
python3 tools/skill/check_skill.py
python3 tools/skill/sync_skill.py --check
python3 tools/studio/build_studio.py --check
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m trilingual eval
node --check studio/lexicon_bundle.js
node --test tests/studio.test.js
```

- 0.2.0 基线 Python 62/62，黄金集 52/52，Studio 22/22。文档、隐私、Skill 和 Studio 同步检查通过。
- 从当前源码构建 wheel，在仓库外虚拟环境安装。复用环境里已安装的 MCP SDK。wheel 评测 52/52，项目级安装副本与原包一致，独立脚本在禁用第三方包时 `doctor` 五项通过。用 [MCP 测试脚本](../../tools/skill/test_mcp.py)分别对 wheel 和安装后的 Skill 完成五个只读工具及异常恢复验证。依赖库对 `lifespan` 类型标注发出警告，调用成功。
- [更新记录测试](../../tests/test_readme_history.py)另覆盖同日多条、日期倒序、空摘要和三语来源不一致等情况。远端 CI 结果以当前 PR 为准。
- 本次基线测试未验证宿主内的多轮触发、真实音频或实体设备。

## T9 并行开发

运行 `python3 -m unittest discover -s tests -p test_start_work.py -v`。在临时本地仓库构造落后主线和未提交的编辑，不需要 GitHub 凭证。

- 并发开两条新分支，各自暂存同名文件的不同内容。核对两份文件、索引、起始提交、原目录和远端分支。另从已有 worktree 启动，核对目录始终位于主目录旁。
- 显式指定原目录的 `GIT_INDEX_FILE`，应在运行 Git 前停止。核对原索引逐字节不变，未暂存的编辑仍在，未创建新分支。
- 本地或远端重名、目标目录存在、非法输入、远端断开均应失败。再从两处抢同名分支，只能有一方成功。
- 在 GitHub 打开该 PR 的最新 CI 摘要，核对源码及 ZIP 链接中的完整提交号等于 PR head。更新分支后旧摘要仅代表上次运行。交接、目录归属、链接对应的实际效果由审阅者复核，CI 不读取开发者机器。
