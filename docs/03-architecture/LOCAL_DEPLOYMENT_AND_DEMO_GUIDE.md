# 本地部署与演示操作指南（M5 MVP 验收版）

| 项目 | 内容 |
|---|---|
| 适用版本 | M5 达到 MVP 验收标准版（M5-01～M5-03 文档收口） |
| 运行地址 | `http://127.0.0.1:8000/` |
| 启动入口 | `python -X utf8 app.py` |
| 负责人 | @Yuting-ing |
| 更新日期 | 2026-12-20 |
| 状态 | 已确认（M5-03） |

> 本指南用于在本机启动并演示简易网页版 MVP。当前系统只支持 1 个固定演示样本，不提供任意影像上传、用户登录、历史任务列表或正式农业统计能力。
>
> 当前验证状态：61 项自动化测试通过；template 10/10、Mock 10/10 连续稳定；1024×1024 template 处理 p95 3.2150s、页面首屏 p95 119.32ms、Mock 端到端 p95 3.6105s；模型精度偏差仍保留，详见 [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)。

## 1. 运行前检查

### 1.1 环境

- Windows 10/11 + PowerShell；
- Python 3.8+（当前开发环境为 Python 3.8.5）；
- 常用依赖：Flask、jsonschema、NumPy、Pillow、scikit-learn、joblib、requests、Matplotlib、tifffile；
- 浏览器：Chrome 或 Edge（页面不需要外部 CDN，也不需要 Node 构建）。

### 1.2 本地数据与模型文件

以下文件体积较大，按项目约定不提交普通 Git，启动前必须存在于本机：

```text
data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024.npz
data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_rgb.png
data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_ndvi.png
models/rf/v1_20261218/model.joblib
models/rf/v1_20261218/feature_schema.json
models/rf/v1_20261218/model_meta.json
```

在仓库根目录执行：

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

以上结果应全部为 `True`。缺少样本或模型时，页面健康检查会显示“服务降级/模型未就绪”，提交按钮会禁用。

### 1.3 DeepSeek Key（可选）

- 不配置 `LLM_API_KEY` 也可以完成完整离线演示：选择 `mock` 报告模式即可；
- 已配置 Key 时，`primary` 模式会优先调用 DeepSeek，失败时按既有逻辑自动降级 Mock；
- API Key 只保存在本机环境变量中，不写入前端、Git、日志或报告。

## 2. 一键启动

在仓库根目录打开 PowerShell：

```powershell
cd C:\Users\DELL\Desktop\农作物智能体开发
python -X utf8 app.py
```

正常情况下终端会显示：

```text
农作物智能体本地演示：http://127.0.0.1:8000/
提示：未配置 LLM_API_KEY 时，可选择 mock 报告模式进行离线演示。
 * Running on http://127.0.0.1:8000
```

保持该 PowerShell 窗口不要关闭，在浏览器打开：

```text
http://127.0.0.1:8000/
```

停止服务：在运行 `app.py` 的 PowerShell 窗口按 `Ctrl+C`。

### 修改监听地址或端口

默认监听 `127.0.0.1:8000`。如端口被占用，可在启动前临时设置：

```powershell
$env:CROP_AGENT_PORT = '8012'
python -X utf8 app.py
```

此时访问 `http://127.0.0.1:8012/`。如需仅本机访问，保持 `CROP_AGENT_HOST=127.0.0.1` 即可。

## 3. 页面操作说明

1. 打开首页后，确认右上角状态为“服务正常”“模型已就绪”；未配置 Key 时显示“Mock 可用（未配置 Key）”。
2. 选择固定演示样本，确认样本 ID、区域、日期、坐标系、分辨率和 RGB/NDVI 预览正常显示。
3. 选择报告模式：
   - `primary`：有 DeepSeek Key 时优先调用大模型，失败自动降级 Mock；
   - `mock`：强制离线 Mock，适合稳定演示；
   - `template`：使用固定模板报告，不调用大模型。
4. 点击“提交分析任务”，观察状态徽章、进度条、当前步骤和固定 DAG 步骤。任务运行期间样本选择、报告模式和提交按钮会锁定，重复点击不会创建多个任务。
5. 任务成功后，下方自动展开“分类结果与分析报告”区域：
   - 分类掩膜叠加图、透明度滑块、RGB 底图开关和类别图例；
   - 有效面积、忽略面积、像元大小等汇总；
   - 面积明细表和有效类别占比柱状图；
   - 报告正文和 `llm`/`mock`/`template` 生成模式；
   - 掩膜 PNG、面积 CSV、报告 Markdown、`task.json` 下载入口。
6. 页面会记住当前标签页最近一次任务。运行中或完成后刷新页面，页面会自动恢复任务状态并继续轮询或重新加载结果；刷新不会创建新任务，也不会启动新的 Worker。
7. 失败时，状态徽章显示“失败”，红色错误框展示 `error.code` 和 `error.message`，失败的 DAG 步骤会标红，提交按钮恢复可用，可修正问题后重新提交。

## 4. 现场演示步骤（约 5～8 分钟）

### 演示前

1. 确认没有其他服务占用 `8000` 端口；如本项目已在运行，可直接复用现有页面，或按第 2 节改用其他端口；
2. 按第 1.2 节确认样本与模型文件存在；
3. 运行测试确认环境正常：

```powershell
python -X utf8 -m unittest discover -s tests -v
node --check static/js/app.js
```

4. 启动服务：`python -X utf8 app.py`；
5. 浏览器打开 `http://127.0.0.1:8000/`，建议使用 1440 宽窗口或全屏。

### 演示流程

1. **展示边界**：指出页面顶部“推断参考标注、演示级精度、不能作为正式农业统计”的提示。
2. **展示样本**：说明固定区域、单期 Sentinel-2 样本、RGB/NDVI 预览和类别图例。
3. **运行 Mock 任务**：报告模式选择 `mock`，点击“提交分析任务”，说明状态轮询、进度和固定 DAG。
4. **展示结果**：任务完成后依次展示掩膜叠加图、面积表、柱状图、报告和生成模式 `mock`。
5. **展示交互与下载**：拖动透明度滑块、切换 RGB 底图，打开一个或两个下载文件。
6. **展示刷新恢复**：刷新页面，说明页面会自动恢复最近任务结果或继续轮询；不重复创建任务。
7. **说明失败处理**：如评审需要失败路径，使用受控故障注入测试环境演示，不要修改真实样本或模型文件。页面会显示错误码、错误消息和失败步骤。
8. **结束演示**：回到 PowerShell 按 `Ctrl+C` 停止服务。

## 5. 常见问题

| 现象 | 处理 |
|---|---|
| 页面显示“无法连接本地 API” | 确认 `python -X utf8 app.py` 仍在运行，且访问端口与启动端口一致 |
| 启动时报端口被占用 | 用 `Get-NetTCPConnection -LocalPort 8000` 查看占用进程，或设置 `CROP_AGENT_PORT` 换端口 |
| 页面显示“模型未就绪”、提交按钮禁用 | 检查 `models/rf/v1_20261218/` 下 3 个文件是否存在 |
| RGB/NDVI 预览失败 | 检查 `data/samples/pilot/source/` 下对应 `_rgb.png`、`_ndvi.png` 是否存在 |
| 报告不是 LLM 生成 | 未配置 `LLM_API_KEY` 或调用失败时会自动使用 Mock；也可手动选择 `mock` |
| 刷新后没有自动恢复 | 只在同一浏览器标签页内使用 `sessionStorage` 恢复最近任务；关闭标签页、切换样本或提交新任务会清除旧记录 |
| 新浏览器标签页看不到旧任务 | MVP 不提供历史任务列表，这是当前范围边界 |

## 6. 验证命令

```powershell
# 健康检查（服务启动后）
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health

# 全仓库自动化测试
python -X utf8 -m unittest discover -s tests -v

# 前端脚本语法
node --check static/js/app.js
```

健康检查正常时 `status` 为 `ok`、`model_ready` 为 `true`。

## 7. 当前范围与限制

- **模型精度未达标**：固定测试集 mIoU `0.4226`、棉花 F1 `0.3947`、玉米 F1 `0.2990`、玉米面积误差 `62.06%`；当前只作为流程演示基线，不能作为正式农业分类或面积统计；
- 仅支持 1 个固定演示样本和 1 个本地模型版本；
- 单机单进程、单 Worker；不提供多用户并发、登录或生产级部署；
- 不提供任意影像上传和历史任务列表；
- 不建设完整知识图谱页面，`/api/v1/knowledge/query` 仍固定返回 `501 KG_NOT_ENABLED`；
- 页面和报告必须继续保留推断参考与演示级精度限制；
- 原始样本、模型权重和运行输出不提交普通 Git；
- 完整限制、允许/禁止表述和后续改进方向见 [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)。

## 8. 相关文档

- [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)
- [M5-01 验收指标与性能测试报告](../10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md)
- [M5-02 离线 Mock 稳定性与缺陷记录](../10-reviews/M5_02_STABILITY_AND_DEFECT_RECORD.md)
- [M5-03 README 与限制说明记录](../10-reviews/M5_03_README_AND_LIMITATIONS_RECORD.md)
- [M4-03 本地端到端联调记录](../10-reviews/M4_03_LOCAL_E2E_RECORD.md)
- [M4 前端交接清单](../10-reviews/M4_HANDOFF_CHECKLIST.md)
- [M4-02 分类结果和报告页面完成记录](../10-reviews/M4_02_RESULTS_REPORT_RECORD.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)
- [总体架构](./OVERALL_ARCHITECTURE.md)