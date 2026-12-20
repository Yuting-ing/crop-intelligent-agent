"""Load frozen M3 contracts, defaults and JSON Schema validators."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

from jsonschema import Draft7Validator, FormatChecker

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_DIR = REPO_ROOT / "docs" / "04-interfaces" / "contracts" / "m3_v1"
SCHEMA_DIR = CONTRACT_DIR / "schemas"


def _load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


API_CONTRACT = _load_json(CONTRACT_DIR / "api_contract.json")
TOOL_CONTRACTS = _load_json(CONTRACT_DIR / "tool_contracts.json")
TASK_STATE_MACHINE = _load_json(CONTRACT_DIR / "task_state_machine.json")
ERROR_CODES = {
    item["code"]: item for item in _load_json(CONTRACT_DIR / "error_codes.json")["errors"]
}

DEFAULT_MODEL_ID = API_CONTRACT["default_model_id"]
DEFAULT_SAMPLE_ID = API_CONTRACT["default_sample_id"]
CLASS_MAP_VERSION = API_CONTRACT["class_map_version"]
SAMPLE_REGISTRY = TOOL_CONTRACTS["sample_registry"]
DEFAULT_MODEL_DIR = REPO_ROOT / "models" / "rf" / "v1_20261218"
DEFAULT_DB_PATH = REPO_ROOT / "outputs" / "runtime" / "tasks.db"
DEFAULT_OUTPUT_ROOT = REPO_ROOT / "outputs" / "runs"
DEFAULT_TOOL_CACHE_DIR = REPO_ROOT / "outputs" / "tool_cache"

_DOWNLOAD_ENDPOINT = next(item for item in API_CONTRACT["endpoints"] if item["id"] == "download_file")
ALLOWED_FILENAMES = tuple(_DOWNLOAD_ENDPOINT["allowed_filenames"])
FILE_CONTENT_TYPES = dict(_DOWNLOAD_ENDPOINT["response_content_types"])

CLASSES = [
    {"id": 0, "name": "其他/背景", "color": "#bdbdbd"},
    {"id": 1, "name": "棉花", "color": "#f4d03f"},
    {"id": 2, "name": "玉米", "color": "#2ecc71"},
]
IGNORE_CLASS = {"id": 255, "name": "忽略/不确定", "color": "#000000"}

_DEFAULT_ENTRY = SAMPLE_REGISTRY[DEFAULT_SAMPLE_ID]
DEFAULT_SAMPLE = {
    "sample_id": DEFAULT_SAMPLE_ID,
    "title": "石河子—玛纳斯 2026-07-11 演示样本",
    "region": "石河子—玛纳斯绿洲农业区",
    "image_id": _DEFAULT_ENTRY["image_id"],
    "acquire_date": _DEFAULT_ENTRY["acquire_date"],
    "crs": _DEFAULT_ENTRY["crs"],
    "pixel_size_m": _DEFAULT_ENTRY["pixel_size_m"],
    "width": _DEFAULT_ENTRY["width"],
    "height": _DEFAULT_ENTRY["height"],
    "classes": [dict(item) for item in CLASSES],
    "ignore_class": dict(IGNORE_CLASS),
}


@lru_cache(maxsize=None)
def get_schema(schema_name: str) -> Dict[str, Any]:
    """Load one frozen JSON Schema by filename."""
    return _load_json(SCHEMA_DIR / schema_name)


def validation_errors(schema_name: str, payload: Any) -> List[Dict[str, str]]:
    """Return JSON Schema validation errors as JSON-serializable objects."""
    schema = get_schema(schema_name)
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(payload), key=lambda item: list(item.path))
    results = []
    for error in errors:
        path = ".".join(str(part) for part in error.path) or "<root>"
        results.append({"path": path, "message": error.message})
    return results


def error_status(code: str) -> int:
    """Return the frozen HTTP status for an M3 error code."""
    definition = ERROR_CODES.get(code)
    if definition is None:
        return 500
    return int(definition["http_status"])