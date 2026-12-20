# M3 服务与工具集（M3-01）

本目录实现阶段三步骤 2 的工具集 v0.1 和 M3-01 的 Flask API、SQLite 任务库、单进程 Worker。

## 模块

| 文件 | 作用 |
|---|---|
| `contracts.py` | 读取冻结的 `m3-v1.0` JSON 契约/JSON Schema，提供请求校验和错误码状态映射 |
| `errors.py` | 统一 `ToolError`，保存错误码、HTTP 状态和 details |
| `time_utils.py` | 任务 ID、请求 ID 和 UTC/北京时间辅助函数 |
| `tools.py` | 工具集 v0.1：`load_sample`、`segment_crops`、`calculate_area`、`generate_report`（模板）、`knowledge_query`（501 占位） |
| `task_store.py` | SQLite 任务状态、进度、错误和结果引用存储 |
| `worker.py` | 单进程后台 Worker，按固定 DAG 执行任务并写 `task.log.jsonl`、`task.json` |
| `api.py` | Flask 应用工厂和 M3-01 API 端点 |
| `../../app.py` | 本地启动入口，监听 `127.0.0.1:8000` |

## M3-01 已实现端点

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/health` | 服务、模型就绪和 Mock 状态 |
| GET | `/api/v1/samples` | 返回 1 个固定 1024×1024 演示样本 |
| POST | `/api/v1/tasks` | 校验请求、创建 SQLite 任务并入队 Worker |
| GET | `/api/v1/tasks/{task_id}` | 查询状态、进度、当前步骤和错误 |

剩余冻结端点（`/segmentation`、`/area`、`/report`、`/files`、`/knowledge/query`）和 DeepSeek/Mock 适配按阶段三后续步骤实现。

## 固定 DAG

```text
validate_input -> load_sample -> segment_crops -> calculate_area -> generate_report -> completed
```

- 单进程 Worker，最大并发 1；
- 每个步骤更新 SQLite 的 `progress/current_step/message/updated_at`；
- 失败时保留已完成输出，写入统一 `error` 和 `task.log.jsonl`；
- `generate_report` 在 M3-01 使用确定性模板（`generation_mode=template`），后续步骤接入 DeepSeek/Mock。

## 运行

在仓库根目录启动：

```powershell
python -X utf8 app.py
```

默认地址：`http://127.0.0.1:8000`，数据库：`outputs/runtime/tasks.db`，任务结果：`outputs/runs/<task_id>/`。

> 运行任务需要本地已经存在 1024 演示样本（`data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024.npz`）和 `models/rf/v1_20261218/` 模型文件；二者均被 `.gitignore` 忽略。

## 测试

```powershell
python -X utf8 -m unittest tests.test_m3_01_tools_api_worker -v
python -X utf8 -m unittest discover -s tests -v
```

测试使用临时 SQLite、小型合成样本和小型随机森林 fixture，不依赖本地 157MB 模型和真实数据。

## 依赖说明

M3 服务使用 Flask、jsonschema、NumPy、Pillow、scikit-learn、joblib；`jsonschema` 用于按冻结的 `m3-v1.0` JSON Schema 校验 API 请求。