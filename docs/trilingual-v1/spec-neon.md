# Trilingual v1：Spec（Neon）

- 节点：`trilingual-v1`。2026-12-27 初始化。
- 来源：[PRD](../01-requirements/prd-neon.md)、[技术方案](../02-design/trilingual-v1-proposal-neon.md)。
- 其他文档：[验收表](ac-neon.md)、[测试清单](tdd-neon.md)、[概要设计](hld-neon.md)、[详细设计](lld-neon.md)、[接口说明](api-neon.md)、ADR [0001](../adr/0001-agent-skill-standard-and-standalone-bundle-neon.md) [0002](../adr/0002-zero-dependency-lexicon-engine-plus-llm-skill-neon.md) [0003](../adr/0003-trilingual-strata-and-edge-case-policy-neon.md)。

## 目标

交付一套零外部依赖、跨 AI 平台可用的 Trilingual Agent Skill 与完整配套工具集（词库、Python 引擎与 CLI、三语 Linter、W3C SSML 导出、分级练习、离线交互 Studio、多平台预设与参考 refiLLMe 的协作/CI 体系），使人与 AI 都能稳定创造并停留在「日语语法 + 音读中文 + 片假名英语」的三语并用状态。

## 范围

| User Story | 这个节点做什么 |
| --- | --- |
| US-1 跨平台 Agent Skill | 全部：`skills/trilingual/`、`.agents/skills.json`、`install-skill`、独立运行时打包与校验 |
| US-2 高精度三语判定与转换 | 全部：七份词库、送假名守卫、DP 片假名复合拆分、混合读音、同形异义词、和制英语与 `-る` 动词 |
| US-3 多格式输出与读音辅助 | 全部：`natural`、`ruby`、`spoken`、`breakdown`、`html`、`json` 与全套策略开关 |
| US-4 三语 Linter 与 AI 自检 | 全部：语法骨架检测、漏转片假名检测、熟字训误标检测、新字体提醒、0–100 评分与 JSON 输出 |
| US-5 多语语音分段与 SSML | 全部：`to_tts_segments()` 与 W3C SSML 导出 |
| US-6 离线交互式 Studio | 全部：`studio/index.html`、`tools/studio/build_studio.py` 与 `trilingual serve` |
| US-7 练习题与非 Skill 预设 | 全部：`trilingual drill` 与 `presets/` 三份即用模板 |
| US-8 公开仓库卫生与自动化回归 | 全部：`check_private.py`、`check_docs.py`、`check_skill.py`、`unittest`、52 条黄金评测与 CI |

不做：可选 MeCab/Sudachi 后端（留作下一节点）、本地神经 TTS 音频文件渲染、PyPI 自动发版。

## 目录和负责人

| 目录 | 放什么 | 原定负责 |
| --- | --- | --- |
| `data/lexicons/`、`eval/`、`tools/repo/` | 七份三语词库、黄金评测集、隐私扫描 | Gemini |
| `src/trilingual/`、`tests/`、`skills/trilingual/scripts/` | 引擎、Linter、SSML、CLI、安装器、单元测试 | ChatGPT |
| `studio/`、`skills/trilingual/` 文档、`presets/`、三语 README、`docs/images/`、`tools/docs/` | Studio 界面、Skill 文档、预设、Hero 图与说明 | Claude |
| `.github/workflows/`、`tools/skill/`、`tools/studio/`、`pyproject.toml` | CI 与同步校验脚本 | Grok（接入前由 Gemini 做） |

本节点初始基线由 Gemini (`-neon`) 一次性构建完整骨架与实现，后续按派活单分工演进。

## 安装边界

从仓库构建的 wheel 应可在源码目录外完成转换、质检、评测、启动 Studio 和安装 Skill。重复安装默认保留已有目标，更新需显式指定。见 [安装与更新](api-neon.md#安装与更新) 和 [ADR 0004](../adr/0004-runtime-resources-astra.md)。

## 离线朗读与首版分发

Studio 支持逐语种检查设备音色和固定例句试听。需要补充语音引擎时，用户可以自行导入经过校验的 eSpeak NG。该选项不改变零依赖的默认安装。独立 Skill、Studio 和完整 CLI 分别打包，均随附 MIT 许可。

## 调用 Skill（US-1，0.2.0）

支持一次性转换、持续对话、退出、跟读、质检和逐题练习。按用户意图启用，普通翻译不会自动进入三语并用。客户端可以使用完整 Skill、只读 MCP 工具或无工具短指令卡。核心运行时继续只依赖 Python 标准库。
