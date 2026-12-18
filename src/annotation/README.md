# M2-02 试标标注工具

浏览器辅助标注工具，用来快速生成 10 个 256×256 试标掩膜。它不依赖 QGIS，适合当前单人 MVP 试标。

## 启动

在仓库根目录执行：

```powershell
python -X utf8 src/annotation/pilot_annotator.py
```

然后打开浏览器访问：

```text
http://127.0.0.1:8001
```

## 操作步骤

1. 左侧选择 p01～p15 中选中的 10 个瓦片，注意标签显示 train / val / test；
2. 在 RGB 画布上观察地块，右上是 NDVI 参考；
3. 默认所有像元都是 `0=其他/背景`；
4. 选择类别画笔：`1=棉花`、`2=玉米`、`255=忽略/不确定`、`0=背景`；
5. 在画布上刷选清晰地块；地块边界和不确定区域使用 `255`；
6. 点击“保存掩膜”；掩膜以 256×256 8 位 PNG 保存到 `data/labels/pilot/<tile_id>_mask.png`；
7. 标注完成后运行校验脚本：

```powershell
python -X utf8 src/annotation/validate_pilot_masks.py
```

## 说明

- 快捷键：`1/2/3/0` 选类别，`[`/`]` 调笔刷，`Ctrl+S` 保存；
- 测试瓦片固定为 `p04`、`p14`，不要修改划分；
- 标注清单：`data/labels/pilot/manifest.csv`；
- 保存时会写入操作日志：`outputs/annotator/annotation_log.jsonl`；
- 每个瓦片完成后立即自检；24 小时后复标/复查 2 个瓦片，记录一致率；
- 该工具是单人 MVP 的粗地块刷选辅助工具；如果后续需要精确多边形边界，可使用 QGIS 按同一类别和掩膜格式重标。

## 提前复查对比

在 `outputs/annotator/review_baseline/` 保留初始掩膜后，复标完成可运行：

```powershell
python -X utf8 src/annotation/compare_review_masks.py
```

脚本会比较 p02、p07 的初始掩膜与当前 `data/labels/pilot/` 掩膜，输出有效像素一致率、各类别 IoU、忽略区域差异和混淆矩阵到 `outputs/annotator/review_baseline/early_review_comparison.json`。本次提前复查结果见 `docs/05-annotation/early_review_pilot_log.csv`。
