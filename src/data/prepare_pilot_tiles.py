#!/usr/bin/env python3
"""Prepare 1024x1024 source features and 10 pilot 256x256 tiles for M2-01.

The script uses the Earth Search Sentinel-2 L2A COG assets, range-reads a
single 1024x1024 internal COG tile, and writes reproducible canonical NPZ
feature files, RGB/NDVI previews, and a tile manifest.

Dependencies: requests, numpy, Pillow, tifffile, matplotlib.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import requests
import tifffile
from PIL import Image

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cm


ITEM_ID = "S2B_45TVK_20260711_0_L2A"
STAC_ITEM_URL = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/" + ITEM_ID
REGION_CODE = "shihezi_manas"
ID_PREFIX = "shihezi"
TILE_LABEL = "T45TVK_r8c2"
TILE_ROW = 8
TILE_COL = 2
TILE_SIZE = 1024
PATCH_SIZE = 256
GRID = 4
ACQUIRE_DATE = "2026-07-11"
SOURCE_TILE_ID = "shihezi_20260711_T45TVK_r8c2_1024"
LEGACY_NPZ = Path("data/samples/S2B_45TVK_20260711_0_L2A_shihezi_r8c2_10m.npz")

# Filled after visual inspection of the 16 candidate patches.
SELECTED_PATCH_IDS: List[str] = ["p01", "p02", "p03", "p04", "p05", "p06", "p07", "p08", "p14", "p15"]
SPLIT_MAP: Dict[str, str] = {"p01": "train", "p02": "train", "p03": "train", "p05": "train", "p06": "train", "p08": "train", "p07": "val", "p15": "val", "p04": "test", "p14": "test"}


class HTTPRangeFile(io.RawIOBase):
    """Read-only seekable file backed by HTTP Range requests."""

    def __init__(self, url: str, timeout: int = 60):
        self.url = url
        self.pos = 0
        self.timeout = timeout
        self.session = requests.Session()
        response = self.session.head(url, allow_redirects=True, timeout=timeout)
        response.raise_for_status()
        self.size = int(response.headers["Content-Length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence == 0:
            new_pos = offset
        elif whence == 1:
            new_pos = self.pos + offset
        elif whence == 2:
            new_pos = self.size + offset
        else:
            raise ValueError("Invalid whence")
        if new_pos < 0:
            raise ValueError("Negative seek position")
        self.pos = new_pos
        return self.pos

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = self.size - self.pos
        if n <= 0 or self.pos >= self.size:
            return b""
        end = min(self.size - 1, self.pos + n - 1)
        headers = {"Range": "bytes=%d-%d" % (self.pos, end)}
        response = self.session.get(self.url, headers=headers, timeout=self.timeout)
        response.raise_for_status()
        data = response.content
        self.pos += len(data)
        return data

    def readinto(self, buffer: bytearray) -> int:
        data = self.read(len(buffer))
        buffer[: len(data)] = data
        return len(data)


def get_stac_item() -> Dict[str, Any]:
    response = requests.get(STAC_ITEM_URL, timeout=60)
    response.raise_for_status()
    item = response.json()
    properties = item.get("properties", {})
    if properties.get("datetime", "")[:10] != ACQUIRE_DATE:
        raise RuntimeError("Unexpected acquire date for item: %s" % properties.get("datetime"))
    return item


def parse_geotiff_page(page: Any) -> Dict[str, Any]:
    geokeys = page.tags[34735].value
    values = list(geokeys)
    epsg = None
    index = 4
    for _ in range(values[3]):
        key = values[index]
        value = values[index + 3]
        index += 4
        if key == 3072:
            epsg = int(value)
    scale = page.tags[33550].value
    tie = page.tags[33922].value
    geo_ascii = page.tags[34737].value if 34737 in page.tags else ""
    return {
        "epsg": epsg,
        "pixel_scale": [float(scale[0]), float(scale[1])],
        "tiepoint": [float(tie[3]), float(tie[4])],
        "geo_ascii": geo_ascii,
    }


def read_cog_tile(url: str, tile_row: int, tile_col: int) -> Tuple[np.ndarray, Dict[str, Any]]:
    file_handle = HTTPRangeFile(url)
    with tifffile.TiffFile(file_handle) as tif:
        page = tif.pages[0]
        meta = parse_geotiff_page(page)
        height, width = page.shape
        tile_width, tile_height = page.tilewidth, page.tilelength
        if tile_width != TILE_SIZE or tile_height != TILE_SIZE:
            raise RuntimeError("Expected %dx%d COG tiles, got %dx%d" % (TILE_SIZE, TILE_SIZE, tile_width, tile_height))
        tiles_across = int(math.ceil(width / float(tile_width)))
        segment = tile_row * tiles_across + tile_col
        if segment >= len(page.dataoffsets):
            raise RuntimeError("Tile segment out of range: %d" % segment)
        offset = int(page.dataoffsets[segment])
        count = int(page.databytecounts[segment])
        headers = {"Range": "bytes=%d-%d" % (offset, offset + count - 1)}
        response = requests.get(url, headers=headers, timeout=60)
        response.raise_for_status()
        decoded = page.decode(response.content, segment)[0]
        array = np.asarray(decoded).squeeze()
        if array.shape != (TILE_SIZE, TILE_SIZE):
            raise RuntimeError("Unexpected tile shape: %s" % (array.shape,))
        meta.update({
            "url": url,
            "file_size": file_handle.size,
            "full_shape": [int(height), int(width)],
            "dtype": str(page.dtype),
            "tile_size": [tile_width, tile_height],
            "segment": segment,
            "tile_bytes": count,
            "tile_sha256": hashlib.sha256(response.content).hexdigest(),
        })
        return array, meta


def load_scalar(npz: Any, key: str, default: Any = None) -> Any:
    if key not in npz:
        return default
    value = npz[key]
    if isinstance(value, np.ndarray):
        if value.shape == ():
            return value.item()
        return value.tolist()
    return value


def build_source(output_dir: Path) -> Tuple[Dict[str, np.ndarray], Dict[str, Any]]:
    source_dir = output_dir / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    cache_path = source_dir / (SOURCE_TILE_ID + ".npz")
    if cache_path.exists():
        data = np.load(cache_path, allow_pickle=False)
        arrays = {k: data[k] for k in ("B02", "B03", "B04", "B08", "NDVI", "nodata_mask")}
        meta = json.loads(str(load_scalar(data, "source_meta_json", "{}")))
        return arrays, meta

    item = get_stac_item()
    assets = item["assets"]
    arrays: Dict[str, np.ndarray] = {}
    metadata: Dict[str, Any] = {}

    # Reuse the already downloaded B04/B08 tile if the legacy NPZ exists.
    if LEGACY_NPZ.exists():
        legacy = np.load(LEGACY_NPZ, allow_pickle=False)
        arrays["B04"] = np.asarray(legacy["red"], dtype=np.uint16)
        arrays["B08"] = np.asarray(legacy["nir"], dtype=np.uint16)
        print("Reused B04/B08 from", LEGACY_NPZ)
    else:
        arrays["B04"], metadata["B04"] = read_cog_tile(assets["red"]["href"], TILE_ROW, TILE_COL)
        arrays["B08"], metadata["B08"] = read_cog_tile(assets["nir"]["href"], TILE_ROW, TILE_COL)

    arrays["B02"], metadata["B02"] = read_cog_tile(assets["blue"]["href"], TILE_ROW, TILE_COL)
    arrays["B03"], metadata["B03"] = read_cog_tile(assets["green"]["href"], TILE_ROW, TILE_COL)

    shapes = {k: tuple(v.shape) for k, v in arrays.items()}
    if len(set(shapes.values())) != 1 or next(iter(shapes.values())) != (TILE_SIZE, TILE_SIZE):
        raise RuntimeError("Band tile shape mismatch: %s" % shapes)

    ref = metadata["B02"]
    for band in ("B02", "B03"):
        candidate = metadata[band]
        if candidate["epsg"] != 32645:
            raise RuntimeError("Unexpected CRS for %s: %s" % (band, candidate["epsg"]))
        if candidate["tiepoint"] != ref["tiepoint"] or candidate["pixel_scale"] != ref["pixel_scale"]:
            raise RuntimeError("Georeference mismatch for %s" % band)
    if "B04" in metadata and (metadata["B04"]["tiepoint"] != ref["tiepoint"] or metadata["B04"]["pixel_scale"] != ref["pixel_scale"]):
        raise RuntimeError("B04 georeference mismatch")
    if "B08" in metadata and (metadata["B08"]["tiepoint"] != ref["tiepoint"] or metadata["B08"]["pixel_scale"] != ref["pixel_scale"]):
        raise RuntimeError("B08 georeference mismatch")

    b02 = arrays["B02"].astype(np.float32)
    b03 = arrays["B03"].astype(np.float32)
    b04 = arrays["B04"].astype(np.float32)
    b08 = arrays["B08"].astype(np.float32)
    valid = (arrays["B02"] > 0) & (arrays["B03"] > 0) & (arrays["B04"] > 0) & (arrays["B08"] > 0)
    denom = b08 + b04
    ndvi = np.full((TILE_SIZE, TILE_SIZE), np.nan, dtype=np.float32)
    np.divide(b08 - b04, denom, out=ndvi, where=valid & (denom > 0))
    nodata_mask = ~valid

    px_x, px_y = ref["pixel_scale"]
    origin_x, origin_y = ref["tiepoint"]
    transform = np.array([origin_x, px_x, 0.0, origin_y, 0.0, -px_y], dtype=np.float64)
    source_meta = {
        "item_id": ITEM_ID,
        "acquire_date": ACQUIRE_DATE,
        "region_code": REGION_CODE,
        "tile_label": TILE_LABEL,
        "source_tile_row": TILE_ROW,
        "source_tile_col": TILE_COL,
        "tile_size": TILE_SIZE,
        "epsg": ref["epsg"],
        "crs": "EPSG:%d" % ref["epsg"],
        "pixel_size_m": px_x,
        "transform": transform.tolist(),
        "tiepoint": ref["tiepoint"],
        "pixel_scale": ref["pixel_scale"],
        "bands": metadata,
        "earthsearch_boa_offset_applied": item.get("properties", {}).get("earthsearch:boa_offset_applied"),
        "processing_baseline": item.get("properties", {}).get("s2:processing_baseline"),
        "cloud_cover": item.get("properties", {}).get("eo:cloud_cover"),
        "nodata_fraction": float(nodata_mask.mean()),
    }
    np.savez_compressed(
        cache_path,
        B02=arrays["B02"], B03=arrays["B03"], B04=arrays["B04"], B08=arrays["B08"],
        NDVI=ndvi, nodata_mask=nodata_mask,
        crs=np.array("EPSG:%d" % ref["epsg"]),
        pixel_size_m=np.array(px_x, dtype=np.float32),
        transform=transform,
        class_map_version=np.array("v1"),
        image_id=np.array(ITEM_ID),
        acquire_date=np.array(ACQUIRE_DATE),
        source_tile_id=np.array(SOURCE_TILE_ID),
        source_meta_json=np.array(json.dumps(source_meta, ensure_ascii=False)),
    )
    print("Saved canonical source:", cache_path)
    return {"B02": arrays["B02"], "B03": arrays["B03"], "B04": arrays["B04"], "B08": arrays["B08"], "NDVI": ndvi, "nodata_mask": nodata_mask}, source_meta


def stretch_rgb(b02: np.ndarray, b03: np.ndarray, b04: np.ndarray, nodata_mask: np.ndarray) -> np.ndarray:
    stack = np.stack([b04, b03, b02], axis=-1).astype(np.float32)
    valid = ~nodata_mask
    output = np.zeros(stack.shape, dtype=np.uint8)
    for i in range(3):
        values = stack[..., i][valid]
        if values.size:
            low, high = np.percentile(values, [2, 98])
            if high <= low:
                high = low + 1.0
            scaled = np.clip((stack[..., i] - low) * 255.0 / (high - low), 0, 255)
            output[..., i] = scaled.astype(np.uint8)
    return output


def ndvi_to_rgb(ndvi: np.ndarray) -> np.ndarray:
    cmap = cm.get_cmap("RdYlGn")
    norm = np.clip((np.nan_to_num(ndvi, nan=0.0) + 0.2) / 1.1, 0.0, 1.0)
    rgba = cmap(norm)
    rgb = (rgba[..., :3] * 255).astype(np.uint8)
    rgb[np.isnan(ndvi)] = (0, 0, 0)
    return rgb


def patch_grid() -> List[Tuple[str, int, int]]:
    result = []
    index = 1
    for row in range(GRID):
        for col in range(GRID):
            result.append(("p%02d" % index, row, col))
            index += 1
    return result


def crop_patch(array: np.ndarray, row: int, col: int, size: int = PATCH_SIZE) -> np.ndarray:
    r0, c0 = row * size, col * size
    return array[r0:r0 + size, c0:c0 + size]


def tile_id_for(patch_id: str) -> str:
    return "%s_%s_%s_%s" % (ID_PREFIX, ACQUIRE_DATE.replace("-", ""), TILE_LABEL, patch_id)


def make_contact_sheet(images: Dict[str, np.ndarray], out_path: Path, title: str) -> None:
    ids = sorted(images.keys())
    n = len(ids)
    cols = 4 if n >= 12 else 5
    rows = int(math.ceil(n / float(cols)))
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.8, rows * 2.9), dpi=120)
    axes_arr = np.atleast_1d(axes).ravel()
    coords = {pid: (row, col) for pid, row, col in patch_grid()}
    for ax in axes_arr:
        ax.axis("off")
    for ax, pid in zip(axes_arr, ids):
        row, col = coords.get(pid, (0, 0))
        ax.imshow(images[pid])
        ax.set_title("%s  r%dc%d" % (pid, row, col), fontsize=10)
        ax.axis("off")
    fig.suptitle(title, fontsize=14)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=120, facecolor="white")
    plt.close(fig)


def prepare_candidates(arrays: Dict[str, np.ndarray], output_dir: Path) -> Dict[str, Dict[str, Any]]:
    source_dir = output_dir / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    rgb_full = stretch_rgb(arrays["B02"], arrays["B03"], arrays["B04"], arrays["nodata_mask"])
    Image.fromarray(rgb_full).save(source_dir / (SOURCE_TILE_ID + "_rgb.png"))
    Image.fromarray(ndvi_to_rgb(arrays["NDVI"])).save(source_dir / (SOURCE_TILE_ID + "_ndvi.png"))

    rgb_patches: Dict[str, np.ndarray] = {}
    ndvi_patches: Dict[str, np.ndarray] = {}
    stats: Dict[str, Dict[str, Any]] = {}
    for pid, row, col in patch_grid():
        rgb_p = crop_patch(rgb_full, row, col)
        ndvi_p = crop_patch(arrays["NDVI"], row, col)
        valid_p = ~crop_patch(arrays["nodata_mask"], row, col)
        rgb_patches[pid] = rgb_p
        ndvi_patches[pid] = ndvi_to_rgb(ndvi_p)
        vals = ndvi_p[valid_p]
        vals = vals[np.isfinite(vals)]
        if vals.size:
            p10, p50, p90 = [float(x) for x in np.percentile(vals, [10, 50, 90])]
            mean = float(np.mean(vals))
            high_veg = float(np.mean(vals >= 0.5))
        else:
            p10 = p50 = p90 = mean = high_veg = float("nan")
        stats[pid] = {
            "patch_id": pid,
            "grid_row": row,
            "grid_col": col,
            "valid_pixel_fraction": float(valid_p.mean()),
            "ndvi_mean": mean,
            "ndvi_p10": p10,
            "ndvi_p50": p50,
            "ndvi_p90": p90,
            "high_veg_fraction": high_veg,
        }
    make_contact_sheet(rgb_patches, source_dir / "candidate_contact_sheet_rgb.png", "2026-07-11 RGB patches (256x256)")
    make_contact_sheet(ndvi_patches, source_dir / "candidate_contact_sheet_ndvi.png", "2026-07-11 NDVI patches (256x256)")
    with (source_dir / "candidate_patch_stats.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(next(iter(stats.values())).keys()))
        writer.writeheader()
        for pid, _, _ in patch_grid():
            writer.writerow(stats[pid])
    return stats


def write_selected_tiles(arrays: Dict[str, np.ndarray], meta: Dict[str, Any], output_dir: Path, selected: List[str], split_map: Dict[str, str]) -> None:
    tiles_dir = output_dir / "tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    source_origin_x, source_origin_y = meta["tiepoint"]
    px_x, px_y = meta["pixel_scale"]
    patch_lookup = {pid: (row, col) for pid, row, col in patch_grid()}
    rows = []
    rgb_images: Dict[str, np.ndarray] = {}
    ndvi_images: Dict[str, np.ndarray] = {}
    for pid in selected:
        if pid not in patch_lookup:
            raise ValueError("Unknown patch id: %s" % pid)
        row, col = patch_lookup[pid]
        b02 = crop_patch(arrays["B02"], row, col)
        b03 = crop_patch(arrays["B03"], row, col)
        b04 = crop_patch(arrays["B04"], row, col)
        b08 = crop_patch(arrays["B08"], row, col)
        ndvi = crop_patch(arrays["NDVI"], row, col)
        nodata = crop_patch(arrays["nodata_mask"], row, col)
        rgb = stretch_rgb(b02, b03, b04, nodata)
        ndvi_rgb = ndvi_to_rgb(ndvi)
        tile_id = tile_id_for(pid)
        feature_path = tiles_dir / (tile_id + ".npz")
        rgb_path = tiles_dir / (tile_id + "_rgb.png")
        ndvi_path = tiles_dir / (tile_id + "_ndvi.png")
        transform = np.array([source_origin_x + col * PATCH_SIZE * px_x, px_x, 0.0, source_origin_y - row * PATCH_SIZE * px_y, 0.0, -px_y], dtype=np.float64)
        np.savez_compressed(
            feature_path,
            B02=b02, B03=b03, B04=b04, B08=b08, NDVI=ndvi, nodata_mask=nodata,
            crs=np.array(meta["crs"]), pixel_size_m=np.array(px_x, dtype=np.float32),
            transform=transform, class_map_version=np.array("v1"),
            image_id=np.array(ITEM_ID), tile_id=np.array(tile_id), patch_id=np.array(pid),
            grid_row=np.array(row), grid_col=np.array(col),
        )
        Image.fromarray(rgb).save(rgb_path)
        Image.fromarray(ndvi_rgb).save(ndvi_path)
        rgb_images[pid] = rgb
        ndvi_images[pid] = ndvi_rgb
        valid = ~nodata
        vals = ndvi[valid]
        vals = vals[np.isfinite(vals)]
        p10, p50, p90 = ([float(x) for x in np.percentile(vals, [10, 50, 90])] if vals.size else (float("nan"),) * 3)
        rows.append({
            "tile_id": tile_id,
            "patch_id": pid,
            "grid_row": row,
            "grid_col": col,
            "source_image_id": ITEM_ID,
            "acquire_date": ACQUIRE_DATE,
            "crs": meta["crs"],
            "pixel_size_m": px_x,
            "width": PATCH_SIZE,
            "height": PATCH_SIZE,
            "feature_file": feature_path.as_posix(),
            "rgb_preview": rgb_path.as_posix(),
            "ndvi_preview": ndvi_path.as_posix(),
            "split": split_map.get(pid, ""),
            "nodata_pixel_fraction": round(float(nodata.mean()), 6),
            "ndvi_mean": round(float(np.mean(vals)), 6) if vals.size else "",
            "ndvi_p10": round(p10, 6) if vals.size else "",
            "ndvi_p50": round(p50, 6) if vals.size else "",
            "ndvi_p90": round(p90, 6) if vals.size else "",
            "high_veg_fraction": round(float(np.mean(vals >= 0.5)), 6) if vals.size else "",
        })
    manifest_path = output_dir / "tile_manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    # Selected contact sheets for quick review.
    make_contact_sheet({k: rgb_images[k] for k in selected}, output_dir / "selected_contact_sheet_rgb.png", "Selected 10 pilot tiles - RGB")
    make_contact_sheet({k: ndvi_images[k] for k in selected}, output_dir / "selected_contact_sheet_ndvi.png", "Selected 10 pilot tiles - NDVI")
    print("Wrote", len(rows), "tiles and manifest:", manifest_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare M2-01 Sentinel-2 pilot tiles")
    parser.add_argument("--output-dir", default="data/samples/pilot")
    parser.add_argument("--candidate-only", action="store_true", help="Only build source cache and candidate contact sheets")
    parser.add_argument("--select", default="", help="Comma-separated patch IDs, e.g. p01,p02")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    arrays, meta = build_source(output_dir)
    stats = prepare_candidates(arrays, output_dir)
    if args.candidate_only:
        print("Candidate patches prepared. Inspect candidate_contact_sheet_rgb.png and candidate_contact_sheet_ndvi.png under", output_dir / "source")
        for pid in sorted(stats):
            s = stats[pid]
            print("%s r%dc%d valid=%.3f ndvi_mean=%.3f p90=%.3f high_veg=%.3f" % (pid, s["grid_row"], s["grid_col"], s["valid_pixel_fraction"], s["ndvi_mean"], s["ndvi_p90"], s["high_veg_fraction"]))
        return 0
    selected = [x.strip() for x in args.select.split(",") if x.strip()] if args.select else SELECTED_PATCH_IDS
    if not selected:
        raise SystemExit("No selected patches. Run --candidate-only first, then set SELECTED_PATCH_IDS or pass --select.")
    write_selected_tiles(arrays, meta, output_dir, selected, SPLIT_MAP)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
