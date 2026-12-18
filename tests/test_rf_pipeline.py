import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src" / "models"))

from rf_features import (  # noqa: E402
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    IGNORE_VALUE,
    build_feature_matrix,
    build_feature_schema,
    build_feature_stack,
    predict_mask,
)
from rf_metrics import compute_area_errors, compute_segmentation_metrics  # noqa: E402


class DummyModel:
    def predict(self, X):
        # Predict class 1 where B08 >= 4000, else class 0.
        return (np.asarray(X)[:, 3] >= 4000).astype(np.uint8)


class RfPipelineTest(unittest.TestCase):
    def make_arrays(self):
        b02 = np.full((4, 4), 400, dtype=np.uint16)
        b03 = np.full((4, 4), 700, dtype=np.uint16)
        b04 = np.full((4, 4), 500, dtype=np.uint16)
        b08 = np.full((4, 4), 5000, dtype=np.uint16)
        b08[0, 0] = 3000
        b08[0, 1] = 0
        b04[0, 1] = 0
        with np.errstate(divide='ignore', invalid='ignore'):
            ndvi = ((b08.astype(np.float32) - b04.astype(np.float32)) / (b08.astype(np.float32) + b04.astype(np.float32)))
        nodata = np.zeros((4, 4), dtype=bool)
        nodata[0, 1] = True
        return {
            "B02": b02,
            "B03": b03,
            "B04": b04,
            "B08": b08,
            "NDVI": ndvi,
            "nodata_mask": nodata,
            "class_map_version": "v1",
        }

    def test_feature_schema_has_expected_order(self):
        schema = build_feature_schema()
        self.assertEqual(schema["schema_version"], FEATURE_SCHEMA_VERSION)
        self.assertEqual(schema["feature_names"], FEATURE_NAMES)
        self.assertEqual(schema["schema_version"], "rf_features_v1")

    def test_feature_stack_and_invalid_mask(self):
        stack, invalid = build_feature_stack(self.make_arrays())
        self.assertEqual(stack.shape, (4, 4, 5))
        self.assertEqual(stack.dtype, np.float32)
        self.assertTrue(bool(invalid[0, 1]))
        self.assertFalse(bool(invalid[1, 1]))

    def test_feature_matrix_excludes_invalid_pixels(self):
        X, valid = build_feature_matrix(self.make_arrays())
        self.assertEqual(X.shape, (15, 5))
        self.assertEqual(int(valid.sum()), 15)
        self.assertTrue(np.isfinite(X).all())

    def test_predict_mask_sets_invalid_to_255(self):
        arrays = self.make_arrays()
        mask = predict_mask(DummyModel(), arrays)
        self.assertEqual(mask.shape, (4, 4))
        self.assertEqual(int(mask[0, 1]), IGNORE_VALUE)
        self.assertEqual(int(mask[0, 0]), 0)
        self.assertEqual(int(mask[1, 1]), 1)

    def test_segmentation_metrics_ignore_255(self):
        y_true = np.array([0, 0, 1, 1, 2, 2, 255])
        y_pred = np.array([0, 1, 1, 1, 2, 1, 0])
        metrics = compute_segmentation_metrics(y_true, y_pred)
        self.assertEqual(metrics["valid_pixels"], 6)
        self.assertAlmostEqual(metrics["mIoU"], 0.5, places=4)
        self.assertEqual(metrics["per_class"]["0"]["support"], 2)
        self.assertEqual(metrics["per_class"]["2"]["f1"], 0.6667)

    def test_area_errors_use_pixel_area(self):
        y_true = np.array([0, 0, 1, 1, 2, 255])
        y_pred = np.array([0, 1, 1, 1, 2, 0])
        result = compute_area_errors(y_true, y_pred, pixel_size_m=10.0)
        cotton = result["classes"]["1"]
        self.assertEqual(cotton["reference_pixels"], 2)
        self.assertEqual(cotton["predicted_pixels"], 3)
        self.assertAlmostEqual(cotton["reference_area_km2"], 0.0002)
        self.assertAlmostEqual(cotton["relative_error_percent"], 50.0)


if __name__ == "__main__":
    unittest.main()