# M2-06：单测试瓦片端到端演示

本目录提供从一张锁定测试瓦片到“分类掩膜 → 面积表 → 可视化图 → 报告”的端到端演示入口，供 M2 离线验证以及后续 M3 API 封装复用。

## 文件

| 文件 | 作用 |
|---|---|
| `m2_end_to_end_demo.py` | CLI 和可复用 Python 函数：模型推理、M2-04 面积计算、可视化、Markdown 报告和局限记录 |
| `../../notebooks/m2_06_end_to_end_demo.ipynb` | Notebook 演示：调用同一函数并展示可视化、面积表和局限说明 |

## 前提

当前演示使用本地忽略的大文件，运行前需确保：

- `data/samples/pilot/tiles/` 下存在 10 个试标 NPZ 和 RGB/NDVI 预览；
- `models/rf/v1_20261218/` 下存在 `model.joblib`、`feature_schema.json`、`model_meta.json`（由 M2-03 训练脚本生成）；
- M2-04 面积工具位于 `src/area/area_calculator.py`；
- 运行环境需要 `numpy`、`Pillow`、`matplotlib`、`scikit-learn`、`joblib`。

如果模型不存在，先执行：

```powershell
python -X utf8 src/models/train_rf_baseline.py --model-id rf_v1_20261218 --output-dir models/rf/v1_20261218 --experiment-dir experiments/20261218-rf-baseline --predictions-dir outputs/rf_baseline/predictions --seed 42 --n-jobs -1
```

## CLI 用法

在仓库根目录运行默认测试瓦片 p04：

```powershell
python -X utf8 src/demo/m2_end_to_end_demo.py --tile-patch p04 --model-dir models/rf/v1_20261218 --task-id m2_06_demo_p04 --output-dir outputs/runs/m2_06_demo_p04
```

也可以指定另一个锁定测试瓦片 `p14`，或使用 `--skip-reference-eval` 在不读取参考掩膜的情况下只生成预测结果、面积表和报告。

## 输出文件

`--output-dir` 下会生成：

| 文件 | 内容 |
|---|---|
| `segmentation_mask.png` | rf_v1 预测的 8 位灰度分类掩膜（0/1/2/255） |
| `area_result.json` | M2-04 面积工具输出（有效面积、忽略面积、各类别面积/占比） |
| `area_table.csv` | 固定列名面积表 |
| `visualization.png` | RGB、NDVI、分类掩膜+图例、面积柱状图 |
| `report.md` | 端到端演示报告，含图例、面积表、测试瓦片参考对比和已知局限 |
| `task.json` | 任务元数据、输出文件索引和完整局限列表 |

## Notebook 用法

```powershell
jupyter notebook notebooks/m2_06_end_to_end_demo.ipynb
```

Notebook 会调用 `run_end_to_end_demo()` 并将演示输出写到 `outputs/runs/m2_06_notebook_p04/`，然后展示可视化图、面积表和局限说明。

## 已知限制

所有输出都基于推断参考标注，模型未达到阶段一初定精度目标，只用于流程验证，不是正式作物分类或农业面积统计。完整偏差记录见 [M2 基线报告](../../docs/10-reviews/M2_BASELINE_REPORT.md)。