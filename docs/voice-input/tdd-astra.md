# 混说听写的测试设计

[验收卡](ac-astra.md) · [接口契约](api-astra.md)

| 覆盖 | 测试方法 | 预期 |
| --- | --- | --- |
| V1、V3、V5 | 用未带答案的音频、单语粗稿和带指令的引文，在支持 Skill 的宿主手验 | 保持原文，按位置确认，不执行原话 |
| V2 | `tests/test_dictation.py` 用标准库合成 PCM 和可控的识别结果，包含无停顿时的 4 秒重叠窗口、切段阈值前后、孤立脉冲、长尾静音、末尾不足一毫秒与指定选区 | 独立流，按原文件时间排序。整句与分段都保留，提示与文字分离 |
| V4 | 静音、坏格式、文件截断、超长、越界、缺包、空解码 | 出错无半份结果，静音不跑模型，空解码不能伪造语音 |
| V5、V6 | 全套回归、独立安装、从其他工作目录启动 | 不改原有输出，无 SDK 仍能使用转换与朗读 |
| V2 试验 | 用同组公开单语录音按顺序拼接，各测保留停顿和去掉停顿的版本 | 分别报告整句、局部和指定区间恢复情况，不计入单人真人准确率 |

## 复现命令

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m trilingual eval
node --test tests/studio.test.js
python3 tools/repo/check_private.py
python3 tools/docs/check_docs.py
python3 tools/skill/check_skill.py
python3 tools/studio/build_studio.py --check
```

契约阶段基线为 67 个 Python 测试、29 个 Studio 测试、52 条黄金评测全部通过。新用例先验证失败，再随原型记录结果。

## 原型验证 · 2026-12-29

[实现单 #17](https://github.com/kurin0u0/Trilingual/issues/17) 的[自动测试](../../tests/test_dictation.py)先因脚本缺失失败。补上脚本后，独立安装用例仍因缺少指令与清单失败。用真实识别器试跑时，一帧的脉冲被当成独立语段。补一个失败用例后，过滤长选区中的孤立单帧。9 项新增用例通过。识别输出使用可控的替身，覆盖的是切分、保真、错误与安装行为。

在源码目录之外，从 wheel 安装到空项目，逐个文件比对独立 Skill，运行 doctor 和转换。wheel 与独立包各自通过 5 个 MCP 工具的标准输入输出测试。下面的离线试验调用该独立包里的脚本。

## 用公开样本复验

使用 Python 3.12、CPU、sherpa-onnx 2.0.4 和 [sherpa-onnx 发布页](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) 中的 `sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17`。采用该目录的 int8 权重、词元表与 test_wavs。模型和录音不入库。按上游许可在已备好这些资源的环境里复验。

按 en.wav、ja.wav、zh.wav 顺序拼接各文件的 PCM 帧。第一组保留全部帧。第二组分别取 [1050, 6560)、[500, 6160)、[670, 5150) 毫秒，均不加间隙。保存为单声道 16 kHz PCM16 WAV。每组用[接口示例](api-astra.md)对完整文件运行一次，不向脚本透露拼接位置。

| 输入 | 整段解码 | 自动复听 |
| --- | --- | --- |
| 保留停顿，19.944 s | 只有英语和日语，丢失中文 | 900–7200、7480–13480、14840–19660 ms 分别得到英语、日语、中文，最后一段恢复「开放时间早上九点至下午五点」 |
| 去掉首尾静音，15.650 s | 英语只剩一个词，部分中文被错写 | 7 个重叠区间依次提示 en、en、ja、ja、ja、ja、zh。能找回大段英语，中文开头仍有误识别 |

对第二组额外传入已知边界 `--window-ms 11170 15650`，整段输出恢复了完整的中文时段。这个结果用到了人工提供的范围。英文末词在不同切法下出现 code 和 gold 两种候选，因此不把片段自动拼成定稿。两组都是不同单语录音的拼接，尚未验证单人一句内自然切换。真人听验按[验收卡](ac-astra.md)另计。
