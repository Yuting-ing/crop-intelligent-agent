# M3 API 与工具契约（冻结版 m3-v1.0）

| 项目 | 内容 |
|---|---|
| 契约版本 | `m3-v1.0` |
| 状态 | **已冻结** |
| 冻结日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 适用范围 | 阶段三工具集、调度程序、SQLite 任务库和 Flask API |
| 上游基线 | [API 接口规范](./API_SPEC.md)、[数据格式与命名规范](./DATA_FORMATS_AND_NAMING.md)、[总体架构](../03-architecture/OVERALL_ARCHITECTURE.md) |
| 机器可读契约 | [contracts/m3_v1/README.md](./contracts/m3_v1/README.md) |
| M3 交接清单 | [M3_HANDOFF_CHECKLIST.md](../10-reviews/M3_HANDOFF_CHECKLIST.md) |

> 本契约冻结 M3 的端点集合、请求/响应 JSON、工具输入输出、错误码、任务状态机和固定 DAG。M3 实现不得新增未冻结端点；若必须修改契约，先登记 ADR 并升级契约版本。

## 1. 冻结的实际值与边界

- 默认监听：`127.0.0.1:8000`，API 基准路径 `/api/v1`；
- 默认模型：`rf_v1_20261218`；
- 默认样本：`shihezi_20260711_t45tvk_1024`（1024×1024，EPSG:32645，10m，`image_id=S2B_45TVK_20260711_0_L2A`，2026-07-11）；
- 样本内部本地映射：`data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024.npz`（本地忽略文件，缺失返回 `SAMPLE_NOT_FOUND`）；
- 类别映射 `v1`：`0=其他/背景`、`1=棉花`、`2=玉米`、`255=忽略/不确定`；
- 任务 ID 格式：`task_<YYYYMMDD_HHMMSS>_<4hex>`（时间部分为 Asia/Shanghai）；
- 请求 ID：`req_<YYYYMMDD>_<4hex>`；时间戳：ISO 8601 UTC（以 `Z` 结尾）；
- 默认只允许一个已校验的 1024 演示样本，不提供任意原始影像上传接口；
- **不新增聊天端点**：自然语言由 LLM 适配层 `plan_task`/`clarify_missing` 转成结构化 `POST /api/v1/tasks` 请求。

## 2. 冻结端点清单（9 个）

| # | 方法 | 路径 | 成功状态 | 说明 |
|---:|---|---|---:|---|
| 1 | GET | `/api/v1/health` | 200 | 服务、模型和 Mock 状态 |
| 2 | GET | `/api/v1/samples` | 200 | 固定演示样本列表 |
| 3 | POST | `/api/v1/tasks` | 202 | 提交结构化样本分析任务 |
| 4 | GET | `/api/v1/tasks/{task_id}` | 200 | 查询状态、进度、当前步骤和错误 |
| 5 | GET | `/api/v1/tasks/{task_id}/segmentation` | 200 | 获取分类掩膜元数据和下载地址 |
| 6 | GET | `/api/v1/tasks/{task_id}/area` | 200 | 获取面积统计和 CSV 地址 |
| 7 | GET | `/api/v1/tasks/{task_id}/report` | 200 | 获取 Markdown 报告和生成模式 |
| 8 | GET | `/api/v1/tasks/{task_id}/files/{filename}` | 200 | 按白名单下载结果文件 |
| 9 | POST | `/api/v1/knowledge/query` | 501 | 知识图谱预留接口，固定返回 `KG_NOT_ENABLED` |

### 2.1 `GET /api/v1/health`

```json
{
  "status": "ok",
  "version": "mvp-0.1",
  "model_id": "rf_v1_20261218",
  "model_ready": true,
  "mock_mode_available": true,
  "llm_configured": true
}
```

`status` 允许 `ok`（模型/服务可用）或 `degraded`（进程可用但模型不可用）；`model_ready` 为 M3 健康检查新增补充字段。

### 2.2 `GET /api/v1/samples`

返回恰好 1 个固定演示样本：

```json
{
  "samples": [{
    "sample_id": "shihezi_20260711_t45tvk_1024",
    "title": "石河子—玛纳斯 2026-07-11 演示样本",
    "region": "石河子—玛纳斯绿洲农业区",
    "image_id": "S2B_45TVK_20260711_0_L2A",
    "acquire_date": "2026-07-11",
    "crs": "EPSG:32645",
    "pixel_size_m": 10,
    "width": 1024,
    "height": 1024,
    "classes": [
      {"id": 0, "name": "其他/背景", "color": "#bdbdbd"},
      {"id": 1, "name": "棉花", "color": "#f4d03f"},
      {"id": 2, "name": "玉米", "color": "#2ecc71"}
    ],
    "ignore_class": {"id": 255, "name": "忽略/不确定", "color": "#000000"}
  }]
}
```

### 2.3 `POST /api/v1/tasks`

请求：

```json
{
  "sample_id": "shihezi_20260711_t45tvk_1024",
  "options": {
    "model_id": "rf_v1_20261218",
    "use_llm_report": true,
    "llm_mode": "primary"
  }
}
```

- `sample_id` 必填；`options` 可省略；
- `options.model_id` 默认 `rf_v1_20261218`，不存在返回 `404 MODEL_NOT_FOUND`；
- `options.use_llm_report` 默认 `true`，`false` 时只用 template/Mock；
- `options.llm_mode` 仅允许 `primary`/`mock`，默认 `primary`。

成功响应（202 Accepted）：

```json
{
  "task_id": "task_20261221_153000_a1b2",
  "status": "queued",
  "created_at": "2026-12-21T07:30:00Z",
  "links": {
    "self": "/api/v1/tasks/task_20261221_153000_a1b2",
    "segmentation": "/api/v1/tasks/task_20261221_153000_a1b2/segmentation",
    "area": "/api/v1/tasks/task_20261221_153000_a1b2/area",
    "report": "/api/v1/tasks/task_20261221_153000_a1b2/report"
  }
}
```

### 2.4 `GET /api/v1/tasks/{task_id}`

运行中响应示例：

```json
{
  "task_id": "task_20261221_153000_a1b2",
  "status": "running",
  "progress": 55,
  "current_step": "segment_crops",
  "message": "正在生成作物分类掩膜",
  "created_at": "2026-12-21T07:30:00Z",
  "updated_at": "2026-12-21T07:30:03Z",
  "error": null,
  "links": {
    "self": "/api/v1/tasks/task_20261221_153000_a1b2",
    "segmentation": "/api/v1/tasks/task_20261221_153000_a1b2/segmentation",
    "area": "/api/v1/tasks/task_20261221_153000_a1b2/area",
    "report": "/api/v1/tasks/task_20261221_153000_a1b2/report"
  }
}
```

成功状态：`status="succeeded"`、`progress=100`、`current_step="completed"`、`error=null`。失败时 `status="failed"`、`error` 必须为 `{code,message,details?}`，并保留最后进度和失败步骤；失败响应同样包含完整时间戳和 links。

### 2.5 `GET /api/v1/tasks/{task_id}/segmentation`

仅 `succeeded` 任务可读取，否则返回 `409 TASK_NOT_READY`。示例（1024 演示样本）：

```json
{
  "task_id": "task_20261221_153000_a1b2",
  "image_id": "S2B_45TVK_20260711_0_L2A",
  "model_id": "rf_v1_20261218",
  "mask_format": "png",
  "mask_width": 1024,
  "mask_height": 1024,
  "crs": "EPSG:32645",
  "pixel_size_m": 10,
  "classes": [
    {"id": 0, "name": "其他/背景", "color": "#bdbdbd"},
    {"id": 1, "name": "棉花", "color": "#f4d03f"},
    {"id": 2, "name": "玉米", "color": "#2ecc71"}
  ],
  "ignore_class": {"id": 255, "name": "忽略/不确定", "color": "#000000"},
  "pixel_counts": {"0": 728103, "1": 149147, "2": 171304, "255": 22},
  "mask_url": "/api/v1/tasks/task_20261221_153000_a1b2/files/segmentation_mask.png",
  "download_url": "/api/v1/tasks/task_20261221_153000_a1b2/files/segmentation_mask.png?download=1"
}
```

### 2.6 `GET /api/v1/tasks/{task_id}/area`

API 响应字段与阶段一 `API_SPEC` 一致；可下载的 `area_result.json` 保留 `class_map_version`（见 M2-04 契约）。

```json
{
  "task_id": "task_20261221_153000_a1b2",
  "unit": "km2",
  "pixel_size_m": 10,
  "pixel_area_m2": 100,
  "valid_pixels": 1048554,
  "ignore_pixels": 22,
  "valid_area_km2": 104.8554,
  "ignore_area_km2": 0.0022,
  "classes": [
    {"class_id": 0, "name": "其他/背景", "pixels": 728103, "area_km2": 72.8103, "ratio_percent": 69.4388},
    {"class_id": 1, "name": "棉花", "pixels": 149147, "area_km2": 14.9147, "ratio_percent": 14.2241},
    {"class_id": 2, "name": "玉米", "pixels": 171304, "area_km2": 17.1304, "ratio_percent": 16.3372}
  ],
  "csv_url": "/api/v1/tasks/task_20261221_153000_a1b2/files/area_table.csv",
  "generated_at": "2026-12-21T07:30:05Z"
}
```

### 2.7 `GET /api/v1/tasks/{task_id}/report`

```json
{
  "task_id": "task_20261221_153000_a1b2",
  "format": "markdown",
  "generation_mode": "mock",
  "content": "# 石河子—玛纳斯作物分类报告\n...",
  "download_url": "/api/v1/tasks/task_20261221_153000_a1b2/files/report.md"
}
```

`generation_mode` 只能是 `llm`、`template` 或 `mock`；报告中的面积数字必须逐项来自 `area_result.json`，且必须包含演示级精度限制。

### 2.8 `GET /api/v1/tasks/{task_id}/files/{filename}`

允许的文件名白名单固定为：

`segmentation_mask.png`、`area_table.csv`、`area_result.json`、`report.md`、`task.json`。

- 白名单外文件名或路径穿越：`400 INVALID_REQUEST`；
- 任务不存在：`404 TASK_NOT_FOUND`；
- 任务未成功：`409 TASK_NOT_READY`；
- 任务成功但文件缺失：`404 FILE_NOT_FOUND`（M3 防御性错误码）；
- `?download=1` 时使用 `Content-Disposition: attachment`。

### 2.9 `POST /api/v1/knowledge/query`

请求：

```json
{"query": "新疆棉花的主要生育期是什么？", "top_k": 3}
```

MVP 固定返回 501：

```json
{
  "error": {
    "code": "KG_NOT_ENABLED",
    "message": "Knowledge graph is reserved for a later MVP version"
  },
  "request_id": "req_20261221_a1b2"
}
```

### 2.10 统一错误响应

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "sample_id is required",
    "details": {"field": "sample_id"}
  },
  "request_id": "req_20261221_a1b2"
}
```

## 3. 任务状态机和固定 DAG

### 3.1 状态与迁移

| 当前状态 | 允许迁移 | 触发 |
|---|---|---|
| `queued` | `running` | Worker 领取任务 |
| `running` | `succeeded` | 固定 DAG 全部完成 |
| `running` | `failed` | 任一步骤失败 |
| `succeeded` | 终态 | — |
| `failed` | 终态 | — |

- 任务级**不自动重试**；失败后由客户端重新提交新任务；
- 单进程 Worker，MVP 最大并发 1；
- 步骤失败后停止后续步骤，保留已完成输出和错误信息；
- LLM 瞬态失败在 `generate_report` 内重试/降级 Mock，不改变任务状态机；仅当模板和 Mock 都失败时才标记 `REPORT_GENERATION_FAILED`。

### 3.2 固定 DAG 与进度

| 顺序 | `current_step` | 依赖 | 进度建议 | 产出 |
|---:|---|---|---:|---|
| 1 | `validate_input` | — | 10 | 校验样本、模型和选项 |
| 2 | `load_sample` | validate_input | 30 | 读取 1024 样本 NPZ/RGB/NDVI |
| 3 | `segment_crops` | load_sample | 55 | `segmentation_mask.png`、`pixel_counts` |
| 4 | `calculate_area` | segment_crops | 75 | `area_result.json`、`area_table.csv` |
| 5 | `generate_report` | calculate_area | 90 | `report.md`、`generation_mode` |
| 6 | `completed` | generate_report | 100 | 任务成功，结果可读取 |

`queued` 时 `progress=0`、`current_step="queued"`；`running` 时 `1≤progress≤99` 且 `current_step` 为上述步骤之一；`failed` 保留最后进度和失败步骤。`progress` 允许在阶段内递增，但上表为冻结的名义值。

## 4. 工具契约

机器可读输入/输出 schema 在 [tool_contracts.json](./contracts/m3_v1/tool_contracts.json)。

| 工具 | 输入 | 输出 | 错误码 |
|---|---|---|---|
| `load_sample` | `sample_id` | 样本路径、RGB/NDVI、宽高、CRS、像素大小、class map 版本 | `SAMPLE_NOT_FOUND`、`IMAGE_FORMAT_UNSUPPORTED` |
| `segment_crops` | `sample_id`、`model_id`（默认 `rf_v1_20261218`） | 掩膜路径、尺寸、模型 ID、类别、`pixel_counts` | `SAMPLE_NOT_FOUND`、`IMAGE_FORMAT_UNSUPPORTED`、`MODEL_NOT_FOUND`、`INFERENCE_FAILED` |
| `calculate_area` | `task_id`、掩膜路径、像素大小、class map/ignore ID、可选宽高 | 面积 JSON/CSV 路径与面积结果 | `MASK_INVALID`、`AREA_CALCULATION_FAILED` |
| `generate_report` | 任务/样本/模型、面积 JSON 路径、`use_llm_report`、`llm_mode` | 报告路径、`format=markdown`、`generation_mode`、内容 | `REPORT_GENERATION_FAILED`、`LLM_UNAVAILABLE` |
| `knowledge_query` | `query`、可选 `top_k` | MVP 无成功输出 | `KG_NOT_ENABLED`（501） |

M2 面积工具错误映射：`MASK_INVALID`/`CLASS_MAP_INVALID`/`PIXEL_SIZE_INVALID → MASK_INVALID`；`MASK_NOT_FOUND → AREA_CALCULATION_FAILED`。

### 4.1 LLM 适配器（内部契约）

- `plan_task(user_text, available_samples)`：输出 `{status, task_request, missing_fields, message}`；`status=ready` 时 `task_request` 必须通过 `task_create_request.schema.json` 校验；缺参时 `needs_clarification` 且 `task_request=null`；
- `report_consistency(report_content, area_result)`：输出 `{consistent, mismatches}`；不一致时必须修复或降级 Mock；
- 最多 2 次主调用 + 1 次修复重试（每任务最多 3 次）；超时/429/5xx 重试 1 次后降级 Mock；
- API Key 只来自环境变量/本地 `.env`，不进入代码、日志、API 响应或 Git。

## 5. 冻结错误码（14 个）

| 错误码 | HTTP | 可重试 | 说明 |
|---|---:|---|---|
| `INVALID_REQUEST` | 400 | 否 | 缺参数或格式错误 |
| `SAMPLE_NOT_FOUND` | 404 | 否 | 样本不存在/文件缺失 |
| `IMAGE_FORMAT_UNSUPPORTED` | 422 | 否 | 影像格式/波段/坐标系不支持 |
| `MODEL_NOT_FOUND` | 404 | 否 | 模型不存在或模型文件缺失 |
| `MASK_INVALID` | 422 | 否 | 掩膜/类别/像素大小非法 |
| `INFERENCE_FAILED` | 500 | 否 | 推理失败，可重提新任务 |
| `AREA_CALCULATION_FAILED` | 500 | 否 | 面积计算失败 |
| `REPORT_GENERATION_FAILED` | 500 | 是 | 报告生成失败，可降级 Mock |
| `LLM_UNAVAILABLE` | 503 | 是 | 大模型超时/限流/不可用，内部降级 Mock |
| `TASK_NOT_FOUND` | 404 | 否 | task_id 不存在 |
| `TASK_NOT_READY` | 409 | 否 | 任务尚未成功 |
| `KG_NOT_ENABLED` | 501 | 否 | MVP 知识图谱未启用 |
| `FILE_NOT_FOUND` | 404 | 否 | 成功任务的白名单文件缺失（M3 防御性补充） |
| `INTERNAL_ERROR` | 500 | 否 | 未归类内部错误（M3 防御性补充） |

## 6. 与阶段一 API_SPEC 的差异说明

本契约不新增端点，但明确以下实际值/澄清项：

1. 示例中的模型从 `rf_v1_20261217` 冻结为实际模型 `rf_v1_20261218`；默认样本保持 API_SPEC 的 `shihezi_20260711_t45tvk_1024`；
2. `/health` 增加 `model_ready`，`status` 允许 `degraded`，用于启动时检查模型；
3. 任务失败状态也要求完整 `message/created_at/updated_at/links`；API_SPEC 的失败示例是缩写；
4. 增加 `FILE_NOT_FOUND`、`INTERNAL_ERROR` 两个防御性错误码；
5. 不新增聊天端点，自然语言通过内部 LLM 适配器转换为结构化任务请求。

## 7. 变更规则与验证

- 本契约冻结后，M3 实现不得新增端点、删除字段或更改错误码含义；
- 如需变更，先写 ADR、升级契约版本（如 `m3-v1.1`）并更新 `docs/04-interfaces/contracts/m3_v1/`；
- 验证命令：

```powershell
python -X utf8 -m unittest tests.test_m3_contracts -v
```

## 8. 相关文档

- [M3 机器契约目录](./contracts/m3_v1/README.md)
- [API 接口规范](./API_SPEC.md)
- [数据格式与命名规范](./DATA_FORMATS_AND_NAMING.md)
- [M3 API 交接清单](../10-reviews/M3_HANDOFF_CHECKLIST.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md)