#!/usr/bin/env python3
"""Train, validate and evaluate the M2-03 random-forest baseline (rf_v1)."""

import argparse
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import sklearn
from PIL import Image
from sklearn.ensemble import RandomForestClassifier

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rf_features import (
    CLASS_MAP_VERSION,
    CLASS_NAMES,
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    IGNORE_VALUE,
    VALID_CLASS_IDS,
    build_feature_schema,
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

DEFAULT_MODEL_ID = "rf_v1_20261218"
DEFAULT_OUTPUT_DIR = "models/rf/v1_20261218"
DEFAULT_EXPERIMENT_DIR = "experiments/20261218-rf-baseline"
DEFAULT_PREDICTIONS_DIR = "outputs/rf_baseline/predictions"
EXPECTED_SPLIT = {
    "train": ["p01", "p02", "p03", "p05", "p06", "p08"],
    "val": ["p07", "p15"],
    "test": ["p04", "p14"],
}

CANDIDATE_CONFIGS = [
    {
        "name": "rf100_unweighted_leaf1",
        "params": {"n_estimators": 100, "class_weight": None, "min_samples_leaf": 1},
    },
    {
        "name": "rf100_balanced_leaf1",
        "params": {"n_estimators": 100, "class_weight": "balanced", "min_samples_leaf": 1},
    },
    {
        "name": "rf100_balanced_leaf4",
        "params": {"n_estimators": 100, "class_weight": "balanced", "min_samples_leaf": 4},
    },
    {
        "name": "rf100_unweighted_leaf4",
        "params": {"n_estimators": 100, "class_weight": None, "min_samples_leaf": 4},
    },
]

GROUND_TRUTH_WARNING = (
    "All 10 labels are inferred_reference_only and are not ground truth. "
    "All metrics are pipeline-validation metrics only and must not be presented "
    "as real crop-classification accuracy or official agricultural statistics."
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def as_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def to_jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def validate_split(records: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    split_map: Dict[str, List[str]] = {"train": [], "val": [], "test": []}
    for record in records:
        split_map.setdefault(record["split"], []).append(record["patch_id"])
    for split in ("train", "val", "test"):
        if sorted(split_map.get(split, [])) != sorted(EXPECTED_SPLIT[split]):
            raise ValueError(
                "Locked %s split mismatch: expected %s, got %s"
                % (split, sorted(EXPECTED_SPLIT[split]), sorted(split_map.get(split, [])))
            )
    pixel_sizes = sorted({float(record["pixel_size_m"]) for record in records})
    if pixel_sizes != [10.0]:
        raise ValueError("Expected 10m pixel size for all pilot tiles, got %s" % pixel_sizes)
    return split_map


def load_split_dataset(
    records: List[Dict[str, Any]], split: str
) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, Any]]]:
    xs: List[np.ndarray] = []
    ys: List[np.ndarray] = []
    tile_stats: List[Dict[str, Any]] = []
    for record in records:
        if record["split"] != split:
            continue
        arrays = read_tile_npz(Path(record["feature_file"]))
        validate_class_map_version(arrays)
        mask = load_mask(Path(record["mask_file"]))
        stack, invalid = build_feature_stack(arrays)
        if stack.shape[:2] != mask.shape:
            raise ValueError("Feature/mask shape mismatch for %s" % record["patch_id"])
        valid = (~invalid) & (mask != IGNORE_VALUE)
        X_tile = stack[valid].reshape(-1, len(FEATURE_NAMES)).astype(np.float32)
        if not np.isfinite(X_tile).all():
            raise ValueError("Non-finite features in %s" % record["patch_id"])
        y_tile = mask[valid].astype(np.int64)
        unexpected = sorted(set(int(v) for v in np.unique(y_tile)) - set(VALID_CLASS_IDS))
        if unexpected:
            raise ValueError("Unexpected labels in %s: %s" % (record["patch_id"], unexpected))
        xs.append(X_tile)
        ys.append(y_tile)
        tile_stats.append(
            {
                "patch_id": record["patch_id"],
                "tile_id": record["tile_id"],
                "valid_pixels": int(valid.sum()),
                "ignored_pixels": int((mask == IGNORE_VALUE).sum()),
                "invalid_pixels": int(invalid.sum()),
                "class_counts": {str(cls): int((y_tile == cls).sum()) for cls in VALID_CLASS_IDS},
            }
        )
    if not xs:
        raise ValueError("No tiles found for split: %s" % split)
    return np.concatenate(xs, axis=0), np.concatenate(ys, axis=0), tile_stats


def tune_candidates(
    train_x: np.ndarray,
    train_y: np.ndarray,
    val_x: np.ndarray,
    val_y: np.ndarray,
    seed: int,
    n_jobs: int,
) -> Tuple[Any, int, List[Dict[str, Any]]]:
    results: List[Dict[str, Any]] = []
    best_model = None
    best_index = -1
    best_score = (-1.0, -1.0, -1)
    for index, candidate in enumerate(CANDIDATE_CONFIGS):
        params = dict(candidate["params"])
        params["random_state"] = seed
        params["n_jobs"] = n_jobs
        model = RandomForestClassifier(**params)
        start = time.perf_counter()
        model.fit(train_x, train_y)
        fit_seconds = time.perf_counter() - start
        val_pred = model.predict(val_x)
        val_metrics = compute_segmentation_metrics(val_y, val_pred)
        results.append(
            {
                "candidate_index": index,
                "name": candidate["name"],
                "params": params,
                "fit_seconds": round(fit_seconds, 2),
                "validation_metrics": val_metrics,
            }
        )
        score = (float(val_metrics["mIoU"]), float(val_metrics["macro_f1"]), -index)
        if score > best_score:
            best_score = score
            best_model = model
            best_index = index
    return best_model, best_index, results


def evaluate_tiles(
    model: Any,
    records: List[Dict[str, Any]],
    split: str,
    predictions_dir: Path,
) -> Dict[str, Any]:
    per_tile: Dict[str, Dict[str, Any]] = {}
    all_true: List[np.ndarray] = []
    all_pred: List[np.ndarray] = []
    pixel_sizes: List[float] = []
    predictions_dir.mkdir(parents=True, exist_ok=True)
    for record in records:
        if record["split"] != split:
            continue
        arrays = read_tile_npz(Path(record["feature_file"]))
        validate_class_map_version(arrays)
        mask = load_mask(Path(record["mask_file"]))
        stack, invalid = build_feature_stack(arrays)
        if stack.shape[:2] != mask.shape:
            raise ValueError("Feature/mask shape mismatch for %s" % record["patch_id"])
        pred_mask = predict_mask(model, arrays)
        valid = (~invalid) & (mask != IGNORE_VALUE)
        y_true = mask[valid].astype(np.int64)
        y_pred = pred_mask[valid].astype(np.int64)
        metrics = compute_segmentation_metrics(y_true, y_pred)
        area_errors = compute_area_errors(y_true, y_pred, pixel_size_m=record["pixel_size_m"])
        pred_path = predictions_dir / ("%s_pred_mask.png" % record["tile_id"])
        Image.fromarray(pred_mask, mode="L").save(str(pred_path), format="PNG")
        per_tile[record["patch_id"]] = {
            "tile_id": record["tile_id"],
            "split": split,
            "valid_pixels": int(valid.sum()),
            "ignored_pixels": int((mask == IGNORE_VALUE).sum()),
            "invalid_pixels": int(invalid.sum()),
            "prediction_mask": as_relative(pred_path),
            "metrics": metrics,
            "area_errors": area_errors,
        }
        all_true.append(y_true)
        all_pred.append(y_pred)
        pixel_sizes.append(float(record["pixel_size_m"]))
    if not all_true:
        raise ValueError("No tiles evaluated for split: %s" % split)
    if len(set(pixel_sizes)) != 1:
        raise ValueError("Mixed pixel sizes in split: %s" % pixel_sizes)
    pooled_true = np.concatenate(all_true)
    pooled_pred = np.concatenate(all_pred)
    pooled_metrics = compute_segmentation_metrics(pooled_true, pooled_pred)
    pooled_area = compute_area_errors(pooled_true, pooled_pred, pixel_size_m=pixel_sizes[0])
    return {
        "pooled_metrics": pooled_metrics,
        "pooled_area_errors": pooled_area,
        "per_tile": per_tile,
    }


def measure_inference_timing(
    model: Any,
    records: List[Dict[str, Any]],
    repeats: int = 5,
    tile_patch_id: str = "p04",
) -> Dict[str, Any]:
    record = next(
        (item for item in records if item["patch_id"] == tile_patch_id),
        None,
    )
    if record is None:
        raise ValueError("Timing tile not found: %s" % tile_patch_id)
    feature_path = Path(record["feature_file"])
    arrays = read_tile_npz(feature_path)
    full_x, _ = build_inference_feature_matrix(arrays)
    _ = model.predict(full_x)
    predict_times: List[float] = []
    for _ in range(repeats):
        start = time.perf_counter()
        _ = model.predict(full_x)
        predict_times.append(time.perf_counter() - start)

    _ = predict_mask(model, read_tile_npz(feature_path))
    end_to_end_times: List[float] = []
    for _ in range(repeats):
        start = time.perf_counter()
        arrays_loop = read_tile_npz(feature_path)
        _ = predict_mask(model, arrays_loop)
        end_to_end_times.append(time.perf_counter() - start)

    predict_p50 = float(np.percentile(predict_times, 50))
    predict_p95 = float(np.percentile(predict_times, 95))
    e2e_p50 = float(np.percentile(end_to_end_times, 50))
    e2e_p95 = float(np.percentile(end_to_end_times, 95))
    return {
        "tile_patch_id": tile_patch_id,
        "tile_id": record["tile_id"],
        "tile_pixels": int(arrays["B02"].shape[0] * arrays["B02"].shape[1]),
        "repeats": repeats,
        "model_predict_p50_sec": round(predict_p50, 4),
        "model_predict_p95_sec": round(predict_p95, 4),
        "end_to_end_p50_sec": round(e2e_p50, 4),
        "end_to_end_p95_sec": round(e2e_p95, 4),
        "step5_target_sec": 2.0,
        "meets_2s_target_p95": bool(e2e_p95 <= 2.0),
        "note": "end-to-end timing includes NPZ load, feature stack construction and model prediction; excludes PNG write.",
    }


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(to_jsonable(payload), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_config(
    model_id: str,
    seed: int,
    n_jobs: int,
    split_map: Dict[str, List[str]],
    created_at: str,
) -> Dict[str, Any]:
    return {
        "experiment_id": "20261218-rf-baseline",
        "owner": "@Yuting-ing",
        "created_at_utc": created_at,
        "model_id": model_id,
        "seed": seed,
        "n_jobs": n_jobs,
        "feature_schema": build_feature_schema(),
        "candidate_configs": [
            {"name": item["name"], "params": item["params"]} for item in CANDIDATE_CONFIGS
        ],
        "selection_metric": "validation_mIoU_then_macro_F1",
        "split": split_map,
        "tile_manifest": "data/samples/pilot/tile_manifest.csv",
        "label_manifest": "data/labels/pilot/manifest.csv",
        "label_quality": "inferred_reference_only",
        "ground_truth_warning": GROUND_TRUTH_WARNING,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Train M2-03 random-forest baseline")
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--experiment-dir", default=DEFAULT_EXPERIMENT_DIR)
    parser.add_argument("--predictions-dir", default=DEFAULT_PREDICTIONS_DIR)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-jobs", type=int, default=-1)
    args = parser.parse_args()

    created_at = utc_now_iso()
    records = load_tile_records()
    split_map = validate_split(records)
    output_dir = resolve_path(args.output_dir)
    experiment_dir = resolve_path(args.experiment_dir)
    predictions_dir = resolve_path(args.predictions_dir)

    print("Loading train/validation splits...")
    train_x, train_y, train_stats = load_split_dataset(records, "train")
    val_x, val_y, val_stats = load_split_dataset(records, "val")
    print("train pixels=%d val pixels=%d" % (train_x.shape[0], val_x.shape[0]))

    print("Tuning %d candidate configurations on validation set..." % len(CANDIDATE_CONFIGS))
    best_model, best_index, candidate_results = tune_candidates(
        train_x, train_y, val_x, val_y, args.seed, args.n_jobs
    )
    if best_model is None:
        raise RuntimeError("No candidate model trained")
    best_candidate = CANDIDATE_CONFIGS[best_index]
    best_result = candidate_results[best_index]
    print(
        "Selected candidate: %s | val mIoU=%.4f | val macro F1=%.4f"
        % (
            best_candidate["name"],
            best_result["validation_metrics"]["mIoU"],
            best_result["validation_metrics"]["macro_f1"],
        )
    )

    print("Evaluating selected model on validation and locked test split...")
    val_eval = evaluate_tiles(best_model, records, "val", predictions_dir)
    test_x, test_y, test_stats = load_split_dataset(records, "test")
    test_eval = evaluate_tiles(best_model, records, "test", predictions_dir)

    if abs(val_eval["pooled_metrics"]["mIoU"] - best_result["validation_metrics"]["mIoU"]) > 1e-9:
        raise RuntimeError("Validation mIoU mismatch between tuning and final evaluation")

    print("Measuring inference timing on test tile p04...")
    timing = measure_inference_timing(best_model, records, repeats=5, tile_patch_id="p04")

    feature_schema = build_feature_schema()
    split_class_counts = {
        "train": {str(cls): int((train_y == cls).sum()) for cls in VALID_CLASS_IDS},
        "val": {str(cls): int((val_y == cls).sum()) for cls in VALID_CLASS_IDS},
        "test": {str(cls): int((test_y == cls).sum()) for cls in VALID_CLASS_IDS},
    }
    dataset_summary = {
        "train_valid_pixels": int(train_x.shape[0]),
        "val_valid_pixels": int(val_x.shape[0]),
        "test_valid_pixels": int(test_x.shape[0]),
        "class_counts": split_class_counts,
        "tiles": {"train": train_stats, "val": val_stats, "test": test_stats},
    }

    model_dir = output_dir
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "model.joblib"
    joblib.dump(best_model, str(model_path), compress=3)
    write_json(model_dir / "feature_schema.json", feature_schema)

    environment = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "scikit_learn": sklearn.__version__,
        "numpy": np.__version__,
        "joblib": joblib.__version__,
    }
    limitations = [
        "All 10 masks are inferred_reference_only, not ground truth; metrics validate the pipeline only.",
        "p02 early repeat-annotation agreement was 84.23% (below 90%, accepted with waiver); p07 corn IoU was 74.84%.",
        "10 tiles come from one Sentinel-2 scene and one date (2026-07-11), EPSG:32645, 10m.",
        "p04/p14 are spatial holdouts in the same scene, not an independent cross-date or cross-region test set.",
        "Features are limited to 10m B02/B03/B04/B08 + NDVI; no red-edge/SWIR or multi-temporal features.",
        "Pixel-level random forest does not enforce field boundaries or spatial smoothing.",
    ]

    config_payload = build_config(args.model_id, args.seed, args.n_jobs, split_map, created_at)
    metrics_payload = {
        "model_id": args.model_id,
        "generated_at_utc": created_at,
        "label_quality": "inferred_reference_only",
        "ground_truth_warning": GROUND_TRUTH_WARNING,
        "selected_candidate": {
            "candidate_index": best_index,
            "name": best_candidate["name"],
            "params": best_result["params"],
        },
        "candidate_selection_metric": "validation_mIoU_then_macro_F1",
        "candidate_validation_results": candidate_results,
        "validation": val_eval,
        "test": test_eval,
        "inference_timing": timing,
        "dataset": dataset_summary,
    }
    model_meta = {
        "model_id": args.model_id,
        "algorithm": {
            "library": "scikit-learn",
            "class": "RandomForestClassifier",
            "version": sklearn.__version__,
        },
        "created_at_utc": created_at,
        "task": "M2-03 random-forest baseline",
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "feature_names": list(FEATURE_NAMES),
        "class_map_version": CLASS_MAP_VERSION,
        "classes": [
            {"id": 0, "name": CLASS_NAMES[0]},
            {"id": 1, "name": CLASS_NAMES[1]},
            {"id": 2, "name": CLASS_NAMES[2]},
        ],
        "ignore_value": IGNORE_VALUE,
        "label_quality": "inferred_reference_only",
        "ground_truth_warning": GROUND_TRUTH_WARNING,
        "selected_candidate": metrics_payload["selected_candidate"],
        "candidate_selection": {
            "metric": "validation_mIoU_then_macro_F1",
            "candidates": candidate_results,
        },
        "split": split_map,
        "scene": {
            "scene_id": records[0]["scene_id"],
            "acquire_date": records[0]["acquire_date"],
            "crs": records[0]["crs"],
            "pixel_size_m": float(records[0]["pixel_size_m"]),
        },
        "dataset": dataset_summary,
        "validation": val_eval,
        "test": test_eval,
        "inference_timing": timing,
        "environment": environment,
        "limitations": limitations,
        "artifacts": {
            "model": as_relative(model_path),
            "feature_schema": as_relative(model_dir / "feature_schema.json"),
            "model_meta": as_relative(model_dir / "model_meta.json"),
            "predictions_dir": as_relative(predictions_dir),
            "experiment_dir": as_relative(experiment_dir),
        },
    }
    write_json(model_dir / "model_meta.json", model_meta)
    write_json(experiment_dir / "config.json", config_payload)
    write_json(experiment_dir / "metrics.json", metrics_payload)

    test_metrics = test_eval["pooled_metrics"]
    print("=== FINAL SUMMARY ===")
    print("model_id:", args.model_id)
    print("selected_candidate:", best_candidate["name"])
    print(
        "validation: mIoU=%.4f | cotton F1=%.4f | corn F1=%.4f | other F1=%.4f | accuracy=%.4f"
        % (
            val_eval["pooled_metrics"]["mIoU"],
            val_eval["pooled_metrics"]["per_class"]["1"]["f1"],
            val_eval["pooled_metrics"]["per_class"]["2"]["f1"],
            val_eval["pooled_metrics"]["per_class"]["0"]["f1"],
            val_eval["pooled_metrics"]["pixel_accuracy"],
        )
    )
    print(
        "test: mIoU=%.4f | cotton F1=%.4f | corn F1=%.4f | other F1=%.4f | accuracy=%.4f"
        % (
            test_metrics["mIoU"],
            test_metrics["per_class"]["1"]["f1"],
            test_metrics["per_class"]["2"]["f1"],
            test_metrics["per_class"]["0"]["f1"],
            test_metrics["pixel_accuracy"],
        )
    )
    print(
        "inference: model p95=%.4fs | end-to-end p95=%.4fs | target<=2s=%s"
        % (
            timing["model_predict_p95_sec"],
            timing["end_to_end_p95_sec"],
            timing["meets_2s_target_p95"],
        )
    )
    print("model artifacts:", model_dir)
    print("experiment records:", experiment_dir)
    print("label quality warning:", GROUND_TRUTH_WARNING)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())