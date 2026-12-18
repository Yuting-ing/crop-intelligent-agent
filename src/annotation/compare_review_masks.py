#!/usr/bin/env python3
"""Compare repeat annotations against initial baselines for M2-02 review."""

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LABEL_MANIFEST = REPO_ROOT / "data" / "labels" / "pilot" / "manifest.csv"
DEFAULT_BASELINE_DIR = REPO_ROOT / "outputs" / "annotator" / "review_baseline"
DEFAULT_OUTPUT = DEFAULT_BASELINE_DIR / "early_review_comparison.json"
DEFAULT_PATCHES = ["p02", "p07"]
TARGET_AGREEMENT = 0.90
VALID_CLASSES = (0, 1, 2)
ALL_CLASSES = (0, 1, 2, 255)
CLASS_NAMES = {
    0: "other_background",
    1: "cotton",
    2: "corn",
    255: "ignore",
}


def resolve_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else REPO_ROOT / path


def safe_ratio(numerator: int, denominator: int) -> Any:
    if denominator == 0:
        return None
    return float(numerator) / float(denominator)


def to_percent(value: Any) -> Any:
    if value is None:
        return None
    return round(float(value) * 100.0, 2)


def load_mask(path: Path) -> np.ndarray:
    if not path.exists():
        raise FileNotFoundError("Mask not found: %s" % path)
    with Image.open(path) as image:
        arr = np.asarray(image.convert("L"), dtype=np.uint8)
    if arr.shape != (256, 256):
        raise ValueError("Unexpected mask shape for %s: %s" % (path, arr.shape))
    values = {int(v) for v in np.unique(arr)}
    if not values.issubset(set(ALL_CLASSES)):
        raise ValueError("Invalid mask values for %s: %s" % (path, sorted(values)))
    return arr


def compare_masks(initial: np.ndarray, review: np.ndarray) -> Dict[str, Any]:
    exact = initial == review
    valid = (initial != 255) & (review != 255)
    valid_pixels = int(valid.sum())
    valid_agreement = int((exact & valid).sum())
    exact_agreement = int(exact.sum())
    ignore_both = int(((initial == 255) & (review == 255)).sum())
    ignore_one_sided = int(((initial == 255) ^ (review == 255)).sum())

    confusion: Dict[str, Dict[str, int]] = {}
    for true_class in ALL_CLASSES:
        confusion[str(true_class)] = {}
        for pred_class in ALL_CLASSES:
            confusion[str(true_class)][str(pred_class)] = int(
                ((initial == true_class) & (review == pred_class)).sum()
            )

    per_class: Dict[str, Dict[str, Any]] = {}
    for cls in VALID_CLASSES:
        initial_cls = (initial == cls) & valid
        review_cls = (review == cls) & valid
        intersection = int((initial_cls & review_cls).sum())
        union = int((initial_cls | review_cls).sum())
        iou = safe_ratio(intersection, union)
        f1 = safe_ratio(2 * intersection, int(initial_cls.sum()) + int(review_cls.sum()))
        per_class[CLASS_NAMES[cls]] = {
            "initial_pixels": int((initial == cls).sum()),
            "review_pixels": int((review == cls).sum()),
            "valid_intersection": intersection,
            "valid_union": union,
            "iou_valid": round(iou, 4) if iou is not None else None,
            "iou_percent_valid": to_percent(iou),
            "f1_valid": round(f1, 4) if f1 is not None else None,
        }

    changes: List[Dict[str, Any]] = []
    for true_class in ALL_CLASSES:
        for pred_class in ALL_CLASSES:
            if true_class == pred_class:
                continue
            count = confusion[str(true_class)][str(pred_class)]
            if count:
                changes.append(
                    {
                        "initial": true_class,
                        "review": pred_class,
                        "pixels": count,
                    }
                )
    changes.sort(key=lambda item: item["pixels"], reverse=True)

    agreement_rate = safe_ratio(valid_agreement, valid_pixels)
    return {
        "total_pixels": int(initial.size),
        "valid_pixels_both_non_ignore": valid_pixels,
        "valid_pixels_percent": to_percent(safe_ratio(valid_pixels, initial.size)),
        "valid_agreement_pixels": valid_agreement,
        "valid_agreement_rate": round(agreement_rate, 4) if agreement_rate is not None else None,
        "valid_agreement_percent": to_percent(agreement_rate),
        "all_pixel_exact_agreement_pixels": exact_agreement,
        "all_pixel_exact_agreement_percent": to_percent(safe_ratio(exact_agreement, initial.size)),
        "ignore_both_pixels": ignore_both,
        "ignore_one_sided_pixels": ignore_one_sided,
        "ignore_one_sided_percent": to_percent(safe_ratio(ignore_one_sided, initial.size)),
        "per_class": per_class,
        "confusion_initial_to_review": confusion,
        "largest_changes": changes[:8],
        "target_valid_agreement": TARGET_AGREEMENT,
        "meets_90pct_valid_agreement": bool(agreement_rate is not None and agreement_rate >= TARGET_AGREEMENT),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare repeat annotations for M2-02 review")
    parser.add_argument("--labels-manifest", default=str(DEFAULT_LABEL_MANIFEST))
    parser.add_argument("--baseline-dir", default=str(DEFAULT_BASELINE_DIR))
    parser.add_argument("--patches", nargs="+", default=DEFAULT_PATCHES)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args()

    manifest_path = Path(args.labels_manifest)
    baseline_dir = Path(args.baseline_dir)
    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        rows = {row["patch_id"]: row for row in csv.DictReader(handle)}

    results: Dict[str, Any] = {}
    for patch in args.patches:
        if patch not in rows:
            raise SystemExit("Patch not found in manifest: %s" % patch)
        initial_path = baseline_dir / ("%s_mask_initial.png" % patch)
        review_path = resolve_path(rows[patch]["mask_file"])
        results[patch] = compare_masks(load_mask(initial_path), load_mask(review_path))
        results[patch]["initial_mask"] = str(initial_path)
        results[patch]["review_mask"] = str(review_path)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    for patch, result in results.items():
        print(
            "%s | valid_agreement=%s%% (%d/%d) | all_exact=%s%% | ignore_one_sided=%s%% | meets_90pct=%s"
            % (
                patch,
                result["valid_agreement_percent"],
                result["valid_agreement_pixels"],
                result["valid_pixels_both_non_ignore"],
                result["all_pixel_exact_agreement_percent"],
                result["ignore_one_sided_percent"],
                result["meets_90pct_valid_agreement"],
            )
        )
        for class_name, metrics in result["per_class"].items():
            print("  %s IoU=%s%%" % (class_name, metrics["iou_percent_valid"]))
    print("report:", output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())