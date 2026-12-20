# 面积计算工具（M2-04）

本目录实现“分类掩膜 → 面积 JSON/CSV”的纯计算工具，作为后续 M3 API `calculate_area` 工具的底层实现。面积只由分类掩膜和像素大小计算，**不信任任何 LLM 生成的面积数值**。

## 文件

| 文件 | 作用 |
|---|---|
| `area_calculator.py` | 掩膜校验、面积计算、JSON/CSV 输出、单位换算和 CLI |
| `../../tests/test_area_calculator.py` | 面积公式、合计一致性、单位换算、输出格式和错误校验测试 |

## 输入与校验

输入为 8 位灰度 PNG 分类掩膜（PIL mode `L`），像素值只能是：

```text
0 = 其他/背景
1 = 棉花
2 = 玉米
255 = 忽略/不确定
```

计算前校验：

- 文件必须存在且为 PNG，mode 必须为 `L`；
- 掩膜必须是二维整数数组，且只包含 `0/1/2/255`；
- 传入 `expected_width` / `expected_height` 时尺寸必须匹配；
- `pixel_size_m` 必须为有限正数；
- `class_map_version` 必须为冻结的 `v1`，类别定义必须为 `0=其他/背景、1=棉花、2=玉米`，忽略值为 `255`。

错误码（`AreaCalculationError.code`）：

- `MASK_NOT_FOUND`：掩膜文件不存在；
- `MASK_INVALID`：格式、尺寸、mode 或像素值不合法；
- `PIXEL_SIZE_INVALID`：像素大小非法；
- `CLASS_MAP_INVALID`：类别映射版本或定义不匹配。

## 计算公式

```text
pixel_area_m2 = pixel_size_m × pixel_size_m
area_km2 = pixel_count × pixel_area_m2 / 1,000,000
valid_pixels = count(0) + count(1) + count(2)
ratio_percent = pixel_count / valid_pixels × 100
```

- `255=忽略` 不计入 `valid_pixels`、`valid_area_km2` 和各类别占比；
- `ignore_pixels` 和 `ignore_area_km2` 单独记录在 JSON 中；
- 当前试标数据为 EPSG:32645、10m，像元面积为 100 m²，单个像元面积为 0.0001 km²。

单位换算辅助函数：

```text
1 km² = 100 公顷（ha）
1 km² = 1,500 亩（mu）
1 公顷 = 15 亩
```

`convert_area(value, from_unit, to_unit)`、`km2_to_hectares()`、`km2_to_mu()` 可用于报告层换算；CSV 列保持冻结接口不变。

## 输出格式

`area_result.json`：

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "class_map_version": "v1",
  "unit": "km2",
  "pixel_size_m": 10,
  "pixel_area_m2": 100,
  "valid_pixels": 9000,
  "ignore_pixels": 1000,
  "valid_area_km2": 0.9,
  "ignore_area_km2": 0.1,
  "classes": [
    {"class_id": 0, "name": "其他/背景", "pixels": 5000, "area_km2": 0.5, "ratio_percent": 55.5556},
    {"class_id": 1, "name": "棉花", "pixels": 2500, "area_km2": 0.25, "ratio_percent": 27.7778},
    {"class_id": 2, "name": "玉米", "pixels": 1500, "area_km2": 0.15, "ratio_percent": 16.6667}
  ]
}
```

`area_table.csv` 列名固定为：

```text
class_id,class_name,pixel_count,area_km2,ratio_percent
```

编码为 UTF-8，带表头，**不包含 255 忽略类**。

## CLI 用法

在仓库根目录运行：

```powershell
python -X utf8 src/area/area_calculator.py --mask data/labels/pilot/shihezi_20260711_T45TVK_r8c2_p04_mask.png --pixel-size-m 10 --task-id task_demo --expected-width 256 --expected-height 256 --output-dir outputs/runs/task_demo
```

会在 `--output-dir` 下生成：

```text
area_result.json
area_table.csv
```

对 rf_v1 预测掩膜同样适用：

```powershell
python -X utf8 src/area/area_calculator.py --mask outputs/rf_baseline/predictions/shihezi_20260711_T45TVK_r8c2_p04_pred_mask.png --pixel-size-m 10 --task-id task_rf_demo --expected-width 256 --expected-height 256 --output-dir outputs/runs/task_rf_demo
```

## Python 调用

```python
import sys
sys.path.insert(0, "src/area")
from area_calculator import calculate_area_from_mask_file, write_area_json, write_area_csv

result = calculate_area_from_mask_file(
    "data/labels/pilot/shihezi_20260711_T45TVK_r8c2_p04_mask.png",
    pixel_size_m=10,
    task_id="task_demo",
    expected_width=256,
    expected_height=256,
)
```

后续 M3 的 `calculate_area` 服务封装可直接调用本模块，并把 `AreaCalculationError.code` 映射为 API 错误码。

## 单元测试

```powershell
python -X utf8 -m unittest discover -s tests -v
```

覆盖内容：

- 已知 30×30 像元矩形（10m）面积 0.09 km²，纯面积相对误差 <1%；
- 含忽略区域时的有效面积、忽略面积、类别占比和合计一致性；
- km²、公顷、亩换算一致性；
- JSON 字段和 CSV 固定列名；
- 非法像素值、非灰度 PNG、非法像素大小、错误类别映射、尺寸不匹配、缺失文件和全忽略掩膜等边界情况。