# M3 API 交接清单（由 M2 交接）

| 项目 | 内容 |
|---|---|
| 交接方向 | M2 离线核心流程 → M3 API 端到端流程 |
| 交接日期 | 2026-12-20 |
| 交接人 / 接收人 | @Yuting-ing / @Yuting-ing |
| 上游评审 | [M2 评审记录](./M2_REVIEW_RECORD.md) |
| 阶段三执行顺序 | [STAGE3_EXECUTION_PLAN.md](../00-collaboration/STAGE3_EXECUTION_PLAN.md) |
| API 契约 | [API 规范](../04-interfaces/API_SPEC.md)、[M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md) |
| 总体架构 | [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md) |
| 数据与命名 | [数据格式与命名规范](../04-interfaces/DATA_FORMATS_AND_NAMING.md) |

> **交接原则：** M3 直接复用 M2 已验证的模型、面积工具和端到端演示代码；M3 不重新训练模型、不修改锁定测试集，也不得把 `rf_v1` 包装成精度达标的作物分类模型。所有接口和报告必须保留“推断参考标注、少量样本、单人自标自核、演示级精度”的限制说明。

## 1. M3 可直接复用的 M2 资产

### 1.1 数据与标注

| 资产 | 路径 | 说明 |
|---|---|---|
| 试标特征瓦片 | `data/samples/pilot/tiles/*.npz`（本地忽略） | 10 个 256×256 NPZ，含 B02/B03/B04/B08、NDVI、nodata_mask、CRS、pixel_size_m 等 |
| RGB/NDVI 预览 | `data/samples/pilot/tiles/*_rgb.png`、`*_ndvi.png`（本地忽略） | 用于展示与结果叠加 |
| 瓦片清单 | `data/samples/pilot/tile_manifest.csv` | 唯一可跟踪的瓦片清单；6/2/2 划分 |
| 标注掩膜 | `data/labels/pilot/*_mask.png` | 10 个 8 位 PNG；`0/1/2/255` |
| 标注清单 | `data/labels/pilot/manifest.csv` | 类别、划分、质量标记 `inferred_reference_only` |
| 测试集 | `p04`、`p14` | 锁定测试集；M3 不得改动或用于调参 |

### 1.2 模型与推理

| 资产 | 路径 | 说明 |
|---|---|---|
| 模型目录 | `models/rf/v1_20261218/`（本地忽略） | `model.joblib`（约 157MB）、`feature_schema.json`、`model_meta.json` |
| 模型 ID | `rf_v1_20261218` | 特征 `B02/B03/B04/B08/NDVI`，类别 `0/1/2`，`255=忽略` |
| 特征与推理模块 | `src/models/rf_features.py` | 特征顺序、NPZ/PNG 读取、`predict_mask` |
| 单瓦片推理 CLI | `src/models/predict_rf.py` | 加载模型并输出预测掩膜和面积摘要 |
| 固定测试集复评 | `src/models/evaluate_rf_test.py` | M3 可用于回归核验，不要把它当运行时依赖 |
| 训练/复现脚本 | `src/models/train_rf_baseline.py` | 模型缺失时可重训；M3 正常运行不重训 |

### 1.3 面积、可视化、报告与演示资产

| 资产 | 路径 | 说明 |
|---|---|---|
| 面积计算工具 | `src/area/area_calculator.py` | 掩膜→`area_result.json`/`area_table.csv`；错误码 `MASK_INVALID`、`PIXEL_SIZE_INVALID`、`CLASS_MAP_INVALID` 等 |
| 面积工具说明 | `src/area/README.md` | 公式、JSON/CSV 字段和单位换算 |
| 端到端演示函数 | `src/demo/m2_end_to_end_demo.py` | `run_end_to_end_demo()` 可被 M3 任务 Worker 复用：推理→面积→可视化→报告 |
| Notebook 演示 | `notebooks/m2_06_end_to_end_demo.ipynb` | 输入 p04 的完整演示流程与局限说明 |
| 可视化资产示例 | `docs/10-reviews/assets/m2_06_p04_end_to_end.jpg` | 展示 RGB/NDVI/掩膜图例/面积柱状图 |
| M2 基线报告 | `docs/10-reviews/M2_BASELINE_REPORT.md` | 固定测试集指标、面积误差、推理时间和目标偏差 |
| M2-06 记录 | `docs/10-reviews/M2_06_END_TO_END_DEMO_RECORD.md` | CLI/Notebook 验证与限制清单 |

### 1.4 大模型与 Mock 原型

| 资产 | 路径 | 说明 |
|---|---|---|
| OpenAI-compatible 验证脚本 | `experiments/20261217-llm-api-validation/validate_openai_compatible.py` | 已验证 DeepSeek `deepseek-flash` Tool Calls 15/15、JSON 15/15 |
| Mock 离线兜底 | `experiments/20261217-llm-api-validation/mock_fallback.py` | 无网络/Key/额度时返回固定结构化结果 |
| 调用约束 | `docs/03-architecture/LLM_API_VALIDATION_PLAN.md` | 环境变量读取 Key；每任务最多 2 次主调用 + 1 次修复重试；失败降级 Mock |

## 2. M3 API 与存储契约

### 2.1 API 端点（冻结）

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/v1/health` | 健康检查、模型和 Mock 状态 |
| GET | `/api/v1/samples` | 默认演示样本列表 |
| POST | `/api/v1/tasks` | 提交分析任务 |
| GET | `/api/v1/tasks/{task_id}` | 查询任务状态和进度 |
| GET | `/api/v1/tasks/{task_id}/segmentation` | 查询分割掩膜和下载地址 |
| GET | `/api/v1/tasks/{task_id}/area` | 查询面积统计 |
| GET | `/api/v1/tasks/{task_id}/report` | 查询报告内容和下载地址 |
| GET | `/api/v1/tasks/{task_id}/files/{filename}` | 下载结果文件 |
| POST | `/api/v1/knowledge/query` | 预留接口，MVP 返回 `501 KG_NOT_ENABLED` |

### 2.2 任务状态、DAG 与存储

- 任务状态：`queued → running → succeeded | failed`；
- 内部固定 DAG：`validate_input → load_sample → segment_crops → calculate_area → generate_report`；
- 并发：单进程 Worker，MVP 最大并发 1；不引入 Celery/Redis；
- SQLite：`outputs/runtime/tasks.db`；
- 任务结果目录：`outputs/runs/<task_id>/`，包含：
  - `segmentation_mask.png`
  - `area_result.json`
  - `area_table.csv`
  - `report.md`
  - `task.json`
  - `task.log.jsonl` 和必要可视化文件；
- 大模型调用/报告失败不使已算出的分类和面积结果失效；记录降级模式（`llm`、`template`、`mock`）。

## 3. M3 工具封装输入输出约定

| 工具 | 输入 | 输出 | 复用与注意点 |
|---|---|---|---|
| `load_sample` / `extract_features` | `sample_id` 或样本路径、影像元数据 | RGB/NDVI 预览、NPZ 特征路径、尺寸/CRS/像素大小 | 复用 M2-01 瓦片/清单；非法样本返回 `SAMPLE_NOT_FOUND` / `IMAGE_FORMAT_UNSUPPORTED` |
| `segment_crops` | 特征 NPZ、`model_id`、类别映射 | 预测掩膜 PNG、像素计数、模型元数据 | 复用 `rf_v1_20261218` 和 `rf_features.predict_mask`；模型缺失返回 `MODEL_NOT_FOUND`，推理失败返回 `INFERENCE_FAILED` |
| `calculate_area` | 掩膜路径、`pixel_size_m`、`class_map_version=v1`、`ignore_class_id=255` | `area_result.json`、`area_table.csv` | 必须调用 M2-04 面积工具；面积只能来自该工具，禁止 LLM 直接生成；错误映射为 `MASK_INVALID` / `AREA_CALCULATION_FAILED` |
| `generate_report` | 任务信息、模型元数据、面积结果、生成模式 | `report.md`（template/mock/llm） | 报告面积数字必须逐项来自 `area_result.json`；LLM 失败转 Mock；报告必须包含已知限制 |
| `knowledge_query` | 问题、top_k | 后续版本答案+来源；MVP 返回 `501 KG_NOT_ENABLED` | MVP 不实现知识事实、检索和 RAG |

## 4. 大模型适配与参数澄清要求

- 默认服务：DeepSeek `deepseek-flash`，API Key 只从环境变量或本地 `.env` 读取，不进入代码、日志、Git 或前端；
- 适配层必须输出可验证 JSON / Function Calling 结构化结果，不把 LLM 输出直接当面积或真值；
- 每任务最多 2 次主调用，允许 1 次修复重试；超时、429、5xx 重试 1 次后切换 Mock；
- 缺少区域、日期、影像或样本时，智能体必须追问或返回 `INVALID_REQUEST`，不能猜测后直接执行；
- 固定测试指令：M3-03 至少准备 20 条测试指令（可按 10 条固定指令 × 2 次运行组织），覆盖正常完成、缺参数追问、工具失败、Mock 降级和知识图谱 501。
- 接口边界：冻结的 `/api/v1/tasks` 接收结构化 `sample_id` + `options`；自然语言指令由大模型适配层 `plan_task`/`clarify_missing` 转换为结构化请求，M3 不新增未冻结的聊天端点。

## 5. 统一错误码（M3 必须实现）

| 错误码 | HTTP | 主要触发场景 |
|---|---:|---|
| `INVALID_REQUEST` | 400 | 缺字段、参数格式错误、缺区域/日期/样本 |
| `SAMPLE_NOT_FOUND` | 404 | 样本 ID 或路径不存在 |
| `TASK_NOT_FOUND` | 404 | task_id 不存在 |
| `TASK_NOT_READY` | 409 | 任务未完成时查询结果 |
| `IMAGE_FORMAT_UNSUPPORTED` | 422 | 影像格式不支持 |
| `MASK_INVALID` | 422 | 掩膜格式/尺寸/像素值/类别映射非法 |
| `MODEL_NOT_FOUND` | 404 | 模型目录或模型文件不存在 |
| `INFERENCE_FAILED` | 500 | 推理执行失败 |
| `AREA_CALCULATION_FAILED` | 500 | 面积计算结果失败 |
| `REPORT_GENERATION_FAILED` | 500 | 报告生成失败，可降级 Mock |
| `LLM_UNAVAILABLE` | 503 | 大模型不可用，内部应降级 Mock |
| `KG_NOT_ENABLED` | 501 | MVP 知识图谱接口预留 |
| `FILE_NOT_FOUND` | 404 | 成功任务的白名单文件缺失（M3 防御性补充） |
| `INTERNAL_ERROR` | 500 | 未归类内部错误（M3 防御性补充） |

> M2 的 `AreaCalculationError.code` 需在 M3 服务层映射为上述 API 错误码；所有错误响应采用 `{"error":{"code","message","details"},"request_id"}` 统一结构。

## 6. M3 待办与交接验收

- [ ] M3-01 实现 Flask API、SQLite 任务库和单进程 Worker；
- [ ] M3-01 实现 `/health`、`/samples`、`/tasks`、状态轮询；
- [ ] M3-02 接入 `rf_v1` 分类、M2-04 面积、报告模板和 DeepSeek/Mock 适配；
- [ ] M3-02 实现参数校验、缺参追问、统一错误码和异常提示；
- [ ] M3-02 让报告表格和面积数字严格对应 `area_result.json`；
- [ ] M3-02 保存任务日志、模型版本、处理结果和生成模式；
- [ ] M3-03 验证成功、失败、Mock 三条路径；
- [ ] M3-03 完成至少 20 条智能体测试指令集；
- [ ] M3-03 验证知识图谱接口固定返回 `501 KG_NOT_ENABLED`；
- [ ] M3 评审与 M4 交接。

## 7. M3 暂不纳入的内容

- 完整知识图谱、100 条知识事实、检索增强与知识图谱答案服务；
- 知识图谱问答 10 问验收；
- U-Net/SegFormer-B0、多时相、红边/短波红外特征升级；
- 实时卫星影像、全疆覆盖、正式农业面积统计；
- 复杂前端页面、地图交互和部署（属于 M4）；M3 只交付后端 API 和可下载的结果文件。

## 8. 交接风险与提醒

1. **精度风险**：`rf_v1` 固定测试集 mIoU 0.4226、棉花 F1 0.3947、玉米 F1 0.2990，所有演示必须标注“流程验证、非正式农业统计”。
2. **模型文件本地化**：模型约 157MB，位于本地 ignored 目录；M3 启动时必须检查模型存在，缺失返回 `MODEL_NOT_FOUND`，不能静默用空模型或假结果。
3. **LLM 余额与网络**：当前 DeepSeek 余额约 ¥16，需人工监控；Mock 模式必须可离线完成报告降级。
4. **测试集不可动**：M3 不得把 p04/p14 用于调参或更改测试集。
5. **元旦排期**：12 月 28 日至 1 月 3 日含元旦假期，关键联调避免集中在 1 月 1 日。
6. **范围控制**：知识图谱完整服务暂缓，不阻塞 M3 API 端到端演示；相关资料保留但不要把它变成 M3 阻塞项。

## 9. 相关文档

- [M2 评审记录](./M2_REVIEW_RECORD.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [API 接口规范](../04-interfaces/API_SPEC.md)
- [数据格式与命名规范](../04-interfaces/DATA_FORMATS_AND_NAMING.md)
- [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md)
- [阶段二执行方案](../00-collaboration/STAGE2_EXECUTION_PLAN.md)
- [M2 基线报告](./M2_BASELINE_REPORT.md)