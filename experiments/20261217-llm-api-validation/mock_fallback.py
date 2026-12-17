#!/usr/bin/env python3
"""Deterministic offline fallback for the LLM planning/reporting layer.

This script does not call any network service and does not need an API key.
It is intended as the last-resort mock mode for demonstrations.
"""

import argparse
import json
from typing import Dict, List


def plan_task(region: str, date: str, crops: List[str]) -> Dict[str, object]:
    missing = not region or not date or not crops
    return {
        "intent": "crop_area_analysis",
        "region": region or "",
        "date": date or "",
        "crops": crops,
        "needs_clarification": missing,
    }


def generate_report(area_km2: Dict[str, float]) -> Dict[str, object]:
    total = round(sum(float(v) for v in area_km2.values()), 4)
    parts = [f"{name} {value} km²" for name, value in area_km2.items()]
    return {
        "summary": "离线 Mock 报告：根据已计算面积结果生成，内容不代表模型预测。" + "；".join(parts) + f"；合计 {total} km²。",
        "area_km2": area_km2,
        "total_area_km2": total,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic offline mock fallback")
    parser.add_argument("--region", default="石河子")
    parser.add_argument("--date", default="2026-07-11")
    parser.add_argument("--crops", default="棉花,玉米", help="Comma-separated crop names")
    parser.add_argument("--area-json", default='{"棉花": 12.34, "玉米": 8.76}', help="Computed area JSON")
    parser.add_argument("--demo", action="store_true", help="Run a fixed demonstration")
    args = parser.parse_args()

    crops = [c.strip() for c in args.crops.split(",") if c.strip()]
    area = json.loads(args.area_json)
    if not isinstance(area, dict):
        raise SystemExit("--area-json must be a JSON object")
    output = {
        "mode": "mock",
        "note": "offline fallback; not an LLM prediction",
        "plan": plan_task(args.region, args.date, crops),
        "report": generate_report(area),
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
