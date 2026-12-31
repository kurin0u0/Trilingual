# 翻译入口

[规格](spec-astra.md) · [处理步骤](lld-astra.md)

| 请求 | 预期 |
| --- | --- |
| 用 $trilingual 把「别勉强自己。」译成三语并用 | 无理しないで。 |
| Translate “Can you confirm it at today's meeting?” into Trilingual. | 今日の meeting で确认できますか？ |
| 「今日のミーティングで確認します。」を三語併用の読み上げ用にして | きょうの meeting で quèrèn します。 |
| 把这句分别译成中文、英语和日语 | 普通多语翻译，跳过本入口 |

从 [Skill](../../skills/trilingual/SKILL.md) 的[翻译指南](../../skills/trilingual/references/translation.md)查看混排和 Markdown 示例。纯聊天可粘贴[短指令](../../presets/system-prompt.trilingual.md)。通过自然语言指定原文、目标和可选视图，不要求语言代码。缺少原文时请用户贴出原文。遇到范围外正文时说明支持的三种源语言并请提供其中一种。确切含义影响译法且上下文不足时只问该处。

现有 `trilingual_convert` 与 `convert --format json` 仅接收准备好的日语正文。参数、错误码、数据结构、词库格式、五个 MCP 工具和语音契约均不变。词条补充及相应读音见[处理步骤](lld-astra.md)。
