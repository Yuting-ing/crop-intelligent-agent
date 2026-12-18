# 试标标注目录（pilot）

本目录保存 10 个试标掩膜的正式标注位置和清单。

- 仅保存 256×256 的 8 位灰度 PNG 掩膜（像素值 0/1/2/255）；
- 标注清单：`manifest.csv`，已锁定 6/2/2 划分和 p04/p14 测试集；
- 标注工具：`python -X utf8 src/annotation/pilot_annotator.py`，浏览器打开 `http://127.0.0.1:8001`；
- 校验工具：`python -X utf8 src/annotation/validate_pilot_masks.py`；
- 标注规范见 `docs/05-annotation/ANNOTATION_SPEC.md`；
- 操作说明见 `src/annotation/README.md`。

当前状态：10 个掩膜待人工标注；标注完成后应通过校验脚本，再进行 24 小时自一致性复查。
