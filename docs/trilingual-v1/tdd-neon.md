# Trilingual v1：测试清单（TDD）（Neon）

- 节点：`trilingual-v1`
- 关联规格：[Spec](spec-neon.md) · [验收表](ac-neon.md)

## 测试矩阵

| 类别 | 测试文件 | 覆盖风险 | 运行命令 |
| --- | --- | --- | --- |
| 词库完整性 | `tests/test_lexicon.py` | JSON 结构、必填字段、零重复、零跨表冲突、自定义 `--lexicon` 覆盖 | `PYTHONPATH=src python3 -m unittest tests.test_lexicon` |
| 分词与语种判定 | `tests/test_segmenter.py` | 熟字训、训读复合词、送假名动词（`下がった`/`飲みながら`/`見直す`）、单字音读动词（`信じる`/`感じる`）、重箱/汤桶、DP 片假名复合拆分、未知片假名不误截断、未知 `ABAB` 拟声词、外国当て字（`珈琲`） | `PYTHONPATH=src python3 -m unittest tests.test_segmenter` |
| 多格式转换 | `tests/test_converter.py` | `natural`/`ruby`/`spoken`/`breakdown`/`html`/`json`、同形异义词 `literal`/`semantic`、`simplified`/`shinjitai`、遍历 28 个混读词，比较 `literal-on` 与 `split`，验证 `keep-ja`、假名语音段和旧词库回退、`wasei` 两档、带调拼音与全角标点空格规则 | `PYTHONPATH=src python3 -m unittest tests.test_converter` |
| 三语 Linter | `tests/test_linter.py` | 缺失日语语法骨架、漏转片假名外来词、熟字训误标拼音、拟声词不误报、新字体提醒、分数边界 | `PYTHONPATH=src python3 -m unittest tests.test_linter` |
| TTS 与 SSML | `tests/test_tts.py` | 同语种片段合并、标点归属、XML 合法性与特殊字符转义、`<prosody rate>` | `PYTHONPATH=src python3 -m unittest tests.test_tts` |
| CLI 与安装器 | `tests/test_cli.py`、`tests/test_installer.py` | `convert`/`lint`/`lookup`/`ssml`/`drill`/`eval`/`install-skill --dry-run`、保留已有文件、显式升级、链接与目录冲突 | `PYTHONPATH=src python3 -m unittest tests.test_cli tests.test_installer` |
| 独立 Skill 打包 | `tests/test_skill_packaging.py` | 把 `skills/trilingual/` 复制到隔离临时目录后脱离仓库运行 `trilingual_tool.py` | `PYTHONPATH=src python3 -m unittest tests.test_skill_packaging` |
| Studio 离线交互 | `tests/studio.test.js` | 短句和复合外来词、长串、本地音色选择和缺失提示、切换语速与输入、取消朗读后迟到的回调 | `node --test tests/studio.test.js` |
| 安装包 | [CI](../../.github/workflows/ci.yml) | 构建 wheel，在仓库外用空白虚拟环境运行评测、安装 Skill 与 Cursor 规则、执行独立转换并检查 Studio 资源 | `core-and-eval` 最后一步 |
| 黄金评测回归 | `tests/test_eval_regression.py` + `eval/golden_cases.jsonl` | 52 条覆盖五大陷阱与 Linter 正负例的端到端回归，要求 ≥95%（目标 100%）通过 | `PYTHONPATH=src python3 -m trilingual eval` |
| 仓库卫生 | `tools/repo/check_private.py`、`tools/docs/check_docs.py`、`tools/skill/check_skill.py`、`tools/studio/build_studio.py --check` | 隐私泄露、断链/锚点失效、三语 README 漂移、流程文本缺失、模板字段缺失、独立包与 Studio 词库漂移 | 见 `CONTRIBUTING.md` 第 6 节 |

## 可选的浏览器音频验收

1. 安装 Python Playwright 和 Chromium。用 `npm pack --ignore-scripts @echogarden/espeak-ng-emscripten@0.3.5` 取得原始压缩包，放在仓库外。也可以使用 Studio 里的手动下载链接。
2. 运行 `python3 tools/studio/test_audio.py /path/to/pack.tgz --output /path/to/test.webm`。可用 `--studio` 指向解压的 Studio 或 wheel 安装目录里的 `studio`。脚本拦截外部请求，检测固定例句的五个 Web Audio 音源，检查每段峰值、混读高亮和停止后的状态。录回只采集本页输出，不使用麦克风。
3. 在目标设备点 **Test voices**，应依次听到「きょうの」「meeting」「で」「确认」「する」。缺音色时检查是否在首段之前给出提示。导入原始语音包后重试，损坏的包应被拒绝。手机上再测试改文、切换标签、调速和停止。录回只能验证浏览器音频输出，实体扬声器和发音自然度需另行试听。

## 0.2.0 Agent 验证

- `tests/test_agent_tools.py` 比对通用指令卡、Skill 示例和引擎，覆盖含空格的安装路径、标准输入、查词、教学与无 SDK 提示。安装器测试覆盖两个新目标、项目与用户范围、跳过、预检和更新。
- 在安装了 MCP extra 的虚拟环境中，运行 `python3 tools/skill/test_mcp.py --wheel` 和 `python3 tools/skill/test_mcp.py --skill /path/to/trilingual`。官方客户端启动本地进程，检查五个工具的发现与结构化返回、正常的未命中和负面质检、错误参数及随后成功的请求。
- 另在空白项目中安装后重新加载客户端，验证 Codex 的 Skill 列表、默认示例和 `doctor`。只有聊天能力时粘贴通用指令，分别尝试一次性转换、继续、退出和普通翻译。
