# M2-01：试标瓦片与最小预处理/特征产出

| 项目 | 内容 |
|---|---|
| 状态 | ✅ 已完成（2026-12-18） |
| 对应任务 | M2-01 生成 10 个 256×256 瓦片 + 最小预处理/特征脚本 |
| 源影像 | `S2B_45TVK_20260711_0_L2A`（Sentinel-2 L2A，2026-07-11，10m） |
| 源 COG 瓦片 | 1024×1024，internal tile row=8, col=2；EPSG:32645 |
| 脚本 | [prepare_pilot_tiles.py](../../src/data/prepare_pilot_tiles.py) |
| 试标清单 | [tile_manifest.csv](../../data/samples/pilot/tile_manifest.csv) |
| 冻结划分 | 6 训练 / 2 验证 / 2 测试 |
| 测试集 | `p04`、`p14`（同景空间留出；不参与训练和调参） |

## 1. 完成内容

- 补齐同瓦片的 B02、B03；复用已有的 B04、B08；
- 统一生成 1024×1024 Canonical 源特征缓存；
- 从 4×4 候选网格中选出 10 个 `256×256` 试标瓦片；
- 生成 10 个特征 NPZ、10 个 RGB 预览 PNG、10 个 NDVI 预览 PNG，共 30 个瓦片文件；
- 生成 `tile_manifest.csv`，包含来源、坐标、划分、NDVI 统计和文件路径；
- 固化可重复运行的预处理/特征脚本。

## 2. 选中的 10 个瓦片

| 瓦片 | patch | 网格 | 划分 | 无数据比例 | NDVI 均值 | NDVI P90 | 高植被比例 |
|---|---|---|---|---:|---:|---:|---:|
| `shihezi_20260711_T45TVK_r8c2_p01` | p01 | r0c0 | train | 0.000 | 0.800 | 0.914 | 0.920 |
| `shihezi_20260711_T45TVK_r8c2_p02` | p02 | r0c1 | train | 0.000 | 0.717 | 0.909 | 0.807 |
| `shihezi_20260711_T45TVK_r8c2_p03` | p03 | r0c2 | train | 0.000 | 0.601 | 0.915 | 0.664 |
| `shihezi_20260711_T45TVK_r8c2_p04` | p04 | r0c3 | test | 0.000 | 0.553 | 0.907 | 0.585 |
| `shihezi_20260711_T45TVK_r8c2_p05` | p05 | r1c0 | train | 0.000 | 0.572 | 0.904 | 0.628 |
| `shihezi_20260711_T45TVK_r8c2_p06` | p06 | r1c1 | train | 0.000 | 0.539 | 0.907 | 0.563 |
| `shihezi_20260711_T45TVK_r8c2_p07` | p07 | r1c2 | val | 0.000 | 0.597 | 0.910 | 0.644 |
| `shihezi_20260711_T45TVK_r8c2_p08` | p08 | r1c3 | train | 0.000 | 0.535 | 0.911 | 0.576 |
| `shihezi_20260711_T45TVK_r8c2_p14` | p14 | r3c1 | test | 0.000 | 0.413 | 0.913 | 0.386 |
| `shihezi_20260711_T45TVK_r8c2_p15` | p15 | r3c2 | val | 0.000 | 0.507 | 0.925 | 0.511 |

选择依据：优先保留农田地块清晰、同时有道路/建筑/裸地背景的瓦片；`p09～p13`、`p16` 以工业区、建设用地或荒漠/低植被背景为主，未纳入本次 10 个试标瓦片。

## 3. 特征与预处理说明

### 输入与波段

- 源数据：AWS Earth Search Sentinel-2 L2A `S2B_45TVK_20260711_0_L2A`；
- 波段：B02（蓝）、B03（绿）、B04（红）、B08（近红外），均为 10m；
- 坐标与像元：EPSG:32645，10m；
- 热红外/大气偏移：Earth Search 资产已应用 BOA offset；
- Nodata：任一参与波段为 0 时记为无效；
- NDVI：`(B08 - B04) / (B08 + B04)`，无效像元为 NaN。

### 显示用预处理

- RGB 预览：B04→红、B03→绿、B02→蓝，按 2%～98% 分位拉伸到 8 位；仅用于显示和人工判读；
- NDVI 预览：红色到绿色的展示映射，NaN 使用黑色；仅用于显示，不替代模型输入；
- 模型特征保留原始 `uint16` 波段与 `float32` NDVI，不把拉伸后的 8 位显示图当作训练输入。

## 4. 输出路径

```text
data/samples/pilot/
├── README.md
├── tile_manifest.csv                 # 可跟踪的 10 瓦片清单
├── source/                            # 本地忽略：1024 源缓存、候选拼图
├── tiles/                             # 本地忽略：10×NPZ + 10×RGB + 10×NDVI
├── selected_contact_sheet_rgb.png     # 本地忽略：选中 10 瓦片 RGB 拼图
└── selected_contact_sheet_ndvi.png    # 本地忽略：选中 10 瓦片 NDVI 拼图
```

单个 `tiles/<tile_id>.npz` 包含：`B02`、`B03`、`B04`、`B08`、`NDVI`、`nodata_mask`、`crs`、`pixel_size_m`、`transform`、`class_map_version`、`image_id`、`tile_id`、`patch_id`、`grid_row`、`grid_col`。

## 5. 复现方式

在仓库根目录执行：

```powershell
python -X utf8 src/data/prepare_pilot_tiles.py
```

首次运行会通过 Earth Search STAC 读取 B02/B03 的 COG 瓦片；若本地存在已有 B04/B08 样例则复用。源缓存写入 `data/samples/pilot/source/`，再次运行不会重复下载。

只重建 1024 源缓存和 16 个候选拼图：

```powershell
python -X utf8 src/data/prepare_pilot_tiles.py --candidate-only
```

## 6. 文档预览

![选中 10 个试标瓦片 RGB](./assets/m2_pilot_10_tiles_rgb.jpg)

*图 1：10 个选中试标瓦片的 RGB 预览。*

![选中 10 个试标瓦片 NDVI](./assets/m2_pilot_10_tiles_ndvi.jpg)

*图 2：10 个选中试标瓦片的 NDVI 预览。*

## 7. 已知限制

- 所有瓦片来自同一景 2026-07-11 影像、同一个 1024×1024 COG 区域；
- 10 个瓦片是人工从 16 个候选中挑选的，不代表全区域统计分布；
- 测试集 `p04`、`p14` 按瓦片留出，但仍在同一景内，属于内部测试而非跨日期/跨区域独立测试；`p04` 与 `p03/p08`、`p14` 与 `p15` 存在相邻关系，后续评估需明确该限制；
- M2-02 已生成 10 个推断参考掩膜（仅用于流程验证，不是准确真值，详见 [M2-02 标注记录](../05-annotation/M2_02_ANNOTATION_RECORD.md)）；p02/p07 已完成提前复查并采用第二版，p02 84.23% 未达 90% 经用户接受后豁免；
- 首版未生成多时相、云掩膜自动化或小麦类别。

## 8. 相关文档

- [首版标注规范](../05-annotation/ANNOTATION_SPEC.md)
- [阶段二执行方案](../00-collaboration/STAGE2_EXECUTION_PLAN.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)
- [数据格式与命名规范](../04-interfaces/DATA_FORMATS_AND_NAMING.md)
