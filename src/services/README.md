# M3 服务与工具集（M3-01 + M3-02）

本目录实现阶段三的工具集 v0.1、Flask API、SQLite 任务库、单进程 Worker 和 DeepSeek/Mock 报告适配。

## 模块

| 文件 | 作用 |
|---|---|
| `contracts.py` | 读取冻结 `m3-v1.0` JSON 契约/Schema，提供请求校验、错误码状态和文件下载白名单 |
| `errors.py` | 统一 `ToolError`，保存错误码、HTTP 状态和 details |
| `time_utils.py` | 任务 ID、请求 ID 和 UTC/北京时间辅助函数 |
| `tools.py` | 工具集：`load_sample`、`segment_crops`、`calculate_area`、`generate_report`（template/mock/llm）、`knowledge_query`（501） |
| `task_store.py` | SQLite 任务状态、进度、错误和结果快照存储 |
| `worker.py` | 单进程 Worker、固定 DAG、`task.log.jsonl`、`task.json`、失败保留 |
| `api.py` | 全部冻结 API 端点（M3-01 + M3-02） |
| `../llm/adapter.py` | DeepSeek/Mock 适配器、自然语言规划、缺参追问、重试/降级和报告一致性 |
| `../../app.py` | 本地启动入口，监听 `127.0.0.1:8000` |

## 冻结端点（9 个）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/health` | 服务、模型就绪、Mock 和 LLM 配置状态 |
| GET | `/api/v1/samples` | 返回 1 个固定 1024×1024 演示样本 |
| POST | `/api/v1/tasks` | 校验请求、创建任务并入队 |
| GET | `/api/v1/tasks/{task_id}` | 查询状态、进度、当前步骤和错误 |
| GET | `/api/v1/tasks/{task_id}/segmentation` | 分割元数据、像元计数和掩膜 URL |
| GET | `/api/v1/tasks/{task_id}/area` | 面积结果和 CSV URL |
| GET | `/api/v1/tasks/{task_id}/report` | Markdown 报告、生成模式和下载 URL |
| GET | `/api/v1/tasks/{task_id}/files/{filename}` | 白名单文件下载，`?download=1` 强制附件 |
| POST | `/api/v1/knowledge/query` | MVP 固定返回 `501 KG_NOT_ENABLED` |

## 前端展示路由（M4-01 / M4-02）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 托管 `templates/index.html`：样本选择、RGB/NDVI 预览、任务提交与轮询、分类结果、面积统计、报告和文件下载 |
| GET | `/assets/sample-previews/<sample_id>/<rgb\|ndvi>` | 按样本注册表白名单只读返回本地 RGB/NDVI PNG；位于 `/api/v1` 之外，见 ADR-0001 |

> 以上为展示层静态资源路由，不改变冻结的 `/api/v1` 业务 API 契约。

## 固定 DAG

```text
validate_input -> load_sample -> segment_crops -> calculate_area -> generate_report -> completed
```

- 单进程 Worker，最大并发 1；
- 失败时保留已完成输出，写入统一 error 和 `task.log.jsonl`；
- 报告生成：`use_llm_report=false` → `template`；`llm_mode=mock` 或 LLM 不可用/输出不合格 → `mock`；LLM 有效输出 → `llm`；
- 报告面积表由 `area_result.json` 确定性生成，并逐行校验一致性；
- 缺少区域/日期/样本时由 LLM 适配器返回追问，不新建聊天端点。

## 运行

```powershell
python -X utf8 app.py
```

默认地址：`http://127.0.0.1:8000`；SQLite：`outputs/runtime/tasks.db`；任务结果：`outputs/runs/<task_id>/`。

运行真实任务需要本地存在 1024 演示样本和 `models/rf/v1_20261218/` 模型（均被 `.gitignore` 忽略）。DeepSeek 密钥从环境变量或 `.env` 读取；未配置时报告自动使用 Mock。

## 测试

```powershell
python -X utf8 -m unittest tests.test_m3_01_tools_api_worker -v
python -X utf8 -m unittest tests.test_m3_02_llm_adapter -v
python -X utf8 -m unittest tests.test_m3_02_api_results -v
python -X utf8 -m unittest discover -s tests -v
```

测试使用临时 SQLite、小型合成样本、小型随机森林和 fake LLM client，不需要网络或 157MB 本地模型。`jsonschema` 用于冻结契约校验，`requests` 用于 DeepSeek HTTP 调用。