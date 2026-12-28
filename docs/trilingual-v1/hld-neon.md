# Trilingual v1：概要设计（HLD）（Neon）

- 节点：`trilingual-v1`

## 系统架构图

```mermaid
flowchart LR
    LEX["data/lexicons/*.json<br/>七份三语词库"] --> CORE["src/trilingual/<br/>分词 · 转换 · Linter · SSML · CLI"]
    LEX --> SYNC_S["tools/skill/sync_skill.py"]
    CORE --> SYNC_S
    SYNC_S --> SKILL["skills/trilingual/<br/>SKILL.md + references + _bundle"]
    LEX --> SYNC_W["tools/studio/build_studio.py"]
    SYNC_W --> STUDIO["studio/index.html + lexicon_bundle.js + voices.js<br/>离线交互工作室"]
    CORE --> EVAL["eval/golden_cases.jsonl<br/>52 条黄金评测"]
    SKILL --> AGENTS["Antigravity · Claude Code · Codex · Cursor"]
    CORE --> TTS["W3C SSML / TTS Segments<br/>ja-JP · zh-CN · en-US"]
```

## 核心数据流

1. **输入与词库加载**：`Lexicon.load()` 读取七份 JSON 词库并支持合并用户自定义 `--lexicon` 覆盖文件。
2. **形态切分与语种判定（`segmenter.py`）**：按「标点 → 拉丁数字 → 外国当て字 → 片假名整段（拟声/原生表 → 英语词表 → 拟声启发 → DP 复合拆分 → 未登录标记）→ 多字词库最长匹配 → 汉字段（单字音读动词 → 送假名守卫 → 词库拆解 → 627 字常用汉字后备表）→ 平假名语法骨架」顺序生成 `list[Token]`。
3. **多视图渲染（`converter.py`）**：由同一份 `list[Token]` 无状态派生 `natural`、`ruby`、`spoken`、`breakdown`、`html`、`json` 六种视图与三语占比统计。
4. **质检与语音（`linter.py` / `tts.py`）**：`lint()` 独立审核任意人类或 LLM 产出的三语文本；`to_tts_segments()` 与 `to_ssml()` 合并相邻同语种片段并输出标准多语 SSML。
5. **双产物同步**：`tools/skill/sync_skill.py` 与 `tools/studio/build_studio.py` 保证仓库源码、独立 Skill 包和离线网页工作室始终同源、零漂移。

## 安装后的资源

[ADR 0004](../adr/0004-runtime-resources-astra.md) 说明 wheel 如何使用同源词库、评测、Studio 和可复制的 Skill。独立 Skill 脚本固定从自己的 `_bundle` 导入引擎。

Studio 用同一份分段生成 SSML 和朗读队列。[ADR 0005](../adr/0005-offline-voices-astra.md) 说明设备语音和可选合成器如何在浏览器内播放。Python 服务只提供静态文件。

## 0.2.0 客户端边界

[ADR 0006](../adr/0006-portable-agent-tools-astra.md) 约定 Skill、本地 stdio MCP 和纯文本入口。前两者共用 `src/trilingual/`，普通聊天依靠独立指令卡。五个工具均不接收文件路径，不负责安装、网络监听或播放。
