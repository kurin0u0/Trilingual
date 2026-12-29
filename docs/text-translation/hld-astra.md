# 翻译概要设计

[规格](spec-astra.md) · [决策](../adr/0009-translation-in-host-astra.md)

[Skill](../../skills/trilingual/SKILL.md) 根据外层意图选择任务。听写先走[听写指南](../../skills/trilingual/references/dictation.md)，另有翻译要求才追加译文。其余翻译请求在问答路径前处理。入口沿用现有名称和安装位置。

宿主读取整篇上下文，逐段保留结构并组织日语稿。可用时由现有转换器提供读音、词界和警告，缺少工具时直接按语言规则处理。宿主检查含义，复原受保护的内容，按请求交付视图。中间稿只用于本次处理。

[短指令](../../presets/system-prompt.trilingual.md)、Claude 命令与 Cursor 规则复用同一意图判断。脚本和词库不承担跨语言翻译。
