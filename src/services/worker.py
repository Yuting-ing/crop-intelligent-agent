"""Single-process Worker and fixed task DAG for M3-01."""

import json
import queue
import shutil
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from .errors import ToolError
from .task_store import TaskStore
from .time_utils import utc_now_z
from .tools import LIMITATIONS_TEXT, Toolset


class TaskWorker:
    """Runs the frozen fixed DAG on one background thread."""

    def __init__(self, store: TaskStore, tools: Toolset, repo_root: Optional[Path] = None):
        self.store = store
        self.tools = tools
        self.repo_root = Path(repo_root or tools.repo_root).resolve()
        self._queue: "queue.Queue[Optional[str]]" = queue.Queue()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._recover_incomplete_tasks()
        self._thread = threading.Thread(target=self._loop, name="m3-task-worker", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop_event.set()
        self._queue.put(None)
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def submit(self, task_id: str) -> None:
        self._queue.put(task_id)

    def _recover_incomplete_tasks(self) -> None:
        for task in self.store.list_tasks(status="queued"):
            self._queue.put(task["task_id"])
        for task in self.store.list_tasks(status="running"):
            output_dir = self.tools.resolve_path(task["output_dir"])
            output_dir.mkdir(parents=True, exist_ok=True)
            self._mark_failed_and_log(
                task=task,
                output_dir=output_dir,
                current_step=task["current_step"],
                progress=int(task["progress"]),
                error={
                    "code": "INTERNAL_ERROR",
                    "message": "Worker restarted before task completed",
                },
            )

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                task_id = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                if task_id is None:
                    break
                self.execute_task(task_id)
            finally:
                self._queue.task_done()

    def _append_log(
        self,
        output_dir: Path,
        task_id: str,
        event: str,
        step: str,
        progress: int,
        message: str,
        error: Optional[Dict[str, Any]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        payload: Dict[str, Any] = {
            "timestamp": utc_now_z(),
            "task_id": task_id,
            "event": event,
            "step": step,
            "progress": int(progress),
            "message": message,
        }
        if error is not None:
            payload["error"] = error
        if extra:
            payload["extra"] = extra
        with (output_dir / "task.log.jsonl").open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")

    def _set_step(
        self,
        task_id: str,
        output_dir: Path,
        step: str,
        progress: int,
        message: str,
    ) -> None:
        self.store.update_progress(task_id, progress, step, message, utc_now_z())
        self._append_log(output_dir, task_id, "step_started", step, progress, message)

    def _mark_failed_and_log(
        self,
        task: Dict[str, Any],
        output_dir: Path,
        current_step: str,
        progress: int,
        error: Dict[str, Any],
    ) -> Dict[str, Any]:
        task_id = task["task_id"]
        now = utc_now_z()
        message = "任务失败：%s" % error.get("message", "")
        self.store.mark_failed(
            task_id,
            error=error,
            progress=progress,
            current_step=current_step,
            message=message,
            updated_at=now,
        )
        self._append_log(output_dir, task_id, "task_failed", current_step, progress, message, error=error)
        snapshot = {
            "task_id": task_id,
            "sample_id": task["sample_id"],
            "model_id": task["model_id"],
            "status": "failed",
            "progress": int(progress),
            "current_step": current_step,
            "created_at": task["created_at"],
            "updated_at": now,
            "error": error,
            "limitations": [LIMITATIONS_TEXT],
        }
        self._write_json(output_dir / "task.json", snapshot)
        return self.store.get_task(task_id) or task

    def execute_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        task = self.store.get_task(task_id)
        if task is None or task["status"] not in ("queued", "running"):
            return task
        output_dir = self.tools.resolve_path(task["output_dir"])
        output_dir.mkdir(parents=True, exist_ok=True)
        self._append_log(output_dir, task_id, "task_started", "validate_input", 10, "Worker 已领取任务")

        sample_id = task["sample_id"]
        model_id = task["model_id"]
        current_step = "queued"
        progress = 0
        sample_info: Dict[str, Any] = {}
        seg_info: Dict[str, Any] = {}
        area_info: Dict[str, Any] = {}
        report_info: Dict[str, Any] = {}

        try:
            current_step, progress = "validate_input", 10
            self._set_step(task_id, output_dir, current_step, progress, "正在校验参数和样本")
            self.tools.validate_input(sample_id, model_id)
            self._append_log(output_dir, task_id, "step_completed", current_step, progress, "参数和样本校验通过")

            current_step, progress = "load_sample", 30
            self._set_step(task_id, output_dir, current_step, progress, "正在读取样本与特征")
            sample_info = self.tools.load_sample(sample_id)
            sample_meta = self.tools.sample_metadata(sample_id)
            self._append_log(
                output_dir, task_id, "step_completed", current_step, progress, "样本读取完成",
                extra={"width": sample_info["width"], "height": sample_info["height"]},
            )

            current_step, progress = "segment_crops", 55
            self._set_step(task_id, output_dir, current_step, progress, "正在生成作物分类掩膜")
            seg_info = self.tools.segment_crops(sample_id, model_id)
            cache_mask = self.tools.resolve_path(seg_info["mask_path"])
            final_mask = output_dir / "segmentation_mask.png"
            shutil.copyfile(str(cache_mask), str(final_mask))
            seg_snapshot = dict(seg_info)
            seg_snapshot["mask_path"] = self.tools.display_path(final_mask)
            self._append_log(
                output_dir, task_id, "step_completed", current_step, progress, "分类掩膜生成完成",
                extra={"pixel_counts": seg_info["pixel_counts"]},
            )

            current_step, progress = "calculate_area", 75
            self._set_step(task_id, output_dir, current_step, progress, "正在计算面积统计")
            area_info = self.tools.calculate_area(
                task_id=task_id,
                mask_path=str(final_mask),
                pixel_size_m=sample_info["pixel_size_m"],
                class_map_version=sample_info["class_map_version"],
                ignore_class_id=255,
                expected_width=int(seg_info["mask_width"]),
                expected_height=int(seg_info["mask_height"]),
            )
            self._append_log(
                output_dir, task_id, "step_completed", current_step, progress, "面积统计完成",
                extra={
                    "valid_pixels": area_info["area_result"]["valid_pixels"],
                    "valid_area_km2": area_info["area_result"]["valid_area_km2"],
                },
            )

            current_step, progress = "generate_report", 90
            self._set_step(task_id, output_dir, current_step, progress, "正在生成报告")
            report_info = self.tools.generate_report(
                task_id=task_id,
                sample_id=sample_id,
                model_id=model_id,
                area_result_path=area_info["area_result_path"],
                use_llm_report=bool(task["use_llm_report"]),
                llm_mode=task["llm_mode"],
            )
            self._append_log(
                output_dir, task_id, "step_completed", current_step, progress, "报告生成完成",
                extra={"generation_mode": report_info["generation_mode"]},
            )

            completed_at = utc_now_z()
            snapshot = {
                "task_id": task_id,
                "sample_id": sample_id,
                "model_id": model_id,
                "image_id": sample_meta.get("image_id", ""),
                "acquire_date": sample_meta.get("acquire_date", ""),
                "status": "succeeded",
                "progress": 100,
                "current_step": "completed",
                "created_at": task["created_at"],
                "completed_at": completed_at,
                "sample": sample_info,
                "segmentation": {
                    "mask_path": self.tools.display_path(final_mask),
                    "mask_format": seg_snapshot["mask_format"],
                    "mask_width": seg_snapshot["mask_width"],
                    "mask_height": seg_snapshot["mask_height"],
                    "crs": seg_snapshot["crs"],
                    "pixel_size_m": seg_snapshot["pixel_size_m"],
                    "model_id": seg_snapshot["model_id"],
                    "classes": seg_snapshot["classes"],
                    "ignore_class": seg_snapshot["ignore_class"],
                    "pixel_counts": seg_snapshot["pixel_counts"],
                },
                "area": {
                    "area_result_path": area_info["area_result_path"],
                    "area_table_path": area_info["area_table_path"],
                    "area_result": area_info["area_result"],
                },
                "report": {
                    "report_path": report_info["report_path"],
                    "format": report_info["format"],
                    "generation_mode": report_info["generation_mode"],
                },
                "limitations": [LIMITATIONS_TEXT],
            }
            self._write_json(output_dir / "task.json", snapshot)
            self.store.mark_succeeded(
                task_id,
                generation_mode=report_info["generation_mode"],
                result=snapshot,
                updated_at=completed_at,
            )
            self._append_log(output_dir, task_id, "task_succeeded", "completed", 100, "任务完成")
            return self.store.get_task(task_id)
        except ToolError as exc:
            return self._mark_failed_and_log(
                task, output_dir, current_step, progress, exc.to_error_dict()
            )
        except Exception as exc:
            return self._mark_failed_and_log(
                task, output_dir, current_step, progress,
                {"code": "INTERNAL_ERROR", "message": str(exc)},
            )