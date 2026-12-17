# 数据格式与命名规范（MVP）

| 项目 | 内容 |
|---|---|
| 版本 | v1（MVP） |
| 状态 | 已确定 |
| 适用范围 | 石河子—玛纳斯 2026-07-11 单期、3 类、10 瓦片、简单网页版 |
| 关联文档 | [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md)、[API 规范](./API_SPEC.md)、[首版标注规范](../05-annotation/ANNOTATION_SPEC.md) |

## 1. 命名总则

- 生成的 ID 和文件名使用 ASCII、小写字母、数字和下划线，不使用空格和中文；
- 原始 Sentinel 产品 ID 保持官方大小写，例如 `S2B_45TVK_20260711_0_L2A`；
- 时间统一使用带时区的 ISO 8601，例如 `2026-12-17T08:00:00Z`；
- 每个任务必须自描述：记录 `task_id`、`image_id`、`sample_id`、`model_id`、`class_map_version`；
- 所有输出写入 `outputs/runs/<task_id>/`，不覆盖其他任务。

## 2. ID 与名称规则

| 对象 | 规则 | 示例 |
|---|---|---|
| 区域代码 `region_code` | 拼音小写下划线 | `shihezi_manas` |
| 原始影像 `image_id` | 保持 Sentinel 产品 ID | `S2B_45TVK_20260711_0_L2A` |
| 样本 `sample_id` | `<region_code>_<yyyymmdd>_<tile>_<size>` | `shihezi_20260711_t45tvk_1024` |
| 256 标注瓦片 `tile_id` | `<region_code>_<yyyymmdd>_<tile>_p<nn>` | `shihezi_20260711_T45TVK_r8c2_p01` |
| 模型 `model_id` | `<algorithm>_v<major>_<yyyymmdd>` | `rf_v1_20261217` |
| 任务 `task_id` | `task_<YYYYMMDD_HHMMSS>_<4位随机十六进制>` | `task_20261217_153000_a1b2` |
| 类别映射版本 `class_map_version` | `v1` | `v1` |

### 2.1 任务 ID 说明

- 使用本地时间（Asia/Shanghai）生成可读时间部分，随机 4 位十六进制防止同一秒冲突；
- 同一个任务的所有输出文件使用同一个 `task_id` 目录；
- 任务 ID 不复用；重新提交会产生新任务 ID。

## 3. 输入影像与样本格式

### 3.1 MVP 默认样本

首版只接受已准备好的固定样本，不允许网页上传任意影像：

```text
sample_id: shihezi_20260711_t45tvk_1024
image_id:  S2B_45TVK_20260711_0_L2A
region:    石河子—玛纳斯绿洲农业区
date:      2026-07-11
crs:       EPSG:32645
pixel_size_m: 10
size:      1024 × 1024
bands:     B02, B03, B04, B08（10m）
```

### 3.2 Canonical 样本文件

为了后续模型和接口不依赖具体镜像格式，建议把样本规范化成以下 NPZ 结构：

```text
<sample_id>.npz
├── B02: uint16, shape (H, W)        # 10m 蓝
├── B03: uint16, shape (H, W)        # 10m 绿
├── B04: uint16, shape (H, W)        # 10m 红
├── B08: uint16, shape (H, W)        # 10m 近红外
├── NDVI: float32, shape (H, W)      # (B08-B04)/(B08+B04)，无效像元为 NaN
├── nodata_mask: bool, shape (H, W)  # True=无效
├── crs: scalar string               # EPSG:32645
├── pixel_size_m: scalar float       # 10.0
├── transform: float64 (6,)          # x0, px_x, 0, y0, 0, -px_y
└── class_map_version: scalar string # v1
```

已有样例 NPZ 中的 `red`、`nir`、`ndvi` 视为 `B04`、`B08`、`NDVI` 的别名；正式生成训练和推理样本时应统一为标准字段名，并补上 B02/B03。

### 3.3 输入格式校验规则

后续若开放上传或外部样本，必须校验：

- 坐标系为 `EPSG:32645`，像元大小 10m；
- 必须包含 B02、B03、B04、B08；可选 20m 波段需先重采样到 10m；
- 数据类型为 `uint16`、`float32` 或兼容数值类型；
- Nodata 使用 0（原始波段）或 NaN（NDVI），不得把 Nodata 当作有效像元训练/统计；
- 默认最大尺寸 2048×2048，MVP 固定样本为 1024×1024；超出范围返回 `IMAGE_FORMAT_UNSUPPORTED`。

### 3.4 显示用 RGB 与 NDVI

- RGB 预览：8 位 PNG，按固定百分比拉伸生成，仅用于显示，不用于面积计算；
- NDVI：float32，范围约 [-1, 1]，无效值为 NaN；展示时以掩膜黑色显示；
- 原始未拉伸数值与显示值分开保存，不能把 8 位显示图当作模型输入。

## 4. 分类掩膜格式

### 4.1 标准格式

- 文件：`segmentation_mask.png`；
- 编码：8 位灰度 PNG（无透明通道）；
- 尺寸：与输入样本一致；MVP 默认 `1024×1024`，试标瓦片为 `256×256`；
- 像素值：只能为 `0`、`1`、`2`、`255`；
- 类别含义：`0=其他/背景`、`1=棉花`、`2=玉米`、`255=忽略/不确定`；
- 颜色仅用于前端渲染：`0=#bdbdbd`、`1=#f4d03f`、`2=#2ecc71`、`255=#000000`。

### 4.2 校验规则

面积计算工具使用掩膜前必须检查：

```text
mask.shape == expected_shape
mask.dtype == uint8
set(mask values) ⊆ {0, 1, 2, 255}
class_map_version == "v1"
pixel_size_m > 0
crs == "EPSG:32645"（或显式提供可验证投影）
```

不满足时返回 `MASK_INVALID`，不进入面积统计。

## 5. 分割工具 → 面积工具接口

### 5.1 分割工具输出给面积工具的对象

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "mask_path": "outputs/runs/task_20261217_153000_a1b2/segmentation_mask.png",
  "width": 1024,
  "height": 1024,
  "crs": "EPSG:32645",
  "pixel_size_m": 10,
  "class_map_version": "v1",
  "classes": [
    {"id": 0, "name": "其他/背景"},
    {"id": 1, "name": "棉花"},
    {"id": 2, "name": "玉米"}
  ],
  "ignore_class_id": 255,
  "pixel_counts": {"0": 520000, "1": 254000, "2": 220000, "255": 54576},
  "model_id": "rf_v1_20261217"
}
```

### 5.2 面积计算规则

```text
pixel_area_m2 = pixel_size_m × pixel_size_m
area_km2 = pixel_count × pixel_area_m2 / 1,000,000
ratio_percent = pixel_count / valid_pixels × 100
valid_pixels = 所有 0/1/2 类像素之和（排除 255）
```

### 5.3 面积结果 JSON

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "class_map_version": "v1",
  "unit": "km2",
  "pixel_size_m": 10,
  "pixel_area_m2": 100,
  "valid_pixels": 994000,
  "ignore_pixels": 54576,
  "valid_area_km2": 99.4,
  "ignore_area_km2": 5.4576,
  "classes": [
    {"class_id": 0, "name": "其他/背景", "pixels": 520000, "area_km2": 52.0, "ratio_percent": 52.31},
    {"class_id": 1, "name": "棉花", "pixels": 254000, "area_km2": 25.4, "ratio_percent": 25.55},
    {"class_id": 2, "name": "玉米", "pixels": 220000, "area_km2": 22.0, "ratio_percent": 22.13}
  ]
}
```

### 5.4 面积表 CSV

`area_table.csv` 列名固定为：

```text
class_id,class_name,pixel_count,area_km2,ratio_percent
```

编码 UTF-8，带表头；`ignore` 类别单独在 JSON 中记录，不混入有效类别面积表。

## 6. 报告格式

- 文件：`report.md`，UTF-8 Markdown；
- 生成模式：`llm`、`template` 或 `mock`；
- 必须包含：
  1. 任务 ID、样本 ID、影像 ID、日期、区域；
  2. 模型版本和生成模式；
  3. 类别定义和面积表；
  4. 已知限制（单时相、少量标注、单人自标自核、演示级精度）；
  5. 不包含 API Key 或内部文件路径以外的敏感信息。

## 7. 目录与文件命名

### 7.1 数据目录

```text
data/
├── raw/sentinel2/<region_code>/<image_id>/           # 原始影像（忽略）
├── processed/<sample_id>/                             # 处理后数据（忽略）
├── labels/pilot/<tile_id>_mask.png                   # 小型试标掩膜（可跟踪）
└── samples/pilot/                                     # 试标显示底图（忽略）
    ├── <sample_id>_rgb.png
    ├── <tile_id>_rgb.png
    ├── <tile_id>_ndvi.png
    └── <sample_id>.npz                                # Canonical 样本（忽略）
```

### 7.2 模型目录

```text
models/
└── rf/
    └── v1_20261217/
        ├── model.joblib                                # 随机森林模型
        ├── model_meta.json                             # 训练日期、特征、指标、限制
        └── feature_schema.json                         # 特征顺序和版本
```

模型默认被 `.gitignore` 忽略；发布打包或演示时通过本地文件/外部制品交付，不直接提交大权重。

### 7.3 任务输出目录

```text
outputs/runs/<task_id>/
├── task.json                    # 任务快照：输入、参数、状态
├── task.log.jsonl               # 结构化日志
├── segmentation_mask.png        # 分类掩膜
├── area_result.json             # 面积 JSON
├── area_table.csv               # 面积表
└── report.md                    # 报告
```

同时使用：

```text
outputs/runtime/tasks.db         # SQLite 任务状态库
outputs/logs/app.log             # 应用日志
```

### 7.4 文件名白名单

API 文件下载只允许：

```text
segmentation_mask.png
area_result.json
area_table.csv
report.md
task.json
```

不接受任意路径拼接；下载文件名必须通过白名单映射。

## 8. 版本与兼容性

- `class_map_version` 初始为 `v1`；修改类别定义必须升版本，不静默覆盖历史结果；
- `model_id` 包含算法、主版本和日期；不同模型的结果必须可区分；
- API 版本通过 `/api/v1` 固定；不兼容修改必须新增 `/api/v2`；
- 任务结果保留 `task_id`、`model_id`、`class_map_version` 和 `image_id`，便于回滚和复现。
