# 农作物智能体开发

面向农业遥感场景的简易 Web 网页版 MVP：首版聚焦固定区域、单期影像的作物分类、面积统计、图表和报告输出；知识图谱作为后续扩展。项目周期约一个月，阶段一已于 2026-12-17 冻结。

## 当前阶段

- **当前阶段**：阶段一已冻结（`stage-1-frozen`，2026-12-17），M2 已完成评审并交接；M3 API 端到端流程已评审通过；M4 可演示系统已评审通过；M5 达到 MVP 验收标准进行中
- **当前里程碑**：M5 达到 MVP 验收标准（进行中）
- **当前重点**：M5-02 稳定性验证已完成：template 连续 10/10、Mock 离线连续 10/10，20 个唯一任务 ID，0 个外部网络请求、0 个 JS 异常；未发现阻断性缺陷；下一步 M5-03 完成 README、启动说明和限制说明。
- **团队状态**：当前默认负责人为 `@Yuting-ing`；成员后续加入后按模块调整，并同步更新本文件、`CODEOWNERS` 和仓库权限。

## 协作入口

- [GitHub Issues](https://github.com/Yuting-ing/crop-intelligent-agent/issues)
- [任务看板](./docs/00-collaboration/TASK_BOARD.md)
- [一个月任务看板（M1～M6）](./docs/00-collaboration/ONE_MONTH_TASK_BOARD.md)
- [阶段二执行方案（MVP 精简版）](./docs/00-collaboration/STAGE2_EXECUTION_PLAN.md)
- [阶段三执行方案（MVP 精简版）](./docs/00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [M2 评审记录](./docs/10-reviews/M2_REVIEW_RECORD.md)
- [M3 API 交接清单](./docs/10-reviews/M3_HANDOFF_CHECKLIST.md)
- [M3 API 与工具冻结契约](./docs/04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [M3 机器契约与 JSON Schema](./docs/04-interfaces/contracts/m3_v1/README.md)
- [M3-01 工具集/API/Worker 完成记录](./docs/10-reviews/M3_01_TOOLSET_API_WORKER_RECORD.md)
- [M3-02 结果/LLM 适配完成记录](./docs/10-reviews/M3_02_RESULTS_LLM_ADAPTER_RECORD.md)
- [M3-03 验收报告](./docs/10-reviews/M3_03_ACCEPTANCE_REPORT.md)
- [M3 评审记录](./docs/10-reviews/M3_REVIEW_RECORD.md)
- [M4 前端交接清单](./docs/10-reviews/M4_HANDOFF_CHECKLIST.md)
- [M4-01 前端展示页面完成记录](./docs/10-reviews/M4_01_FRONTEND_DISPLAY_RECORD.md)
- [M4-02 分类结果和报告页面完成记录](./docs/10-reviews/M4_02_RESULTS_REPORT_RECORD.md)
- [M4-03 本地部署与端到端联调完成记录](./docs/10-reviews/M4_03_LOCAL_E2E_RECORD.md)
- [本地部署与演示操作指南](./docs/03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [M4 评审与 M5 交接记录](./docs/10-reviews/M4_REVIEW_RECORD.md)
- [M5 交接清单](./docs/10-reviews/M5_HANDOFF_CHECKLIST.md)
- [M5-01 验收指标与性能测试报告](./docs/10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md)
- [M5-02 离线 Mock 稳定性与缺陷记录](./docs/10-reviews/M5_02_STABILITY_AND_DEFECT_RECORD.md)
- [ADR-0001：样本预览静态资源路由](./docs/06-decisions/ADR-0001-m4-sample-preview-asset-route.md)
- [M2-01 试标瓦片与特征产出](./docs/02-data/M2_TILE_PREPARATION.md)
- [M2-03 随机森林基线实验记录](./experiments/20261218-rf-baseline/README.md)
- [M2-04 面积计算工具记录](./docs/04-interfaces/M2_04_AREA_CALCULATOR_RECORD.md)
- [M2-05 M2 基线报告](./docs/10-reviews/M2_BASELINE_REPORT.md)
- [M2-06 端到端演示记录](./docs/10-reviews/M2_06_END_TO_END_DEMO_RECORD.md)
- [阶段一评审冻结记录](./docs/10-reviews/STAGE1_FREEZE_RECORD.md)
- [需求与范围说明](./docs/01-requirements/REQUIREMENTS_SCOPE.md)
- [贡献与协作流程](./CONTRIBUTING.md)
- [协作底座与仓库规则](./docs/00-collaboration/README.md)
- [待确认问题清单](./docs/07-open-questions/OPEN_QUESTIONS.md)
- [风险记录表](./docs/08-risks/RISK_REGISTER.md)
- [阶段一冻结检查表](./docs/10-reviews/STAGE1_FREEZE_CHECKLIST.md)
- [文档目录说明](./docs/README.md)

阶段一已评审通过并冻结，P0 问题已关闭或按默认方案形成可执行计划；风险仍在监控。M2～M6 任务见 [一个月任务看板](./docs/00-collaboration/ONE_MONTH_TASK_BOARD.md)。所有修改继续通过 Pull Request 合并到 `main`。

## 项目里程碑

| 里程碑 | 时间 | 核心目标 |
|---|---|---|
| M1 需求与技术方案冻结 | 2026-12-16 ～ 12-20 | 范围、数据、架构、指标和分工冻结（2026-12-17 已冻结） |
| M2 离线核心流程跑通 | 2026-12-21 ～ 12-27 | 数据准备、分割模型、面积计算、知识图谱 v0.1 |
| M3 API 端到端流程跑通 | 2026-12-28 ～ 2027-01-03 | 工具封装、智能体调度、接口、知识图谱接入 |
| M4 可演示系统完成 | 2027-01-04 ～ 01-10 | Web 页面、地图、报表与部署 |
| M5 达到 MVP 验收标准 | 2027-01-11 ～ 01-14 | 指标评测、端到端测试、缺陷修复与文档 |
| M6 项目交付 | 2027-01-15 ～ 01-16 | 冻结版本、演示彩排与最终交付 |

## 仓库结构

```text
.
├── .github/                  # Issue/PR 模板与 CODEOWNERS
├── docs/                     # 需求、数据、架构、接口、标注、决策、问题、风险与评审文档
├── data/
│   ├── raw/                  # 原始影像的目录说明，实际数据不入普通 Git
│   ├── processed/            # 预处理数据目录说明
│   ├── labels/               # 标注数据目录说明
│   └── samples/              # 演示小样本目录说明
├── models/                   # 模型权重与配置说明
├── src/                      # 源代码
├── experiments/              # 实验记录
└── outputs/                  # 分割结果、面积统计与报告说明
```

## 参考文档

- [农作物智能体项目核心知识与分阶段规划.pdf](<./农作物智能体项目核心知识与分阶段规划.pdf>)
- [阶段一 需求确认与技术方案冻结（推进顺序与执行建议）.pdf](<./阶段一 需求确认与技术方案冻结（推进顺序与执行建议）.pdf>)
- [阶段二：数据、分割算法和知识图谱基础建设（MVP 精简版）.pdf](<./阶段二：数据、分割算法和知识图谱基础建设（MVP 精简版）.pdf>)
- [阶段三 工具集、调度程序与后端接口（推进顺序与执行建议）.pdf](<./阶段三 工具集、调度程序与后端接口（推进顺序与执行建议）.pdf>)

## 数据与安全约束

- 不提交 API Key、账号密码、令牌或 `.env` 文件。
- 不把原始遥感影像、大型标注数据、模型权重和批量推理结果直接提交到普通 Git。
- 数据与模型应存放在经团队确认的共享存储、对象存储或版本化数据工具中，并在相关 `README.md` 记录来源、授权、校验和与生成方式。
