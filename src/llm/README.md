# M3 LLM 适配器（DeepSeek / Mock）

本目录实现阶段三步骤 5 的大模型适配层：自然语言任务规划、缺参追问、报告摘要生成和报告数字一致性检查。所有流程都必须有确定性 Mock 兜底。

## 模块

| 文件 | 作用 |
|---|---|
| `config.py` | 从环境变量优先、本地 `.env` 兜底读取 LLM 配置；不打印或记录密钥 |
| `client.py` | OpenAI-compatible `/chat/completions` 客户端；支持 JSON 模式和 Function Calling 解析 |
| `mock.py` | 确定性任务规划、缺参追问、模板报告与 Mock 报告 |
| `adapter.py` | `LLMAdapter`：DeepSeek 主路径、重试/修复、Mock 降级、`plan_task`、`generate_report_bundle` 和 `report_consistency` |
| `reporting.py` | 面积表格式化、Markdown 面积表解析和逐行数字一致性校验 |

## 配置

优先读取环境变量，没有时读取仓库根目录 `.env`：

```dotenv
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=你的本地Key
LLM_MODEL=deepseek-flash
LLM_DISABLE_THINKING=1
LLM_TIMEOUT_SEC=30
LLM_MAX_TOKENS=600
LLM_RETRY_DELAY_SEC=0.2
```

> 不要把真实 API Key 写入 Git、日志、聊天记录或 API 响应。

## 任务规划（自然语言 → 结构化请求）

M3 不新增聊天端点。自然语言由 `LLMAdapter.plan_task()` 转为冻结的 `POST /api/v1/tasks` 请求，缺少区域/日期/样本时返回追问。

```python
from src.llm.adapter import LLMAdapter

adapter = LLMAdapter()  # 默认 primary；没有 Key 时自动使用确定性 Mock
result = adapter.plan_task("请分析石河子 2026-07-11 的棉花和玉米面积")
```

就绪输出示例：

```json
{
  "status": "ready",
  "task_request": {
    "sample_id": "shihezi_20260711_t45tvk_1024",
    "options": {
      "model_id": "rf_v1_20261218",
      "use_llm_report": true,
      "llm_mode": "primary"
    }
  },
  "missing_fields": [],
  "message": "已匹配到演示样本，可提交任务。"
}
```

缺少参数时输出：

```json
{
  "status": "needs_clarification",
  "task_request": null,
  "missing_fields": ["region", "date"],
  "message": "请补充区域和日期信息。"
}
```

规则：

- 缺少区域、日期或样本匹配失败时，返回 `needs_clarification`，不提交任务；
- 当前 MVP 只支持棉花、玉米和其他/背景；请求小麦时返回缺参/不支持说明；
- 输出 `task_request` 必须通过冻结的 `task_create_request.schema.json`；
- 缺参场景先由确定性规则阻断，不把缺失参数交给 LLM 猜测。

## 报告生成模式

| 模式 | 触发条件 | `generation_mode` |
|---|---|---|
| 模板 | `use_llm_report=false` | `template` |
| Mock | `llm_mode=mock` 或 LLM 不可用/输出不合格 | `mock` |
| LLM | 有 Key、`llm_mode=primary` 且输出通过校验 | `llm` |

报告实现约束：

- LLM 只生成定性 `summary` 和 `key_points`，禁止包含阿拉伯数字；
- 面积统计表由程序根据 `area_result.json` 生成；
- `report_consistency()` 逐行校验像元数、面积和占比，校验失败会降级 Mock；
- LLM 超时、429、5xx 重试 1 次后降级 Mock；JSON/Schema 不合格允许 1 次修复重试；单次操作最多 3 次调用。

## 测试

```powershell
python -X utf8 -m unittest tests.test_m3_02_llm_adapter -v
python -X utf8 -m unittest discover -s tests -v
```

单元测试使用注入的 fake client，不依赖网络或真实 API Key；DeepSeek 真实连通性和 JSON/Function Calling 结果见 `experiments/20261217-llm-api-validation/`。