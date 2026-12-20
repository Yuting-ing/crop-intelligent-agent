#!/usr/bin/env python3
"""M2-04: compute crop-area JSON/CSV from an 8-bit classification mask."""

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
from PIL import Image

DEFAULT_CLASS_MAP_VERSION = "v1"
DEFAULT_IGNORE_CLASS_ID = 255
ALLOWED_MASK_VALUES = (0, 1, 2, 255)
AREA_KM2_DECIMALS = 6
RATIO_PERCENT_DECIMALS = 4
AREA_CSV_FIELDNAMES = [
    "class_id",
    "class_name",
    "pixel_count",
    "area_km2",
    "ratio_percent",
]

V1_CLASSES = [
    {"id": 0, "name": "其他/背景"},
    {"id": 1, "name": "棉花"},
    {"id": 2, "name": "玉米"},
]

# 1 km2 = 100 ha = 1,500 mu (1 ha = 15 mu).
UNIT_TO_KM2 = {
    "km2": 1.0,
    "ha": 0.01,
    "mu": 1.0 / 1500.0,
}
UNIT_ALIASES = {
    "km2": "km2",
    "km²": "km2",
    "ha": "ha",
    "hectare": "ha",
    "hectares": "ha",
    "mu": "mu",
    "亩": "mu",
}


class AreaCalculationError(ValueError):
    """Typed error that maps cleanly to future API error codes."""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__("%s: %s" % (code, message))


def normalize_area_unit(unit: str) -> str:
    key = str(unit).strip().lower()
    if key not in UNIT_ALIASES:
        raise ValueError("Unsupported area unit: %s" % unit)
    return UNIT_ALIASES[key]


def convert_area(value: float, from_unit: str = "km2", to_unit: str = "km2") -> float:
    """Convert an area between km2, ha and mu using exact definition factors."""
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Area value must be finite")
    source = normalize_area_unit(from_unit)
    target = normalize_area_unit(to_unit)
    return number * UNIT_TO_KM2[source] / UNIT_TO_KM2[target]


def km2_to_hectares(value_km2: float) -> float:
    return convert_area(value_km2, "km2", "ha")


def km2_to_mu(value_km2: float) -> float:
    return convert_area(value_km2, "km2", "mu")


def _normalize_v1_classes(classes: Optional[Sequence[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    if classes is None:
        return [dict(item) for item in V1_CLASSES]
    if not isinstance(classes, (list, tuple)):
        raise AreaCalculationError("CLASS_MAP_INVALID", "classes must be a list")
    normalized: List[Dict[str, Any]] = []
    for item in classes:
        if not isinstance(item, dict) or "id" not in item or "name" not in item:
            raise AreaCalculationError("CLASS_MAP_INVALID", "each class must contain id and name")
        try:
            class_id = int(item["id"])
        except (TypeError, ValueError):
            raise AreaCalculationError("CLASS_MAP_INVALID", "class id must be an integer")
        normalized.append({"id": class_id, "name": str(item["name"])})
    if normalized != V1_CLASSES:
        raise AreaCalculationError(
            "CLASS_MAP_INVALID",
            "class definitions must match frozen v1: 0=其他/背景, 1=棉花, 2=玉米",
        )
    return normalized


def validate_mask_array(
    mask: np.ndarray,
    expected_width: Optional[int] = None,
    expected_height: Optional[int] = None,
) -> np.ndarray:
    array = np.asarray(mask)
    if array.ndim != 2:
        raise AreaCalculationError("MASK_INVALID", "mask must be a 2D array")
    if array.size == 0:
        raise AreaCalculationError("MASK_INVALID", "mask must not be empty")
    if not np.issubdtype(array.dtype, np.integer):
        raise AreaCalculationError("MASK_INVALID", "mask must contain integer pixel values")
    if expected_width is not None:
        if not isinstance(expected_width, int) or expected_width <= 0:
            raise AreaCalculationError("MASK_INVALID", "expected_width must be a positive integer")
        if array.shape[1] != expected_width:
            raise AreaCalculationError(
                "MASK_INVALID",
                "mask width %d does not match expected %d" % (array.shape[1], expected_width),
            )
    if expected_height is not None:
        if not isinstance(expected_height, int) or expected_height <= 0:
            raise AreaCalculationError("MASK_INVALID", "expected_height must be a positive integer")
        if array.shape[0] != expected_height:
            raise AreaCalculationError(
                "MASK_INVALID",
                "mask height %d does not match expected %d" % (array.shape[0], expected_height),
            )
    values = sorted(int(v) for v in np.unique(array))
    invalid = [v for v in values if v not in ALLOWED_MASK_VALUES]
    if invalid:
        raise AreaCalculationError("MASK_INVALID", "mask contains invalid pixel values: %s" % invalid)
    return array.astype(np.uint8, copy=False)


def calculate_area_from_mask(
    mask: np.ndarray,
    pixel_size_m: float,
    task_id: Optional[str] = "standalone",
    class_map_version: str = DEFAULT_CLASS_MAP_VERSION,
    classes: Optional[Sequence[Dict[str, Any]]] = None,
    ignore_class_id: int = DEFAULT_IGNORE_CLASS_ID,
    expected_width: Optional[int] = None,
    expected_height: Optional[int] = None,
) -> Dict[str, Any]:
    """Calculate exact area tables from a validated mask.

    Formula: pixel_area_m2 = pixel_size_m ** 2; area_km2 = pixel_count * pixel_area_m2 / 1e6.
    Pixels with value 255 are excluded from valid pixels and class ratios.
    """
    if isinstance(pixel_size_m, bool):
        raise AreaCalculationError("PIXEL_SIZE_INVALID", "pixel_size_m must be a positive number")
    try:
        pixel_size = float(pixel_size_m)
    except (TypeError, ValueError):
        raise AreaCalculationError("PIXEL_SIZE_INVALID", "pixel_size_m must be a positive number")
    if not math.isfinite(pixel_size) or pixel_size <= 0:
        raise AreaCalculationError("PIXEL_SIZE_INVALID", "pixel_size_m must be > 0 and finite")
    if str(class_map_version) != DEFAULT_CLASS_MAP_VERSION:
        raise AreaCalculationError(
            "CLASS_MAP_INVALID",
            "class_map_version must be %s, got %s" % (DEFAULT_CLASS_MAP_VERSION, class_map_version),
        )
    try:
        ignore_id = int(ignore_class_id)
    except (TypeError, ValueError):
        raise AreaCalculationError("CLASS_MAP_INVALID", "ignore_class_id must be an integer")
    if ignore_id != DEFAULT_IGNORE_CLASS_ID:
        raise AreaCalculationError(
            "CLASS_MAP_INVALID",
            "ignore_class_id must be %d" % DEFAULT_IGNORE_CLASS_ID,
        )
    normalized_classes = _normalize_v1_classes(classes)
    array = validate_mask_array(mask, expected_width=expected_width, expected_height=expected_height)

    pixel_area_m2 = pixel_size * pixel_size
    counts = {value: int((array == value).sum()) for value in ALLOWED_MASK_VALUES}
    valid_pixels = int(counts[0] + counts[1] + counts[2])
    ignore_pixels = int(counts[255])

    def pixels_to_km2(pixel_count: int) -> float:
        return float(pixel_count) * pixel_area_m2 / 1000000.0

    class_rows: List[Dict[str, Any]] = []
    for item in normalized_classes:
        class_id = int(item["id"])
        pixel_count = int(counts[class_id])
        ratio_percent = (float(pixel_count) / float(valid_pixels) * 100.0) if valid_pixels > 0 else 0.0
        class_rows.append(
            {
                "class_id": class_id,
                "name": item["name"],
                "pixels": pixel_count,
                "area_km2": round(pixels_to_km2(pixel_count), AREA_KM2_DECIMALS),
                "ratio_percent": round(ratio_percent, RATIO_PERCENT_DECIMALS),
            }
        )

    pixel_size_value = pixel_size if not pixel_size.is_integer() else int(pixel_size)
    pixel_area_value = pixel_area_m2 if not pixel_area_m2.is_integer() else int(pixel_area_m2)
    return {
        "task_id": str(task_id) if task_id else "standalone",
        "class_map_version": DEFAULT_CLASS_MAP_VERSION,
        "unit": "km2",
        "pixel_size_m": pixel_size_value,
        "pixel_area_m2": pixel_area_value,
        "valid_pixels": valid_pixels,
        "ignore_pixels": ignore_pixels,
        "valid_area_km2": round(pixels_to_km2(valid_pixels), AREA_KM2_DECIMALS),
        "ignore_area_km2": round(pixels_to_km2(ignore_pixels), AREA_KM2_DECIMALS),
        "classes": class_rows,
    }


def load_mask_file(mask_path: Path) -> np.ndarray:
    path = Path(mask_path)
    if not path.exists():
        raise AreaCalculationError("MASK_NOT_FOUND", "mask file not found: %s" % path)
    try:
        with Image.open(path) as image:
            if image.format != "PNG":
                raise AreaCalculationError("MASK_INVALID", "mask file must be a PNG: %s" % path)
            if image.mode != "L":
                raise AreaCalculationError(
                    "MASK_INVALID",
                    "mask must be an 8-bit grayscale PNG (mode L), got mode %s" % image.mode,
                )
            array = np.asarray(image, dtype=np.uint8)
    except AreaCalculationError:
        raise
    except Exception as exc:
        raise AreaCalculationError("MASK_INVALID", "cannot read mask %s: %s" % (path, exc))
    return array


def calculate_area_from_mask_file(
    mask_path: Path,
    pixel_size_m: float,
    task_id: Optional[str] = "standalone",
    class_map_version: str = DEFAULT_CLASS_MAP_VERSION,
    classes: Optional[Sequence[Dict[str, Any]]] = None,
    ignore_class_id: int = DEFAULT_IGNORE_CLASS_ID,
    expected_width: Optional[int] = None,
    expected_height: Optional[int] = None,
) -> Dict[str, Any]:
    array = load_mask_file(mask_path)
    return calculate_area_from_mask(
        array,
        pixel_size_m=pixel_size_m,
        task_id=task_id,
        class_map_version=class_map_version,
        classes=classes,
        ignore_class_id=ignore_class_id,
        expected_width=expected_width,
        expected_height=expected_height,
    )


def write_area_json(result: Dict[str, Any], output_path: Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def write_area_csv(result: Dict[str, Any], output_path: Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=AREA_CSV_FIELDNAMES, lineterminator="\n")
        writer.writeheader()
        for item in result["classes"]:
            writer.writerow(
                {
                    "class_id": item["class_id"],
                    "class_name": item["name"],
                    "pixel_count": item["pixels"],
                    "area_km2": item["area_km2"],
                    "ratio_percent": item["ratio_percent"],
                }
            )


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Calculate crop areas from an 8-bit classification mask (M2-04)."
    )
    parser.add_argument("--mask", required=True, help="Path to an 8-bit grayscale PNG mask")
    parser.add_argument("--pixel-size-m", required=True, type=float, help="Pixel size in meters (>0)")
    parser.add_argument("--task-id", default="standalone")
    parser.add_argument("--class-map-version", default=DEFAULT_CLASS_MAP_VERSION)
    parser.add_argument("--ignore-class-id", type=int, default=DEFAULT_IGNORE_CLASS_ID)
    parser.add_argument("--expected-width", type=int, default=None)
    parser.add_argument("--expected-height", type=int, default=None)
    parser.add_argument("--output-dir", required=True, help="Directory for area_result.json and area_table.csv")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    output_dir = Path(args.output_dir)
    try:
        result = calculate_area_from_mask_file(
            mask_path=Path(args.mask),
            pixel_size_m=args.pixel_size_m,
            task_id=args.task_id,
            class_map_version=args.class_map_version,
            ignore_class_id=args.ignore_class_id,
            expected_width=args.expected_width,
            expected_height=args.expected_height,
        )
        write_area_json(result, output_dir / "area_result.json")
        write_area_csv(result, output_dir / "area_table.csv")
    except AreaCalculationError as exc:
        print("ERROR %s: %s" % (exc.code, exc.message), file=sys.stderr)
        return 2
    print(
        "task=%s | valid_pixels=%d | valid_area_km2=%s | ignore_pixels=%d | ignore_area_km2=%s"
        % (
            result["task_id"],
            result["valid_pixels"],
            result["valid_area_km2"],
            result["ignore_pixels"],
            result["ignore_area_km2"],
        )
    )
    for item in result["classes"]:
        print(
            "  class %d (%s): pixels=%d | area_km2=%s | ratio_percent=%s"
            % (
                item["class_id"],
                item["name"],
                item["pixels"],
                item["area_km2"],
                item["ratio_percent"],
            )
        )
    print("json:", output_dir / "area_result.json")
    print("csv:", output_dir / "area_table.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())