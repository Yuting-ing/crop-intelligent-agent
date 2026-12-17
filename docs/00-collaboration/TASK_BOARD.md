# 任务看板

| 项目 | 内容 |
|---|---|
| 当前默认负责人 | @Yuting-ing |
| 当前状态 | 阶段一已冻结（`stage-1-frozen`，2026-12-17） |
| 数据源 | GitHub Issues #2～#35 |
| 月度计划 | [一个月任务看板](./ONE_MONTH_TASK_BOARD.md) |
| 最后同步 | 2026-12-17 |
| 云端看板状态 | GitHub Projects v2 需 `project` 权限，当前先使用仓库内看板 |

> 阶段一已于 2026-12-17 冻结；M2～M6 的详细任务见 [一个月任务看板](./ONE_MONTH_TASK_BOARD.md)。GitHub Projects 云端看板为后续增强。

## Inbox / 待确认（15）

| 编号 | 问题 | 优先级 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|---|
| [Q-001](https://github.com/Yuting-ing/crop-intelligent-agent/issues/2) | 确认首版遥感数据来源与元数据 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-002](https://github.com/Yuting-ing/crop-intelligent-agent/issues/3) | 盘点已有标注数据和历史分类成果 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-003](https://github.com/Yuting-ing/crop-intelligent-agent/issues/4) | 确定人工标注与复核方案 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP方案） |
| [Q-004](https://github.com/Yuting-ing/crop-intelligent-agent/issues/5) | 确定主要演示区域与备用区域 | P0 | @Yuting-ing | 2026-12-17 | 已确认（默认） |
| [Q-005](https://github.com/Yuting-ing/crop-intelligent-agent/issues/6) | 冻结首版作物类别与样本数量 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-006](https://github.com/Yuting-ing/crop-intelligent-agent/issues/7) | 确认单时相/多时相与地理参考可行性 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-007](https://github.com/Yuting-ing/crop-intelligent-agent/issues/8) | 验证大模型 API、网络、预算与备用方案 | P0 | @Yuting-ing | 2026-12-17 | 已确认 |
| [Q-008](https://github.com/Yuting-ing/crop-intelligent-agent/issues/9) | 冻结首版范围：做什么、不做什么 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-009](https://github.com/Yuting-ing/crop-intelligent-agent/issues/10) | 确定标注规范、质量检查与测试集划分 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-010](https://github.com/Yuting-ing/crop-intelligent-agent/issues/11) | 锁定第 1 周末验收指标 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP 初定） |
| [Q-011](https://github.com/Yuting-ing/crop-intelligent-agent/issues/12) | 明确知识图谱知识提供人与专家审核人 | P1 | @Yuting-ing | 2026-12-19 | 暂缓（后续版本） |
| [Q-012](https://github.com/Yuting-ing/crop-intelligent-agent/issues/13) | 完成总体架构、接口和命名规范初稿 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-013](https://github.com/Yuting-ing/crop-intelligent-agent/issues/14) | 确认演示部署环境与最终交付形式 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |
| [Q-014](https://github.com/Yuting-ing/crop-intelligent-agent/issues/15) | 确认团队成员及各模块负责人 | P0 | @Yuting-ing | 2026-12-17 | 已确认（当前单人） |
| [Q-015](https://github.com/Yuting-ing/crop-intelligent-agent/issues/16) | 确认数据、模型与结果的存储权限和备份策略 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） |

## Risk Watch / 风险监控（12）

| 编号 | 风险 | 等级 | 负责人 | 复查时间 | 状态 |
|---|---|---|---|---|---|
| [R-001](https://github.com/Yuting-ing/crop-intelligent-agent/issues/17) | 缺少可用标注数据 | 高 | @Yuting-ing | 2026-12-17 | 开放 |
| [R-002](https://github.com/Yuting-ing/crop-intelligent-agent/issues/18) | 仅有普通 RGB 影像导致分类和面积精度受限 | 高 | @Yuting-ing | 2026-12-17 | 开放 |
| [R-003](https://github.com/Yuting-ing/crop-intelligent-agent/issues/19) | 影像分辨率不足导致小地块混合像元 | 高 | @Yuting-ing | 2026-12-17 | 开放 |
| [R-004](https://github.com/Yuting-ing/crop-intelligent-agent/issues/20) | 坐标系或地理参考错误导致面积计算错误 | 高 | @Yuting-ing | 2026-12-27 | 开放 |
| [R-005](https://github.com/Yuting-ing/crop-intelligent-agent/issues/21) | 知识图谱范围失控 | 中 | @Yuting-ing | 2026-12-18 | 开放 |
| [R-006](https://github.com/Yuting-ing/crop-intelligent-agent/issues/22) | 大模型编造结果影响可信度 | 高 | @Yuting-ing | 2027-01-03 | 开放 |
| [R-007](https://github.com/Yuting-ing/crop-intelligent-agent/issues/23) | 前端和部署耗时挤压算法与测试时间 | 中 | @Yuting-ing | 2026-12-19 | 开放 |
| [R-008](https://github.com/Yuting-ing/crop-intelligent-agent/issues/24) | 需求中途扩张导致延期或返工 | 高 | @Yuting-ing | 2026-12-20 | 开放 |
| [R-009](https://github.com/Yuting-ing/crop-intelligent-agent/issues/25) | 演示环境不稳定导致现场无法展示 | 高 | @Yuting-ing | 2027-01-14 | 开放 |
| [R-010](https://github.com/Yuting-ing/crop-intelligent-agent/issues/26) | 大模型 API 网络、额度或成本不可控 | 中 | @Yuting-ing | 2026-12-17 | 开放 |
| [R-011](https://github.com/Yuting-ing/crop-intelligent-agent/issues/27) | 团队成员未及时确定或责任不清 | 高 | @Yuting-ing | 2026-12-18 | 开放 |
| [R-012](https://github.com/Yuting-ing/crop-intelligent-agent/issues/28) | 阶段一结束时仍无可用数据或标注来源 | 高 | @Yuting-ing | 2026-12-20 | 开放 |

## To Do / 阶段一任务（0）

当前暂无。

## In Progress / 进行中

当前暂无。

## In Review / 评审中

当前暂无。

## Blocked / 阻塞

当前暂无。存在阻塞时，在 Issue 添加 `status:blocked` 标签并写明阻塞原因。

## Done / 已完成

- [PR #1：建立协作底座、模板和初始问题风险清单](https://github.com/Yuting-ing/crop-intelligent-agent/pull/1)
- [T-004 完成标注规范与验证方案初稿](https://github.com/Yuting-ing/crop-intelligent-agent/issues/32)：首版标注规范、第 4 步技术路线、试标方案和测试集划分已确定
- [T-005 提出初步验收指标建议](https://github.com/Yuting-ing/crop-intelligent-agent/issues/33)：第 5 步六类验收指标已初定，待首个基线校准目标值
- [T-006 完成系统总体架构、接口与目录规范初稿](https://github.com/Yuting-ing/crop-intelligent-agent/issues/34)：总体架构、API、数据格式、命名、异步任务、日志/错误码/重试和本地部署方案已确定
- [T-003 完成大模型 API 与网络验证记录](https://github.com/Yuting-ing/crop-intelligent-agent/issues/31)：DeepSeek `deepseek-flash` Function Calling 15/15、JSON 15/15 通过；成本、延迟、余额和 Mock 兜底已确认
- [T-001 编制《需求与范围说明》初稿](https://github.com/Yuting-ing/crop-intelligent-agent/issues/29)：正式需求与范围说明已完成并纳入阶段一冻结
- [T-002 完成遥感数据与标注数据盘点](https://github.com/Yuting-ing/crop-intelligent-agent/issues/30)：数据源、样例、默认区域和单人标注方案已完成
- [T-007 组织阶段一评审并发布冻结版本](https://github.com/Yuting-ing/crop-intelligent-agent/issues/35)：阶段一评审通过，创建 `stage-1-frozen` 标签和 Release
