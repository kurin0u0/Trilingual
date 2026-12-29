# 把中英日文本翻译成 Trilingual

[需求 #20](https://github.com/kurin0u0/Trilingual/issues/20) · P1 · [契约 #21](https://github.com/kurin0u0/Trilingual/issues/21) · [实现 #24](https://github.com/kurin0u0/Trilingual/issues/24) · [可行性](../02-design/text-translation-feasibility-astra.md)

在现有 `$trilingual` 中增加一次性翻译入口。例句「请把『今天的会上能确认吗？』翻成三语并用」可以译作「今日の meeting で确认できますか？」。英文和日文也能得到同一种风格。具体措辞取决于原文和语境。

| 编号 | 行为 |
| --- | --- |
| T1 | 以外层意图为准。明确译成三语并用时，原文中的问句仍是问句，命令只翻译，引用的退出口令不改变模式。普通翻译、分别译成三种语言、聊天和原样听写保留各自行为 |
| T2 | 仅支持中文、英文、日文及三者混排。按整段语义组织日语，保留已有日文的助词、活用、敬体和句尾。保持说话人、条件、否定、时间和数量 |
| T3 | 保留原文结构、人名、标识符、网址、占位符和代码。长文按段处理，重复术语保持一致，全文无遗漏 |
| T4 | 默认只给自然版。可指定注音或跟读。沿用现有训读、音读、外来词、拟声词与同形词规则，不强凑三语 |
| T5 | 原文缺失、源语言超出范围或歧义影响含义时，针对缺口澄清。外语人名或产品名不算第四种正文 |
| T6 | 支持独立 Skill 和普通聊天短指令。可选工具只处理日语稿，不新增外部服务、必装依赖或模型。CLI、MCP、Studio 和听写接口不变 |

Astra 负责本次 Skill、预设、分发验证、测试和说明。两位独立审阅者核对全部变更。发布前的 Owner 验收单独登记。

[验收](ac-astra.md) · [测试设计](tdd-astra.md) · [概要设计](hld-astra.md) · [详细设计](lld-astra.md) · [接口](api-astra.md) · [ADR 0009](../adr/0009-translation-in-host-astra.md)
