# 试标标注目录（pilot）

本目录保存 10 个试标掩膜的正式标注位置和清单。

- 仅保存 256×256 的 8 位灰度 PNG 掩膜（像素值 0/1/2/255）；
- 标注清单：`manifest.csv`，已锁定 6/2/2 划分和 p04/p14 测试集；
- 当前 10/10 掩膜已标注并通过结构/覆盖校验，但属于**推断标注（inferred_reference_only）**，仅供参考，不是准确真值；
- 质量标记：`quality_flag=inferred_reference_only`；24 小时自一致性复查待做（p02、p07）；
- 标注工具：`python -X utf8 src/annotation/pilot_annotator.py`，浏览器打开 `http://127.0.0.1:8001`；
- 校验工具：`python -X utf8 src/annotation/validate_pilot_masks.py`；
- 详细记录：`docs/05-annotation/M2_02_ANNOTATION_RECORD.md`。
