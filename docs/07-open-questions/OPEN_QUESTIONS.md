# 阶段一待确认问题清单

| 项目 | 内容 |
|---|---|
| 清单状态 | 初始化，随调研更新 |
| 维护人 | @Yuting-ing |
| 创建日期 | 2026-12-16 |
| 关联里程碑 | M1 需求与技术方案冻结（2026-12-20） |

## 使用规则

1. 每个问题必须有负责人、优先级、截止时间和状态。
2. 当前默认负责人为 @Yuting-ing；后续新增成员后按实际分工调整。
3. 结论确认后，写明结论、确认人、确认日期，并同步更新相关文档。
4. 标记为 P0 且影响阶段一推进的问题，应在 GitHub 中添加 `priority:P0`、`question` 和必要的 `status:blocked` 标签。
5. 阶段一冻结前，应逐项处理或明确备选方案，不能保留无负责人、无结论的 P0 问题。

## 初始问题

| 编号 | 待确认问题 | 影响 | 优先级 | 负责人 | 截止时间 | 状态 | 关联 Issue | 结论 |
|---|---|---|---|---|---|---|---|---|
| Q-001 | 首版可用遥感数据来自哪里（Copernicus STAC API、老师/合作方提供或已有项目数据）？区域、时间、格式、分辨率、波段、坐标系和授权是否满足需求？ | 决定数据可行性、处理流程和面积计算能力 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #2](https://github.com/Yuting-ing/crop-intelligent-agent/issues/2) | 主链路为 AWS Earth Search COG + CDSE 官方核对 + Planetary Computer 备用；默认样例 S2B_45TVK_20260711_0_L2A；格式、CRS、10m、波段与许可见 [数据源调研](../02-data/REMOTE_SENSING_DATA_ASSESSMENT.md) |
| Q-002 | 是否已有像素级标签、地块标签、历史分类成果或其他可用标注？类别体系与项目是否一致？ | 决定能否直接训练模型及需要多少数据准备时间 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #3](https://github.com/Yuting-ing/crop-intelligent-agent/issues/3) | 老师/项目无现成标注；首版由 @Yuting-ing 自建 10 个 256×256 地块级粗标注掩膜，类别 0/1/2/255；详见 [首版标注规范](../05-annotation/ANNOTATION_SPEC.md) |
| Q-003 | 如果没有现成标注，谁负责标注和复核？可投入多少人时、需要多长时间、使用什么工具？ | 决定标注方案和阶段二能否按期启动 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP方案） | [Issue #4](https://github.com/Yuting-ing/crop-intelligent-agent/issues/4) | 标注与复核均为 @Yuting-ing（单人自标自核）；工具 QGIS，备用 Label Studio/CVAT；先 3 再 7 共 10 瓦片；实际产能和工期在 M2 试标记录 |
| Q-004 | 主要演示区域选在哪里？是否需要备用区域？是否已与老师或农科院确认代表性？ | 决定数据范围、演示效果和样本采集 | P0 | @Yuting-ing | 2026-12-17 | 已确认（默认） | [Issue #5](https://github.com/Yuting-ing/crop-intelligent-agent/issues/5) | MVP 默认主演示区：石河子—玛纳斯；备选阿克苏—阿拉尔保留，不纳入首版开发；老师回复暂无先保留，不阻塞 MVP；详见 [演示区域与作物类别初选方案](../01-requirements/DEMO_AREA_AND_CROP_PROPOSAL.md) |
| Q-005 | 首版支持哪 3～4 类作物？需要多少景影像、多少瓦片，训练/验证/测试集各多少，标注粒度是什么？ | 决定范围冻结、数据集规模和验收基线 | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #6](https://github.com/Yuting-ing/crop-intelligent-agent/issues/6) | MVP 默认类别：棉花、玉米、其他/背景；小麦后续扩展；默认 1 景 2026-07-11、10 个 256×256 瓦片、6/2/2 划分、地块多边形粗标注转 PNG 掩膜；详见 [MVP 范围](../01-requirements/MVP_SCOPE.md) |
| Q-006 | 首版采用单时相还是多时相影像？现有影像是否具备地理参考、坐标系和足够的分辨率以支持面积统计？ | 影响模型路线、面积计算可信度和演示限制 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #7](https://github.com/Yuting-ing/crop-intelligent-agent/issues/7) | MVP 默认采用 2026-07-11 单时相；技术上多时相更优，后续可增加 2026-05-19、2026-08-30；地理参考已核实（EPSG:32645） |
| Q-007 | 可使用哪些大模型 API？是否支持 Function Calling 或稳定 JSON 输出？网络、价格、并发、额度、预算和备用模型方案是否确认？ | 决定智能体工具调用方式和运行成本 | P0 | @Yuting-ing | 2026-12-17 | 已确认 | [Issue #8](https://github.com/Yuting-ing/crop-intelligent-agent/issues/8) | 主 API 为 DeepSeek deepseek-flash；Tool Calls 15/15、JSON Schema 15/15 通过；p95 约 2.63 秒（整体）、1.13 秒（JSON 复测）；2 次调用约 ¥0.0023/任务（高峰）、¥0.0012/任务（空闲）；余额约 ¥16，暂不设每日上限；首版不增加第二家 API，已准备 Mock 离线兜底 |
| Q-008 | 首版明确“做什么、不做什么”：是否排除全区域、所有作物、生产级统计、复杂自治协作、双端完整开发和实时影像？ | 防止范围失控，确保一个月内完成可演示 MVP | P0 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #9](https://github.com/Yuting-ing/crop-intelligent-agent/issues/9) | MVP 只做固定区域单期分类网页：石河子—玛纳斯、2026-07-11、其他/背景+棉花+玉米、10 瓦片、分类图/面积表/图表/报告和 Mock 兜底；不做全疆、所有作物、小麦、多时相、实时影像、多用户、生产级精度、复杂智能体/知识图谱、小程序双端；详见 [第 3 步演示场景冻结记录](../01-requirements/STEP3_SCENE_FREEZE.md) |
| Q-009 | 标注类别定义、边界规则、试标规模、一致性阈值、复核流程和独立测试集来源如何确定？ | 影响模型训练质量和结果可验证性 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #10](https://github.com/Yuting-ing/crop-intelligent-agent/issues/10) | 无现成标注：QGIS 多边形标注转 256×256 PNG 掩膜；0=其他/背景、1=棉花、2=玉米、255=忽略；@Yuting-ing 单人自标自核；10 瓦片按 6/2/2 划分，已固定 p04/p14 空间留出作测试；24 小时后复标 2 瓦片，自一致性目标≥90%；详见 [标注规范](../05-annotation/ANNOTATION_SPEC.md) |
| Q-010 | 第 1 周末需要锁定哪些验收指标和目标值（分割 F1/IoU、面积误差、智能体成功率、知识图谱可追溯性、性能和体验）？ | 决定后续开发与测试的完成标准 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP 初定） | [Issue #11](https://github.com/Yuting-ing/crop-intelligent-agent/issues/11) | 已确定初步指标：mIoU≥0.60、棉花/玉米 F1≥0.70、纯面积计算误差<1%、预测面积相对误差初定≤20%、智能体固定指令完成率≥90%、工具选择≥95%、系统性能与体验目标见文档；知识图谱首版不强制；详见 [第 5 步初步验收指标](../01-requirements/STEP5_ACCEPTANCE_METRICS.md) |
| Q-011 | 知识图谱由谁提供农业知识、谁负责专家审核？首版知识范围、规模和更新机制是什么？ | 影响知识图谱构建、问答质量和可信度 | P1 | @Yuting-ing | 2026-12-19 | 暂缓（后续版本） | [Issue #12](https://github.com/Yuting-ing/crop-intelligent-agent/issues/12) | 首版不纳入完整知识图谱，接口预留返回 501；知识提供人、审核人、规模和数据格式移至后续版本再确认 |
| Q-012 | 总体架构、工具与 API 接口、影像/掩膜/面积结果格式、目录和命名规范、异步任务/日志/错误码/重试机制如何设计？ | 影响模块分工、联调和系统集成 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #13](https://github.com/Yuting-ing/crop-intelligent-agent/issues/13) | 已确定本地单机架构（Flask + 单进程 Worker + SQLite）、API 规范、数据格式与命名规范；明确分割→面积接口、异步任务、日志、错误码和重试规则；详见 [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md)、[API 规范](../04-interfaces/API_SPEC.md) |
| Q-013 | 演示环境使用本地、校内服务器还是云服务器？网络、备份和现场演示方案是什么？最终交付清单和演示形式是否确认？ | 影响部署难度、演示稳定性和交付验收 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #14](https://github.com/Yuting-ing/crop-intelligent-agent/issues/14) | MVP 默认本地单机部署（127.0.0.1:8000），演示形式为本地 Web：预置样例→分类图→面积表/图表→报告；交付可运行 Flask 应用、模型/推理脚本、默认样例、10 个试标掩膜与 manifest、启动说明和 Mock 兜底；校内/云服务器后续可选 |
| Q-014 | 团队成员及各角色/模块负责人何时确定？每个关键模块是否有备份负责人？ | 影响责任落实、评审效率和进度跟踪 | P0 | @Yuting-ing | 2026-12-17 | 已确认（当前单人） | [Issue #15](https://github.com/Yuting-ing/crop-intelligent-agent/issues/15) | 当前仅 @Yuting-ing 一人，所有角色和模块默认负责人本人；后续成员加入再调整权限和备份负责人 |
| Q-015 | 原始影像、标注、模型权重和结果数据存放在哪里？访问权限、版本标识和备份策略是什么？ | 避免数据丢失、权限混乱或误提交到大仓库 | P1 | @Yuting-ing | 2026-12-17 | 已确认（MVP） | [Issue #16](https://github.com/Yuting-ing/crop-intelligent-agent/issues/16) | 原始/处理后数据存本地或外部存储并忽略 Git；试标 PNG 掩膜进 Git；模型和 outputs 本地保存并备份到外置硬盘/网盘；API Key 仅本机环境变量；备份负责人 @Yuting-ing |

## 结论记录

| 编号 | 结论 | 确认人 | 确认日期 | 同步位置 |
|---|---|---|---|---|
|  |  |  |  |  |
