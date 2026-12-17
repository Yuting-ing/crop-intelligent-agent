# 大模型 API 验证实验

用于验证 OpenAI-compatible 大模型 API 的 Function Calling、JSON 输出、延迟、tokens 和成本。

## 使用方式（PowerShell）

不要把 API Key 写入仓库或聊天记录，只在当前终端设置环境变量：

```powershell
$env:LLM_BASE_URL = "https://api.deepseek.com"
$env:LLM_API_KEY = "你的本地APIKey"
$env:LLM_MODEL = "deepseek-flash"
$env:LLM_DISABLE_THINKING = "1"
$env:LLM_INPUT_PRICE_PER_M = "2"
$env:LLM_OUTPUT_PRICE_PER_M = "8"
python -X utf8 .\experiments\20261217-llm-api-validation\validate_openai_compatible.py --mode both --runs 5
```

说明：

- `deepseek-flash` 是 DeepSeek 官方文档当前推荐的模型名（2026-12-17 查询，对应 `DeepSeek-V4.1-Flash-1214`）。
- `LLM_DISABLE_THINKING=1` 会向请求体加入 `"thinking": {"type": "disabled"}`，适合参数提取/JSON验证，能减少不必要的思考 tokens。
- 上述价格按高峰时段、缓存未命中填写；如果使用空闲时段或其他模型，请按官方最新价格页修改。

不同厂商的 Base URL 示例（具体以官方文档为准）：

- DeepSeek：`https://api.deepseek.com`
- 阿里云百炼兼容模式：`https://dashscope.aliyuncs.com/compatible-mode/v1`
- Moonshot：`https://api.moonshot.cn/v1`
- 硅基流动：`https://api.siliconflow.cn/v1`

如果厂商不支持 `response_format={"type":"json_object"}`，可先只运行工具调用模式：

```powershell
python -X utf8 .\experiments\20261217-llm-api-validation\validate_openai_compatible.py --mode tool --runs 3
```

## 输出内容

脚本会输出每次请求的 HTTP 状态、JSON 解析结果、字段校验、工具调用情况、延迟、token 用量和根据环境变量价格计算的估算成本，最后汇总通过率与 p50/p95 延迟。

该脚本只用于验证，不向仓库写入 API Key，也不自动产生生产任务。

## JSON 模式说明

JSON 模式测试会把对应的 JSON Schema 明确写入系统提示词，再用 `response_format={"type":"json_object"}` 请求模型输出，确保测试的是模型遵循字段约束的能力，而不是让模型猜测字段名。2026-12-17 首次完整测试中，JSON 输出均可解析，但旧脚本未在 JSON 模式附带 Schema，导致部分用例缺少字段；脚本已修正，需要重新运行 `--mode json --runs 5` 复核。

## Mock 离线兜底

不调用网络或模型时，可运行：

```powershell
python -X utf8 .\experiments\20261217-llm-api-validation\mock_fallback.py --demo
```

它会返回固定结构化的任务规划 JSON 和基于已计算面积的报告 JSON，供现场演示在网络或 API 故障时降级使用。
