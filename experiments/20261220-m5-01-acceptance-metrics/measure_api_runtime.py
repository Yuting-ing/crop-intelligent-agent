#!/usr/bin/env python3
"""M5-01: Measure real local API task runtime for the 1024x1024 demo."""

import argparse
import json
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import requests

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_SAMPLE_ID = "shihezi_20260711_t45tvk_1024"
DEFAULT_MODEL_ID = "rf_v1_20261218"


def task_options(mode: str) -> Dict[str, Any]:
    if mode == "template":
        return {
            "model_id": DEFAULT_MODEL_ID,
            "use_llm_report": False,
            "llm_mode": "primary",
        }
    if mode == "mock":
        return {
            "model_id": DEFAULT_MODEL_ID,
            "use_llm_report": True,
            "llm_mode": "mock",
        }
    raise ValueError("unsupported mode: %s" % mode)


def wait_for_health(base_url: str, timeout_sec: float) -> Dict[str, Any]:
    deadline = time.time() + timeout_sec
    last_error = None
    while time.time() < deadline:
        try:
            response = requests.get(base_url + "/api/v1/health", timeout=5)
            response.raise_for_status()
            payload = response.json()
            if payload.get("status") == "ok" and payload.get("model_ready"):
                return payload
            last_error = payload
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
        time.sleep(0.25)
    raise RuntimeError("service health check failed: %s" % last_error)


def run_task(
    base_url: str,
    mode: str,
    timeout_sec: float,
    poll_interval_sec: float,
) -> Dict[str, Any]:
    started = time.perf_counter()
    response = requests.post(
        base_url + "/api/v1/tasks",
        json={"sample_id": DEFAULT_SAMPLE_ID, "options": task_options(mode)},
        timeout=10,
    )
    response.raise_for_status()
    created = response.json()
    task_id = created["task_id"]

    status_payload: Dict[str, Any] = {}
    while time.perf_counter() - started <= timeout_sec:
        status_response = requests.get(
            base_url + "/api/v1/tasks/" + task_id,
            timeout=10,
        )
        status_response.raise_for_status()
        status_payload = status_response.json()
        if status_payload.get("status") in ("succeeded", "failed"):
            break
        time.sleep(poll_interval_sec)
    else:
        raise TimeoutError("task %s did not finish within %.1fs" % (task_id, timeout_sec))

    duration_sec = time.perf_counter() - started
    status = status_payload.get("status")
    result_checks_ok = False
    generation_mode = None
    if status == "succeeded":
        seg = requests.get(base_url + "/api/v1/tasks/" + task_id + "/segmentation", timeout=10)
        area = requests.get(base_url + "/api/v1/tasks/" + task_id + "/area", timeout=10)
        report = requests.get(base_url + "/api/v1/tasks/" + task_id + "/report", timeout=10)
        result_checks_ok = all(item.status_code == 200 for item in (seg, area, report))
        if report.status_code == 200:
            generation_mode = report.json().get("generation_mode")

    return {
        "task_id": task_id,
        "status": status,
        "duration_sec": round(duration_sec, 6),
        "generation_mode": generation_mode,
        "result_checks_ok": bool(result_checks_ok),
        "error": status_payload.get("error"),
    }


def summarize(values: List[float]) -> Dict[str, float]:
    array = np.asarray(values, dtype=float)
    return {
        "min_sec": round(float(np.min(array)), 6),
        "p50_sec": round(float(np.percentile(array, 50)), 6),
        "p95_sec": round(float(np.percentile(array, 95)), 6),
        "max_sec": round(float(np.max(array)), 6),
        "mean_sec": round(float(np.mean(array)), 6),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure 1024x1024 API task runtime for M5-01")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--mode", choices=["template", "mock"], default="template")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--poll-interval", type=float, default=0.02)
    parser.add_argument("--warmup", action="store_true", default=True)
    parser.add_argument("--no-warmup", dest="warmup", action="store_false")
    parser.add_argument("--output", default="outputs/m5_eval/api_runtime_metrics.json")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")

    health = wait_for_health(base_url, timeout_sec=30.0)
    warmup = None
    if args.warmup:
        warmup = run_task(base_url, args.mode, args.timeout, args.poll_interval)
        if warmup["status"] != "succeeded":
            raise SystemExit("warmup task failed: %s" % warmup)

    tasks = [
        run_task(base_url, args.mode, args.timeout, args.poll_interval)
        for _ in range(args.runs)
    ]
    durations = [item["duration_sec"] for item in tasks]
    all_succeeded = all(
        item["status"] == "succeeded" and item["result_checks_ok"] for item in tasks
    )
    expected_mode = "template" if args.mode == "template" else "mock"
    mode_matches = all(item["generation_mode"] == expected_mode for item in tasks)
    payload = {
        "task": "M5-01 local 1024x1024 API runtime measurement",
        "base_url": base_url,
        "sample_id": DEFAULT_SAMPLE_ID,
        "model_id": DEFAULT_MODEL_ID,
        "mode": args.mode,
        "runs": args.runs,
        "warmup": warmup,
        "health": health,
        "all_succeeded": all_succeeded,
        "generation_mode_matches": mode_matches,
        "durations_sec": durations,
        "summary": summarize(durations),
        "tasks": tasks,
        "method": {
            "timer": "time.perf_counter around POST /api/v1/tasks through terminal status poll",
            "poll_interval_sec": args.poll_interval,
            "warmup_excluded_from_summary": bool(args.warmup),
            "percentile_method": "numpy.percentile linear interpolation",
        },
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        "mode=%s runs=%d all_succeeded=%s generation_mode_matches=%s"
        % (args.mode, args.runs, all_succeeded, mode_matches)
    )
    print(
        "p50=%.4fs p95=%.4fs min=%.4fs max=%.4fs"
        % (
            payload["summary"]["p50_sec"],
            payload["summary"]["p95_sec"],
            payload["summary"]["min_sec"],
            payload["summary"]["max_sec"],
        )
    )
    print("output=%s" % output_path)
    return 0 if all_succeeded and mode_matches else 1


if __name__ == "__main__":
    raise SystemExit(main())