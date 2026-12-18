#!/usr/bin/env python3
"""Validate the 10 M2-02 pilot masks and class coverage."""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "data" / "labels" / "pilot" / "manifest.csv"
DEFAULT_REPORT = REPO_ROOT / "outputs" / "annotator" / "mask_validation_report.json"
ALLOWED_VALUES = {0, 1, 2, 255}
SIZE = 256


def resolve_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else REPO_ROOT / path


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate M2-02 pilot masks")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        raise SystemExit("Label manifest not found: %s" % manifest_path)
    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    errors: List[str] = []
    warnings: List[str] = []
    tile_results: List[Dict[str, Any]] = []
    train_cotton_tiles = 0
    train_corn_tiles = 0
    test_cotton_tiles = 0
    test_corn_tiles = 0
    inferred_tiles = 0

    for row in rows:
        tile_id = row.get("tile_id", "")
        split = row.get("split", "")
        status = row.get("review_status", "")
        mask_path = resolve_path(row.get("mask_file", ""))
        result: Dict[str, Any] = {
            "tile_id": tile_id,
            "patch_id": row.get("patch_id", ""),
            "split": split,
            "mask_file": str(mask_path),
            "review_status": status,
            "quality_flag": row.get("quality_flag", ""),
            "exists": mask_path.exists(),
        }
        if not mask_path.exists():
            errors.append("Missing mask: %s" % mask_path)
            tile_results.append(result)
            continue
        try:
            with Image.open(mask_path) as image:
                result["mode"] = image.mode
                result["size"] = list(image.size)
                if image.mode != "L":
                    warnings.append("%s mode is %s, expected L" % (tile_id, image.mode))
                arr = np.asarray(image.convert("L"), dtype=np.uint8)
        except Exception as exc:
            errors.append("Cannot read %s: %s" % (mask_path, exc))
            tile_results.append(result)
            continue
        if arr.shape != (SIZE, SIZE):
            errors.append("%s shape is %s, expected (256, 256)" % (tile_id, arr.shape))
            tile_results.append(result)
            continue
        values = set(int(v) for v in np.unique(arr))
        if not values.issubset(ALLOWED_VALUES):
            errors.append("%s has invalid values: %s" % (tile_id, sorted(values)))
        counts = {str(v): int((arr == v).sum()) for v in sorted(ALLOWED_VALUES)}
        valid_pixels = counts["0"] + counts["1"] + counts["2"]
        ignore_ratio = counts["255"] / float(SIZE * SIZE)
        result.update({
            "counts": counts,
            "valid_pixels": valid_pixels,
            "ignore_ratio": round(ignore_ratio, 6),
            "has_cotton": counts["1"] > 0,
            "has_corn": counts["2"] > 0,
        })
        if row.get("quality_flag") == "inferred_reference_only":
            inferred_tiles += 1
        if status not in ("annotated", "reviewed"):
            errors.append("%s review_status is %s, expected annotated/reviewed" % (tile_id, status or "empty"))
        if ignore_ratio > 0.40:
            warnings.append("%s ignore ratio is %.1f%% (>40%%)" % (tile_id, ignore_ratio * 100))
        if split == "train":
            train_cotton_tiles += int(counts["1"] > 0)
            train_corn_tiles += int(counts["2"] > 0)
        if split == "test":
            test_cotton_tiles += int(counts["1"] > 0)
            test_corn_tiles += int(counts["2"] > 0)
        tile_results.append(result)

    if len(rows) != 10:
        errors.append("Expected 10 manifest rows, found %d" % len(rows))
    if train_cotton_tiles < 3:
        errors.append("Cotton must appear in at least 3 training tiles; found %d" % train_cotton_tiles)
    if train_corn_tiles < 3:
        errors.append("Corn must appear in at least 3 training tiles; found %d" % train_corn_tiles)
    if test_cotton_tiles < 1:
        errors.append("Cotton must appear in at least 1 test tile; found %d" % test_cotton_tiles)
    if test_corn_tiles < 1:
        errors.append("Corn must appear in at least 1 test tile; found %d" % test_corn_tiles)

    if inferred_tiles:
        warnings.append("%d tiles are marked inferred_reference_only; labels are for pipeline validation only, not ground truth" % inferred_tiles)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "manifest": str(manifest_path),
        "expected_tiles": 10,
        "summary": {
            "manifest_rows": len(rows),
            "train_cotton_tiles": train_cotton_tiles,
            "train_corn_tiles": train_corn_tiles,
            "test_cotton_tiles": test_cotton_tiles,
            "test_corn_tiles": test_corn_tiles,
            "inferred_reference_only_tiles": inferred_tiles,
            "label_quality": "inferred_reference_only" if inferred_tiles else "annotated",
            "passed": len(errors) == 0,
        },
        "errors": errors,
        "warnings": warnings,
        "tiles": tile_results,
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("M2-02 mask validation:", "PASS" if not errors else "FAIL")
    for item in tile_results:
        if item.get("exists") and "counts" in item:
            c = item["counts"]
            print("%s | %s | cotton=%d corn=%d ignore=%d | %s" % (item["patch_id"], item["split"], c["1"], c["2"], c["255"], item["review_status"]))
        else:
            print("%s | %s | MISSING" % (item.get("patch_id", ""), item.get("split", "")))
    print("coverage: train cotton_tiles=%d corn_tiles=%d; test cotton_tiles=%d corn_tiles=%d" % (train_cotton_tiles, train_corn_tiles, test_cotton_tiles, test_corn_tiles))
    if warnings:
        print("warnings:")
        for warning in warnings:
            print(" -", warning)
    if errors:
        print("errors:")
        for error in errors:
            print(" -", error)
    print("report:", report_path)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())