# 阶段三评审与 M4 交接记录（M3 API 流程）

| 项目 | 内容 |
|---|---|
| 阶段 | 阶段三：工具集、调度程序与后端接口（MVP 精简版） |
| 评审日期 | 2026-12-20 |
| 评审人 | @Yuting-ing |
| 状态 | ✅ M3 API 端到端流程验收通过，可进入 M4 |
| 适用范围 | 简易网页版 MVP |
| M3 冻结契约 | [m3-v1.0](../04-interfaces/contracts/m3_v1/README.md) |
| M3-03 验收报告 | [M3-03 验收报告](./M3_03_ACCEPTANCE_REPORT.md) |
| M4 交接清单 | [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md) |
| 阶段三执行方案 | [STAGE3_EXECUTION_PLAN.md](../00-collaboration/STAGE3_EXECUTION_PLAN.md) |

> 评审结论：M3 的契约、工具集、SQLite 任务库、单进程 Worker、全部 9 个冻结 API 端点、DeepSeek/Mock 适配、缺参追问、报告一致性、20 条智能体测试指令和成功/失败/Mock 端到端验收均已完成。M3 通过“API 与调度流程验收”；M2 已记录的模型精度限制继续有效，M4 网页端仍需明确展示演示级精度、推断参考标注和不可作为正式农业统计的限制。

## 1. M3 交付物检查

| 任务/步骤 | 交付物 | 状态 | 证据 |
|---|---|---|---|
| 步骤 1：冻结 M3 API 与工具契约 | 9 个端点、10 个 JSON Schema、5 个工具契约、2 个 LLM 适配器函数、14 个错误码、状态机与固定 DAG | ✅ 已完成 | [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)、`docs/04-interfaces/contracts/m3_v1/` |
| 步骤 2：工具集 v0.1 | `load_sample`、`segment_crops`、`calculate_area`、`generate_report`、`knowledge_query` | ✅ 已完成 | [M3-01 记录](./M3_01_TOOLSET_API_WORKER_RECORD.md)、`src/services/tools.py` |
| 步骤 3 / M3-01：SQLite + Worker + 基础 API | `outputs/runtime/tasks.db`、单进程 Worker、固定 DAG、任务日志、`/health`、`/samples`、`/tasks`、状态轮询 | ✅ 已完成 | [M3-01 记录](./M3_01_TOOLSET_API_WORKER_RECORD.md)、`src/services/task_store.py`、`worker.py`、`api.py` |
| 步骤 4 / M3-02：结果、文件端点及错误处理 | `/segmentation`、`/area`、`/report`、`/files/{filename}`、`/knowledge/query`（501） | ✅ 已完成 | [M3-02 记录](./M3_02_RESULTS_LLM_ADAPTER_RECORD.md)、`src/services/api.py` |
| 步骤 5 / M3-02：DeepSeek/Mock 适配与报告 | `src/llm/`、JSON/Function Calling 客户端、参数追问、重试/降级、报告一致性 | ✅ 已完成 | [M3-02 记录](./M3_02_RESULTS_LLM_ADAPTER_RECORD.md)、`src/llm/README.md` |
| 步骤 6 / M3-03：20 条指令和端到端验收 | 20 条智能体测试指令、成功/失败/Mock 路径、错误码/重试验证 | ✅ 已完成 | [M3-03 验收报告](./M3_03_ACCEPTANCE_REPORT.md)、`experiments/20261220-m3-03-agent-test-suite/`、`tests/test_m3_03_acceptance.py` |
| M3 评审与 M4 交接 | 本评审记录、M4 前端交接清单 | ✅ 已完成 | 本文档、[M4 交接清单](./M4_HANDOFF_CHECKLIST.md) |

## 2. 阶段三验收标准核对

| 原阶段三验收标准 | MVP 调整/验证方式 | 结果 |
|---|---|---|
| 用户用自然语言提交“分区/影像分割并统计面积”后自动完成主要流程 | `plan_task` 将自然语言转换为结构化 `POST /api/v1/tasks`；ready 指令在 API/Worker 中端到端执行 | ✅ 通过（10 条 ready 指令全部成功执行）；DeepSeek 实网验证 15/15 Tool Calls/JSON，当前环境未配置 Key |
| 缺少区域、日期或影像时追问而不是错误执行 | 10 条缺参/不匹配/不支持指令均返回 `needs_clarification`，不提交任务 | ✅ 通过（20/20 指令集；10 条正确追问/拒识） |
| 面积只能从计算工具返回，禁止大模型生成 | 面积 JSON/CSV 由 M2-04 工具生成；报告面积表程序生成并逐行校验，LLM 摘要禁止数字 | ✅ 通过（`report_consistency` 校验通过） |
| 单个工具失败时任务进入失败状态并保留错误信息 | 损坏样本触发 `IMAGE_FORMAT_UNSUPPORTED`；任务 `failed`、失败步骤/进度/错误和 `task.log.jsonl` 保留 | ✅ 通过（验收测试覆盖） |
| 工具集 v0.1、大模型适配模块、调度程序 v0.1、后端 API 服务、端到端 API 演示 | 全部实现；9 个冻结端点接入 Flask API；单进程 Worker + SQLite | ✅ 通过 |
| 知识图谱查询服务 | MVP 仅保留接口，固定返回 `501 KG_NOT_ENABLED` | ✅ 按范围通过（完整知识图谱后移） |
| 至少 20 条智能体测试指令集 | 20 条固定指令，覆盖正常/模板/Mock/缺参/日期不匹配/不支持作物 | ✅ 通过（20/20） |
| 失败与 Mock 降级验证 | 瞬态错误重试 1 次；持续失败降级 Mock；任务仍成功并标注 `generation_mode=mock` | ✅ 通过（API/Worker 级测试） |

## 3. 关键验证摘要

- 20 条指令执行结果：**20/20 通过**（10 ready、10 正确追问/拒识）；
- 10 条 ready 指令端到端提交 API/Worker：**10/10 succeeded**；
- 报告生成模式：离线 Mock 适配器下 `template=2`、`mock=8`；LLM 重试成功路径为 `llm`，持续失败自动降级 `mock`；
- 全仓库测试：**51 项全部通过**；
- 真实 1024×1024 样本 + `rf_v1_20261218` API 冒烟在 M3-02 已完成：结果/文件端点 200、掩膜下载 `image/png`、知识图谱接口 501；
- 错误码与响应 Schema 已由契约测试和验收测试共同校验。

## 4. 遗留问题与风险

| 编号 | 问题/风险 | 影响 | 当前处理 | 负责人 |
|---|---|---|---|---|
| M3-R1 | `rf_v1` 精度未达标（测试 mIoU 0.4226） | 不能宣称真实作物分类精度或正式面积统计 | M4 页面、报告和演示固定展示限制说明；保留演示级精度标识 | @Yuting-ing |
| M3-R2 | 当前环境未配置 DeepSeek Key | 真实 LLM 路径本轮未实网复测 | 使用 Mock 作为离线兜底；配置 Key 后走同一适配器；需在演示前确认余额和网络 | @Yuting-ing |
| M3-R3 | 1024 样本与模型本地忽略 | 新环境缺模型/样本会导致任务失败 | `/health` 显示 `model_ready`；缺资源返回 `MODEL_NOT_FOUND`/`SAMPLE_NOT_FOUND`；按 M2 脚本恢复 | @Yuting-ing |
| M3-R4 | 单进程 Worker/本地 SQLite | 不支持多用户或并发扩展 | MVP 仅本地单机使用；后续按需求升级 | @Yuting-ing |
| M3-R5 | 完整知识图谱未建设 | 原阶段三知识图谱服务不适用 | 接口固定 501；不纳入 M4 首版 | @Yuting-ing |

## 5. M3 评审决定

1. **M3 API 端到端流程验收通过**：`M3-01`、`M3-02`、`M3-03` 全部完成，冻结的 9 个端点和工具/LLM 契约均已落地；
2. **进入 M4 网页端与系统集成**：M4 只消费冻结 API，不新增未版本化端点；页面必须展示推断参考标注、单时相、单人自标自核、演示级精度限制；
3. **保留模型精度风险**：M4/M5 不把 `rf_v1` 包装成达到精度目标的模型；如需正式精度，按 M2 报告中的改进计划扩充标签/特征/模型并重评；
4. **演示兜底必须可用**：未配置 DeepSeek Key 或无网络时，报告必须能使用 Mock；前端不能直接调用 DeepSeek 或暴露 API Key；
5. **M4 交接内容**见 [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md)。

## 6. 相关文档

- [M3-03 验收报告](./M3_03_ACCEPTANCE_REPORT.md)
- [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [M3-01 记录](./M3_01_TOOLSET_API_WORKER_RECORD.md)
- [M3-02 记录](./M3_02_RESULTS_LLM_ADAPTER_RECORD.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [M2 基线报告](./M2_BASELINE_REPORT.md)