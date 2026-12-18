# 试标瓦片目录（pilot）

本目录保存 M2-01 生成的 Sentinel-2 L2A 试标瓦片和最小特征。实际大体积文件不进入 Git，详细说明见 `docs/02-data/M2_TILE_PREPARATION.md`。

- 源影像：`S2B_45TVK_20260711_0_L2A`（2026-07-11）；
- 坐标与分辨率：EPSG:32645，10m；
- 选中瓦片：10 个 `256×256`，`p01,p02,p03,p04,p05,p06,p07,p08,p14,p15`；
- 划分：train 6 / val 2 / test 2（test 固定为 `p04`、`p14`）；
- 特征：B02、B03、B04、B08、NDVI、nodata_mask、CRS、pixel_size_m、transform；
- `tile_manifest.csv` 是唯一纳入 Git 的本目录产出；实际 `.npz` 和预览 PNG 保留在本地并由 `.gitignore` 忽略；
- 重新生成：`python -X utf8 src/data/prepare_pilot_tiles.py`。
