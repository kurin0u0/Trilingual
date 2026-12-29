# 一句话里切换中英日发音

这是一份短句实验。给定日语「今日のミーティングで確認します。」，程序先确定五段读音，再把它们交给同一个本地模型生成一条 WAV。每段都能查看语种、实际送入模型的发音符号和预计时间，便于定位听错的位置。

## 先检查有没有分对

在仓库根目录运行，只需 Python 3.10+。不带 `--output` 时只打印计划，不加载音色或模型。

```sh
printf '%s' '今日のミーティングで確認します。' | PYTHONPATH=src python3 tools/voice/synthesize.py --source trilingual
printf '%s' '我们先做 code review，再决定是否发布。' | python3 tools/voice/synthesize.py --source zh-en
```

| 输入 | 适用场景 | 交给各语种的内容 |
| --- | --- | --- |
| `trilingual` | 日文，或翻译过程中保留的日文稿 | 日 きょうの → 英 meeting → 日 で → 中 确认 → 日 します。 |
| `zh-en` | 普通话里夹英语，保留原语序 | 中 我们先做 → 英 code review，→ 中 再决定是否发布。 |
| `segments` | 已标明语种的混说原话、CLI 分段数组、MCP 朗读工具的返回对象 | 按传入顺序使用 `lang` 和 `text`，忽略对象中的 SSML |

现有工具可以继续控制混读、意译和词库。请保留分段，带拼音的跟读稿只给人看。

```sh
PYTHONPATH=src python3 -m trilingual ssml --segments --mixed keep-ja '職場で勉強する。' |
  python3 tools/voice/synthesize.py --source segments
```

## 为一句话指定读法

以下混说原稿已经校对。把它存为 `mixed.json`，指定问的是几点，保留原文以便核对。相同词出现在别处时不受影响。

```json
[
  {"lang":"zh-CN","text":"明天的 "},
  {"lang":"en-US","text":"code review "},
  {"lang":"ja-JP","text":"は何時ですか？","reading":"は ナンジですか？"}
]
```

- `lang` 只接受 `ja-JP`、`zh-CN`、`en-US`。可选的 `bucket` 须与其一致。日中共享汉字需要结合语境判断，不能单靠字形恢复听写时的语言。
- `reading` 用同语种重写发音输入。例如 `はまだです。` 可能被连读成名字，指定 `は まだです。` 可分开助词和副词。缩写 `TTS` 可指定 `T T S`。
- 普通话多音字可单独成段，指定 `{"lang":"zh-CN","text":"完了","pinyin":"wan2 liao3"}`。每个汉字给一个带数字声调的音节，轻声为 5。该段只含汉字，不同时使用 `reading`。语言分对了仍要校对多音字，现有分段数组没有词库拼音。
- `zh-en` 将拉丁词视作英语，含字母的 `3D`、`GPT-4.1` 保持完整。纯数字归普通话。人名、拼音、单位及代码不能仅凭这个规则确定读法。请先用分段表达读法。原文含链接、标记、表情或其他语言时，先选出要朗读的正文。

## 在本机合成

实测环境为 Linux CPU、Python 3.12。请在单独的虚拟环境里安装[可选依赖](requirements.txt)。从 [Kokoro ONNX 模型文件发布页](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) 手动取得下表两个 **v1.0** 文件，放在项目外的同一可信目录。模型和音色约 354 MB，另需安装语音库和词典。脚本不会自动下载、启动服务或上传内容。按照各项目许可使用。

| 文件 | 本次测试的 SHA-256 |
| --- | --- |
| `kokoro-v1.0.onnx` | `beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a` |
| `voices-v1.0.bin` | `bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d` |

在仓库根目录运行以下命令。按实际位置设置 `MODELS`，为每次运行选择新的输出文件名。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r tools/voice/requirements.txt
MODELS=../kokoro-models
printf '%s' '今日のミーティングで確認します。' | PYTHONPATH=src .venv/bin/python tools/voice/synthesize.py \
  --source trilingual --models "$MODELS" --output meeting.wav
.venv/bin/python tools/voice/synthesize.py --source segments --models "$MODELS" --output mixed.wav < mixed.json
```

默认用 `zm_yunxi+am_michael+jm_kumo` 三组风格向量的等权平均值，整句固定。可用 `--voice zf_xiaobei` 试单一音色。语速用 `--speed` 指定，范围 0.5 至 2，默认 0.95。输出 24 kHz 单声道 16 位 PCM WAV。标准输出是 JSON，可重定向到新文件，含原文、发音符号和毫秒时间。时间由模型预测，无法证明发音正确。请保护好本地文本和样音。

## 复现实验

```sh
PYTHONPATH=src .venv/bin/python tools/voice/compare.py --models "$MODELS" --out ../voice-comparison
PYTHONPATH=src TRILINGUAL_KOKORO_DIR="$MODELS" .venv/bin/python -m unittest tests.test_voice_prototype -v
```

[对照脚本](compare.py)在新目录中生成四条 WAV 和一份 `manifest.json`。A、B 固定中文发音、标点、语速、模型与音色，只改变 `code review`。C 从日语转换，D 使用上面的混说原稿。全部是编写的例句。见[可行性报告](../../docs/02-design/voice-output-feasibility-astra.md)。

原型只处理短句。标准输入上限 16 KiB，每次最多 510 个 Kokoro 符号。请在句末拆开长文。缺少引擎、语种冲突、符号不受支持、时间数据缺失或整段静音会报错。这个工具独立于 Studio、Skill 和 MCP 的安装包，未改动任何默认朗读行为。
