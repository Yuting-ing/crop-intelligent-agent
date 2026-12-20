"""Flask API for M3-01/M3-02 frozen contract endpoints."""

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Optional

from flask import Flask, Response, g, jsonify, render_template, request

from .contracts import (
    ALLOWED_FILENAMES,
    DEFAULT_DB_PATH,
    DEFAULT_MODEL_DIR,
    DEFAULT_MODEL_ID,
    DEFAULT_OUTPUT_ROOT,
    DEFAULT_SAMPLE,
    DEFAULT_TOOL_CACHE_DIR,
    FILE_CONTENT_TYPES,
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
    app = Flask(
        __name__,
        template_folder=str(REPO_ROOT / "templates"),
        static_folder=str(REPO_ROOT / "static"),
        static_url_path="/static",
    )
    app.config.update(
        {
            "JSON_AS_ASCII": False,
            "DB_PATH": str(DEFAULT_DB_PATH),
            "OUTPUT_ROOT": str(DEFAULT_OUTPUT_ROOT),
            "MODEL_DIR": str(DEFAULT_MODEL_DIR),
            "TOOL_CACHE_DIR": str(DEFAULT_TOOL_CACHE_DIR),
            "SAMPLE_REGISTRY": None,
            "LLM_ADAPTER": None,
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
        llm_adapter=app.config.get("LLM_ADAPTER"),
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

    def load_snapshot(task: Dict[str, Any]) -> Dict[str, Any]:
        result = task.get("result")
        if isinstance(result, dict) and result:
            return result
        output_dir = tools.resolve_path(task["output_dir"])
        snapshot_path = output_dir / "task.json"
        if snapshot_path.exists():
            try:
                return json.loads(snapshot_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        raise ToolError("INTERNAL_ERROR", "任务结果快照缺失", details={"task_id": task["task_id"]})

    def require_succeeded_task(task_id: str) -> Dict[str, Any]:
        task = store.get_task(task_id)
        if task is None:
            raise ToolError("TASK_NOT_FOUND", "任务不存在", details={"task_id": task_id})
        if task["status"] != "succeeded":
            raise ToolError(
                "TASK_NOT_READY",
                "任务尚未成功，结果不可读取",
                details={"task_id": task_id, "status": task["status"]},
            )
        return task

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

    @app.route("/", methods=["GET"])
    def index():
        return render_template("index.html"), 200

    @app.route("/assets/sample-previews/<sample_id>/<asset_name>", methods=["GET"])
    def sample_preview_asset(sample_id: str, asset_name: str):
        try:
            path = tools.sample_asset_path(sample_id, asset_name)
            data = path.read_bytes()
        except ToolError:
            raise
        except OSError as exc:
            raise ToolError("FILE_NOT_FOUND", "样本预览读取失败: %s" % exc)
        response = Response(data, content_type="image/png")
        response.headers["Cache-Control"] = "public, max-age=300"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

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

    @app.route("/api/v1/tasks/<task_id>/segmentation", methods=["GET"])
    def get_segmentation(task_id: str):
        task = require_succeeded_task(task_id)
        snapshot = load_snapshot(task)
        seg = snapshot.get("segmentation") or {}
        required = {
            "mask_format", "mask_width", "mask_height", "crs", "pixel_size_m",
            "classes", "ignore_class", "pixel_counts",
        }
        if not required.issubset(seg.keys()):
            raise ToolError("INTERNAL_ERROR", "分割结果元数据缺失", details={"task_id": task_id})
        payload = {
            "task_id": task_id,
            "image_id": snapshot.get("image_id") or DEFAULT_SAMPLE["image_id"],
            "model_id": snapshot.get("model_id") or task["model_id"],
            "mask_format": seg["mask_format"],
            "mask_width": int(seg["mask_width"]),
            "mask_height": int(seg["mask_height"]),
            "crs": seg["crs"],
            "pixel_size_m": seg["pixel_size_m"],
            "classes": seg["classes"],
            "ignore_class": seg["ignore_class"],
            "pixel_counts": seg["pixel_counts"],
            "mask_url": "/api/v1/tasks/%s/files/segmentation_mask.png" % task_id,
            "download_url": "/api/v1/tasks/%s/files/segmentation_mask.png?download=1" % task_id,
        }
        return jsonify(payload), 200

    @app.route("/api/v1/tasks/<task_id>/area", methods=["GET"])
    def get_area(task_id: str):
        task = require_succeeded_task(task_id)
        snapshot = load_snapshot(task)
        area = (snapshot.get("area") or {}).get("area_result")
        if not isinstance(area, dict):
            raise ToolError("INTERNAL_ERROR", "面积结果缺失", details={"task_id": task_id})
        payload = {
            "task_id": task_id,
            "unit": area["unit"],
            "pixel_size_m": area["pixel_size_m"],
            "pixel_area_m2": area["pixel_area_m2"],
            "valid_pixels": area["valid_pixels"],
            "ignore_pixels": area["ignore_pixels"],
            "valid_area_km2": area["valid_area_km2"],
            "ignore_area_km2": area["ignore_area_km2"],
            "classes": area["classes"],
            "csv_url": "/api/v1/tasks/%s/files/area_table.csv" % task_id,
            "generated_at": snapshot.get("completed_at") or task["updated_at"],
        }
        return jsonify(payload), 200

    @app.route("/api/v1/tasks/<task_id>/report", methods=["GET"])
    def get_report(task_id: str):
        task = require_succeeded_task(task_id)
        snapshot = load_snapshot(task)
        report_info = snapshot.get("report") or {}
        report_path_value = report_info.get("report_path")
        if not report_path_value:
            raise ToolError("INTERNAL_ERROR", "报告结果缺失", details={"task_id": task_id})
        report_path = tools.resolve_path(report_path_value)
        if not report_path.exists():
            raise ToolError("INTERNAL_ERROR", "报告文件缺失", details={"filename": "report.md"})
        content = report_path.read_text(encoding="utf-8")
        payload = {
            "task_id": task_id,
            "format": report_info.get("format", "markdown"),
            "generation_mode": report_info.get("generation_mode", "template"),
            "content": content,
            "download_url": "/api/v1/tasks/%s/files/report.md" % task_id,
        }
        return jsonify(payload), 200

    @app.route("/api/v1/tasks/<task_id>/files/<path:filename>", methods=["GET"])
    def download_file(task_id: str, filename: str):
        if filename not in ALLOWED_FILENAMES:
            return error_response("INVALID_REQUEST", "不支持的文件名", details={"filename": filename})
        task = require_succeeded_task(task_id)
        output_dir = tools.resolve_path(task["output_dir"]).resolve()
        file_path = (output_dir / filename).resolve()
        if output_dir not in file_path.parents:
            return error_response("INVALID_REQUEST", "非法文件路径", details={"filename": filename})
        if not file_path.exists() or not file_path.is_file():
            raise ToolError("FILE_NOT_FOUND", "结果文件不存在", details={"filename": filename})
        data = file_path.read_bytes()
        response = Response(data, content_type=FILE_CONTENT_TYPES.get(filename, "application/octet-stream"))
        disposition = "attachment" if request.args.get("download") == "1" else "inline"
        response.headers["Content-Disposition"] = '%s; filename="%s"' % (disposition, filename)
        return response

    @app.route("/api/v1/knowledge/query", methods=["POST"])
    def knowledge_query():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("INVALID_REQUEST", "请求体必须是 JSON 对象", details={"field": "body"})
        schema_errors = validation_errors("knowledge_query_request.schema.json", payload)
        if schema_errors:
            return error_response("INVALID_REQUEST", "请求参数校验失败", details={"errors": schema_errors})
        tools.knowledge_query(payload["query"], payload.get("top_k", 3))
        return error_response("KG_NOT_ENABLED", "Knowledge graph is reserved for a later MVP version")

    return app