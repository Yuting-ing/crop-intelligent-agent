# -*- coding: utf-8 -*-
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app import runtime_settings  # noqa: E402
from src.llm.adapter import LLMAdapter  # noqa: E402
from src.services.api import create_app  # noqa: E402
from src.services.contracts import DEFAULT_SAMPLE_ID, validation_errors  # noqa: E402
from tests.test_m3_01_tools_api_worker import make_fixture  # noqa: E402


class M403LocalE2ETest(unittest.TestCase):
    def assert_schema(self, schema_name, payload):
        errors = validation_errors(schema_name, payload)
        self.assertFalse(errors, "%s validation failed: %s" % (schema_name, errors))

    def make_app(self, base, start_worker=False):
        model_dir, _, entry = make_fixture(base)
        entry = dict(entry)
        entry["image_id"] = "S2B_45TVK_20260711_0_L2A"
        entry["acquire_date"] = "2026-07-11"
        Image.new("RGB", (16, 16), (38, 108, 72)).save(entry["rgb_preview"])
        Image.new("RGB", (16, 16), (196, 89, 38)).save(entry["ndvi_preview"])
        app = create_app({
            "TESTING": True,
            "DB_PATH": str(base / "tasks.db"),
            "OUTPUT_ROOT": str(base / "runs"),
            "TOOL_CACHE_DIR": str(base / "cache"),
            "MODEL_DIR": str(model_dir),
            "SAMPLE_REGISTRY": {DEFAULT_SAMPLE_ID: entry},
            "LLM_ADAPTER": LLMAdapter(mode="mock", settings={"api_key": "", "retry_delay_sec": 0}),
            "START_WORKER": start_worker,
        })
        return app, entry

    def create_task(self, client, options):
        response = client.post(
            "/api/v1/tasks",
            data=json.dumps({"sample_id": DEFAULT_SAMPLE_ID, "options": options}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 202, response.get_data(as_text=True))
        payload = response.get_json()
        self.assert_schema("task_create_response.schema.json", payload)
        return payload["task_id"]

    def wait_for_task(self, client, task_id, timeout_seconds=15):
        final = None
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            response = client.get("/api/v1/tasks/" + task_id)
            final = response.get_json()
            if final["status"] in ("succeeded", "failed"):
                return final
            time.sleep(0.05)
        self.fail("Task did not finish: %s" % final)

    def test_runtime_settings_defaults_and_validation(self):
        self.assertEqual(runtime_settings({}), ("127.0.0.1", 8000))
        self.assertEqual(
            runtime_settings({"CROP_AGENT_HOST": "0.0.0.0", "CROP_AGENT_PORT": "8012"}),
            ("0.0.0.0", 8012),
        )
        with self.assertRaises(ValueError):
            runtime_settings({"CROP_AGENT_PORT": "not-a-port"})
        with self.assertRaises(ValueError):
            runtime_settings({"CROP_AGENT_PORT": "70000"})

    def test_page_reloads_do_not_create_duplicate_worker(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app, _ = self.make_app(Path(tmpdir), start_worker=True)
            client = app.test_client()
            try:
                worker_thread = app.task_worker._thread
                self.assertIsNotNone(worker_thread)
                worker_ident = worker_thread.ident
                for _ in range(8):
                    page = client.get("/")
                    self.assertEqual(page.status_code, 200)
                    page.close()
                    health = client.get("/api/v1/health")
                    self.assertEqual(health.status_code, 200)
                    health.close()
                    samples = client.get("/api/v1/samples")
                    self.assertEqual(samples.status_code, 200)
                    samples.close()
                self.assertIs(app.task_worker._thread, worker_thread)
                self.assertEqual(app.task_worker._thread.ident, worker_ident)
                worker_count = sum(1 for thread in threading.enumerate() if thread.name == "m3-task-worker")
                self.assertEqual(worker_count, 1)
            finally:
                app.task_worker.stop()

    def test_multiple_submissions_are_serialized_and_independent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            app, _ = self.make_app(base, start_worker=True)
            client = app.test_client()
            try:
                worker_thread = app.task_worker._thread
                configurations = [
                    {"model_id": "rf_v1_20261218", "use_llm_report": False, "llm_mode": "primary"},
                    {"model_id": "rf_v1_20261218", "use_llm_report": True, "llm_mode": "mock"},
                    {"model_id": "rf_v1_20261218", "use_llm_report": True, "llm_mode": "mock"},
                ]
                task_ids = [self.create_task(client, options) for options in configurations]
                self.assertEqual(len(set(task_ids)), 3)
                expected_modes = ["template", "mock", "mock"]
                for task_id, expected_mode in zip(task_ids, expected_modes):
                    final = self.wait_for_task(client, task_id)
                    self.assert_schema("task_status_response.schema.json", final)
                    self.assertEqual(final["status"], "succeeded", final)
                    report = client.get("/api/v1/tasks/" + task_id + "/report")
                    self.assertEqual(report.status_code, 200)
                    report_payload = report.get_json()
                    report.close()
                    self.assertEqual(report_payload["task_id"], task_id)
                    self.assertEqual(report_payload["generation_mode"], expected_mode)
                    snapshot_path = base / "runs" / task_id / "task.json"
                    self.assertTrue(snapshot_path.exists())
                    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
                    self.assertEqual(snapshot["task_id"], task_id)
                    self.assertEqual(snapshot["status"], "succeeded")
                self.assertIs(app.task_worker._thread, worker_thread)
                self.assertEqual(len(app.task_store.list_tasks()), 3)
                self.assertEqual(
                    sum(1 for thread in threading.enumerate() if thread.name == "m3-task-worker"),
                    1,
                )
            finally:
                app.task_worker.stop()

    def test_controlled_worker_failure_and_frontend_error_hooks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            app, entry = self.make_app(base, start_worker=False)
            client = app.test_client()
            try:
                task_id = self.create_task(client, {
                    "model_id": "rf_v1_20261218",
                    "use_llm_report": True,
                    "llm_mode": "mock",
                })
                queued = client.get("/api/v1/tasks/" + task_id)
                self.assertEqual(queued.status_code, 200)
                self.assertEqual(queued.get_json()["status"], "queued")
                queued.close()

                Path(entry["source_npz"]).unlink()
                app.task_worker.start()
                final = self.wait_for_task(client, task_id)
                self.assert_schema("task_status_response.schema.json", final)
                self.assertEqual(final["status"], "failed")
                self.assertEqual(final["error"]["code"], "SAMPLE_NOT_FOUND")
                self.assertTrue(final["error"]["message"])
                self.assertEqual(final["current_step"], "validate_input")

                for suffix in ("/segmentation", "/area", "/report", "/files/segmentation_mask.png"):
                    response = client.get("/api/v1/tasks/" + task_id + suffix)
                    self.assertEqual(response.status_code, 409, suffix)
                    self.assertEqual(response.get_json()["error"]["code"], "TASK_NOT_READY")
                    response.close()

                snapshot = json.loads((base / "runs" / task_id / "task.json").read_text(encoding="utf-8"))
                self.assertEqual(snapshot["status"], "failed")
                self.assertEqual(snapshot["error"]["code"], "SAMPLE_NOT_FOUND")

                page = client.get("/")
                html = page.get_data(as_text=True)
                page.close()
                self.assertIn('id="task-error"', html)
                self.assertIn('id="submit-task"', html)

                js = client.get("/static/js/app.js")
                js_text = js.get_data(as_text=True)
                js.close()
                for token in (
                    "showTaskError",
                    "task.error",
                    "error.code",
                ):
                    self.assertIn(token, js_text)
            finally:
                app.task_worker.stop()

    def test_frontend_has_refresh_resume_hooks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app, _ = self.make_app(Path(tmpdir), start_worker=False)
            client = app.test_client()
            try:
                js = client.get("/static/js/app.js")
                self.assertEqual(js.status_code, 200)
                js_text = js.get_data(as_text=True)
                js.close()
                for token in (
                    "TASK_STORAGE_KEY",
                    "sessionStorage",
                    "saveStoredTask",
                    "readStoredTask",
                    "clearStoredTask",
                    "resumeSavedTask",
                    "await resumeSavedTask()",
                ):
                    self.assertIn(token, js_text)
            finally:
                app.task_worker.stop()


if __name__ == "__main__":
    unittest.main()