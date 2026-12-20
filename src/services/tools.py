"""M3 toolset v0.1: structured wrappers around M2 assets."""

import copy
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from PIL import Image

from .contracts import (
    CLASS_MAP_VERSION,
    CLASSES,
    DEFAULT_MODEL_DIR,
    DEFAULT_MODEL_ID,
    DEFAULT_OUTPUT_ROOT,
    DEFAULT_SAMPLE,
    DEFAULT_TOOL_CACHE_DIR,
    IGNORE_CLASS,
    REPO_ROOT,
    SAMPLE_REGISTRY,
)
from .errors import ToolError
from ..llm.adapter import LLMAdapter
from ..llm.reporting import build_area_table_lines

_MODELS_DIR = REPO_ROOT / "src" / "models"
_AREA_DIR = REPO_ROOT / "src" / "area"
for _directory in (_MODELS_DIR, _AREA_DIR):
    if str(_directory) not in sys.path:
        sys.path.insert(0, str(_directory))

from area_calculator import (  # noqa: E402
    AreaCalculationError,
    calculate_area_from_mask_file,
    write_area_csv,
    write_area_json,
)
from predict_rf import load_model_bundle  # noqa: E402
from rf_features import predict_mask, read_tile_npz, validate_class_map_version  # noqa: E402

AREA_ERROR_MAPPING = {
    "MASK_INVALID": "MASK_INVALID",
    "CLASS_MAP_INVALID": "MASK_INVALID",
    "PIXEL_SIZE_INVALID": "MASK_INVALID",
    "MASK_NOT_FOUND": "AREA_CALCULATION_FAILED",
}

LIMITATIONS_TEXT = (
    "当前标注为推断参考标注（inferred_reference_only），不是地面真值；rf_v1 固定测试集 mIoU 0.4226，"
    "棉花/玉米精度未达到阶段一目标；演示数据为单时相、单景、同景空间留出。"
    "本报告只用于流程验证，不是正式作物分类精度或农业面积统计。"
)


def _render_report_markdown(
    task_id: str,
    sample_id: str,
    model_id: str,
    sample_entry: Dict[str, Any],
    area_result: Dict[str, Any],
    summary: str,
    key_points: Any,
    generation_mode: str,
) -> str:
    lines = [
        "# 农作物智能体分析报告",
        "",
        "| 项目 | 内容 |",
        "|---|---|",
        "| 任务 ID | `%s` |" % task_id,
        "| 样本 | `%s` |" % sample_id,
        "| 影像 | `%s`，%s |" % (sample_entry.get("image_id", "unknown"), sample_entry.get("acquire_date", "unknown")),
        "| 模型 | `%s` |" % model_id,
        "| 生成模式 | %s |" % generation_mode,
        "",
        "## 摘要",
        "",
        str(summary),
        "",
        "### 要点",
        "",
    ]
    for point in key_points or []:
        lines.append("- %s" % point)
    lines.extend(["", "## 面积统计", ""])
    lines.extend(build_area_table_lines(area_result))
    lines.extend(
        [
            "",
            "## 已知限制",
            "",
            LIMITATIONS_TEXT,
            "",
            "## 数据来源",
            "",
            "- 分类掩膜：`segmentation_mask.png`",
            "- 面积结果：`area_result.json`、`area_table.csv`",
            "- 面积工具：M2-04 `src/area/area_calculator.py`",
            "",
        ]
    )
    return "\n".join(lines)


class Toolset:
    """Implements the frozen m3-v1.0 tool contracts."""

    def __init__(
        self,
        repo_root: Optional[Path] = None,
        model_id: Optional[str] = None,
        model_dir: Optional[Path] = None,
        output_root: Optional[Path] = None,
        tool_cache_dir: Optional[Path] = None,
        sample_registry: Optional[Dict[str, Dict[str, Any]]] = None,
        env: Optional[Dict[str, str]] = None,
        llm_adapter: Optional[LLMAdapter] = None,
    ):
        self.repo_root = Path(repo_root or REPO_ROOT).resolve()
        self.model_id = str(model_id or DEFAULT_MODEL_ID)
        self.model_dir = Path(model_dir) if model_dir is not None else DEFAULT_MODEL_DIR
        self.output_root = Path(output_root) if output_root is not None else DEFAULT_OUTPUT_ROOT
        self.tool_cache_dir = Path(tool_cache_dir) if tool_cache_dir is not None else DEFAULT_TOOL_CACHE_DIR
        self.sample_registry = sample_registry if sample_registry is not None else SAMPLE_REGISTRY
        self.env = env if env is not None else os.environ
        self.llm_adapter = llm_adapter if llm_adapter is not None else LLMAdapter(env=self.env)
        self._model_bundle: Optional[Dict[str, Any]] = None

    # ---------- path and metadata helpers ----------
    def resolve_path(self, value: Any) -> Path:
        path = Path(value)
        return path if path.is_absolute() else (self.repo_root / path)

    def display_path(self, path: Path) -> str:
        resolved = Path(path).resolve()
        try:
            return str(resolved.relative_to(self.repo_root))
        except ValueError:
            return str(resolved)

    def _sample_entry(self, sample_id: str) -> Dict[str, Any]:
        entry = self.sample_registry.get(sample_id)
        if entry is None:
            raise ToolError("SAMPLE_NOT_FOUND", "未知样本 ID: %s" % sample_id, details={"sample_id": sample_id})
        return entry

    def sample_metadata(self, sample_id: str) -> Dict[str, Any]:
        entry = self._sample_entry(sample_id)
        if sample_id == DEFAULT_SAMPLE["sample_id"]:
            return copy.deepcopy(DEFAULT_SAMPLE)
        return {
            "sample_id": sample_id,
            "title": entry.get("title", sample_id),
            "region": entry.get("region", ""),
            "image_id": entry.get("image_id", ""),
            "acquire_date": entry.get("acquire_date", ""),
            "crs": entry.get("crs", ""),
            "pixel_size_m": float(entry.get("pixel_size_m", 0.0) or 0.0),
            "width": int(entry.get("width", 0) or 0),
            "height": int(entry.get("height", 0) or 0),
        }

    def sample_asset_path(self, sample_id: str, asset_name: str) -> Path:
        asset_map = {"rgb": "rgb_preview", "ndvi": "ndvi_preview"}
        if asset_name not in asset_map:
            raise ToolError("INVALID_REQUEST", "不支持的样本预览类型: %s" % asset_name, details={"asset": asset_name})
        entry = self._sample_entry(sample_id)
        key = asset_map[asset_name]
        value = entry.get(key)
        if not value:
            raise ToolError("FILE_NOT_FOUND", "样本预览不存在", details={"sample_id": sample_id, "asset": asset_name})
        path = self.resolve_path(value)
        if not path.exists() or not path.is_file():
            raise ToolError("FILE_NOT_FOUND", "样本预览不存在", details={"sample_id": sample_id, "asset": asset_name})
        return path

    def _model_dir_path(self) -> Path:
        return self.resolve_path(self.model_dir)

    def _model_files_exist(self) -> bool:
        model_dir = self._model_dir_path()
        return all(
            (model_dir / filename).exists()
            for filename in ("model.joblib", "feature_schema.json", "model_meta.json")
        )

    def _validate_model(self, model_id: str) -> None:
        if model_id != self.model_id:
            raise ToolError("MODEL_NOT_FOUND", "模型版本不存在: %s" % model_id, details={"model_id": model_id})
        if not self._model_files_exist():
            raise ToolError(
                "MODEL_NOT_FOUND",
                "模型文件不存在: %s" % self._model_dir_path(),
                details={"model_id": model_id},
            )

    def _get_model_bundle(self) -> Dict[str, Any]:
        if self._model_bundle is None:
            try:
                self._model_bundle = load_model_bundle(self._model_dir_path())
            except FileNotFoundError as exc:
                raise ToolError("MODEL_NOT_FOUND", str(exc))
            except Exception as exc:
                raise ToolError("INFERENCE_FAILED", "模型加载失败: %s" % exc)
        return self._model_bundle

    def model_ready(self) -> bool:
        return self._model_files_exist() and self.model_id == DEFAULT_MODEL_ID

    def health_payload(self) -> Dict[str, Any]:
        ready = self.model_ready()
        return {
            "status": "ok" if ready else "degraded",
            "version": "mvp-0.1",
            "model_id": self.model_id,
            "model_ready": bool(ready),
            "mock_mode_available": True,
            "llm_configured": bool(self.llm_adapter.is_configured()),
        }

    def samples_payload(self) -> Dict[str, Any]:
        return {"samples": [copy.deepcopy(DEFAULT_SAMPLE)]}

    def validate_input(self, sample_id: str, model_id: Optional[str] = None) -> None:
        selected_model = str(model_id or self.model_id)
        self._validate_model(selected_model)
        entry = self._sample_entry(sample_id)
        source_path = self.resolve_path(entry["source_npz"])
        if not source_path.exists():
            raise ToolError(
                "SAMPLE_NOT_FOUND",
                "样本文件不存在: %s" % source_path,
                details={"sample_id": sample_id},
            )

    # ---------- frozen tools ----------
    def load_sample(self, sample_id: str) -> Dict[str, Any]:
        entry = self._sample_entry(sample_id)
        source_path = self.resolve_path(entry["source_npz"])
        if not source_path.exists():
            raise ToolError("SAMPLE_NOT_FOUND", "样本文件不存在: %s" % source_path, details={"sample_id": sample_id})
        required = ["B02", "B03", "B04", "B08", "NDVI", "nodata_mask"]
        try:
            with np.load(str(source_path), allow_pickle=False) as data:
                missing = [key for key in required if key not in data.files]
                if missing:
                    raise ValueError("missing arrays: %s" % missing)
                shape = tuple(data["B02"].shape)
                if len(shape) != 2 or any(tuple(data[key].shape) != shape for key in required):
                    raise ValueError("feature arrays have mismatched shapes")
                if shape != (int(entry["height"]), int(entry["width"])):
                    raise ValueError("sample shape %s does not match registry" % (shape,))
                for key in ("crs", "pixel_size_m", "class_map_version"):
                    if key not in data.files:
                        raise ValueError("missing metadata field: %s" % key)
                crs = str(data["crs"].item())
                pixel_size_m = float(data["pixel_size_m"].item())
                class_map_version = str(data["class_map_version"].item())
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError(
                "IMAGE_FORMAT_UNSUPPORTED",
                "样本 NPZ 格式/元数据不支持: %s" % exc,
                details={"sample_id": sample_id},
            )
        expected_version = str(entry.get("class_map_version", CLASS_MAP_VERSION))
        if crs != str(entry["crs"]) or abs(pixel_size_m - float(entry["pixel_size_m"])) > 1e-9:
            raise ToolError("IMAGE_FORMAT_UNSUPPORTED", "样本 CRS 或像素大小与注册表不一致")
        if class_map_version != expected_version:
            raise ToolError("IMAGE_FORMAT_UNSUPPORTED", "样本 class_map_version 不受支持")
        return {
            "sample_id": sample_id,
            "source_npz": str(entry["source_npz"]),
            "rgb_preview": str(entry["rgb_preview"]),
            "ndvi_preview": str(entry["ndvi_preview"]),
            "width": int(shape[1]),
            "height": int(shape[0]),
            "crs": crs,
            "pixel_size_m": pixel_size_m,
            "class_map_version": class_map_version,
        }

    def segment_crops(self, sample_id: str, model_id: Optional[str] = None) -> Dict[str, Any]:
        selected_model = str(model_id or self.model_id)
        self._validate_model(selected_model)
        sample_info = self.load_sample(sample_id)
        source_path = self.resolve_path(sample_info["source_npz"])
        try:
            arrays = read_tile_npz(source_path)
            validate_class_map_version(arrays)
            model = self._get_model_bundle()["model"]
            mask = predict_mask(model, arrays)
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError("INFERENCE_FAILED", "模型推理失败: %s" % exc, details={"sample_id": sample_id})
        pixel_counts = {str(value): int((mask == value).sum()) for value in (0, 1, 2, 255)}
        if sum(pixel_counts.values()) != int(mask.shape[0] * mask.shape[1]):
            raise ToolError("INFERENCE_FAILED", "预测掩膜像元计数不一致")
        safe_sample = str(sample_id).replace("/", "_").replace("\\", "_").replace(":", "_")
        safe_model = str(selected_model).replace("/", "_").replace("\\", "_").replace(":", "_")
        cache_dir = self.resolve_path(self.tool_cache_dir)
        cache_dir.mkdir(parents=True, exist_ok=True)
        mask_path = cache_dir / ("%s__%s__segmentation_mask.png" % (safe_sample, safe_model))
        try:
            Image.fromarray(mask.astype(np.uint8), mode="L").save(str(mask_path), format="PNG")
        except Exception as exc:
            raise ToolError("INFERENCE_FAILED", "无法保存预测掩膜: %s" % exc)
        return {
            "mask_path": self.display_path(mask_path),
            "mask_format": "png",
            "mask_width": int(mask.shape[1]),
            "mask_height": int(mask.shape[0]),
            "crs": sample_info["crs"],
            "pixel_size_m": sample_info["pixel_size_m"],
            "model_id": selected_model,
            "classes": copy.deepcopy(CLASSES),
            "ignore_class": copy.deepcopy(IGNORE_CLASS),
            "pixel_counts": pixel_counts,
        }

    def calculate_area(
        self,
        task_id: str,
        mask_path: str,
        pixel_size_m: float,
        class_map_version: str = CLASS_MAP_VERSION,
        ignore_class_id: int = 255,
        expected_width: Optional[int] = None,
        expected_height: Optional[int] = None,
    ) -> Dict[str, Any]:
        resolved_mask = self.resolve_path(mask_path)
        output_dir = self.resolve_path(self.output_root) / task_id
        try:
            result = calculate_area_from_mask_file(
                resolved_mask,
                pixel_size_m=pixel_size_m,
                task_id=task_id,
                class_map_version=class_map_version,
                ignore_class_id=ignore_class_id,
                expected_width=expected_width,
                expected_height=expected_height,
            )
        except AreaCalculationError as exc:
            mapped = AREA_ERROR_MAPPING.get(exc.code, "AREA_CALCULATION_FAILED")
            raise ToolError(mapped, exc.message, details={"source_code": exc.code})
        except Exception as exc:
            raise ToolError("AREA_CALCULATION_FAILED", "面积计算失败: %s" % exc)
        area_json_path = output_dir / "area_result.json"
        area_csv_path = output_dir / "area_table.csv"
        try:
            write_area_json(result, area_json_path)
            write_area_csv(result, area_csv_path)
        except Exception as exc:
            raise ToolError("AREA_CALCULATION_FAILED", "无法写入面积结果: %s" % exc)
        return {
            "area_result_path": self.display_path(area_json_path),
            "area_table_path": self.display_path(area_csv_path),
            "area_result": result,
        }

    def generate_report(
        self,
        task_id: str,
        sample_id: str,
        model_id: str,
        area_result_path: str,
        use_llm_report: bool,
        llm_mode: str,
    ) -> Dict[str, Any]:
        area_path = self.resolve_path(area_result_path)
        try:
            with area_path.open("r", encoding="utf-8") as handle:
                area = json.load(handle)
        except Exception as exc:
            raise ToolError("REPORT_GENERATION_FAILED", "无法读取面积结果: %s" % exc)
        if str(area.get("task_id")) != str(task_id):
            raise ToolError("REPORT_GENERATION_FAILED", "面积结果 task_id 与当前任务不一致")
        try:
            entry = self._sample_entry(sample_id)
        except ToolError as exc:
            raise ToolError("REPORT_GENERATION_FAILED", exc.message)

        try:
            bundle = self.llm_adapter.generate_report_bundle(
                area, use_llm_report=bool(use_llm_report), llm_mode=llm_mode
            )
        except Exception:
            try:
                bundle = self.llm_adapter.generate_report_bundle(
                    area, use_llm_report=False, llm_mode="mock"
                )
            except Exception as fallback_exc:
                raise ToolError("REPORT_GENERATION_FAILED", "报告生成失败: %s" % fallback_exc)
        summary = str(bundle.get("summary", ""))
        key_points = [str(point) for point in bundle.get("key_points", [])]
        generation_mode = str(bundle.get("generation_mode", "template"))
        content = _render_report_markdown(
            task_id, sample_id, model_id, entry, area, summary, key_points, generation_mode
        )
        consistency = self.llm_adapter.report_consistency(content, area)
        if not consistency.get("consistent"):
            try:
                fallback = self.llm_adapter.generate_report_bundle(
                    area, use_llm_report=False, llm_mode="mock"
                )
            except Exception as fallback_exc:
                raise ToolError("REPORT_GENERATION_FAILED", "报告降级生成失败: %s" % fallback_exc)
            summary = str(fallback.get("summary", ""))
            key_points = [str(point) for point in fallback.get("key_points", [])]
            generation_mode = str(fallback.get("generation_mode", "template"))
            content = _render_report_markdown(
                task_id, sample_id, model_id, entry, area, summary, key_points, generation_mode
            )
            consistency = self.llm_adapter.report_consistency(content, area)
            if not consistency.get("consistent"):
                raise ToolError(
                    "REPORT_GENERATION_FAILED",
                    "报告数字与面积结果不一致",
                    details={"mismatches": consistency.get("mismatches", [])},
                )

        output_dir = self.resolve_path(self.output_root) / task_id
        report_path = output_dir / "report.md"
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            with report_path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
        except Exception as exc:
            raise ToolError("REPORT_GENERATION_FAILED", "无法写入报告: %s" % exc)
        return {
            "report_path": self.display_path(report_path),
            "format": "markdown",
            "generation_mode": generation_mode,
            "content": content,
        }

    def knowledge_query(self, query: str, top_k: int = 3) -> None:
        raise ToolError("KG_NOT_ENABLED", "Knowledge graph is reserved for a later MVP version")