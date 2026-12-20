# 一个月任务看板（M1～M6）

| 项目 | 内容 |
|---|---|
| 看板版本 | v1.0（阶段一冻结基线） |
| 负责人 | @Yuting-ing |
| 更新时间 | 2026-12-20 |
| 周期 | 2026-12-16 ～ 2027-01-16 |
| 状态列 | 待办 / 进行中 / 评审中 / 阻塞 / 已完成 |
| 阶段二执行方案 | [STAGE2_EXECUTION_PLAN.md](./STAGE2_EXECUTION_PLAN.md) |
| 阶段三执行方案 | [STAGE3_EXECUTION_PLAN.md](./STAGE3_EXECUTION_PLAN.md) |

## M1 需求与技术方案冻结（2026-12-16 ～ 12-20）

| 任务 | 交付物/验收 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|
| T-001 编制《需求与范围说明》初稿 | [需求与范围说明](../01-requirements/REQUIREMENTS_SCOPE.md) | @Yuting-ing | 2026-12-18 | 已完成 |
| T-002 完成遥感数据与标注数据盘点 | [数据源调研](../02-data/REMOTE_SENSING_DATA_ASSESSMENT.md) | @Yuting-ing | 2026-12-17 | 已完成 |
| T-003 完成大模型 API 与网络验证 | [LLM API 验证方案](../03-architecture/LLM_API_VALIDATION_PLAN.md) | @Yuting-ing | 2026-12-17 | 已完成 |
| T-004 完成标注规范与验证方案初稿 | [首版标注规范](../05-annotation/ANNOTATION_SPEC.md) | @Yuting-ing | 2026-12-18 | 已完成 |
| T-005 提出初步验收指标建议 | [初步验收指标](../01-requirements/STEP5_ACCEPTANCE_METRICS.md) | @Yuting-ing | 2026-12-18 | 已完成 |
| T-006 完成总体架构、接口与目录规范初稿 | [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md)、[API 规范](../04-interfaces/API_SPEC.md) | @Yuting-ing | 2026-12-19 | 已完成 |
| T-007 组织阶段一评审并发布冻结版本 | [阶段一评审冻结记录](../10-reviews/STAGE1_FREEZE_RECORD.md)、`stage-1-frozen` | @Yuting-ing | 2026-12-17 | 已完成 |

## M2 离线核心流程跑通（2026-12-21 ～ 12-27）

| 任务 | 交付物/验收 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|
| M2-01 生成 10 个 256×256 试标瓦片 + 最小预处理/特征脚本 | [产出说明](../02-data/M2_TILE_PREPARATION.md)、[tile_manifest.csv](../../data/samples/pilot/tile_manifest.csv)、可重复脚本 | @Yuting-ing | 2026-12-22 | 已完成 |
| M2-02 完成 10 瓦片标注与自一致性复查 | 10 个推断掩膜已完成并通过结构/覆盖校验；p02/p07 提前复查完成并采用第二版，p02 84.23% 经用户接受豁免；[标注记录](../05-annotation/M2_02_ANNOTATION_RECORD.md) | @Yuting-ing | 2026-12-23 | 已完成 |
| M2-03 训练随机森林基线并保存模型/配置/推理脚本 | `rf_v1_20261218` 已训练并保存（本地）；val mIoU 0.4075、test mIoU 0.4226，推理 p95 0.2118s；[实验记录](../../experiments/20261218-rf-baseline/README.md)；推断标签指标仅用于流程验证 | @Yuting-ing | 2026-12-25 | 已完成 |
| M2-04 实现面积计算工具及单元测试 | 掩膜→面积 JSON/CSV；纯面积误差 0%（目标 <1%）；17 项测试通过；[实现记录](../04-interfaces/M2_04_AREA_CALCULATOR_RECORD.md) | @Yuting-ing | 2026-12-26 | 已完成 |
| M2-05 固定测试集评估并完成 M2 基线报告 | 固定测试集 p04/p14 复评完成（mIoU 0.4226、推理 p95 0.2009s）；精度目标未达成，偏差已记录；[M2 基线报告](../10-reviews/M2_BASELINE_REPORT.md) | @Yuting-ing | 2026-12-27 | 已完成 |
| M2-06 掩膜可视化 + CLI/Notebook 端到端演示 + 局限记录 | p04 端到端生成掩膜、图例、面积 JSON/CSV、可视化图和报告；CLI/Notebook 已验证；23 项测试通过；[M2-06 记录](../10-reviews/M2_06_END_TO_END_DEMO_RECORD.md) | @Yuting-ing | 2026-12-27 | 已完成 |

> 知识图谱模式初稿、100 条知识事实和查询原型在简易网页 MVP 中暂缓到后续复杂版本，不纳入 M2。
>
> M2 评审与交接 M3 已完成：[M2 评审记录](../10-reviews/M2_REVIEW_RECORD.md)、[M3 API 交接清单](../10-reviews/M3_HANDOFF_CHECKLIST.md)。

## M3 API 端到端流程跑通（2026-12-28 ～ 2027-01-03）

> M3 按 [阶段三执行方案](./STAGE3_EXECUTION_PLAN.md) 执行；完整知识图谱与检索增强不纳入 M3，知识图谱查询接口仅返回 `501 KG_NOT_ENABLED`。
>
> M3 步骤 1～7 已完成：M3-01～M3-03 全部完成，20/20 指令通过，M3 评审与 M4 交接完成；M4-01～M4-03、M4 评审与 M5 交接均已完成；M4 可演示系统流程验收通过；M5-01～M5-03、M5 评审与 M6 交接均已完成；M5 流程演示 MVP 工程与文档验收通过；模型精度偏差保留；M6-01、M6-02 均已完成；`mvp-v1.0` Release 已发布；演示彩排、备用截图/本地交付包、演示脚本、最终交付与风险关闭完成；项目交付完成。

| 任务 | 交付物/验收 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|
| M3-01 实现 Flask API、SQLite 任务库和单进程 Worker | 工具集 v0.1 + `/health`、`/samples`、`/tasks`、状态轮询已完成；固定 DAG/日志/错误处理通过测试；[M3-01 记录](../10-reviews/M3_01_TOOLSET_API_WORKER_RECORD.md) | @Yuting-ing | 2026-12-30 | 已完成 |
| M3-02 接入分类、面积、报告和 DeepSeek/Mock 适配 | 全部 9 个冻结端点、DeepSeek/Mock 适配、缺参追问、报告一致性和 Mock 降级已完成；47 项测试通过；[M3-02 记录](../10-reviews/M3_02_RESULTS_LLM_ADAPTER_RECORD.md) | @Yuting-ing | 2027-01-01 | 已完成 |
| M3-03 完成 API 端到端测试与错误码/重试验证 | 20/20 智能体测试指令通过；成功/失败/Mock 路径、错误码、重试与 Mock 降级均验证；[M3-03 验收报告](../10-reviews/M3_03_ACCEPTANCE_REPORT.md)；[M3 评审](../10-reviews/M3_REVIEW_RECORD.md) | @Yuting-ing | 2027-01-03 | 已完成 |

## M4 可演示系统完成（2027-01-04 ～ 01-10）

| 任务 | 交付物/验收 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|
| M4-01 前端展示页面 | 首页 `/` 已完成：样本选择、RGB/NDVI 预览、健康状态、任务提交与状态轮询；[M4-01 记录](../10-reviews/M4_01_FRONTEND_DISPLAY_RECORD.md) | @Yuting-ing | 2027-01-06 | 已完成 |
| M4-02 分类结果和报告页面 | 分类掩膜叠加图、面积汇总/明细表/柱状图、安全 Markdown 报告、4 类文件下载已完成；真实样本 Chrome 无头冒烟通过；[M4-02 记录](../10-reviews/M4_02_RESULTS_REPORT_RECORD.md) | @Yuting-ing | 2027-01-08 | 已完成 |
| M4-03 本地部署与页面端到端联调 | `127.0.0.1:8000` 一键启动、页面刷新恢复、成功/Mock/失败三条路径、连续刷新与多提交验证完成；[M4-03 记录](../10-reviews/M4_03_LOCAL_E2E_RECORD.md)；[操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) | @Yuting-ing | 2027-01-10 | 已完成 |
| M4 评审与 M5 交接 | M4 可演示系统流程验收通过；61 项测试与真实浏览器端到端通过；M5 指标、性能、稳定性和文档待办已移交；[M4 评审](../10-reviews/M4_REVIEW_RECORD.md)；[M5 交接](../10-reviews/M5_HANDOFF_CHECKLIST.md) | @Yuting-ing | 2027-01-10 | 已完成 |

## M5 达到 MVP 验收标准（2027-01-11 ～ 01-14）

| 任务 | 交付物/验收 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|
| M5-01 运行第 5 步验收指标与性能测试 | 第 5 步指标、性能与 UX 自测报告已完成：1024×1024 本地 p95 3.2150s、Mock 端到端 p95 3.6105s、首屏 p95 119.32ms、UX 3/3；模型精度偏差保留；[M5-01 报告](../10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md) | @Yuting-ing | 2027-01-12 | 已完成 |
| M5-02 修复缺陷并验证离线 Mock 稳定性 | template 连续 10/10、Mock 离线 10/10；20 个唯一任务 ID、0 外部请求、0 JS 异常；未发现阻断缺陷；[M5-02 记录](../10-reviews/M5_02_STABILITY_AND_DEFECT_RECORD.md) | @Yuting-ing | 2027-01-13 | 已完成 |
| M5-03 完成 README、启动说明和限制说明 | README、M5 部署指南和独立限制说明已收口；61 项测试与链接检查通过；[M5-03 记录](../10-reviews/M5_03_README_AND_LIMITATIONS_RECORD.md)；[限制说明](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md) | @Yuting-ing | 2027-01-14 | 已完成 |
| M5 评审与 M6 交接 | M5 流程演示 MVP 工程与文档验收通过；模型精度偏差保留；M6 Release/资产/彩排待办已移交；[M5 评审](../10-reviews/M5_REVIEW_RECORD.md)；[M6 交接](../10-reviews/M6_HANDOFF_CHECKLIST.md) | @Yuting-ing | 2027-01-14 | 已完成 |

## M6 项目交付（2027-01-15 ～ 01-16）

| 任务 | 交付物/验收 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|
| M6-01 冻结交付版本并创建 Release | `mvp-v1.0` tag 与 GitHub Release 已创建；61 项测试、发布前 10+10 回归、SHA256 和本地交付包校验完成；[M6-01 记录](../10-reviews/M6_01_RELEASE_FREEZE_RECORD.md) | @Yuting-ing | 2027-01-15 | 已完成 |
| M6-02 演示彩排与最终交付 | Mock/template 彩排、刷新恢复、4 文件下载、备用截图、本地交付包和演示脚本完成；Issue #25 关闭；[M6-02 记录](../10-reviews/M6_02_REHEARSAL_AND_FINAL_DELIVERY.md)；[演示脚本](../10-reviews/M6_02_FINAL_DEMO_SCRIPT.md) | @Yuting-ing | 2027-01-16 | 已完成 |

## 说明

- 本表源自阶段一冻结的一个月任务计划；当前 M1～M6 全部完成评审/交付，项目进入后续维护与改进阶段；
- 所有任务当前由 @Yuting-ing 负责；
- 后续如果新增需求，先进入变更清单，不直接插入首版。
