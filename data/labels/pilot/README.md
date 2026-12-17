# 试标标注目录（pilot）

本目录保存单人最小标注方案的试标结果。

- 仅保存 `256 × 256` 的 8 位 PNG 掩膜（像素值 `0`、`1`、`2`、`255`）；
- 原始 Sentinel-2 影像、GeoTIFF、NPZ 数组和模型权重不放在这里；
- 掩膜与源瓦片的对应关系记录在 `manifest.csv`；
- 文件命名建议：`shihezi_20260711_T45TVK_r8c2_p01_mask.png`；
- 标注方案和规则见 `docs/05-annotation/SOLO_MINIMAL_ANNOTATION_PLAN.md`。

当前状态：目录已建立，尚未产生正式试标掩膜。
