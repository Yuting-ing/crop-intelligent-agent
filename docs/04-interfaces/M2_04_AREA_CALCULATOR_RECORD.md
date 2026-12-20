# M2-04：面积计算工具与单元测试记录

| 项目 | 内容 |
|---|---|
| 任务 | M2-04 实现面积计算工具及单元测试 |
| 完成日期 | 2026-12-18 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 实现 | [src/area/area_calculator.py](../../src/area/area_calculator.py) |
| 说明 | [src/area/README.md](../../src/area/README.md) |
| 测试 | [tests/test_area_calculator.py](../../tests/test_area_calculator.py) |

## 1. 完成内容

- 实现 8 位灰度 PNG 掩膜读取和校验：mode `L`、二维数组、像素值仅允许 `0/1/2/255`、可选宽高校验；
- 校验 `pixel_size_m > 0`、`class_map_version=v1`、忽略类 `255` 和冻结类别定义；
- 实现面积公式：`pixel_area_m2 = pixel_size_m²`，`area_km2 = pixels × pixel_area_m2 / 1,000,000`；
- 有效像元为 0/1/2 类之和，`255=忽略` 不计入有效面积和类别占比；
- 输出冻结接口规定的 `area_result.json` 和固定列名的 `area_table.csv`；
- 实现 `km²`、公顷、亩换算辅助函数：`1 km² = 100 ha = 1,500 mu`；
- 提供可映射到后续 M3 API 的错误码：`MASK_NOT_FOUND`、`MASK_INVALID`、`PIXEL_SIZE_INVALID`、`CLASS_MAP_INVALID`；
- 提供 CLI，用一张掩膜即可生成 JSON 和 CSV。

## 2. 验证结果

### 2.1 单元测试

执行：

```powershell
python -X utf8 -m unittest discover -s tests -v
```

结果：**17 项全部通过**（M2-04 面积工具 11 项 + M2-03 随机森林 6 项）。

其中 M2-04 覆盖：

- 30×30 像元矩形（10m）理论面积 `0.09 km²`，纯面积相对误差为 `0%`（要求 `<1%`）；
- 含 1,000 个忽略像元的合成掩膜：`valid_pixels=9000`、`valid_area_km2=0.9`、`ignore_area_km2=0.1`；
- 三个有效类别面积之和与 `valid_area_km2` 一致，类别占比之和与 100% 的偏差小于 0.001%；
- `1 km² = 100 ha = 1,500 mu` 以及往返换算一致；
- JSON 字段集合、CSV 固定列名、CSV 不包含 255 行；
- 非法像素值、非灰度 PNG、非法像素大小、错误类别映射、尺寸不匹配、缺失文件、全忽略掩膜等边界情况。

### 2.2 CLI 冒烟结果

**p04 参考推断掩膜（10m）**：

| 类别 | 像元数 | 面积（km²） | 有效像元占比 |
|---|---:|---:|---:|
| 其他/背景（0） | 45,896 | 4.5896 | 74.0115% |
| 棉花（1） | 6,924 | 0.6924 | 11.1656% |
| 玉米（2） | 9,192 | 0.9192 | 14.8229% |
| 有效合计 | 62,012 | 6.2012 | 100% |
| 忽略（255） | 3,524 | 0.3524 | 不计入有效面积 |

**p04 rf_v1 预测掩膜（10m）**：

| 类别 | 像元数 | 面积（km²） | 有效像元占比 |
|---|---:|---:|---:|
| 其他/背景（0） | 43,243 | 4.3243 | 65.9836% |
| 棉花（1） | 11,794 | 1.1794 | 17.9962% |
| 玉米（2） | 10,499 | 1.0499 | 16.0202% |
| 有效合计 | 65,536 | 6.5536 | 100% |

CLI 输出写入 `outputs/m2_04_smoke/`（本地忽略，不进入 Git）。

## 3. 边界与限制

- 面积计算精度只取决于掩膜像元数和 `pixel_size_m`；工具本身不做重投影或 CRS 变换；
- 当前演示影像为 EPSG:32645、10m，像素面积为 100 m²；其他数据必须从元数据传入正确的米制像元大小；
- 模型预测掩膜的面积仍受 M2-03 推断标签和分类误差影响，只能用于流程演示，不是正式农业面积；
- 面积计算工具不会读取或相信 LLM 输出的任何面积数值；
- `area_table.csv` 按冻结接口不包含 255 忽略类，忽略面积只记录在 JSON 中。

## 4. 相关文档

- [面积计算模块说明](../../src/area/README.md)
- [数据格式与命名规范](./DATA_FORMATS_AND_NAMING.md)
- [API 接口规范](./API_SPEC.md)
- [阶段一验收指标](../01-requirements/STEP5_ACCEPTANCE_METRICS.md)
- [M2-03 随机森林基线实验记录](../../experiments/20261218-rf-baseline/README.md)
- [阶段二执行方案](../00-collaboration/STAGE2_EXECUTION_PLAN.md)