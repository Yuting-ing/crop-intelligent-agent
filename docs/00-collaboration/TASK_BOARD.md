# 任务看板

| 项目 | 内容 |
|---|---|
| 当前默认负责人 | @Yuting-ing |
| 数据源 | GitHub Issues #2～#35 |
| 最后同步 | 2026-12-16 |
| 云端看板状态 | GitHub Projects v2 需 `project` 权限，当前先使用仓库内看板 |

> 本看板是当前可追踪的初版。团队成员确定或获得 GitHub Projects 权限后，可将这些 Issue 直接迁移到 GitHub Projects 云端看板。

## Inbox / 待确认（15）

| 编号 | 问题 | 优先级 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|---|
| [Q-001](https://github.com/Yuting-ing/crop-intelligent-agent/issues/2) | 确认首版遥感数据来源与元数据 | P0 | @Yuting-ing | 2026-12-17 | 待确认 |
| [Q-002](https://github.com/Yuting-ing/crop-intelligent-agent/issues/3) | 盘点已有标注数据和历史分类成果 | P0 | @Yuting-ing | 2026-12-17 | 部分确认 |
| [Q-003](https://github.com/Yuting-ing/crop-intelligent-agent/issues/4) | 确定人工标注与复核方案 | P0 | @Yuting-ing | 2026-12-18 | 进行中 |
| [Q-004](https://github.com/Yuting-ing/crop-intelligent-agent/issues/5) | 确定主要演示区域与备用区域 | P0 | @Yuting-ing | 2026-12-17 | 待确认 |
| [Q-005](https://github.com/Yuting-ing/crop-intelligent-agent/issues/6) | 冻结首版作物类别与样本数量 | P0 | @Yuting-ing | 2026-12-18 | 待确认 |
| [Q-006](https://github.com/Yuting-ing/crop-intelligent-agent/issues/7) | 确认单时相/多时相与地理参考可行性 | P1 | @Yuting-ing | 2026-12-17 | 待确认 |
| [Q-007](https://github.com/Yuting-ing/crop-intelligent-agent/issues/8) | 验证大模型 API、网络、预算与备用方案 | P0 | @Yuting-ing | 2026-12-17 | 待复核 |
| [Q-008](https://github.com/Yuting-ing/crop-intelligent-agent/issues/9) | 冻结首版范围：做什么、不做什么 | P0 | @Yuting-ing | 2026-12-18 | 待确认 |
| [Q-009](https://github.com/Yuting-ing/crop-intelligent-agent/issues/10) | 确定标注规范、质量检查与测试集划分 | P1 | @Yuting-ing | 2026-12-18 | 待确认 |
| [Q-010](https://github.com/Yuting-ing/crop-intelligent-agent/issues/11) | 锁定第 1 周末验收指标 | P1 | @Yuting-ing | 2026-12-19 | 待确认 |
| [Q-011](https://github.com/Yuting-ing/crop-intelligent-agent/issues/12) | 明确知识图谱知识提供人与专家审核人 | P1 | @Yuting-ing | 2026-12-19 | 待确认 |
| [Q-012](https://github.com/Yuting-ing/crop-intelligent-agent/issues/13) | 完成总体架构、接口和命名规范初稿 | P1 | @Yuting-ing | 2026-12-19 | 待确认 |
| [Q-013](https://github.com/Yuting-ing/crop-intelligent-agent/issues/14) | 确认演示部署环境与最终交付形式 | P1 | @Yuting-ing | 2026-12-19 | 待确认 |
| [Q-014](https://github.com/Yuting-ing/crop-intelligent-agent/issues/15) | 确认团队成员及各模块负责人 | P0 | @Yuting-ing | 2026-12-18 | 待确认 |
| [Q-015](https://github.com/Yuting-ing/crop-intelligent-agent/issues/16) | 确认数据、模型与结果的存储权限和备份策略 | P1 | @Yuting-ing | 2026-12-18 | 待确认 |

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

## To Do / 阶段一任务（4）

| 编号 | 任务 | 优先级 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|---|---|
| [T-001](https://github.com/Yuting-ing/crop-intelligent-agent/issues/29) | 编制《需求与范围说明》初稿 | P0 | @Yuting-ing | 2026-12-18 | 待办 |
| [T-005](https://github.com/Yuting-ing/crop-intelligent-agent/issues/33) | 提出初步验收指标建议 | P1 | @Yuting-ing | 2026-12-18 | 待办 |
| [T-006](https://github.com/Yuting-ing/crop-intelligent-agent/issues/34) | 完成系统总体架构、接口与目录规范初稿 | P1 | @Yuting-ing | 2026-12-19 | 待办 |
| [T-007](https://github.com/Yuting-ing/crop-intelligent-agent/issues/35) | 组织阶段一评审并发布冻结版本 | P0 | @Yuting-ing | 2026-12-20 | 待办 |

## In Progress / 进行中

| 编号 | 任务 | 负责人 | 截止时间 | 当前进展 |
|---|---|---|---|---|
| [T-002](https://github.com/Yuting-ing/crop-intelligent-agent/issues/30) | 完成遥感数据与标注数据盘点 | @Yuting-ing | 2026-12-17 | 已验证三个 STAC 数据源并下载处理 Sentinel-2 样例；已形成单人标注方案，待试标产能与最终区域确认 |
| [T-004](https://github.com/Yuting-ing/crop-intelligent-agent/issues/32) | 完成标注规范与验证方案初稿 | @Yuting-ing | 2026-12-18 | 已形成单人最小标注方案初稿；待确认类别并完成 10 瓦片试标 |

## In Review / 评审中

| 编号 | 任务 | 负责人 | 截止时间 | 当前进展 |
|---|---|---|---|---|
| [T-003](https://github.com/Yuting-ing/crop-intelligent-agent/issues/31) | 完成大模型 API 与网络验证记录 | @Yuting-ing | 2026-12-17 | DeepSeek Function Calling/JSON 均 15/15 通过，延迟/成本初测和 Mock 兜底完成；待确认控制台余额与预算 |

## Blocked / 阻塞

当前暂无。存在阻塞时，在 Issue 添加 `status:blocked` 标签并写明阻塞原因。

## Done / 已完成

- [PR #1：建立协作底座、模板和初始问题风险清单](https://github.com/Yuting-ing/crop-intelligent-agent/pull/1)
