# M4 前端交接清单（由 M3 交接）

| 项目 | 内容 |
|---|---|
| 交接方向 | M3 API 端到端流程 → M4 可演示系统（网页端与系统集成） |
| 交接日期 | 2026-12-20 |
| 交接人 / 接收人 | @Yuting-ing / @Yuting-ing |
| 上游评审 | [M3 评审记录](./M3_REVIEW_RECORD.md) |
| API 契约 | [M3_API_TOOL_CONTRACT_V1.md](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md) |
| 机器契约 | [contracts/m3_v1/README.md](../04-interfaces/contracts/m3_v1/README.md) |
| M3-03 验收 | [M3-03 验收报告](./M3_03_ACCEPTANCE_REPORT.md) |
| 启动命令 | `python -X utf8 app.py` |

> 交接原则：M4 只消费已冻结的 M3 API，不新增未版本化端点、不直接调用 DeepSeek、不修改模型推理/面积/报告核心逻辑。前端必须显式展示演示级精度限制，不能把面积结果包装成正式农业统计。

## 1. 本地服务与 API

- 默认地址：`http://127.0.0.1:8000`；
- 启动：在仓库根目录执行 `python -X utf8 app.py`；
- 健康检查：`GET /api/v1/health`；
- 数据格式：JSON UTF-8；文件下载为 PNG/CSV/JSON/Markdown；
- 时间格式：ISO 8601 UTC（前端按北京时间显示）；
- 任务 ID：`task_<YYYYMMDD_HHMMSS>_<4hex>`；错误响应带 `request_id`。

### 1.1 冻结端点

| 方法 | 路径 | 前端用途 |
|---|---|---|
| GET | `/api/v1/health` | 启动时检查服务、模型和 LLM/Mock 状态 |
| GET | `/api/v1/samples` | 获取固定演示样本列表（1 个 1024×1024 样本） |
| POST | `/api/v1/tasks` | 提交任务（结构化 `sample_id` + `options`） |
| GET | `/api/v1/tasks/{task_id}` | 轮询任务状态、进度和当前步骤 |
| GET | `/api/v1/tasks/{task_id}/segmentation` | 展示分类掩膜、类别、像元计数和下载地址 |
| GET | `/api/v1/tasks/{task_id}/area` | 展示面积表和 CSV 下载地址 |
| GET | `/api/v1/tasks/{task_id}/report` | 展示 Markdown 报告和生成模式 |
| GET | `/api/v1/tasks/{task_id}/files/{filename}` | 下载掩膜/面积/报告/任务快照文件 |
| POST | `/api/v1/knowledge/query` | MVP 预留，固定返回 501；M4 不建设知识图谱页面 |

### 1.2 推荐前端调用顺序

```text
GET /api/v1/health
→ GET /api/v1/samples
→ POST /api/v1/tasks
→ 轮询 GET /api/v1/tasks/{task_id}，直到 succeeded 或 failed
→ GET /api/v1/tasks/{task_id}/segmentation
→ GET /api/v1/tasks/{task_id}/area
→ GET /api/v1/tasks/{task_id}/report
→ 用户点击下载时 GET /api/v1/tasks/{task_id}/files/{filename}?download=1
```

## 2. 前端必须遵守的数据约定

### 2.1 演示样本

- 样本 ID：`shihezi_20260711_t45tvk_1024`
- 影像：`S2B_45TVK_20260711_0_L2A`，2026-07-11，EPSG:32645，10m；
- 尺寸：1024×1024；
- 类别：`0=其他/背景`（`#bdbdbd`）、`1=棉花`（`#f4d03f`）、`2=玉米`（`#2ecc71`）、`255=忽略/不确定`（`#000000`）；
- 当前 API 只支持固定演示样本，**不提供任意原始影像上传接口**。

### 2.2 提交任务选项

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

- `llm_mode=primary`：有 DeepSeek Key 时走 LLM；不可用时后端自动降级 Mock；
- `llm_mode=mock`：强制 Mock 报告，适合离线演示；
- `use_llm_report=false`：使用固定模板报告；
- 前端**不得**直接调用 DeepSeek 或持有 API Key。

### 2.3 任务状态与错误

- 状态：`queued`、`running`、`succeeded`、`failed`；
- 进度：0～100；步骤：`queued`、`validate_input`、`load_sample`、`segment_crops`、`calculate_area`、`generate_report`、`completed`；
- `failed` 时展示 `error.code`/`error.message`，不要只显示“失败”；
- 结果端点在任务未成功时返回 `409 TASK_NOT_READY`，前端应禁用结果按钮或提示等待；
- 文件端点白名单：`segmentation_mask.png`、`area_table.csv`、`area_result.json`、`report.md`、`task.json`；
- 通用错误结构：`{"error":{"code","message","details?},"request_id"}`。

### 2.4 报告与精度提示

前端必须显示：

- 报告模式：`llm` / `mock` / `template`；
- 明显提示：“当前标签为推断参考标注（inferred_reference_only），模型精度未达到阶段一初定目标，结果仅用于流程演示，不是正式农业分类或面积统计”；
- 不得把预测面积作为正式农业统计承诺。

## 3. M4 页面任务（来自一个月任务看板）

| 任务 | 交付物/验收 | 截止时间 | 状态 |
|---|---|---|---|
| M4-01 前端展示页面 | 样本选择、RGB/NDVI、任务状态轮询 | 2027-01-06 | 已完成 |
| M4-02 分类结果和报告页面 | 分类图、面积表、柱状图、报告、文件下载 | 2027-01-08 | 已完成 |
| M4-03 本地部署与页面端到端联调 | `127.0.0.1:8000` 可稳定打开并走通流程 | 2027-01-10 | 已完成 |

### M4-01 建议页面内容

- 调用 `/health` 显示服务、模型、Mock/LLM 状态；
- 调用 `/samples` 显示固定样本；
- 展示样本 RGB/NDVI 预览：M4-01 已按 [ADR-0001](../06-decisions/ADR-0001-m4-sample-preview-asset-route.md) 使用展示层只读路由 `/assets/sample-previews/<sample_id>/<rgb|ndvi>`；该路由位于 `/api/v1` 之外，不修改冻结的 M3 业务 API；
- 任务提交表单、运行按钮、进度条和当前步骤；
- 失败时显示错误码、消息和重试/重新提交入口。

### M4-02 建议结果页面内容

- 分类掩膜叠加图与图例；
- 面积表（有效类别面积、占比、忽略面积）和柱状图；
- 报告正文与生成模式标识；
- 下载按钮：掩膜 PNG、面积 CSV、报告 Markdown、`task.json`；
- 显示推断参考/演示级精度限制。

### M4-03 联调要求

- 在 `127.0.0.1:8000` 启动完整服务；
- 验证 成功、失败、Mock 三条端到端路径；
- 验证连续多次刷新/提交不出现重复 Worker 或状态错乱；
- 编写用户操作说明和演示步骤。

## 4. 范围边界与禁止项

- 不新增未冻结端点；若 M4 需要新资源（如静态样例图片/结果历史列表），先记录 ADR 并升级契约版本；
- 不做完整知识图谱/RAG/100 条知识事实；`/knowledge/query` 继续返回 501；
- 支持任意影像上传、用户注册登录、多用户并发、生产级部署不在 M4 首版范围内；
- 不修改 `rf_v1` 的精度表述，不宣称达到生产级/正式统计精度；
- 不把 API Key 放在前端、Git、日志或报告中；
- 不在 M4 中重新训练模型或改动锁定测试集。

## 5. M4 完成检查（全部完成）

- [x] M4-01 页面可打开、样本可选、任务可提交并轮询；
- [x] M4-02 结果图、图例、面积表、图表、报告和下载可用；
- [x] M4-03 本地部署在一键启动下可稳定访问 `127.0.0.1:8000`；
- [x] 成功、失败、Mock 三条路径页面均能正确展示；
- [x] 所有页面显著显示推断参考和演示级精度限制；
- [x] 用户操作说明完成；
- [x] M4 评审与 M5 交接。

## 6. 已知限制与提醒

- `rf_v1` 固定测试集 mIoU 0.4226，仅流程验证基线；
- 当前 PowerShell 未配置 DeepSeek Key，演示前需确认 `.env` / 环境变量或直接使用 Mock 模式；
- 1024 样本和模型文件本地忽略，部署前需确认 `data/samples/pilot/source/` 与 `models/rf/v1_20261218/` 存在；
- 本阶段为本地单进程 MVP，无用户认证/多并发保障。

## 7. 相关文档

- [M3 评审记录](./M3_REVIEW_RECORD.md)
- [M3-03 验收报告](./M3_03_ACCEPTANCE_REPORT.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [API 接口规范](../04-interfaces/API_SPEC.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)
- [M2 基线报告](./M2_BASELINE_REPORT.md)
- [M4 评审记录](./M4_REVIEW_RECORD.md)
- [M5 交接清单](./M5_HANDOFF_CHECKLIST.md)