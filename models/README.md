# 模型目录说明

本目录用于管理模型权重、配置索引和模型版本信息。

- 模型权重默认不进入普通 Git，`.gitignore` 会忽略本目录下除本说明外的文件。
- 每个模型版本应记录：模型名称、任务、训练数据版本、代码提交、超参数/配置、评估指标、权重校验和、存储位置和负责人。
- 小型权重或用于离线演示的权重，只有在团队明确批准并确定存储方案（如 Git LFS 或外部制品库）后才可纳入版本管理。
- 模型发布前应通过验证集和独立测试集评估，并保留可复现的推理说明。

## 当前模型（M2-03）

- `models/rf/v1_20261218/` 是首个随机森林基线（本地目录，被 `.gitignore` 忽略，不进入普通 Git）；
- 模型文件：`model.joblib`（约 157MB）；配置/元数据：`feature_schema.json`、`model_meta.json`；
- 评估结果、SHA-256 和局限性：见 [M2-03 实验记录](../experiments/20261218-rf-baseline/README.md)；
- 单瓦片推理入口：`python -X utf8 src/models/predict_rf.py --model-dir models/rf/v1_20261218 --input-npz <tile.npz> --output-mask <mask.png>`；
- 当前 10 个标签为推断参考标注，模型及指标仅用于流程验证，不是正式农业精度；
- 固定测试集正式评估和精度偏差记录见 [M2 基线报告](../docs/10-reviews/M2_BASELINE_REPORT.md)。
