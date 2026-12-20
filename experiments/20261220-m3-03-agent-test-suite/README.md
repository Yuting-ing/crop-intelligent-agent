# M3-03 智能体测试指令集（20 条）

本目录保存 M3-03 验收使用的 20 条智能体测试指令和离线执行结果。

## 文件

| 文件 | 内容 |
|---|---|
| `instructions.json` | 20 条指令及期望状态、缺参字段和任务选项 |
| `run_agent_test_suite.py` | 调用 `LLMAdapter.plan_task()` 逐条验证 |
| `results.json` | Mock 模式下的执行结果（20/20 通过） |

## 20 条指令分布

| 类别 | 数量 | 期望结果 |
|---|---:|---|
| 正常分析 | 6 | `ready`，生成合法的结构化任务请求 |
| 模板报告 | 2 | `ready`，`use_llm_report=false` |
| Mock/离线 | 2 | `ready`，`llm_mode=mock` |
| 缺区域 | 2 | `needs_clarification`，`missing_fields=["region"]` |
| 缺日期 | 2 | `needs_clarification`，`missing_fields=["date"]` |
| 区域和日期都缺 | 2 | `needs_clarification`，`missing_fields=["region","date"]` |
| 日期不匹配 | 1 | `needs_clarification`，`missing_fields=["date"]` |
| 区域不匹配 | 1 | `needs_clarification`，`missing_fields=["region"]` |
| 不支持作物（小麦/水稻） | 2 | `needs_clarification`，`missing_fields=["crops"]` |

## 运行

在仓库根目录执行：

```powershell
python -X utf8 experiments/20261220-m3-03-agent-test-suite/run_agent_test_suite.py --mode mock
```

当前结果：**20/20 通过**（10 条 ready + 10 条正确追问/拒识）。

`--mode primary` 会优先使用环境变量或 `.env` 中的 DeepSeek Key；未配置 Key 时自动使用确定性 Mock。注意本脚本只验证“自然语言 → 任务规划”这一层；ready 指令提交到 API、Worker 执行、结果端点和报告一致性的完整端到端验证在 `tests/test_m3_03_acceptance.py`。

## 说明

- 不新增聊天端点；规划结果必须符合冻结的 `POST /api/v1/tasks` 请求 Schema；
- 缺参场景不调用大模型猜测，直接返回追问；
- 当前 MVP 只支持棉花、玉米和其他/背景，不支持小麦/水稻；
- 所有测试指令均为固定演示样本“石河子—玛纳斯 2026-07-11”设计。