# M6 交接清单（由 M5 评审交接）

| 项目 | 内容 |
|---|---|
| 交接方向 | M5 达到 MVP 验收标准 → M6 项目交付 |
| 交接日期 | 2026-12-20 |
| 交接人 / 接收人 | @Yuting-ing / @Yuting-ing |
| 上游评审 | [M5 评审记录](./M5_REVIEW_RECORD.md) |
| 代码基线 | `main` / `bebf3e7`（M5-03 合并后） |
| 当前部署入口 | `python -X utf8 app.py` → `http://127.0.0.1:8000/` |
| 当前状态 | M5 流程演示 MVP 工程/文档验收通过；模型精度偏差保留 |
| 限制说明 | [LIMITATIONS_AND_KNOWN_ISSUES.md](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md) |
| 部署与演示指南 | [LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) |
| 一个月任务看板 | [ONE_MONTH_TASK_BOARD.md](../00-collaboration/ONE_MONTH_TASK_BOARD.md) |

> **交接原则：** M6 的目标是“冻结交付版本、创建 Release、彩排、准备备用方案并完成最终交付”。M6 不重训模型、不修改 `p04`/`p14` 锁定测试集、不新增业务功能或未评审 API；所有 Release Notes、演示和最终汇报必须保留推断参考标注、单人自标自核、单时相和演示级精度限制，不得宣称生产级作物分类或正式农业面积统计。

## 1. M6 输入资产

### 1.1 已交付代码与文档

| 资产 | 路径 | 状态 |
|---|---|---|
| 本地启动入口 | `app.py` | 一键启动、端口校验、启动提示完成 |
| Web 页面 | `templates/index.html`、`static/` | 样本/预览/任务/结果/报告/下载/刷新恢复完成 |
| API 与服务 | `src/services/` | 9 个冻结 `/api/v1` 端点、SQLite、单进程 Worker 稳定 |
| 模型与面积/报告 | `src/models/`、`src/area/`、`src/llm/` | 复用已验证基线，不在 M6 重训或重写 |
| 自动化测试 | `tests/` | 当前 **61 项通过** |
| M5-01 指标报告 | [M5_01_ACCEPTANCE_METRICS_REPORT.md](./M5_01_ACCEPTANCE_METRICS_REPORT.md) | 模型、面积、智能体、性能、UX 实测完成 |
| M5-02 稳定性记录 | [M5_02_STABILITY_AND_DEFECT_RECORD.md](./M5_02_STABILITY_AND_DEFECT_RECORD.md) | template 10/10、Mock 10/10、0 外部请求 |
| M5-03 文档记录 | [M5_03_README_AND_LIMITATIONS_RECORD.md](./M5_03_README_AND_LIMITATIONS_RECORD.md) | README、部署指南、限制说明收口 |
| M5 评审记录 | [M5_REVIEW_RECORD.md](./M5_REVIEW_RECORD.md) | 流程验收通过、精度偏差保留、进入 M6 |
| M6 交接清单 | 本文档 | M6 执行入口 |

### 1.2 本地数据与模型（必须备份，不能依赖 Git）

以下文件被 `.gitignore` 排除，M6-01 冻结前必须确认存在、记录大小/校验和并确认备份位置：

| 资产 | 路径 | 当前大小 |
|---|---|---:|
| 1024×1024 演示样本 | `data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024.npz` | 10,433,917 bytes |
| RGB 预览 | `data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_rgb.png` | 2,179,743 bytes |
| NDVI 预览 | `data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_ndvi.png` | 2,011,600 bytes |
| 固定模型权重 | `models/rf/v1_20261218/model.joblib` | 156,924,541 bytes（约 157MB） |
| 特征配置 | `models/rf/v1_20261218/feature_schema.json` | 1,010 bytes |
| 模型元数据 | `models/rf/v1_20261218/model_meta.json` | 44,207 bytes |

M6-01 必须：

- 计算并记录上述文件 SHA256（不要写入包含密钥的日志）；
- 确认存在独立备份（外置硬盘/网盘/校内共享存储）；
- 验证在项目目录恢复这些文件后 `python -X utf8 app.py` 能启动且 `/api/v1/health` 返回 `status=ok`、`model_ready=true`；
- 不把样本、模型权重、`outputs/runs/` 或 `.env` 提交普通 Git。

## 2. M6 任务与完成标准

### 2.1 M6-01：冻结交付版本并创建 Release

建议发布日期：2027-01-15；Release tag：`mvp-v1.0`（M6-01 已创建）。

必须完成：

1. **冻结代码基线**：
   - 确认 `main` 工作区干净、测试通过；
   - 冻结提交号，创建带注释 tag（如 `mvp-v1.0`）；
   - 不修改 `p04`/`p14` 测试集和模型权重；
2. **发布前回归**：
   - `python -X utf8 -m unittest discover -s tests -v`：全部通过；
   - `node --check static/js/app.js`：通过；
   - README/部署指南/限制文档本地链接检查通过；
   - 启动 `python -X utf8 app.py`，验证 `/api/v1/health` 为 `ok` 且模型就绪；
   - 至少完成 1 次真实页面 Mock 流程和 1 次 template 流程回归；
3. **本地资产与备份核对**：
   - 核对 1.2 节文件存在、大小和 SHA256；
   - 确认备份位置可访问，并写入 M6 交付记录；
4. **创建 GitHub Release**：
   - 关联 tag 和 Release Notes；
   - Release Notes 包含：项目简介、快速启动、固定样本/模型、Mock 演示方式、测试与稳定性摘要、模型精度偏差、已知限制、文档/Release 链接；
   - 明确说明样本和模型权重不进普通 Git，需按 README/指南从本地备份恢复；
   - 不包含 API Key、令牌、账号、原始大影像或批量运行结果；
5. **产出**：
   - Release 链接、最终 tag/commit、发布前检查记录、资产校验和与备份位置记录。

### 2.2 M6-02：演示彩排与最终交付

建议发布日期：2027-01-16。

必须完成：

1. **演示环境准备**：
   - 推荐使用 `python -X utf8 app.py`、`127.0.0.1:8000`；
   - 确认本地样本、模型和浏览器可用；
   - 处理端口冲突（优先换端口或关闭本项目旧进程，不干扰其他服务）；
2. **完整彩排**：
   - 使用 `mock` 模式完整演示：打开页面 → 提交 → 状态轮询 → 分类掩膜/图例 → 面积表/柱状图 → 报告 → 下载；
   - 演示刷新恢复或二次提交，确认不重复创建任务/Worker；
   - 演示 template 模式作为无 LLM 的确定性备用；
   - 如时间允许，用受控故障注入展示错误码/失败步骤，不修改真实样本/模型；
3. **备用方案**：
   - 准备离线 Mock 演示步骤；
   - 准备现场录屏或关键截图备份；
   - 准备第二套本机/端口或备份环境（如可行）；
   - 不把 DeepSeek Key 或实网可用性作为演示的唯一前提；
4. **最终汇报与交付**：
   - 准备最终演示脚本/PPT/口头说明；
   - 汇报必须包含模型指标与偏差：mIoU 0.4226、棉花 F1 0.3947、玉米 F1 0.2990、玉米面积误差 62.06%；
   - 说明推断参考标注、单人自标自核、单时相、同景测试集、固定样本、单机单进程等限制；
   - 交付 Release 链接、README/部署指南/限制说明、备份位置、已知问题；
5. **风险关闭**：
   - 彩排和备份完成后复核 [Issue #25](https://github.com/Yuting-ing/crop-intelligent-agent/issues/25)（R-009 演示环境不稳定）；
   - 若彩排通过且备份到位，按 Issue 模板写明关闭原因、证据和日期，并同步更新 `docs/08-risks/RISK_REGISTER.md`；
   - 若仍有环境风险，保留开放并记录剩余缓解措施，不伪造关闭。

## 3. M6 前的已验证基线

| 项目 | 当前结果 | 证据 |
|---|---|---|
| 自动化测试 | 61 项通过 | `tests/`、M5-03 记录 |
| 智能体离线指令 | 20/20 | M3-03/M5-01 |
| 纯面积计算 | 11 项测试通过；矩形误差 0.0% | M5-01 |
| 固定测试集精度 | mIoU 0.4226、棉花 F1 0.3947、玉米 F1 0.2990（未达标） | M2 基线/M5-01 |
| 256×256 推理 p95 | 0.2220s | M5-01 |
| 1024×1024 template p95 | 3.2150s | M5-01 |
| 页面首次可操作 p95 | 119.32ms | M5-01 |
| Mock 端到端 p95 | 3.6105s | M5-01 |
| 连续稳定性 | template 10/10、Mock 10/10 | M5-02 |
| 外部请求/JS 异常 | 0 / 0 | M5-02 |
| DeepSeek 实网 | 当前未配置 Key，未在 M5 复测 | M5-01/M5-02/限制文档 |

## 4. M6 推荐执行顺序

1. **交付前审计**：确认工作区干净、61 项测试通过、本地资产存在、无密钥/大文件/敏感文件进入 Git；
2. **M6-01 冻结与 Release**：冻结 tag，计算资产 SHA256 与备份位置，创建 Release Notes 并发布；
3. **M6-02 彩排**：按部署指南执行 Mock 完整演示，验证刷新恢复和下载，准备 template 备用路径和录屏/截图备份；
4. **最终汇报**：解释架构、页面、指标、稳定性、已知精度偏差和改进方向；
5. **最终交付与风险闭环**：提供 Release/README/备份/演示材料，按证据关闭或保留 Issue #25，并更新风险记录表。

## 5. M6 交付检查（全部完成）

- [x] M6-01 冻结最终代码基线并创建带注释 tag；
- [x] 发布前 61 项测试、JS 语法、链接检查、健康检查和页面回归通过；
- [x] 本地样本/模型 SHA256、备份位置和恢复验证记录完成；
- [x] GitHub Release 已创建，Release Notes 包含启动方式、Mock 演示和精度限制；
- [x] M6-02 使用 Mock 模式完成一次完整演示彩排，template/Mock 备用路径可用；
- [x] 录屏/截图备用方案和演示脚本/最终汇报准备完成；
- [x] 最终交付材料包含 Release 链接、README、部署指南、限制说明和已知问题；
- [x] Issue #25 与风险记录表按彩排证据关闭或保留并说明原因；
- [x] M6 最终交付与项目收尾完成。

## 6. M6 范围边界与禁止项

- 不重训模型、不修改 `p04`/`p14`、不修改阶段一初定精度目标；
- 不新增任意影像上传、历史任务列表、登录、多用户并发、完整知识图谱等新功能；
- 不修改冻结的 M3 API 契约；如遇阻断缺陷，仅做最小修复并完整回归、更新记录；
- 不把 API Key、令牌、账号、`.env`、原始大影像、模型权重或批量运行结果提交普通 Git/Release；
- 不将流程演示结果或预测面积包装为正式农业分类/统计；
- 不因为交付时间压力而删除不利指标、隐藏偏差或宣称未验证的精度。

## 7. 主要风险与提醒

1. **精度偏差**：`rf_v1` 指标未达标；演示和最终汇报必须主动说明，不能只展示页面截图；
2. **资源本地化**：样本约 10.4MB/预览约 4.2MB/模型约 157MB，均需本地恢复和独立备份；
3. **无 DeepSeek Key**：最终演示默认 Mock，template 备用；不要临场依赖未验证的实网 Key；
4. **端口与环境**：提前检查 `127.0.0.1:8000` 是否被占用，使用 `CROP_AGENT_PORT` 或备份环境；
5. **Issue #25**：演示环境不稳定风险需彩排和录屏/备份后再关闭；
6. **评审口径**：M5 通过的是流程演示 MVP 工程与文档验收，不是模型精度验收。

## 8. 相关文档

- [M5 评审记录](./M5_REVIEW_RECORD.md)
- [M6-01 版本冻结与 Release 记录](./M6_01_RELEASE_FREEZE_RECORD.md)
- [M6-02 彩排与最终交付记录](./M6_02_REHEARSAL_AND_FINAL_DELIVERY.md)
- [M6-02 最终演示脚本](./M6_02_FINAL_DEMO_SCRIPT.md)
- [M5 交接清单](./M5_HANDOFF_CHECKLIST.md)
- [M5-01 验收指标与性能测试报告](./M5_01_ACCEPTANCE_METRICS_REPORT.md)
- [M5-02 离线 Mock 稳定性与缺陷记录](./M5_02_STABILITY_AND_DEFECT_RECORD.md)
- [M5-03 README、启动与限制说明记录](./M5_03_README_AND_LIMITATIONS_RECORD.md)
- [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)
- [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)
- [风险记录表](../08-risks/RISK_REGISTER.md)
- [README.md](../../README.md)