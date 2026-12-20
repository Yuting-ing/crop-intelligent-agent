# M6-01：交付版本冻结与 Release 记录

| 项目 | 内容 |
|---|---|
| 任务 | M6-01 冻结交付版本并创建 Release |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已冻结并创建 Release |
| Release Tag | `mvp-v1.0` |
| Release URL | [mvp-v1.0](https://github.com/Yuting-ing/crop-intelligent-agent/releases/tag/mvp-v1.0) |
| 目标分支 | `main`（tag 指向包含本记录的 M6-01 合并提交） |
| 上游基线 | `ae53b1c`（M5 评审与 M6 交接合并后） |
| M5 评审记录 | [M5_REVIEW_RECORD.md](./M5_REVIEW_RECORD.md) |
| M6 交接清单 | [M6_HANDOFF_CHECKLIST.md](./M6_HANDOFF_CHECKLIST.md) |
| Release Notes（本地交付包） | `outputs/release/mvp-v1.0/RELEASE_NOTES.md` |
| 本地交付包 | `outputs/release/mvp-v1.0/`（本地忽略，不提交 Git） |

> **版本定位：** `mvp-v1.0` 是 M5 评审通过的**流程演示 MVP**，固定样本、固定模型、单机单进程，并保留模型精度偏差。该 Release 不是正式作物分类系统，不能用于正式农业面积统计。

## 1. 版本冻结内容

- 冻结代码基线：M6-01 合并提交（`main`），并在合并后创建带注释 tag `mvp-v1.0`；
- 发布前基线：`ae53b1c`（M5 评审与 M6 交接）；
- M6-01 仅补充 Release 记录、README/看板状态和本地交付包，不修改推理、面积、报告或前端业务逻辑；
- 未重训模型、未修改 `p04`/`p14` 锁定测试集、未修改 M3 冻结 API；
- GitHub Release 使用 tag `mvp-v1.0`，名称为“农作物智能体 MVP v1.0（M5 流程验收版）”。

## 2. 发布前验证

| 检查项 | 结果 |
|---|---|
| 全仓库测试 `python -X utf8 -m unittest discover -s tests -q` | **61 passed** |
| 前端脚本 `node --check static/js/app.js` | 通过 |
| README/部署指南/限制说明/Release 记录本地链接 | 无缺失链接 |
| `git diff --check` | 通过 |
| 隔离实例健康检查 `GET /api/v1/health` | `status=ok`、`model_ready=true`、`llm_configured=false` |
| 发布候选真实浏览器回归 | template **10/10**、Mock **10/10**；20 个唯一任务 ID、0 外部请求、0 JS 异常、0 控制台错误 |
| 回归耗时 | template 端到端 p95 3.5220s；Mock 端到端 p95 3.4766s；页面可操作 p95 72.52ms（template）/69.42ms（Mock） |

发布候选回归使用真实 1024×1024 样本和 `rf_v1_20261218` 模型，在独立端口 8032 与隔离 DB/结果/缓存目录运行，未干扰当时 `127.0.0.1:8000` 的现有服务；回归原始结果保存在本地交付包 `outputs/release/mvp-v1.0/stability_regression.json`。

## 3. 本地交付包与资产校验

本地交付包目录（被 `.gitignore` 排除，不进入 Git）：

```text
outputs/release/mvp-v1.0/
├── RELEASE_NOTES.md
├── RESTORE.md
├── SHA256SUMS.txt
├── stability_regression.json
└── assets/
    ├── data/samples/pilot/source/...
    └── models/rf/v1_20261218/...
```

打包时已对源文件与拷贝文件逐一比对 SHA256，全部一致。交付资产清单：

| 本地资产 | 大小 | SHA256 |
|---|---:|---|
| `data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024.npz` | 10,433,917 bytes | `1291ed34a323b0fb8f42059ea22c8ad2fa553d244120e517b871f59256a0f4a7` |
| `data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_rgb.png` | 2,179,743 bytes | `b49088047bc8631c3540ac25dc5a187ccf6258cf74e2b733812cb333fc378e31` |
| `data/samples/pilot/source/shihezi_20260711_T45TVK_r8c2_1024_ndvi.png` | 2,011,600 bytes | `267f0fd9357f4eb40b4db32770c62bf35118c91baee87c67f3aa60f3c4eb171a` |
| `models/rf/v1_20261218/model.joblib` | 156,924,541 bytes | `23ab08cbc73d0135743024b910c504a9ba76173f0afecd111dc6ce0b94fe2893` |
| `models/rf/v1_20261218/feature_schema.json` | 1,010 bytes | `70726e642ee24b60e730283403ee3d09e144988abfd1fededd20a4d16791bd05` |
| `models/rf/v1_20261218/model_meta.json` | 44,207 bytes | `e1943e167e568e0ede2da482462c6f8094d322ef65deca695cd12048bb6f2cc2` |

说明：

- GitHub Release 自动生成源码归档，不包含约 157MB 的模型权重和 10.4MB 样本；
- 在另一台机器恢复时，将交付包 `assets/` 复制到仓库根目录，按 `RESTORE.md` 和 `SHA256SUMS.txt` 校验后运行 `python -X utf8 app.py`；
- 建议将 `outputs/release/mvp-v1.0/` 再复制到外置硬盘或网盘，作为与当前工作目录独立的备份。

## 4. GitHub Release 内容

Release Notes 已包含：

- 版本定位、固定样本/模型、默认地址和启动命令；
- `primary`/`mock`/`template` 报告模式说明；
- 61 项测试、20/20 智能体指令、性能与 10/10 稳定性摘要；
- 关键限制：推断参考标注、单人自标自核、单时相、mIoU 0.4226、棉花 F1 0.3947、玉米 F1 0.2990、玉米面积误差 62.06%；
- 本地样本/模型清单、大小、SHA256 与恢复说明；
- README、部署指南、限制文档、M5 评审与 M5-01/M5-02/M5-03 记录链接；
- M6-02 后续彩排与最终交付说明。

Release 不包含 API Key、账号、令牌、原始大影像、模型权重或批量运行输出。

## 5. M6-01 完成检查

- [x] 冻结最终代码基线并创建带注释 tag `mvp-v1.0`；
- [x] 发布前 61 项测试、JS 语法、链接检查、健康检查和真实浏览器回归通过；
- [x] 本地样本/模型 SHA256、备份目录和恢复说明完成；
- [x] GitHub Release 已创建并关联 `mvp-v1.0`；
- [x] Release Notes 包含启动方式、Mock 演示、资产校验和精度限制；
- [x] 大文件/API Key 未进入 Git 或 Release。

## 6. 已知限制与下一步

- 模型精度未达到阶段一初定目标，所有交付材料继续保留偏差说明；
- 当前未配置 `LLM_API_KEY`，演示默认 Mock，template 作为确定性备用；
- Issue #25（R-009 演示环境不稳定）保留开放，待 M6-02 彩排和录屏/离线备份完成后再按证据关闭；
- 下一步进入 **M6-02：演示彩排与最终交付**，完成最终彩排、备用方案、汇报和风险关闭。

## 7. 相关文档

- [M6 交接清单](./M6_HANDOFF_CHECKLIST.md)
- [M5 评审记录](./M5_REVIEW_RECORD.md)
- [M5-01 验收指标与性能测试报告](./M5_01_ACCEPTANCE_METRICS_REPORT.md)
- [M5-02 离线 Mock 稳定性与缺陷记录](./M5_02_STABILITY_AND_DEFECT_RECORD.md)
- [M5-03 README、启动与限制说明记录](./M5_03_README_AND_LIMITATIONS_RECORD.md)
- [限制与已知问题](../01-requirements/LIMITATIONS_AND_KNOWN_ISSUES.md)
- [本地部署与演示操作指南](../03-architecture/LOCAL_DEPLOYMENT_AND_DEMO_GUIDE.md)
- [README.md](../../README.md)