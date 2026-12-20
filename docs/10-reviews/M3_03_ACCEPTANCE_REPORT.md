# M3-03：20 条智能体测试指令与端到端验收报告

| 项目 | 内容 |
|---|---|
| 任务 | M3-03 API 端到端测试、错误码/重试验证与 20 条智能体测试指令集 |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 冻结契约 | [m3-v1.0](../04-interfaces/contracts/m3_v1/README.md) |
| 指令集 | [instructions.json](../../experiments/20261220-m3-03-agent-test-suite/instructions.json) |
| 执行结果 | [results.json](../../experiments/20261220-m3-03-agent-test-suite/results.json) |
| 执行脚本 | [run_agent_test_suite.py](../../experiments/20261220-m3-03-agent-test-suite/run_agent_test_suite.py) |
| 验收测试 | [test_m3_03_acceptance.py](../../tests/test_m3_03_acceptance.py) |
| M3 评审 | [M3 评审记录](./M3_REVIEW_RECORD.md) |
| M4 交接 | [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md) |

> 说明：本报告中的 20 条指令使用冻结的 `LLMAdapter` 和离线 Mock 模式完成验收；DeepSeek 真实接口的 Tool Calls 15/15、JSON 15/15 验证记录在 `experiments/20261217-llm-api-validation/`。当前测试环境未配置 `LLM_API_KEY`，所以未在本轮发起实网计费请求。

## 1. 20 条智能体测试指令集

文件：[instructions.json](../../experiments/20261220-m3-03-agent-test-suite/instructions.json)

| ID | 类别 | 指令（摘要） | 期望结果 |
|---|---|---|---|
| M3-INS-001 | normal | 请分析石河子 2026-07-11 的棉花和玉米种植面积 | ready |
| M3-INS-002 | normal | 请统计玛纳斯 2026-07-11 影像中的作物面积 | ready |
| M3-INS-003 | normal | 分析石河子地区 2026年7月11日 的棉花和玉米面积 | ready |
| M3-INS-004 | normal | 石河子—玛纳斯 2026/07/11 作物分类与面积统计 | ready |
| M3-INS-005 | normal | 分析石河子 2026-07-11 影像 S2B_45TVK_20260711_0_L2A 的作物面积 | ready |
| M3-INS-006 | normal | 请对玛纳斯 2026.07.11 的棉花、玉米进行分类和面积统计 | ready |
| M3-INS-007 | template | 分析石河子 2026-07-11 的作物面积，用模板生成报告 | ready，template |
| M3-INS-008 | template | 分析石河子 2026-07-11 的作物面积，template 报告 | ready，template |
| M3-INS-009 | mock | 分析石河子 2026-07-11 的作物面积，使用 mock 模式 | ready，mock |
| M3-INS-010 | mock | 玛纳斯 2026-07-11 棉花玉米面积，离线运行 | ready，mock |
| M3-INS-011 | missing_region | 帮我分析 2026-07-11 的作物面积 | needs_clarification，缺 region |
| M3-INS-012 | missing_region | 分析 2026年7月11日 棉花玉米面积 | needs_clarification，缺 region |
| M3-INS-013 | missing_date | 分析石河子的农作物面积 | needs_clarification，缺 date |
| M3-INS-014 | missing_date | 玛纳斯棉花玉米面积统计 | needs_clarification，缺 date |
| M3-INS-015 | missing_region_date | 帮我分析一下农作物面积 | needs_clarification，缺 region/date |
| M3-INS-016 | missing_region_date | 统计一下棉花和玉米面积 | needs_clarification，缺 region/date |
| M3-INS-017 | date_mismatch | 分析石河子 2026-07-12 的作物面积 | needs_clarification，缺 date |
| M3-INS-018 | unsupported_region | 分析阿克苏 2026-07-11 的作物面积 | needs_clarification，缺 region |
| M3-INS-019 | unsupported_crop | 分析石河子 2026-07-11 的小麦面积 | needs_clarification，缺 crops |
| M3-INS-020 | unsupported_crop | 统计玛纳斯 2026-07-11 的水稻面积 | needs_clarification，缺 crops |

类别汇总：正常 6 + 模板 2 + Mock 2 + 缺参/不匹配/不支持拒识 10 = **20 条**。

执行结果：

```powershell
python -X utf8 experiments/20261220-m3-03-agent-test-suite/run_agent_test_suite.py --mode mock
```

结果：**20/20 通过**（10 条 ready、10 条正确追问/拒识）。

## 2. 成功/失败/Mock 端到端验收

### 2.1 成功路径

`tests/test_m3_03_acceptance.py` 将 10 条 ready 指令生成的 `task_request` 实际提交到 Flask API：

- 10 条 ready 指令全部通过 `POST /api/v1/tasks` → Worker 固定 DAG → `succeeded`；
- 每条成功任务均可读取 `/segmentation`、`/area`、`/report`；
- 离线 Mock 模式下报告生成模式统计：`template=2`、`mock=8`；
- 每条报告均通过 `report_consistency()` 一致性检查；
- 首条成功任务验证了 `segmentation_mask.png`、`area_table.csv?download=1` 下载；
- 验证了 `POST /api/v1/knowledge/query` 返回 501。

### 2.2 失败路径与错误码

验收测试验证了以下确定性失败路径：

| 场景 | HTTP/任务状态 | 错误码 |
|---|---|---:|
| 请求缺少 `sample_id` | 400 | `INVALID_REQUEST` |
| 样本不存在 | 404 | `SAMPLE_NOT_FOUND` |
| 模型不存在 | 404 | `MODEL_NOT_FOUND` |
| 查询不存在的任务 | 404 | `TASK_NOT_FOUND` |
| 对 queued 任务读取结果 | 409 | `TASK_NOT_READY` |
| 非白名单文件名 | 400 | `INVALID_REQUEST` |
| 成功任务文件缺失 | 404 | `FILE_NOT_FOUND` |
| 知识图谱请求 | 501 | `KG_NOT_ENABLED` |
| 损坏样本经 Worker 执行 | 任务 `failed` | `IMAGE_FORMAT_UNSUPPORTED`（失败步骤 `load_sample`，日志保留 `task_failed`） |

所有 API 错误响应都带有统一 `error` 结构和 `request_id`，并通过 `error_response.schema.json` 校验。

### 2.3 Mock 降级与重试验证

通过注入 fake LLM client 在 Worker/API 层验证：

- 第 1 次调用抛出瞬态错误、第 2 次返回合法摘要 → 报告 `generation_mode=llm`，调用次数为 **2**；
- 持续瞬态错误 → 重试 1 次后降级 Mock，任务仍 `succeeded`，报告 `generation_mode=mock`，调用次数为 **2**；
- 两条路径的报告均通过面积表一致性校验；
- LLM 适配器单次操作上限为 3 次调用；瞬态重试 1 次、JSON/Schema 修复重试 1 次、最终 Mock 兜底。

## 3. 自动化测试结果

新增 M3-03 验收测试 4 项：

- 20 条指令端到端验收（Mock 适配器 + 合成样本/模型）；
- 20 条指令结果文件一致性；
- LLM 瞬态重试成功与 Mock 降级；
- API 错误码、Worker 失败与日志验证。

全仓库测试结果：**51 项全部通过**。

此外，M3-02 已完成真实 1024×1024 演示样本的 API 冒烟：使用本地 `rf_v1_20261218` 模型和 Mock 报告模式，任务成功、结果端点返回 200、掩膜文件下载返回 `image/png`、知识图谱接口返回 501。

## 4. 已知限制

1. `rf_v1` 固定测试集精度未达标（mIoU 0.4226），所有结果只用于流程演示，不能宣称正式农业精度或面积统计；
2. 当前 PowerShell 环境未配置 DeepSeek Key；真实 DeepSeek 实网证据仍为先前 15/15 Tool Calls/JSON 验证，适配器协议与降级由 fake client 测试覆盖；
3. 1024 样本和 157MB 模型为本地忽略文件，新环境需按 M2 脚本恢复或重训；
4. 单进程 Worker + SQLite，无多用户/并发/鉴权，适合本地 MVP；
5. 知识图谱服务仍未建设，接口固定返回 `501 KG_NOT_ENABLED`。

## 5. 相关文档

- [M3 评审记录](./M3_REVIEW_RECORD.md)
- [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md)
- [M3-01 工具集/API/Worker 记录](./M3_01_TOOLSET_API_WORKER_RECORD.md)
- [M3-02 结果/LLM 适配记录](./M3_02_RESULTS_LLM_ADAPTER_RECORD.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)