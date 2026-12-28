# Trilingual v1：验收表（Neon）

每条 AC 的原文在 [PRD](../01-requirements/prd-neon.md#user-story-和-ac)，这里写短句、验证方式与当前状态。

- **单元**：`PYTHONPATH=src python3 -m unittest discover -s tests -v`。
- **评测**：`PYTHONPATH=src python3 -m trilingual eval`。
- **卫生**：`check_private.py`、`check_docs.py`、`check_skill.py`、`build_studio.py --check`。
- **Owner 验收**：本次朗读按云机真实合成和浏览器播放录回验收。Skill 在隔离项目安装并执行独立脚本。见[发布验收报告](../05-delivery/releases/2026-12-28-trilingual-0.1.0-astra.md)。

| AC | 要验证的 | 怎么验证 | 结果 |
| --- | --- | --- | --- |
| 1.1 | `SKILL.md` 合规 frontmatter、≤220 行、渐进式链接有效 | 卫生 (`check_skill.py`) | 已通过 |
| 1.2 | `.agents/skills.json` 与 `install-skill` 覆盖四大 Agent 且支持 `--dry-run` | 单元 (`test_cli.py`、`test_installer.py`) | 已通过 |
| 1.3 | `skills/trilingual/` 复制到独立临时目录仍可零依赖执行 | 单元 (`test_skill_packaging.py`) | 已通过 |
| 2.1 | 熟字训与训读复合词保留日语，口语版出正确假名 | 单元 + 评测 | 已通过 |
| 2.2 | 送假名动词不被误拆，单字音读 `-じる` 动词正确转中文 | 单元 + 评测 | 已通过 |
| 2.3 | 片假名拟声词与强调原生词保留日语 | 单元 + 评测 | 已通过 |
| 2.4 | 片假名外来词、复合词、和制英语、非英语外来词与 `-る` 动词正确转换且不误截断 | 单元 + 评测 | 已通过 |
| 2.5 | 重箱/汤桶混合读音支持 `split`、`keep-ja` 与 `literal-on`（含假名语音分段） | 单元 + 评测 | 已通过 |
| 2.6 | 同形异义词支持 `literal` 与 `semantic` | 单元 + 评测 | 已通过 |
| 3.1 | 六种输出格式完整可用 | 单元 (`test_converter.py`) | 已通过 |
| 3.2 | 全套策略开关与 `--lexicon` 自定义覆盖可用 | 单元 (`test_converter.py`, `test_lexicon.py`) | 已通过 |
| 3.3 | 英文与带调拼音空格排版干净，不紧贴全角标点 | 单元 + 评测 | 已通过 |
| 4.1 | 缺少日语语法骨架判 `FAIL` (`MISSING_JA_BACKBONE`) | 单元 + 评测 | 已通过 |
| 4.2 | 漏转片假名外来词判 `FAIL`，不误报拟声词 | 单元 + 评测 | 已通过 |
| 4.3 | 熟字训误标拼音判 `FAIL` (`WRONG_JUKUJIKUN_PINYIN`) | 单元 + 评测 | 已通过 |
| 4.4 | 输出 0–100 Flow Score 与 `--json` | 单元 (`test_linter.py`, `test_cli.py`) | 已通过 |
| 5.1 | 相邻同语种 TTS 片段正确合并、标点归属自然 | 单元 (`test_tts.py`) | 已通过 |
| 5.2 | W3C SSML 合法 XML，含 `ja-JP`/`zh-CN`/`en-US` 与 `--rate` | 单元 (`test_tts.py`) | 已通过 |
| 6.1 | `studio/index.html` 离线可用，JS 语法通过 | `node --test tests/studio.test.js`、wheel 隔离安装 | 已通过 |
| 6.2 | Studio 覆盖转换、多语朗读、Linter、陷阱检索与提示词生成 | Node 设备音色回调、Chromium 离线合成录回 | 本轮验收通过，67 段示例完成，三语自测五段均有信号。未测实体扬声器 |
| 6.3 | `studio/lexicon_bundle.js` 与 `data/lexicons/` 零漂移 | 卫生 (`build_studio.py --check`) | 已通过 |
| 7.1 | `trilingual drill` 三档练习可用 | 单元 (`test_cli.py`) | 已通过 |
| 7.2 | `presets/` 三份非 Skill 模板完整 | 卫生 (`check_docs.py`) | 已通过 |
| 8.1 | `check_private.py` 拦截私人信息 | 卫生 (`check_private.py`) | 已通过 |
| 8.2 | `check_docs.py` 校验链接、三语 README、流程文档与模板 | 卫生 (`check_docs.py`) | 已通过 |
| 8.3 | CI 覆盖卫生检查、单元测试与黄金评测 | GitHub Actions CI | [基线已通过](https://github.com/kurin0u0/Trilingual/actions/runs/52068729452) |

## 0.2.0 跨客户端补充验收

- 1.1 已验证 Codex 客户端发现 Skill、读取显示名和默认示例。普通聊天按需启用并区分多语分别翻译。
- 1.2 已验证含空格和日文路径、独立 Gemini CLI 和 Cursor Skill 目标以及原有安装范围。
- 1.3 已验证隔离脚本、五个 MCP 工具在两个入口的真实调用、失败后恢复及语音分段。详见[验收报告](../05-delivery/releases/2026-12-28-trilingual-0.2.0-astra.md)。
