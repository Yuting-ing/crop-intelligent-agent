import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src" / "models"))

from evaluate_rf_test import (  # noqa: E402
    compare_full_mask_area_counts,
    get_locked_test_records,
)


class M205EvaluationHelpersTest(unittest.TestCase):
    def test_locked_test_split_accepts_p04_p14(self):
        records = [
            {"patch_id": "p04", "split": "test"},
            {"patch_id": "p07", "split": "val"},
            {"patch_id": "p14", "split": "test"},
        ]
        test_records = get_locked_test_records(records)
        self.assertEqual(sorted(r["patch_id"] for r in test_records), ["p04", "p14"])

    def test_locked_test_split_rejects_changes(self):
        records = [
            {"patch_id": "p04", "split": "test"},
            {"patch_id": "p15", "split": "test"},
        ]
        with self.assertRaises(ValueError):
            get_locked_test_records(records)

    def test_full_mask_area_comparison_uses_exact_counts(self):
        reference_counts = {"0": 5000, "1": 2500, "2": 1500, "255": 1000}
        predicted_counts = {"0": 4500, "1": 3000, "2": 1500, "255": 0}
        result = compare_full_mask_area_counts(reference_counts, predicted_counts, 10.0)
        self.assertEqual(result["reference_valid_pixels"], 9000)
        self.assertEqual(result["predicted_valid_pixels"], 9000)
        self.assertAlmostEqual(result["reference_valid_area_km2"], 0.9, places=6)
        classes = {str(item["class_id"]): item for item in result["classes"]}
        self.assertAlmostEqual(classes["0"]["relative_error_percent"], 10.0, places=2)
        self.assertAlmostEqual(classes["1"]["relative_error_percent"], 20.0, places=2)
        self.assertAlmostEqual(classes["2"]["relative_error_percent"], 0.0, places=2)


if __name__ == "__main__":
    unittest.main()