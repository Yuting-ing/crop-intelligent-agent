#!/usr/bin/env python3
"""Run rf_v1 inference on one canonical Sentinel-2 tile NPZ."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rf_features import (
    CLASS_MAP_VERSION,
    CLASS_NAMES,
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    IGNORE_VALUE,
    VALID_CLASS_IDS,
    predict_mask,
    read_tile_npz,
    resolve_path,
    validate_class_map_version,
)

DEFAULT_MODEL_DIR = REPO_ROOT / "models" / "rf" / "v1_20261218"


def load_model_bundle(model_dir: Path) -> Dict[str, Any]:
    model_dir = Path(model_dir)
    model_path = model_dir / "model.joblib"
    schema_path = model_dir / "feature_schema.json"
    meta_path = model_dir / "model_meta.json"
    for path in (model_path, schema_path, meta_path):
        if not path.exists():
            raise FileNotFoundError("Model artifact not found: %s" % path)
    model = joblib.load(str(model_path))
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if schema.get("schema_version") != FEATURE_SCHEMA_VERSION:
        raise ValueError("Unsupported feature schema: %s" % schema.get("schema_version"))
    if schema.get("feature_names") != FEATURE_NAMES:
        raise ValueError("Feature order mismatch: %s" % schema.get("feature_names"))
    classes = [int(v) for v in getattr(model, "classes_", [])]
    if classes != list(VALID_CLASS_IDS):
        raise ValueError("Unexpected model classes: %s" % classes)
    return {"model": model, "feature_schema": schema, "model_meta": meta, "model_dir": model_dir}


def summarize_mask(mask: np.ndarray, pixel_size_m: float) -> Dict[str, Any]:
    counts = {str(v): int((mask == v).sum()) for v in (0, 1, 2, 255)}
    pixel_area_m2 = float(pixel_size_m) ** 2
    areas_km2 = {
        str(v): round(counts[str(v)] * pixel_area_m2 / 1000000.0, 6)
        for v in (0, 1, 2)
    }
    valid_pixels = counts["0"] + counts["1"] + counts["2"]
    return {
        "height": int(mask.shape[0]),
        "width": int(mask.shape[1]),
        "pixel_counts": counts,
        "valid_pixels": valid_pixels,
        "ignored_pixels": counts["255"],
        "pixel_size_m": float(pixel_size_m),
        "pixel_area_m2": pixel_area_m2,
        "valid_area_km2": round(valid_pixels * pixel_area_m2 / 1000000.0, 6),
        "class_areas_km2_among_valid": areas_km2,
    }


def run_inference(bundle: Dict[str, Any], input_npz: Path) -> Dict[str, Any]:
    arrays = read_tile_npz(input_npz)
    validate_class_map_version(arrays)
    mask = predict_mask(bundle["model"], arrays)
    pixel_size_m = float(arrays.get("pixel_size_m", 10.0))
    summary = summarize_mask(mask, pixel_size_m)
    summary.update(
        {
            "model_id": bundle["model_meta"].get("model_id") or bundle["feature_schema"].get("model_id"),
            "input_npz": str(input_npz),
            "class_map_version": CLASS_MAP_VERSION,
            "classes": [
                {"id": 0, "name": CLASS_NAMES[0]},
                {"id": 1, "name": CLASS_NAMES[1]},
                {"id": 2, "name": CLASS_NAMES[2]},
                {"id": 255, "name": CLASS_NAMES[255]},
            ],
            "label_quality": "inferred_reference_only",
            "note": "Predicted areas are for MVP pipeline demonstration only, not official agricultural statistics.",
        }
    )
    return {"mask": mask, "summary": summary}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run rf_v1 inference on one tile NPZ")
    parser.add_argument("--model-dir", default=str(DEFAULT_MODEL_DIR))
    parser.add_argument("--input-npz", required=True)
    parser.add_argument("--output-mask", required=True)
    parser.add_argument("--summary-json", default="")
    args = parser.parse_args()

    model_dir = resolve_path(args.model_dir)
    input_npz = resolve_path(args.input_npz)
    output_mask = resolve_path(args.output_mask)
    bundle = load_model_bundle(model_dir)
    result = run_inference(bundle, input_npz)
    output_mask.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(result["mask"], mode="L").save(str(output_mask), format="PNG")
    summary = result["summary"]
    summary["output_mask"] = str(output_mask)
    if args.summary_json:
        summary_path = resolve_path(args.summary_json)
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        "model=%s | input=%s | output=%s | valid=%d | cotton=%d | corn=%d | other=%d | ignore=%d"
        % (
            summary.get("model_id"),
            input_npz.name,
            output_mask,
            summary["valid_pixels"],
            summary["pixel_counts"]["1"],
            summary["pixel_counts"]["2"],
            summary["pixel_counts"]["0"],
            summary["pixel_counts"]["255"],
        )
    )
    print("note:", summary["note"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())