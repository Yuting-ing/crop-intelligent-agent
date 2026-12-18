#!/usr/bin/env python3
"""Pixel-level segmentation metrics and model area-error helpers for M2-03."""

from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Sequence

import numpy as np
from sklearn.metrics import confusion_matrix

REPO_ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rf_features import CLASS_NAMES, IGNORE_VALUE, VALID_CLASS_IDS

STEP5_TARGETS = {
    "mIoU": 0.60,
    "cotton_f1": 0.70,
    "corn_f1": 0.70,
    "other_background_f1": 0.80,
    "cotton_iou": 0.50,
    "corn_iou": 0.50,
}


def _safe_ratio(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return 0.0
    return float(numerator) / float(denominator)


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def compute_segmentation_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: Sequence[int] = VALID_CLASS_IDS,
    class_names: Optional[Dict[int, str]] = None,
) -> Dict[str, Any]:
    """Compute mIoU, per-class F1/IoU, accuracy and confusion matrix.

    Pixels whose reference label is 255 are excluded. Valid predictions must be
    limited to the target class ids (0, 1, 2).
    """
    names = class_names or CLASS_NAMES
    true = np.asarray(y_true, dtype=np.int64).ravel()
    pred = np.asarray(y_pred, dtype=np.int64).ravel()
    if true.shape != pred.shape:
        raise ValueError("y_true and y_pred must have the same number of pixels")
    valid = true != IGNORE_VALUE
    true = true[valid]
    pred = pred[valid]
    if true.size == 0:
        raise ValueError("No valid reference pixels for metric computation")
    label_list = list(labels)
    unexpected = sorted(set(int(v) for v in np.unique(pred)) - set(label_list))
    if unexpected:
        raise ValueError("Predictions contain unexpected classes: %s" % unexpected)

    cm = confusion_matrix(true, pred, labels=label_list)
    total = int(cm.sum())
    per_class: Dict[str, Dict[str, Any]] = {}
    ious = []
    f1s = []
    for index, cls in enumerate(label_list):
        tp = int(cm[index, index])
        fp = int(cm[:, index].sum() - tp)
        fn = int(cm[index, :].sum() - tp)
        support = int(cm[index, :].sum())
        predicted = int(cm[:, index].sum())
        precision = _safe_ratio(tp, tp + fp)
        recall = _safe_ratio(tp, tp + fn)
        f1 = _safe_ratio(2 * tp, 2 * tp + fp + fn)
        iou = _safe_ratio(tp, tp + fp + fn)
        ious.append(iou)
        f1s.append(f1)
        per_class[str(cls)] = {
            "name": names.get(cls, str(cls)),
            "support": support,
            "predicted": predicted,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": _round(precision),
            "recall": _round(recall),
            "f1": _round(f1),
            "iou": _round(iou),
        }

    pixel_accuracy = _safe_ratio(int(np.trace(cm)), total)
    miou = float(np.mean(ious))
    macro_f1 = float(np.mean(f1s))

    metrics: Dict[str, Any] = {
        "valid_pixels": total,
        "pixel_accuracy": _round(pixel_accuracy),
        "mIoU": _round(miou),
        "macro_f1": _round(macro_f1),
        "per_class": per_class,
        "confusion_matrix": [[int(v) for v in row] for row in cm.tolist()],
        "confusion_matrix_axes": {
            "rows": "reference label",
            "columns": "predicted label",
            "labels": label_list,
        },
    }
    metrics["step5_initial_target_check"] = _build_target_check(miou, per_class)
    return metrics


def _build_target_check(miou: float, per_class: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    actuals = {
        "mIoU": miou,
        "cotton_f1": per_class["1"]["f1"],
        "corn_f1": per_class["2"]["f1"],
        "other_background_f1": per_class["0"]["f1"],
        "cotton_iou": per_class["1"]["iou"],
        "corn_iou": per_class["2"]["iou"],
    }
    check: Dict[str, Any] = {}
    all_met = True
    for key, target in STEP5_TARGETS.items():
        actual = float(actuals[key])
        met = actual >= target
        all_met = all_met and met
        check[key] = {
            "actual": _round(actual),
            "target": target,
            "met": bool(met),
        }
    check["all_met"] = bool(all_met)
    check["note"] = "Step-5 initial targets are shown for baseline calibration; inferred reference labels are not ground truth."
    return check


def compute_area_errors(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    pixel_size_m: float = 10.0,
    labels: Sequence[int] = VALID_CLASS_IDS,
    class_names: Optional[Dict[int, str]] = None,
) -> Dict[str, Any]:
    """Compute per-class model area error over the evaluated valid pixels."""
    names = class_names or CLASS_NAMES
    true = np.asarray(y_true, dtype=np.int64).ravel()
    pred = np.asarray(y_pred, dtype=np.int64).ravel()
    if true.shape != pred.shape:
        raise ValueError("y_true and y_pred must have the same number of pixels")
    valid = true != IGNORE_VALUE
    true = true[valid]
    pred = pred[valid]
    label_list = list(labels)
    unexpected = sorted(set(int(v) for v in np.unique(pred)) - set(label_list))
    if unexpected:
        raise ValueError("Predictions contain unexpected classes: %s" % unexpected)
    pixel_area_m2 = float(pixel_size_m) ** 2
    per_class: Dict[str, Dict[str, Any]] = {}
    for cls in label_list:
        reference_pixels = int((true == cls).sum())
        predicted_pixels = int((pred == cls).sum())
        reference_area_km2 = reference_pixels * pixel_area_m2 / 1000000.0
        predicted_area_km2 = predicted_pixels * pixel_area_m2 / 1000000.0
        absolute_error_km2 = abs(predicted_area_km2 - reference_area_km2)
        relative_error_percent = None
        if reference_area_km2 > 0:
            relative_error_percent = _round(absolute_error_km2 / reference_area_km2 * 100.0, 2)
        per_class[str(cls)] = {
            "name": names.get(cls, str(cls)),
            "reference_pixels": reference_pixels,
            "predicted_pixels": predicted_pixels,
            "reference_area_km2": _round(reference_area_km2, 6),
            "predicted_area_km2": _round(predicted_area_km2, 6),
            "absolute_error_km2": _round(absolute_error_km2, 6),
            "relative_error_percent": relative_error_percent,
        }
    return {
        "pixel_size_m": float(pixel_size_m),
        "pixel_area_m2": pixel_area_m2,
        "evaluated_valid_pixels": int(true.size),
        "classes": per_class,
    }