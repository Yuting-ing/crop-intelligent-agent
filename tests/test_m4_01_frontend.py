# -*- coding: utf-8 -*-
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.llm.adapter import LLMAdapter  # noqa: E402
from src.services.api import create_app  # noqa: E402
from src.services.contracts import DEFAULT_SAMPLE_ID, validation_errors  # noqa: E402
from tests.test_m3_01_tools_api_worker import make_fixture  # noqa: E402


class M401FrontendTest(unittest.TestCase):
    def assert_schema(self, schema_name, payload):
        errors = validation_errors(schema_name, payload)
        self.assertFalse(errors, "%s validation failed: %s" % (schema_name, errors))

    def make_app(self, base):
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
            "START_WORKER": False,
        })
        return app, entry

    def test_index_page_and_static_assets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app, _ = self.make_app(Path(tmpdir))
            client = app.test_client()
            page = client.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertIn("text/html", page.headers.get("Content-Type", ""))
            html = page.get_data(as_text=True)
            for text in ("农作物遥感分类演示", "选择演示样本", "影像预览", "运行分析任务", "inferred_reference_only", "任务 ID", "sample-select", "rgb-preview", "ndvi-preview", "submit-task", "task-status-badge", "task-progress-bar"):
                self.assertIn(text, html)
            self.assertIn("/static/css/app.css", html)
            self.assertIn("/static/js/app.js", html)
            self.assertNotIn("LLM_API_KEY", html)
            page.close()

            css = client.get("/static/css/app.css")
            self.assertEqual(css.status_code, 200)
            self.assertIn("text/css", css.headers.get("Content-Type", ""))
            self.assertIn(".dashboard-grid", css.get_data(as_text=True))
            css.close()

            js = client.get("/static/js/app.js")
            self.assertEqual(js.status_code, 200)
            js_text = js.get_data(as_text=True)
            for token in ("const API_BASE = '/api/v1'", "'/health'", "'/samples'", "'/tasks'", "ASSET_BASE", "pollTask"):
                self.assertIn(token, js_text)
            self.assertNotIn("LLM_API_KEY", js_text)
            self.assertNotIn("api.deepseek.com", js_text)
            self.assertNotIn("Authorization", js_text)
            js.close()

    def test_sample_preview_asset_route(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app, entry = self.make_app(Path(tmpdir))
            client = app.test_client()
            rgb = client.get("/assets/sample-previews/" + DEFAULT_SAMPLE_ID + "/rgb")
            self.assertEqual(rgb.status_code, 200)
            self.assertIn("image/png", rgb.headers.get("Content-Type", ""))
            self.assertTrue(rgb.data.startswith(b"\x89PNG"))
            self.assertEqual(rgb.headers.get("X-Content-Type-Options"), "nosniff")

            ndvi = client.get("/assets/sample-previews/" + DEFAULT_SAMPLE_ID + "/ndvi")
            self.assertEqual(ndvi.status_code, 200)
            self.assertIn("image/png", ndvi.headers.get("Content-Type", ""))

            bad_asset = client.get("/assets/sample-previews/" + DEFAULT_SAMPLE_ID + "/foo")
            self.assertEqual(bad_asset.status_code, 400)
            self.assertEqual(bad_asset.get_json()["error"]["code"], "INVALID_REQUEST")
            self.assert_schema("error_response.schema.json", bad_asset.get_json())

            missing_sample = client.get("/assets/sample-previews/missing_sample/rgb")
            self.assertEqual(missing_sample.status_code, 404)
            self.assertEqual(missing_sample.get_json()["error"]["code"], "SAMPLE_NOT_FOUND")
            self.assert_schema("error_response.schema.json", missing_sample.get_json())

            Path(entry["ndvi_preview"]).unlink()
            missing_file = client.get("/assets/sample-previews/" + DEFAULT_SAMPLE_ID + "/ndvi")
            self.assertEqual(missing_file.status_code, 404)
            self.assertEqual(missing_file.get_json()["error"]["code"], "FILE_NOT_FOUND")
            self.assert_schema("error_response.schema.json", missing_file.get_json())

    def test_page_api_endpoints_available(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app, _ = self.make_app(Path(tmpdir))
            client = app.test_client()
            try:
                health = client.get("/api/v1/health")
                self.assertEqual(health.status_code, 200)
                self.assert_schema("health_response.schema.json", health.get_json())
                self.assertTrue(health.get_json()["model_ready"])

                samples = client.get("/api/v1/samples")
                self.assertEqual(samples.status_code, 200)
                self.assert_schema("samples_response.schema.json", samples.get_json())
                self.assertEqual(samples.get_json()["samples"][0]["sample_id"], DEFAULT_SAMPLE_ID)

                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": DEFAULT_SAMPLE_ID}),
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 202)
                self.assert_schema("task_create_response.schema.json", created.get_json())
                task_id = created.get_json()["task_id"]
                status = client.get("/api/v1/tasks/" + task_id)
                self.assertEqual(status.status_code, 200)
                self.assert_schema("task_status_response.schema.json", status.get_json())
                self.assertEqual(status.get_json()["status"], "queued")
            finally:
                app.task_worker.stop()


if __name__ == "__main__":
    unittest.main()