"""Configuration loading for the OpenAI-compatible LLM adapter."""

import os
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"


def parse_env_file(path: Path) -> Dict[str, str]:
    """Read KEY=VALUE lines without logging or exposing values."""
    values: Dict[str, str] = {}
    path = Path(path)
    if not path.exists():
        return values
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] in ("'", '"') and value[-1] == value[0]:
            value = value[1:-1]
        if key and key not in values:
            values[key] = value
    return values


def _as_int(value: Any, default: int) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def load_llm_settings(
    env: Optional[Dict[str, str]] = None,
    env_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load settings from environment first, then local .env, then defaults."""
    environment = dict(os.environ) if env is None else dict(env)
    file_values = parse_env_file(Path(env_file) if env_file is not None else DEFAULT_ENV_FILE)

    def get(name: str, default: str = "") -> str:
        value = environment.get(name)
        if value is not None and str(value).strip() != "":
            return str(value).strip()
        file_value = file_values.get(name)
        if file_value is not None and str(file_value).strip() != "":
            return str(file_value).strip()
        return default

    disable_thinking = get("LLM_DISABLE_THINKING", "1").lower() in ("1", "true", "yes", "on")
    return {
        "base_url": get("LLM_BASE_URL", "https://api.deepseek.com"),
        "api_key": get("LLM_API_KEY", ""),
        "model": get("LLM_MODEL", "deepseek-flash"),
        "disable_thinking": disable_thinking,
        "timeout_sec": _as_float(get("LLM_TIMEOUT_SEC", "30"), 30.0),
        "max_tokens": _as_int(get("LLM_MAX_TOKENS", "600"), 600),
        "retry_delay_sec": _as_float(get("LLM_RETRY_DELAY_SEC", "0.2"), 0.2),
    }


def is_llm_configured(settings: Optional[Dict[str, Any]] = None) -> bool:
    config = settings or load_llm_settings()
    return bool(str(config.get("api_key") or "").strip())