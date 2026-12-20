# M5-02 离线 Mock 稳定性验证材料

本目录保存 M5-02 的连续稳定性脚本和汇总结果；完整记录见 [M5-02 稳定性与缺陷记录](../../docs/10-reviews/M5_02_STABILITY_AND_DEFECT_RECORD.md)。

## 文件

| 文件 | 用途 |
|---|---|
| `run_stability.mjs` | 通过 Chrome DevTools Protocol 连续执行 template 与 Mock 完整页面流程，检查任务 ID、结果、限制提示、下载链接、外部网络请求和浏览器错误 |
| `results.json` | 本次 M5-02 稳定性汇总结果（10 次 template + 10 次 Mock） |

原始运行产物位于本地忽略目录 `outputs/m5_eval/`，不提交普通 Git。

## 复现方式

为避免干扰已运行在 `127.0.0.1:8000` 的外部服务，推荐使用独立端口与隔离运行时目录启动测量实例；如没有冲突，也可以直接运行 `python -X utf8 app.py` 并替换下面的端口。

```powershell
# 启动测量服务（示例端口 8031，使用真实样本/模型）
python -X utf8 app.py
```

另开一个窗口启动带远程调试端口的无头 Chrome：

```powershell
& 'C:\Program Files\Google\Chrome\Application\chrome.exe' `
  --headless=new `
  --disable-gpu `
  --no-first-run `
  --no-default-browser-check `
  --remote-debugging-port=9225 `
  --user-data-dir="C:\Users\DELL\Desktop\农作物智能体开发\outputs\m5_eval\stability_chrome_profile" `
  about:blank
```

执行 10 次 template（正常本地流程）+ 10 次 Mock 连续页面流程：

```powershell
node experiments\20261220-m5-02-mock-stability\run_stability.mjs `
  --base-url http://127.0.0.1:8000 `
  --cdp-url http://127.0.0.1:9225 `
  --runs 10 `
  --output outputs\m5_eval\stability_results.json
```

脚本每次运行前清理浏览器缓存和同源存储；`template` 使用固定模板报告，`mock` 强制离线 Mock。脚本通过 `Network.requestWillBeSent` 监控所有非本地网络请求，若有外部请求或任何一次流程失败会返回非零退出码。

## 本次实际运行说明

- 测量实例使用独立端口 `127.0.0.1:8031` 和临时 DB/结果/缓存目录，避免干扰当时运行在 `127.0.0.1:8000` 的服务；
- 真实样本为 `shihezi_20260711_t45tvk_1024`，模型为 `rf_v1_20261218`；
- 当前未配置 `LLM_API_KEY`；
- 结果：template 10/10、Mock 10/10、20 个唯一任务 ID、0 个外部网络请求、0 个 JS 异常/控制台错误。