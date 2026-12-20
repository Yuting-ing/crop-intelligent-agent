# 项目风险记录表

| 项目 | 内容 |
|---|---|
| 清单状态 | 已维护至 M6 最终交付（2026-12-20） |
| 维护人 | @Yuting-ing |
| 创建日期 | 2026-12-16 |
| 关联里程碑 | M1～M6（2026-12-20 最终交付复核） |

## 风险等级规则

- 高：可能导致阶段目标或演示失败，需要负责人立即跟踪并准备备用方案。
- 中：可能影响进度或质量，需要定期复查。
- 低：影响有限，保持监控即可。

## 初始风险

| 编号 | 风险描述 | 潜在影响 | 概率 | 等级 | 应对措施 | 负责人 | 复查/触发时间 | 状态 | 关联 Issue |
|---|---|---|---|---|---|---|---|---|---|
| R-001 | 缺少可用标注数据 | 模型无法训练或精度不足 | 高 | 高 | 优先寻找公开数据集和已有成果；缩小类别范围；准备小规模试标方案；设置公开数据或试标备用路线 | @Yuting-ing | 2026-12-17 | 开放 | [Issue #17](https://github.com/Yuting-ing/crop-intelligent-agent/issues/17) |
| R-002 | 只有普通 RGB 影像 | 分类效果有限，难以计算真实面积 | 中 | 高 | 尽量获取多光谱 GeoTIFF；明确演示限制；记录比例尺和分辨率；面积结果注明估算性质 | @Yuting-ing | 2026-12-17 | 开放 | [Issue #18](https://github.com/Yuting-ing/crop-intelligent-agent/issues/18) |
| R-003 | 影像分辨率不足 | 小地块混合像元严重，分类和面积误差大 | 中 | 高 | 明确最小可识别地块；选择较大连片作物；输出置信度和局限性 | @Yuting-ing | 2026-12-17 | 开放 | [Issue #19](https://github.com/Yuting-ing/crop-intelligent-agent/issues/19) |
| R-004 | 坐标系或地理参考错误 | 面积计算错误或结果不可比 | 中 | 高 | 面积计算前强制重投影与校验；增加单元测试和人工复核；保存检查记录 | @Yuting-ing | 2026-12-27 | 开放 | [Issue #20](https://github.com/Yuting-ing/crop-intelligent-agent/issues/20) |
| R-005 | 知识图谱范围失控 | 一个月内无法完成知识整理与审核 | 中 | 中 | 限定一个地区、3～4 类作物、约 100 条经审核知识；设置范围冻结 | @Yuting-ing | 2026-12-18 | 开放 | [Issue #21](https://github.com/Yuting-ing/crop-intelligent-agent/issues/21) |
| R-006 | 大模型编造结果 | 面积、统计或知识回答不可信 | 中 | 高 | 面积和统计只来自工具计算；知识回答附带图谱依据；使用固定查询模板和结果校验 | @Yuting-ing | 2027-01-03 | 开放 | [Issue #22](https://github.com/Yuting-ing/crop-intelligent-agent/issues/22) |
| R-007 | 前端和部署耗时挤压算法与测试时间 | 核心功能延期或演示准备不足 | 中 | 中 | 首版确定 Web 优先；使用成熟地图和图表组件；不做双端完整开发；提前确定演示环境 | @Yuting-ing | 2026-12-19 | 开放 | [Issue #23](https://github.com/Yuting-ing/crop-intelligent-agent/issues/23) |
| R-008 | 需求中途扩张 | 延期、返工或无法按期冻结 | 高 | 高 | 阶段一冻结核心范围；新增需求进入变更清单，由项目负责人评审后纳入后续版本 | @Yuting-ing | 2026-12-20 | 开放 | [Issue #24](https://github.com/Yuting-ing/crop-intelligent-agent/issues/24) |
| R-009 | 演示环境不稳定 | 现场无法展示完整流程 | 中 | 高 | 准备本地版本、离线 Mock/template、本地交付包、备用截图和演示脚本；完成连续稳定性验证与现场口径彩排 | @Yuting-ing | 2026-12-20 | 已关闭（2026-12-20） | [Issue #25](https://github.com/Yuting-ing/crop-intelligent-agent/issues/25) |
| R-010 | 大模型 API 网络、额度或成本不可控 | 工具调用失败或预算超支 | 中 | 中 | 验证网络和接口能力；估算单次任务成本；设置调用上限；准备备用模型或本地方案 | @Yuting-ing | 2026-12-17 | 开放 | [Issue #26](https://github.com/Yuting-ing/crop-intelligent-agent/issues/26) |
| R-011 | 团队成员未及时确定，责任不清 | 任务无人负责、评审延迟、阶段一无法冻结 | 高 | 高 | 尽快确认角色与模块负责人；每个 P0 任务至少有负责人和备份人；在看板和清单中显式标记待定项 | @Yuting-ing | 2026-12-18 | 开放 | [Issue #27](https://github.com/Yuting-ing/crop-intelligent-agent/issues/27) |
| R-012 | 阶段一结束时仍无可用数据或标注来源 | 阶段一无法通过，后续开发受阻 | 中 | 高 | 在 12 月 20 日前完成数据和标注盘点；准备公开数据集或小规模试标备用方案，并明确负责人和交付时间 | @Yuting-ing | 2026-12-20 | 开放 | [Issue #28](https://github.com/Yuting-ing/crop-intelligent-agent/issues/28) |

## R-009 关闭记录（2026-12-20）

- **关闭原因**：演示环境稳定性风险已通过连续稳定性验证、发布候选回归和最终彩排闭环；离线 Mock、template 备用路径、本地交付包、备用截图和演示脚本均已就绪。
- **证据**：
  - M5-02：template 10/10、Mock 10/10，0 外部请求、0 JS 异常；
  - M6-01：发布候选再次完成 template 10/10、Mock 10/10；
  - M6-02：Mock 完整流程、刷新恢复、template 备用流程和 4 个文件下载全部通过；
  - 备用截图 [Mock 结果](../10-reviews/assets/m6_02_mock_results.jpg)、[Template 结果](../10-reviews/assets/m6_02_template_results.jpg)；
  - 本地演示备份包 `outputs/release/mvp-v1.0/demo_backup/`。
- **复查日期**：2026-12-20；
- **关联 Issue**：[Issue #25](https://github.com/Yuting-ing/crop-intelligent-agent/issues/25)（已关闭）；
- **详细记录**：[M6-02 彩排与最终交付记录](../10-reviews/M6_02_REHEARSAL_AND_FINAL_DELIVERY.md)。
## 跟踪说明

- 每周或每个阶段评审时复查风险状态。
- 高风险项应同时建立 GitHub Issue，并关联相应里程碑。
- 风险关闭时写明关闭原因和证据，不直接删除记录。
