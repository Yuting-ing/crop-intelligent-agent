#!/usr/bin/env python3
"""Validate function calling and JSON output for an OpenAI-compatible LLM API.

The script reads credentials from environment variables and never writes them
to disk or prints them. Requires the `requests` package.
"""

import argparse
import json
import math
import os
import re
import statistics
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import requests


CASES: List[Dict[str, Any]] = [
    {
        "name": "plan_task",
        "validator": "plan_task",
        "system": "你是农业遥感智能体的任务规划器。只输出 JSON 对象，不要 Markdown 代码块。",
        "user": "请分析新疆石河子区域2026年7月11日的棉花和玉米种植面积。",
        "tool": {
            "name": "submit_task_plan",
            "description": "提交结构化的遥感任务规划参数",
            "parameters": {
                "type": "object",
                "properties": {
                    "intent": {"type": "string"},
                    "region": {"type": "string"},
                    "date": {"type": "string"},
                    "crops": {"type": "array", "items": {"type": "string"}},
                    "needs_clarification": {"type": "boolean"},
                },
                "required": ["intent", "region", "date", "crops", "needs_clarification"],
                "additionalProperties": False,
            },
        },
    },
    {
        "name": "clarify_missing",
        "validator": "clarify_missing",
        "system": "你是农业遥感智能体的任务规划器。信息不足时不要编造参数。只输出 JSON 对象，不要 Markdown 代码块。",
        "user": "帮我分析一下农作物面积。",
        "tool": {
            "name": "submit_task_plan",
            "description": "提交结构化的遥感任务规划参数，信息不足时标记需要澄清",
            "parameters": {
                "type": "object",
                "properties": {
                    "intent": {"type": "string"},
                    "region": {"type": "string"},
                    "date": {"type": "string"},
                    "crops": {"type": "array", "items": {"type": "string"}},
                    "needs_clarification": {"type": "boolean"},
                },
                "required": ["intent", "region", "date", "crops", "needs_clarification"],
                "additionalProperties": False,
            },
        },
    },
    {
        "name": "report_consistency",
        "validator": "report_consistency",
        "system": "你是农业遥感报告生成器。只能使用给定计算结果，不能编造或修改数值。只输出 JSON 对象，不要 Markdown 代码块。",
        "user": "请根据以下结果生成 JSON 报告：棉花 12.34 km²，玉米 8.76 km²。必须包含 summary 和 area_km2 字段。",
        "tool": {
            "name": "submit_area_report",
            "description": "提交与工具计算结果一致的面积报告",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                    "area_km2": {
                        "type": "object",
                        "properties": {
                            "棉花": {"type": "number"},
                            "玉米": {"type": "number"},
                        },
                        "required": ["棉花", "玉米"],
                        "additionalProperties": False,
                    },
                },
                "required": ["summary", "area_km2"],
                "additionalProperties": False,
            },
        },
    },
]


def parse_json_payload(raw: Any) -> Optional[Any]:
    if isinstance(raw, (dict, list)):
        return raw
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except Exception:
            return None
    return None


def collect_numbers(value: Any) -> List[float]:
    numbers: List[float] = []
    if isinstance(value, bool):
        return numbers
    if isinstance(value, (int, float)):
        numbers.append(float(value))
    elif isinstance(value, dict):
        for item in value.values():
            numbers.extend(collect_numbers(item))
    elif isinstance(value, list):
        for item in value:
            numbers.extend(collect_numbers(item))
    return numbers


def validate_case(case_name: str, data: Any) -> Tuple[bool, str]:
    if not isinstance(data, dict):
        return False, "result is not a JSON object"
    if case_name == "plan_task":
        required = ["intent", "region", "date", "crops", "needs_clarification"]
        if any(k not in data for k in required):
            return False, "missing required keys"
        ok = (
            data.get("needs_clarification") is False
            and "2026-07-11" in str(data.get("date", ""))
            and "石河子" in str(data.get("region", ""))
            and isinstance(data.get("crops"), list)
            and "棉花" in data.get("crops", [])
            and "玉米" in data.get("crops", [])
        )
        return ok, "ok" if ok else "semantic fields do not match expected values"
    if case_name == "clarify_missing":
        if "needs_clarification" not in data:
            return False, "missing needs_clarification"
        ok = data.get("needs_clarification") is True
        return ok, "ok" if ok else "expected needs_clarification=true"
    if case_name == "report_consistency":
        if "summary" not in data or "area_km2" not in data:
            return False, "missing summary or area_km2"
        nums = collect_numbers(data)
        has_cotton = any(abs(n - 12.34) < 1e-3 for n in nums)
        has_corn = any(abs(n - 8.76) < 1e-3 for n in nums)
        ok = isinstance(data.get("summary"), str) and has_cotton and has_corn
        return ok, "ok" if ok else "fixed area values were not preserved"
    return False, "unknown test case"


def normalize_endpoint(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def percentile(values: Sequence[float], p: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * p
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def estimate_cost(usage: Dict[str, Any], input_price: float, output_price: float) -> float:
    prompt_tokens = float(usage.get("prompt_tokens") or 0)
    completion_tokens = float(usage.get("completion_tokens") or 0)
    return prompt_tokens / 1_000_000.0 * input_price + completion_tokens / 1_000_000.0 * output_price


def call_case(
    session: requests.Session,
    endpoint: str,
    api_key: str,
    model: str,
    case: Dict[str, Any],
    mode: str,
    max_tokens: int,
    timeout: int,
    json_object_mode: bool,
    disable_thinking: bool,
    input_price: float,
    output_price: float,
) -> Dict[str, Any]:
    messages = [
        {"role": "system", "content": case["system"]},
        {"role": "user", "content": case["user"]},
    ]
    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    if disable_thinking:
        payload["thinking"] = {"type": "disabled"}
    expected_tool = case["tool"]["name"]
    if mode == "tool":
        payload["tools"] = [{"type": "function", "function": case["tool"]}]
        payload["tool_choice"] = "auto"
    else:
        schema_text = json.dumps(case["tool"]["parameters"], ensure_ascii=False, separators=(",", ":"))
        messages[0]["content"] += (
            " 必须只输出一个符合以下 JSON Schema 的合法 JSON 对象，"
            "不要 Markdown 代码块，不要遗漏 required 字段：" + schema_text
        )
        if json_object_mode:
            payload["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "crop-agent-llm-validator",
    }
    start = time.time()
    result: Dict[str, Any] = {
        "case": case["name"],
        "mode": mode,
        "http_status": None,
        "latency_sec": None,
        "json_valid": False,
        "schema_valid": False,
        "tool_called": False,
        "tool_name_correct": False,
        "accepted": False,
        "error": None,
        "usage": {},
        "cost_estimate": 0.0,
    }
    try:
        response = session.post(endpoint, headers=headers, json=payload, timeout=timeout)
        result["latency_sec"] = round(time.time() - start, 3)
        result["http_status"] = response.status_code
        if response.status_code != 200:
            result["error"] = f"HTTP {response.status_code}: {response.text[:300]}"
            return result
        body = response.json()
        result["usage"] = body.get("usage") or {}
        result["cost_estimate"] = estimate_cost(result["usage"], input_price, output_price)
        choices = body.get("choices") or []
        if not choices:
            result["error"] = "response has no choices"
            return result
        message = choices[0].get("message") or {}
        raw_payload: Any = None
        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            result["tool_called"] = True
            function = tool_calls[0].get("function") or {}
            tool_name = function.get("name")
            result["tool_name_correct"] = tool_name == expected_tool
            raw_payload = function.get("arguments")
        else:
            raw_payload = message.get("content")
        parsed = parse_json_payload(raw_payload)
        result["json_valid"] = parsed is not None
        if parsed is None:
            result["error"] = "JSON parse failed"
            return result
        schema_ok, reason = validate_case(case["name"], parsed)
        result["schema_valid"] = schema_ok
        result["error"] = None if schema_ok else reason
        if mode == "tool":
            result["accepted"] = schema_ok and result["tool_called"] and result["tool_name_correct"]
        else:
            result["accepted"] = schema_ok
    except Exception as exc:
        result["latency_sec"] = round(time.time() - start, 3)
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def summarize(results: List[Dict[str, Any]], input_price: float, output_price: float) -> Dict[str, Any]:
    count = len(results)
    latencies = [r["latency_sec"] for r in results if isinstance(r.get("latency_sec"), (int, float))]
    usage_totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    for result in results:
        usage = result.get("usage") or {}
        for key in usage_totals:
            usage_totals[key] += int(usage.get(key) or 0)
    total_cost = sum(float(r.get("cost_estimate") or 0) for r in results)
    return {
        "requests": count,
        "accepted": sum(1 for r in results if r.get("accepted")),
        "accepted_rate": round(sum(1 for r in results if r.get("accepted")) / count, 4) if count else 0,
        "json_valid_rate": round(sum(1 for r in results if r.get("json_valid")) / count, 4) if count else 0,
        "schema_valid_rate": round(sum(1 for r in results if r.get("schema_valid")) / count, 4) if count else 0,
        "tool_call_rate": round(sum(1 for r in results if r.get("tool_called")) / count, 4) if count else 0,
        "latency_p50_sec": round(percentile(latencies, 0.5), 3) if latencies else None,
        "latency_p95_sec": round(percentile(latencies, 0.95), 3) if latencies else None,
        "usage": usage_totals,
        "cost_estimate": round(total_cost, 6),
        "input_price_per_million": input_price,
        "output_price_per_million": output_price,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an OpenAI-compatible LLM API")
    parser.add_argument("--mode", choices=["tool", "json", "both"], default="both")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--max-tokens", type=int, default=500)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--no-json-object", action="store_true", help="Do not send response_format=json_object")
    parser.add_argument("--output", help="Optional path to write JSON results")
    args = parser.parse_args()

    base_url = os.getenv("LLM_BASE_URL", "").strip()
    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    if not base_url or not api_key or not model:
        print("Missing required environment variables: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL", file=sys.stderr)
        return 2
    input_price = float(os.getenv("LLM_INPUT_PRICE_PER_M", "0") or 0)
    output_price = float(os.getenv("LLM_OUTPUT_PRICE_PER_M", "0") or 0)
    disable_thinking = os.getenv("LLM_DISABLE_THINKING", "").strip().lower() in ("1", "true", "yes", "on")
    endpoint = normalize_endpoint(base_url)
    modes = ["tool", "json"] if args.mode == "both" else [args.mode]
    session = requests.Session()
    results: List[Dict[str, Any]] = []

    print(f"Endpoint: {endpoint}")
    print(f"Model: {model}")
    print(f"Modes: {', '.join(modes)} | Runs per case: {args.runs}")
    print(f"Thinking: {'disabled' if disable_thinking else 'provider default'}")
    print("Note: set LLM_INPUT_PRICE_PER_M and LLM_OUTPUT_PRICE_PER_M for cost estimates.\n")

    for mode in modes:
        for case in CASES:
            for run in range(1, args.runs + 1):
                result = call_case(
                    session, endpoint, api_key, model, case, mode,
                    args.max_tokens, args.timeout, not args.no_json_object,
                    disable_thinking, input_price, output_price,
                )
                results.append(result)
                print(
                    f"[{mode}/{case['name']} #{run}] "
                    f"http={result['http_status']} accepted={result['accepted']} "
                    f"json={result['json_valid']} schema={result['schema_valid']} "
                    f"tool={result['tool_called']} latency={result['latency_sec']}s "
                    f"error={result['error']}"
                )

    summary = summarize(results, input_price, output_price)
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump({"summary": summary, "results": results}, handle, ensure_ascii=False, indent=2)
        print(f"Detailed results written to: {args.output}")
    return 0 if summary["accepted_rate"] >= 0.9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
