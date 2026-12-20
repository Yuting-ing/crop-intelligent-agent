# -*- coding: utf-8 -*-
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.llm.adapter import LLMAdapter  # noqa: E402
from src.services.api import create_app  # noqa: E402
from src.services.contracts import DEFAULT_SAMPLE_ID, validation_errors  # noqa: E402
from tests.test_m3_01_tools_api_worker import make_fixture  # noqa: E402


class M402ResultsReportTest(unittest.TestCase):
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

    def wait_for_final(self, client, task_id, timeout_seconds=10):
        final = None
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            final = client.get("/api/v1/tasks/" + task_id).get_json()
            if final["status"] in ("succeeded", "failed"):
                return final
            time.sleep(0.05)
        self.fail("Task did not finish: %s" % final)

    def test_m4_02_result_ui_and_frontend_hooks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app, _ = self.make_app(Path(tmpdir))
            client = app.test_client()
            try:
                page = client.get("/")
                self.assertEqual(page.status_code, 200)
                html = page.get_data(as_text=True)
                for text in (
                    "分类结果与分析报告",
                    "分类掩膜叠加图",
                    "面积统计",
                    "有效类别面积占比柱状图",
                    "面积明细表",
                    "分析报告",
                    "下载结果文件",
                    "inferred_reference_only",
                    "mask-overlay-canvas",
                    "overlay-rgb-toggle",
                    "overlay-opacity",
                    "result-legend",
                    "area-chart",
                    "area-table-body",
                    "report-content",
                    "report-mode-badge",
                    "download-mask",
                    "download-area-csv",
                    "download-report-md",
                    "download-task-json",
                ):
                    self.assertIn(text, html)

                js = client.get("/static/js/app.js")
                self.assertEqual(js.status_code, 200)
                js_text = js.get_data(as_text=True)
                page.close()
                for token in (
                    "function loadResults",
                    "function renderResults",
                    "function colorizeMask",
                    "function renderAreaChart",
                    "function renderAreaTable",
                    "function renderReport",
                    "function renderMarkdown",
                    "function escapeHtml",
                    "/segmentation",
                    "/area",
                    "/report",
                    "/files/task.json?download=1",
                    "download=1",
                    "overlay-opacity",
                ):
                    self.assertIn(token, js_text)
                self.assertNotIn("LLM_API_KEY", js_text)
                self.assertNotIn("api.deepseek.com", js_text)
                self.assertNotIn("Authorization", js_text)
                js.close()

                css = client.get("/static/css/app.css")
                self.assertEqual(css.status_code, 200)
                css_text = css.get_data(as_text=True)
                for token in (".results-grid", ".result-preview-frame", ".bar-chart", ".area-table", ".report-content", ".download-grid"):
                    self.assertIn(token, css_text)
                css.close()
            finally:
                app.task_worker.stop()

    def test_result_api_flow_and_downloads_renderable_by_page(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            app, _ = self.make_app(base, start_worker=True)
            client = app.test_client()
            try:
                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({
                        "sample_id": DEFAULT_SAMPLE_ID,
                        "options": {
                            "model_id": "rf_v1_20261218",
                            "use_llm_report": True,
                            "llm_mode": "mock",
                        },
                    }),
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 202)
                task_id = created.get_json()["task_id"]
                final = self.wait_for_final(client, task_id)
                self.assert_schema("task_status_response.schema.json", final)
                self.assertEqual(final["status"], "succeeded")
                self.assertEqual(final["progress"], 100)
                self.assertEqual(final["current_step"], "completed")

                seg_response = client.get("/api/v1/tasks/" + task_id + "/segmentation")
                self.assertEqual(seg_response.status_code, 200)
                seg = seg_response.get_json()
                self.assert_schema("segmentation_response.schema.json", seg)
                self.assertEqual(sum(seg["pixel_counts"].values()), 256)
                self.assertTrue(seg["mask_url"].endswith("/files/segmentation_mask.png"))
                self.assertTrue(seg["download_url"].endswith("/files/segmentation_mask.png?download=1"))
                mask_response = client.get(seg["mask_url"])
                self.assertEqual(mask_response.status_code, 200)
                self.assertIn("image/png", mask_response.headers.get("Content-Type", ""))
                with Image.open(io.BytesIO(mask_response.data)) as mask:
                    self.assertEqual(mask.mode, "L")
                    self.assertTrue(set(np.asarray(mask).ravel().tolist()).issubset({0, 1, 2, 255}))

                area_response = client.get("/api/v1/tasks/" + task_id + "/area")
                self.assertEqual(area_response.status_code, 200)
                area = area_response.get_json()
                self.assert_schema("area_response.schema.json", area)
                self.assertEqual(area["valid_pixels"] + area["ignore_pixels"], 256)
                self.assertTrue(area["classes"])
                for item in area["classes"]:
                    for key in ("class_id", "name", "pixels", "area_km2", "ratio_percent"):
                        self.assertIn(key, item)
                csv_response = client.get(area["csv_url"] + "?download=1")
                self.assertEqual(csv_response.status_code, 200)
                self.assertIn("text/csv", csv_response.headers.get("Content-Type", ""))
                self.assertIn("attachment", csv_response.headers.get("Content-Disposition", ""))
                self.assertIn("class_id", csv_response.get_data(as_text=True))

                report_response = client.get("/api/v1/tasks/" + task_id + "/report")
                self.assertEqual(report_response.status_code, 200)
                report = report_response.get_json()
                self.assert_schema("report_response.schema.json", report)
                self.assertEqual(report["generation_mode"], "mock")
                self.assertIn("面积统计", report["content"])
                self.assertIn("已知限制", report["content"])
                self.assertIn("inferred_reference_only", report["content"])
                report_download = client.get(report["download_url"] + "?download=1")
                self.assertEqual(report_download.status_code, 200)
                self.assertIn("text/markdown", report_download.headers.get("Content-Type", ""))
                self.assertIn("attachment", report_download.headers.get("Content-Disposition", ""))

                task_download = client.get("/api/v1/tasks/" + task_id + "/files/task.json?download=1")
                self.assertEqual(task_download.status_code, 200)
                self.assertIn("application/json", task_download.headers.get("Content-Type", ""))
                self.assertIn("attachment", task_download.headers.get("Content-Disposition", ""))
                snapshot = json.loads(task_download.get_data(as_text=True))
                self.assertEqual(snapshot["task_id"], task_id)
                self.assertEqual(snapshot["status"], "succeeded")
            finally:
                app.task_worker.stop()


if __name__ == "__main__":
    unittest.main()