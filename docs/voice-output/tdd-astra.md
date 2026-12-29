# 自动读音测试设计

| 防止的回归 | 测试方法 |
| --- | --- |
| 分段后拼音或原字位置丢失 | [读音计划测试](../../tests/test_readings.py)覆盖连词、标点、全角、混读和自定义词库。JSON 往返后核对源串与偏移，拒绝词项错位和重叠 |
| 语境规则误伤普通词和人名 | 同句「一日」异读、还与得、はまださん、へはいります。检查否定、助词与缩写实际发音符号 |
| 词库音节被引擎重新选调 | [词库测试](../../tests/test_lexicon_speech.py)遍历整词、混合词部件、单字和动词词干，按字数和标调反向校验，检查模型支持的符号 |
| 旧消费者无法使用 | [CLI](../../tests/test_cli.py)、[SSML](../../tests/test_tts.py)、[原型](../../tests/test_voice_prototype.py)并行验证旧接口与新计划 |
| 有音素但某段没有声音 | [可选真实模型测试](../../tests/test_voice_prototype.py)逐句回放 20 组标准稿。检查每个区间和非静音波形 |

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m trilingual eval
node --test tests/studio.test.js
PYTHONPATH=src TRILINGUAL_KOKORO_DIR="$MODELS" .venv/bin/python -m unittest discover -s tests -v
```

本轮配置可选模型的 116 项 Python 测试通过。常规环境跳过 4 项可选测试。转换评测 52/52，Studio 29/29。安装和对照命令见[合成工具](../../tools/voice/README.md)，样音的检查结果见[验收记录](ac-astra.md)。

## 第三阶段预先确定的检查

先用开发句检查静音、重复标点、问句、英文词组、短日语助词和否定。检查控制前后音素逐字相同，前导与末尾填充不变，不调整无声段、标点两侧或明显超出语音范围的基频。确认实验开关不改变原路径。

保留集由独立会话在第二阶段版本上准备，SHA-256 为 `b6c1b4bd072303b8f191f4c6c5f16d0afba86b31d10bd5156867bbc5e278e001`。三组各十句，共九句带否定。锁定实现后才解封。两份盲听卷各随机打乱句序，每卷两种条件各在 A 位出现 15 次，同题的两个版本在两卷中对换。按实际答案解码，漏答、持平与听不准分别统计。

[第三阶段测试](../../tests/test_prosody.py)覆盖空格与标点定位、模型摘要、音色表不变性、基频边界、实际音频合成、固定测试集、音量匹配、问卷配平及答卷解码。带模型的测试共 123 项通过。两份页面共 120 条嵌入音频均与调平后的源音频逐样本一致。离线内容在 Chromium 下检查了 320、390 和 1280 像素宽度，复核连播、换题、填写和 JSON 导出。机器测试的临时答卷不进入听者结果。
