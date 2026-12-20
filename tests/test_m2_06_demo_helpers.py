import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src" / "demo"))

from m2_end_to_end_demo import (  # noqa: E402
    CLASS_COLORS_RGB,
    build_report_markdown,
    make_class_map_rgb,
    select_test_record,
)


class M206DemoHelpersTest(unittest.TestCase):
    def test_select_test_record_only_accepts_locked_test_tiles(self):
        records = [
            {"patch_id": "p04", "split": "test", "tile_id": "p04_tile"},
            {"patch_id": "p07", "split": "val", "tile_id": "p07_tile"},
            {"patch_id": "p14", "split": "test", "tile_id": "p14_tile"},
        ]
        selected = select_test_record(records, "p04")
        self.assertEqual(selected["tile_id"], "p04_tile")
        with self.assertRaises(ValueError):
            select_test_record(records, "p07")

    def test_make_class_map_rgb_uses_frozen_colors(self):
        mask = np.array([[0, 1], [2, 255]], dtype=np.uint8)
        rgb = make_class_map_rgb(mask)
        self.assertEqual(tuple(rgb[0, 0]), CLASS_COLORS_RGB[0])
        self.assertEqual(tuple(rgb[0, 1]), CLASS_COLORS_RGB[1])
        self.assertEqual(tuple(rgb[1, 0]), CLASS_COLORS_RGB[2])
        self.assertEqual(tuple(rgb[1, 1]), CLASS_COLORS_RGB[255])

    def test_report_contains_required_sections_and_limitations(self):
        record = {
            "tile_id": "shihezi_demo_p04",
            "split": "test",
            "scene_id": "S2B_demo",
            "acquire_date": "2026-07-11",
            "crs": "EPSG:32645",
            "pixel_size_m": 10.0,
        }
        area_result = {
            "valid_pixels": 9000,
            "ignore_pixels": 1000,
            "valid_area_km2": 0.9,
            "ignore_area_km2": 0.1,
            "classes": [
                {"class_id": 0, "name": "其他/背景", "pixels": 5000, "area_km2": 0.5, "ratio_percent": 55.5556},
                {"class_id": 1, "name": "棉花", "pixels": 2500, "area_km2": 0.25, "ratio_percent": 27.7778},
                {"class_id": 2, "name": "玉米", "pixels": 1500, "area_km2": 0.15, "ratio_percent": 16.6667},
            ],
        }
        metrics = {
            "mIoU": 0.4,
            "pixel_accuracy": 0.7,
            "per_class": {
                "0": {"f1": 0.9},
                "1": {"f1": 0.3},
                "2": {"f1": 0.2},
            },
        }
        report = build_report_markdown(
            task_id="task_demo",
            record=record,
            model_id="rf_v1_demo",
            area_result=area_result,
            reference_metrics=metrics,
            generated_at_utc="2026-12-20T00:00:00+00:00",
            tile_patch="p04",
        )
        self.assertIn("## 1. 分类掩膜与可视化", report)
        self.assertIn("## 3. 预测面积表", report)
        self.assertIn("## 5. 已知局限", report)
        self.assertIn("inferred_reference_only", report)
        self.assertIn("| mIoU | 0.4000 |", report)
        self.assertIn("55.5556%", report)
        self.assertIn("不是正式农业统计", report)


if __name__ == "__main__":
    unittest.main()