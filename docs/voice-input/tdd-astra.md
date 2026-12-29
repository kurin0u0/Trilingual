# 混说听写的测试设计

[验收卡](ac-astra.md) · [接口契约](api-astra.md)

| 覆盖 | 测试方法 | 预期 |
| --- | --- | --- |
| V1、V3、V5 | 用未带答案的音频、单语粗稿和带指令的引文，在支持 Skill 的宿主手验 | 保持原文，按位置确认，不执行原话 |
| V2 | `tests/test_dictation.py` 用标准库合成 PCM 和可控的识别结果，包含无停顿时的 4 秒重叠窗口、切段阈值前后、长尾静音、末尾不足一毫秒与指定选区 | 独立流，按原文件时间排序。整句与分段都保留，提示与文字分离 |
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
