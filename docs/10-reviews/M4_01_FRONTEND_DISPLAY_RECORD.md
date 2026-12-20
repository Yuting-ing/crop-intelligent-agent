# M4-01：前端展示页面完成记录

| 项目 | 内容 |
|---|---|
| 任务 | M4-01 前端展示页面（样本选择、RGB/NDVI、任务状态轮询） |
| 完成日期 | 2026-12-20 |
| 负责人 | @Yuting-ing |
| 状态 | ✅ 已完成 |
| 关联 ADR | [ADR-0001：M4 样本 RGB/NDVI 预览静态资源路由](../06-decisions/ADR-0001-m4-sample-preview-asset-route.md) |
| 页面模板 | [templates/index.html](../../templates/index.html) |
| 样式 | [static/css/app.css](../../static/css/app.css) |
| 前端脚本 | [static/js/app.js](../../static/js/app.js) |
| 后端页面路由 | [src/services/api.py](../../src/services/api.py) |
| 自动化测试 | [tests/test_m4_01_frontend.py](../../tests/test_m4_01_frontend.py) |
| M4 交接清单 | [M4_HANDOFF_CHECKLIST.md](./M4_HANDOFF_CHECKLIST.md) |

## 1. 完成内容

### 1.1 页面与静态资源

- 新增 `GET /` 页面路由，使用 Flask 托管 `templates/index.html`；
- 新增 `static/css/app.css`：响应式布局、状态徽章、进度条、图例、DAG 步骤和演示精度提示；
- 新增 `static/js/app.js`：原生 JavaScript，无前端构建链、无外部 CDN；
- 页面默认访问地址：`http://127.0.0.1:8000/`。

### 1.2 样本选择与元数据

- 页面启动调用 `GET /api/v1/samples`；
- 将返回的固定演示样本渲染到下拉选择框；
- 展示样本 ID、区域、影像日期、影像 ID、坐标系和空间分辨率；
- 根据 `classes`/`ignore_class` 动态渲染类别颜色图例；
- 当前仅支持固定演示样本，不提供任意影像上传。

### 1.3 RGB / NDVI 预览

按 [ADR-0001](../06-decisions/ADR-0001-m4-sample-preview-asset-route.md) 增加展示层只读资源路由：

```text
GET /assets/sample-previews/<sample_id>/<rgb|ndvi>
```

- 只读取样本注册表中的本地 `rgb_preview`/`ndvi_preview` PNG 文件；
- 不暴露 NPZ、模型、API Key 或任意本地文件；
- 返回 `image/png`，并设置 `X-Content-Type-Options: nosniff`；
- 位于 `/api/v1` 之外，**不改变冻结的 M3 API 契约**；
- 页面加载失败时显示明确占位错误提示。

### 1.4 服务健康状态

页面通过 `GET /api/v1/health` 显示：

- 服务正常/降级；
- 模型是否就绪；
- DeepSeek 是否已配置，或 Mock 是否可用；
- 模型 ID（`rf_v1_20261218`）。

模型未就绪或服务不可用时，提交按钮自动禁用并显示错误提示。

### 1.5 任务提交与状态轮询

- 支持报告模式选择：
  - `primary`：`use_llm_report=true`、`llm_mode=primary`；
  - `mock`：`use_llm_report=true`、`llm_mode=mock`；
  - `template`：`use_llm_report=false`、`llm_mode=primary`；
- 提交 `POST /api/v1/tasks`，显示任务 ID；
- 每 800ms 轮询 `GET /api/v1/tasks/{task_id}`；
- 展示状态徽章、进度条、百分比、当前步骤中文说明、消息和固定 DAG 步骤；
- 成功后提示“任务已完成，结果页面将在 M4-02 接入”；
- 失败时展示错误码和错误消息；
- 轮询遇到瞬时网络错误会重试，连续 3 次失败后停止并提示；
- 任务运行期间禁用样本选择、报告模式和提交按钮，避免重复提交。

### 1.6 演示级精度限制

页面顶部固定显示：

> 当前标签为推断参考标注（inferred_reference_only），模型精度未达到阶段一初定目标；页面结果仅用于流程演示，不能作为正式农业分类或面积统计。

前端未包含 `LLM_API_KEY`、`Authorization` 头或 DeepSeek API 地址，不直接访问大模型。

## 2. 验证结果

### 2.1 自动化测试

执行：

```powershell
python -X utf8 -m unittest tests.test_m4_01_frontend -v
```

新增 3 项测试，全部通过：

- 首页 HTML、静态 CSS/JS 内容、必需 DOM ID 和安全检查；
- RGB/NDVI 预览资源路由、非法 asset、缺失样本、缺失文件错误；
- 页面依赖的 `/health`、`/samples`、`/tasks`、状态轮询接口可用性。

全仓库测试：**54 项全部通过**。

JavaScript 语法检查：

```powershell
node --check static/js/app.js
```

结果：通过。

### 2.2 真实本地服务冒烟

使用本地真实样本和模型启动 `python -X utf8 app.py`（临时端口 8012）验证：

| 请求 | 结果 |
|---|---|
| `GET /api/v1/health` | 200，`status=ok` |
| `GET /` | 200，返回 6,766 字节 HTML |
| `GET /static/css/app.css` | 200 |
| `GET /static/js/app.js` | 200 |
| `GET /assets/sample-previews/shihezi_20260711_t45tvk_1024/rgb` | 200，`image/png`，2,179,743 字节 |
| `GET /assets/sample-previews/shihezi_20260711_t45tvk_1024/ndvi` | 200，`image/png`，2,011,600 字节 |

## 3. 当前边界与下一步

- M4-01 只实现样本选择、RGB/NDVI 展示、任务提交与状态轮询；
- **M4-02 待做**：分类掩膜叠加图与图例、面积表格、柱状图、报告正文、文件下载；
- 当前任务成功后只显示“结果页面将在 M4-02 接入”的提示，不在本页展示最终结果；
- 首版只支持固定演示样本，不提供任意影像上传；
- 所有页面和报告必须继续保留推断参考/演示级精度限制；
- M4-01 新增的 `/assets/sample-previews/...` 是展示层静态资源路由，不属于冻结 `/api/v1` 业务 API。

## 4. 相关文档

- [ADR-0001：样本预览静态资源路由](../06-decisions/ADR-0001-m4-sample-preview-asset-route.md)
- [M4 前端交接清单](./M4_HANDOFF_CHECKLIST.md)
- [M3 评审记录](./M3_REVIEW_RECORD.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [阶段三执行方案](../00-collaboration/STAGE3_EXECUTION_PLAN.md)
- [一个月任务看板](../00-collaboration/ONE_MONTH_TASK_BOARD.md)