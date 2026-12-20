"""Flask API foundation for M3-01."""

import sqlite3
from pathlib import Path
from typing import Any, Dict, Optional

from flask import Flask, g, jsonify, request

from .contracts import (
    DEFAULT_DB_PATH,
    DEFAULT_MODEL_DIR,
    DEFAULT_MODEL_ID,
    DEFAULT_OUTPUT_ROOT,
    DEFAULT_TOOL_CACHE_DIR,
    REPO_ROOT,
    error_status,
    validation_errors,
)
from .errors import ToolError
from .task_store import TaskStore
from .time_utils import make_request_id, make_task_id, utc_now_z
from .tools import Toolset
from .worker import TaskWorker


def task_links(task_id: str) -> Dict[str, str]:
    base = "/api/v1/tasks/%s" % task_id
    return {
        "self": base,
        "segmentation": base + "/segmentation",
        "area": base + "/area",
        "report": base + "/report",
    }


def create_app(config: Optional[Dict[str, Any]] = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        {
            "JSON_AS_ASCII": False,
            "DB_PATH": str(DEFAULT_DB_PATH),
            "OUTPUT_ROOT": str(DEFAULT_OUTPUT_ROOT),
            "MODEL_DIR": str(DEFAULT_MODEL_DIR),
            "TOOL_CACHE_DIR": str(DEFAULT_TOOL_CACHE_DIR),
            "SAMPLE_REGISTRY": None,
            "START_WORKER": True,
        }
    )
    if config:
        app.config.update(config)

    store = TaskStore(Path(app.config["DB_PATH"]))
    store.init_db()
    tools = Toolset(
        repo_root=REPO_ROOT,
        model_id=DEFAULT_MODEL_ID,
        model_dir=Path(app.config["MODEL_DIR"]),
        output_root=Path(app.config["OUTPUT_ROOT"]),
        tool_cache_dir=Path(app.config["TOOL_CACHE_DIR"]),
        sample_registry=app.config.get("SAMPLE_REGISTRY"),
    )
    worker = TaskWorker(store=store, tools=tools, repo_root=REPO_ROOT)
    app.task_store = store
    app.task_worker = worker
    app.tools = tools
    if app.config.get("START_WORKER", True):
        worker.start()

    def error_response(
        code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        status: Optional[int] = None,
    ):
        payload: Dict[str, Any] = {"error": {"code": code, "message": message}}
        if details:
            payload["error"]["details"] = details
        request_id = getattr(g, "request_id", None) or make_request_id()
        payload["request_id"] = request_id
        return jsonify(payload), int(status if status is not None else error_status(code))

    @app.before_request
    def _assign_request_id():
        g.request_id = make_request_id()

    @app.errorhandler(ToolError)
    def _handle_tool_error(exc: ToolError):
        return error_response(
            exc.code,
            exc.message,
            details=exc.details,
            status=exc.http_status,
        )

    @app.route("/api/v1/health", methods=["GET"])
    def health():
        return jsonify(tools.health_payload()), 200

    @app.route("/api/v1/samples", methods=["GET"])
    def samples():
        return jsonify(tools.samples_payload()), 200

    @app.route("/api/v1/tasks", methods=["POST"])
    def create_task():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("INVALID_REQUEST", "请求体必须是 JSON 对象", details={"field": "body"})
        schema_errors = validation_errors("task_create_request.schema.json", payload)
        if schema_errors:
            return error_response(
                "INVALID_REQUEST",
                "请求参数校验失败",
                details={"errors": schema_errors},
            )

        sample_id = str(payload["sample_id"])
        options = payload.get("options") or {}
        model_id = str(options.get("model_id", DEFAULT_MODEL_ID))
        use_llm_report = bool(options.get("use_llm_report", True))
        llm_mode = str(options.get("llm_mode", "primary"))

        try:
            tools.validate_input(sample_id, model_id)
        except ToolError as exc:
            return error_response(exc.code, exc.message, details=exc.details, status=exc.http_status)

        created_task = None
        for _ in range(5):
            task_id = make_task_id()
            created_at = utc_now_z()
            output_dir = tools.display_path(tools.resolve_path(app.config["OUTPUT_ROOT"]) / task_id)
            try:
                created_task = store.create_task(
                    task_id=task_id,
                    sample_id=sample_id,
                    model_id=model_id,
                    use_llm_report=use_llm_report,
                    llm_mode=llm_mode,
                    request=payload,
                    output_dir=output_dir,
                    created_at=created_at,
                )
                break
            except sqlite3.IntegrityError:
                continue
        if created_task is None:
            return error_response("INTERNAL_ERROR", "任务 ID 生成失败，请重试")

        worker.submit(created_task["task_id"])
        response_payload = {
            "task_id": created_task["task_id"],
            "status": "queued",
            "created_at": created_task["created_at"],
            "links": task_links(created_task["task_id"]),
        }
        return jsonify(response_payload), 202

    @app.route("/api/v1/tasks/<task_id>", methods=["GET"])
    def get_task(task_id: str):
        task = store.get_task(task_id)
        if task is None:
            return error_response("TASK_NOT_FOUND", "任务不存在", details={"task_id": task_id})
        response_payload = {
            "task_id": task["task_id"],
            "status": task["status"],
            "progress": int(task["progress"]),
            "current_step": task["current_step"],
            "message": task["message"],
            "created_at": task["created_at"],
            "updated_at": task["updated_at"],
            "error": task["error"],
            "links": task_links(task["task_id"]),
        }
        return jsonify(response_payload), 200

    return app