# -*- coding: utf-8 -*-
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.llm.adapter import LLMAdapter  # noqa: E402
from src.llm.client import (  # noqa: E402
    LLMResponseError, LLMTransientError, LLMUnavailableError,
    OpenAICompatibleClient, parse_json_payload,
)
from src.llm.mock import deterministic_plan, has_digits  # noqa: E402
from src.llm.reporting import build_area_table_lines, check_report_consistency  # noqa: E402
from src.services.contracts import DEFAULT_MODEL_ID, DEFAULT_SAMPLE_ID, validation_errors  # noqa: E402
from src.services.tools import Toolset  # noqa: E402


def area_fixture():
    return {
        "task_id": "task_llm_test",
        "class_map_version": "v1",
        "unit": "km2",
        "pixel_size_m": 10,
        "pixel_area_m2": 100,
        "valid_pixels": 9000,
        "ignore_pixels": 1000,
        "valid_area_km2": 0.9,
        "ignore_area_km2": 0.1,
        "classes": [
            {"class_id": 0, "name": "其他/背景", "pixels": 5000, "area_km2": 0.5, "ratio_percent": 55.5556},
            {"class_id": 1, "name": "棉花", "pixels": 2500, "area_km2": 0.25, "ratio_percent": 27.7778},
            {"class_id": 2, "name": "玉米", "pixels": 1500, "area_km2": 0.15, "ratio_percent": 16.6667},
        ],
    }


class FakeLLMClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.settings = {"api_key": "test-key", "retry_delay_sec": 0, "base_url": "http://fake", "model": "fake"}

    def is_configured(self):
        return True

    def chat_json(self, messages, response_schema=None, tools=None, tool_choice=None, max_tokens=None, temperature=0.0):
        self.calls.append({"messages": messages, "schema": response_schema, "tools": tools})
        if not self.responses:
            raise LLMTransientError("no more fake responses")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return {"data": item, "usage": {}, "http_status": 200}


class AlwaysTransientClient:
    def __init__(self):
        self.calls = 0
        self.settings = {"api_key": "test-key", "retry_delay_sec": 0, "base_url": "http://fake", "model": "fake"}

    def is_configured(self):
        return True

    def chat_json(self, *args, **kwargs):
        self.calls += 1
        raise LLMTransientError("simulated timeout")


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.last = None

    def post(self, url, headers=None, json=None, timeout=None):
        self.last = {"url": url, "headers": headers, "payload": json, "timeout": timeout}
        return self.response


class M302LLMAdapterTest(unittest.TestCase):
    def test_parse_json_payload_and_client_json_mode(self):
        parsed = parse_json_payload("```json\n{\"ok\": true}\n```")
        self.assertEqual(parsed, {"ok": True})
        body = {
            "choices": [{"message": {"content": "```json\n{\"summary\":\"ok\",\"key_points\":[\"p\"]}\n```"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 2},
        }
        session = FakeSession(FakeResponse(200, body))
        settings = {
            "api_key": "test-key", "base_url": "https://example.test", "model": "test-model",
            "disable_thinking": True, "timeout_sec": 5, "max_tokens": 200,
        }
        client = OpenAICompatibleClient(settings=settings, session=session)
        result = client.chat_json([{"role": "user", "content": "hi"}], response_schema={"type": "object"})
        self.assertEqual(result["data"], {"summary": "ok", "key_points": ["p"]})
        self.assertEqual(session.last["url"], "https://example.test/chat/completions")
        self.assertEqual(session.last["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(session.last["payload"]["response_format"], {"type": "json_object"})
        self.assertEqual(session.last["payload"]["thinking"], {"type": "disabled"})

        tool_body = {
            "choices": [{"message": {"tool_calls": [{"function": {"arguments": "{\"status\":\"ready\"}"}}]}}],
            "usage": {},
        }
        tool_client = OpenAICompatibleClient(settings=settings, session=FakeSession(FakeResponse(200, tool_body)))
        tool_result = tool_client.chat_json(
            [{"role": "user", "content": "plan"}],
            tools=[{"name": "submit", "description": "d", "parameters": {"type": "object"}}],
        )
        self.assertEqual(tool_result["data"], {"status": "ready"})

        with self.assertRaises(LLMTransientError):
            OpenAICompatibleClient(settings=settings, session=FakeSession(FakeResponse(429, {}))).chat_json(
                [{"role": "user", "content": "hi"}], response_schema={"type": "object"}
            )
        with self.assertRaises(LLMUnavailableError):
            OpenAICompatibleClient(settings=settings, session=FakeSession(FakeResponse(401, {}))).chat_json(
                [{"role": "user", "content": "hi"}], response_schema={"type": "object"}
            )
        with self.assertRaises(LLMResponseError):
            OpenAICompatibleClient(
                settings=settings,
                session=FakeSession(FakeResponse(200, {"choices": [{"message": {"content": "not json"}}]})),
            ).chat_json([{"role": "user", "content": "hi"}], response_schema={"type": "object"})

    def test_deterministic_plan_and_clarification(self):
        ready = deterministic_plan("请分析石河子 2026-07-11 的棉花和玉米面积")
        self.assertEqual(ready["status"], "ready")
        self.assertEqual(ready["task_request"]["sample_id"], DEFAULT_SAMPLE_ID)
        self.assertEqual(ready["task_request"]["options"]["model_id"], DEFAULT_MODEL_ID)
        self.assertFalse(validation_errors("task_create_request.schema.json", ready["task_request"]))

        missing = deterministic_plan("帮我分析农作物面积")
        self.assertEqual(missing["status"], "needs_clarification")
        self.assertIsNone(missing["task_request"])
        self.assertIn("region", missing["missing_fields"])
        self.assertIn("date", missing["missing_fields"])

        bad_date = deterministic_plan("分析石河子 2026-07-12 的作物面积")
        self.assertEqual(bad_date["status"], "needs_clarification")
        self.assertEqual(bad_date["missing_fields"], ["date"])

        bad_crop = deterministic_plan("分析石河子 2026-07-11 的小麦面积")
        self.assertEqual(bad_crop["status"], "needs_clarification")
        self.assertEqual(bad_crop["missing_fields"], ["crops"])

        offline = deterministic_plan("石河子 2026-07-11 离线 mock 分析")
        self.assertEqual(offline["status"], "ready")
        self.assertEqual(offline["task_request"]["options"]["llm_mode"], "mock")

    def test_adapter_plan_task_uses_llm_and_falls_back(self):
        valid = {"status": "ready", "sample_id": DEFAULT_SAMPLE_ID, "missing_fields": [], "message": "ok"}
        client = FakeLLMClient([valid])
        adapter = LLMAdapter(client=client, settings=client.settings, mode="primary")
        result = adapter.plan_task("请分析石河子 2026-07-11 的作物面积", [DEFAULT_SAMPLE_ID])
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["task_request"]["sample_id"], DEFAULT_SAMPLE_ID)
        self.assertEqual(adapter.last_call_count, 1)

        client_retry = FakeLLMClient([LLMResponseError("bad json"), valid])
        adapter_retry = LLMAdapter(client=client_retry, settings=client_retry.settings, mode="primary")
        result_retry = adapter_retry.plan_task("请分析石河子 2026-07-11 的作物面积", [DEFAULT_SAMPLE_ID])
        self.assertEqual(result_retry["status"], "ready")
        self.assertEqual(adapter_retry.last_call_count, 2)

        transient = AlwaysTransientClient()
        adapter_fallback = LLMAdapter(client=transient, settings=transient.settings, mode="primary")
        result_fallback = adapter_fallback.plan_task("请分析石河子 2026-07-11 的作物面积", [DEFAULT_SAMPLE_ID])
        self.assertEqual(result_fallback["status"], "ready")
        self.assertEqual(transient.calls, 2)

        no_call_client = FakeLLMClient([])
        adapter_missing = LLMAdapter(client=no_call_client, settings=no_call_client.settings, mode="primary")
        missing = adapter_missing.plan_task("帮我分析农作物面积", [DEFAULT_SAMPLE_ID])
        self.assertEqual(missing["status"], "needs_clarification")
        self.assertEqual(no_call_client.calls, [])

    def test_adapter_report_bundle_modes_retry_and_fallback(self):
        area = area_fixture()
        template = LLMAdapter(client=FakeLLMClient([]), settings={"api_key": ""}, mode="mock").generate_report_bundle(
            area, use_llm_report=False, llm_mode="primary"
        )
        self.assertEqual(template["generation_mode"], "template")
        mock = LLMAdapter(client=FakeLLMClient([]), settings={"api_key": ""}, mode="mock").generate_report_bundle(
            area, use_llm_report=True, llm_mode="mock"
        )
        self.assertEqual(mock["generation_mode"], "mock")

        valid_summary = {"summary": "本次分析用于流程验证。", "key_points": ["所有结果仅用于流程演示。"]}
        client = FakeLLMClient([valid_summary])
        adapter = LLMAdapter(client=client, settings=client.settings, mode="primary")
        llm = adapter.generate_report_bundle(area, use_llm_report=True, llm_mode="primary")
        self.assertEqual(llm["generation_mode"], "llm")
        self.assertFalse(has_digits(llm["summary"]))

        client_repair = FakeLLMClient([
            {"summary": "错误数字 123", "key_points": ["ok"]},
            valid_summary,
        ])
        adapter_repair = LLMAdapter(client=client_repair, settings=client_repair.settings, mode="primary")
        repaired = adapter_repair.generate_report_bundle(area, use_llm_report=True, llm_mode="primary")
        self.assertEqual(repaired["generation_mode"], "llm")
        self.assertEqual(adapter_repair.last_call_count, 2)

        client_bad = FakeLLMClient([
            {"summary": "错误 1", "key_points": ["x"]},
            {"summary": "错误 2", "key_points": ["y"]},
        ])
        adapter_bad = LLMAdapter(client=client_bad, settings=client_bad.settings, mode="primary")
        fallback = adapter_bad.generate_report_bundle(area, use_llm_report=True, llm_mode="primary")
        self.assertEqual(fallback["generation_mode"], "mock")
        self.assertEqual(adapter_bad.last_call_count, 2)

        transient = AlwaysTransientClient()
        adapter_transient = LLMAdapter(client=transient, settings=transient.settings, mode="primary")
        fallback_transient = adapter_transient.generate_report_bundle(area, use_llm_report=True, llm_mode="primary")
        self.assertEqual(fallback_transient["generation_mode"], "mock")
        self.assertEqual(transient.calls, 2)

    def test_report_consistency_detects_changes(self):
        area = area_fixture()
        content = "## 面积统计\n\n" + "\n".join(build_area_table_lines(area))
        consistent = check_report_consistency(content, area)
        self.assertTrue(consistent["consistent"])
        self.assertEqual(consistent["mismatches"], [])
        broken = content.replace("0.50", "0.60")
        inconsistent = check_report_consistency(broken, area)
        self.assertFalse(inconsistent["consistent"])
        self.assertTrue(inconsistent["mismatches"])

    def test_toolset_generate_report_uses_adapter_and_consistency(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            area = area_fixture()
            task_id = "task_llm_test"
            area_dir = base / "runs" / task_id
            area_dir.mkdir(parents=True, exist_ok=True)
            area_path = area_dir / "area_result.json"
            area_path.write_text(json.dumps(area, ensure_ascii=False, indent=2), encoding="utf-8")
            registry = {
                "test_sample": {
                    "source_npz": str(base / "sample.npz"),
                    "rgb_preview": str(base / "rgb.png"),
                    "ndvi_preview": str(base / "ndvi.png"),
                    "width": 16, "height": 16, "crs": "EPSG:32645",
                    "pixel_size_m": 10.0, "class_map_version": "v1",
                    "image_id": "S2B_45TVK_20260711_0_L2A", "acquire_date": "2026-07-11",
                    "title": "test", "region": "test",
                }
            }
            valid_summary = {"summary": "本次分析用于流程验证。", "key_points": ["仅用于流程演示。"]}
            client = FakeLLMClient([valid_summary])
            adapter = LLMAdapter(client=client, settings=client.settings, mode="primary")
            tools = Toolset(
                repo_root=REPO_ROOT,
                output_root=base / "runs",
                tool_cache_dir=base / "cache",
                sample_registry=registry,
                env={},
                llm_adapter=adapter,
            )
            report = tools.generate_report(task_id, "test_sample", DEFAULT_MODEL_ID, str(area_path), True, "primary")
            self.assertEqual(report["generation_mode"], "llm")
            self.assertTrue(tools.resolve_path(report["report_path"]).exists())
            self.assertIn("本次分析用于流程验证", report["content"])
            self.assertTrue(adapter.report_consistency(report["content"], area)["consistent"])

            transient = AlwaysTransientClient()
            adapter2 = LLMAdapter(client=transient, settings=transient.settings, mode="primary")
            tools2 = Toolset(
                repo_root=REPO_ROOT,
                output_root=base / "runs2",
                tool_cache_dir=base / "cache2",
                sample_registry=registry,
                env={},
                llm_adapter=adapter2,
            )
            area_dir2 = base / "runs2" / task_id
            area_dir2.mkdir(parents=True, exist_ok=True)
            area_path2 = area_dir2 / "area_result.json"
            area_path2.write_text(json.dumps(area, ensure_ascii=False, indent=2), encoding="utf-8")
            fallback_report = tools2.generate_report(
                task_id, "test_sample", DEFAULT_MODEL_ID, str(area_path2), True, "primary"
            )
            self.assertEqual(fallback_report["generation_mode"], "mock")
            self.assertTrue(adapter2.report_consistency(fallback_report["content"], area)["consistent"])


if __name__ == "__main__":
    unittest.main()