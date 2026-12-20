"""OpenAI-compatible JSON chat client for DeepSeek."""

import copy
import json
import re
from typing import Any, Dict, List, Optional

import requests

from .config import load_llm_settings


class LLMError(Exception):
    """Base class for LLM adapter failures."""


class LLMUnavailableError(LLMError):
    """Configuration or non-retryable service failure."""


class LLMTransientError(LLMError):
    """Timeout, 429 or 5xx failure that may be retried once."""


class LLMResponseError(LLMError):
    """HTTP 200 but invalid or unusable JSON response."""


def normalize_endpoint(base_url: str) -> str:
    base = str(base_url).rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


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


class OpenAICompatibleClient:
    """Single-call client; retry/fallback policy lives in LLMAdapter."""

    def __init__(self, settings: Optional[Dict[str, Any]] = None, session: Any = None):
        self.settings = settings or load_llm_settings()
        self.session = session or requests.Session()
        self.endpoint = normalize_endpoint(self.settings.get("base_url", "https://api.deepseek.com"))

    def is_configured(self) -> bool:
        return bool(str(self.settings.get("api_key") or "").strip())

    def chat_json(
        self,
        messages: List[Dict[str, Any]],
        response_schema: Optional[Dict[str, Any]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        api_key = str(self.settings.get("api_key") or "").strip()
        if not api_key:
            raise LLMUnavailableError("LLM_API_KEY not configured")

        message_list = [copy.deepcopy(message) for message in messages]
        payload: Dict[str, Any] = {
            "model": self.settings.get("model", "deepseek-flash"),
            "messages": message_list,
            "temperature": float(temperature),
            "max_tokens": int(max_tokens or self.settings.get("max_tokens", 600)),
        }
        if self.settings.get("disable_thinking"):
            payload["thinking"] = {"type": "disabled"}

        if tools:
            payload["tools"] = [{"type": "function", "function": item} for item in tools]
            payload["tool_choice"] = tool_choice or "auto"
        elif response_schema is not None:
            schema_text = json.dumps(response_schema, ensure_ascii=False, separators=(",", ":"))
            instruction = (
                "必须只输出一个符合以下 JSON Schema 的合法 JSON 对象，"
                "不要 Markdown 代码块，不要遗漏 required 字段：" + schema_text
            )
            if message_list and message_list[0].get("role") == "system":
                message_list[0]["content"] = str(message_list[0].get("content", "")) + " " + instruction
            else:
                message_list.insert(0, {"role": "system", "content": instruction})
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": "Bearer %s" % api_key,
            "Content-Type": "application/json",
            "User-Agent": "crop-agent-m3-llm-adapter",
        }
        try:
            response = self.session.post(
                self.endpoint,
                headers=headers,
                json=payload,
                timeout=float(self.settings.get("timeout_sec", 30.0)),
            )
        except requests.Timeout as exc:
            raise LLMTransientError("LLM request timeout: %s" % exc)
        except requests.ConnectionError as exc:
            raise LLMTransientError("LLM connection failed: %s" % exc)
        except requests.RequestException as exc:
            raise LLMTransientError("LLM request failed: %s" % exc)

        status = int(response.status_code)
        if status == 429 or status >= 500:
            raise LLMTransientError("LLM transient HTTP %d" % status)
        if status != 200:
            raise LLMUnavailableError("LLM HTTP %d" % status)

        try:
            body = response.json()
            message = body["choices"][0]["message"]
        except Exception as exc:
            raise LLMResponseError("Invalid chat completion envelope: %s" % exc)

        raw: Any = None
        if tools:
            tool_calls = message.get("tool_calls") or []
            if tool_calls:
                raw = (((tool_calls[0] or {}).get("function") or {}).get("arguments"))
            else:
                raw = message.get("content")
        else:
            raw = message.get("content")

        parsed = parse_json_payload(raw)
        if parsed is None:
            raise LLMResponseError("Model output is not valid JSON")
        return {
            "data": parsed,
            "usage": body.get("usage") or {},
            "http_status": status,
            "raw": body,
        }