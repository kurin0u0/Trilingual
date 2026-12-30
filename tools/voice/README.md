# 一句话里切换中英日发音

输入一句话就可以听到结果。比如「今日のテストは完了しました。」里的「テスト」读作英语 test，「完了」从词库取得普通话 wánliǎo，前后的日语照常读。「我已经做完了」走普通话处理，「了」保留轻声。

## 从原文检查读音

在仓库根目录运行，只需 Python 3.10+。省略 `--output` 时只打印计划，不加载声音模型。

```sh
printf '%s' '今日のミーティングはまだです。' | python3 tools/voice/synthesize.py
printf '%s' '今天我们测试 ＡＳＲ 模型。' | python3 tools/voice/synthesize.py
printf '%s' '明天的 code review は何時ですか？' | python3 tools/voice/synthesize.py
```

| `--source` | 适用场景 | 处理方法 |
| --- | --- | --- |
| `auto`（默认） | 普通话夹英语、带假名的日语稿 | 有假名按 Trilingual 处理，其他按中英混读。只有汉字的日文稿请明确选 `trilingual` |
| `trilingual` | 要使用 Trilingual 词库和规则的日文稿 | 保留日语语法，音读转普通话，外来词转英语。可用 `--lexicon` 指定自定义词库 |
| `zh-en` | 普通话里夹英语，保留原语序 | 中文用普通话词组读音，拉丁词交给英语发音器。全角字母、数字和点先折叠 |
| `segments` | 已有分段或有特殊读法 | 读取 JSON 数组或含 `segments` 的对象。按顺序使用各段，忽略 SSML |

`ssml --readings` 保留原词、位置、拼音和歧义提示。旧 `--segments` 和 MCP 数组仍可读入，但已经丢失的词库读音无法全部还原。要应用原词读音，优先从原稿生成，或使用下面的管道。

```sh
PYTHONPATH=src python3 -m trilingual ssml --readings --mixed literal-on '朝ご飯' |
  python3 tools/voice/synthesize.py --source segments
```

## 只在需要时改一处

检查计划的 `warning` 和 `surface`。人名、专有缩写和缺少上下文的日期可能有多个读法。例如日文「一日」单独出现默认按每月一号读，表示一天时可以把以下数组保存成 `mixed.json`。两次出现分别指定，其他句子不受影响。

```json
[
  {"lang":"ja-JP","text":"一日","reading":"ついたち"},
  {"lang":"ja-JP","text":"一日","reading":"いちにち"}
]
```

- `reading` 可用同语种改写一段读法，保留原文。普通话纯汉字段也可用 `{"lang":"zh-CN","text":"完了","pinyin":"wan2 liao3"}`。每字一个数字声调音节，轻声为 5。两种覆盖方式互斥。
- `ASR`、`TTS`、`SOS` 等常见缩写自动拼读。`SOX`、`NASA` 等保留给英语发音器，若希望拼读 SOX，可在该段用 `"reading":"S-O-X"`。避免把带拼音的跟读稿、链接、代码或表情送入合成器。
- 纯汉字及混说时的语种仍可能判断错误。需要保留原先语种时，用 `segments` 明确 `zh-CN`、`en-US` 或 `ja-JP`。详见[接口与位置单位](../../docs/voice-output/api-astra.md)。

## 在本机合成

工具在加载语音运行时前设置 `ORT_DISABLE_TELEMETRY=1`。复核 Linux CPU 版 ONNX Runtime 1.32.0 时，发现仅导入依赖即可触发遥测连接尝试，导入后再调用关闭接口可能来不及。以新进程启动实验命令。嵌入已有 Python 进程时，请在第一次直接或间接导入 ONNX Runtime 前设置该环境变量。其他版本和操作系统需独立验证。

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
.venv/bin/python tools/voice/compare_readings.py --models "$MODELS" --out ../voice-readings
PYTHONPATH=src .venv/bin/python tools/voice/compare.py --models "$MODELS" --out ../voice-comparison
PYTHONPATH=src TRILINGUAL_KOKORO_DIR="$MODELS" .venv/bin/python -m unittest discover -s tests -v
```

[自动读音对照](compare_readings.py)在新目录生成六组 A/B、共 12 条 WAV 和一份 `manifest.json`。两边均从无标注的原文生成。A 用第一阶段分段，B 加入自动读音，模型、音色和语速相同。也可对普通文本用 `--baseline` 关闭自动读音进行比较。[查看核验结果](../../docs/voice-output/ac-astra.md)。

[第一阶段脚本](compare.py)在新目录中生成四条 WAV 和一份 `manifest.json`。A、B 固定中文发音、标点、语速、模型与音色，只改变 `code review`。C 从日语转换，D 使用脚本内指定读法的混说稿。全部是编写的例句。见[可行性报告](../../docs/02-design/voice-output-feasibility-astra.md)。

原型只处理短句。标准输入上限 16 KiB，每次最多 510 个 Kokoro 符号。请在句末拆开长文。缺少引擎、语种冲突、符号不受支持、时间数据缺失或整段静音会报错。核心读音计划只需标准库。合成器和模型保持可选，Studio、Skill 和 MCP 的默认朗读行为不变。

## 第三阶段的音色、语调和停顿

默认沿用第二阶段。加 `--prosody` 可试验跨语言韵律控制，需要上面列出的 ONNX 文件。程序先校验模型文件哈希，在内存中加载时长与基频预测和整句解码两个会话。需要额外内存和启动时间。已实测 Python 3.12、Linux CPU。首次尝试可用下面的命令。

```sh
.venv/bin/python -m pip install -r tools/voice/requirements-prosody.txt
printf '%s' '今日のテストは完了しました。' | .venv/bin/python tools/voice/synthesize.py \
  --prosody --models "$MODELS" --output prosody.wav
```

### 复现 30 组对比

每次为录音和盲听页面指定新的目录。两版共享读音，实验开启前后只改韵律处理。固定测试集按文件摘要检查，请保留其原始换行。合成波形与每次盲听的顺序可以不同。

```sh
.venv/bin/python tools/voice/compare_prosody.py --models "$MODELS" --out ../recordings
python3 tools/voice/blind.py make ../recordings/manifest.json ../blind
.venv/bin/python -m pip install praat-parselmouth==0.4.6
.venv/bin/python tools/voice/measure_prosody.py ../recordings/manifest.json > ../acoustics.json
```

### 主持一次盲听

把 `listen-1.html` 与 `listen-2.html` 分别给两名听者，每个人只看一份。保管好对应的 `key.json`，听之前不要看原稿、文件名或答案。离线页面无需安装依赖。听者按音色、语调、停顿和整体偏好进行选择，必要时记下听见的内容。浏览器可能禁止本地保存，结束前请点「导出答卷」。答卷和语音保存在本机。

```sh
python3 tools/voice/blind.py score ../blind/key.json answers.json > scored.json
```

逐份统计四项偏好，平局、听不准和缺答各自计数。评分文件里的 `manual_review` 列出两种条件的听写和参考读法，供人工核对目标词、助词与否定。评测结果见[第三阶段记录](../../docs/voice-output/prosody-astra.md)。

## 第四阶段的英文时长与整句音色

安装第三阶段的可选依赖，使用同一套本地 Kokoro 文件。单句用 `--clarity`，包含第三阶段的跨语言语调和停顿规则。它只接受默认的三人组合，会把整句的说话人参考改为中英日 1∶4∶1。偏短的英文音素会延长，在 0.95 倍速时每个英文音素词最多补 75 ms。需要额外一次时长预测。保留 `--prosody` 可以只开第三阶段。

```sh
printf '%s' '会議の link を送ってね。' | .venv/bin/python tools/voice/synthesize.py \
  --clarity --models "$MODELS" --output clarity.wav
.venv/bin/python tools/voice/compare_prosody.py --clarity --models "$MODELS" --out ../pairs4
MANIFEST=../pairs4/manifest.json
python3 tools/voice/blind.py make "$MANIFEST" ../blind4
.venv/bin/python tools/voice/measure_prosody.py "$MANIFEST" > ../prosody4.json
```

这次的 24 组以第三阶段为 `before`，第四阶段为 `after`。同样可用前面的离线盲听步骤。可选的英文回识与整句音色测量使用 Python 3.12、`sherpa-onnx==2.0.4` 和系统 `ffmpeg`。使用可信的本地模型。将 `SENSEVOICE` 指向 `sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17` 的目录，内含 `model.int8.onnx` 与 `tokens.txt`。将 `CAMPPLUS` 指向 `3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx` 文件。

```sh
.venv/bin/python -m pip install sherpa-onnx==2.0.4
.venv/bin/python tools/voice/check_english.py "$MANIFEST" --models "$SENSEVOICE" > ../english4.json
.venv/bin/python tools/voice/measure_speaker.py "$MANIFEST" --model "$CAMPPLUS" --by-language > ../speaker4.json
```

两项检查也支持第三阶段的配对清单。英文检查只接受每句至多一段英文，按完整词序列匹配。整句用自动语种，局部按原时标、前后多取 55/50 ms、两侧多取 100 ms 各测一次，每种局部片段再各补 150 ms 静音，指定英语。否定词仅作复听提示。音色工具比较同一版本内不同整句的向量，不能直接测出一句中间有没有换人感。参见[实验记录](../../docs/voice-output/clarity-astra.md)。

加入 `--by-language` 时还按时间标记将每种语言的所有片段串接，分别比较各语言之间的余弦值。只适用于短句小样本，所有片段会留在内存。日语结果与截音误差请结合原声检查。

## 第二轮对照

`--balanced` 是独立的实验开关，需使用上文的默认三人组合和第四阶段依赖。选择这个模式后，整句说话人参考按中英日 1∶2∶1 混合。语速 0.95 时，每个英文音素词的补时上限从 75 ms 降到 50 ms。合成后只在两端有足够的低能量余量时缩短留白。保留原始语速、读音及句内停顿规则。

```sh
printf '%s' '週末の concert は何時ですか？' | .venv/bin/python tools/voice/synthesize.py \
  --balanced --models "$MODELS" --output balanced.wav
```

### 重复一轮开发验证

安装前面提到的合成、Praat、SenseVoice 和说话人测量依赖，指定可信的本地模型。每次使用新的目录。以下命令做两轮独立合成，每轮打印 18 个编号，保留两版的波形、时间标记和三份报告，最后为第一轮生成两份盲听卷。

```sh
(
  set -eu
  : "${MODELS:?}" "${SENSEVOICE:?}" "${CAMPPLUS:?}"
  OUT=../balance-check
  mkdir "$OUT"
  for RUN in first repeat
  do
    DEST="$OUT/$RUN"
    mkdir "$DEST"
    .venv/bin/python tools/voice/compare_prosody.py --balanced --models "$MODELS" --out "$DEST/recordings"
    PAIRS="$DEST/recordings/manifest.json"
    .venv/bin/python tools/voice/measure_prosody.py "$PAIRS" > "$DEST/metrics.json"
    .venv/bin/python tools/voice/check_english.py "$PAIRS" --models "$SENSEVOICE" > "$DEST/english.json"
    .venv/bin/python tools/voice/measure_speaker.py "$PAIRS" --model "$CAMPPLUS" --by-language > "$DEST/speaker.json"
  done
  python3 tools/voice/blind.py make "$OUT/first/recordings/manifest.json" "$OUT/blind"
)
```

这里 `before` 使用第四阶段 `--clarity`，`after` 使用 `--balanced`。阅读 `metrics.json` 时，`timing` 中的 `seconds` 是录音总长，`active_span_seconds` 是从首个有效帧到末个有效帧的时间，保留句中停顿。两个指标都用秒，`leading_ms` 和 `trailing_ms` 以毫秒计。[结果和局限](../../docs/voice-output/balance-astra.md)

### 保留第四阶段原声，只缩短首尾留白

需要缩短等候时可选 `--compact`。保留原有语速、英文补时和整句 1∶4∶1 配比。成对生成时只推理一次，B 版从 A 版直接裁取，最多每端去掉 120 ms。两次分别调用单句合成可能产生随机差异。上面的 `--balanced` 在新句上出现中日相似度下降，仅供复现实验。

```sh
printf '%s' '週末の concert は何時ですか？' | .venv/bin/python tools/voice/synthesize.py \
  --compact --models "$MODELS" --output compact.wav
(
  set -eu
  : "${MODELS:?}" "${SENSEVOICE:?}" "${CAMPPLUS:?}"
  DEST=../compact-check
  mkdir "$DEST"
  .venv/bin/python tools/voice/compare_prosody.py --compact --models "$MODELS" --out "$DEST/recordings"
  PAIRS="$DEST/recordings/manifest.json"
  .venv/bin/python tools/voice/measure_prosody.py "$PAIRS" > "$DEST/metrics.json"
  .venv/bin/python tools/voice/check_english.py "$PAIRS" --models "$SENSEVOICE" > "$DEST/english.json"
  .venv/bin/python tools/voice/measure_speaker.py "$PAIRS" --model "$CAMPPLUS" --by-language > "$DEST/speaker.json"
  python3 tools/voice/blind.py make "$PAIRS" "$DEST/blind"
)
```

共 12 对，前六句只含中日，后六句含英文。英语回识的分母为六。真人听评前先打开一份盲听卷，完成后再看答案。

合成与测量入口在载入语音运行库前设置 `ORT_DISABLE_TELEMETRY=1`。Linux 上的 ONNX Runtime 1.32.0 在导入时可能尝试连接遥测服务。若自行嵌入其他应用，应在进程首次加载该库前设置此变量。需要严格离线时请在隔离网络中运行。

## 第三轮 · 分开测发音、回识和音色

日常合成沿用 `--clarity`。若要比较切换语言时的音量和频带差异，用 `--timbre` 代替它。单句参数与第四阶段相同。处理不改变解码、句长和语段时标。短于 80 ms 的语段跳过。有效语种不足两种或调整会削波时保留原声。语种之间电平接近不保证听上去像同一个人。

```sh
printf '%s' '昨天的 voice message は聞きませんでした。' | .venv/bin/python tools/voice/synthesize.py \
  --timbre --models "$MODELS" --output timbre.wav
```

### 复现八组对照

沿用第四阶段的依赖和同一组可信本地文件，使用 sherpa-onnx 2.0.4 及 FFmpeg。另将 `WHISPER` 指向 [Whisper Base 多语包](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-base.tar.bz2) 的解压目录。压缩包 SHA-256 为 `911b2083efd7c0dca2ac3b358b75222660dc09fb716d64fbfc417ba6c99ff3de`。使用 base-encoder.onnx、base-decoder.onnx、base-tokens.txt。两个识别器单独运行，本地输出保留逐句转写和文件摘要。

```sh
(
  set -eu
  : "${MODELS:?}" "${SENSEVOICE:?}" "${CAMPPLUS:?}" "${WHISPER:?}"
  OUT=../contrast-check
  mkdir "$OUT"
  for RUN in first replay
  do
    DEST="$OUT/$RUN"
    mkdir "$DEST"
    .venv/bin/python tools/voice/compare_prosody.py --timbre --models "$MODELS" --out "$DEST/recordings"
    PAIRS="$DEST/recordings/manifest.json"
    .venv/bin/python tools/voice/measure_prosody.py "$PAIRS" > "$DEST/metrics.json"
    .venv/bin/python tools/voice/measure_speaker.py "$PAIRS" --model "$CAMPPLUS" --by-language > "$DEST/speaker.json"
    .venv/bin/python tools/voice/measure_timbre.py "$PAIRS" --model "$CAMPPLUS" > "$DEST/timbre.json"
    .venv/bin/python tools/voice/check_contrast.py "$PAIRS" --backend sensevoice --models "$SENSEVOICE" > "$DEST/sensevoice.json"
    .venv/bin/python tools/voice/check_contrast.py "$PAIRS" --backend whisper --models "$WHISPER" > "$DEST/whisper.json"
  done
  python3 tools/voice/blind.py make "$OUT/first/recordings/manifest.json" "$OUT/blind"
)
```

每次用新目录。新进程的随机波形可能变化。两份盲听卷各 16 题，每位听者只用一份。先在空白框里写下听到的英文、动作和肯定或否定，再比较音色。评分时使用本批的 `key.json`，不要把答案交给听者。三个识别条件和具体局限见[第三轮报告](../../docs/voice-output/contrast-astra.md)。

## 第四轮 · 在同一条时间轴上比较英文和音色

默认合成不变。先按前文准备本地模型、`requirements-prosody.txt` 和语音前端。以下命令在仓库根目录运行，使用 Python 3.12 和新建的输出目录。不要把模型、录音或真实答卷提交到仓库。

```sh
.venv/bin/python tools/voice/compare_locked.py --models "$MODELS" --out ../one-example --text '今天不改 IP，いいよね？'
```

每项都在各自的 `recordings` 目录里保存一对 WAV 和一份 `manifest.json`。先听 before，再听 after。三项共用同一个第四阶段原声。

- `stress` 检查单独拼读的缩写。若自动读音计划给出 I-P，而前端少了一个主重音，则用同一英语前端逐个读字母。重分配缩写原有的帧，不能给整句额外加时。
- `duration` 只在独立普通短词内，从有余量的重音标记向后面的元音转移 25 毫秒。没有合适位置时两版相同。可将例句换成「早饭我喝 milk，你呢？」。
- `speaker` 将默认三声线的解码器配比从 1∶4∶1 改为 2∶5∶1，保留长度相关的韵律条件。三语之间仍共用一个说话人向量。

`segments` 是切片对齐所用的原声计划。两版实际送入模型的音素分别以 `before.trace.phones` 和 `after.trace.phones` 为准。每个符号的帧数在 `frames`，前后填充和分隔符在 `separators`。查看 `reasons` 可以区分实际编辑、标记已完整、无安全余量等情况。仅供比较的语音不回写读音词库。自选文本不生成参考答案。

### 复测 20 句

以下另需前文的 Praat、CAM++、SenseVoice、Whisper 与 FFmpeg。语料摘要见[测试设计](../../docs/voice-output/tdd-astra.md)。把每个配比的声纹结果分开看，自动识别、音高输入和实际听感也应分别判断。

```sh
(
  set -eu
  : "${MODELS:?}" "${SENSEVOICE:?}" "${CAMPPLUS:?}" "${WHISPER:?}"
  for SEED in 701 1701
  do
    OUT="../locked-$SEED"
    .venv/bin/python tools/voice/compare_locked.py --models "$MODELS" --out "$OUT" --seed "$SEED"
    for MODE in stress duration speaker
    do
      DIR="$OUT/$MODE"
      M="$DIR/recordings/manifest.json"
      .venv/bin/python tools/voice/measure_prosody.py "$M" > "$DIR/metrics.json"
      .venv/bin/python tools/voice/measure_speaker.py "$M" --model "$CAMPPLUS" --by-language > "$DIR/speaker.json"
      .venv/bin/python tools/voice/measure_timbre.py "$M" --model "$CAMPPLUS" > "$DIR/timbre.json"
      .venv/bin/python tools/voice/check_contrast.py "$M" --backend sensevoice --models "$SENSEVOICE" > "$DIR/sensevoice.json"
      .venv/bin/python tools/voice/check_contrast.py "$M" --backend whisper --models "$WHISPER" > "$DIR/whisper.json"
    done
  done
  python3 tools/voice/blind.py make ../locked-701/speaker/recordings/manifest.json ../locked-blind
)
```

固定随机声源用于同句对照。切换种子会产生新的波形，同一批句子不重复计为新语料。可继续用 `--clarity` 生成第四阶段语音。
