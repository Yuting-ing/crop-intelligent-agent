#!/usr/bin/env python3
"""M2-06: one-tile end-to-end demo (mask -> area -> visualization -> report)."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Patch
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "src" / "models"))
sys.path.insert(0, str(REPO_ROOT / "src" / "area"))

from area_calculator import (  # noqa: E402
    calculate_area_from_mask,
    write_area_csv,
    write_area_json,
)
from predict_rf import load_model_bundle  # noqa: E402
from rf_features import (  # noqa: E402
    CLASS_NAMES,
    IGNORE_VALUE,
    build_feature_stack,
    load_mask,
    load_tile_records,
    predict_mask,
    read_tile_npz,
    resolve_path,
    validate_class_map_version,
)
from rf_metrics import compute_segmentation_metrics  # noqa: E402

DEFAULT_MODEL_DIR = REPO_ROOT / "models" / "rf" / "v1_20261218"
DEFAULT_TILE_PATCH = "p04"

CLASS_COLORS = {
    0: "#bdbdbd",
    1: "#f4d03f",
    2: "#2ecc71",
    255: "#000000",
}
CLASS_COLORS_RGB = {
    0: (189, 189, 189),
    1: (244, 208, 63),
    2: (46, 204, 113),
    255: (0, 0, 0),
}
DISPLAY_NAMES_CN = {
    0: "其他/背景",
    1: "棉花",
    2: "玉米",
    255: "忽略/不确定",
}
DISPLAY_NAMES_EN = {
    0: "Other/background",
    1: "Cotton",
    2: "Corn",
    255: "Ignored",
}
LIMITATIONS = [
    "全部 10 个标注掩膜都是 inferred_reference_only（按推测标注），不是地面真值；p02 提前复查一致率 84.23%（经用户接受豁免），p07 玉米 IoU 74.84%。",
    "rf_v1 未达到阶段一初定精度目标：固定测试集 mIoU 0.4226、棉花 F1 0.3947、玉米 F1 0.2990，仅其他/背景 F1 和推理速度达标。",
    "当前演示是单时相、单景、2026-07-11、EPSG:32645、10m 的流程验证；不包含跨日期、跨区域或多时相泛化验证。",
    "模型特征只有 B02/B03/B04/B08+NDVI；未使用 20m 红边/短波红外波段，也未使用物候或时序特征。",
    "逐像元随机森林没有地块边界或空间平滑约束，分类图存在明显椒盐噪声。",
    "测试集 p04/p14 是同景空间留出，不是独立跨区域/跨日期测试集。",
    "模型预测面积只用于流程演示，不是正式农业统计；面积精度取决于掩膜质量，工具不做 CRS 重投影。",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def configure_chinese_font() -> bool:
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "WenQuanYi Zen Hei"):
        if name in available:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            plt.rcParams["axes.unicode_minus"] = False
            return True
    return False


def select_test_record(records: List[Dict[str, Any]], tile_patch: str) -> Dict[str, Any]:
    test_records = [record for record in records if record["split"] == "test"]
    match = next((record for record in test_records if record["patch_id"] == tile_patch), None)
    if match is None:
        available = ", ".join(sorted(record["patch_id"] for record in test_records))
        raise ValueError(
            "Requested tile %s is not in the locked test set (%s)" % (tile_patch, available)
        )
    return match


def _stretch_band(band: np.ndarray) -> np.ndarray:
    array = band.astype(np.float32)
    valid = array > 0
    if not valid.any():
        return np.zeros(array.shape, dtype=np.uint8)
    low, high = np.percentile(array[valid], [2, 98])
    if high <= low:
        high = low + 1.0
    stretched = np.clip((array - low) / (high - low), 0.0, 1.0) * 255.0
    return stretched.astype(np.uint8)


def load_rgb_preview(record: Dict[str, Any], arrays: Dict[str, Any]) -> np.ndarray:
    preview_path = Path(record["rgb_preview"])
    if preview_path.exists():
        with Image.open(preview_path) as image:
            return np.asarray(image.convert("RGB"), dtype=np.uint8)
    rgb = np.stack(
        [_stretch_band(arrays["B04"]), _stretch_band(arrays["B03"]), _stretch_band(arrays["B02"])],
        axis=-1,
    )
    return rgb.astype(np.uint8)


def load_ndvi_preview(record: Dict[str, Any], arrays: Dict[str, Any]) -> np.ndarray:
    preview_path = Path(record["ndvi_preview"])
    if preview_path.exists():
        with Image.open(preview_path) as image:
            return np.asarray(image.convert("RGB"), dtype=np.uint8)
    ndvi = np.asarray(arrays["NDVI"], dtype=np.float32)
    normalized = np.clip((np.nan_to_num(ndvi, nan=0.0) + 0.2) / 1.1, 0.0, 1.0)
    rgba = plt.get_cmap("RdYlGn")(normalized)
    rgb = (rgba[..., :3] * 255.0).astype(np.uint8)
    rgb[~np.isfinite(ndvi)] = 0
    return rgb


def make_class_map_rgb(mask: np.ndarray) -> np.ndarray:
    image = np.zeros(mask.shape + (3,), dtype=np.uint8)
    for class_id, color in CLASS_COLORS_RGB.items():
        image[mask == class_id] = color
    return image


def create_visualization(
    rgb: np.ndarray,
    ndvi_rgb: np.ndarray,
    mask: np.ndarray,
    area_result: Dict[str, Any],
    tile_id: str,
    model_id: str,
    output_path: Path,
    dpi: int = 130,
) -> None:
    use_chinese = configure_chinese_font()
    names = DISPLAY_NAMES_CN if use_chinese else DISPLAY_NAMES_EN
    area_by_id = {int(item["class_id"]): item for item in area_result["classes"]}
    valid_mask = mask != IGNORE_VALUE

    fig, axes = plt.subplots(2, 2, figsize=(13, 10), dpi=dpi)
    axes[0, 0].imshow(rgb)
    axes[0, 0].set_title("RGB 真彩色" if use_chinese else "RGB true color")
    axes[0, 0].axis("off")

    axes[0, 1].imshow(ndvi_rgb)
    axes[0, 1].set_title("NDVI 参考" if use_chinese else "NDVI reference")
    axes[0, 1].axis("off")

    class_rgb = make_class_map_rgb(mask)
    axes[1, 0].imshow(class_rgb, interpolation="nearest")
    axes[1, 0].set_title("rf_v1 分类掩膜" if use_chinese else "rf_v1 classification mask")
    axes[1, 0].axis("off")
    legend_handles = []
    for class_id in (0, 1, 2, 255):
        if class_id in area_by_id:
            item = area_by_id[class_id]
            label = "%s: %s px (%.2f%%)" % (
                names[class_id],
                format(int(item["pixels"]), ","),
                float(item["ratio_percent"]),
            )
        else:
            count = int((mask == class_id).sum())
            label = "%s: %s px" % (names[class_id], format(count, ","))
        legend_handles.append(
            Patch(facecolor=CLASS_COLORS[class_id], edgecolor="black", label=label)
        )
    axes[1, 0].legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.06),
        ncol=2,
        frameon=False,
        fontsize=9,
    )

    class_ids = [0, 1, 2]
    positions = np.arange(len(class_ids))
    areas = [float(area_by_id[class_id]["area_km2"]) for class_id in class_ids]
    ratios = [float(area_by_id[class_id]["ratio_percent"]) for class_id in class_ids]
    bars = axes[1, 1].bar(
        positions,
        areas,
        color=[CLASS_COLORS[class_id] for class_id in class_ids],
        edgecolor="black",
    )
    axes[1, 1].set_xticks(positions)
    axes[1, 1].set_xticklabels([names[class_id] for class_id in class_ids])
    axes[1, 1].set_ylabel("面积（km²）" if use_chinese else "Area (km2)")
    axes[1, 1].set_title("预测面积统计（有效像元）" if use_chinese else "Predicted area (valid pixels)")
    axes[1, 1].grid(axis="y", alpha=0.25)
    for bar, area, ratio in zip(bars, areas, ratios):
        axes[1, 1].text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height(),
            "%.4f\n(%.2f%%)" % (area, ratio),
            ha="center",
            va="bottom",
            fontsize=9,
        )
    axes[1, 1].set_ylim(0, max(areas) * 1.25 if max(areas) > 0 else 1.0)

    title = "M2-06 端到端演示 | %s | %s\n仅用于流程验证，不是正式农业统计" % (tile_id, model_id)
    if not use_chinese:
        title = "M2-06 end-to-end demo | %s | %s\nPipeline validation only; not official agricultural statistics" % (tile_id, model_id)
    fig.suptitle(title, fontsize=14)
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.94])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(output_path), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def build_report_markdown(
    task_id: str,
    record: Dict[str, Any],
    model_id: str,
    area_result: Dict[str, Any],
    reference_metrics: Optional[Dict[str, Any]],
    generated_at_utc: str,
    tile_patch: str,
) -> str:
    lines = [
        "# M2-06 端到端演示报告",
        "",
        "| 项目 | 内容 |",
        "|---|---|",
        "| 任务 ID | `%s` |" % task_id,
        "| 瓦片 | `%s`（%s，%s） |" % (record["tile_id"], tile_patch, record["split"]),
        "| 影像 | `%s`，%s |" % (record["scene_id"], record["acquire_date"]),
        "| 坐标与分辨率 | %s，%s m |" % (record["crs"], record["pixel_size_m"]),
        "| 模型 | `%s` |" % model_id,
        "| 标注质量 | inferred_reference_only（推断参考标注，不是真值） |",
        "| 生成时间 | %s |" % generated_at_utc,
        "",
        "> 本报告由 M2-06 CLI/Notebook 端到端演示生成，只用于验证流程，不代表真实作物分类精度或正式农业面积统计。",
        "",
        "## 1. 分类掩膜与可视化",
        "",
        "![分类掩膜与面积可视化](./visualization.png)",
        "",
        "## 2. 图例",
        "",
        "| 类别 ID | 类别 | 颜色 |",
        "|---:|---|---|",
        "| 0 | %s | `%s` |" % (CLASS_NAMES[0], CLASS_COLORS[0]),
        "| 1 | %s | `%s` |" % (CLASS_NAMES[1], CLASS_COLORS[1]),
        "| 2 | %s | `%s` |" % (CLASS_NAMES[2], CLASS_COLORS[2]),
        "| 255 | %s | `%s` |" % (CLASS_NAMES[255], CLASS_COLORS[255]),
        "",
        "## 3. 预测面积表",
        "",
        "| class_id | 类别 | 像元数 | 面积（km²） | 有效像元占比 |",
        "|---:|---|---:|---:|---:|",
    ]
    for item in area_result["classes"]:
        lines.append(
            "| %d | %s | %s | %.4f | %.4f%% |"
            % (
                int(item["class_id"]),
                item["name"],
                format(int(item["pixels"]), ","),
                float(item["area_km2"]),
                float(item["ratio_percent"]),
            )
        )
    lines.extend(
        [
            "| - | 有效合计 | %s | %.4f | 100.0000%% |"
            % (
                format(int(area_result["valid_pixels"]), ","),
                float(area_result["valid_area_km2"]),
            ),
            "| 255 | %s | %s | %.4f | - |"
            % (
                CLASS_NAMES[255],
                format(int(area_result["ignore_pixels"]), ","),
                float(area_result["ignore_area_km2"]),
            ),
            "",
            "面积公式：`pixel_area_m2 = pixel_size_m²`，`area_km2 = pixel_count × pixel_area_m2 / 1,000,000`；255 忽略类不计入有效面积和占比。",
            "",
        ]
    )
    if reference_metrics is not None:
        lines.extend(
            [
                "## 4. 测试瓦片参考对比（仅流程验证）",
                "",
                "| 指标 | 值 |",
                "|---|---:|",
                "| mIoU | %.4f |" % float(reference_metrics["mIoU"]),
                "| 像素准确率 | %.4f |" % float(reference_metrics["pixel_accuracy"]),
                "| 其他/背景 F1 | %.4f |" % float(reference_metrics["per_class"]["0"]["f1"]),
                "| 棉花 F1 | %.4f |" % float(reference_metrics["per_class"]["1"]["f1"]),
                "| 玉米 F1 | %.4f |" % float(reference_metrics["per_class"]["2"]["f1"]),
                "",
                "> 该对比使用推断参考掩膜，只能用于流程检查；完整固定测试集结果与目标偏差见 `docs/10-reviews/M2_BASELINE_REPORT.md`。",
                "",
            ]
        )

    lines.extend(
        [
            "## 5. 已知局限",
            "",
        ]
    )
    for index, limitation in enumerate(LIMITATIONS, start=1):
        lines.append("%d. %s" % (index, limitation))
    lines.extend(
        [
            "",
            "## 6. 输出文件",
            "",
            "- [segmentation_mask.png](./segmentation_mask.png)",
            "- [area_result.json](./area_result.json)",
            "- [area_table.csv](./area_table.csv)",
            "- [visualization.png](./visualization.png)",
            "- [task.json](./task.json)",
            "",
            "## 7. 复现命令",
            "",
            "```powershell",
            "python -X utf8 src/demo/m2_end_to_end_demo.py --tile-patch %s --model-dir models/rf/v1_20261218 --output-dir outputs/runs/%s --task-id %s" % (tile_patch, task_id, task_id),
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def run_end_to_end_demo(
    tile_patch: str = DEFAULT_TILE_PATCH,
    model_dir: Optional[Path] = None,
    output_dir: Optional[Path] = None,
    task_id: Optional[str] = None,
    include_reference_eval: bool = True,
    dpi: int = 130,
) -> Dict[str, Any]:
    model_dir = resolve_path(str(model_dir or DEFAULT_MODEL_DIR))
    records = load_tile_records()
    record = select_test_record(records, tile_patch)
    task_id = task_id or ("m2_06_demo_%s" % tile_patch)
    output_dir = resolve_path(str(output_dir or (REPO_ROOT / "outputs" / "runs" / task_id)))
    output_dir.mkdir(parents=True, exist_ok=True)
    generated_at_utc = utc_now_iso()

    bundle = load_model_bundle(model_dir)
    model = bundle["model"]
    meta = bundle["model_meta"]
    model_id = meta.get("model_id") or "rf_v1_20261218"
    arrays = read_tile_npz(Path(record["feature_file"]))
    validate_class_map_version(arrays)
    reference_mask = load_mask(Path(record["mask_file"]))
    stack, invalid = build_feature_stack(arrays)
    if stack.shape[:2] != reference_mask.shape:
        raise ValueError("Feature/mask shape mismatch for %s" % record["tile_id"])
    predicted_mask = predict_mask(model, arrays)

    mask_path = output_dir / "segmentation_mask.png"
    Image.fromarray(predicted_mask, mode="L").save(str(mask_path), format="PNG")
    area_result = calculate_area_from_mask(
        predicted_mask,
        pixel_size_m=record["pixel_size_m"],
        task_id=task_id,
        expected_width=int(predicted_mask.shape[1]),
        expected_height=int(predicted_mask.shape[0]),
    )
    area_json_path = output_dir / "area_result.json"
    area_csv_path = output_dir / "area_table.csv"
    write_area_json(area_result, area_json_path)
    write_area_csv(area_result, area_csv_path)

    reference_metrics = None
    if include_reference_eval:
        valid = (~invalid) & (reference_mask != IGNORE_VALUE)
        y_true = reference_mask[valid].astype(np.int64)
        y_pred = predicted_mask[valid].astype(np.int64)
        reference_metrics = compute_segmentation_metrics(y_true, y_pred)

    rgb = load_rgb_preview(record, arrays)
    ndvi_rgb = load_ndvi_preview(record, arrays)
    visualization_path = output_dir / "visualization.png"
    create_visualization(
        rgb=rgb,
        ndvi_rgb=ndvi_rgb,
        mask=predicted_mask,
        area_result=area_result,
        tile_id=record["tile_id"],
        model_id=model_id,
        output_path=visualization_path,
        dpi=dpi,
    )

    report_path = output_dir / "report.md"
    report_text = build_report_markdown(
        task_id=task_id,
        record=record,
        model_id=model_id,
        area_result=area_result,
        reference_metrics=reference_metrics,
        generated_at_utc=generated_at_utc,
        tile_patch=tile_patch,
    )
    report_path.write_text(report_text, encoding="utf-8")

    task_payload = {
        "task_id": task_id,
        "generated_at_utc": generated_at_utc,
        "tile_id": record["tile_id"],
        "patch_id": tile_patch,
        "split": record["split"],
        "scene_id": record["scene_id"],
        "acquire_date": record["acquire_date"],
        "crs": record["crs"],
        "pixel_size_m": record["pixel_size_m"],
        "model_id": model_id,
        "label_quality": "inferred_reference_only",
        "warning": "Pipeline demo only; not ground truth and not official agricultural statistics.",
        "outputs": {
            "segmentation_mask": "segmentation_mask.png",
            "area_result_json": "area_result.json",
            "area_table_csv": "area_table.csv",
            "visualization": "visualization.png",
            "report": "report.md",
        },
        "area_summary": {
            "valid_pixels": area_result["valid_pixels"],
            "ignore_pixels": area_result["ignore_pixels"],
            "valid_area_km2": area_result["valid_area_km2"],
            "ignore_area_km2": area_result["ignore_area_km2"],
        },
        "reference_evaluation": reference_metrics,
        "limitations": LIMITATIONS,
    }
    task_path = output_dir / "task.json"
    write_json(task_path, task_payload)

    return {
        "task_id": task_id,
        "tile_id": record["tile_id"],
        "patch_id": tile_patch,
        "model_id": model_id,
        "output_dir": str(output_dir),
        "files": {
            "segmentation_mask": str(mask_path),
            "area_result": str(area_json_path),
            "area_table": str(area_csv_path),
            "visualization": str(visualization_path),
            "report": str(report_path),
            "task": str(task_path),
        },
        "area_result": area_result,
        "reference_metrics": reference_metrics,
    }


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the M2-06 one-tile end-to-end demo")
    parser.add_argument("--tile-patch", default=DEFAULT_TILE_PATCH, help="Locked test tile patch id (p04 or p14)")
    parser.add_argument("--model-dir", default=str(DEFAULT_MODEL_DIR))
    parser.add_argument("--output-dir", default="")
    parser.add_argument("--task-id", default="")
    parser.add_argument("--dpi", type=int, default=130)
    parser.add_argument("--skip-reference-eval", action="store_true")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    try:
        result = run_end_to_end_demo(
            tile_patch=args.tile_patch,
            model_dir=Path(args.model_dir),
            output_dir=Path(args.output_dir) if args.output_dir else None,
            task_id=args.task_id or None,
            include_reference_eval=not args.skip_reference_eval,
            dpi=args.dpi,
        )
    except Exception as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    print("M2-06 end-to-end demo complete")
    print("task_id:", result["task_id"])
    print("tile:", result["tile_id"], "| patch:", result["patch_id"], "| model:", result["model_id"])
    area = result["area_result"]
    print("valid pixels:", area["valid_pixels"], "| valid area km2:", area["valid_area_km2"], "| ignore pixels:", area["ignore_pixels"])
    for item in area["classes"]:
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
    if result["reference_metrics"] is not None:
        m = result["reference_metrics"]
        print(
            "test-tile reference (inferred): mIoU=%.4f | cotton F1=%.4f | corn F1=%.4f | accuracy=%.4f"
            % (m["mIoU"], m["per_class"]["1"]["f1"], m["per_class"]["2"]["f1"], m["pixel_accuracy"])
        )
    print("outputs:")
    for name, path in result["files"].items():
        print("  %s: %s" % (name, path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())