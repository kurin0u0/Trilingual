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
