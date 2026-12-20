# M2-06：掩膜可视化 + CLI/Notebook 端到端演示记录

| 项目 | 内容 |
|---|---|
| 任务 | M2-06 掩膜可视化 + CLI/Notebook 端到端演示 + 局限记录 |
| 完成日期 | 2026-12-20（以演示 `task.json` 的 `generated_at_utc` 为准） |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 演示瓦片 | `shihezi_20260711_T45TVK_r8c2_p04`（测试集 `p04`） |
| 模型 | `rf_v1_20261218` |
| CLI | [m2_end_to_end_demo.py](../../src/demo/m2_end_to_end_demo.py) |
| Notebook | [m2_06_end_to_end_demo.ipynb](../../notebooks/m2_06_end_to_end_demo.ipynb) |
| 模块说明 | [src/demo/README.md](../../src/demo/README.md) |
| 完整基线报告 | [M2 基线报告](./M2_BASELINE_REPORT.md) |

> **重要说明：** 本次演示使用 10 个推断参考掩膜，不是地面真值。`rf_v1` 的固定测试集 mIoU 为 0.4226，未达到阶段一初定精度目标；本演示只用于验证离线端到端流程，不代表真实作物分类精度或正式农业面积统计。

## 1. 完成内容

- 实现单测试瓦片端到端 CLI：加载本地 rf_v1 模型 → 特征读取 → 分类推理 → 面积计算 → 可视化 → 报告；
- 输出 8 位分类掩膜 `segmentation_mask.png`；
- 调用 M2-04 面积工具输出 `area_result.json` 和 `area_table.csv`；
- 生成 2×2 可视化图 `visualization.png`：RGB、NDVI、分类掩膜+图例、面积柱状图；
- 生成 `report.md`，包含任务信息、图例、预测面积表、测试瓦片参考对比、已知局限和复现命令；
- 生成 `task.json`，记录模型、瓦片、输出索引、面积摘要、参考评估和局限列表；
- 提供 Notebook 演示，调用同一端到端函数并展示可视化图和面积表；
- 补充 3 项 M2-06 辅助单元测试，当前全仓库共 23 项测试通过。

## 2. p04 端到端演示结果

CLI 命令：

```powershell
python -X utf8 src/demo/m2_end_to_end_demo.py --tile-patch p04 --model-dir models/rf/v1_20261218 --task-id m2_06_demo_p04 --output-dir outputs/runs/m2_06_demo_p04
```

生成的预测面积表（10m 像元）：

| class_id | 类别 | 像元数 | 面积（km²） | 有效像元占比 |
|---:|---|---:|---:|---:|
| 0 | 其他/背景 | 43,243 | 4.3243 | 65.9836% |
| 1 | 棉花 | 11,794 | 1.1794 | 17.9962% |
| 2 | 玉米 | 10,499 | 1.0499 | 16.0202% |
| - | 有效合计 | 65,536 | 6.5536 | 100.0000% |
| 255 | 忽略/不确定 | 0 | 0.0000 | - |

p04 单测试瓦片参考对比（推断参考标注，仅流程检查）：

| 指标 | 值 |
|---|---:|
| mIoU | 0.4511 |
| 像素准确率 | 0.7628 |
| 其他/背景 F1 | 0.9059 |
| 棉花 F1 | 0.3916 |
| 玉米 F1 | 0.4397 |

> 上述单瓦片数值不能用于调参或宣称整体精度；完整固定测试集 p04+p14 结论见 [M2 基线报告](./M2_BASELINE_REPORT.md)。

## 3. 可视化与图例

![p04 端到端可视化](./assets/m2_06_p04_end_to_end.jpg)

*左上：RGB 真彩色；右上：NDVI 参考；左下：rf_v1 分类掩膜与图例；右下：有效类别预测面积柱状图。*

图例颜色遵循接口规范：

| 类别 ID | 类别 | 颜色 |
|---:|---|---|
| 0 | 其他/背景 | `#bdbdbd` |
| 1 | 棉花 | `#f4d03f` |
| 2 | 玉米 | `#2ecc71` |
| 255 | 忽略/不确定 | `#000000` |

## 4. Notebook 验证

Notebook 已使用以下命令实际执行验证：

```powershell
jupyter nbconvert --to notebook --execute notebooks/m2_06_end_to_end_demo.ipynb --output-dir outputs/notebook_executed --output m2_06_end_to_end_demo.executed.ipynb --ExecutePreprocessor.timeout=180
```

结果：

- Notebook 6 个 cell 全部执行成功，无 error；
- 第 2 个代码 cell 成功加载模型并运行 p04 端到端流程；
- 第 3 个代码 cell 成功显示可视化图片；
- 第 4 个代码 cell 成功显示面积表和有效/忽略面积摘要；
- 输出写入 `outputs/runs/m2_06_notebook_p04/`；
- 执行后的 Notebook 副本保存在 `outputs/notebook_executed/`（本地忽略）；仓库中的 Notebook 保持无输出，避免提交大体积内嵌图片。

## 5. 已知局限记录

1. **标签不是真值**：10 个标注掩膜均为 `inferred_reference_only`；p02 提前复查一致率 84.23%（经用户接受豁免），p07 玉米 IoU 74.84%，会直接影响模型和演示结果。
2. **精度目标未达成**：固定测试集 mIoU 0.4226、棉花 F1 0.3947、玉米 F1 0.2990；仅其他/背景 F1（0.9167）和推理速度（p95 0.2009s）达到阶段一初定目标。
3. **时间和区域局限**：单时相、单景（2026-07-11）、同景空间留出；没有跨日期/跨区域独立验证，也没有多时相物候信息。
4. **特征局限**：仅使用 10m 的 B02/B03/B04/B08 + NDVI，未使用 20m 红边/短波红外波段。
5. **模型局限**：逐像元随机森林没有地块边界和空间平滑，分类掩膜存在明显椒盐噪声。
6. **测试集局限**：p04/p14 是同景空间留出，测试瓦片数量只有 2 个；p14 玉米 F1 仅 0.0688，瓦片间波动大。
7. **面积口径局限**：模型预测面积依赖掩膜质量，不等同于真实作物面积，不能作为正式农业统计；面积工具不做 CRS 重投影，需使用正确的米制像元大小。
8. **范围取舍**：首版不启用知识图谱，相关能力留到后续复杂版本。

## 6. 验证命令

```powershell
python -X utf8 src/demo/m2_end_to_end_demo.py --tile-patch p04 --model-dir models/rf/v1_20261218 --task-id m2_06_demo_p04 --output-dir outputs/runs/m2_06_demo_p04
```

```powershell
python -X utf8 -m unittest discover -s tests -v
```

测试结果：**23 项通过**（M2-04 面积工具 11 项 + M2-05 评估辅助 3 项 + M2-06 演示辅助 3 项 + M2-03 随机森林 6 项）。

## 7. 相关文档

- [M2 基线报告](./M2_BASELINE_REPORT.md)
- [M2-04 面积计算工具记录](../04-interfaces/M2_04_AREA_CALCULATOR_RECORD.md)
- [M2-03 随机森林基线实验记录](../../experiments/20261218-rf-baseline/README.md)
- [M2-02 标注记录](../05-annotation/M2_02_ANNOTATION_RECORD.md)
- [阶段二执行方案](../00-collaboration/STAGE2_EXECUTION_PLAN.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)