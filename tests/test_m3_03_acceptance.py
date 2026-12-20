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
from src.services.contracts import DEFAULT_SAMPLE_ID, validation_errors  # noqa: E402
from tests.test_m3_01_tools_api_worker import make_fixture  # noqa: E402

SUITE_DIR = REPO_ROOT / "experiments" / "20261220-m3-03-agent-test-suite"
INSTRUCTIONS_PATH = SUITE_DIR / "instructions.json"
RESULTS_PATH = SUITE_DIR / "results.json"
IMAGE_ID = "S2B_45TVK_20260711_0_L2A"


class RetryThenSuccessClient:
    def __init__(self):
        self.calls = 0
        self.settings = {"api_key": "test-key", "retry_delay_sec": 0, "base_url": "http://fake", "model": "fake"}

    def is_configured(self):
        return True

    def chat_json(self, *args, **kwargs):
        self.calls += 1
        if self.calls == 1:
            raise LLMTransientError("simulated timeout")
        return {"data": {"summary": "本次分析用于流程验证。", "key_points": ["所有结果仅用于流程演示。"]}, "usage": {}, "http_status": 200}


class AlwaysFailClient:
    def __init__(self):
        self.calls = 0
        self.settings = {"api_key": "test-key", "retry_delay_sec": 0, "base_url": "http://fake", "model": "fake"}

    def is_configured(self):
        return True

    def chat_json(self, *args, **kwargs):
        self.calls += 1
        raise LLMTransientError("simulated timeout")


class M303AcceptanceTest(unittest.TestCase):
    def assert_schema(self, schema_name, payload):
        errors = validation_errors(schema_name, payload)
        self.assertFalse(errors, "%s validation failed: %s" % (schema_name, errors))

    def make_entry(self, base):
        model_dir, _, entry = make_fixture(base)
        entry = dict(entry)
        entry["image_id"] = IMAGE_ID
        entry["acquire_date"] = "2026-07-11"
        return model_dir, entry

    def make_app(self, base, model_dir, entry, adapter, start_worker=True):
        return create_app({
            "TESTING": True,
            "DB_PATH": str(base / "tasks.db"),
            "OUTPUT_ROOT": str(base / "runs"),
            "TOOL_CACHE_DIR": str(base / "cache"),
            "MODEL_DIR": str(model_dir),
            "SAMPLE_REGISTRY": {DEFAULT_SAMPLE_ID: entry},
            "LLM_ADAPTER": adapter,
            "START_WORKER": start_worker,
        })

    def wait_final(self, client, task_id, timeout_seconds=10):
        final = None
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            final = client.get("/api/v1/tasks/" + task_id).get_json()
            if final["status"] in ("succeeded", "failed"):
                return final
            time.sleep(0.05)
        self.fail("Task did not finish in time: %s" % final)

    def test_20_instructions_end_to_end_with_mock_adapter(self):
        instructions = json.loads(INSTRUCTIONS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(instructions), 20)
        planner = LLMAdapter(mode="mock", settings={"api_key": "", "retry_delay_sec": 0})
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, entry = self.make_entry(base)
            adapter = LLMAdapter(mode="mock", settings={"api_key": "", "retry_delay_sec": 0})
            app = self.make_app(base, model_dir, entry, adapter, start_worker=True)
            client = app.test_client()
            ready_completed = 0
            clarified = 0
            generation_modes = {"template": 0, "mock": 0}
            try:
                for case in instructions:
                    plan = planner.plan_task(case["instruction"], [DEFAULT_SAMPLE_ID])
                    self.assertEqual(plan["status"], case["expected_status"], case["id"])
                    expected_missing = sorted(case.get("expected_missing_fields") or [])
                    self.assertEqual(sorted(plan.get("missing_fields") or []), expected_missing, case["id"])
                    if plan["status"] != "ready":
                        self.assertIsNone(plan["task_request"], case["id"])
                        clarified += 1
                        continue

                    task_request = plan["task_request"]
                    self.assert_schema("task_create_request.schema.json", task_request)
                    created = client.post(
                        "/api/v1/tasks",
                        data=json.dumps(task_request, ensure_ascii=False),
                        content_type="application/json",
                    )
                    self.assertEqual(created.status_code, 202, case["id"])
                    created_body = created.get_json()
                    self.assert_schema("task_create_response.schema.json", created_body)
                    task_id = created_body["task_id"]
                    final = self.wait_final(client, task_id)
                    self.assert_schema("task_status_response.schema.json", final)
                    self.assertEqual(final["status"], "succeeded", case["id"])

                    seg = client.get("/api/v1/tasks/" + task_id + "/segmentation")
                    self.assertEqual(seg.status_code, 200, case["id"])
                    self.assert_schema("segmentation_response.schema.json", seg.get_json())
                    area = client.get("/api/v1/tasks/" + task_id + "/area")
                    self.assertEqual(area.status_code, 200, case["id"])
                    self.assert_schema("area_response.schema.json", area.get_json())
                    report = client.get("/api/v1/tasks/" + task_id + "/report")
                    self.assertEqual(report.status_code, 200, case["id"])
                    self.assert_schema("report_response.schema.json", report.get_json())
                    expected_mode = "template" if case["expected_options"]["use_llm_report"] is False else "mock"
                    self.assertEqual(report.get_json()["generation_mode"], expected_mode, case["id"])
                    self.assertTrue(
                        check_report_consistency(report.get_json()["content"], area.get_json())["consistent"],
                        case["id"],
                    )
                    generation_modes[expected_mode] += 1
                    ready_completed += 1

                    if ready_completed == 1:
                        mask = client.get("/api/v1/tasks/" + task_id + "/files/segmentation_mask.png")
                        self.assertEqual(mask.status_code, 200)
                        self.assertIn("image/png", mask.headers.get("Content-Type", ""))
                        csv = client.get("/api/v1/tasks/" + task_id + "/files/area_table.csv?download=1")
                        self.assertEqual(csv.status_code, 200)
                        self.assertIn("class_id,class_name,pixel_count,area_km2,ratio_percent", csv.get_data(as_text=True))
                        knowledge = client.post(
                            "/api/v1/knowledge/query",
                            data=json.dumps({"query": "新疆棉花生育期", "top_k": 3}),
                            content_type="application/json",
                        )
                        self.assertEqual(knowledge.status_code, 501)
                        self.assertEqual(knowledge.get_json()["error"]["code"], "KG_NOT_ENABLED")
                        self.assert_schema("error_response.schema.json", knowledge.get_json())
                        (base / "runs" / task_id / "task.json").unlink()
                        missing_file = client.get("/api/v1/tasks/" + task_id + "/files/task.json")
                        self.assertEqual(missing_file.status_code, 404)
                        self.assertEqual(missing_file.get_json()["error"]["code"], "FILE_NOT_FOUND")
            finally:
                app.task_worker.stop()

            self.assertEqual(ready_completed, 10)
            self.assertEqual(clarified, 10)
            self.assertEqual(generation_modes, {"template": 2, "mock": 8})

    def test_tracked_instruction_results_are_20_of_20(self):
        instructions = json.loads(INSTRUCTIONS_PATH.read_text(encoding="utf-8"))
        results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(instructions), 20)
        self.assertEqual(results["total"], 20)
        self.assertEqual(results["passed"], 20)
        self.assertTrue(results["all_passed"])
        self.assertEqual(results["ready_cases"], 10)
        self.assertEqual(results["clarification_cases"], 10)
        self.assertEqual(results["mode"], "mock")

    def test_failure_paths_of_llm_retry_and_mock_fallback(self):
        for client_class, expected_mode, expected_calls in (
            (RetryThenSuccessClient, "llm", 2),
            (AlwaysFailClient, "mock", 2),
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                base = Path(tmpdir)
                model_dir, entry = self.make_entry(base)
                fake = client_class()
                adapter = LLMAdapter(client=fake, settings=fake.settings, mode="primary")
                app = self.make_app(base, model_dir, entry, adapter, start_worker=True)
                client = app.test_client()
                try:
                    created = client.post(
                        "/api/v1/tasks",
                        data=json.dumps({
                            "sample_id": DEFAULT_SAMPLE_ID,
                            "options": {"model_id": "rf_v1_20261218", "use_llm_report": True, "llm_mode": "primary"},
                        }),
                        content_type="application/json",
                    )
                    self.assertEqual(created.status_code, 202)
                    task_id = created.get_json()["task_id"]
                    final = self.wait_final(client, task_id)
                    self.assert_schema("task_status_response.schema.json", final)
                    self.assertEqual(final["status"], "succeeded")
                    report = client.get("/api/v1/tasks/" + task_id + "/report")
                    self.assertEqual(report.status_code, 200)
                    self.assert_schema("report_response.schema.json", report.get_json())
                    self.assertEqual(report.get_json()["generation_mode"], expected_mode)
                    area = client.get("/api/v1/tasks/" + task_id + "/area").get_json()
                    self.assertTrue(check_report_consistency(report.get_json()["content"], area)["consistent"])
                    self.assertEqual(fake.calls, expected_calls)
                finally:
                    app.task_worker.stop()

    def test_api_error_codes_and_worker_failure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, entry = self.make_entry(base)
            adapter = LLMAdapter(mode="mock", settings={"api_key": "", "retry_delay_sec": 0})
            app = self.make_app(base, model_dir, entry, adapter, start_worker=False)
            client = app.test_client()
            try:
                invalid = client.post("/api/v1/tasks", data=json.dumps({}), content_type="application/json")
                self.assertEqual(invalid.status_code, 400)
                self.assertEqual(invalid.get_json()["error"]["code"], "INVALID_REQUEST")
                self.assert_schema("error_response.schema.json", invalid.get_json())

                unknown_sample = client.post(
                    "/api/v1/tasks", data=json.dumps({"sample_id": "missing_sample"}), content_type="application/json"
                )
                self.assertEqual(unknown_sample.status_code, 404)
                self.assertEqual(unknown_sample.get_json()["error"]["code"], "SAMPLE_NOT_FOUND")

                unknown_model = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": DEFAULT_SAMPLE_ID, "options": {"model_id": "missing_model"}}),
                    content_type="application/json",
                )
                self.assertEqual(unknown_model.status_code, 404)
                self.assertEqual(unknown_model.get_json()["error"]["code"], "MODEL_NOT_FOUND")

                missing_task = client.get("/api/v1/tasks/task_20261220_000000_ffff")
                self.assertEqual(missing_task.status_code, 404)
                self.assertEqual(missing_task.get_json()["error"]["code"], "TASK_NOT_FOUND")
                self.assert_schema("error_response.schema.json", missing_task.get_json())

                queued = client.post(
                    "/api/v1/tasks", data=json.dumps({"sample_id": DEFAULT_SAMPLE_ID}), content_type="application/json"
                )
                self.assertEqual(queued.status_code, 202)
                task_id = queued.get_json()["task_id"]
                not_ready = client.get("/api/v1/tasks/" + task_id + "/segmentation")
                self.assertEqual(not_ready.status_code, 409)
                self.assertEqual(not_ready.get_json()["error"]["code"], "TASK_NOT_READY")
                self.assert_schema("error_response.schema.json", not_ready.get_json())

                bad_file = client.get("/api/v1/tasks/" + task_id + "/files/not_allowed.txt")
                self.assertEqual(bad_file.status_code, 400)
                self.assertEqual(bad_file.get_json()["error"]["code"], "INVALID_REQUEST")

                bad_knowledge = client.post("/api/v1/knowledge/query", data=json.dumps({}), content_type="application/json")
                self.assertEqual(bad_knowledge.status_code, 400)
                self.assertEqual(bad_knowledge.get_json()["error"]["code"], "INVALID_REQUEST")
                good_knowledge = client.post(
                    "/api/v1/knowledge/query", data=json.dumps({"query": "测试"}), content_type="application/json"
                )
                self.assertEqual(good_knowledge.status_code, 501)
                self.assertEqual(good_knowledge.get_json()["error"]["code"], "KG_NOT_ENABLED")
            finally:
                app.task_worker.stop()

        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, entry = self.make_entry(base)
            broken = base / "broken.npz"
            broken.write_text("not an npz", encoding="utf-8")
            broken_entry = dict(entry)
            broken_entry["source_npz"] = str(broken)
            adapter = LLMAdapter(mode="mock", settings={"api_key": "", "retry_delay_sec": 0})
            app = self.make_app(base, model_dir, broken_entry, adapter, start_worker=True)
            client = app.test_client()
            try:
                created = client.post(
                    "/api/v1/tasks", data=json.dumps({"sample_id": DEFAULT_SAMPLE_ID}), content_type="application/json"
                )
                self.assertEqual(created.status_code, 202)
                task_id = created.get_json()["task_id"]
                final = self.wait_final(client, task_id)
                self.assert_schema("task_status_response.schema.json", final)
                self.assertEqual(final["status"], "failed")
                self.assertEqual(final["error"]["code"], "IMAGE_FORMAT_UNSUPPORTED")
                log_text = (base / "runs" / task_id / "task.log.jsonl").read_text(encoding="utf-8")
                self.assertIn("task_failed", log_text)
            finally:
                app.task_worker.stop()


if __name__ == "__main__":
    unittest.main()