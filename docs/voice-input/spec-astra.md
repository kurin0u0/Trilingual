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

## 词汇与句法分开核对

[派活单 #28](https://github.com/kurin0u0/Trilingual/issues/28) 延续[配套体系技术方案](../02-design/trilingual-v1-proposal-neon.md)的分工和[统一规格](../trilingual-standard/spec-astra.md)的逐项验收方法。

- **V1** 先按发音记下词汇，再回听词与词的接缝、否定和句尾。普通话实词多时，短小的日语助词仍可能决定句法。只记录可听到的结构。原话使用中文或英文语序时同样保留。
- **V2** 同一次复听保留整段、原分段和局部候选。识别器默认自动判语种。只有用户在录音外明确说明使用日语语法，才可额外请求日语提示候选，见 [ADR 0011](../adr/0011-grammar-probes-astra.md)。
- **V3、V5** 无原音时不从语法反推定稿。确认某处写法只作用于该处。听写独立于转换、翻译和朗读。

**分工与状态**　Astra 负责原型和本机脚本。评审按[流程 6.3](../00-workflow/collaboration-process-neon.md#63-合并闭环)执行，跨宿主验收另记。本节点不发布服务。

[验收](ac-astra.md) · [测试](tdd-astra.md) · [概要设计](hld-astra.md) · [详细设计](lld-astra.md) · [接口](api-astra.md) · [ADR 0008](../adr/0008-dictation-evidence-astra.md)
