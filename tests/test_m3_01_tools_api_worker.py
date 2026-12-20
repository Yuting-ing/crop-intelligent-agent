# -*- coding: utf-8 -*-
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

import joblib
import numpy as np
from PIL import Image
from sklearn.ensemble import RandomForestClassifier

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.services.api import create_app  # noqa: E402
from src.services.contracts import validation_errors  # noqa: E402
from src.services.errors import ToolError  # noqa: E402
from src.services.tools import Toolset  # noqa: E402


def write_json(path, payload):
    with Path(path).open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def make_fixture(base_dir):
    base_dir = Path(base_dir)
    model_dir = base_dir / "model"
    model_dir.mkdir(parents=True, exist_ok=True)
    x = np.array(
        [
            [300, 600, 300, 1500, 0.65],
            [350, 650, 350, 2500, 0.75],
            [400, 700, 400, 3500, 0.80],
            [200, 500, 250, 1000, 0.60],
            [300, 600, 300, 2000, 0.72],
            [500, 800, 500, 4500, 0.82],
        ],
        dtype=np.float32,
    )
    y = np.array([0, 1, 2, 0, 1, 2], dtype=np.uint8)
    model = RandomForestClassifier(n_estimators=5, random_state=0)
    model.fit(x, y)
    joblib.dump(model, str(model_dir / "model.joblib"), compress=3)
    write_json(model_dir / "feature_schema.json", {
        "schema_version": "rf_features_v1",
        "feature_names": ["B02", "B03", "B04", "B08", "NDVI"],
        "feature_count": 5,
        "class_map_version": "v1",
    })
    write_json(model_dir / "model_meta.json", {
        "model_id": "rf_v1_20261218",
        "feature_schema_version": "rf_features_v1",
        "feature_names": ["B02", "B03", "B04", "B08", "NDVI"],
        "class_map_version": "v1",
        "split": {"test": ["p04", "p14"]},
    })

    sample_path = base_dir / "sample_16.npz"
    height, width = 16, 16
    b02 = np.full((height, width), 300, dtype=np.uint16)
    b03 = np.full((height, width), 600, dtype=np.uint16)
    b04 = np.full((height, width), 300, dtype=np.uint16)
    b08 = np.full((height, width), 1000, dtype=np.uint16)
    b08[4:8, :] = 3000
    b08[8:12, :] = 5000
    ndvi = ((b08.astype(np.float32) - b04.astype(np.float32)) / (b08.astype(np.float32) + b04.astype(np.float32))).astype(np.float32)
    nodata = np.zeros((height, width), dtype=bool)
    np.savez(
        str(sample_path),
        B02=b02, B03=b03, B04=b04, B08=b08, NDVI=ndvi, nodata_mask=nodata,
        crs=np.array("EPSG:32645"), pixel_size_m=np.array(10.0, dtype=np.float32),
        class_map_version=np.array("v1"),
    )
    registry_entry = {
        "source_npz": str(sample_path),
        "rgb_preview": str(base_dir / "sample_16_rgb.png"),
        "ndvi_preview": str(base_dir / "sample_16_ndvi.png"),
        "width": width,
        "height": height,
        "crs": "EPSG:32645",
        "pixel_size_m": 10.0,
        "class_map_version": "v1",
        "image_id": "S2B_test",
        "acquire_date": "2026-07-11",
        "title": "test sample",
        "region": "test region",
    }
    return model_dir, sample_path, registry_entry


class M301ToolsAndApiTest(unittest.TestCase):
    def assert_schema(self, schema_name, payload):
        errors = validation_errors(schema_name, payload)
        self.assertFalse(errors, "%s validation failed: %s" % (schema_name, errors))

    def make_toolset(self, tmpdir):
        base = Path(tmpdir)
        model_dir, _, entry = make_fixture(base)
        tools = Toolset(
            repo_root=REPO_ROOT,
            model_id="rf_v1_20261218",
            model_dir=model_dir,
            output_root=base / "runs",
            tool_cache_dir=base / "cache",
            sample_registry={"test_sample": entry},
            env={},
        )
        return tools, model_dir, entry

    def test_toolset_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tools, _, _ = self.make_toolset(tmpdir)
            sample = tools.load_sample("test_sample")
            self.assertEqual(sample["width"], 16)
            self.assertEqual(sample["height"], 16)
            self.assertEqual(set(sample.keys()), {
                "sample_id", "source_npz", "rgb_preview", "ndvi_preview",
                "width", "height", "crs", "pixel_size_m", "class_map_version",
            })
            seg = tools.segment_crops("test_sample", "rf_v1_20261218")
            self.assertTrue(tools.resolve_path(seg["mask_path"]).exists())
            self.assertEqual(seg["mask_format"], "png")
            self.assertEqual(sum(seg["pixel_counts"].values()), 256)
            self.assertEqual(set(seg["pixel_counts"].keys()), {"0", "1", "2", "255"})
            with Image.open(tools.resolve_path(seg["mask_path"])) as mask:
                self.assertEqual(mask.mode, "L")
            area = tools.calculate_area(
                task_id="task_tool_test",
                mask_path=seg["mask_path"],
                pixel_size_m=10.0,
                class_map_version="v1",
                ignore_class_id=255,
                expected_width=16,
                expected_height=16,
            )
            self.assertTrue(tools.resolve_path(area["area_result_path"]).exists())
            self.assertTrue(tools.resolve_path(area["area_table_path"]).exists())
            self.assertEqual(area["area_result"]["valid_pixels"] + area["area_result"]["ignore_pixels"], 256)
            report = tools.generate_report(
                task_id="task_tool_test",
                sample_id="test_sample",
                model_id="rf_v1_20261218",
                area_result_path=area["area_result_path"],
                use_llm_report=False,
                llm_mode="mock",
            )
            self.assertEqual(report["generation_mode"], "template")
            self.assertTrue(tools.resolve_path(report["report_path"]).exists())
            self.assertIn("面积统计", report["content"])
            self.assertIn("已知限制", report["content"])
            self.assertIn("%.4f" % area["area_result"]["classes"][0]["area_km2"], report["content"])
            with self.assertRaises(ToolError) as context:
                tools.knowledge_query("测试问题", 3)
            self.assertEqual(context.exception.code, "KG_NOT_ENABLED")
            self.assertEqual(context.exception.http_status, 501)

    def test_toolset_missing_sample_and_model_errors(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tools, _, _ = self.make_toolset(tmpdir)
            with self.assertRaises(ToolError) as context:
                tools.load_sample("missing_sample")
            self.assertEqual(context.exception.code, "SAMPLE_NOT_FOUND")
            missing_model_tools = Toolset(
                repo_root=REPO_ROOT,
                model_dir=Path(tmpdir) / "missing_model",
                output_root=Path(tmpdir) / "runs",
                tool_cache_dir=Path(tmpdir) / "cache",
                sample_registry=tools.sample_registry,
                env={},
            )
            with self.assertRaises(ToolError) as context:
                missing_model_tools.validate_input("test_sample", "rf_v1_20261218")
            self.assertEqual(context.exception.code, "MODEL_NOT_FOUND")

    def test_api_m3_01_endpoints_and_validation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, _, entry = make_fixture(base)
            app = create_app({
                "TESTING": True,
                "DB_PATH": str(base / "tasks.db"),
                "OUTPUT_ROOT": str(base / "runs"),
                "TOOL_CACHE_DIR": str(base / "cache"),
                "MODEL_DIR": str(model_dir),
                "SAMPLE_REGISTRY": {"test_sample": entry},
                "START_WORKER": False,
            })
            client = app.test_client()
            try:
                health = client.get("/api/v1/health")
                self.assertEqual(health.status_code, 200)
                self.assert_schema("health_response.schema.json", health.get_json())
                self.assertTrue(health.get_json()["model_ready"])

                samples = client.get("/api/v1/samples")
                self.assertEqual(samples.status_code, 200)
                self.assert_schema("samples_response.schema.json", samples.get_json())

                invalid = client.post("/api/v1/tasks", data=json.dumps({}), content_type="application/json")
                self.assertEqual(invalid.status_code, 400)
                self.assertEqual(invalid.get_json()["error"]["code"], "INVALID_REQUEST")
                self.assert_schema("error_response.schema.json", invalid.get_json())

                unknown = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": "unknown"}),
                    content_type="application/json",
                )
                self.assertEqual(unknown.status_code, 404)
                self.assertEqual(unknown.get_json()["error"]["code"], "SAMPLE_NOT_FOUND")
                self.assert_schema("error_response.schema.json", unknown.get_json())

                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": "test_sample"}),
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 202)
                created_body = created.get_json()
                self.assert_schema("task_create_response.schema.json", created_body)
                task_id = created_body["task_id"]

                status = client.get("/api/v1/tasks/" + task_id)
                self.assertEqual(status.status_code, 200)
                status_body = status.get_json()
                self.assert_schema("task_status_response.schema.json", status_body)
                self.assertEqual(status_body["status"], "queued")
                self.assertEqual(status_body["progress"], 0)
                self.assertEqual(status_body["current_step"], "queued")

                missing = client.get("/api/v1/tasks/task_20261220_000000_ffff")
                self.assertEqual(missing.status_code, 404)
                self.assertEqual(missing.get_json()["error"]["code"], "TASK_NOT_FOUND")
                self.assert_schema("error_response.schema.json", missing.get_json())
            finally:
                app.task_worker.stop()

    def test_worker_moves_task_through_fixed_dag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, _, entry = make_fixture(base)
            app = create_app({
                "TESTING": True,
                "DB_PATH": str(base / "tasks.db"),
                "OUTPUT_ROOT": str(base / "runs"),
                "TOOL_CACHE_DIR": str(base / "cache"),
                "MODEL_DIR": str(model_dir),
                "SAMPLE_REGISTRY": {"test_sample": entry},
                "START_WORKER": True,
            })
            client = app.test_client()
            try:
                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": "test_sample", "options": {"use_llm_report": False, "llm_mode": "mock"}}),
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 202)
                task_id = created.get_json()["task_id"]
                final = None
                for _ in range(120):
                    final = client.get("/api/v1/tasks/" + task_id).get_json()
                    if final["status"] in ("succeeded", "failed"):
                        break
                    time.sleep(0.05)
                self.assert_schema("task_status_response.schema.json", final)
                self.assertEqual(final["status"], "succeeded")
                self.assertEqual(final["progress"], 100)
                self.assertEqual(final["current_step"], "completed")
                self.assertIsNone(final["error"])

                output_dir = base / "runs" / task_id
                expected_files = {
                    "segmentation_mask.png", "area_result.json", "area_table.csv",
                    "report.md", "task.json", "task.log.jsonl",
                }
                self.assertTrue(expected_files.issubset({p.name for p in output_dir.iterdir()}))
                with (output_dir / "task.json").open("r", encoding="utf-8") as handle:
                    snapshot = json.load(handle)
                self.assertEqual(snapshot["status"], "succeeded")
                self.assertEqual(snapshot["report"]["generation_mode"], "template")
                area = snapshot["area"]["area_result"]
                self.assertEqual(area["valid_pixels"] + area["ignore_pixels"], 256)
                report_text = (output_dir / "report.md").read_text(encoding="utf-8")
                self.assertIn("%.4f" % area["classes"][0]["area_km2"], report_text)
                logs = [json.loads(line) for line in (output_dir / "task.log.jsonl").read_text(encoding="utf-8").splitlines()]
                steps = {item.get("step") for item in logs}
                for step in ("validate_input", "load_sample", "segment_crops", "calculate_area", "generate_report", "completed"):
                    self.assertIn(step, steps)
                self.assertIn("task_succeeded", {item.get("event") for item in logs})
            finally:
                app.task_worker.stop()

    def test_worker_failure_preserves_error_and_log(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            model_dir, _, entry = make_fixture(base)
            broken_path = base / "broken_sample.npz"
            broken_path.write_text("not an npz", encoding="utf-8")
            broken_entry = dict(entry)
            broken_entry["source_npz"] = str(broken_path)
            app = create_app({
                "TESTING": True,
                "DB_PATH": str(base / "tasks.db"),
                "OUTPUT_ROOT": str(base / "runs"),
                "TOOL_CACHE_DIR": str(base / "cache"),
                "MODEL_DIR": str(model_dir),
                "SAMPLE_REGISTRY": {"broken_sample": broken_entry},
                "START_WORKER": True,
            })
            client = app.test_client()
            try:
                created = client.post(
                    "/api/v1/tasks",
                    data=json.dumps({"sample_id": "broken_sample"}),
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 202)
                task_id = created.get_json()["task_id"]
                final = None
                for _ in range(120):
                    final = client.get("/api/v1/tasks/" + task_id).get_json()
                    if final["status"] in ("succeeded", "failed"):
                        break
                    time.sleep(0.05)
                self.assert_schema("task_status_response.schema.json", final)
                self.assertEqual(final["status"], "failed")
                self.assertEqual(final["error"]["code"], "IMAGE_FORMAT_UNSUPPORTED")
                self.assertEqual(final["current_step"], "load_sample")
                log_text = (base / "runs" / task_id / "task.log.jsonl").read_text(encoding="utf-8")
                self.assertIn("task_failed", log_text)
            finally:
                app.task_worker.stop()


if __name__ == "__main__":
    unittest.main()