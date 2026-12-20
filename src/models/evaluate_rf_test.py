#!/usr/bin/env python3
"""M2-05: reproduce fixed-test evaluation for the saved rf_v1 baseline."""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "src" / "area"))
from predict_rf import load_model_bundle
from rf_features import (
    FEATURE_NAMES,
    IGNORE_VALUE,
    build_feature_stack,
    build_inference_feature_matrix,
    load_mask,
    load_tile_records,
    predict_mask,
    read_tile_npz,
    resolve_path,
    validate_class_map_version,
)
from rf_metrics import compute_area_errors, compute_segmentation_metrics
from area_calculator import (
    calculate_area_from_mask,
    write_area_csv,
    write_area_json,
)

LOCKED_TEST_PATCHES = ("p04", "p14")
DEFAULT_MODEL_DIR = REPO_ROOT / "models" / "rf" / "v1_20261218"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "outputs" / "rf_baseline" / "fixed_test_eval"
DEFAULT_SUMMARY_JSON = REPO_ROOT / "experiments" / "20261218-rf-baseline" / "test_evaluation.json"
TARGET_2S = 2.0
CAVEAT = (
    "All labels are inferred_reference_only, not ground truth. "
    "These metrics are pipeline-validation results only, not real crop-classification accuracy "
    "or official agricultural statistics."
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def as_relative(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(Path(path).resolve())


def to_jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def get_locked_test_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    test_records = [record for record in records if record["split"] == "test"]
    patches = sorted(record["patch_id"] for record in test_records)
    if patches != sorted(LOCKED_TEST_PATCHES):
        raise ValueError(
            "Locked test split changed: expected %s, got %s"
            % (sorted(LOCKED_TEST_PATCHES), patches)
        )
    return test_records


def area_counts_from_result(result: Dict[str, Any]) -> Dict[str, int]:
    counts = {str(item["class_id"]): int(item["pixels"]) for item in result["classes"]}
    counts["255"] = int(result["ignore_pixels"])
    return counts


def compare_full_mask_area_counts(
    reference_counts: Dict[str, int],
    predicted_counts: Dict[str, int],
    pixel_size_m: float,
) -> Dict[str, Any]:
    pixel_area_m2 = float(pixel_size_m) ** 2
    classes = []
    reference_valid_pixels = 0
    predicted_valid_pixels = 0
    for class_id in (0, 1, 2):
        key = str(class_id)
        ref_pixels = int(reference_counts[key])
        pred_pixels = int(predicted_counts[key])
        reference_valid_pixels += ref_pixels
        predicted_valid_pixels += pred_pixels
        ref_area = ref_pixels * pixel_area_m2 / 1000000.0
        pred_area = pred_pixels * pixel_area_m2 / 1000000.0
        abs_error = abs(pred_area - ref_area)
        relative_error = abs_error / ref_area * 100.0 if ref_area > 0 else None
        classes.append(
            {
                "class_id": class_id,
                "reference_pixels": ref_pixels,
                "predicted_pixels": pred_pixels,
                "reference_area_km2": round(ref_area, 6),
                "predicted_area_km2": round(pred_area, 6),
                "absolute_error_km2": round(abs_error, 6),
                "relative_error_percent": round(relative_error, 2) if relative_error is not None else None,
            }
        )
    ref_valid_area = reference_valid_pixels * pixel_area_m2 / 1000000.0
    pred_valid_area = predicted_valid_pixels * pixel_area_m2 / 1000000.0
    valid_abs_error = abs(pred_valid_area - ref_valid_area)
    valid_rel_error = valid_abs_error / ref_valid_area * 100.0 if ref_valid_area > 0 else None
    return {
        "definition": "full_mask_comparison_using_m2_04_area_calculator",
        "pixel_size_m": float(pixel_size_m),
        "reference_valid_pixels": reference_valid_pixels,
        "predicted_valid_pixels": predicted_valid_pixels,
        "reference_valid_area_km2": round(ref_valid_area, 6),
        "predicted_valid_area_km2": round(pred_valid_area, 6),
        "valid_area_absolute_error_km2": round(valid_abs_error, 6),
        "valid_area_relative_error_percent": round(valid_rel_error, 2) if valid_rel_error is not None else None,
        "reference_ignore_pixels": int(reference_counts.get("255", 0)),
        "predicted_ignore_pixels": int(predicted_counts.get("255", 0)),
        "classes": classes,
        "note": "Reference ignores 255 pixels, while rf_v1 predicts classes on nearly all valid pixels; this comparison reflects the end-user mask-area difference.",
    }


def measure_tile_inference_timing(
    model: Any,
    feature_path: Path,
    repeats: int,
) -> Dict[str, Any]:
    arrays = read_tile_npz(feature_path)
    full_x, _ = build_inference_feature_matrix(arrays)
    _ = model.predict(full_x)
    predict_times = []
    for _ in range(repeats):
        start = time.perf_counter()
        _ = model.predict(full_x)
        predict_times.append(time.perf_counter() - start)

    _ = predict_mask(model, read_tile_npz(feature_path))
    e2e_times = []
    for _ in range(repeats):
        start = time.perf_counter()
        arrays_loop = read_tile_npz(feature_path)
        _ = predict_mask(model, arrays_loop)
        e2e_times.append(time.perf_counter() - start)
    return {
        "repeats": repeats,
        "tile_pixels": int(arrays["B02"].shape[0] * arrays["B02"].shape[1]),
        "model_predict_p50_sec": round(float(np.percentile(predict_times, 50)), 4),
        "model_predict_p95_sec": round(float(np.percentile(predict_times, 95)), 4),
        "end_to_end_p50_sec": round(float(np.percentile(e2e_times, 50)), 4),
        "end_to_end_p95_sec": round(float(np.percentile(e2e_times, 95)), 4),
        "note": "end-to-end timing includes NPZ load, feature stack construction and model prediction; excludes PNG write.",
    }


def write_json(path: Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(to_jsonable(payload), handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Reproduce M2-05 fixed-test evaluation for rf_v1")
    parser.add_argument("--model-dir", default=str(DEFAULT_MODEL_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--summary-json", default=str(DEFAULT_SUMMARY_JSON))
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 5:
        raise SystemExit("--repeats must be at least 5")

    model_dir = resolve_path(args.model_dir)
    output_dir = resolve_path(args.output_dir)
    summary_path = resolve_path(args.summary_json)
    bundle = load_model_bundle(model_dir)
    model = bundle["model"]
    meta = bundle["model_meta"]
    records = load_tile_records()
    test_records = get_locked_test_records(records)
    recorded_test_patches = sorted(meta.get("split", {}).get("test", []))
    if recorded_test_patches != sorted(LOCKED_TEST_PATCHES):
        raise ValueError("Model metadata test split does not match locked test set")

    predictions_dir = output_dir / "predictions"
    area_dir = output_dir / "area"
    predictions_dir.mkdir(parents=True, exist_ok=True)
    area_dir.mkdir(parents=True, exist_ok=True)

    per_tile: Dict[str, Any] = {}
    all_true: List[np.ndarray] = []
    all_pred: List[np.ndarray] = []
    reference_full_counts = {"0": 0, "1": 0, "2": 0, "255": 0}
    predicted_full_counts = {"0": 0, "1": 0, "2": 0, "255": 0}
    timings: Dict[str, Any] = {}

    for record in test_records:
        patch = record["patch_id"]
        feature_path = Path(record["feature_file"])
        arrays = read_tile_npz(feature_path)
        validate_class_map_version(arrays)
        mask = load_mask(Path(record["mask_file"]))
        stack, invalid = build_feature_stack(arrays)
        if stack.shape[:2] != mask.shape:
            raise ValueError("Feature/mask shape mismatch for %s" % patch)
        pred_mask = predict_mask(model, arrays)
        valid = (~invalid) & (mask != IGNORE_VALUE)
        y_true = mask[valid].astype(np.int64)
        y_pred = pred_mask[valid].astype(np.int64)
        metrics = compute_segmentation_metrics(y_true, y_pred)
        common_valid_area = compute_area_errors(y_true, y_pred, pixel_size_m=record["pixel_size_m"])

        reference_area = calculate_area_from_mask(
            mask,
            pixel_size_m=record["pixel_size_m"],
            task_id="m2_05_reference_%s" % patch,
            expected_width=int(mask.shape[1]),
            expected_height=int(mask.shape[0]),
        )
        predicted_area = calculate_area_from_mask(
            pred_mask,
            pixel_size_m=record["pixel_size_m"],
            task_id="m2_05_rf_v1_%s" % patch,
            expected_width=int(pred_mask.shape[1]),
            expected_height=int(pred_mask.shape[0]),
        )
        ref_counts = area_counts_from_result(reference_area)
        pred_counts = area_counts_from_result(predicted_area)
        for key in reference_full_counts:
            reference_full_counts[key] += int(ref_counts[key])
            predicted_full_counts[key] += int(pred_counts[key])
        full_mask_area_comparison = compare_full_mask_area_counts(
            ref_counts, pred_counts, record["pixel_size_m"]
        )

        pred_mask_path = predictions_dir / ("%s_pred_mask.png" % record["tile_id"])
        Image.fromarray(pred_mask, mode="L").save(str(pred_mask_path), format="PNG")
        tile_area_dir = area_dir / patch
        write_area_json(predicted_area, tile_area_dir / "area_result.json")
        write_area_csv(predicted_area, tile_area_dir / "area_table.csv")

        timing = measure_tile_inference_timing(model, feature_path, args.repeats)
        timings[patch] = timing
        per_tile[patch] = {
            "tile_id": record["tile_id"],
            "split": "test",
            "valid_pixels": int(valid.sum()),
            "ignored_pixels": int((mask == IGNORE_VALUE).sum()),
            "invalid_pixels": int(invalid.sum()),
            "metrics": metrics,
            "common_valid_area_errors": common_valid_area,
            "full_mask_area_comparison": full_mask_area_comparison,
            "reference_area_result": reference_area,
            "predicted_area_result": predicted_area,
            "inference_timing": timing,
            "prediction_mask": as_relative(pred_mask_path),
            "predicted_area_json": as_relative(tile_area_dir / "area_result.json"),
            "predicted_area_csv": as_relative(tile_area_dir / "area_table.csv"),
        }
        all_true.append(y_true)
        all_pred.append(y_pred)

    pooled_true = np.concatenate(all_true)
    pooled_pred = np.concatenate(all_pred)
    pooled_metrics = compute_segmentation_metrics(pooled_true, pooled_pred)
    pooled_common_valid_area = compute_area_errors(pooled_true, pooled_pred, pixel_size_m=10.0)
    pooled_full_area_comparison = compare_full_mask_area_counts(
        reference_full_counts, predicted_full_counts, pixel_size_m=10.0
    )

    recorded_miou = meta.get("test", {}).get("pooled_metrics", {}).get("mIoU")
    matches_recorded = bool(
        recorded_miou is not None and abs(float(recorded_miou) - float(pooled_metrics["mIoU"])) <= 1e-9
    )
    if recorded_miou is not None and not matches_recorded:
        raise RuntimeError(
            "Re-evaluation mIoU %.6f does not match M2-03 recorded %.6f"
            % (pooled_metrics["mIoU"], float(recorded_miou))
        )

    max_end_to_end_p95 = max(item["end_to_end_p95_sec"] for item in timings.values())
    summary = {
        "model_id": meta.get("model_id"),
        "evaluated_at_utc": utc_now_iso(),
        "task": "M2-05 fixed-test evaluation",
        "label_quality": "inferred_reference_only",
        "caveat": CAVEAT,
        "evaluation_protocol": {
            "split": "locked_test",
            "test_patches": list(LOCKED_TEST_PATCHES),
            "model_locked_before_test": True,
            "test_set_unchanged_from_m2_02": True,
            "pixel_rule": "Exclude 255 ignore pixels and nodata/invalid pixels for metrics; area tool also reports full-mask areas.",
        },
        "pooled_metrics": pooled_metrics,
        "per_tile": per_tile,
        "pooled_area_comparison": {
            "common_valid_area_errors": pooled_common_valid_area,
            "full_mask_area_comparison": pooled_full_area_comparison,
        },
        "inference_timing": {
            "repeats_per_tile": args.repeats,
            "per_tile": timings,
            "max_end_to_end_p95_sec": max_end_to_end_p95,
            "step5_target_sec": TARGET_2S,
            "meets_2s_target": bool(max_end_to_end_p95 <= TARGET_2S),
        },
        "reproducibility_check": {
            "m2_03_recorded_test_miou": recorded_miou,
            "matches_m2_03_recorded_metrics": matches_recorded,
        },
        "artifacts": {
            "output_dir": as_relative(output_dir),
            "predictions_dir": as_relative(predictions_dir),
            "area_dir": as_relative(area_dir),
            "summary_json": as_relative(summary_path),
        },
    }
    write_json(summary_path, summary)

    print("M2-05 fixed-test evaluation complete")
    print("model_id:", summary["model_id"], "| matches M2-03:", matches_recorded)
    print(
        "pooled test: mIoU=%.4f | cotton F1=%.4f | corn F1=%.4f | other F1=%.4f | accuracy=%.4f"
        % (
            pooled_metrics["mIoU"],
            pooled_metrics["per_class"]["1"]["f1"],
            pooled_metrics["per_class"]["2"]["f1"],
            pooled_metrics["per_class"]["0"]["f1"],
            pooled_metrics["pixel_accuracy"],
        )
    )
    for patch, item in per_tile.items():
        m = item["metrics"]
        print(
            "%s: mIoU=%.4f | cotton F1=%.4f | corn F1=%.4f | accuracy=%.4f"
            % (patch, m["mIoU"], m["per_class"]["1"]["f1"], m["per_class"]["2"]["f1"], m["pixel_accuracy"])
        )
    print(
        "inference: max end-to-end p95=%.4fs | target<=2s=%s"
        % (max_end_to_end_p95, summary["inference_timing"]["meets_2s_target"])
    )
    print("summary:", summary_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())