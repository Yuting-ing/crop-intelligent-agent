# M3-01：工具集 v0.1、Flask API、SQLite 和单进程 Worker 完成记录

| 项目 | 内容 |
|---|---|
| 任务 | 阶段三步骤 2（工具集 v0.1）+ M3-01（Flask API、SQLite 任务库、单进程 Worker） |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 冻结契约 | [m3-v1.0](../04-interfaces/contracts/m3_v1/README.md) |
| 工具集实现 | [src/services/tools.py](../../src/services/tools.py) |
| 任务库/Worker | [task_store.py](../../src/services/task_store.py)、[worker.py](../../src/services/worker.py) |
| Flask API | [src/services/api.py](../../src/services/api.py)、[app.py](../../app.py) |
| 服务说明 | [src/services/README.md](../../src/services/README.md) |
| API 契约说明 | [M3_API_TOOL_CONTRACT_V1.md](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md) |

> 本阶段只实现工具集 v0.1 和 M3-01 基础 API/任务库/Worker；DeepSeek/Mock 报告适配和剩余结果文件端点按阶段三后续步骤实现。

## 1. 完成内容

### 1.1 工具集 v0.1

按 `m3-v1.0` 工具契约实现：

- `load_sample`：校验样本注册表、NPZ 结构和元数据；
- `segment_crops`：加载 `rf_v1_20261218`，输出 8 位分类掩膜、`pixel_counts` 和模型/类别元数据；
- `calculate_area`：调用 M2-04 面积工具，写出 `area_result.json`、`area_table.csv`，并把 M2 错误映射到 M3 错误码；
- `generate_report`：M3-01 使用确定性模板报告 `generation_mode=template`，面积数字逐项来自 `area_result.json`，包含已知限制；
- `knowledge_query`：MVP 占位，抛出 `KG_NOT_ENABLED`（HTTP 501）。

### 1.2 SQLite 任务库

- 数据库：`outputs/runtime/tasks.db`；
- table `tasks` 保存：任务 ID、样本/模型、选项、请求快照、状态、进度、当前步骤、消息、错误、生成模式、结果快照、输出目录、创建/更新时间；
- 状态：`queued`、`running`、`succeeded`、`failed`；当前步骤与冻结 DAG 对齐；
- 单进程下每次操作独立连接，启用 WAL 和 busy timeout。

### 1.3 单进程 Worker

- 守护线程 + `queue.Queue`，最大并发 1；
- 固定 DAG：`validate_input → load_sample → segment_crops → calculate_area → generate_report → completed`；
- 步骤进度名义值：10 / 30 / 55 / 75 / 90 / 100；
- 每步写入 `task.log.jsonl`，成功写出 `task.json` 快照；
- 单工具失败时进入 `failed`，保留错误码、失败步骤、最后进度和已完成文件；
- Worker 重启时，已排队任务重新入队；遗留 `running` 任务标记 `INTERNAL_ERROR`；
- 任务级不自动重试；LLM 瞬态重试/降级属于后续 M3-02 报告适配步骤。

### 1.4 Flask API（M3-01）

启动入口：`python -X utf8 app.py`，默认 `127.0.0.1:8000`。

已实现冻结端点：

| 方法 | 路径 | 验证结果 |
|---|---|---|
| GET | `/api/v1/health` | 返回模型就绪、Mock 状态，符合 `health_response.schema.json` |
| GET | `/api/v1/samples` | 返回固定 1024×1024 演示样本，符合 `samples_response.schema.json` |
| POST | `/api/v1/tasks` | 使用冻结 `task_create_request.schema.json` 校验，创建任务返回 202 queued |
| GET | `/api/v1/tasks/{task_id}` | 返回完整状态、进度、当前步骤、错误和 links，符合 `task_status_response.schema.json` |

统一错误响应格式：`{"error":{"code","message","details?},"request_id"}`；请求 ID 按 `req_<YYYYMMDD>_<4hex>` 生成。

尚未在 M3-01 暴露的冻结端点：`/segmentation`、`/area`、`/report`、`/files`、`/knowledge/query`，留待阶段三后续步骤（M3-02 / 步骤 4）实现。

## 2. 验证结果

### 2.1 单元/集成测试

执行：

```powershell
python -X utf8 -m unittest discover -s tests -v
```

结果：**38 项全部通过**。其中 M3-01 新增 5 项：

- 工具集端到端：合成 16×16 样本 + 小型随机森林 fixture 走通 `load_sample → segment_crops → calculate_area → generate_report → knowledge_query(501)`；
- 缺失样本和缺失模型错误码；
- API 端点、请求 Schema 校验、统一错误响应和任务状态 Schema 校验；
- Worker 走完固定 DAG，产出 6 个任务文件并写日志；
- Worker 在非法样本失败时保留 `IMAGE_FORMAT_UNSUPPORTED`、失败步骤和 `task_failed` 日志。

M3-01 测试使用临时 SQLite、小型合成样本和小型模型，不依赖本地 157MB 模型，可在普通单元测试环境中运行。

### 2.2 真实 1024 演示样本端到端冒烟

使用真实本地 1024×1024 样本和 `models/rf/v1_20261218/` 模型，通过 Flask test client 提交任务：

- `GET /api/v1/health`：200，`status=ok`、`model_ready=true`；
- `GET /api/v1/samples`：返回 `shihezi_20260711_t45tvk_1024`，1024×1024；
- `POST /api/v1/tasks`：202，任务创建并入队；
- Worker 按固定 DAG 执行成功，`GET /api/v1/tasks/{task_id}` 返回 `succeeded`、`progress=100`、`current_step=completed`；
- 输出目录生成：`segmentation_mask.png`、`area_result.json`、`area_table.csv`、`report.md`、`task.json`、`task.log.jsonl`；
- 预测像元：其他/背景 728,103、棉花 149,147、玉米 171,304、忽略 22；
- 面积：有效面积 104.8554 km²，其他/背景 72.8103 km²（69.4388%）、棉花 14.9147 km²（14.2241%）、玉米 17.1304 km²（16.3372%）；
- 模板报告中的面积数字与 `area_result.json` 一致。

## 3. 当前边界与待办

1. **LLM/Mock 适配未接入**：M3-01 `generate_report` 固定返回 `template`；DeepSeek/Mock、Function Calling、缺参追问和报告重试在 M3-02 接入。
2. **结果文件端点未暴露**：M3-01 只实现 `/health`、`/samples`、`/tasks` 和状态轮询；`/segmentation`、`/area`、`/report`、`/files`、`/knowledge/query` 在后续步骤实现。
3. **模型精度不变**：`rf_v1` 仍为流程演示基线，固定测试集 mIoU 0.4226，不能作为正式作物分类精度或农业面积统计。
4. **本地模型/数据依赖**：1024 样本和模型文件被 `.gitignore` 忽略；新环境需按 M2-01/M2-03 恢复或重训后再启动任务。
5. **单进程限制**：当前 Worker 单线程、最大并发 1，不使用 Celery/Redis，符合本地 MVP 约束。

## 4. 运行与复现

```powershell
python -X utf8 app.py
```

浏览器/客户端访问 `http://127.0.0.1:8000/api/v1/health` 和 `/api/v1/samples`，使用结构化请求提交 `POST /api/v1/tasks`，再轮询 `GET /api/v1/tasks/{task_id}`。

## 5. 相关文档

- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [M3 交接清单](./M3_HANDOFF_CHECKLIST.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [M2 基线报告](./M2_BASELINE_REPORT.md)
- [M3-01 工具/API/Worker 测试](../../tests/test_m3_01_tools_api_worker.py)