# API 接口规范（MVP）

| 项目 | 内容 |
|---|---|
| 版本 | v1（MVP） |
| 状态 | 已确定 |
| 基准路径 | `/api/v1` |
| 默认地址 | `http://127.0.0.1:8000` |
| 数据格式 | JSON UTF-8；文件下载为 PNG/CSV/Markdown |
| 时间格式 | ISO 8601 UTC，例如 `2026-12-17T08:00:00Z`，前端显示为北京时间 |

## 1. 接口总览

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/v1/health` | 健康检查、模型和 Mock 状态 |
| GET | `/api/v1/samples` | 获取默认演示样本列表 |
| POST | `/api/v1/tasks` | 提交分析任务 |
| GET | `/api/v1/tasks/{task_id}` | 查询任务状态和进度 |
| GET | `/api/v1/tasks/{task_id}/segmentation` | 查询分割/分类结果和掩膜下载地址 |
| GET | `/api/v1/tasks/{task_id}/area` | 查询面积统计 |
| GET | `/api/v1/tasks/{task_id}/report` | 查询报告内容和下载地址 |
| GET | `/api/v1/tasks/{task_id}/files/{filename}` | 下载结果文件 |
| POST | `/api/v1/knowledge/query` | 知识图谱查询接口（MVP 预留，返回 501） |

## 2. 健康检查

`GET /api/v1/health`

```json
{
  "status": "ok",
  "version": "mvp-0.1",
  "model_id": "rf_v1_20261217",
  "mock_mode_available": true,
  "llm_configured": true
}
```

## 3. 样本列表

`GET /api/v1/samples`

MVP 默认只有一个固定演示样本，后续可以返回多个样本。

```json
{
  "samples": [
    {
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
    }
  ]
}
```

## 4. 提交任务

`POST /api/v1/tasks`

请求体：

```json
{
  "sample_id": "shihezi_20260711_t45tvk_1024",
  "options": {
    "model_id": "rf_v1_20261217",
    "use_llm_report": true,
    "llm_mode": "primary"
  }
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `sample_id` | string | 是 | 来自 `GET /samples` 的样本 ID |
| `options.model_id` | string | 否 | 默认使用当前发布模型 |
| `options.use_llm_report` | boolean | 否 | 默认 `true`；设为 `false` 时只用模板/Mock |
| `options.llm_mode` | string | 否 | `primary` / `mock`；默认 `primary` |

说明：首版不提供任意原始影像上传接口；只允许提交已校验的本地样本。后续若要上传，输入格式必须符合 [数据格式与命名规范](./DATA_FORMATS_AND_NAMING.md)。

成功响应：`202 Accepted`

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "status": "queued",
  "created_at": "2026-12-17T07:30:00Z",
  "links": {
    "self": "/api/v1/tasks/task_20261217_153000_a1b2",
    "segmentation": "/api/v1/tasks/task_20261217_153000_a1b2/segmentation",
    "area": "/api/v1/tasks/task_20261217_153000_a1b2/area",
    "report": "/api/v1/tasks/task_20261217_153000_a1b2/report"
  }
}
```

## 5. 查询任务状态

`GET /api/v1/tasks/{task_id}`

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "status": "running",
  "progress": 55,
  "current_step": "segment_crops",
  "message": "正在生成作物分类掩膜",
  "created_at": "2026-12-17T07:30:00Z",
  "updated_at": "2026-12-17T07:30:03Z",
  "error": null,
  "links": {
    "self": "/api/v1/tasks/task_20261217_153000_a1b2",
    "segmentation": "/api/v1/tasks/task_20261217_153000_a1b2/segmentation",
    "area": "/api/v1/tasks/task_20261217_153000_a1b2/area",
    "report": "/api/v1/tasks/task_20261217_153000_a1b2/report"
  }
}
```

失败示例：

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "status": "failed",
  "progress": 55,
  "current_step": "segment_crops",
  "error": {
    "code": "INFERENCE_FAILED",
    "message": "模型推理失败：模型文件加载异常"
  }
}
```

状态枚举：`queued`、`running`、`succeeded`、`failed`。

## 6. 查询分割/分类结果

`GET /api/v1/tasks/{task_id}/segmentation`

只有 `succeeded` 任务可返回完整结果，否则返回 `409 TASK_NOT_READY`。

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "image_id": "S2B_45TVK_20260711_0_L2A",
  "model_id": "rf_v1_20261217",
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
  "pixel_counts": {"0": 520000, "1": 254000, "2": 220000, "255": 54576},
  "mask_url": "/api/v1/tasks/task_20261217_153000_a1b2/files/segmentation_mask.png",
  "download_url": "/api/v1/tasks/task_20261217_153000_a1b2/files/segmentation_mask.png?download=1"
}
```

## 7. 查询面积统计

`GET /api/v1/tasks/{task_id}/area`

```json
{
  "task_id": "task_20261217_153000_a1b2",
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
  ],
  "csv_url": "/api/v1/tasks/task_20261217_153000_a1b2/files/area_table.csv",
  "generated_at": "2026-12-17T07:30:05Z"
}
```

说明：百分比为各类别占有效像元（排除 255）的比例；面积和占比保留合适精度，前端统一按同一结果展示。

## 8. 查询报告

`GET /api/v1/tasks/{task_id}/report`

```json
{
  "task_id": "task_20261217_153000_a1b2",
  "format": "markdown",
  "generation_mode": "llm",
  "content": "# 石河子—玛纳斯作物分类报告\n...",
  "download_url": "/api/v1/tasks/task_20261217_153000_a1b2/files/report.md"
}
```

`generation_mode` 取值：

- `llm`：DeepSeek 成功生成；
- `template`：固定模板生成；
- `mock`：离线 Mock 生成。

## 9. 下载结果文件

`GET /api/v1/tasks/{task_id}/files/{filename}`

允许下载的文件名白名单：

- `segmentation_mask.png`：8 位 PNG 分类掩膜；
- `area_table.csv`：面积表 CSV；
- `area_result.json`：面积 JSON；
- `report.md`：Markdown 报告；
- `task.json`：任务快照。

响应头：

```text
Content-Type: image/png | text/csv; charset=utf-8 | application/json; charset=utf-8 | text/markdown; charset=utf-8
Content-Disposition: inline 或 attachment
```

带 `?download=1` 时使用 `attachment`。

## 10. 知识图谱查询接口（MVP 预留）

`POST /api/v1/knowledge/query`

请求体：

```json
{
  "query": "新疆棉花的主要生育期是什么？",
  "top_k": 3
}
```

后续版本成功响应：

```json
{
  "query": "新疆棉花的主要生育期是什么？",
  "status": "ok",
  "answer": "……",
  "sources": [
    {"source_id": "KB-001", "title": "棉花生育期说明", "evidence": "……"}
  ]
}
```

MVP 尚未建设知识图谱，固定返回 `501`：

```json
{
  "error": {
    "code": "KG_NOT_ENABLED",
    "message": "Knowledge graph is reserved for a later MVP version"
  }
}
```

## 11. 错误响应与错误码

统一错误响应：

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "sample_id is required",
    "details": {"field": "sample_id"}
  },
  "request_id": "req_20261217_0001"
}
```

错误码列表见 [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md) 第 6.3 节。常用：

- `INVALID_REQUEST` 400
- `SAMPLE_NOT_FOUND` 404
- `TASK_NOT_FOUND` 404
- `TASK_NOT_READY` 409
- `IMAGE_FORMAT_UNSUPPORTED` 422
- `MASK_INVALID` 422
- `MODEL_NOT_FOUND` 404
- `INFERENCE_FAILED` 500
- `AREA_CALCULATION_FAILED` 500
- `LLM_UNAVAILABLE` 503（内部降级 Mock）
- `KG_NOT_ENABLED` 501

## 12. 前端调用顺序

```text
GET /api/v1/health
→ GET /api/v1/samples
→ POST /api/v1/tasks
→ 每 0.5～1 秒 GET /api/v1/tasks/{task_id} 轮询
→ 状态 succeeded 后：
   GET /segmentation
   GET /area
   GET /report
→ 用户点击下载时 GET /files/{filename}
```

MVP 不在前端直接调用 DeepSeek，也不在浏览器中保存 API Key。
