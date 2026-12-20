import csv
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src" / "area"))

from area_calculator import (  # noqa: E402
    AREA_CSV_FIELDNAMES,
    AreaCalculationError,
    calculate_area_from_mask,
    calculate_area_from_mask_file,
    convert_area,
    km2_to_hectares,
    km2_to_mu,
    write_area_csv,
    write_area_json,
)


class AreaCalculatorTest(unittest.TestCase):
    def make_mask_with_ignore(self):
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask.flat[:5000] = 0
        mask.flat[5000:7500] = 1
        mask.flat[7500:9000] = 2
        mask.flat[9000:] = 255
        return mask

    def test_known_rectangle_area_error_below_one_percent(self):
        mask = np.zeros((256, 256), dtype=np.uint8)
        mask[10:40, 20:50] = 1  # 30 x 30 pixels = 900 pixels = 0.09 km2 at 10m
        result = calculate_area_from_mask(mask, pixel_size_m=10.0, task_id="rect")
        expected_km2 = 900 * 10.0 * 10.0 / 1000000.0
        actual_km2 = result["classes"][1]["area_km2"]
        relative_error = abs(actual_km2 - expected_km2) / expected_km2
        self.assertLess(relative_error, 0.01)
        self.assertAlmostEqual(actual_km2, 0.09, places=6)

    def test_areas_ratios_and_totals_with_ignore(self):
        result = calculate_area_from_mask(self.make_mask_with_ignore(), 10, task_id="test_100x100")
        self.assertEqual(result["task_id"], "test_100x100")
        self.assertEqual(result["class_map_version"], "v1")
        self.assertEqual(result["unit"], "km2")
        self.assertEqual(result["pixel_size_m"], 10)
        self.assertEqual(result["pixel_area_m2"], 100)
        self.assertEqual(result["valid_pixels"], 9000)
        self.assertEqual(result["ignore_pixels"], 1000)
        self.assertAlmostEqual(result["valid_area_km2"], 0.9, places=6)
        self.assertAlmostEqual(result["ignore_area_km2"], 0.1, places=6)
        self.assertEqual([row["class_id"] for row in result["classes"]], [0, 1, 2])
        self.assertEqual([row["name"] for row in result["classes"]], ["其他/背景", "棉花", "玉米"])
        self.assertEqual([row["pixels"] for row in result["classes"]], [5000, 2500, 1500])
        self.assertAlmostEqual(result["classes"][0]["area_km2"], 0.5, places=6)
        self.assertAlmostEqual(result["classes"][1]["area_km2"], 0.25, places=6)
        self.assertAlmostEqual(result["classes"][2]["area_km2"], 0.15, places=6)
        self.assertAlmostEqual(result["classes"][0]["ratio_percent"], 55.5556, places=4)
        self.assertAlmostEqual(result["classes"][1]["ratio_percent"], 27.7778, places=4)
        self.assertAlmostEqual(result["classes"][2]["ratio_percent"], 16.6667, places=4)
        class_area_sum = sum(row["area_km2"] for row in result["classes"])
        self.assertAlmostEqual(class_area_sum, result["valid_area_km2"], places=6)
        ratio_sum = sum(row["ratio_percent"] for row in result["classes"])
        self.assertLess(abs(ratio_sum - 100.0), 0.001)

    def test_unit_conversion_consistency(self):
        self.assertAlmostEqual(convert_area(1.0, "km2", "ha"), 100.0, places=9)
        self.assertAlmostEqual(convert_area(1.0, "km2", "mu"), 1500.0, places=9)
        self.assertAlmostEqual(convert_area(1.0, "ha", "mu"), 15.0, places=9)
        self.assertAlmostEqual(km2_to_hectares(0.9), 90.0, places=9)
        self.assertAlmostEqual(km2_to_mu(0.9), 1350.0, places=9)
        round_trip = convert_area(convert_area(0.42, "km2", "ha"), "ha", "km2")
        self.assertAlmostEqual(round_trip, 0.42, places=9)

    def test_json_and_csv_outputs_follow_interface(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            mask_path = tmp / "mask.png"
            mask = self.make_mask_with_ignore()
            Image.fromarray(mask, mode="L").save(mask_path)
            result = calculate_area_from_mask_file(mask_path, 10.0, task_id="io_test")
            json_path = tmp / "area_result.json"
            csv_path = tmp / "area_table.csv"
            write_area_json(result, json_path)
            write_area_csv(result, csv_path)
            loaded = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(
                set(loaded.keys()),
                {
                    "task_id", "class_map_version", "unit", "pixel_size_m", "pixel_area_m2",
                    "valid_pixels", "ignore_pixels", "valid_area_km2", "ignore_area_km2", "classes",
                },
            )
            with csv_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(reader.fieldnames, AREA_CSV_FIELDNAMES)
                rows = list(reader)
            self.assertEqual(len(rows), 3)
            self.assertEqual([row["class_id"] for row in rows], ["0", "1", "2"])
            self.assertEqual([row["class_name"] for row in rows], ["其他/背景", "棉花", "玉米"])
            self.assertNotIn("255", [row["class_id"] for row in rows])

    def test_invalid_mask_value_raises_mask_invalid(self):
        mask = np.zeros((8, 8), dtype=np.uint8)
        mask[0, 0] = 3
        with self.assertRaises(AreaCalculationError) as context:
            calculate_area_from_mask(mask, 10)
        self.assertEqual(context.exception.code, "MASK_INVALID")

    def test_non_grayscale_png_raises_mask_invalid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "rgb_mask.png"
            Image.fromarray(np.zeros((8, 8, 3), dtype=np.uint8)).save(path)
            with self.assertRaises(AreaCalculationError) as context:
                calculate_area_from_mask_file(path, 10)
            self.assertEqual(context.exception.code, "MASK_INVALID")

    def test_invalid_pixel_size_raises(self):
        mask = np.zeros((8, 8), dtype=np.uint8)
        for value in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(AreaCalculationError) as context:
                calculate_area_from_mask(mask, value)
            self.assertEqual(context.exception.code, "PIXEL_SIZE_INVALID")

    def test_invalid_class_map_raises(self):
        mask = np.zeros((8, 8), dtype=np.uint8)
        with self.assertRaises(AreaCalculationError) as context:
            calculate_area_from_mask(mask, 10, class_map_version="v2")
        self.assertEqual(context.exception.code, "CLASS_MAP_INVALID")
        with self.assertRaises(AreaCalculationError) as context:
            calculate_area_from_mask(mask, 10, classes=[{"id": 0, "name": "wrong"}])
        self.assertEqual(context.exception.code, "CLASS_MAP_INVALID")
        with self.assertRaises(AreaCalculationError) as context:
            calculate_area_from_mask(mask, 10, ignore_class_id=254)
        self.assertEqual(context.exception.code, "CLASS_MAP_INVALID")

    def test_expected_size_mismatch_raises(self):
        mask = np.zeros((8, 8), dtype=np.uint8)
        with self.assertRaises(AreaCalculationError) as context:
            calculate_area_from_mask(mask, 10, expected_width=9, expected_height=8)
        self.assertEqual(context.exception.code, "MASK_INVALID")

    def test_zero_valid_pixels_is_supported(self):
        mask = np.full((10, 10), 255, dtype=np.uint8)
        result = calculate_area_from_mask(mask, 10)
        self.assertEqual(result["valid_pixels"], 0)
        self.assertEqual(result["ignore_pixels"], 100)
        self.assertEqual(result["valid_area_km2"], 0.0)
        self.assertEqual(result["ignore_area_km2"], 0.01)
        self.assertTrue(all(row["ratio_percent"] == 0.0 for row in result["classes"]))

    def test_missing_mask_file_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(AreaCalculationError) as context:
                calculate_area_from_mask_file(Path(tmpdir) / "missing.png", 10)
            self.assertEqual(context.exception.code, "MASK_NOT_FOUND")


if __name__ == "__main__":
    unittest.main()