# M5 交接清单（由 M4 评审交接）

| 项目 | 内容 |
|---|---|
| 交接方向 | M4 可演示系统 → M5 达到 MVP 验收标准 |
| 交接日期 | 2026-12-20 |
| 交接人 / 接收人 | @Yuting-ing / @Yuting-ing |
| 上游评审 | [M4 评审记录](./M4_REVIEW_RECORD.md) |
| 代码基线 | `main` / `7f418d5`（M4-03 合并后） |
| 当前部署入口 | `python -X utf8 app.py` → `http://127.0.0.1:8000/` |
| 第 5 步验收指标 | [STEP5_ACCEPTANCE_METRICS.md](../01-requirements/STEP5_ACCEPTANCE_METRICS.md) |
| MVP 范围 | [MVP_SCOPE.md](../01-requirements/MVP_SCOPE.md) |
| 部署与演示指南 | [LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) |
| 一个月任务看板 | [ONE_MONTH_TASK_BOARD.md](../00-collaboration/ONE_MONTH_TASK_BOARD.md) |

> **交接原则：** M5 的目标是“验收、测量、修复阻断缺陷、完善说明”，不是继续扩展功能。M5 不重训模型、不修改 `p04`/`p14` 锁定测试集、不静默降低阶段一初定目标；`rf_v1` 精度未达标必须作为已知偏差如实记录。未配置 DeepSeek Key 时，Mock 离线路径是必须通过的兜底验收路径。

## 1. M5 输入资产

### 1.1 可直接使用的代码与页面

| 资产 | 路径 | 当前状态 |
|---|---|---|
| 本地启动入口 | `app.py` | 默认 `127.0.0.1:8000`，支持 `CROP_AGENT_HOST`/`CROP_AGENT_PORT`，启动参数校验完成 |
| Web 页面模板 | `templates/index.html` | 样本选择、预览、任务状态、结果区、报告和下载入口已完成 |
| 样式与前端脚本 | `static/css/app.css`、`static/js/app.js` | 无外部 CDN；含掩膜 Canvas 配色、面积表/柱状图、安全 Markdown、刷新恢复 |
| Flask API 与任务服务 | `src/services/api.py`、`tools.py`、`worker.py`、`task_store.py` | M3 冻结 9 个 `/api/v1` 端点保持稳定；单进程单 Worker |
| 模型与面积/报告能力 | `src/models/`、`src/area/`、`src/llm/` | 复用 M2/M3 已验证实现，不需要在 M5 重训或重写 |
| 展示层预览路由 | ADR-0001：`/assets/sample-previews/<sample_id>/<rgb\|ndvi>` | 位于 `/api/v1` 之外，仍按白名单只读返回本地 PNG |

### 1.2 本地数据与模型（不提交普通 Git）

| 资产 | 路径 | 说明 |
|---|---|---|
| 1024×1024 演示样本 | `data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024.npz` | 真实 10m 演示样本，本地忽略 |
| RGB/NDVI 预览 | `..._rgb.png`、`..._ndvi.png` | 页面预览和掩膜叠加底图 |
| 固定模型 | `models/rf/v1_20261218/model.joblib` | 约 157MB，本地忽略 |
| 模型配置 | `models/rf/v1_20261218/feature_schema.json`、`model_meta.json` | 模型 ID `rf_v1_20261218` |
| 试标数据与清单 | `data/labels/pilot/`、`data/samples/pilot/tile_manifest.csv` | 用于固定测试集复评与审计，不在 M5 改动 |

### 1.3 已验证的基线证据

| 证据 | 路径 | 当前状态 |
|---|---|---|
| M2 固定测试集基线 | [M2_BASELINE_REPORT.md](./M2_BASELINE_REPORT.md) | mIoU `0.4226`、棉花 F1 `0.3947`、玉米 F1 `0.2990`；同景测试集，精度未达初定目标 |
| M3 智能体验收 | [M3_03_ACCEPTANCE_REPORT.md](./M3_03_ACCEPTANCE_REPORT.md) | 20/20 固定指令；成功/失败/Mock 路径通过；当前环境未配置 DeepSeek Key |
| M4-01 前端记录 | [M4_01_FRONTEND_DISPLAY_RECORD.md](./M4_01_FRONTEND_DISPLAY_RECORD.md) | 样本选择、RGB/NDVI、任务轮询完成 |
| M4-02 结果页面记录 | [M4_02_RESULTS_REPORT_RECORD.md](./M4_02_RESULTS_REPORT_RECORD.md) | 掩膜叠加、面积表/图表、报告、下载完成 |
| M4-03 联调记录 | [M4_03_LOCAL_E2E_RECORD.md](./M4_03_LOCAL_E2E_RECORD.md) | 一键启动、刷新恢复、成功/Mock/失败路径、连续提交通过 |
| 自动化测试 | `tests/`（当前 61 项） | 全部通过；M5 需在修复/文档后回归 |
| 用户操作与演示材料 | [LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) | 已包含操作步骤、演示脚本、常见问题和边界 |
| M5-01 验收指标报告 | [M5_01_ACCEPTANCE_METRICS_REPORT.md](./M5_01_ACCEPTANCE_METRICS_REPORT.md) | 已完成：模型/面积/智能体/性能/UX 实测结果与已知偏差 |
| M5-02 稳定性记录 | [M5_02_STABILITY_AND_DEFECT_RECORD.md](./M5_02_STABILITY_AND_DEFECT_RECORD.md) | 已完成：template 10/10、Mock 10/10、20 个唯一任务 ID、0 外部请求、0 JS 异常 |
| M5-03 文档收口记录 | [M5_03_README_AND_LIMITATIONS_RECORD.md](./M5_03_README_AND_LIMITATIONS_RECORD.md) | 已完成：README、启动指南和限制说明最终收口 |

## 2. M5 任务与验收要求

### 2.1 M5-01 运行第 5 步验收指标与性能测试

M5-01 需要输出一份独立的验收指标报告（建议路径：`docs/10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md`），至少包含：

1. **固定测试集模型指标（已有结果需引用或复算）**：
   - mIoU、背景/棉花/玉米 F1、IoU、混淆矩阵、总体像素准确率；
   - 明确对照阶段一初定目标，并保留“未达标”结论；
   - 锁定测试集必须仍为 `p04`、`p14`，不得用于调参或替换；
2. **纯面积计算指标**：
   - 已知几何图形误差、面积合计一致性、单位换算；
   - 引用 `tests/test_area_calculator.py` 结果，确认误差 `<1%`；
3. **智能体指标**：
   - 20 条固定指令结果、工具选择/JSON/缺参澄清/报告数字一致性；
   - 当前未配置 DeepSeek Key 时，以 Mock/离线结果为主，并在报告中明确实网未复测；
4. **系统性能指标**：
   - 256×256 推理 p95、1024×1024 完整处理 p95；
   - 页面首次加载时间、固定演示端到端 p95、Mock 端到端 p95；
   - 每项写明测试设备、样本、命令、重复次数、p50/p95 和原始记录位置；
5. **用户体验指标**：
   - 新用户视角自测 3/3、完成时间 ≤5 分钟、主要操作 ≤3 步、0 个阻断性错误；
   - 图例、类别名称、面积单位、限制说明全部可见。

### 2.2 M5-02 修复缺陷并验证离线 Mock 稳定性

- 连续执行 10 次默认完整流程：
  - 正常流程成功至少 `9/10`；
  - Mock 离线流程 `10/10`；
- 记录每次任务 ID、开始/结束时间、状态、生成模式、耗时和失败原因（如有）；
- 发现阻断性缺陷时优先修复，修复后重新跑全仓库测试和 10 次稳定性；
- 不可用“重跑直到成功”掩盖失败，失败记录必须保留；
- 当前未配置 DeepSeek Key 时，不把 LLM 实网不可用作为 Mock 验收阻断项；如提供 Key，补充 primary 调用与失败降级记录；
- 关联 GitHub 风险 [Issue #25](https://github.com/Yuting-ing/crop-intelligent-agent/issues/25)（R-009 演示环境不稳定导致现场无法展示）：M5-02 的 10 次稳定性记录作为该风险的验证证据。

### 2.3 M5-03 完成 README、启动说明和限制说明

- 在 README 中提供最终版：
  - 项目简介、当前状态、一键启动命令和访问地址；
  - 本地样本/模型文件检查方法（大文件不入 Git）；
  - Mock 离线演示建议；
  - 固定样本、单时相、单人自标自核、演示级精度和不能作为正式农业统计的显著限制；
  - 自动化测试、健康检查和页面演示入口；
- 保留并链接 [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)；
- 核对 README 中所有命令、路径和输出与实际代码一致；
- M5-03 完成后进入 M5 评审与 M6 交接。

## 3. 当前基线与第 5 步目标的对照

下表为 M5-01 完成后的实测对照；模型和智能体历史值来自 M2/M3，系统性能与 UX 为 M5-01 实测；10 次连续稳定性待 M5-02。

| 指标 | 第 5 步初定目标 | 当前已有实际值 | 当前结论 | M5 待办 |
|---|---:|---:|---|---|
| 固定测试集 mIoU | ≥0.60 | 0.4226 | ❌ 未达到，保留偏差 | 引用/复算并写入 M5-01 报告 |
| 棉花 F1 | ≥0.70 | 0.3947 | ❌ 未达到 | 同上 |
| 玉米 F1 | ≥0.70 | 0.2990 | ❌ 未达到 | 同上 |
| 其他/背景 F1 | ≥0.80 | 0.9167 | ✅ 达到 | 同上 |
| 玉米面积误差（共同有效像元） | 初定 ≤20% | 62.06% | ❌ 未达到 | 同上 |
| 纯面积计算误差 | <1% | 已知矩形测试 0% | ✅ 达到 | 引用 `tests/test_area_calculator.py` |
| 256×256 推理 p95 | ≤2.0s | 0.2220s（M5-01 复测） | ✅ 达到 | 已记录环境与 p95 |
| 1024×1024 完整处理 p95 | ≤10s | 3.2150s（warm；冷启动 warm-up 6.2024s） | ✅ 达到 | M5-01 已完成 |
| 页面首次加载 | ≤3s | 119.32ms（p95） | ✅ 达到 | M5-01 已完成 |
| 固定演示端到端 p95 | ≤15s | 3.6105s（Mock；无 Key，DeepSeek 实网未测） | ✅ Mock 路径达到 | 如提供 Key 补实网记录 |
| Mock 离线端到端 p95 | ≤10s | 3.6105s（p95） | ✅ 达到 | M5-01 已完成 |
| 连续 10 次演示稳定性 | 正常 ≥9/10；Mock 10/10 | template 10/10；Mock 10/10 | ✅ 达到 | M5-02 已完成；Issue #25 可在 M5 评审时关闭 |
| 智能体固定指令 | ≥90%（至少 9/10） | 20/20 历史验收通过 | ✅ 流程验证通过 | 引用并注明当前 Key 状态 |
| 结构化 JSON/工具选择 | ≥95% | Step 2.2 实网验证 JSON/Schema 15/15（当前未配置 Key） | ✅ JSON 历史验证；工具选择待实网复测 | 如配置 Key，M5 补实网工具调用复测 |
| 报告数字一致性 | 100% | M3-02 一致性校验通过 | ✅ 通过 | M5 回归确认 |
| 新用户独立完成 | 3/3 自测 | 3/3（开发者按新用户视角自测） | ✅ 达到 | M5-01 已完成；非独立用户测试 |
| 阻断性错误 | 0 | 0（M5-01 5 次 + M5-02 20 次） | ✅ 达到 | 已复测 |

> 注意：模型精度未达标是已知偏差，不等于网页无法演示。M5-01 必须区分“流程/性能验收”和“模型精度验收”，不能把已知精度偏差改写成达标。

## 4. M5 推荐执行顺序

1. **冻结基线快照**：记录当前 `main` 提交号、61 项测试、M2/M3/M4 既有指标和本地样本/模型校验信息；确认 `p04`/`p14` 不变；
2. **M5-01 指标与性能（已完成）**：固定测试集复算/引用、纯面积、智能体、1024×1024 端到端、首屏和 UX 自测已写入 [M5-01 报告](./M5_01_ACCEPTANCE_METRICS_REPORT.md)；
3. **M5-02 缺陷与稳定性（已完成）**：template 10/10、Mock 10/10，20 个唯一任务 ID、0 外部请求、0 JS 异常；未发现阻断性缺陷；见 [M5-02 记录](./M5_02_STABILITY_AND_DEFECT_RECORD.md)；
4. **M5-03 文档收口（已完成）**：README、启动说明、限制说明和资源恢复说明已更新并完成链接/命令检查，见 [M5-03 记录](./M5_03_README_AND_LIMITATIONS_RECORD.md)；
5. **M5 评审与 M6 交接**：汇总实际指标与目标偏差，决定是否可进入最终交付；不满足项必须明确记录，不得隐藏。

## 5. 常用验证命令

```powershell
# 全仓库测试
python -X utf8 -m unittest discover -s tests -v

# 前端语法
node --check static/js/app.js

# 启动本地服务
python -X utf8 app.py

# 健康检查（服务启动后）
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health

# 固定测试集复评（如 M5 选择复算，不得修改 p04/p14）
python -X utf8 src\models\evaluate_rf_test.py `
  --model-dir models\rf\v1_20261218 `
  --output-dir outputs\m5_eval `
  --summary-json outputs\m5_eval\summary.json `
  --repeats 5
```

M5 性能测量时，应在报告中记录实际设备、是否启用 DeepSeek、是否使用 Mock、每个流程的起止时间和 p50/p95 计算方式；不要只记录单次最快结果。

## 6. M5 需要产出的文件

- `docs/10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md`（或等价 M5-01 验收指标与性能报告）；
- `docs/10-reviews/M5_02_STABILITY_AND_DEFECT_RECORD.md`（10 次稳定性、失败记录与修复回归）；
- 更新后的 `README.md`（启动、资源检查、Mock 和限制说明）；
- `docs/10-reviews/M5_REVIEW_RECORD.md` 与 `docs/10-reviews/M6_HANDOFF_CHECKLIST.md`（M5 完成后）。

## 7. M5 范围边界与禁止项

- 不重训模型、不修改 `p04`/`p14`、不修改阶段一初定目标来掩盖偏差；
- 不在 M5 擅自增加业务功能（任意影像上传、历史任务列表、登录、多用户并发、完整知识图谱等）；
- 不修改冻结的 M3 API 契约；如确需接口变化，先登记 ADR 并走评审；
- 不把 API Key 放入前端、Git、日志、报告或截图中；
- 不把样本、模型权重和批量运行结果提交普通 Git；
- 不宣称正式作物分类精度或正式农业面积统计；
- 完成冻结目标后进入 M6 交付，不在 M5 引入新的精度或范围承诺。

## 8. M5 完成检查（全部完成）

- [x] M5-01 产出验收指标与性能测试报告，包含实际值、目标值、p50/p95 和偏差说明；
- [x] 固定测试集复算/引用完成，`p04`/`p14` 未改动，精度偏差保留；
- [x] 纯面积、智能体、报告一致性、256×256/1024×1024、首屏和端到端性能均有记录；
- [x] M5-02 完成至少 10 次连续 Mock 稳定性验证，Mock 10/10、正常节奏 ≥9/10，并记录缺陷修复；
- [x] M5-03 完成 README、启动说明、资源恢复和限制说明；
- [x] 全仓库测试、JS 语法和页面端到端回归通过；
- [x] M5 评审与 M6 交接完成。

## 9. 相关文档

- [M4 评审记录](./M4_REVIEW_RECORD.md)
- [M5-01 验收指标与性能测试报告](./M5_01_ACCEPTANCE_METRICS_REPORT.md)
- [M5-02 离线 Mock 稳定性与缺陷记录](./M5_02_STABILITY_AND_DEFECT_RECORD.md)
- [M5-03 README、启动与限制说明记录](./M5_03_README_AND_LIMITATIONS_RECORD.md)
- [M5 评审记录](./M5_REVIEW_RECORD.md)
- [M6 交接清单](./M6_HANDOFF_CHECKLIST.md)
- [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)
- [M4-03 本地部署与端到端联调完成记录](./M4_03_LOCAL_E2E_RECORD.md)
- [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [第 5 步初步验收指标](../01-requirements/STEP5_ACCEPTANCE_METRICS.md)
- [简易网页版 MVP 范围](../01-requirements/MVP_SCOPE.md)
- [M2 基线报告](./M2_BASELINE_REPORT.md)
- [M3 评审记录](./M3_REVIEW_RECORD.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)