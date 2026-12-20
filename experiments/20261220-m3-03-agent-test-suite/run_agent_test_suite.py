#!/usr/bin/env python3
"""Run the 20 M3 agent test instructions through the frozen LLMAdapter."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
SUITE_DIR = Path(__file__).resolve().parent
DEFAULT_INSTRUCTIONS = SUITE_DIR / "instructions.json"
DEFAULT_RESULTS = SUITE_DIR / "results.json"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.llm.adapter import LLMAdapter  # noqa: E402
from src.services.contracts import DEFAULT_SAMPLE_ID, validation_errors  # noqa: E402


def run_suite(
    mode: str = "mock",
    instructions_path: Optional[Path] = None,
    output_path: Optional[Path] = None,
) -> Dict[str, Any]:
    instructions_path = Path(instructions_path or DEFAULT_INSTRUCTIONS)
    with instructions_path.open("r", encoding="utf-8") as handle:
        cases = json.load(handle)
    adapter = LLMAdapter(mode=mode, settings={"api_key": "", "retry_delay_sec": 0} if mode == "mock" else None)
    results: List[Dict[str, Any]] = []
    for case in cases:
        actual = adapter.plan_task(case["instruction"], [DEFAULT_SAMPLE_ID])
        expected_status = case["expected_status"]
        errors: List[str] = []
        if actual.get("status") != expected_status:
            errors.append("status expected %s, got %s" % (expected_status, actual.get("status")))
        actual_missing = sorted(actual.get("missing_fields") or [])
        expected_missing = sorted(case.get("expected_missing_fields") or [])
        if actual_missing != expected_missing:
            errors.append("missing_fields expected %s, got %s" % (expected_missing, actual_missing))
        if expected_status == "ready":
            task_request = actual.get("task_request")
            if not isinstance(task_request, dict):
                errors.append("ready case has no task_request")
            else:
                if task_request.get("sample_id") != case.get("expected_sample_id"):
                    errors.append("sample_id mismatch")
                if task_request.get("options") != case.get("expected_options"):
                    errors.append("options mismatch: %s" % task_request.get("options"))
                schema_errors = validation_errors("task_create_request.schema.json", task_request)
                if schema_errors:
                    errors.append("task_request schema errors: %s" % schema_errors)
        else:
            if actual.get("task_request") is not None:
                errors.append("clarification case must not return task_request")
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "instruction": case["instruction"],
                "expected_status": expected_status,
                "actual_status": actual.get("status"),
                "expected_missing_fields": case.get("expected_missing_fields") or [],
                "actual_missing_fields": actual.get("missing_fields") or [],
                "passed": len(errors) == 0,
                "errors": errors,
            }
        )

    passed = sum(1 for item in results if item["passed"])
    summary = {
        "mode": mode,
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "ready_cases": sum(1 for item in results if item["expected_status"] == "ready"),
        "clarification_cases": sum(1 for item in results if item["expected_status"] != "ready"),
        "all_passed": passed == len(results),
        "results": results,
    }
    output_path = Path(output_path or DEFAULT_RESULTS)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the M3 20-instruction agent test suite")
    parser.add_argument("--mode", choices=["mock", "primary"], default="mock")
    parser.add_argument("--instructions", default=str(DEFAULT_INSTRUCTIONS))
    parser.add_argument("--output", default=str(DEFAULT_RESULTS))
    args = parser.parse_args()
    summary = run_suite(args.mode, Path(args.instructions), Path(args.output))
    for item in summary["results"]:
        marker = "PASS" if item["passed"] else "FAIL"
        print("%s | %s | %s | %s" % (marker, item["id"], item["category"], item["instruction"]))
        for error in item["errors"]:
            print("       -", error)
    print(
        "SUMMARY: %d/%d passed | ready=%d | clarification=%d | mode=%s | output=%s"
        % (
            summary["passed"],
            summary["total"],
            summary["ready_cases"],
            summary["clarification_cases"],
            summary["mode"],
            args.output,
        )
    )
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())