# M3-02：结果/文件端点、DeepSeek/Mock 适配、参数追问与报告一致性

| 项目 | 内容 |
|---|---|
| 任务 | M3-02 接入分类、面积、报告和 DeepSeek/Mock 适配（含结果/文件端点、参数追问、报告一致性） |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 冻结契约 | [m3-v1.0](../04-interfaces/contracts/m3_v1/README.md) |
| API 实现 | [src/services/api.py](../../src/services/api.py) |
| LLM 适配 | [src/llm/adapter.py](../../src/llm/adapter.py)、[src/llm/client.py](../../src/llm/client.py) |
| 报告一致性 | [src/llm/reporting.py](../../src/llm/reporting.py) |
| 服务说明 | [src/services/README.md](../../src/services/README.md) |
| LLM 说明 | [src/llm/README.md](../../src/llm/README.md) |
| 测试 | [test_m3_02_llm_adapter.py](../../tests/test_m3_02_llm_adapter.py)、[test_m3_02_api_results.py](../../tests/test_m3_02_api_results.py) |

> 本阶段所有 LLM 能力均有确定性 Mock 兜底；报告中的面积表由程序从 `area_result.json` 生成，不依赖大模型心算。模型精度限制保持不变：`rf_v1` 仍是流程演示基线，不是正式农业统计模型。

## 1. 完成内容

### 1.1 结果与文件端点

在 M3-01 基础 API 上补齐冻结契约中的剩余端点：

| 方法 | 路径 | 实现 |
|---|---|---|
| GET | `/api/v1/tasks/{task_id}/segmentation` | 返回掩膜格式、尺寸、CRS、像素大小、类别、`pixel_counts` 和掩膜下载 URL |
| GET | `/api/v1/tasks/{task_id}/area` | 返回 API_SPEC 面积字段、各类别面积/占比、`csv_url` 和 `generated_at` |
| GET | `/api/v1/tasks/{task_id}/report` | 返回 Markdown 正文、`generation_mode` 和下载 URL |
| GET | `/api/v1/tasks/{task_id}/files/{filename}` | 白名单文件下载；`?download=1` 强制附件；拒绝非法文件名和路径穿越 |
| POST | `/api/v1/knowledge/query` | 校验请求后固定返回 `501 KG_NOT_ENABLED` |

行为约定：

- 任务不存在 → `404 TASK_NOT_FOUND`；
- 任务尚未成功 → 结果/文件端点返回 `409 TASK_NOT_READY`；
- 白名单外文件名或路径穿越 → `400 INVALID_REQUEST`；
- 成功任务的白名单文件缺失 → `404 FILE_NOT_FOUND`；
- `/files` 允许文件：`segmentation_mask.png`、`area_table.csv`、`area_result.json`、`report.md`、`task.json`；
- 内容类型按冻结契约返回（`image/png`、`text/csv; charset=utf-8`、`application/json; charset=utf-8`、`text/markdown; charset=utf-8`）。

### 1.2 DeepSeek / Mock 适配层

新增 `src/llm/`：

- `config.py`：读取环境变量，缺失时读取仓库根目录 `.env`；不在日志/响应中输出密钥；
- `client.py`：DeepSeek OpenAI-compatible `/chat/completions` 客户端，支持 JSON 模式和 Function Calling 工具调用解析；
- `mock.py`：确定性规划、缺参追问、模板报告和 Mock 报告；
- `adapter.py`：`LLMAdapter`，提供 `plan_task`、`generate_report_bundle`、`report_consistency`；
- `reporting.py`：面积表确定性格式化和逐行数字一致性校验。

超时/429/5xx、非法 JSON、Schema 不合格时的策略：

1. 网络瞬态错误最多重试 1 次；
2. JSON/Schema/语义不合格允许 1 次修复重试；
3. 单次操作最多 3 次 LLM 调用；
4. 仍不可用或不合格时自动降级 Mock，任务继续成功并记录 `generation_mode=mock`；
5. 未配置 `LLM_API_KEY` 时直接走 Mock，不发起网络请求。

### 1.3 参数校验与缺参追问

`LLMAdapter.plan_task()` 把自然语言指令转为冻结的结构化 `POST /api/v1/tasks` 请求，不新增聊天端点：

- 区域和日期齐全、与固定演示样本匹配 → 返回 `ready` 和合法 `task_request`；
- 缺少区域/日期 → 返回 `needs_clarification` 和 `missing_fields`，不提交任务；
- 当前样本只支持 `2026-07-11`，日期不匹配 → 追问；
- 请求小麦等首版不支持作物 → 返回缺参/不支持说明；
- 用户包含“mock/离线/模板”等词时相应设置 `llm_mode`/`use_llm_report`。

### 1.4 报告一致性

- LLM 只生成定性 `summary` 和 `key_points`，要求不得包含阿拉伯数字；
- 面积统计表固定由程序根据 `area_result.json` 生成；
- `report_consistency()` 解析报告中的面积表，逐行比较像元数、面积和占比；
- 若一致性校验失败，自动改用模板/Mock 报告并重新校验；仍失败则抛出 `REPORT_GENERATION_FAILED`；
- 生成模式：模板 `template`、Mock `mock`、LLM `llm`，均记录在 `task.json` 和 `/report` 响应中。

## 2. 验证结果

### 2.1 单元/集成测试

新增：

- `tests/test_m3_02_llm_adapter.py`：6 项（客户端 JSON/工具解析、错误分类、确定性规划/追问、LLM 规划与降级、报告模式与重试、一致性检测、Toolset 集成）；
- `tests/test_m3_02_api_results.py`：3 项（结果/文件/501 端点、LLM 失败降级 Mock、非成功任务 409）。

全仓库测试：**47 项全部通过**。

### 2.2 真实 1024 样本端到端冒烟

使用真实 `shihezi_20260711_t45tvk_1024` 样本和 `rf_v1_20261218` 模型，通过 `LLM_ADAPTER=LLMAdapter(mode="mock")` 验证：

- `POST /api/v1/tasks` → 202 入队；
- Worker 走完固定 DAG → `succeeded`；
- `GET /segmentation` → 200，响应通过 `segmentation_response.schema.json`；
- `GET /area` → 200，响应通过 `area_response.schema.json`；
- `GET /report` → 200，`generation_mode=mock`，正文与面积表一致；
- `GET /files/segmentation_mask.png` → 200，`image/png`，PNG 文件头正确；
- `POST /knowledge/query` → 501 `KG_NOT_ENABLED`；
- 任务输出目录生成 6 个文件：`segmentation_mask.png`、`area_result.json`、`area_table.csv`、`report.md`、`task.json`、`task.log.jsonl`。

### 2.3 DeepSeek 实网说明

当前 PowerShell 环境未配置 `LLM_API_KEY`，因此本轮测试使用 fake LLM client 验证协议/重试/降级逻辑；不会打印或提交任何密钥。真实 DeepSeek `deepseek-flash` 的 Tool Calls 15/15、JSON 15/15 和延迟/成本已在 `experiments/20261217-llm-api-validation/` 完成；配置 Key 后同一适配器走真实 DeepSeek 路径。

## 3. 当前范围与 M3-03 待办

M3-02 已完成全部 9 个冻结端点和 LLM/Mock 适配。下一步 M3-03：

- 准备至少 20 条智能体测试指令集（正常、缺参、不支持作物、工具失败、Mock 降级、知识图谱 501）；
- 对成功、失败、Mock 三条完整 API 路径做验收测试；
- 验证错误码、重试次数、任务失败状态和日志保留；
- 完成 M3 评审与 M4 前端交接。

## 4. 相关文档

- [M3-01 工具集/API/Worker 记录](./M3_01_TOOLSET_API_WORKER_RECORD.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [LLM 适配器说明](../../src/llm/README.md)
- [服务模块说明](../../src/services/README.md)
- [M2 基线报告](./M2_BASELINE_REPORT.md)