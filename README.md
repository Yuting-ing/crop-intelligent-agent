# 农作物智能体开发（简易 Web 版 MVP）

面向农业遥感场景的简易 Web 网页版 MVP：首版聚焦**新疆石河子—玛纳斯固定区域、单期 Sentinel-2 L2A 影像**的作物分类流程演示，覆盖样本浏览、任务提交、分类掩膜、面积统计、报告和文件下载。知识图谱作为后续扩展，不纳入首版。

> **⚠️ 重要限制（请先阅读）**
>
> - 当前标注是推断参考标注（`inferred_reference_only`），由单人自标自核，**不是地面真值**；
> - `rf_v1_20261218` 固定测试集（`p04`、`p14`）mIoU **0.4226**、棉花 F1 **0.3947**、玉米 F1 **0.2990**，未达到阶段一初定目标；玉米面积误差 **62.06%**；
> - 当前结果只用于流程验证和演示，**不能作为正式作物分类精度或农业面积统计依据**；
> - 完整限制、指标偏差和范围边界见 [限制与已知问题](./docs/01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)。

## 当前状态

| 里程碑 | 状态 | 说明 |
|---|---|---|
| M1 需求与技术方案冻结 | ✅ 已完成 | 2026-12-17 冻结（`stage-1-frozen`） |
| M2 离线核心流程跑通 | ✅ 已完成 | 随机森林基线、面积工具、固定测试集评估；精度目标未达标，已登记偏差 |
| M3 API 端到端流程跑通 | ✅ 已完成 | 9 个冻结端点、SQLite、单进程 Worker、DeepSeek/Mock 适配、20 条智能体指令 |
| M4 可演示系统 | ✅ 已完成 | 页面、结果/报告展示、一键本地启动、浏览器端到端联调 |
| M5 达到 MVP 验收标准 | ✅ M5 评审通过 | M5-01～M5-03 完成；流程演示 MVP 工程与文档验收通过；模型精度偏差保留；已交接 M6 |
| M6 项目交付 | ✅ 已完成 | `mvp-v1.0` 已发布；演示彩排、备用截图/本地交付包、演示脚本和最终交付记录完成 |

当前自动化与实测摘要：

| 项目 | 当前结果 |
|---|---|
| 全仓库自动化测试 | **61 项通过**（`python -X utf8 -m unittest discover -s tests -q`） |
| 固定测试集模型指标 | mIoU `0.4226`、棉花 F1 `0.3947`、玉米 F1 `0.2990`（未达初定目标，保留偏差） |
| 纯面积计算 | 已知矩形误差 `0.0%`（目标 `<1%`）；面积合计一致 |
| 智能体离线验收 | 20/20 固定指令通过（10 ready + 10 clarification） |
| 1024×1024 本地处理 p95 | `3.2150s`（template，目标 ≤10s） |
| 页面首次可操作 p95 | `119.32ms`（目标 ≤3s） |
| Mock 页面端到端 p95 | `3.6105s`（目标 ≤10s） |
| 连续稳定性 | template **10/10**、Mock **10/10**；20 个唯一任务 ID，0 外部请求，0 JS 异常 |
| 新用户视角自测 | 3/3 通过（开发者按新用户视角自测） |

详细证据：[M5-01 验收指标与性能测试报告](./docs/10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md)、[M5-02 离线 Mock 稳定性与缺陷记录](./docs/10-reviews/M5_02_STABILITY_AND_DEFECT_RECORD.md)、[M5-03 README 与限制说明记录](./docs/10-reviews/M5_03_README_AND_LIMITATIONS_RECORD.md)、[M5 评审记录](./docs/10-reviews/M5_REVIEW_RECORD.md)、[M6 交接清单](./docs/10-reviews/M6_HANDOFF_CHECKLIST.md)。

当前 Release：[mvp-v1.0](https://github.com/Yuting-ing/crop-intelligent-agent/releases/tag/mvp-v1.0)（M6-01 冻结版本）。最终交付：[M6-02 彩排与最终交付记录](./docs/10-reviews/M6_02_REHEARSAL_AND_FINAL_DELIVERY.md)、[M6-02 最终演示脚本](./docs/10-reviews/M6_02_FINAL_DEMO_SCRIPT.md)。

## 快速启动

### 1. 检查环境与本地数据

- Windows 10/11 + PowerShell；
- Python 3.8+（当前环境为 Python 3.8.5）；
- 依赖：Flask、jsonschema、NumPy、Pillow、scikit-learn、joblib、requests、Matplotlib、tifffile；
- 大样本和模型权重不提交普通 Git，启动前必须存在于本机：

```text
data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024.npz
data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_rgb.png
data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_ndvi.png
models/rf/v1_20261218/model.joblib
models/rf/v1_20261218/feature_schema.json
models/rf/v1_20261218/model_meta.json
```

在仓库根目录快速检查：

```powershell
$paths = @(
  'data\samples\pilot\source\shihezi_20260711_T45TVK_r8c2_1024.npz',
  'data\samples\pilot\source\shihezi_20260711_T45TVK_r8c2_1024_rgb.png',
  'data\samples\pilot\source\shihezi_20260711_T45TVK_r8c2_1024_ndvi.png',
  'models\rf\v1_20261218\model.joblib',
  'models\rf\v1_20261218\feature_schema.json',
  'models\rf\v1_20261218\model_meta.json'
)
$paths | ForEach-Object { "$_ = $(Test-Path -LiteralPath $_)" }
```

以上应全部为 `True`。缺少样本或模型时，页面会显示“服务降级/模型未就绪”并禁用提交。

### 2. 启动本地服务

```powershell
cd C:\Users\DELL\Desktop\农作物智能体开发
python -X utf8 app.py
```

正常输出包含：

```text
农作物智能体本地演示：http://127.0.0.1:8000/
提示：未配置 LLM_API_KEY 时，可选择 mock 报告模式进行离线演示。
 * Running on http://127.0.0.1:8000
```

保持该 PowerShell 窗口运行，在浏览器打开：

```text
http://127.0.0.1:8000/
```

停止服务：在运行 `app.py` 的 PowerShell 窗口按 `Ctrl+C`。

如 `8000` 端口被占用，可临时修改端口：

```powershell
$env:CROP_AGENT_PORT = '8012'
python -X utf8 app.py
```

然后访问 `http://127.0.0.1:8012/`。完整部署、演示步骤和常见问题见 [本地部署与演示操作指南](./docs/03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)。

## 页面演示流程

1. 打开首页，确认右上角“服务正常”“模型已就绪”；未配置 Key 时显示“Mock 可用（未配置 Key）”。
2. 查看固定演示样本信息、RGB/NDVI 预览和类别图例。
3. 选择报告模式并点击“提交分析任务”，观察状态徽章、进度条、当前步骤和固定 DAG。
4. 任务完成后查看分类掩膜叠加图、透明度/RGB 底图开关、类别图例、面积汇总/明细表、柱状图和分析报告。
5. 下载掩膜 PNG、面积 CSV、报告 Markdown、`task.json`。
6. 刷新页面可恢复当前标签页最近任务；提交新任务或切换样本会清理旧结果。

报告模式：

| 模式 | 行为 |
|---|---|
| `primary` | 已配置 DeepSeek Key 时优先调用大模型，失败自动降级 Mock；未配置 Key 时走 Mock |
| `mock` | 强制离线 Mock，适合稳定演示 |
| `template` | 使用固定模板报告，不调用大模型 |

API Key 只通过本机环境变量（如 `LLM_API_KEY`）提供；不要写入 README、代码、前端、日志或 Git。当前开发环境未配置 DeepSeek Key，因此 M5 重点验证 Mock 离线兜底；配置 Key 后可自行补测 `primary` 实网路径。

## 当前版本输出

每个成功任务在本地 `outputs/runs/<task_id>/` 生成：

- `segmentation_mask.png`：灰度类别索引掩膜（`0/1/2/255`）；
- `area_result.json`、`area_table.csv`：面积结果和面积表；
- `report.md`：`llm` / `mock` / `template` 报告；
- `task.json`：任务快照、限制说明与结果索引。

页面同时展示分类掩膜叠加图、面积表、柱状图、报告和上述文件下载入口。Web 页面入口为 `GET /`；业务 API 为冻结的 9 个 `/api/v1` 端点，展示层样本预览路由见 [ADR-0001](./docs/06-decisions/ADR-0001-m4-sample-preview-asset-route.md)。

## 验证命令

```powershell
# 健康检查（服务启动后）
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health

# 全仓库测试
python -X utf8 -m unittest discover -s tests -v

# 前端脚本语法
node --check static/js/app.js
```

健康检查正常时 `status=ok`、`model_ready=true`。性能、稳定性和验证脚本见：

- [M5-01 验收指标与性能测试材料](./experiments/20261220-m5-01-acceptance-metrics/README.md)
- [M5-02 离线 Mock 稳定性验证材料](./experiments/20261220-m5-02-mock-stability/README.md)

## 当前范围与限制摘要

- **模型精度未达标**：`rf_v1_20261218` 只作为流程演示基线，不能宣称正式作物分类精度或正式农业面积统计；
- **标签质量**：10 个 256×256 试标瓦片均为推断参考标注，单人自标自核，不是独立复核真值；
- **数据范围**：单时相、单景、固定 1024×1024 演示样本；测试集只有同景 `p04`、`p14`，未验证跨区域/跨日期泛化；
- **系统范围**：单机单进程、单 Worker、本地 SQLite；无登录、多用户、并发扩容、生产级 HTTPS/反向代理；
- **页面范围**：仅支持固定样本和当前标签页最近任务恢复；不提供任意影像上传、历史任务列表或跨标签页恢复；
- **知识图谱**：首版不建设，`POST /api/v1/knowledge/query` 固定返回 `501 KG_NOT_ENABLED`；
- **本地资源**：大样本、157MB 模型权重和运行结果不提交普通 Git；新环境需按文档恢复；
- **外部依赖**：当前未配置 DeepSeek Key；Mock 已连续 10/10 验证，真实 LLM 网络、余额和并发未在 M5 复测。

完整清单见 [限制与已知问题](./docs/01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)。

## 仓库结构

```text
.
├── app.py                         # 本地启动入口（默认 127.0.0.1:8000）
├── templates/index.html           # Web 页面模板
├── static/                        # 原生 CSS/JS（无外部 CDN）
├── src/
│   ├── services/                  # Flask API、工具集、SQLite、单进程 Worker
│   ├── models/                    # 随机森林特征、推理与评估脚本
│   ├── area/                      # 面积计算工具
│   ├── llm/                       # DeepSeek/Mock 适配与报告
│   ├── annotation/                # 标注辅助工具
│   └── demo/                      # M2 端到端演示
├── data/                          # 数据说明与少量可跟踪标注；大样本/原始数据忽略
├── models/                        # 模型目录及说明；权重忽略
├── experiments/                   # 基线、智能体与 M5 指标/稳定性实验材料
├── notebooks/                     # Notebook 演示
├── outputs/                       # 运行结果、任务库、缓存（本地忽略）
├── tests/                         # 自动化测试（当前 61 项）
├── docs/                          # 需求、架构、接口、决策、风险和评审文档
├── .github/                       # Issue/PR 模板与 CODEOWNERS
└── README.md
```

## 文档索引

### 需求、范围与验收

- [限制与已知问题](./docs/01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)
- [简易网页版 MVP 范围](./docs/01-requirements/MVP_SCOPE.md)
- [需求与范围说明](./docs/01-requirements/REQUIREMENTS_SCOPE.md)
- [第 5 步初步验收指标](./docs/01-requirements/STEP5_ACCEPTANCE_METRICS.md)
- [阶段一冻结记录](./docs/10-reviews/STAGE1_FREEZE_RECORD.md)
- [阶段一冻结检查表](./docs/10-reviews/STAGE1_FREEZE_CHECKLIST.md)

### 部署与使用

- [本地部署与演示操作指南](./docs/03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [总体架构](./docs/03-architecture/OVERALL_ARCHITECTURE.md)
- [M5-01 验收指标与性能测试报告](./docs/10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md)
- [M5-02 离线 Mock 稳定性与缺陷记录](./docs/10-reviews/M5_02_STABILITY_AND_DEFECT_RECORD.md)
- [M5-03 README 与限制说明记录](./docs/10-reviews/M5_03_README_AND_LIMITATIONS_RECORD.md)
- [M5 评审记录](./docs/10-reviews/M5_REVIEW_RECORD.md)
- [M6 交接清单](./docs/10-reviews/M6_HANDOFF_CHECKLIST.md)
- [M6-01 版本冻结与 Release 记录](./docs/10-reviews/M6_01_RELEASE_FREEZE_RECORD.md)
- [M6-02 彩排与最终交付记录](./docs/10-reviews/M6_02_REHEARSAL_AND_FINAL_DELIVERY.md)
- [M6-02 最终演示脚本](./docs/10-reviews/M6_02_FINAL_DEMO_SCRIPT.md)

### API 与接口

- [M3 API 与工具冻结契约](./docs/04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [M3 机器契约与 JSON Schema](./docs/04-interfaces/contracts/m3_v1/README.md)
- [API 规范](./docs/04-interfaces/API_SPEC.md)
- [数据格式与命名规范](./docs/04-interfaces/DATA_FORMATS_AND_NAMING.md)
- [ADR-0001：样本预览静态资源路由](./docs/06-decisions/ADR-0001-m4-sample-preview-asset-route.md)

### 数据、模型与标注

- [M2-01 试标瓦片与特征产出](./docs/02-data/M2_TILE_PREPARATION.md)
- [M2 基线报告](./docs/10-reviews/M2_BASELINE_REPORT.md)
- [M2-03 随机森林基线实验记录](./experiments/20261218-rf-baseline/README.md)
- [M2-04 面积计算工具记录](./docs/04-interfaces/M2_04_AREA_CALCULATOR_RECORD.md)
- [M2-06 端到端演示记录](./docs/10-reviews/M2_06_END_TO_END_DEMO_RECORD.md)
- [单人最小标注方案](./docs/05-annotation/SOLO_MINIMAL_ANNOTATION_PLAN.md)
- [第 4 步标注、验证与技术路线](./docs/05-annotation/STEP4_ANNOTATION_VALIDATION_TECH_ROUTE.md)

### 阶段评审与交接

- [M2 评审与 M3 交接记录](./docs/10-reviews/M2_REVIEW_RECORD.md)
- [M3 评审与 M4 交接记录](./docs/10-reviews/M3_REVIEW_RECORD.md)
- [M4 评审与 M5 交接记录](./docs/10-reviews/M4_REVIEW_RECORD.md)
- [M5 交接清单](./docs/10-reviews/M5_HANDOFF_CHECKLIST.md)
- [M5 评审与 M6 交接记录](./docs/10-reviews/M5_REVIEW_RECORD.md)
- [M6 交接清单](./docs/10-reviews/M6_HANDOFF_CHECKLIST.md)
- [M6-01 版本冻结与 Release 记录](./docs/10-reviews/M6_01_RELEASE_FREEZE_RECORD.md)
- [M6-02 彩排与最终交付记录](./docs/10-reviews/M6_02_REHEARSAL_AND_FINAL_DELIVERY.md)
- [M6-02 最终演示脚本](./docs/10-reviews/M6_02_FINAL_DEMO_SCRIPT.md)
- [M3-03 验收报告](./docs/10-reviews/M3_03_ACCEPTANCE_REPORT.md)

### 协作与项目计划

- [贡献与协作流程](./CONTRIBUTING.md)
- [协作底座与仓库规则](./docs/00-collaboration/README.md)
- [任务看板](./docs/00-collaboration/TASK_BOARD.md)
- [一个月任务看板（M1～M6）](./docs/00-collaboration/ONE_MONTH_TASK_BOARD.md)
- [待确认问题清单](./docs/07-open-questions/OPEN_QUESTIONS.md)
- [风险记录表](./docs/08-risks/RISK_REGISTER.md)
- [文档目录说明](./docs/README.md)

### 参考 PDF

- [农作物智能体项目核心知识与分阶段规划.pdf](<./农作物智能体项目核心知识与分阶段规划.pdf>)
- [阶段一 需求确认与技术方案冻结（推进顺序与执行建议）.pdf](<./阶段一 需求确认与技术方案冻结（推进顺序与执行建议）.pdf>)
- [阶段二：数据、分割算法和知识图谱基础建设（MVP 精简版）.pdf](<./阶段二：数据、分割算法和知识图谱基础建设（MVP 精简版）.pdf>)
- [阶段三 工具集、调度程序与后端接口（推进顺序与执行建议）.pdf](<./阶段三 工具集、调度程序与后端接口（推进顺序与执行建议）.pdf>)

## 数据与安全约束

- 不提交 API Key、账号密码、令牌或 `.env` 文件；
- 不把原始遥感影像、大型标注数据、模型权重和批量推理结果直接提交普通 Git；
- 大样本、模型权重和 `outputs/` 保存在本地或经确认的共享存储，并在相关 README 记录来源、授权和恢复方式；
- PR 合并前运行测试和链接检查；所有页面、报告和演示必须保留推断参考标注与演示级精度限制。