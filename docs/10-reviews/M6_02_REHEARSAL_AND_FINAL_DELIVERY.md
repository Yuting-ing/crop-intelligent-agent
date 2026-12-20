# M6-02：演示彩排与最终交付记录

| 项目 | 内容 |
|---|---|
| 任务 | M6-02 演示彩排与最终交付 |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成（项目最终交付） |
| 交付版本 | `mvp-v1.0`（`170bb0e`，M6-01 发布） |
| Release | [mvp-v1.0](https://github.com/Yuting-ing/crop-intelligent-agent/releases/tag/mvp-v1.0) |
| 彩排结果 | `outputs/m6_02_rehearsal_results.json`（本地忽略） |
| 最终演示脚本 | [M6_02_FINAL_DEMO_SCRIPT.md](./M6_02_FINAL_DEMO_SCRIPT.md) |
| 本地演示备份包 | `outputs/release/mvp-v1.0/demo_backup/`（本地忽略） |
| M6 交接清单 | [M6_HANDOFF_CHECKLIST.md](./M6_HANDOFF_CHECKLIST.md) |
| M6-01 冻结记录 | [M6_01_RELEASE_FREEZE_RECORD.md](./M6_01_RELEASE_FREEZE_RECORD.md) |

> **最终交付定位：** 本项目以 `mvp-v1.0` 作为**流程演示 MVP** 交付；M1～M6 全部完成。模型精度未达到阶段一初定目标，相关偏差在 README、Release Notes、页面、报告和限制文档中持续保留，不构成正式农业分类或面积统计系统。

## 1. 彩排环境

- 应用代码与 `mvp-v1.0`（`170bb0e`）一致；M6-02 仅补充交付记录、演示脚本、备用截图和风险关闭，不修改业务代码；
- 真实 1024×1024 样本 `shihezi_20260711_t45tvk_1024` 和模型 `rf_v1_20261218`；
- 未配置 `LLM_API_KEY`；
- Chrome 157 无头模式，1440×1000 视口；
- 使用隔离实例 `127.0.0.1:8034` 和临时 DB/结果/缓存，避免干扰现有 `8000` 服务；
- 彩排脚本同步验证页面状态、Mock 流程、刷新恢复、template 流程、4 个文件下载、网络请求和浏览器错误。

## 2. 彩排结果

### 2.1 初始页面

| 检查项 | 结果 |
|---|---|
| 限制提示 | 可见，包含 `inferred_reference_only` |
| 固定样本 | `shihezi_20260711_t45tvk_1024` 默认选中 |
| RGB/NDVI 预览 | 均已加载 |
| 健康状态 | 服务正常、模型已就绪、Mock 可用（未配置 Key） |

### 2.2 Mock 完整演示流程

| 检查项 | 结果 |
|---|---|
| 任务 ID | `task_20261220_215838_a5fe` |
| 报告模式 | `生成模式：mock` |
| 页面端到端（含首次模型加载） | 6.807s |
| 分类结果 | 掩膜 Canvas 已着色，面积表 4 行，柱状图 3 根柱 |
| 报告 | 包含限制说明，报告长度有效 |
| 分类掩膜 PNG | 200，image/png，attachment，129,407 bytes |
| 面积表 CSV | 200，text/csv; charset=utf-8，attachment，158 bytes |
| 报告 Markdown | 200，text/markdown; charset=utf-8，attachment，1,424 bytes |
| 任务快照 task.json | 200，application/json; charset=utf-8，attachment，3,133 bytes |

Mock 结果截图：

![Mock 完整演示结果](./assets/m6_02_mock_results.jpg)

### 2.3 刷新恢复

- 刷新后自动恢复任务 `task_20261220_215838_a5fe`；
- 结果区、Mock 报告、4 行面积表、3 根柱状图和掩膜 Canvas 均恢复；
- 未创建新任务，未启动额外 Worker。

### 2.4 Template 备用流程

| 检查项 | 结果 |
|---|---|
| 任务 ID | `task_20261220_215845_3c5a`（与 Mock 任务不同） |
| 报告模式 | `生成模式：template` |
| 页面端到端 | 3.4505s |
| 结果检查 | 掩膜、面积表、柱状图、限制说明和 4 个下载链接全部有效 |

Template 备用结果截图：

![Template 备用结果](./assets/m6_02_template_results.jpg)

### 2.5 安全与稳定性

- 外部网络请求：0
- JavaScript 运行时异常：0
- 浏览器控制台错误：0
- 页面与本地资产路径未出现 API Key、账号、令牌或 `.env` 内容。

## 3. 备用方案与最终演示材料

- 演示脚本：[M6_02_FINAL_DEMO_SCRIPT.md](./M6_02_FINAL_DEMO_SCRIPT.md)，包含 5～8 分钟完整流程、3 分钟精简流程、常见追问和故障备用方案；
- 备用截图：
  - [Mock 完整结果](./assets/m6_02_mock_results.jpg)
  - [Template 备用结果](./assets/m6_02_template_results.jpg)
- 本地交付包：`outputs/release/mvp-v1.0/`，包含样本/模型副本、`SHA256SUMS.txt`、`RESTORE.md`、`RELEASE_NOTES.md` 和发布候选 10+10 回归结果；
- 本地演示备份包：`outputs/release/mvp-v1.0/demo_backup/`，包含本次彩排结果 JSON、演示脚本副本和两张结果截图；
- 现场演示默认使用 Mock 离线路径，template 作为确定性备用，不依赖 DeepSeek Key 或外部网络。

## 4. 最终交付检查

| 检查项 | 结果 |
|---|---|
| 交付版本 | `mvp-v1.0`（`170bb0e`）已打 tag 并发布 GitHub Release |
| 代码与文档 | README、部署指南、限制文档、M5/M6 评审与记录齐全 |
| 自动化测试 | 61 项通过 |
| 智能体离线指令 | 20/20 |
| 连续稳定性 | template 10/10、Mock 10/10；发布候选 10+10 回归通过 |
| 彩排 | Mock + 刷新恢复 + template + 4 文件下载全部通过 |
| 备用方案 | 本地交付包、离线 Mock/template、备用截图和演示脚本就绪 |
| 安全 | 无 API Key/令牌/大文件进入 Git；模型/样本仅保存在本地交付包和备份 |
| 风险关闭 | Issue #25 已关闭，R-009 已同步更新到风险记录表 |

## 5. 风险关闭

- R-009 / Issue #25：演示环境不稳定导致现场无法展示；
- 关闭日期：2026-12-20；
- 关闭原因：M5-02 已取得 template 10/10、Mock 10/10 稳定性；M6-01 发布候选再次完成 10+10 回归；M6-02 完成现场口径彩排，Mock、刷新恢复、template 和 4 个下载端点均通过；本地交付包、备用截图和演示脚本已就绪；
- 证据：[M5-02 记录](./M5_02_STABILITY_AND_DEFECT_RECORD.md)、[M6-01 记录](./M6_01_RELEASE_FREEZE_RECORD.md)、本文档及两张备用截图；
- 复查日期：2026-12-20；同步更新 [风险记录表](../08-risks/RISK_REGISTER.md)。

> 模型精度偏差、无 DeepSeek Key、单机单进程、无历史列表和知识图谱未建设属于已登记的范围/质量限制，不属于 R-009 演示环境风险，继续保留在 [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)。

## 6. 项目最终状态

- M1～M6 全部完成并形成评审/交付记录；
- 交付版本：`mvp-v1.0`（[Release](https://github.com/Yuting-ing/crop-intelligent-agent/releases/tag/mvp-v1.0)）；
- 代码入口：`python -X utf8 app.py` → `http://127.0.0.1:8000/`；
- 当前为流程演示 MVP：固定样本、固定模型、单机单进程，模型精度未达标，不能作为正式农业分类或面积统计；
- 后续版本可按 [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md) 中的路线补充真实标注、专家复核、多时相、红边/短波红外、空间模型和生产部署能力。

## 7. 最终交付链接

- [GitHub Release mvp-v1.0](https://github.com/Yuting-ing/crop-intelligent-agent/releases/tag/mvp-v1.0)
- [README.md](../../README.md)
- [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)
- [M6-02 最终演示脚本](./M6_02_FINAL_DEMO_SCRIPT.md)
- [M6-01 冻结记录](./M6_01_RELEASE_FREEZE_RECORD.md)
- [M6 交接清单](./M6_HANDOFF_CHECKLIST.md)
- [M5 评审记录](./M5_REVIEW_RECORD.md)