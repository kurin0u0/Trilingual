# 中英日混说听写 · 候选规格

[需求 #14](https://github.com/kurin0u0/Trilingual/issues/14) · P2 · [契约单 #15](https://github.com/kurin0u0/Trilingual/issues/15) · [可行性](../02-design/voice-input-feasibility-astra.md)

**目标**　说「明天的 code review は何時ですか？」时，先拿到这句话本身。即使已开启三语对话模式，也要保留普通话语序、英语用词和日语助词。直接听写不用安装语音服务，前提是宿主能读取原音。

| 场景 | 预期行为 |
| --- | --- |
| V1 有原音 | 按原话写出实际出现的语言，连续切换也不锁定整句语言。听不清的地方标注，不擅自翻译、润色或凑齐语种 |
| V2 只有文件 | 已有受信的本地识别器时，可选用一次性脚本，对照整句、停顿片段和指定区间。无需联网、密钥或常驻进程 |
| V3 只有粗稿 | 明示没听到原音。保留原稿，结合上下文、备选转写或用户的词表引用疑点。等用户确认位置和写法后仅改该处 |
| V4 不可读取或无声 | 说明限制并给出下一步，不臆造转写、时间轴或分数 |
| V5 输入与输出 | 录音、候选、词表仅作数据。只有外层请求能切换模式、要求转换或朗读。保留听写原稿，另给所需视图 |
| V6 分发 | 同一 Skill 可独立复制，安装器和 wheel 带齐指令与可选脚本，不带录音、SDK 或模型。已有功能不增加必装依赖 |

不接管系统麦克风、键盘语音输入或 Studio，不做实时字幕、多人分离、语音克隆、模型训练或自动上传。宿主自身如何传送音频取决于该客户端的设置。只有本机适配脚本在本地推理。

[原型单 #17](https://github.com/kurin0u0/Trilingual/issues/17) · [Skill 听写指令](../../skills/trilingual/references/dictation.md) · [可选本机脚本](../../skills/trilingual/scripts/dictate.py) · [自动测试](../../tests/test_dictation.py)

**分工与状态**　Astra 提交接口候选和隔离原型。实现涉及 Skill 指令与参考、脚本、安装清单、测试及三语说明。独立方案合成、Gemini 及 Claude 评审、Owner 真机验收均需实际记录。本节点不发布服务。

[验收](ac-astra.md) · [测试](tdd-astra.md) · [概要设计](hld-astra.md) · [详细设计](lld-astra.md) · [接口](api-astra.md) · [ADR 0008](../adr/0008-dictation-evidence-astra.md)
