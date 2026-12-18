# 演示样本（samples）

存放用于接口测试、演示和最小可运行示例的小规模样本。

默认忽略实际样本文件。只有在以下条件同时满足时，才允许提交极小样本：

1. 数据和授权允许再分发；
2. 文件体积很小；
3. 已去除不必要的个人信息或敏感信息；
4. 在数据清单中记录来源和用途。

其他演示数据请存放在外部共享存储，并在此记录获取方式。

## 已下载的验证样例（本地，不纳入 Git）

2026-12-16 已通过 AWS Earth Search 下载并处理 Sentinel-2 L2A 小样例：

- 产品：`S2B_45TVK_20260711_0_L2A`（2026-07-11，整景云量 0.003%，无数据像元 0%）
- 候选位置：新疆石河子—玛纳斯农田区附近（86.10°E, 44.35°N，EPSG:32645）
- 本地预览图：`S2B_45TVK_20260711_0_L2A_preview.jpg`
- 本地处理产物：`S2B_45TVK_20260711_0_L2A_shihezi_r8c2_10m.npz`（B04/B08/NDVI）和 `S2B_45TVK_20260711_0_L2A_shihezi_ndvi.png`

这些文件位于 `.gitignore` 排除范围内，只保存在本机用于验证；检索参数、元数据和预览图见 `docs/02-data/REMOTE_SENSING_DATA_ASSESSMENT.md`。

## M2-01 试标瓦片

- 产出说明：[docs/02-data/M2_TILE_PREPARATION.md](../../docs/02-data/M2_TILE_PREPARATION.md)
- 10 瓦片清单：[data/samples/pilot/tile_manifest.csv](./pilot/tile_manifest.csv)
- 目录说明：[data/samples/pilot/README.md](./pilot/README.md)
- 生成脚本：`src/data/prepare_pilot_tiles.py`；实际特征 NPZ 和预览 PNG 保留在本地并由 Git 忽略。
