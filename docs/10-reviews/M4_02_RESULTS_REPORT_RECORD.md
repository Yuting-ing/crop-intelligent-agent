# M4-02：分类结果和报告页面完成记录

| 项目 | 内容 |
|---|---|
| 任务 | M4-02 分类结果和报告页面（分类图、面积表、柱状图、报告、文件下载） |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 页面模板 | [templates/index.html](../../templates/index.html) |
| 样式 | [static/css/app.css](../../static/css/app.css) |
| 前端脚本 | [static/js/app.js](../../static/js/app.js) |
| 自动化测试 | [tests/test_m4_02_results_report.py](../../tests/test_m4_02_results_report.py) |
| M4 交接清单 | [M4_HANDOFF_CHECKLIST.md](./M4_HANDOFF_CHECKLIST.md) |
| M3 冻结契约 | [M3_API_TOOL_CONTRACT_V1.md](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md) |

## 1. 完成内容

### 1.1 结果区接入方式

任务状态变为 `succeeded` 后，同一页面自动展开“分类结果与分析报告”区域，并并行调用已冻结的 M3 API：

```text
GET /api/v1/tasks/{task_id}/segmentation
GET /api/v1/tasks/{task_id}/area
GET /api/v1/tasks/{task_id}/report
```

- 不新增 `/api/v1` 端点，不修改 M3 契约、模型推理、面积计算或报告生成逻辑；
- 结果加载中、加载失败和重新加载均有独立提示与重试入口；
- 重新提交任务或切换样本时清理旧结果并作废旧请求，避免旧任务结果覆盖当前页面；
- 分类掩膜、面积表和报告全部来自 M3 已冻结响应，前端不重复计算面积或改写报告数字。

### 1.2 分类掩膜叠加图与图例

- `segmentation_mask.png` 是灰度类别索引图（`0/1/2/255`），浏览器按 `segmentation` 响应的 `classes`、`ignore_class` 配色后绘制到 Canvas；
- 将着色后的掩膜叠加到同一样本的 RGB 预览图 `/assets/sample-previews/<sample_id>/rgb`，默认透明度 65%；
- 提供“显示 RGB 底图”开关和 0～100% 掩膜透明度滑块；
- 图例展示类别 ID、名称、颜色和像元数；
- 掩膜 PNG 加载或 Canvas 渲染失败时在图像区域显示明确错误，不影响面积表和报告展示；
- 页面说明“下载的掩膜 PNG 为灰度类别索引图”，避免把原始文件误认为 RGB 渲染图。

### 1.3 面积汇总、明细表与柱状图

- 顶部汇总卡片展示有效面积、忽略面积、像元大小与单像元面积；
- 面积表展示类别、像元数、面积（km²）和有效区占比，并单独列出“忽略/不确定”行（标注“不计入”）；
- 柱状图按有效区占比（0～100%）绘制，使用各类别颜色并显示百分比、类别名称和 `aria-label`；
- 不引入外部图表库或 CDN，使用原生 JavaScript 和 CSS 实现，适合本地离线 MVP；
- 面积数字与 `GET /api/v1/tasks/{task_id}/area` 保持一致，页面保留“不能作为正式农业统计”的提示。

### 1.4 分析报告与生成模式

- 调用 `GET /api/v1/tasks/{task_id}/report` 展示 Markdown 报告正文；
- 显式显示 `generation_mode`：`llm`、`mock` 或 `template`；
- 前端实现无依赖的安全 Markdown 渲染：
  - 先转义 HTML，再处理标题、段落、列表、表格、行内代码和加粗；
  - 不执行报告中的 HTML/脚本，避免 LLM 文本注入页面；
- 报告保留“推断参考标注”和“演示级精度限制”说明。

### 1.5 文件下载

结果区提供 4 个下载入口，全部通过冻结文件端点并附加 `?download=1`：

- 分类掩膜：`segmentation_mask.png`
- 面积表：`area_table.csv`
- 分析报告：`report.md`
- 任务快照：`task.json`

下载地址来自 M3 响应中的 `download_url`/`csv_url`，或按白名单文件端点构造；不暴露样本 NPZ、模型文件或任意本地路径。

### 1.6 前端安全与演示限制

- 页面不包含 `LLM_API_KEY`、`Authorization` 头或 DeepSeek API 地址；
- 前端只消费本地 M3 API 和 ADR-0001 的展示层预览路由；
- 页面顶部及报告正文继续显示：当前标签为推断参考标注（`inferred_reference_only`），模型精度未达到阶段一目标，结果仅用于流程演示，不是正式农业分类或面积统计。

## 2. 验证结果

### 2.1 自动化测试

执行：

```powershell
python -X utf8 -m unittest discover -s tests -v
```

结果：**56 项全部通过**（在 M4-01 的 54 项基础上新增 2 项 M4-02 测试）。

新增测试覆盖：

- 结果页面必需标题、结果容器、Canvas、图例、面积表、柱状图、报告、生成模式标识和 4 个下载入口；
- 前端脚本中的结果加载、Canvas 配色、面积表/柱状图/报告渲染和安全 Markdown 渲染钩子；
- 真实任务从提交、轮询成功到调用结果 API 的完整流程；
- 分类掩膜 PNG 的 `L` 模式与类别索引范围；
- 面积表字段、CSV/报告/`task.json` 下载响应类型与 `Content-Disposition: attachment`。

JavaScript 语法检查：

```powershell
node --check static/js/app.js
```

结果：通过。

### 2.2 真实样本浏览器冒烟

使用本地真实 1024×1024 样本和 `rf_v1_20261218` 模型启动 `python -X utf8 app.py`，通过 Chrome 157 无头模式在 1440×1000 视口执行完整页面操作（Mock 报告）：

| 检查项 | 结果 |
|---|---|
| 任务状态 | `succeeded`，页面显示“已完成” |
| 结果区 | 自动展开并隐藏加载态 |
| 掩膜 Canvas | `1024 × 1024`，`has-mask` 生效，采样到 3 种类别颜色 |
| 图例 | 4 项（其他/背景、棉花、玉米、忽略/不确定） |
| 面积表 | 4 行（3 个有效类别 + 忽略行） |
| 柱状图 | 3 根类别柱，显示面积占比 |
| 报告 | 生成模式 `mock`，包含“面积统计”和 `inferred_reference_only` |
| 面积汇总 | 有效面积 `104.8554 km²`，忽略面积 `0.0022 km²` |
| 文件下载 | 掩膜、CSV、Markdown、`task.json` 四个下载地址均正确 |
| 交互控件 | 透明度设为 80% 后 Canvas 样式为 `0.8`；关闭 RGB 开关后底图隐藏 |
| 浏览器错误 | 无 JavaScript 运行时异常、无控制台错误 |
| 视觉检查 | 1440 宽全页截图检查通过，结果区布局、图表、表格和报告均可读 |

## 3. 当前边界与下一步

- M4-02 已完成；下一步 M4-03：本地部署与页面端到端联调；
- M4-03 需要验证成功、失败、Mock 三条路径，以及连续提交/刷新和用户操作说明；
- 当前仍只支持 1 个固定演示样本，不提供任意影像上传、历史任务列表、用户登录或知识图谱页面；
- 大样本、模型和运行结果继续保留在本地忽略目录，不提交普通 Git；
- 所有产物继续保留演示级精度限制，不能作为正式农业分类或面积统计。

## 4. 相关文档

- [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md)
- [M4-01 前端展示页面完成记录](./M4_01_FRONTEND_DISPLAY_RECORD.md)
- [ADR-0001：M4 样本 RGB/NDVI 预览静态资源路由](../06-decisions/ADR-0001-m4-sample-preview-asset-route.md)
- [M3 评审记录](./M3_REVIEW_RECORD.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)