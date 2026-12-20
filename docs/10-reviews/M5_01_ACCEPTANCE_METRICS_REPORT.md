# M5-01：第 5 步验收指标与性能测试报告

| 项目 | 内容 |
|---|---|
| 任务 | M5-01 运行第 5 步验收指标与性能测试 |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 指标实测完成；已知模型精度偏差保留；10 次稳定性与最终文档待 M5-02/M5-03 |
| 被测量代码基线 | `main` / `d14932e`（M4 评审合并后） |
| 第 5 步验收指标 | [STEP5_ACCEPTANCE_METRICS.md](../01-requirements/STEP5_ACCEPTANCE_METRICS.md) |
| M5 交接清单 | [M5_HANDOFF_CHECKLIST.md](./M5_HANDOFF_CHECKLIST.md) |
| M4 评审记录 | [M4_REVIEW_RECORD.md](./M4_REVIEW_RECORD.md) |
| 汇总结果 | [results.json](../../experiments/20261220-m5-01-acceptance-metrics/results.json) |
| API 耗时脚本 | [measure_api_runtime.py](../../experiments/20261220-m5-01-acceptance-metrics/measure_api_runtime.py) |
| 浏览器耗时脚本 | [measure_browser_runtime.mjs](../../experiments/20261220-m5-01-acceptance-metrics/measure_browser_runtime.mjs) |
| 实验说明 | [README.md](../../experiments/20261220-m5-01-acceptance-metrics/README.md) |
| 本地部署指南 | [LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md) |

> **结论摘要：** M5-01 已完成第 5 步模型、面积、智能体、性能和用户体验指标的实测。本地 1024×1024 template 处理 p95 为 **3.2150s**（目标 ≤10s），Mock 页面端到端 p95 为 **3.6105s**（目标 ≤10s），页面首屏 p95 为 **119.32ms**（目标 ≤3s），256×256 推理 p95 为 **0.2220s**（目标 ≤2s），新用户视角自测 **3/3** 通过。模型精度目标仍未达到：mIoU **0.4226**（目标 ≥0.60）、棉花 F1 **0.3947**（目标 ≥0.70）、玉米 F1 **0.2990**（目标 ≥0.70）；该偏差必须保留，不构成本报告修改目标或测试集的理由。

## 1. 测试环境与方法

### 1.1 环境

| 项目 | 值 |
|---|---|
| 操作系统 | Windows 10（`Windows-10-10.0.26100-SP0`） |
| Python | 3.8.5 |
| CPU | Intel64 Family 6 Model 154 Stepping 3；16 个逻辑处理器 |
| 模型 | `rf_v1_20261218` |
| 演示样本 | `shihezi_20260711_t45tvk_1024`（1024×1024，10m） |
| 浏览器 | Chrome 157.0.8103.79 headless（CDP，1440×1000） |
| DeepSeek Key | **未配置**（只测量本地 template 和离线 Mock 路径） |
| 测量实例 | 为不干扰已在 `127.0.0.1:8000` 运行的外部实例，使用隔离实例 `127.0.0.1:8030`；API、模型和页面代码路径相同，DB/结果/缓存写入临时目录 |

### 1.2 口径

- **模型指标**：锁定测试集 `p04`、`p14`，排除 `255=忽略` 与无效像元；不修改测试集或重新调参；
- **纯面积指标**：合成已知矩形和 100×100 夹具，验证面积误差、合计一致性和单位换算；
- **智能体指标**：使用 Mock 模式运行 20 条固定指令，并运行 M3-03 验收测试；未配置 `LLM_API_KEY`，不发起 DeepSeek 实网计费请求；
- **性能指标**：p50/p95 使用 `numpy.percentile` 线性插值法（浏览器脚本使用同样的线性插值实现）；API 耗时从 `POST /api/v1/tasks` 到终态轮询，排除 1 次 warm-up；
- **浏览器指标**：每次运行前清理浏览器缓存和同源存储；`page_ready_ms` 为页面导航到样本、按钮、RGB/NDVI 预览均可操作；`total_e2e_ms` 为从页面导航到 Mock 结果区、掩膜 Canvas、面积表、柱状图和报告全部可见；
- **稳定性**：10 次连续演示稳定性属于 M5-02，本报告不替代 M5-02 的 10 次记录。

## 2. 固定测试集模型指标

复现命令：

```powershell
python -X utf8 src\models\evaluate_rf_test.py `
  --model-dir models\rf\v1_20261218 `
  --output-dir outputs\m5_eval\rf_fixed_test `
  --summary-json outputs\m5_eval\rf_summary.json `
  --repeats 5
```

复算结果与 M2-03 记录一致：`matches_m2_03_recorded_metrics=true`。

| 指标 | 阶段一初定目标 | M5-01 实测 | 结论 |
|---|---:|---:|---|
| mIoU（0/1/2 平均） | ≥0.60 | **0.4226** | ❌ 未达到 |
| 总体像素准确率 | 辅助指标 | 0.7672 | 记录 |
| 其他/背景 F1 | ≥0.80 | **0.9167** | ✅ 达到 |
| 棉花 F1 | ≥0.70 | **0.3947** | ❌ 未达到 |
| 玉米 F1 | ≥0.70 | **0.2990** | ❌ 未达到 |
| 棉花 IoU | ≥0.50 | 0.2459 | ❌ 未达到 |
| 玉米 IoU | ≥0.50 | 0.1758 | ❌ 未达到 |
| 其他/背景 IoU | 补充报告 | 0.8462 | 记录 |
| macro F1 | 补充报告 | 0.5368 | 记录 |

混淆矩阵（行=参考标签，列=预测标签，标签顺序 `0=其他/背景、1=棉花、2=玉米`）：

```text
[[84569,  5290,  4104],
 [ 2848,  7161,  9983],
 [ 3128,  3844,  4492]]
```

逐测试瓦片指标：

| 瓦片 | mIoU | 棉花 F1 | 玉米 F1 | 背景 F1 | 256×256 端到端 p95 |
|---|---:|---:|---:|---:|---:|
| p04 | 0.4511 | 0.3916 | 0.4397 | 0.9059 | 0.2220s |
| p14 | 0.3823 | 0.3976 | 0.0688 | 0.9265 | 0.1735s |

模型预测面积与参考标注的误差（共同有效像元口径）：

| 类别 | 参考面积 km² | 预测面积 km² | 相对误差 | 结论 |
|---|---:|---:|---:|---|
| 其他/背景 | 9.3963 | 9.0545 | 3.64% | 初定目标 ≤15%；数值接近，但整体模型精度未达标 |
| 棉花 | 1.9992 | 1.6295 | 18.49% | 数值低于 20%，但不能脱离模型精度偏差单独宣称通过 |
| 玉米 | 1.1464 | 1.8579 | **62.06%** | ❌ 明显超过初定 ≤20% |

全掩膜口径下玉米相对误差为 `73.02%`、棉花 `12.68%`、背景 `0.22%`；忽略口径差异见 `results.json` 的 `full_mask_area_comparison`。

> **模型结论：** 除其他/背景 F1 外，核心作物分类与面积误差指标未达到阶段一目标。`rf_v1_20261218` 仍只作为流程演示基线，不能作为真实作物分类器或正式农业面积统计依据。

## 3. 纯面积计算指标

执行 `python -X utf8 -m unittest tests.test_area_calculator -v`：**11 项测试全部通过**。

| 检查 | 结果 |
|---|---|
| 已知 30×30 像元矩形（10m）面积 | 0.090000 km²，期望 0.090000 km²，相对误差 **0.0%**（目标 <1%） |
| 100×100 夹具有效面积 | 0.900000 km²；三类面积合计 0.900000 km² |
| 各类占比合计 | 100.0001%（逐类四舍五入后的舍入差，测试阈值 <0.001 通过） |
| 忽略区域面积 | 0.100000 km²，不参与有效面积和占比 |
| 单位换算 | 1 km² = 100 ha = 1500 mu |
| 错误校验 | 非灰度 PNG、非法像元值、非法像元大小、非法类别映射、尺寸不匹配、空掩膜均有明确错误 |

## 4. 智能体指标

执行：

```powershell
python -X utf8 experiments\20261220-m3-03-agent-test-suite\run_agent_test_suite.py `
  --mode mock `
  --output outputs\m5_eval\agent_results.json

python -X utf8 -m unittest tests.test_m3_03_acceptance -v
```

结果：

| 指标 | 目标 | M5-01 实测 | 结论 |
|---|---:|---:|---|
| 固定测试指令完成率（Mock） | ≥90%（至少 9/10） | **20/20**（10 ready + 10 clarification） | ✅ 流程验证通过 |
| 缺参数/不匹配/不支持拒识 | ≥80% | 10/10 | ✅ 通过 |
| 结构化 JSON/Schema 历史实网验证 | ≥95% | Step 2.2 曾验证 JSON/Schema 15/15 | ✅ 历史验证；本轮未配置 Key，未重跑实网 |
| 报告数字一致性 | 100% | M3-02/M3-03 一致性校验通过，M5 回归通过 | ✅ 通过 |
| Mock 离线兜底 | 3/3 成功 | 20 条指令与页面 Mock 流程均成功 | ✅ 通过 |
| M3-03 验收测试 | 通过 | 4/4 测试通过 | ✅ 通过 |

> 当前环境 `LLM_API_KEY_CONFIGURED=False`。因此本轮不宣称 DeepSeek 实网工具选择、延迟或成本达标；M5-02 如现场提供 Key，应补充实网复测；未配置 Key 时以 Mock 离线路径验收。

## 5. 系统性能指标

### 5.1 256×256 推理性能

固定测试集 `p04`、`p14` 各重复 5 次（不含 PNG 写盘）：

| 瓦片 | 端到端 p50 | 端到端 p95 |
|---|---:|---:|
| p04 | 0.2002s | 0.2220s |
| p14 | 0.1656s | 0.1735s |

最大值 `max_end_to_end_p95_sec = 0.2220s`，低于目标 `≤2.0s`：**通过**。与 M2-03 之前记录的 `0.2009s` 存在正常设备/运行时波动，但均远低于目标。

### 5.2 1024×1024 本地处理性能

使用真实 1024×1024 样本和 `rf_v1_20261218`，通过 `POST /api/v1/tasks` 测量 template 报告模式的完整本地处理（读取样本/特征、推理、掩膜、面积、模板报告与结果写入）。先执行 1 次 warm-up（不计入统计），再执行 5 次：

```powershell
python -X utf8 experiments\20261220-m5-01-acceptance-metrics\measure_api_runtime.py `
  --base-url http://127.0.0.1:8030 `
  --runs 5 `
  --mode template `
  --output outputs\m5_eval\api_runtime_template.json
```

| 项目 | 耗时 |
|---|---:|
| warm-up（冷启动，模型首次加载） | 6.2024s（不计入 p50/p95） |
| 5 次实测 | 3.2008s、3.1578s、3.1920s、3.2185s、3.0307s |
| p50 | **3.1920s** |
| p95 | **3.2150s** |
| min / max | 3.0307s / 3.2185s |
| 目标 | ≤10s |
| 结论 | ✅ 通过 |

### 5.3 页面加载与 Mock 端到端

通过 Chrome DevTools Protocol 在 1440×1000 视口执行 5 次浏览器测量；每次清理浏览器缓存和同源存储后重新打开页面，选择 `mock` 模式并提交，等待结果区、掩膜 Canvas、面积表、柱状图和报告全部可见。兼容性脚本见 [measure_browser_runtime.mjs](../../experiments/20261220-m5-01-acceptance-metrics/measure_browser_runtime.mjs)。

| 指标 | min | p50 | p95 | max | 目标 | 结论 |
|---|---:|---:|---:|---:|---:|---|
| 首次页面可操作（含 RGB/NDVI 预览） | 57.00ms | 61.10ms | **119.32ms** | 131.70ms | ≤3s | ✅ 通过 |
| 点击提交到结果可见 | 3.3667s | 3.3922s | **3.4896s** | 3.5058s | — | 记录 |
| 从打开页面到 Mock 结果完整可见 | 3.4252s | 3.4543s | **3.6105s** | 3.6393s | ≤10s（Mock）/ ≤15s（固定演示） | ✅ Mock 路径通过；实网 DeepSeek 未测量 |

5 次浏览器运行均满足：

- 任务状态为“已完成”，报告模式为 `mock`；
- 面积表 4 行（3 个有效类别 + 忽略行），柱状图 3 根柱；
- 掩膜 Canvas 有像素，采样到 3 种类别颜色；
- 报告包含 `inferred_reference_only` 限制，4 个下载链接均指向有效任务文件地址；
- 浏览器无 JavaScript 异常、无控制台错误。

### 5.4 新用户视角自测

M5-01 按新用户视角完成前 3 次页面自测：

| 运行 | 完成时间 | 主要操作步骤 | 结果 |
|---|---:|---:|---|
| 1 | 3.639s | 2 步（选择模式 → 提交；默认样本已预选，结果自动展示） | ✅ 通过 |
| 2 | 3.425s | 2 步 | ✅ 通过 |
| 3 | 3.495s | 2 步 | ✅ 通过 |
| 汇总 | **3/3** | ≤3 步 | 0 个阻断性错误；限制提示、样本、预览、结果、图表、报告和下载全部可见 |

### 5.5 自动化回归

| 检查 | 命令 | 结果 |
|---|---|---|
| 全仓库测试 | `python -X utf8 -m unittest discover -s tests -q` | **61 passed** |
| 纯面积专项 | `python -X utf8 -m unittest tests.test_area_calculator -v` | 11 passed |
| M3-03 智能体验收 | `python -X utf8 -m unittest tests.test_m3_03_acceptance -v` | 4 passed |
| 页面脚本语法 | `node --check static/js/app.js` | 通过 |
| 浏览器测量脚本语法 | `node --check experiments/20261220-m5-01-acceptance-metrics/measure_browser_runtime.mjs` | 通过 |
## 6. 第 5 步目标达成情况汇总

| 类别 | 目标 | 实测 | 结论 |
|---|---:|---:|---|
| 模型 mIoU | ≥0.60 | 0.4226 | ❌ 未达到，保留偏差 |
| 棉花 F1 | ≥0.70 | 0.3947 | ❌ 未达到，保留偏差 |
| 玉米 F1 | ≥0.70 | 0.2990 | ❌ 未达到，保留偏差 |
| 背景 F1 | ≥0.80 | 0.9167 | ✅ 达到 |
| 纯面积计算误差 | <1% | 0.0% | ✅ 达到 |
| 面积合计一致性 | <0.1% 差异 | 0.9 km² = 0.9 km² | ✅ 达到 |
| 智能体 Mock 指令 | ≥90% | 20/20 | ✅ 通过 |
| 256×256 推理 p95 | ≤2.0s | 0.2220s | ✅ 达到 |
| 1024×1024 本地处理 p95 | ≤10s | 3.2150s | ✅ 达到 |
| 页面首次加载 p95 | ≤3s | 0.1193s | ✅ 达到 |
| Mock 端到端 p95 | ≤10s | 3.6105s | ✅ 达到 |
| 固定演示端到端 p95 | ≤15s | 3.6105s（Mock） | ✅ Mock 路径达到；DeepSeek 实网未测 |
| 新用户自测 | 3/3 | 3/3 | ✅ 达到 |
| 10 次连续演示稳定性 | 正常 ≥9/10；Mock 10/10 | 待 M5-02 | ⏳ 未在 M5-01 中完成 |
| README/启动/限制最终收口 | 完成 | 待 M5-03 | ⏳ 未在 M5-01 中完成 |

## 7. 已知偏差与限制

1. **模型精度未达标**：mIoU 0.4226、棉花 F1 0.3947、玉米 F1 0.2990、玉米面积误差 62.06%，不得宣称正式作物分类精度或正式农业面积统计；M5 不修改锁定测试集、不静默降低目标。
2. **标签为推断参考**：所有模型指标基于 `inferred_reference_only` 标注，不是地面真值；结果仅作流程验证。
3. **DeepSeek 实网路径未复测**：当前未配置 `LLM_API_KEY`；本轮只测量 template 与 Mock 离线路径。历史 Step 2.2 的 JSON/Schema 15/15 仅作为历史验证记录，不代表 M5 重新完成实网验收。
4. **性能结果依赖本地环境**：1024×1024 和页面时间是在本机 Windows/Python 3.8.5/Chrome 157 环境下测得；外部环境或冷启动可能不同。本报告单独记录了冷启动 warm-up 6.2024s。
5. **稳定性尚未闭环**：10 次连续演示稳定性属于 M5-02，必须在下一任务中单独执行并保留失败记录。
6. **单机范围**：无多用户、并发扩容、生产级部署；测量实例为避免干扰现有 8000 服务而使用独立端口与隔离状态目录，代码路径相同。

## 8. 复现入口

完整命令和脚本说明见 [实验材料 README](../../experiments/20261220-m5-01-acceptance-metrics/README.md) 及 [results.json](../../experiments/20261220-m5-01-acceptance-metrics/results.json)。原始运行产物位于本地忽略目录 `outputs/m5_eval/`。

```powershell
# 全仓库测试（当前 61 项）
python -X utf8 -m unittest discover -s tests -v

# 固定测试集复评
python -X utf8 src\models\evaluate_rf_test.py --repeats 5

# 页面/前端语法
node --check static/js/app.js
```

## 9. 相关文档

- [M5 交接清单](./M5_HANDOFF_CHECKLIST.md)
- [M4 评审记录](./M4_REVIEW_RECORD.md)
- [M2 基线报告](./M2_BASELINE_REPORT.md)
- [M3-03 验收报告](./M3_03_ACCEPTANCE_REPORT.md)
- [第 5 步初步验收指标](../01-requirements/STEP5_ACCEPTANCE_METRICS.md)
- [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [实验脚本与汇总结果](../../experiments/20261220-m5-01-acceptance-metrics/README.md)