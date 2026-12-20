# 随机森林基线模块（M2-03）

本目录保存 `rf_v1` 随机森林基线的特征定义、指标计算、训练脚本和单瓦片推理脚本。

## 模块

| 文件 | 作用 |
|---|---|
| `rf_features.py` | 特征顺序、类别映射、NPZ/PNG 读取、特征矩阵构建和整瓦片推理 |
| `rf_metrics.py` | mIoU、分类别 F1/IoU、混淆矩阵、像素准确率和模型面积误差 |
| `train_rf_baseline.py` | 在 6 个训练瓦片上训练 4 组候选配置，在 2 个验证瓦片上选择，最后在锁定测试集 p04/p14 评估一次并保存模型 |
| `predict_rf.py` | 加载已保存模型，对单个 256×256 NPZ 瓦片输出 8 位分类掩膜 PNG 和面积摘要 JSON |
| `evaluate_rf_test.py` | 独立加载已保存模型，对锁定测试集 p04/p14 复评指标、面积对比和推理时间 |

## 特征顺序（`rf_features_v1`）

固定顺序为：

```text
B02, B03, B04, B08, NDVI
```

- 来源：Sentinel-2 L2A，EPSG:32645，10m；
- 输入保留原始 `uint16` 波段值和 `float32` NDVI，不做拉伸或标准化；
- `255=忽略` 像元和 nodata/非有限像元不参与训练与评估；
- 推理时无效像元写入 `255`，有效像元预测为 `0/1/2`；
- 当前 10 个标签均为 `inferred_reference_only`（推断参考），不是真值。

## 训练与评估

在仓库根目录运行：

```powershell
python -X utf8 src/models/train_rf_baseline.py --model-id rf_v1_20261218 --output-dir models/rf/v1_20261218 --experiment-dir experiments/20261218-rf-baseline --predictions-dir outputs/rf_baseline/predictions --seed 42 --n-jobs -1
```

脚本会：

1. 校验 6/2/2 划分和锁定测试集 `p04`、`p14`；
2. 在训练集训练 4 组候选随机森林；
3. 只根据验证集 mIoU 选择配置；
4. 在验证集和测试集输出 mIoU、各类别 F1/IoU、精确率/召回率、混淆矩阵、模型面积误差和推理时间；
5. 写入 `models/rf/v1_20261218/model.joblib`、`feature_schema.json`、`model_meta.json`（本地忽略）和 `experiments/20261218-rf-baseline/config.json`、`metrics.json`。

测试：

```powershell
python -X utf8 -m unittest discover -s tests -v
```

> 所有指标都是“基于推断参考标注的流程验证指标”，不能当作真实作物分类精度或正式农业面积统计。

## 单瓦片推理

```powershell
python -X utf8 src/models/predict_rf.py --model-dir models/rf/v1_20261218 --input-npz data/samples/pilot/tiles/shihezi_20260711_T45TVK_r8c2_p04.npz --output-mask outputs/rf_baseline/runtime/p04_pred_mask.png --summary-json outputs/rf_baseline/runtime/p04_pred_summary.json
```

模型权重默认不进入 Git；本地模型和实验结论见 [M2-03 实验记录](../../experiments/20261218-rf-baseline/README.md)。

## M2-05 固定测试集复评

```powershell
python -X utf8 src/models/evaluate_rf_test.py --model-dir models/rf/v1_20261218 --output-dir outputs/rf_baseline/fixed_test_eval --summary-json experiments/20261218-rf-baseline/test_evaluation.json --repeats 5
```

脚本只加载已保存模型，不重新训练或调参；会校验测试集仍为 `p04`/`p14`，并输出 pooled mIoU、各类别 F1/IoU、混淆矩阵、两种口径的面积对比和 5 次重复推理时间。正式结论见 [M2 基线报告](../../docs/10-reviews/M2_BASELINE_REPORT.md)。
