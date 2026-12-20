# 源代码目录

本目录用于存放项目源代码。具体子目录和模块边界将在阶段一总体架构与目录命名规范冻结后确定。

预期模块包括：

- 前端 Web 页面
- 后端 API
- 任务管理与智能体调度
- 大模型接入
- 影像检查与预处理工具
- 作物分割与面积计算工具
- 知识图谱构建与查询

代码合并前应通过 Pull Request，并遵循 `CONTRIBUTING.md` 中的分支、提交和评审规则。

## 现有脚本

- `src/data/prepare_pilot_tiles.py`：下载/复用 Sentinel-2 L2A B02/B03/B04/B08，生成 1024 源特征、候选拼图、10 个 256×256 试标瓦片和 manifest。

```powershell
python -X utf8 src/data/prepare_pilot_tiles.py
```

- `src/annotation/pilot_annotator.py`：M2-02 浏览器试标工具，RGB+NDVI 旁直接刷选棉花/玉米/忽略并保存 256×256 PNG 掩膜。
- `src/annotation/validate_pilot_masks.py`：检查 10 个掩膜完整性、像素值、6/2/2 类别覆盖和训练/测试要求。
- `src/annotation/compare_review_masks.py`：对比 p02/p07 初始掩膜与复标掩膜，输出有效像素一致率、分类别 IoU、忽略区域差异和混淆矩阵。
- `src/models/rf_features.py`：随机森林特征顺序（B02/B03/B04/B08/NDVI）、NPZ/PNG 读取、特征构建和整瓦片推理。
- `src/models/rf_metrics.py`：mIoU、各类别 F1/IoU、混淆矩阵、像素准确率和模型面积误差。
- `src/models/train_rf_baseline.py`：M2-03 随机森林训练、验证集选型、测试集评估和模型保存。
- `src/models/predict_rf.py`：加载 rf_v1 模型并对单个 256×256 NPZ 瓦片执行推理。
- `src/models/evaluate_rf_test.py`：M2-05 固定测试集 p04/p14 复评脚本，输出指标、面积对比、推理时间和评估 JSON。
- `src/demo/m2_end_to_end_demo.py`：M2-06 单测试瓦片端到端演示，串联模型推理、M2-04 面积计算、可视化图和 Markdown 报告。
- `src/services/tools.py`：M3 工具集 v0.1（`load_sample`、`segment_crops`、`calculate_area`、模板 `generate_report`、501 `knowledge_query`）。
- `src/services/task_store.py`、`worker.py`、`api.py`：M3-01/M3-02 SQLite 任务库、单进程 Worker、固定 DAG 和全部 9 个冻结 Flask API 端点；根目录 `app.py` 为启动入口。
- `src/llm/config.py`、`client.py`、`mock.py`、`adapter.py`、`reporting.py`：M3-02 DeepSeek/Mock 适配、自然语言任务规划、缺参追问、重试/降级和报告数字一致性校验。
- `src/area/area_calculator.py`：M2-04 面积计算工具，校验掩膜并输出 `area_result.json`、`area_table.csv`，支持 km²/公顷/亩换算。
