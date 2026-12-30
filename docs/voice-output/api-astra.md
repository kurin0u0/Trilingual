# 读音计划接口

```sh
PYTHONPATH=src python3 -m trilingual ssml --readings 'テストは完了しました。'
printf '%s' '我还要去银行还款。' | python3 tools/voice/synthesize.py
```

Python 使用 `trilingual.to_reading_plan(text, options=None, lexicon=None)`，与 `ssml --readings` 一样按 Trilingual 语境返回数组。可传入现有 `ConvertOptions` 与 `Lexicon`。CLI 复用 `--mixed`、`--false-friends`、`--wasei`、`--script` 和 `--lexicon`。原词库 JSON 结构、`ssml --segments`、SSML 与 MCP 默认响应保持不变。两种 JSON 输出选项互斥。下例截取一段。

```json
{
  "lang": "zh-CN", "bucket": "zh", "text": "完了",
  "surface": "完了", "source_start": 4, "source_end": 6,
  "terms": [{"start": 0, "text": "完了", "pinyin": "wánliǎo"}]
}
```

- `source_start` 与 `source_end` 按原文 Unicode 码点计数，从零开始，左闭右开。全角折叠不改变坐标。`surface` 保留原文，`text` 为各语种的朗读文字。
- 可选 `terms` 的 `start` 相对段内 `text` 计数，词项按顺序排列且不可重叠。可选 `warning` 记录待核对处。
- [合成工具](../../tools/voice/README.md)的 `--source segments` 接受上述数组，也接受只提供 `lang` 和 `text` 的数组。单段可给出同语种 `reading` 或纯汉字对应的数字调 `pinyin`，覆盖该段的自动词项。切换 `--baseline` 请从普通原稿重新生成，已提供的读音会保留。
- 模型输出 JSON 包含 `segments`、`voice`、`speed` 和 `sample_rate`。段内新增 `phonemes`、`start_ms`、`end_ms`，时间为模型估计。含这些输出字段的对象只用于检查。
- Python 无法对齐时抛出 `ValueError`。命令行对不支持的输入报错并以 2 退出。每次最多 16 KiB 输入、510 个 Kokoro 符号，WAV 只写入新文件。

## 第三阶段可选入口

合成时加 `--prosody` 选择实验模式，省略时复现第二阶段。只支持已验证的 Kokoro v1.0 导出文件。要求同时指定 `--output` 和 `--models`，不能与第一阶段的 `--baseline` 同用。不符合条件时明确报错。对照两侧的读音计划相同。

## 第四阶段可选入口

`synthesize.py --clarity` 包含第三阶段处理。它与 `--prosody`、`--baseline` 互斥，要求指定 `--models` 和新的 `--output`，只接受默认组合 `zm_yunxi+am_michael+jm_kumo`。成功时 JSON 另含 `prosody: true`、`clarity: true` 和 `speaker_weights: [1,4,1]`，配比按组合顺序标注，仅指说话人部分。

`compare_prosody.py --clarity` 生成 24 对 WAV，清单的 `before` 代表第三阶段，`after` 代表第四阶段。省略该开关仍生成第二、三阶段的 30 对对照。`check_english.py`、`measure_speaker.py` 和 `measure_prosody.py` 读取本地清单，向标准输出写入 JSON。[用法与依赖](../../tools/voice/README.md)

## 审阅后的读音修正

读音计划从 UTF-8 文件或字节流获取原文时保留 CRLF 和单独的 CR，避免后续区间偏移。明确询问开始、结束时间的「何時に」保留日语。英文词后紧接「はいらない」「はいりません」等否定活用时，默认按助词「は」加「要る」处理并标记歧义。若原意是「入る」，可以显式提供 `reading`。不跨句号推断，也不改「にはいらない」「へはいります」。

## 第二轮可选入口

单句使用 `synthesize.py --balanced`，与 `--prosody`、`--clarity` 及 `--baseline` 互斥。需指定模型和新输出文件，仅支持默认组合。成功时返回 `prosody: true`、`balanced: true`、`speaker_weights: [1,2,1]`。时标相对最终 WAV。

`compare_prosody.py --balanced` 生成独立的 18 对清单，`before` 为 clarity，`after` 为 balanced。与 `--clarity` 互斥。测量命令新增 `timing`，涵盖两版总时长、发声区间和首尾低能量时长。[完整命令](../../tools/voice/README.md)

跨语种助词保护也覆盖普通话音读词后的「はいらない」「はいりません」，以及同一句中紧跟外语词的句末助词「は？」。独立的感叹「は？」仍由日语前端处理。扩大「何時です」「何時でした」「何時に」等问时语境，保留「何時も」「何時になく」「何時までも」等习惯表达的「いつ」。

`synthesize.py --compact` 使用与 `--clarity` 相同的模型、默认音色与输出约束，JSON 在第四阶段的字段之外包含 `compact: true`。该字段代表启用裁边，原始留白不足或裁剪会丢失语段时可能不改变长度。四个控制选项与基线均互斥。`compare_prosody.py --compact` 与另两种配对选项互斥，生成 12 对 `clarity` 和 `compact` 录音。每对只合成一次，清单中的时标均相对于对应文件。

## 第三轮可选入口

`synthesize.py --timbre` 要求指定本地模型、默认三人组合和新 WAV 文件，与 `--baseline`、`--prosody`、`--clarity`、`--compact`、`--balanced` 互斥。保留第四阶段输出字段和配比，`timbre: true` 表示启用处理，回退时可能不改变内容。

`compare_prosody.py --timbre` 单次合成每句的 A、B 两版，共 16 对。A 为 clarity，B 为 timbre。清单按相邻的两句组成一组，`category` 标明肯否短语的语言，`negative` 是本句标签，`cue_index` 是语段的零基索引，`cue` 和 `opposite` 为本句与对句短语。它们不参与合成。

`check_contrast.py` 接收此清单、识别器类型与本地目录。输出 `auto`、`forced`、`local` 三种条件，英语按完整词序列计布尔值。肯否短语有 `target`、`opposite`、`unknown`、`conflict` 四类。汇总中的 `pairs` 要求组内两句都为 target，计数为零的类别可能省略。`measure_timbre.py` 检查时标和非语段波形，并逐组剔除两句重测余弦。[复现命令](../../tools/voice/README.md)

## 第四轮

独立脚本 `tools/voice/compare_locked.py --models DIR --out NEW_DIR [--seed N] [--text TEXT]`。默认使用冻结语料。单句只需原文，输出目录必须新建。实验分为 stress、duration、speaker，各自导出对照清单和单声道 24 kHz PCM16 WAV。清单中 before、after 的 segments 表示用于计时和评测的第四阶段参考计划，实际解码输入另列并标注原因，禁止将参考音素当作重音版实读。自定义句没有标准答案。旧命令与 API 不变。
