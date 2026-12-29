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
