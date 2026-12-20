"""DeepSeek/Mock adapter with clarification and report consistency checks."""

import copy
import json
import time
from typing import Any, Callable, Dict, List, Optional

from jsonschema import Draft7Validator, FormatChecker

from ..services.contracts import (
    DEFAULT_MODEL_ID,
    DEFAULT_SAMPLE,
    DEFAULT_SAMPLE_ID,
    validation_errors,
)
from .client import (
    LLMResponseError,
    LLMTransientError,
    LLMUnavailableError,
    OpenAICompatibleClient,
)
from .config import load_llm_settings
from .mock import (
    deterministic_plan,
    has_digits,
    mock_report_bundle,
    template_report_bundle,
)
from .reporting import check_report_consistency

MAX_LLM_CALLS = 3

PLAN_LLM_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["status", "sample_id", "missing_fields", "message"],
    "properties": {
        "status": {"type": "string", "enum": ["ready", "needs_clarification"]},
        "sample_id": {"type": "string"},
        "missing_fields": {"type": "array", "items": {"type": "string"}},
        "message": {"type": "string", "minLength": 1},
    },
}

REPORT_SUMMARY_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "key_points"],
    "properties": {
        "summary": {"type": "string", "minLength": 1},
        "key_points": {"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}},
    },
}


def _schema_errors(data: Any, schema: Dict[str, Any]) -> List[str]:
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(data), key=lambda item: list(item.path))
    return [error.message for error in errors]


class LLMAdapter:
    """OpenAI-compatible DeepSeek adapter with deterministic Mock fallback."""

    def __init__(
        self,
        settings: Optional[Dict[str, Any]] = None,
        client: Any = None,
        env: Optional[Dict[str, str]] = None,
        env_file: Optional[Any] = None,
        mode: str = "primary",
    ):
        if settings is not None:
            self.settings = dict(settings)
        elif client is not None and getattr(client, "settings", None) is not None:
            self.settings = dict(client.settings)
        else:
            self.settings = load_llm_settings(env=env, env_file=env_file)
        self.client = client or OpenAICompatibleClient(settings=self.settings)
        self.mode = str(mode or "primary").lower()
        if self.mode not in ("primary", "mock"):
            self.mode = "primary"
        self.last_call_count = 0

    def is_configured(self) -> bool:
        if hasattr(self.client, "is_configured"):
            try:
                return bool(self.client.is_configured())
            except Exception:
                return False
        return bool(str(self.settings.get("api_key") or "").strip())

    def _repair_messages(self, messages: List[Dict[str, Any]], reason: str) -> List[Dict[str, Any]]:
        repaired = [copy.deepcopy(message) for message in messages]
        repaired.append(
            {
                "role": "user",
                "content": (
                    "上一次输出未通过校验：%s。请严格按 JSON Schema 重新输出，"
                    "只返回一个 JSON 对象，不要 Markdown 代码块。" % reason
                ),
            }
        )
        return repaired

    def _call_with_recovery(
        self,
        messages: List[Dict[str, Any]],
        response_schema: Dict[str, Any],
        validator: Callable[[Any], List[str]],
        max_tokens: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        self.last_call_count = 0
        network_retries_left = 1
        repair_retries_left = 1
        current_messages = [copy.deepcopy(message) for message in messages]
        retry_delay = float(self.settings.get("retry_delay_sec", 0.2))

        while self.last_call_count < MAX_LLM_CALLS:
            self.last_call_count += 1
            try:
                response = self.client.chat_json(
                    current_messages,
                    response_schema=response_schema,
                    max_tokens=max_tokens,
                )
                data = response.get("data") if isinstance(response, dict) and "data" in response else response
                errors = _schema_errors(data, response_schema)
                if not errors:
                    errors = validator(data)
                if not errors:
                    return data
                reason = "; ".join(errors)
            except LLMTransientError as exc:
                reason = str(exc)
                if network_retries_left > 0 and self.last_call_count < MAX_LLM_CALLS:
                    network_retries_left -= 1
                    if retry_delay > 0:
                        time.sleep(retry_delay)
                    continue
                return None
            except LLMUnavailableError:
                return None
            except LLMResponseError as exc:
                reason = str(exc)
            except Exception as exc:
                reason = "unexpected adapter error: %s" % exc

            if repair_retries_left > 0 and self.last_call_count < MAX_LLM_CALLS:
                repair_retries_left -= 1
                current_messages = self._repair_messages(messages, reason)
                continue
            return None
        return None

    def plan_task(
        self,
        user_text: str,
        available_samples: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        deterministic = deterministic_plan(user_text, available_samples)
        if deterministic["status"] != "ready":
            return deterministic
        if self.mode != "primary" or not self.is_configured():
            return deterministic

        sample_ids = list(available_samples) if available_samples else [DEFAULT_SAMPLE_ID]
        catalog = []
        for sample_id in sample_ids:
            if sample_id == DEFAULT_SAMPLE_ID:
                catalog.append(
                    {
                        "sample_id": sample_id,
                        "title": DEFAULT_SAMPLE["title"],
                        "region": DEFAULT_SAMPLE["region"],
                        "image_id": DEFAULT_SAMPLE["image_id"],
                        "acquire_date": DEFAULT_SAMPLE["acquire_date"],
                    }
                )
            else:
                catalog.append({"sample_id": sample_id})

        system_prompt = (
            "你是农业遥感智能体任务规划器。根据用户文字和可用样本返回 JSON 对象，"
            "字段为 status、sample_id、missing_fields、message。只允许在可用样本中选择 sample_id；"
            "信息不足或样本不匹配时 status 必须为 needs_clarification 且 sample_id 为空字符串；"
            "不要编造样本或面积数字。可用样本：" + json.dumps(catalog, ensure_ascii=False)
        )
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": str(user_text)}]
        expected_sample_id = deterministic["task_request"]["sample_id"]

        def semantic_validator(data: Any) -> List[str]:
            errors: List[str] = []
            if data.get("status") != "ready":
                errors.append("deterministic input is complete, so status must be ready")
            if data.get("sample_id") != expected_sample_id:
                errors.append("sample_id must be %s" % expected_sample_id)
            if data.get("missing_fields"):
                errors.append("missing_fields must be empty when status is ready")
            return errors

        result = self._call_with_recovery(
            messages,
            PLAN_LLM_SCHEMA,
            semantic_validator,
            max_tokens=400,
        )
        if result is None:
            return deterministic
        options = copy.deepcopy(deterministic["task_request"]["options"])
        task_request = {"sample_id": result["sample_id"], "options": options}
        if validation_errors("task_create_request.schema.json", task_request):
            return deterministic
        return {
            "status": "ready",
            "task_request": task_request,
            "missing_fields": [],
            "message": result.get("message") or deterministic["message"],
        }

    def generate_report_bundle(
        self,
        area_result: Dict[str, Any],
        use_llm_report: bool = True,
        llm_mode: str = "primary",
    ) -> Dict[str, Any]:
        if not use_llm_report:
            return template_report_bundle()
        if str(llm_mode).lower() == "mock" or self.mode != "primary" or not self.is_configured():
            return mock_report_bundle()

        class_names = [str(item.get("name", "")) for item in area_result.get("classes", [])]
        system_prompt = (
            "你是农业遥感报告助手。只返回 JSON 对象，字段为 summary（字符串）和 key_points（字符串数组）。"
            "summary 和 key_points 只能做定性说明，绝对不能包含任何阿拉伯数字、面积数值或百分比；"
            "所有数字由程序生成的面积表展示。必须说明结果仅用于流程验证。"
        )
        user_prompt = (
            "请根据以下信息生成简短摘要和要点。分类类别：%s；标注质量：inferred_reference_only；"
            "模型未达到阶段一精度目标。禁止出现任何数字。"
            % json.dumps(class_names, ensure_ascii=False)
        )
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]

        def semantic_validator(data: Any) -> List[str]:
            errors: List[str] = []
            if has_digits(data.get("summary", "")):
                errors.append("summary must not contain digits")
            for index, point in enumerate(data.get("key_points", [])):
                if has_digits(point):
                    errors.append("key_points[%d] must not contain digits" % index)
            return errors

        result = self._call_with_recovery(
            messages,
            REPORT_SUMMARY_SCHEMA,
            semantic_validator,
            max_tokens=400,
        )
        if result is None:
            return mock_report_bundle()
        return {
            "summary": result["summary"],
            "key_points": result["key_points"],
            "generation_mode": "llm",
        }

    def report_consistency(self, report_content: str, area_result: Dict[str, Any]) -> Dict[str, Any]:
        return check_report_consistency(report_content, area_result)