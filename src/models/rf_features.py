#!/usr/bin/env python3
"""Shared feature schema and data loading helpers for the rf_v1 baseline."""

import csv
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TILE_MANIFEST = REPO_ROOT / "data" / "samples" / "pilot" / "tile_manifest.csv"
DEFAULT_LABEL_MANIFEST = REPO_ROOT / "data" / "labels" / "pilot" / "manifest.csv"

FEATURE_SCHEMA_VERSION = "rf_features_v1"
FEATURE_NAMES = ["B02", "B03", "B04", "B08", "NDVI"]
CLASS_MAP_VERSION = "v1"
IGNORE_VALUE = 255
VALID_CLASS_IDS = (0, 1, 2)
ALL_MASK_VALUES = (0, 1, 2, 255)
CLASS_NAMES = {
    0: "其他/背景",
    1: "棉花",
    2: "玉米",
    255: "忽略/不确定",
}
EXPECTED_TILE_SIZE = (256, 256)


def resolve_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else REPO_ROOT / path


def read_tile_npz(path: Path) -> Dict[str, Any]:
    """Read a canonical tile NPZ into a plain dictionary."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError("Tile NPZ not found: %s" % path)
    arrays: Dict[str, Any] = {}
    with np.load(str(path), allow_pickle=False) as data:
        for key in data.files:
            value = data[key]
            if value.ndim == 0:
                arrays[key] = value.item()
            else:
                arrays[key] = np.array(value)
    return arrays


def validate_class_map_version(arrays: Dict[str, Any]) -> None:
    if "class_map_version" in arrays:
        version = str(arrays["class_map_version"])
        if version != CLASS_MAP_VERSION:
            raise ValueError("Unexpected class_map_version: %s" % version)


def compute_ndvi(b04: np.ndarray, b08: np.ndarray) -> np.ndarray:
    b04_f = b04.astype(np.float64)
    b08_f = b08.astype(np.float64)
    denominator = b08_f + b04_f
    ndvi = np.full(b04.shape, np.nan, dtype=np.float32)
    valid = denominator > 0
    ndvi[valid] = ((b08_f[valid] - b04_f[valid]) / denominator[valid]).astype(np.float32)
    return ndvi


def build_feature_stack(arrays: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    """Return (H, W, 5) float32 features and an invalid-pixel mask."""
    required_bands = ["B02", "B03", "B04", "B08"]
    for name in required_bands:
        if name not in arrays:
            raise KeyError("Missing feature band in NPZ: %s" % name)
        if np.asarray(arrays[name]).ndim != 2:
            raise ValueError("Band %s must be 2D" % name)

    shape = np.asarray(arrays["B02"]).shape
    for name in required_bands:
        if np.asarray(arrays[name]).shape != shape:
            raise ValueError("Band %s shape %s does not match %s" % (name, np.asarray(arrays[name]).shape, shape))

    bands = [np.asarray(arrays[name], dtype=np.float32) for name in required_bands]
    if "NDVI" in arrays:
        ndvi = np.asarray(arrays["NDVI"], dtype=np.float32)
        if ndvi.shape != shape:
            raise ValueError("NDVI shape %s does not match %s" % (ndvi.shape, shape))
    else:
        ndvi = compute_ndvi(bands[2], bands[3])

    invalid = np.zeros(shape, dtype=bool)
    if "nodata_mask" in arrays:
        nodata = np.asarray(arrays["nodata_mask"], dtype=bool)
        if nodata.shape != shape:
            raise ValueError("nodata_mask shape %s does not match %s" % (nodata.shape, shape))
        invalid |= nodata
    invalid |= ~np.isfinite(ndvi)
    for band in bands:
        invalid |= band <= 0

    stack = np.stack([bands[0], bands[1], bands[2], bands[3], ndvi], axis=-1).astype(np.float32)
    return stack, invalid


def build_feature_matrix(
    arrays: Dict[str, Any],
    valid_mask: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return valid-pixel feature matrix (N, 5) and the final valid mask."""
    stack, invalid = build_feature_stack(arrays)
    if valid_mask is None:
        valid = ~invalid
    else:
        valid = np.asarray(valid_mask, dtype=bool)
        if valid.shape != invalid.shape:
            raise ValueError("valid_mask shape does not match tile shape")
        valid = valid & ~invalid
    X = stack[valid].reshape(-1, len(FEATURE_NAMES)).astype(np.float32)
    if not np.isfinite(X).all():
        raise ValueError("Non-finite feature values found in valid pixels")
    return X, valid


def build_inference_feature_matrix(arrays: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    """Return a safe full-tile matrix for inference and the invalid-pixel mask."""
    stack, invalid = build_feature_stack(arrays)
    X = stack.reshape(-1, len(FEATURE_NAMES)).astype(np.float32)
    valid_flat = ~invalid.reshape(-1)
    if not np.isfinite(X[valid_flat]).all():
        raise ValueError("Non-finite feature values found in valid pixels")
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    return X, invalid


def predict_mask(model: Any, arrays: Dict[str, Any]) -> np.ndarray:
    """Run full-tile inference; invalid pixels are written as 255."""
    X, invalid = build_inference_feature_matrix(arrays)
    pred = np.asarray(model.predict(X), dtype=np.uint8).reshape(invalid.shape)
    pred[invalid] = IGNORE_VALUE
    return pred


def load_mask(path: Path) -> np.ndarray:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError("Mask not found: %s" % path)
    with Image.open(path) as image:
        array = np.asarray(image.convert("L"), dtype=np.uint8)
    if array.shape != EXPECTED_TILE_SIZE:
        raise ValueError("Unexpected mask shape for %s: %s" % (path, array.shape))
    values = {int(v) for v in np.unique(array)}
    if not values.issubset(set(ALL_MASK_VALUES)):
        raise ValueError("Invalid mask values for %s: %s" % (path, sorted(values)))
    return array


def load_tile_records(
    tile_manifest_path: Optional[Path] = None,
    label_manifest_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    tile_manifest = Path(tile_manifest_path or DEFAULT_TILE_MANIFEST)
    label_manifest = Path(label_manifest_path or DEFAULT_LABEL_MANIFEST)
    with tile_manifest.open("r", encoding="utf-8", newline="") as handle:
        tile_rows = list(csv.DictReader(handle))
    with label_manifest.open("r", encoding="utf-8", newline="") as handle:
        label_rows = list(csv.DictReader(handle))
    label_by_patch = {row["patch_id"]: row for row in label_rows}
    records: List[Dict[str, Any]] = []
    for tile in tile_rows:
        patch = tile["patch_id"]
        if patch not in label_by_patch:
            raise ValueError("Label manifest missing patch: %s" % patch)
        label = label_by_patch[patch]
        if tile["split"] != label["split"]:
            raise ValueError("Split mismatch for %s: %s vs %s" % (patch, tile["split"], label["split"]))
        records.append(
            {
                "tile_id": tile["tile_id"],
                "patch_id": patch,
                "split": tile["split"],
                "feature_file": str(resolve_path(tile["feature_file"])),
                "mask_file": str(resolve_path(label["mask_file"])),
                "rgb_preview": str(resolve_path(tile["rgb_preview"])),
                "ndvi_preview": str(resolve_path(tile["ndvi_preview"])),
                "scene_id": tile["source_image_id"],
                "acquire_date": tile["acquire_date"],
                "crs": tile["crs"],
                "pixel_size_m": float(tile["pixel_size_m"]),
                "quality_flag": label.get("quality_flag", ""),
                "review_status": label.get("review_status", ""),
            }
        )
    return records


def build_feature_schema() -> Dict[str, Any]:
    return {
        "schema_version": FEATURE_SCHEMA_VERSION,
        "feature_names": list(FEATURE_NAMES),
        "feature_count": len(FEATURE_NAMES),
        "feature_dtype": "float32",
        "normalization": "none",
        "defined_features": {
            "B02": "Sentinel-2 L2A blue band (10m), raw DN",
            "B03": "Sentinel-2 L2A green band (10m), raw DN",
            "B04": "Sentinel-2 L2A red band (10m), raw DN",
            "B08": "Sentinel-2 L2A near-infrared band (10m), raw DN",
            "NDVI": "(B08 - B04) / (B08 + B04)",
        },
        "class_map_version": CLASS_MAP_VERSION,
        "classes": [
            {"id": 0, "name": CLASS_NAMES[0]},
            {"id": 1, "name": CLASS_NAMES[1]},
            {"id": 2, "name": CLASS_NAMES[2]},
        ],
        "ignore_value": IGNORE_VALUE,
        "invalid_pixel_policy": "Excluded from training/evaluation; inference outputs 255",
        "label_quality": "inferred_reference_only_not_ground_truth",
        "training_tile_size": list(EXPECTED_TILE_SIZE),
        "crs": "EPSG:32645",
        "pixel_size_m": 10.0,
    }