# M4-03：本地部署与页面端到端联调完成记录

| 项目 | 内容 |
|---|---|
| 任务 | M4-03 本地部署与页面端到端联调 |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 启动入口 | [app.py](../../app.py) |
| 前端脚本 | [static/js/app.js](../../static/js/app.js) |
| 自动化测试 | [tests/test_m4_03_local_e2e.py](../../tests/test_m4_03_local_e2e.py) |
| 用户操作指南 | [LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) |
| M4 交接清单 | [M4_HANDOFF_CHECKLIST.md](./M4_HANDOFF_CHECKLIST.md) |

## 1. 完成内容

### 1.1 一键启动与运行参数

`app.py` 保持一键启动：`python -X utf8 app.py`。

- 默认监听 `127.0.0.1:8000`；
- 支持通过 `CROP_AGENT_HOST`、`CROP_AGENT_PORT` 覆盖地址和端口；
- 启动时校验端口是否为 1～65535 的整数，非法值直接给出明确错误；
- 启动后打印本地访问地址和“未配置 Key 时使用 Mock”的提示；
- Flask 使用 `debug=False`、`use_reloader=False`，配合单进程单 Worker，避免自动重载产生额外进程或 Worker；
- 未新增 API 端点，不修改冻结的 M3 契约。

### 1.2 页面刷新后的任务恢复

在 `static/js/app.js` 中使用当前标签页的 `sessionStorage` 保存最近一次任务：

```text
crop_agent_last_task_v1 -> {"task_id": "...", "sample_id": "..."}
```

- 刷新页面后自动查询最近任务：
  - `queued`/`running`：恢复任务 ID、进度和 DAG，继续轮询；
  - `succeeded`：自动重新加载分类结果、面积和报告；
  - `failed`：恢复失败状态、错误码、错误消息和失败步骤；
- 刷新只恢复页面状态，不会重复提交任务，也不会创建新的后台 Worker；
- 提交新任务、切换样本或记录对应任务不存在时清理旧记录；
- 浏览器禁用 `sessionStorage` 时静默降级为普通单页流程，不阻塞主功能。

### 1.3 用户操作说明与演示步骤

新增 [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)，包含：

- 运行环境与本地样本/模型文件检查；
- 一键启动、端口修改和停止方法；
- 页面逐步操作说明；
- 5～8 分钟现场演示流程；
- 常见问题排查；
- 验证命令和当前范围边界。

## 2. 自动化验证

### 2.1 测试结果

```powershell
python -X utf8 -m unittest discover -s tests -v
```

结果：**61 项全部通过**（在 M4-02 的 56 项基础上新增 5 项 M4-03 测试）。

```powershell
node --check static/js/app.js
```

结果：通过。

### 2.2 M4-03 新增测试覆盖

| 测试 | 覆盖内容 | 结果 |
|---|---|---|
| `test_runtime_settings_defaults_and_validation` | 默认 `127.0.0.1:8000`、环境变量覆盖、非法端口校验 | 通过 |
| `test_page_reloads_do_not_create_duplicate_worker` | 连续 8 次页面/健康/样本请求后，Worker 线程对象和 ident 不变，全局仅 1 个 `m3-task-worker` | 通过 |
| `test_multiple_submissions_are_serialized_and_independent` | 连续快速提交 3 个任务，任务 ID 唯一、各自输出独立、按单 Worker 串行完成、生成模式分别为 `template`/`mock`/`mock` | 通过 |
| `test_controlled_worker_failure_and_frontend_error_hooks` | 提交后移除样本触发 Worker 失败，状态为 `failed`、错误码 `SAMPLE_NOT_FOUND`、结果端点返回 `409 TASK_NOT_READY`、`task.json` 保存失败快照 | 通过 |
| `test_frontend_has_refresh_resume_hooks` | 前端存在 `sessionStorage`、保存/读取/清理任务和刷新恢复逻辑 | 通过 |

## 3. 真实浏览器端到端冒烟

### 3.1 环境

- 主服务：`python -X utf8 app.py`，真实地址 `http://127.0.0.1:8000/`；
- 使用真实 1024×1024 演示样本和 `rf_v1_20261218` 模型；
- 浏览器：Chrome 157 无头模式，视口 1440×1000；
- 失败路径使用独立临时故障注入服务（端口 8021），不修改真实样本和模型文件。

### 3.2 主服务成功、Mock、刷新和连续提交

| 场景 | 任务 ID | 验证结果 |
|---|---|---|
| 模板成功路径 | `task_20261220_190743_7966` | 选择 `template` 提交；提交后立即刷新页面，页面恢复任务并继续轮询，最终显示 `template` 报告和完整结果 |
| 成功后刷新 | `task_20261220_190743_7966` | 刷新后自动恢复同一任务 ID、掩膜 Canvas、4 行面积表、3 根柱状图和报告 |
| Mock 路径 + 双击提交 | `task_20261220_190750_c76c` | 选择 `mock` 并连续点击两次提交按钮，只创建 1 个任务；结果模式为 `mock` |
| Mock 结果刷新 | `task_20261220_190750_c76c` | 刷新后自动恢复同一 `mock` 任务结果 |
| 连续新提交 | `task_20261220_190754_2f48` | 在已恢复任务后再次提交，生成新的唯一任务 ID，旧结果被替换为新任务结果 |

补充验证：

- 提交前连续刷新页面 5 次，页面均正常加载且提交按钮可用；
- 主服务 SQLite 任务数由 1 增加到 4，正好对应 3 次真实提交，说明双击提交没有产生重复任务；
- 3 个新任务均为 `succeeded`，输出分别写入各自的 `outputs/runs/<task_id>/`；
- 浏览器无 JavaScript 运行时异常、无控制台错误；
- 主服务与故障注入服务日志均无 Traceback/ERROR/Exception；
- 主结果页与失败页 1440 宽全页截图检查通过。

### 3.3 失败路径（受控故障注入）

使用临时测试服务把 Worker 的 `load_sample` 替换为抛出 `INFERENCE_FAILED` 的受控故障：

| 检查项 | 结果 |
|---|---|
| 任务 ID | `task_20261220_190758_ce7d` |
| 最终状态 | `failed`，当前步骤 `load_sample` |
| 页面状态徽章 | “失败” |
| 错误信息 | `任务失败：M4-03 受控故障注入：模拟模型推理失败（INFERENCE_FAILED）` |
| 错误区域 | 红色错误框可见，包含 `error.code` 与 `error.message` |
| DAG 步骤 | “读取样本”标红 |
| 结果区域 | 保持隐藏，不展示旧任务结果 |
| 重新提交 | 提交按钮恢复可用 |
| 刷新恢复 | 刷新后仍恢复该失败任务及错误信息 |

## 4. 当前边界与下一步

- M4-01～M4-03 全部完成；下一步进行 **M4 评审与 M5 交接**；
- 本地部署为一键启动的单机单进程 MVP，不包含生产级反向代理、HTTPS、多用户认证或并发扩容；
- 刷新恢复只针对当前浏览器标签页最近一次任务；不提供历史任务列表，关闭标签页或新开标签页不会继承旧任务；
- 仅支持固定演示样本；大样本、模型和运行输出继续留在本地忽略目录；
- 所有页面、报告和演示继续保留推断参考标注与演示级精度限制，不能作为正式农业分类或面积统计。

## 5. 相关文档

- [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md)
- [M4-02 分类结果和报告页面完成记录](./M4_02_RESULTS_REPORT_RECORD.md)
- [M4-01 前端展示页面完成记录](./M4_01_FRONTEND_DISPLAY_RECORD.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)