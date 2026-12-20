# 阶段三执行方案（简易网页版 MVP）

| 项目 | 内容 |
|---|---|
| 阶段 | 阶段三：工具集、调度程序与后端接口（MVP 精简版） |
| 计划时间 | 2026-12-28 ～ 2027-01-03 |
| 负责人 | @Yuting-ing |
| 状态 | 已执行完成并通过 M3 评审（2026-12-20） |
| 当前进展 | M3 步骤 1～7 全部完成：契约、工具集、SQLite/Worker、结果/文件端点、DeepSeek/Mock、报告一致性、20 条指令、端到端验收和 M3 评审；51 项测试通过；下一步 M4 网页端与系统集成 |
| 输入依据 | 阶段三原始任务清单、M2 评审与交接、冻结 API/架构、简易网页版 MVP 范围 |
| 关联看板 | [一个月任务看板](./ONE_MONTH_TASK_BOARD.md) |
| M3 交接清单 | [M3 API 交接清单](../10-reviews/M3_HANDOFF_CHECKLIST.md) |
| API 规范 | [API 接口规范](../04-interfaces/API_SPEC.md) |

> **排期提醒：** 本阶段包含元旦假期，关键联调必须避开 1 月 1 日；计划在 12 月 31 日前完成主要集成，1 月 1 日留作缓冲，1 月 2 日完成端到端测试，1 月 3 日评审与交接。

## 1. 结论

阶段三的依赖顺序很明确：

- 没有稳定的工具输入输出契约，API 和调度程序就无法对接；
- 没有 SQLite 任务库和单进程 Worker，就无法支持异步任务和状态轮询；
- 没有大模型/Mock 适配和报告模板，就无法完成自然语言规划、缺参追问和报告生成；
- 没有端到端测试和 20 条测试指令集，就无法证明 API 流程真正跑通。

当前目标是“单人、本地单机、简易网页版 MVP”，因此阶段三按以下优先级裁剪：

- **必须做**：工具集 v0.1、工具结构化输入输出与错误码、DeepSeek/Mock 适配、单进程 Worker + SQLite、固定任务 DAG、Flask API、参数校验与缺参追问、异步状态轮询、最小可视化/图表和报告模板、任务日志/模型版本/结果保存、20 条测试指令与三条路径测试；
- **可以并行**：大模型适配接口可在工具封装和 API 基础框架搭建期间同步实现，复用已验证的 DeepSeek/Mock 原型；
- **首版暂缓**：完整知识图谱、100 条知识事实、知识图谱检索增强（RAG）和“回答 10 个知识问题”，M3 仅保留 `/api/v1/knowledge/query` 返回 `501 KG_NOT_ENABLED`；**交互式前端页面和部署**属于 M4，不在 M3 展开。

### 1.1 自然语言与冻结 API 的关系

冻结的 `POST /api/v1/tasks` 接收结构化 `sample_id` 和 `options`，不新增未冻结的聊天端点。M3 的自然语言能力通过大模型适配层实现：

```text
用户自然语言指令
-> 适配层 plan_task() 提取区域/日期/影像/样本/模型选项
-> 缺参时 clarify_missing() 追问而不是执行
-> 参数合法后组装为 POST /api/v1/tasks 的结构化请求
-> 调度程序和工具链执行
-> 报告层返回文字说明
```

M3 用 20 条测试指令验证这一链路；M4 页面再把自然语言输入框连接到同一适配层和 API。

## 2. M2 已可直接复用的内容

| M3 需要的能力 | M2 已完成的部分 | M3 仍需做什么 |
|---|---|---|
| 样本读取与特征 | `data/samples/pilot/` 10 个 NPZ、RGB/NDVI、tile manifest、`src/data/prepare_pilot_tiles.py` | 封装 `load_sample` / `extract_features` 工具和样本校验 |
| 作物分类 | `rf_v1_20261218`、`src/models/rf_features.py`、`src/models/predict_rf.py` | 封装 `segment_crops`、模型存在性校验和输出索引 |
| 面积统计 | `src/area/area_calculator.py`、`area_result.json` / `area_table.csv` | 封装 `calculate_area` 并映射 `AreaCalculationError` 到 API 错误码 |
| 可视化与报告 | `src/demo/m2_end_to_end_demo.py`、`notebooks/m2_06_end_to_end_demo.ipynb` | 拆分为 Worker 可调用函数，增加 `generate_report` 模板/Mock/LLM 模式 |
| 大模型调用 | DeepSeek `deepseek-flash` 验证脚本、JSON/Function Calling 验证结果、Mock 原型 | 封装 `src/llm/` 适配层，接入任务规划和报告生成 |
| API 与架构 | `API_SPEC.md`、`OVERALL_ARCHITECTURE.md`、错误码表 | 实现 Flask `/api/v1` 端点、SQLite 任务库和单进程 Worker |
| 测试与演示 | 23 项单元测试、p04 端到端 CLI/Notebook 成果 | 增加 API/Worker/工具/Mock 路径测试和 20 条智能体测试指令 |

## 3. 推荐执行顺序

| 顺序 | 步骤 | 依赖 | 产出/完成标准 | 截止时间 |
|---:|---|---|---|---|
| 1 | **冻结 M3 API 与工具契约** | M2 评审与交接、API 规范 | 端点清单、请求/响应 JSON、工具输入输出、错误码、任务状态和固定 DAG 清单；不新增未冻结端点 | 2026-12-28 |
| 2 | **封装工具集 v0.1** | 步骤 1、M2 代码 | `load_sample`/`extract_features`、`segment_crops`、`calculate_area`、`generate_report`（模板）、`knowledge_query`（501）；工具级单测通过 | 2026-12-29 |
| 3 | **SQLite 任务库 + 单进程 Worker + 状态机/DAG** | 步骤 1 | 任务表/结果索引/`tasks.db`；`queued->running->succeeded/failed`；固定 DAG 按顺序执行；`task.json`、`task.log.jsonl` 落地 | 2026-12-30 |
| 4 | **Flask API + 参数校验 + 错误处理** | 步骤 2、3 | `/health`、`/samples`、`/tasks`、`/tasks/{id}`、结果和文件端点；缺参/非法参数返回统一错误结构；状态轮询可用 | 2026-12-30 |
| 5 | **DeepSeek/Mock 适配 + 报告生成 + 结果持久化** | 步骤 2、4、已验证 LLM 原型 | `src/llm/` 适配层；Function Calling/JSON 输出校验；每任务 2 次主调用 + 1 次修复重试；失败降级 Mock；报告数字只来自面积 JSON | 2026-12-31（1 月 1 日缓冲） |
| 6 | **端到端 API 测试 + 20 条指令集 + 错误/重试验证** | 步骤 4、5 | 成功、失败、Mock 三条路径通过；参数缺失追问、工具失败、重试、501 KG 接口和报告数字一致性验证；至少 20 条测试指令 | 2027-01-02 |
| 7 | **M3 评审与 M4 交接** | 步骤 1～6 | M3 评审记录、缺陷清单、M4 前端输入清单、启动与接口说明 | 2027-01-03 |

> 2026-12-20 进展：步骤 1～7 全部完成。M3-03 20/20 指令通过；M3-01、M3-02、M3-03 记录和 M3 评审/M4 交接见 [M3-01](../10-reviews/M3_01_TOOLSET_API_WORKER_RECORD.md)、[M3-02](../10-reviews/M3_02_RESULTS_LLM_ADAPTER_RECORD.md)、[M3-03](../10-reviews/M3_03_ACCEPTANCE_REPORT.md)、[M3 评审](../10-reviews/M3_REVIEW_RECORD.md)、[M4 交接](../10-reviews/M4_HANDOFF_CHECKLIST.md)。下一步进入 M4-01 前端展示页面。

### 并行关系

```text
Step 1: Freeze API + tool contracts
  |
  +--> Step 2: Toolset v0.1
  |         |
  +--> Step 3: SQLite + Worker + DAG
            |
            +--> Step 4: Flask API + validation
            |         |
            |         +--> Step 5: DeepSeek/Mock + report + persistence
            |                     |
            +---------------------+--> Step 6: E2E tests + 20 instructions
                                       |
                                       +--> Step 7: M3 review + M4 handoff
```

## 4. 阶段三原任务逐项判定

| 原阶段三任务 | 当前处理 | MVP 说明 |
|---|---|---|
| 将预处理、分割、面积计算、知识图谱查询封装为工具 | M3 必须做（知识图谱仅占位） | 预处理/分割/面积/报告封装为 Python 工具；知识图谱工具固定返回 `KG_NOT_ENABLED` |
| 定义每个工具的结构化输入、输出和错误码 | M3 必须做 | 与 `API_SPEC.md`、`DATA_FORMATS_AND_NAMING.md` 对齐 |
| 实现大模型适配层和 Function Calling/JSON 输出 | M3 必须做 | 复用 DeepSeek `deepseek-flash` 验证结果和 Mock 原型；只输出受 Schema 校验的 JSON |
| 实现调度程序状态机和任务 DAG | 精简完成 | 单进程 Worker + SQLite；固定线性 DAG，不引入 Celery/Redis |
| 实现参数校验、缺失参数追问和异常提示 | M3 必须做 | 适配层 `plan_task`/`clarify_missing`；API 返回 `INVALID_REQUEST` 等统一错误 |
| 实现任务提交、状态查询和结果查询 API | M3 必须做 | 按 API 规范实现 `/api/v1/tasks...`、`/segmentation`、`/area`、`/report`、`/files` |
| 支持异步任务和进度显示 | 后端必须做，前端后移 M4 | 任务状态和 progress 通过轮询返回；M4 负责页面展示 |
| 实现知识图谱查询接口与检索增强流程 | 首版暂缓 | 只实现 `POST /api/v1/knowledge/query` 返回 `501 KG_NOT_ENABLED`；不建立知识事实和 RAG |
| 实现地图叠加、图表和基础报告生成 | 最小化完成 | 后端生成分类掩膜叠加图、面积柱状图、基础报告（模板/Mock/LLM）；交互式地图和页面在 M4 |
| 保存任务日志、模型版本和处理结果 | M3 必须做 | SQLite 状态/结果索引 + `outputs/runs/<task_id>/` 文件；包含日志、模型 ID、生成模式和错误信息 |

## 5. 可以搁置到后续复杂版本的内容

1. **完整知识图谱与检索增强**：知识提供人、100 条知识事实、图谱构建、RAG、知识问答 10 问验收；M3 仅保留接口 501。
2. **复杂前端与地图交互**：页面、上传、图层控制、响应式布局、用户操作说明属于 M4。
3. **多智能体自治与复杂调度**：首版只做固定任务 DAG 和单进程 Worker，不做自由规划的多智能体协作。
4. **生产级部署与并发**：不引入 Docker、Redis、Celery、Nginx、多用户登录、队列集群；本地 `127.0.0.1:8000` 即可。
5. **模型精度升级**：U-Net/SegFormer-B0、多时相、红边/短波红外、空间平滑等属于后续数据/模型改进，不在 M3 挤占接口和测试时间。

## 6. M3 验收标准（按 MVP 调整）

| 原阶段三验收标准 | MVP 保留/调整 | 验证方式 |
|---|---|---|
| 用户用自然语言提交“分区/影像分割并统计面积”后自动完成主流程 | 保留：自然语言经 LLM 适配层转成结构化任务并调用 API；主流程可自动完成 | 20 条智能体测试指令 + 固定样例端到端 |
| 缺少区域、日期或影像时追问而不是错误执行 | 保留 | 缺参测试用例返回追问或 `INVALID_REQUEST`，不启动错误任务 |
| 面积只能从计算工具返回，禁止大模型生成 | 保留且为硬约束 | 对照 `area_result.json` 检查报告中所有面积数值；禁止 LLM 自行算面积 |
| 单个工具失败时任务进入失败状态并保留错误信息 | 保留 | 模拟模型缺失/掩膜非法/推理失败/面积失败，核对 failed 状态、错误码和日志 |
| 工具集 v0.1、大模型适配模块、调度程序 v0.1、后端 API 服务、端到端 API 演示 | 保留 | M3-01～M3-03 交付物检查 |
| 知识图谱查询服务 | 调整为接口占位 | `/api/v1/knowledge/query` 固定返回 `501 KG_NOT_ENABLED`，不阻塞 M3 |
| 至少 20 条智能体测试指令集 | 保留 | 覆盖正常完成、缺参追问、工具失败、Mock 降级和 501 接口；至少 20 条（可为 10 条固定指令 × 2 次运行） |

> 模型精度提醒：M2 已记录 `rf_v1` 精度目标未达成；M3 验收的是 API 与调度流程跑通，不是作物分类精度达标。所有展示必须保留演示级精度限制。

## 7. M3 交付物

- 工具集 v0.1：样本/特征、分类、面积、报告工具和知识图谱占位工具；
- 大模型适配模块：DeepSeek `deepseek-flash` + Mock 兜底，支持 Function Calling/JSON 校验、重试、缺参追问；
- 调度程序 v0.1：SQLite 任务库、单进程 Worker、状态机、固定任务 DAG、任务日志；
- 后端 Flask API：`/api/v1/health`、`/samples`、`/tasks`、状态/结果/文件端点和知识图谱 501 接口；
- 最小可视化/图表与基础报告：分类掩膜图、面积表/图、模板/Mock/LLM 报告；
- 端到端 API 演示和至少 20 条智能体测试指令集；
- M3 评审记录与 M4 交接清单。

## 8. 风险与执行注意

| 风险 | 影响 | 应对 |
|---|---|---|
| 模型精度低，被误读为真实农业结果 | 演示结果不可信/需求偏差 | 所有输出带“推断参考标注、单人自标自核、流程验证、非正式农业统计”提示；M3 不宣称精度达标 |
| 模型权重不进 Git 导致新环境缺失 | `/tasks` 无法推理 | 启动检查和 `/health` 显示模型状态；缺失返回 `MODEL_NOT_FOUND`；按 M2-03 脚本重训 |
| DeepSeek 余额/网络不稳定 | 报告或自然语言步骤失败 | 环境变量管理 Key；2 次主调用 + 1 次修复重试；自动降级 Mock；当前余额约 ¥16 需人工监控 |
| 元旦假期导致关键联调中断 | M3 延期 | 12 月 31 日前完成主集成；1 月 1 日缓冲；1 月 2 日测试；1 月 3 日评审 |
| 知识图谱范围膨胀 | 挤压 API/测试 | 固定 501 占位，知识图谱完整实现后移后续版本 |
| 报告数字与面积不一致 | 违反验收硬指标 | 报告只引用 `area_result.json` 的数字；加入自动化一致性测试 |
| 单人开发和 SQLite 并发问题 | 任务状态错乱 | 单进程 Worker、最大并发 1、简单事务；不做多用户并发 |

## 9. M3 完成检查

- [ ] 工具输入输出和错误码契约冻结；
- [ ] 工具集 v0.1 与工具级测试通过；
- [ ] SQLite 任务库、单进程 Worker、状态机和任务日志可用；
- [ ] Flask `/api/v1` 端点与统一错误响应可用；
- [ ] DeepSeek/Mock 适配、重试和缺参追问可用；
- [ ] 面积与报告数字一致，报告包含限制说明；
- [ ] 成功、失败、Mock 三条端到端路径通过；
- [ ] 至少 20 条智能体测试指令集已保存；
- [ ] 知识图谱接口返回 `501 KG_NOT_ENABLED`；
- [ ] M3 评审记录与 M4 交接完成。

## 10. 相关文档

- [M2 评审记录](../10-reviews/M2_REVIEW_RECORD.md)
- [M3 API 交接清单](../10-reviews/M3_HANDOFF_CHECKLIST.md)
- [一个月任务看板](./ONE_MONTH_TASK_BOARD.md)
- [API 接口规范](../04-interfaces/API_SPEC.md)
- [数据格式与命名规范](../04-interfaces/DATA_FORMATS_AND_NAMING.md)
- [总体架构](../03-architecture/OVERALL_ARCHITECTURE.md)
- [LLM API 验证方案](../03-architecture/LLM_API_VALIDATION_PLAN.md)
- [M2 基线报告](../10-reviews/M2_BASELINE_REPORT.md)