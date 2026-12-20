# -*- coding: utf-8 -*-
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.llm.adapter import LLMAdapter  # noqa: E402
from src.llm.client import LLMTransientError  # noqa: E402
from src.llm.reporting import check_report_consistency  # noqa: E402
from src.services.api import create_app  # noqa: E402
from src.services.contracts import validation_errors  # noqa: E402
from tests.test_m3_01_tools_api_worker import make_fixture  # noqa: E402


class FakeReportClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0
        self.settings = {"api_key": "test-key", "retry_delay_sec": 0, "base_url": "http://fake", "model": "fake"}

    def is_configured(self):
        return True

    def chat_json(self, *args, **kwargs):
        self.calls += 1
        if not self.responses:
            raise LLMTransientError("no more fake responses")
        return {"data": self.responses.pop(0), "usage": {}, "http_status": 200}


class AlwaysFailReportClient:
    def __init__(self):
        self.calls = 0
        self.settings = {"api_key": "test-key", "retry_delay_sec": 0, "base_url": "http://fake", "model": "fake"}

    def is_configured(self):
        return True

    def chat_json(self, *args, **kwargs):
        self.calls += 1
        raise LLMTransientError("simulated timeout")


class M302ApiResultsTest(unittest.TestCase):
    def assert_schema(self, schema_name, payload):
        errors = validation_errors(schema_name, payload)
        self.assertFalse(errors, "%s validation failed: %s" % (schema_name, errors))

    def fixture(self, base):
        model_dir, _, entry = make_fixture(base)
        entry = dict(entry)
        entry["image_id"] = "S2B_45TVK_20260711_0_L2A"
        return model_dir, entry

    def wait_for_final(self, client, task_id, timeout_seconds=10):
        final = None
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            final = client.get("/api/v1/tasks/" + task_id).get_json()
            if final["status"] in ("succeeded", "failed"):
                return final
            time.sleep(0.05)
        self.fail("Task did not finish: %s" % final)

    def test_result_file_endpoints_llm_report_and_knowledge_501(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, entry = self.fixture(base)
            fake = FakeReportClient([{
                "summary": "本次分析用于流程验证。",
                "key_points": ["所有结果仅用于流程演示。"],
            }])
            adapter = LLMAdapter(client=fake, settings=fake.settings, mode="primary")
            app = create_app({
                "TESTING": True,
                "DB_PATH": str(base / "tasks.db"),
                "OUTPUT_ROOT": str(base / "runs"),
                "TOOL_CACHE_DIR": str(base / "cache"),
                "MODEL_DIR": str(model_dir),
                "SAMPLE_REGISTRY": {"test_sample": entry},
                "LLM_ADAPTER": adapter,
                "START_WORKER": True,
            })
            client = app.test_client()
            try:
                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({
                        "sample_id": "test_sample",
                        "options": {"model_id": "rf_v1_20261218", "use_llm_report": True, "llm_mode": "primary"},
                    }),
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 202)
                task_id = created.get_json()["task_id"]
                final = self.wait_for_final(client, task_id)
                self.assert_schema("task_status_response.schema.json", final)
                self.assertEqual(final["status"], "succeeded")

                seg = client.get("/api/v1/tasks/" + task_id + "/segmentation")
                self.assertEqual(seg.status_code, 200)
                self.assert_schema("segmentation_response.schema.json", seg.get_json())
                self.assertEqual(seg.get_json()["image_id"], "S2B_45TVK_20260711_0_L2A")
                self.assertEqual(sum(seg.get_json()["pixel_counts"].values()), 256)

                area = client.get("/api/v1/tasks/" + task_id + "/area")
                self.assertEqual(area.status_code, 200)
                self.assert_schema("area_response.schema.json", area.get_json())
                self.assertEqual(area.get_json()["valid_pixels"] + area.get_json()["ignore_pixels"], 256)

                report = client.get("/api/v1/tasks/" + task_id + "/report")
                self.assertEqual(report.status_code, 200)
                self.assert_schema("report_response.schema.json", report.get_json())
                self.assertEqual(report.get_json()["generation_mode"], "llm")
                output_dir = base / "runs" / task_id
                area_result = json.loads((output_dir / "area_result.json").read_text(encoding="utf-8"))
                self.assertTrue(check_report_consistency(report.get_json()["content"], area_result)["consistent"])

                mask_response = client.get("/api/v1/tasks/" + task_id + "/files/segmentation_mask.png")
                self.assertEqual(mask_response.status_code, 200)
                self.assertIn("image/png", mask_response.headers.get("Content-Type", ""))
                self.assertTrue(mask_response.data.startswith(b"\x89PNG"))

                csv_response = client.get("/api/v1/tasks/" + task_id + "/files/area_table.csv?download=1")
                self.assertEqual(csv_response.status_code, 200)
                self.assertIn("text/csv", csv_response.headers.get("Content-Type", ""))
                self.assertTrue(csv_response.headers.get("Content-Disposition", "").startswith("attachment"))
                self.assertIn("class_id,class_name,pixel_count,area_km2,ratio_percent", csv_response.get_data(as_text=True))

                bad_file = client.get("/api/v1/tasks/" + task_id + "/files/not_allowed.txt")
                self.assertEqual(bad_file.status_code, 400)
                self.assertEqual(bad_file.get_json()["error"]["code"], "INVALID_REQUEST")
                self.assert_schema("error_response.schema.json", bad_file.get_json())

                missing_task = client.get("/api/v1/tasks/task_20261220_000000_ffff/segmentation")
                self.assertEqual(missing_task.status_code, 404)
                self.assertEqual(missing_task.get_json()["error"]["code"], "TASK_NOT_FOUND")
                self.assert_schema("error_response.schema.json", missing_task.get_json())

                knowledge = client.post(
                    "/api/v1/knowledge/query",
                    data=json.dumps({"query": "新疆棉花生育期是什么？", "top_k": 3}),
                    content_type="application/json",
                )
                self.assertEqual(knowledge.status_code, 501)
                self.assertEqual(knowledge.get_json()["error"]["code"], "KG_NOT_ENABLED")
                self.assert_schema("error_response.schema.json", knowledge.get_json())

                (output_dir / "report.md").unlink()
                deleted = client.get("/api/v1/tasks/" + task_id + "/files/report.md")
                self.assertEqual(deleted.status_code, 404)
                self.assertEqual(deleted.get_json()["error"]["code"], "FILE_NOT_FOUND")
                self.assert_schema("error_response.schema.json", deleted.get_json())
            finally:
                app.task_worker.stop()

    def test_worker_falls_back_to_mock_report_on_llm_failure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, entry = self.fixture(base)
            failing = AlwaysFailReportClient()
            adapter = LLMAdapter(client=failing, settings=failing.settings, mode="primary")
            app = create_app({
                "TESTING": True,
                "DB_PATH": str(base / "tasks.db"),
                "OUTPUT_ROOT": str(base / "runs"),
                "TOOL_CACHE_DIR": str(base / "cache"),
                "MODEL_DIR": str(model_dir),
                "SAMPLE_REGISTRY": {"test_sample": entry},
                "LLM_ADAPTER": adapter,
                "START_WORKER": True,
            })
            client = app.test_client()
            try:
                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": "test_sample", "options": {"use_llm_report": True, "llm_mode": "primary"}}),
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 202)
                task_id = created.get_json()["task_id"]
                final = self.wait_for_final(client, task_id)
                self.assert_schema("task_status_response.schema.json", final)
                self.assertEqual(final["status"], "succeeded")
                report = client.get("/api/v1/tasks/" + task_id + "/report")
                self.assertEqual(report.status_code, 200)
                self.assert_schema("report_response.schema.json", report.get_json())
                self.assertEqual(report.get_json()["generation_mode"], "mock")
                area_result = json.loads((base / "runs" / task_id / "area_result.json").read_text(encoding="utf-8"))
                self.assertTrue(check_report_consistency(report.get_json()["content"], area_result)["consistent"])
                self.assertEqual(failing.calls, 2)
            finally:
                app.task_worker.stop()

    def test_result_endpoints_require_succeeded_task(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, entry = self.fixture(base)
            app = create_app({
                "TESTING": True,
                "DB_PATH": str(base / "tasks.db"),
                "OUTPUT_ROOT": str(base / "runs"),
                "TOOL_CACHE_DIR": str(base / "cache"),
                "MODEL_DIR": str(model_dir),
                "SAMPLE_REGISTRY": {"test_sample": entry},
                "LLM_ADAPTER": LLMAdapter(mode="mock", settings={"api_key": ""}),
                "START_WORKER": False,
            })
            client = app.test_client()
            try:
                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": "test_sample"}),
                    content_type="application/json",
                )
                task_id = created.get_json()["task_id"]
                for suffix in ("/segmentation", "/area", "/report", "/files/segmentation_mask.png"):
                    response = client.get("/api/v1/tasks/" + task_id + suffix)
                    self.assertEqual(response.status_code, 409, suffix)
                    self.assertEqual(response.get_json()["error"]["code"], "TASK_NOT_READY")
                    self.assert_schema("error_response.schema.json", response.get_json())

                invalid_knowledge = client.post(
                    "/api/v1/knowledge/query",
                    data=json.dumps({}),
                    content_type="application/json",
                )
                self.assertEqual(invalid_knowledge.status_code, 400)
                self.assertEqual(invalid_knowledge.get_json()["error"]["code"], "INVALID_REQUEST")
                self.assert_schema("error_response.schema.json", invalid_knowledge.get_json())
            finally:
                app.task_worker.stop()


if __name__ == "__main__":
    unittest.main()