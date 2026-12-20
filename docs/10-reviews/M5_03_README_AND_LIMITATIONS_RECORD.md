# M5-03：README、启动说明与限制说明完成记录

| 项目 | 内容 |
|---|---|
| 任务 | M5-03 完成 README、启动说明和限制说明 |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 文档基线 | `main` / `c8e7824`（M5-02 合并后） |
| 主 README | [README.md](../../README.md) |
| 本地部署与演示指南 | [LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) |
| 限制与已知问题 | [LIMITATIONS_AND_KNOWN_ISSUES.md](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md) |
| M5-01 指标报告 | [M5_01_ACCEPTANCE_METRICS_REPORT.md](./M5_01_ACCEPTANCE_METRICS_REPORT.md) |
| M5-02 稳定性记录 | [M5_02_STABILITY_AND_DEFECT_RECORD.md](./M5_02_STABILITY_AND_DEFECT_RECORD.md) |
| M5 交接清单 | [M5_HANDOFF_CHECKLIST.md](./M5_HANDOFF_CHECKLIST.md) |

## 1. 完成内容

### 1.1 README 最终收口

README 已从阶段计划链接集合更新为可直接用于交付和演示的项目入口，包含：

- 项目定位和首版范围；
- 顶部显著“重要限制”提示，直接列出模型精度未达标与面积误差；
- 当前里程碑状态：M1～M4 完成，M5-01～M5-03 完成，下一步 M5 评审与 M6 交接；
- 当前自动化、模型、性能、稳定性实测摘要；
- 环境依赖、本地样本/模型文件检查命令和一键启动方式；
- 页面演示流程、三种报告模式（`primary`/`mock`/`template`）和输出文件说明；
- 常用健康检查、测试和 JS 语法命令；
- 限制与已知问题摘要及独立文档链接；
- 更新后的仓库结构和按主题分类的文档索引；
- API Key、样本、模型权重和输出文件的安全约束。

### 1.2 启动说明最终收口

[本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) 已更新为 M5 版本：

- 标明适用版本、M5 验证状态和模型限制；
- 保留完整的运行前检查、依赖说明、本地数据/模型路径核对；
- 保留一键启动、端口覆盖、浏览器访问和停止方式；
- 保留 5～8 分钟现场演示步骤与常见问题排查；
- 增加 M5-01/M5-02 的实测结果和 M5-03 文档链接；
- 修改端口占用提示，避免把“关闭其他服务”作为默认建议，优先复用现有服务或切换端口。

### 1.3 限制说明独立成文

新增 [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)，统一收口：

- 固定测试集模型指标与初定目标的逐项对照（mIoU `0.4226`、棉花 F1 `0.3947`、玉米 F1 `0.2990`、玉米面积误差 `62.06%`）；
- 推断参考标注、单人自标自核、同景测试集、单时相和类别范围限制；
- 单样本、单机单进程、无历史任务/登录/并发、知识图谱 501 和本地资源限制；
- DeepSeek Key 未配置、Mock 离线验证和实网路径未复测的边界；
- 性能与稳定性数字的测量环境与口径；
- 允许/禁止的对外表述；
- 后续真实标注、多时相、红边/短波红外和部署改进方向。

### 1.4 项目跟踪同步

- `README.md`、`docs/00-collaboration/ONE_MONTH_TASK_BOARD.md` 和 `docs/10-reviews/M5_HANDOFF_CHECKLIST.md` 已同步 M5-03 完成状态；
- 所有页面、报告和文档继续保留推断参考标注与演示级精度限制；
- 未修改应用业务代码、模型、锁定测试集或 M3 冻结 API。

## 2. 一致性验证

| 检查项 | 结果 |
|---|---|
| `python -X utf8 app.py` 启动说明 | 与 `runtime_settings`、默认 `127.0.0.1:8000` 和端口覆盖行为一致 |
| `Invoke-RestMethod http://127.0.0.1:8000/api/v1/health` | 文档中的字段 `status`、`model_ready` 与实际 API 一致 |
| `python -X utf8 -m unittest discover -s tests -q` | **61 passed** |
| `node --check static/js/app.js` | 通过 |
| README/部署指南/限制文档中的本地 Markdown 链接 | 无缺失链接 |
| M5-01/M5-02 数值一致性 | 与两份报告及 `results.json` 一致 |
| M5 交接检查项 | M5-01、M5-02、M5-03 对应项已勾选；最终 M5 评审与 M6 交接待下一步 |

## 3. 当前边界

- README 中的性能与稳定性数字来自本机 Windows/Python 3.8.5/Chrome 157 环境，不代表生产服务器或并发场景；
- 当前未配置 DeepSeek Key，README 明确说明 Mock 为离线验证路径，未宣称 DeepSeek 实网已复测；
- 本地样本、模型权重和 `outputs/` 继续不提交普通 Git；
- 模型精度偏差保持不变，不通过修改测试集或文案弱化。

## 4. 下一步

M5-03 完成后，进入 **M5 评审与 M6 交接**：

1. 汇总 M5-01 指标、M5-02 稳定性和 M5-03 文档收口结果；
2. 核对第 5 步验收规则和已知偏差，形成 M5 评审结论；
3. 生成 M6 交接清单，准备交付版本冻结、Release 和演示彩排；
4. 在 M5 评审时结合最终稳定性证据复核 GitHub Issue #25（R-009）。

## 5. 相关文档

- [README.md](../../README.md)
- [LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [LIMITATIONS_AND_KNOWN_ISSUES.md](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)
- [M5-01 验收指标与性能测试报告](./M5_01_ACCEPTANCE_METRICS_REPORT.md)
- [M5-02 离线 Mock 稳定性与缺陷记录](./M5_02_STABILITY_AND_DEFECT_RECORD.md)
- [M5 交接清单](./M5_HANDOFF_CHECKLIST.md)
- [M4 评审记录](./M4_REVIEW_RECORD.md)