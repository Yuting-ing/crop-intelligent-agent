# M3 API 与工具冻结契约（m3-v1.0）

本目录保存阶段三（M3）冻结的机器可读接口和工具契约，供 M3 实现、测试和 M4 前端对接使用。

| 项目 | 内容 |
|---|---|
| 契约版本 | `m3-v1.0` |
| 状态 | **已冻结（2026-12-20）** |
| 适用范围 | 阶段三工具集、调度程序、SQLite 任务库和 Flask API |
| 人类可读说明 | [M3_API_TOOL_CONTRACT_V1.md](../../M3_API_TOOL_CONTRACT_V1.md) |
| 上游基线 | [API 规范](../../API_SPEC.md)、[总体架构](../../../03-architecture/OVERALL_ARCHITECTURE.md) |
| 默认模型 | `rf_v1_20261218` |
| 默认样本 | `shihezi_20260711_t45tvk_1024`（1024×1024，EPSG:32645，10m） |

## 文件

| 文件 | 内容 |
|---|---|
| `api_contract.json` | 9 个冻结端点、请求/响应 schema 引用、错误码清单、ID/URL 格式 |
| `tool_contracts.json` | `load_sample`、`segment_crops`、`calculate_area`、`generate_report`、`knowledge_query` 的输入输出 schema、错误码、M2 错误映射和 LLM 适配器契约 |
| `task_state_machine.json` | 任务状态、合法迁移、固定 DAG、进度建议、失败行为和存储路径 |
| `error_codes.json` | 14 个统一错误码、HTTP 状态码和可重试属性 |
| `schemas/*.schema.json` | 10 个 JSON Schema（Draft-07）：health、samples、任务创建、任务状态、分割、面积、报告、错误、知识查询 |

## 关键冻结原则

1. **不新增端点**：M3 端点集合固定为 9 个，不允许以“实现方便”为由新增未冻结接口。
2. **默认值和实际资产冻结**：默认模型为 `rf_v1_20261218`；默认样本为 1024×1024 的 `shihezi_20260711_t45tvk_1024`。
3. **自然语言不新增聊天端点**：`plan_task` / `clarify_missing` 由 LLM 适配层在内部把自然语言转为 `POST /api/v1/tasks` 的结构化请求。
4. **知识图谱仅占位**：`POST /api/v1/knowledge/query` 固定返回 `501 KG_NOT_ENABLED`；完整知识图谱与检索增强不在 M3。
5. **面积数字来源唯一**：所有报告面积必须来自 `area_result.json` / M2-04 面积工具，禁止 LLM 自行计算或编造。
6. **任务 DAG 固定**：`validate_input → load_sample → segment_crops → calculate_area → generate_report`；单进程 Worker，最大并发 1。
7. **变更需升级版本**：M3 实施中若必须修改端点、字段或错误码，先登记 ADR 并升级契约版本（如 `m3-v1.1`），不得静默修改本目录。

## 契约校验

在仓库根目录执行：

```powershell
python -X utf8 -m unittest tests.test_m3_contracts -v
```

测试会校验所有 JSON 文件、JSON Schema 语法、示例请求/响应、端点清单、错误码引用、状态迁移和固定 DAG 一致性。