"""Deterministic offline Mock and template responses for M3-02."""

import re
from typing import Any, Dict, List, Optional

from ..services.contracts import DEFAULT_MODEL_ID, DEFAULT_SAMPLE, DEFAULT_SAMPLE_ID, validation_errors

DATE_RE = re.compile(r"(20\d{2})\s*[-/年\.]\s*(\d{1,2})\s*[-/月\.]\s*(\d{1,2})\s*日?")
REGION_TOKENS = ("石河子", "玛纳斯", "shihezi", "manas")


def has_digits(text: str) -> bool:
    return bool(re.search(r"[0-9０-９]", str(text)))


def _extract_date(text: str) -> Optional[str]:
    match = DATE_RE.search(text)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    return "%04d-%02d-%02d" % (year, month, day)


def _region_present(text: str) -> bool:
    lowered = text.lower()
    return any(token.lower() in lowered for token in REGION_TOKENS)


def deterministic_plan(user_text: str, available_samples: Optional[List[str]] = None) -> Dict[str, Any]:
    """Deterministic natural-language-to-structured-request planner.

    It intentionally refuses to guess region/date/sample and asks for missing
    fields instead. It also rejects unsupported crops in the MVP.
    """
    text = str(user_text or "").strip()
    if not text:
        return {
            "status": "needs_clarification",
            "task_request": None,
            "missing_fields": ["region", "date"],
            "message": "请提供分析区域、日期或影像/样本信息。",
        }

    lowered = text.lower()
    if any(token in text for token in ("小麦", "水稻")) or any(token in lowered for token in ("wheat", "rice")):
        return {
            "status": "needs_clarification",
            "task_request": None,
            "missing_fields": ["crops"],
            "message": "当前 MVP 仅支持棉花、玉米和其他/背景，不支持小麦或水稻。",
        }

    sample_ids = list(available_samples) if available_samples else [DEFAULT_SAMPLE_ID]
    if DEFAULT_SAMPLE_ID not in sample_ids:
        return {
            "status": "needs_clarification",
            "task_request": None,
            "missing_fields": ["sample_id"],
            "message": "当前没有可匹配的已注册演示样本。",
        }

    region_ok = _region_present(text)
    date_value = _extract_date(text)
    missing_fields: List[str] = []
    if not region_ok:
        missing_fields.append("region")
    if date_value is None:
        missing_fields.append("date")
    if missing_fields:
        labels = []
        if "region" in missing_fields:
            labels.append("区域（如石河子/玛纳斯）")
        if "date" in missing_fields:
            labels.append("日期（如 2026-07-11）")
        return {
            "status": "needs_clarification",
            "task_request": None,
            "missing_fields": missing_fields,
            "message": "请补充" + "和".join(labels) + "信息。",
        }

    expected_date = str(DEFAULT_SAMPLE["acquire_date"])
    if date_value != expected_date:
        return {
            "status": "needs_clarification",
            "task_request": None,
            "missing_fields": ["date"],
            "message": "当前可用演示样本仅支持 %s，请确认日期。" % expected_date,
        }

    llm_mode = "mock" if ("mock" in lowered or "离线" in text) else "primary"
    use_llm_report = False if any(
        token in lowered for token in ("模板", "template", "不用大模型", "不使用大模型")
    ) else True
    task_request = {
        "sample_id": DEFAULT_SAMPLE_ID,
        "options": {
            "model_id": DEFAULT_MODEL_ID,
            "use_llm_report": use_llm_report,
            "llm_mode": llm_mode,
        },
    }
    errors = validation_errors("task_create_request.schema.json", task_request)
    if errors:
        return {
            "status": "needs_clarification",
            "task_request": None,
            "missing_fields": ["sample_id"],
            "message": "无法生成合法的任务请求，请补充信息。",
        }
    return {
        "status": "ready",
        "task_request": task_request,
        "missing_fields": [],
        "message": "已匹配到演示样本，可提交任务。",
    }


def mock_report_bundle() -> Dict[str, Any]:
    return {
        "summary": "本次分析由农作物智能体流程基线完成，分类与面积结果由确定性工具计算，详细数据见下方面积表。",
        "key_points": [
            "当前掩膜为推断参考标注，不是准确真值。",
            "流程基线未达到阶段一初定精度目标。",
            "预测面积只用于流程演示，不是正式农业统计。",
        ],
        "generation_mode": "mock",
    }


def template_report_bundle() -> Dict[str, Any]:
    return {
        "summary": "本次分析使用固定模板生成报告，面积统计由面积工具直接计算。",
        "key_points": [
            "报告数字逐项来自面积结果文件。",
            "当前结果仅用于流程验证和演示。",
        ],
        "generation_mode": "template",
    }