# ADR-0001：M4 样本 RGB/NDVI 预览静态资源路由

| 项目 | 内容 |
|---|---|
| 状态 | 已接受 |
| 日期 | 2026-12-20 |
| 决策人 | @Yuting-ing |
| 评审人 | @Yuting-ing |
| 关联任务 | M4-01 前端展示页面 |
| 关联里程碑 | M4 可演示系统 |

## 背景与问题

M3 冻结 API（`m3-v1.0`）包含样本元数据端点 `GET /api/v1/samples`，但**没有返回 RGB/NDVI 预览图片的端点**。M4-01 页面必须展示固定演示样本的真彩色 RGB 和 NDVI 预览；预览图片是本地忽略文件（`data/samples/pilot/source/..._rgb.png`、`..._ndvi.png`），浏览器无法直接读取本地文件，也不能把大数据文件直接提交到普通 Git。

M4 交接清单约定：M4 只消费已冻结 M3 API，如需新增静态资源路由，必须先登记 ADR；不能静默增加未冻结 API。

## 候选方案

### 方案 A：在 `/api/v1` 新增样本预览端点并升级 M3 契约

- 描述：新增 `GET /api/v1/samples/{sample_id}/preview` 并升级冻结契约。
- 优点：所有数据源都走同一 `/api/v1` 前缀。
- 缺点：为网页静态资源改动已完成验收的 M3 业务 API/契约，增加回归成本。
- 风险：需要重新评审 API 版本和前端/测试依赖。

### 方案 B：把预览图复制到 `static/` 并纳入 Git

- 描述：将 1024×1024 PNG/JPG 预览图作为静态文件提交。
- 优点：浏览器直接加载，无需额外路由。
- 缺点：把遥感影像类派生数据提交到普通 Git，违反“不把大型影像/结果直接提交 Git”的约束。
- 风险：仓库体积膨胀、数据来源和更新不同步。

### 方案 C：服务端把图片转 base64 嵌入 HTML

- 描述：`GET /` 渲染页面时读取预览文件并嵌入 data URL。
- 优点：不增加 API/静态路由。
- 缺点：HTML 体积大、无法独立缓存/复用，多图或未来多样本时非常笨重。
- 风险：页面加载性能差，影响演示稳定性。

### 方案 D：增加 M4 展示层只读静态资源路由（采用）

- 描述：增加 `GET /assets/sample-previews/<sample_id>/<rgb|ndvi>`，只读白名单预览文件并返回 `image/png`；该路由位于 `/api/v1` 之外，属于网页展示层静态资源，不改变冻结业务 API。
- 优点：不修改冻结 M3 契约；不把影像写入 Git；浏览器可正常显示并缓存；错误可复用统一错误结构；后续可迁移到对象存储/CDN。
- 缺点：新增一个展示层路由，需要 ADR 与安全约束。
- 风险：本地预览文件缺失时需要给出清晰错误，页面用占位/错误提示处理。

## 决策

采用 **方案 D**，新增只读展示资源路由：

```text
GET /assets/sample-previews/<sample_id>/<rgb|ndvi>
```

约束：

1. `sample_id` 必须来自样本注册表，不能拼接任意文件路径；
2. `asset` 只允许 `rgb` 或 `ndvi`，对应 `SAMPLE_REGISTRY` 的 `rgb_preview`、`ndvi_preview`；
3. 仅读取本地预览 PNG 并返回 `image/png`，不暴露 NPZ、模型、API Key 或任意本地文件；
4. 路由位于 `/api/v1` 之外，**不改变冻结的 M3 API 契约**；
5. `sample_id` 不存在返回 `404 SAMPLE_NOT_FOUND`，文件缺失返回 `404 FILE_NOT_FOUND`，不支持的 asset 返回 `400 INVALID_REQUEST`；
6. 当前只用于本地单机 MVP；后续部署可将其迁移到静态资源服务器或对象存储。

## 影响

- **需求/范围**：满足 M4-01“显示 RGB/NDVI”的展示要求，不引入任意影像上传。
- **数据/标注**：预览图继续留在本地忽略目录，不提交 Git。
- **架构/接口**：冻结的 `/api/v1` 契约不变；新增一个展示层只读资源路由，并在 M4-01 文档与测试中明确记录。
- **进度/成本**：实现成本低，无需修改既有 M3 契约与业务端点。
- **验收/安全**：路由只读白名单样本预览；API Key 不进入前端。

## 后续行动

| 行动 | 负责人 | 截止时间 | 关联任务 |
|---|---|---|---|
| 在 Flask 应用中实现 `/assets/sample-previews/<sample_id>/<rgb\|ndvi>` 路由 | @Yuting-ing | 2026-12-20 | M4-01 |
| 在 M4-01 页面加载样本后设置 RGB/NDVI 预览 `src` 并处理加载错误 | @Yuting-ing | 2026-12-20 | M4-01 |
| 为样本预览路由补充自动化测试和 M4-01 记录 | @Yuting-ing | 2026-12-20 | M4-01 |

## 参考材料

- [M4 前端交接清单](../10-reviews/M4_HANDOFF_CHECKLIST.md)
- [M3 冻结契约](../04-interfaces/M3_API_TOOL_CONTRACT_V1.md)
- [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md)
- [MVP 范围](../01-requirements/MVP_SCOPE.md)