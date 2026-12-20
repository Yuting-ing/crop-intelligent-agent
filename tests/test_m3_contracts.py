# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

import numpy as np
from jsonschema import Draft7Validator, FormatChecker

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_DIR = REPO_ROOT / "docs" / "04-interfaces" / "contracts" / "m3_v1"
SCHEMA_DIR = CONTRACT_DIR / "schemas"


def load_json(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_schema(test_case, schema, instance, label):
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
    test_case.assertFalse(errors, "%s failed schema validation: %s" % (label, [e.message for e in errors]))


class M3ContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = load_json(CONTRACT_DIR / "api_contract.json")
        cls.tools = load_json(CONTRACT_DIR / "tool_contracts.json")
        cls.state_machine = load_json(CONTRACT_DIR / "task_state_machine.json")
        cls.error_codes = load_json(CONTRACT_DIR / "error_codes.json")
        cls.schemas = {
            path.name: load_json(path)
            for path in sorted(SCHEMA_DIR.glob("*.schema.json"))
        }
        cls.error_set = {item["code"] for item in cls.error_codes["errors"]}

    def test_all_schemas_are_valid_draft7(self):
        self.assertEqual(len(self.schemas), 10)
        for name, schema in self.schemas.items():
            Draft7Validator.check_schema(schema)

    def test_frozen_endpoint_set_is_exactly_nine(self):
        actual = {(item["method"], item["path"]) for item in self.api["endpoints"]}
        expected = {
            ("GET", "/api/v1/health"),
            ("GET", "/api/v1/samples"),
            ("POST", "/api/v1/tasks"),
            ("GET", "/api/v1/tasks/{task_id}"),
            ("GET", "/api/v1/tasks/{task_id}/segmentation"),
            ("GET", "/api/v1/tasks/{task_id}/area"),
            ("GET", "/api/v1/tasks/{task_id}/report"),
            ("GET", "/api/v1/tasks/{task_id}/files/{filename}"),
            ("POST", "/api/v1/knowledge/query"),
        }
        self.assertEqual(actual, expected)
        self.assertTrue(self.api["endpoint_policy"]["no_new_endpoints_in_m3"])

    def test_endpoint_schema_references_and_error_codes_exist(self):
        for endpoint in self.api["endpoints"]:
            for field in ("request_schema", "response_schema"):
                ref = endpoint.get(field)
                if ref:
                    self.assertTrue((CONTRACT_DIR / ref).exists(), "%s missing %s" % (endpoint["id"], ref))
            for code in endpoint.get("error_codes", []):
                self.assertIn(code, self.error_set, "unknown error code %s" % code)

    def test_error_code_table(self):
        self.assertEqual(len(self.error_codes["errors"]), 14)
        for required in ("INVALID_REQUEST", "MASK_INVALID", "AREA_CALCULATION_FAILED",
                         "REPORT_GENERATION_FAILED", "LLM_UNAVAILABLE", "KG_NOT_ENABLED",
                         "FILE_NOT_FOUND", "INTERNAL_ERROR"):
            self.assertIn(required, self.error_set)

    def test_fixed_dag_and_state_machine(self):
        self.assertEqual(
            [item["step"] for item in self.state_machine["dag"]],
            ["validate_input", "load_sample", "segment_crops", "calculate_area", "generate_report", "completed"],
        )
        self.assertEqual(self.state_machine["terminal_states"], ["succeeded", "failed"])
        self.assertTrue(self.state_machine["no_automatic_task_retry"])
        self.assertEqual(
            self.state_machine["current_step_values"],
            ["queued", "validate_input", "load_sample", "segment_crops", "calculate_area", "generate_report", "completed"],
        )
        transitions = {(t["from"], t["to"]) for t in self.state_machine["transitions"]}
        self.assertEqual(transitions, {("queued", "running"), ("running", "succeeded"), ("running", "failed")})

    def test_tool_contracts_and_llm_adapter(self):
        names = [tool["name"] for tool in self.tools["tools"]]
        self.assertEqual(names, ["load_sample", "segment_crops", "calculate_area", "generate_report", "knowledge_query"])
        for tool in self.tools["tools"]:
            Draft7Validator.check_schema(tool["input_schema"])
            if tool["output_schema"] is not None:
                Draft7Validator.check_schema(tool["output_schema"])
            for code in tool["error_codes"]:
                self.assertIn(code, self.error_set)
        area_tool = next(tool for tool in self.tools["tools"] if tool["name"] == "calculate_area")
        self.assertEqual(
            set(area_tool["m2_error_mapping"].keys()),
            {"MASK_INVALID", "CLASS_MAP_INVALID", "PIXEL_SIZE_INVALID", "MASK_NOT_FOUND"},
        )
        functions = {fn["name"] for fn in self.tools["llm_adapter"]["functions"]}
        self.assertEqual(functions, {"plan_task", "report_consistency"})
        self.assertEqual(self.tools["llm_adapter"]["invocation_policy"]["max_total_llm_calls_per_task"], 3)

    def test_sample_registry_matches_api_default(self):
        self.assertEqual(self.api["default_sample_id"], "shihezi_20260711_t45tvk_1024")
        registry = self.tools["sample_registry"][self.api["default_sample_id"]]
        self.assertEqual(registry["width"], 1024)
        self.assertEqual(registry["height"], 1024)
        self.assertEqual(registry["crs"], "EPSG:32645")
        self.assertEqual(registry["pixel_size_m"], 10)
        self.assertEqual(self.api["default_model_id"], "rf_v1_20261218")

    def test_api_examples_validate(self):
        samples_response = {
            "samples": [{
                "sample_id": "shihezi_20260711_t45tvk_1024",
                "title": "石河子—玛纳斯 2026-07-11 演示样本",
                "region": "石河子—玛纳斯绿洲农业区",
                "image_id": "S2B_45TVK_20260711_0_L2A",
                "acquire_date": "2026-07-11",
                "crs": "EPSG:32645",
                "pixel_size_m": 10,
                "width": 1024,
                "height": 1024,
                "classes": [
                    {"id": 0, "name": "其他/背景", "color": "#bdbdbd"},
                    {"id": 1, "name": "棉花", "color": "#f4d03f"},
                    {"id": 2, "name": "玉米", "color": "#2ecc71"},
                ],
                "ignore_class": {"id": 255, "name": "忽略/不确定", "color": "#000000"},
            }]
        }
        validate_schema(self, self.schemas["samples_response.schema.json"], samples_response, "samples_response")
        validate_schema(self, self.schemas["health_response.schema.json"], {
            "status": "ok", "version": "mvp-0.1", "model_id": "rf_v1_20261218",
            "model_ready": True, "mock_mode_available": True, "llm_configured": True,
        }, "health_response")
        request = {"sample_id": "shihezi_20260711_t45tvk_1024",
                   "options": {"model_id": "rf_v1_20261218", "use_llm_report": True, "llm_mode": "primary"}}
        validate_schema(self, self.schemas["task_create_request.schema.json"], request, "task_create_request")
        task_id = "task_20261221_153000_a1b2"
        links = {
            "self": "/api/v1/tasks/" + task_id,
            "segmentation": "/api/v1/tasks/" + task_id + "/segmentation",
            "area": "/api/v1/tasks/" + task_id + "/area",
            "report": "/api/v1/tasks/" + task_id + "/report",
        }
        validate_schema(self, self.schemas["task_create_response.schema.json"], {
            "task_id": task_id, "status": "queued", "created_at": "2026-12-21T07:30:00Z", "links": links,
        }, "task_create_response")
        base_status = {
            "task_id": task_id, "progress": 55, "current_step": "segment_crops",
            "message": "正在生成作物分类掩膜", "created_at": "2026-12-21T07:30:00Z",
            "updated_at": "2026-12-21T07:30:03Z", "error": None, "links": links,
        }
        for status, progress, step in (("running", 55, "segment_crops"), ("succeeded", 100, "completed")):
            item = dict(base_status, status=status, progress=progress, current_step=step)
            validate_schema(self, self.schemas["task_status_response.schema.json"], item, "task_status_" + status)
        failed = dict(base_status, status="failed", error={"code": "INFERENCE_FAILED", "message": "模型推理失败"})
        validate_schema(self, self.schemas["task_status_response.schema.json"], failed, "task_status_failed")
        validate_schema(self, self.schemas["task_status_response.schema.json"], dict(
            base_status, status="queued", progress=0, current_step="queued"
        ), "task_status_queued")
        segmentation = {
            "task_id": task_id, "image_id": "S2B_45TVK_20260711_0_L2A", "model_id": "rf_v1_20261218",
            "mask_format": "png", "mask_width": 1024, "mask_height": 1024, "crs": "EPSG:32645",
            "pixel_size_m": 10,
            "classes": samples_response["samples"][0]["classes"],
            "ignore_class": samples_response["samples"][0]["ignore_class"],
            "pixel_counts": {"0": 728103, "1": 149147, "2": 171304, "255": 22},
            "mask_url": "/api/v1/tasks/" + task_id + "/files/segmentation_mask.png",
            "download_url": "/api/v1/tasks/" + task_id + "/files/segmentation_mask.png?download=1",
        }
        validate_schema(self, self.schemas["segmentation_response.schema.json"], segmentation, "segmentation_response")
        area = {
            "task_id": task_id, "unit": "km2", "pixel_size_m": 10, "pixel_area_m2": 100,
            "valid_pixels": 1048554, "ignore_pixels": 22, "valid_area_km2": 104.8554, "ignore_area_km2": 0.0022,
            "classes": [
                {"class_id": 0, "name": "其他/背景", "pixels": 728103, "area_km2": 72.8103, "ratio_percent": 69.4388},
                {"class_id": 1, "name": "棉花", "pixels": 149147, "area_km2": 14.9147, "ratio_percent": 14.2241},
                {"class_id": 2, "name": "玉米", "pixels": 171304, "area_km2": 17.1304, "ratio_percent": 16.3372},
            ],
            "csv_url": "/api/v1/tasks/" + task_id + "/files/area_table.csv",
            "generated_at": "2026-12-21T07:30:05Z",
        }
        validate_schema(self, self.schemas["area_response.schema.json"], area, "area_response")
        report = {
            "task_id": task_id, "format": "markdown", "generation_mode": "mock",
            "content": "# 报告", "download_url": "/api/v1/tasks/" + task_id + "/files/report.md",
        }
        validate_schema(self, self.schemas["report_response.schema.json"], report, "report_response")
        error = {"error": {"code": "KG_NOT_ENABLED", "message": "Knowledge graph is reserved"}, "request_id": "req_20261221_a1b2"}
        validate_schema(self, self.schemas["error_response.schema.json"], error, "error_response")
        validate_schema(self, self.schemas["knowledge_query_request.schema.json"], {"query": "问题", "top_k": 3}, "knowledge_query_request")


    def test_default_sample_file_metadata_when_available(self):
        registry = self.tools["sample_registry"][self.api["default_sample_id"]]
        source = REPO_ROOT / registry["source_npz"]
        if not source.exists():
            self.skipTest("local ignored 1024 sample file is not present")
        with np.load(str(source), allow_pickle=False) as data:
            self.assertEqual(data["B02"].shape, (1024, 1024))
            self.assertEqual(data["B04"].shape, (1024, 1024))
            self.assertEqual(str(data["crs"].item()), "EPSG:32645")
            self.assertEqual(float(data["pixel_size_m"].item()), 10.0)
            self.assertEqual(str(data["class_map_version"].item()), "v1")

    def test_failed_task_requires_error_object(self):
        schema = self.schemas["task_status_response.schema.json"]
        task_id = "task_20261221_153000_a1b2"
        failed_without_error = {
            "task_id": task_id,
            "status": "failed",
            "progress": 55,
            "current_step": "segment_crops",
            "message": "任务失败",
            "created_at": "2026-12-21T07:30:00Z",
            "updated_at": "2026-12-21T07:30:03Z",
            "error": None,
            "links": {
                "self": "/api/v1/tasks/" + task_id,
                "segmentation": "/api/v1/tasks/" + task_id + "/segmentation",
                "area": "/api/v1/tasks/" + task_id + "/area",
                "report": "/api/v1/tasks/" + task_id + "/report",
            },
        }
        validator = Draft7Validator(schema, format_checker=FormatChecker())
        self.assertTrue(list(validator.iter_errors(failed_without_error)))


if __name__ == "__main__":
    unittest.main()
