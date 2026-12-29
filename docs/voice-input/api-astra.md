# 听写入口契约

[规格](spec-astra.md) · [处理细节](lld-astra.md)

## Agent

附可读取的音频，在外层请求「用 $trilingual 原样听写这段中英日混说，标出不确定的词」。无歧义时只给转写正文。需要时另列待确认的原片段、候选及依据。仅有文本时说明来源，原样保留。没有任何可用输入时请用户提供可读录音或粗稿。原有 CLI、Python API、五个 MCP 工具、词库和 SSML 格式不变。

## 宿主已有本地识别器时

从 Skill 目录用装有 sherpa-onnx 的 Python 执行。两个位置参数依次为本机音频路径和可信模型目录。用独立的参数传值，不把文件名、转写或词表拼进 shell。仅接受 30 秒以内单声道 16 kHz PCM16 WAV。目录中需有 SenseVoice 的 `model.int8.onnx` 和 `tokens.txt`。

```sh
python3 -I -X utf8 scripts/dictate.py -- sample.wav model-dir
python3 -I -X utf8 scripts/dictate.py --window-ms 800 2400 -- sample.wav model-dir
```

区间用整数毫秒，左闭右开，相对于原音。成功时退出 0，标准输出一行 UTF-8 JSON。以下为示意数据。

```json
{"status":"ok","strategy":"single","whole":"code review","segments":[{"start_ms":800,"end_ms":2400,"language_hint":"en","text":"code review"}]}
```

- `whole` 是选区或完整音频的第一次识别。各 `segments` 为按时间排序的复听候选。起点下取整、终点上取整到毫秒。允许把返回的末尾毫秒值用作选区终点，读取时截到最后一个实际采样点之后。`language_hint` 为模型返回的语种提示，无法判定用 `null`。空文本表示未能辨认。
- `strategy` 为 `single`（短音频，复用整段）、`pauses`（多个停顿片段）、`overlap`（单个长片段，窗口重叠，禁止直接拼接）或 `none`（无活动）。
- 无活动或只有被过滤的孤立脉冲时 `status` 为 `no_speech`，`whole` 为空串且 `segments` 为空。已检测到活动但没有任何识别文字时返回 `unrecognized` 并保留区间。任一结果有文字时为 `ok`，仍需核对。
- 参数、音频、选区、模型或运行时错误退出 2，诊断写入标准错误，不输出半份 JSON。脚本在检查文件前拒绝显式 URL 和 UNC 共享路径。宿主需确保本地路径未指向已挂载的远程目录。若识别器无法使用词元表，检查 `tokens.txt` 与模型是否完整、配套。

## 可选短窗复听

```sh
python3 -I -X utf8 scripts/dictate.py --probe mixed -- sample.wav model-dir
python3 -I -X utf8 scripts/dictate.py --probe ja-grammar --window-ms 500 3500 -- sample.wav model-dir
```

不传 `--probe` 时原有调用、返回字段和判断不变。两种选项都保留 `whole`、`strategy`、`segments`，另给按原文件时间排列的 `probes` 数组。短窗可以重叠，不直接拼接。无声或选区不足 1500 ms 时该数组为空。

| 选项 | 每个短窗的字段 | 使用边界 |
| --- | --- | --- |
| `mixed` | 同 `segments`，即 `start_ms`、`end_ms`、`language_hint`、`text` | 用自动语种核对混说，允许同一窗口内有多种语言 |
| `ja-grammar` | 上述字段及 `ja_candidate` 字符串，未识别时为空串 | 仅限用户在录音外说明日语句法。用日语提示另听相同短窗，不替换 `text` 或语言标签 |

启用短窗时，`status` 的成功条件包括短窗自动识别的非空 `text`。所有自动结果都为空且有活动时仍为 `unrecognized`，即使 `ja_candidate` 非空。复听出错同样退出 2，不输出部分结果。
