# 简易网页版总体架构

| 项目 | 内容 |
|---|---|
| 文档状态 | 已确定（MVP 默认架构） |
| 制定日期 | 2026-12-17 |
| 负责人 | @Yuting-ing |
| 关联问题/任务 | Q-012（#13）、Q-013（#14）、T-006（#34） |
| 适用范围 | 石河子—玛纳斯、2026-07-11 单时相、3 类、10 瓦片试标的简易 Web MVP |

## 1. 设计原则

1. **单机优先**：首版在自己的 Windows 电脑本地运行，不依赖云服务器、容器、Redis 或外部数据库；
2. **简单可运行**：使用本机已安装的 Python、Flask、scikit-learn、joblib、Pillow、NumPy、Pandas、Matplotlib；
3. **确定性计算**：分类掩膜由模型产生，面积必须由程序按像素大小计算，不能由大模型心算；
4. **LLM 可选、Mock 必备**：DeepSeek 不可用时，网页仍能展示完整的离线演示流程；
5. **固定范围**：只支持已冻结的演示区域、单期影像、3 个有效类别和 10 个试标瓦片，不提前引入复杂系统。

## 2. 演示部署环境

| 项目 | 确定方案 |
|---|---|
| 默认部署环境 | **本地单机部署**（本项目 Windows 电脑） |
| 运行方式 | Python 进程启动 Flask 服务，浏览器访问 `http://127.0.0.1:8000` |
| Python | 3.8+（本机已安装 3.8.5） |
| Web 后端 | Flask（本机已安装） |
| 前端 | Flask 托管的 HTML + CSS + 原生 JavaScript；不引入复杂前端构建链 |
| 模型 | scikit-learn RandomForest + joblib（本机已安装） |
| 图像/表格 | Pillow、NumPy、Pandas、Matplotlib（本机已安装） |
| 任务存储 | Python 标准库 SQLite，`outputs/runtime/tasks.db` |
| 文件存储 | 本地文件系统 `outputs/runs/<task_id>/` |
| 大模型 | DeepSeek `deepseek-flash`（可选）；Mock 离线兜底 |
| 知识图谱 | **不纳入 MVP 运行**，保留接口 |

说明：

- 默认只监听 `127.0.0.1`，不直接暴露到公网；
- 校内服务器或云服务器不是首版必需条件；后续如果迁移，只需改变部署位置和监听地址，接口保持不变；
- 不引入 Celery、Redis、Docker、Nginx 等额外组件，避免单人环境下增加运维成本。

## 3. 总体架构图

```mermaid
flowchart TB
    FE["Web 前端<br/>HTML / CSS / JavaScript"]
    API["Flask 后端 API"]
    TASK["任务服务<br/>单进程后台 Worker"]
    DB[("SQLite 任务库<br/>outputs/runtime/tasks.db")]
    PREP["样本加载与特征工具<br/>B02/B03/B04/B08 + NDVI"]
    SEG["作物分割/分类工具<br/>RandomForest v1"]
    AREA["面积计算工具<br/>掩膜 → 像素面积"]
    REPORT["报告生成器"]
    LLM["LLM 适配层<br/>DeepSeek Flash / Mock"]
    OUT[("本地输出文件<br/>outputs/runs/task_id/")]
    KG["知识图谱接口<br/>后续版本预留"]

    FE <-->|"HTTP/JSON"| API
    API --> TASK
    TASK --> DB
    TASK --> PREP
    PREP --> SEG
    SEG -->|"分类掩膜 PNG + 元数据"| AREA
    AREA --> REPORT
    TASK --> REPORT
    REPORT <-->|"可选 LLM / Mock"| LLM
    TASK --> OUT
    REPORT --> OUT
    API --> OUT
    KG -.->|"MVP 返回 501"| API
```

## 4. 模块职责

### 4.1 Web 前端

- 选择默认演示样本；
- 显示真彩色 RGB、NDVI 和当前任务状态；
- 提交任务并轮询任务状态；
- 展示分类掩膜图、图例、面积表、柱状图和报告；
- 提供分类掩膜 PNG、面积表 CSV、报告 Markdown 的查看/下载入口；
- 页面明确显示“单时相、少量标注、单人自标自核、演示级精度”的限制。

### 4.2 Flask 后端 API

- 校验请求参数、启动/查询任务；
- 提供样本列表、任务状态、分割结果、面积统计、报告和文件下载接口；
- 不把 API Key 暴露给前端；读取 `.env` 或系统环境变量；
- 返回统一 JSON 错误结构，具体见 [API 规范](../04-interfaces/API_SPEC.md)。

### 4.3 任务服务 / 调度程序

- 使用内存队列 + 单进程后台线程（MVP 最大并发 1）；
- 任务状态：`queued → running → succeeded | failed`；
- 内部步骤：`validate_input → load_sample → segment_crops → calculate_area → generate_report`；
- 每个任务的状态和结果元数据写入 SQLite，重启后仍可查询；
- 不对整个任务自动重试；用户可重新提交新任务。

### 4.4 工具集

| 工具 | 输入 | 输出 |
|---|---|---|
| `load_sample` / `extract_features` | 固定样本 ID 或 Canonical 影像样本 | RGB 预览、NDVI、特征矩阵、元数据 |
| `segment_crops` | 特征矩阵、`model_id`、类别映射 | 分类掩膜 PNG、像素计数、模型元数据 |
| `calculate_area` | 掩膜 PNG、类别映射、`pixel_size_m`、CRS | 面积 JSON、面积 CSV |
| `generate_report` | 任务信息、面积结果、生成模式 | Markdown 报告字符串/文件 |
| `knowledge_query`（预留） | 问题文本、top_k | 后续版本：答案 + 来源；MVP 返回 `KG_NOT_ENABLED` |

### 4.5 分割工具与面积工具之间的接口

分割工具和面积工具之间只通过标准化的“掩膜 + 元数据”交接，不直接共享内存变量：

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "mask_path": "outputs/runs/task_20261217_153000_a1b2/segmentation_mask.png",
  "width": 1024,
  "height": 1024,
  "crs": "EPSG:32645",
  "pixel_size_m": 10,
  "classes": [
    {"id": 0, "name": "其他/背景"},
    {"id": 1, "name": "棉花"},
    {"id": 2, "name": "玉米"}
  ],
  "ignore_class_id": 255,
  "pixel_counts": {"0": 1234, "1": 456, "2": 789, "255": 10}
}
```

面积工具必须：

- 校验掩膜尺寸、像素值和 `pixel_size_m > 0`；
- 按 `area_km2 = count × pixel_size_m² / 1,000,000` 计算；
- 256 类（`255=忽略`）不进入有效面积和各类别占比；
- 不信任 LLM 输出中的任何面积数值。

### 4.6 大模型适配层

- 主模型：DeepSeek `deepseek-flash`；
- 用途：可选的固定指令规划、报告文字生成；
- 调用次数：每任务最多 2 次主调用，允许 1 次修复重试（最多 3 次）；
- 失败降级：超时/429/5xx 重试 1 次后切换 Mock；报告生成失败不使已算出的分类和面积结果失效；
- API Key 只从后端环境变量读取，不进前端、不进日志、不进 Git。

### 4.7 存储

| 路径 | 内容 | 是否进 Git |
|---|---|---|
| `data/samples/pilot/` | 试标 RGB/NDVI 瓦片、原始样例 | 否（本地忽略） |
| `data/labels/pilot/` | 小型 256×256 PNG 掩膜和 manifest | 是（只限小型 PNG/CSV） |
| `models/rf/v1_20261217/` | 随机森林模型和元数据 | 默认否，按发布需要另存 |
| `outputs/runs/<task_id>/` | 任务输入/掩膜/面积/报告/日志 | 否 |
| `outputs/runtime/tasks.db` | SQLite 任务状态库 | 否 |
| `outputs/logs/app.log` | 应用日志 | 否 |

### 4.8 知识图谱

知识图谱不在首版运行范围内。API 和架构保留 `POST /api/v1/knowledge/query` 的接口位置，MVP 返回 `501 KG_NOT_ENABLED`；后续建立知识库后再实现答案与来源可追溯。

## 5. 任务执行流程

```text
1. 前端 GET /api/v1/samples 选择默认样本
2. 前端 POST /api/v1/tasks 提交任务
3. 后端校验参数，写入 SQLite，返回 task_id（HTTP 202）
4. 后台 Worker 领取任务并更新状态为 running
5. load_sample / extract_features：加载并校验样例，生成特征
6. segment_crops：随机森林推理，生成 classification mask
7. calculate_area：校验掩膜并计算各类面积
8. generate_report：模板报告 + 可选 DeepSeek，失败时使用 Mock
9. Worker 写入结果并更新任务状态 succeeded
10. 前端轮询 GET /api/v1/tasks/{task_id}，成功后读取图、面积和报告
```

## 6. 异步任务、日志、错误码和重试

### 6.1 任务状态与步骤

| 状态 | 含义 |
|---|---|
| `queued` | 已创建，等待 Worker |
| `running` | 正在执行 |
| `succeeded` | 全部步骤成功 |
| `failed` | 关键步骤失败，不能产生完整结果 |

| 步骤 `current_step` | 进度建议 | 说明 |
|---|---:|---|
| `validate_input` | 10 | 参数与样本校验 |
| `load_sample` | 30 | 读取影像、计算特征和 RGB/NDVI |
| `segment_crops` | 55 | 随机森林推理并生成掩膜 |
| `calculate_area` | 75 | 掩膜校验和面积统计 |
| `generate_report` | 90 | 模板/LLM 报告 |
| `completed` | 100 | 完成 |

### 6.2 日志

- 每任务一个 JSON Lines 文件：`outputs/runs/<task_id>/task.log.jsonl`；
- 全局日志：`outputs/logs/app.log`；
- 每条日志包含：`timestamp`、`level`、`task_id`、`step`、`message`、`latency_ms`、`error_code`（如适用）；
- 日志不得记录 API Key、完整请求头、用户隐私数据。

### 6.3 错误码

| 错误码 | HTTP 状态 | 含义 | 可重试 |
|---|---:|---|---|
| `INVALID_REQUEST` | 400 | 请求参数缺失或格式错误 | 否 |
| `SAMPLE_NOT_FOUND` | 404 | 样本 ID 不存在 | 否 |
| `IMAGE_FORMAT_UNSUPPORTED` | 422 | 输入影像格式/波段/坐标系不支持 | 否 |
| `MODEL_NOT_FOUND` | 404 | 模型版本不存在 | 否 |
| `MASK_INVALID` | 422 | 掩膜尺寸、像素值或类别映射不合法 | 否 |
| `INFERENCE_FAILED` | 500 | 模型推理失败 | 否（可重新提交新任务） |
| `AREA_CALCULATION_FAILED` | 500 | 面积计算失败 | 否 |
| `REPORT_GENERATION_FAILED` | 500 | 报告生成失败（可降级 Mock） | 是 |
| `LLM_UNAVAILABLE` | 503 | DeepSeek 超时/限流/不可用 | 是（最多 1 次，随后 Mock） |
| `TASK_NOT_FOUND` | 404 | task_id 不存在 | 否 |
| `TASK_NOT_READY` | 409 | 任务尚未成功，结果不可读取 | 否 |
| `KG_NOT_ENABLED` | 501 | 知识图谱未启用（MVP 预留） | 否 |

统一错误响应格式：

```json
{
  "error": {
    "code": "TASK_NOT_READY",
    "message": "Task has not succeeded yet",
    "details": {"task_id": "task_...", "status": "running"}
  },
  "request_id": "req_..."
}
```

### 6.4 重试机制

- 本地确定性步骤（加载、推理、面积计算）：不自动重试；失败即记录并通过 `GET /tasks/{task_id}` 返回失败原因；
- DeepSeek 调用：超时/429/5xx 最多重试 1 次（总 2 次尝试），建议短暂 backoff；仍失败则 Mock 报告；
- 任务级不自动重试，用户可重新提交新任务并生成新的 `task_id`；
- 生成报告失败时，只要分类和面积成功，任务仍可成功，`report.generation_mode` 标记为 `template` 或 `mock`。

## 7. 部署与演示方式

- **MVP 默认**：本地单机部署，`http://127.0.0.1:8000`；
- 启动前检查：Python 3.8+、Flask、scikit-learn、joblib、Pillow、NumPy、Pandas、Matplotlib；
- 数据/模型不进 Git，部署时使用本地已有的 `data/` 和 `models/`；
- 现场演示：先打开默认样本并运行本地分类/面积/模板报告；DeepSeek 可用时显示 LLM 报告，否则自动 Mock；
- 可选后续：迁移到校内服务器或云服务器时，保持同样 API，只改 `host/port` 和环境变量。
- 备份策略：小型试标掩膜和 manifest 纳入 Git；原始/处理后数据、模型和 outputs/runs/ 保存在本地，并定期备份到外置硬盘或网盘；API Key 只保存在本机环境变量或 .env，备份负责人为 @Yuting-ing。

## 8. 目录结构

```text
.
├── app.py                         # Flask 入口（后续实现）
├── templates/                     # HTML 页面（后续实现）
├── static/                        # CSS/JS（后续实现）
├── src/
│   ├── services/                  # 任务服务、工具封装（后续实现）
│   ├── models/                    # 模型推理封装
│   └── llm/                       # DeepSeek/Mock 适配
├── data/
│   ├── raw/                       # 原始数据（忽略）
│   ├── processed/                 # 处理后数据（忽略）
│   ├── labels/pilot/              # 小尺寸试标掩膜（可跟踪）
│   └── samples/pilot/             # RGB/NDVI 试标瓦片（忽略）
├── models/rf/v1_20261217/         # 随机森林模型和元数据（默认忽略）
├── outputs/
│   ├── runs/<task_id>/            # 单任务结果
│   ├── runtime/tasks.db           # SQLite
│   └── logs/                      # 日志
├── docs/
├── experiments/
└── README.md
```

具体文件命名和格式见 [数据格式与命名规范](../04-interfaces/DATA_FORMATS_AND_NAMING.md)。

## 9. 相关文档

- [API 接口规范](../04-interfaces/API_SPEC.md)
- [数据格式与命名规范](../04-interfaces/DATA_FORMATS_AND_NAMING.md)
- [简易网页版 MVP 范围](../01-requirements/MVP_SCOPE.md)
- [第 4 步技术路线](../05-annotation/STEP4_ANNOTATION_VALIDATION_TECH_ROUTE.md)
- [大模型 API 验证方案](./LLM_API_VALIDATION_PLAN.md)
