# M5-01 验收指标与性能测试材料

本目录保存 M5-01 的可复现测量脚本和汇总结果；完整分析见 [M5-01 验收指标与性能测试报告](../../docs/10-reviews/M5_01_ACCEPTANCE_METRICS_REPORT.md)。

## 文件

| 文件 | 用途 |
|---|---|
| `measure_api_runtime.py` | 通过真实 `/api/v1/tasks` 测量 1024×1024 本地任务处理耗时（template/mock） |
| `measure_browser_runtime.mjs` | 通过 Chrome DevTools Protocol 测量冷缓存页面加载、Mock 端到端和 3 次自测 |
| `results.json` | 本次 M5-01 测量汇总结果（含目标核对、原始耗时数组和已知偏差） |

原始运行产物位于本地忽略目录 `outputs/m5_eval/`，不提交普通 Git。

## 1. 固定测试集、面积和智能体指标

在仓库根目录执行：

```powershell
# 固定测试集复评（锁定 p04/p14，5 次重复）
python -X utf8 src\models\evaluate_rf_test.py `
  --model-dir models\rf\v1_20261218 `
  --output-dir outputs\m5_eval\rf_fixed_test `
  --summary-json outputs\m5_eval\rf_summary.json `
  --repeats 5

# 纯面积计算测试（11 项）
python -X utf8 -m unittest tests.test_area_calculator -v

# 20 条智能体指令（Mock 离线适配器）
python -X utf8 experiments\20261220-m3-03-agent-test-suite\run_agent_test_suite.py `
  --mode mock `
  --output outputs\m5_eval\agent_results.json

# M3-03 端到端验收测试
python -X utf8 -m unittest tests.test_m3_03_acceptance -v
```

## 2. API 处理耗时

先启动本地服务；如默认端口被占用，可使用独立端口和隔离的临时数据库/输出目录，避免干扰现有服务。

```powershell
python -X utf8 app.py
```

在另一个 PowerShell 窗口执行：

```powershell
python -X utf8 experiments\20261220-m5-01-acceptance-metrics\measure_api_runtime.py `
  --base-url http://127.0.0.1:8000 `
  --runs 5 `
  --mode template `
  --output outputs\m5_eval\api_runtime_template.json
```

脚本先执行 1 次 warm-up（不计入 p50/p95），再执行 5 次真实 1024×1024 任务，记录每次 POST 到终态的耗时。

## 3. 页面加载与 Mock 端到端

启动本地服务后，再启动带远程调试端口的无头 Chrome：

```powershell
& 'C:\Program Files\Google\Chrome\Application\chrome.exe' `
  --headless=new `
  --disable-gpu `
  --no-first-run `
  --no-default-browser-check `
  --remote-debugging-port=9223 `
  --user-data-dir="C:\Users\DELL\Desktop\农作物智能体开发\outputs\m5_eval\chrome_profile" `
  about:blank
```

运行浏览器测量：

```powershell
node experiments\20261220-m5-01-acceptance-metrics\measure_browser_runtime.mjs `
  --base-url http://127.0.0.1:8000 `
  --cdp-url http://127.0.0.1:9223 `
  --runs 5 `
  --output outputs\m5_eval\browser_metrics.json
```

测量前会清理浏览器缓存和同源存储；`page_ready_ms` 表示页面、样本、提交按钮和 RGB/NDVI 预览均可操作的时间；`total_e2e_ms` 表示从页面导航到 Mock 完整结果可见的时间。

## 4. 本次实际运行说明

- 为避免干扰当时已运行在 `127.0.0.1:8000` 的外部实例，本次 M5-01 使用独立隔离实例 `127.0.0.1:8030`，其 API/模型/页面代码路径相同，但 DB、结果和缓存写入临时目录；
- Chrome 使用独立的远程调试端口和临时用户目录；
- 当前环境未配置 `LLM_API_KEY`，因此只测量本地 template 与离线 Mock 路径，不对 DeepSeek 实网延迟作结论；
- 10 次连续稳定性和最终 README/限制说明属于 M5-02/M5-03，不在本目录重复执行。