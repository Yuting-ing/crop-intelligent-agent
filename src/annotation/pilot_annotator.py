#!/usr/bin/env python3
"""Local browser-assisted annotator for the 10 M2-02 pilot tiles.

Run:
    python -X utf8 src/annotation/pilot_annotator.py
Then open http://127.0.0.1:8001

The tool starts each mask as class 0 (other/background). Use the brush to mark
cotton (1), corn (2), and ignore/uncertain (255), then save. Masks are written
as 256x256 8-bit PNG files under data/labels/pilot/.
"""

import argparse
import base64
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from flask import Flask, abort, jsonify, render_template_string, request, send_file
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
TILE_MANIFEST = REPO_ROOT / "data" / "samples" / "pilot" / "tile_manifest.csv"
DEFAULT_MASK_DIR = REPO_ROOT / "data" / "labels" / "pilot"
DEFAULT_LOG_PATH = REPO_ROOT / "outputs" / "annotator" / "annotation_log.jsonl"
ALLOWED_VALUES = {0, 1, 2, 255}
SIZE = 256

HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>M2-02 试标标注工具</title>
  <style>
    :root { --bg:#f4f7fb; --panel:#fff; --line:#d8e1ec; --blue:#1d4ed8; --ink:#172033; --muted:#64748b; }
    * { box-sizing:border-box; }
    body { margin:0; font-family:"Microsoft YaHei","Segoe UI",sans-serif; color:var(--ink); background:var(--bg); }
    .app { display:grid; grid-template-columns:250px 1fr; min-height:100vh; }
    aside { background:#162b4d; color:#eaf2ff; padding:18px 14px; overflow:auto; }
    aside h1 { font-size:19px; margin:0 0 4px; }
    .sub { font-size:12px; color:#b9cbe6; margin-bottom:14px; }
    .tile-list { display:flex; flex-direction:column; gap:7px; }
    .tile-item { border:1px solid rgba(255,255,255,.16); background:rgba(255,255,255,.06); color:#f2f6ff; border-radius:8px; padding:9px 10px; cursor:pointer; text-align:left; display:flex; align-items:center; gap:7px; font-size:13px; }
    .tile-item:hover { background:rgba(255,255,255,.13); }
    .tile-item.active { background:#2f62b2; border-color:#8eb5ff; }
    .tile-item .pid { font-weight:700; min-width:35px; }
    .split { font-size:10px; padding:2px 6px; border-radius:999px; background:rgba(255,255,255,.17); }
    .split.train { background:#245c4d; }
    .split.val { background:#7a5614; }
    .split.test { background:#78364f; }
    .dot { margin-left:auto; width:9px; height:9px; border-radius:50%; background:#718096; }
    .dot.done { background:#32d583; }
    .side-hint { margin-top:18px; padding-top:13px; border-top:1px solid rgba(255,255,255,.16); font-size:12px; line-height:1.7; color:#d4e0f3; }
    main { padding:18px 20px 22px; min-width:0; }
    .topbar { display:flex; align-items:flex-start; justify-content:space-between; gap:15px; margin-bottom:12px; }
    .tile-title { font-size:17px; font-weight:700; }
    .meta { font-size:12px; color:var(--muted); margin-top:4px; }
    .status { font-size:12px; color:#475569; background:#e8eef7; padding:6px 10px; border-radius:999px; white-space:nowrap; }
    .status.ok { color:#166534; background:#dcfce7; }
    .status.warn { color:#92400e; background:#fef3c7; }
    .toolbar { display:flex; flex-wrap:wrap; gap:10px; align-items:center; background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:10px 12px; margin-bottom:14px; box-shadow:0 2px 8px rgba(15,23,42,.04); }
    .group { display:flex; align-items:center; gap:6px; padding-right:10px; border-right:1px solid var(--line); }
    .group:last-child { border-right:0; padding-right:0; }
    .group-label { font-size:12px; color:var(--muted); margin-right:2px; }
    button { font-family:inherit; font-size:12px; border:1px solid #cbd5e1; background:#fff; color:#1e293b; border-radius:7px; padding:6px 9px; cursor:pointer; }
    button:hover { background:#f1f5f9; }
    button.active { border-color:#2563eb; background:#dbeafe; color:#1e40af; font-weight:700; }
    button.primary { background:#2563eb; border-color:#2563eb; color:#fff; font-weight:700; }
    button.primary:hover { background:#1d4ed8; }
    button:disabled { opacity:.5; cursor:not-allowed; }
    .viewers { display:flex; gap:16px; align-items:flex-start; flex-wrap:wrap; }
    .panel { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:11px; box-shadow:0 2px 8px rgba(15,23,42,.04); }
    .panel h2 { font-size:13px; margin:0 0 8px; color:#334155; }
    .canvas-wrap { position:relative; width:512px; height:512px; max-width:100%; aspect-ratio:1/1; border:1px solid #cbd5e1; background:#111827; overflow:hidden; }
    .canvas-wrap canvas { position:absolute; inset:0; width:100%; height:100%; image-rendering:pixelated; }
    #overlayCanvas { cursor:crosshair; touch-action:none; }
    .legend { display:flex; flex-wrap:wrap; gap:15px; margin:12px 0 5px; font-size:12px; color:#334155; }
    .swatch { display:inline-block; width:12px; height:12px; border-radius:2px; margin-right:5px; vertical-align:-1px; border:1px solid rgba(0,0,0,.15); }
    .counts { font-size:12px; color:var(--muted); }
    .error { color:#b91c1c; font-size:12px; margin-top:8px; }
    @media (max-width:1050px) { .app { grid-template-columns:1fr; } aside { display:flex; flex-wrap:wrap; gap:10px; align-items:center; } .tile-list { flex-direction:row; flex-wrap:wrap; } .side-hint { width:100%; margin-top:5px; padding-top:8px; } }
  </style>
</head>
<body>
<div class="app">
  <aside>
    <div>
      <h1>试标标注</h1>
      <div class="sub">M2-02 · 256×256 · 10 个瓦片</div>
    </div>
    <div class="tile-list" id="tileList"></div>
    <div class="side-hint">
      默认全部为 <b>0 其他/背景</b>。<br>
      用画笔标记 <b>1 棉花</b>、<b>2 玉米</b>；<br>
      地块边界/不确定像元用 <b>255 忽略</b>。<br>
      快捷键：1/2/3/0 选类别，[ ] 调笔刷，Ctrl+S 保存。
    </div>
  </aside>
  <main>
    <div class="topbar">
      <div><div class="tile-title" id="tileTitle">加载中...</div><div class="meta" id="tileMeta"></div></div>
      <div class="status" id="saveState">初始化中</div>
    </div>
    <div class="toolbar">
      <div class="group">
        <span class="group-label">类别</span>
        <button class="cls active" data-class="1">1 棉花</button>
        <button class="cls" data-class="2">2 玉米</button>
        <button class="cls" data-class="255">255 忽略</button>
        <button class="cls" data-class="0">0 背景</button>
      </div>
      <div class="group">
        <span class="group-label">笔刷</span>
        <button class="brush" data-size="1">1px</button>
        <button class="brush active" data-size="2">2px</button>
        <button class="brush" data-size="4">4px</button>
        <button class="brush" data-size="8">8px</button>
      </div>
      <div class="group">
        <button id="undoBtn">撤销</button>
        <button id="redoBtn">重做</button>
        <button id="resetBtn">清空为背景</button>
        <button id="saveBtn" class="primary">保存掩膜</button>
      </div>
    </div>
    <div class="viewers">
      <section class="panel">
        <h2>RGB + 掩膜叠加（在右侧画布上绘制）</h2>
        <div class="canvas-wrap">
          <canvas id="rgbCanvas" width="512" height="512"></canvas>
          <canvas id="overlayCanvas" width="512" height="512"></canvas>
        </div>
      </section>
      <section class="panel">
        <h2>NDVI 参考</h2>
        <div class="canvas-wrap">
          <canvas id="ndviCanvas" width="512" height="512"></canvas>
        </div>
      </section>
    </div>
    <div class="legend">
      <span><i class="swatch" style="background:#bdbdbd"></i>0 其他/背景</span>
      <span><i class="swatch" style="background:#f4d03f"></i>1 棉花</span>
      <span><i class="swatch" style="background:#2ecc71"></i>2 玉米</span>
      <span><i class="swatch" style="background:#9e40aa"></i>255 忽略/不确定</span>
    </div>
    <div class="counts" id="counts">棉花 0 · 玉米 0 · 忽略 0</div>
    <div class="error" id="errorBox"></div>
  </main>
</div>
<script>
const SRC = 256, DISPLAY = 512;
const COLORS = {1:[244,208,63,150], 2:[46,204,113,150], 255:[158,64,170,165]};
let tiles = [], currentIndex = -1, currentTile = null;
let mask = new Uint8Array(SRC * SRC);
let undoStack = [], redoStack = [];
let activeClass = 1, brushSize = 2, painting = false, dirty = false, startTime = 0;
let rgbImage = null, ndviImage = null;
const rgbCanvas = document.getElementById('rgbCanvas');
const overlayCanvas = document.getElementById('overlayCanvas');
const ndviCanvas = document.getElementById('ndviCanvas');
const offscreen = document.createElement('canvas'); offscreen.width = SRC; offscreen.height = SRC;
const offCtx = offscreen.getContext('2d');
const tileListEl = document.getElementById('tileList');
const saveStateEl = document.getElementById('saveState');
const errorBoxEl = document.getElementById('errorBox');

function setError(msg) { errorBoxEl.textContent = msg || ''; }
function updateStatus(text, cls) { saveStateEl.textContent = text; saveStateEl.className = 'status' + (cls ? ' ' + cls : ''); }
function decodeB64(b64) { const bin = atob(b64); const out = new Uint8Array(bin.length); for (let i=0;i<bin.length;i++) out[i] = bin.charCodeAt(i); return out; }
function encodeB64(bytes) { let bin=''; const chunk=0x8000; for (let i=0;i<bytes.length;i+=chunk) bin += String.fromCharCode.apply(null, bytes.subarray(i,i+chunk)); return btoa(bin); }
function loadImage(url) { return new Promise((resolve,reject)=>{ const img=new Image(); img.onload=()=>resolve(img); img.onerror=()=>reject(new Error('图片加载失败: '+url)); img.src=url+'?t='+Date.now(); }); }

function renderTileList() {
  tileListEl.innerHTML = '';
  tiles.forEach((t, idx) => {
    const btn = document.createElement('button');
    btn.className = 'tile-item' + (idx === currentIndex ? ' active' : '');
    btn.innerHTML = '<span class="pid">'+t.patch_id+'</span><span class="split '+t.split+'">'+t.split+'</span><span class="dot'+(t.mask_exists?' done':'')+'"></span>';
    btn.onclick = () => loadTile(idx);
    tileListEl.appendChild(btn);
  });
}
function updateCounts() {
  let c1=0,c2=0,ci=0;
  for (let i=0;i<mask.length;i++) { const v=mask[i]; if(v===1)c1++; else if(v===2)c2++; else if(v===255)ci++; }
  document.getElementById('counts').textContent = '棉花 ' + c1 + ' px · 玉米 ' + c2 + ' px · 忽略 ' + ci + ' px';
}
function drawOverlay() {
  const id = offCtx.createImageData(SRC, SRC);
  for (let i=0;i<mask.length;i++) { const c=COLORS[mask[i]]; if(c){ const j=i*4; id.data[j]=c[0]; id.data[j+1]=c[1]; id.data[j+2]=c[2]; id.data[j+3]=c[3]; } }
  offCtx.putImageData(id, 0, 0);
  const ctx = overlayCanvas.getContext('2d'); ctx.imageSmoothingEnabled=false; ctx.clearRect(0,0,DISPLAY,DISPLAY); ctx.drawImage(offscreen,0,0,DISPLAY,DISPLAY);
}
function drawAll() {
  const rctx=rgbCanvas.getContext('2d'); rctx.imageSmoothingEnabled=false; rctx.clearRect(0,0,DISPLAY,DISPLAY); if(rgbImage) rctx.drawImage(rgbImage,0,0,DISPLAY,DISPLAY);
  const nctx=ndviCanvas.getContext('2d'); nctx.imageSmoothingEnabled=false; nctx.clearRect(0,0,DISPLAY,DISPLAY); if(ndviImage) nctx.drawImage(ndviImage,0,0,DISPLAY,DISPLAY);
  drawOverlay(); updateCounts();
}
async function loadTile(index) {
  if (index < 0 || index >= tiles.length) return;
  if (dirty && !confirm('当前瓦片有未保存修改，确定切换吗？')) return;
  currentIndex = index; currentTile = tiles[index]; dirty = false; undoStack = []; redoStack = []; setError('');
  renderTileList();
  document.getElementById('tileTitle').textContent = currentTile.patch_id + ' · ' + currentTile.tile_id;
  document.getElementById('tileMeta').textContent = 'split: ' + currentTile.split + ' · grid r' + currentTile.grid_row + 'c' + currentTile.grid_col + ' · EPSG:32645 · 10m';
  updateStatus('加载中...', '');
  try {
    const [maskResp, rgb, ndvi] = await Promise.all([
      fetch('/api/tiles/' + currentTile.tile_id + '/mask'),
      loadImage(currentTile.rgb_url), loadImage(currentTile.ndvi_url)
    ]);
    if (!maskResp.ok) throw new Error('掩膜加载失败');
    const mj = await maskResp.json();
    mask = decodeB64(mj.data_b64);
    rgbImage = rgb; ndviImage = ndvi; startTime = Date.now();
    drawAll();
    updateStatus(mj.exists ? '已加载已保存掩膜' : '新画布（背景=0）', mj.exists ? 'ok' : '');
  } catch (err) { setError(err.message || String(err)); updateStatus('加载失败', 'warn'); }
}
function pushUndo() { undoStack.push(mask.slice()); if (undoStack.length > 25) undoStack.shift(); redoStack = []; }
function paintAt(evt) {
  if (!currentTile) return;
  const rect = overlayCanvas.getBoundingClientRect();
  const x = Math.floor((evt.clientX - rect.left) * SRC / rect.width);
  const y = Math.floor((evt.clientY - rect.top) * SRC / rect.height);
  if (x < 0 || y < 0 || x >= SRC || y >= SRC) return;
  const radius = Math.max(0, (brushSize - 1) / 2);
  const r = Math.max(0.5, radius);
  const minX = Math.max(0, Math.floor(x - r)), maxX = Math.min(SRC - 1, Math.ceil(x + r));
  const minY = Math.max(0, Math.floor(y - r)), maxY = Math.min(SRC - 1, Math.ceil(y + r));
  for (let yy=minY; yy<=maxY; yy++) for (let xx=minX; xx<=maxX; xx++) {
    const dx=xx-x, dy=yy-y;
    if (brushSize === 1 || dx*dx + dy*dy <= r*r) mask[yy*SRC+xx] = activeClass;
  }
  drawOverlay(); updateCounts(); dirty = true;
}
overlayCanvas.addEventListener('pointerdown', (evt) => {
  if (!currentTile) return;
  evt.preventDefault(); pushUndo(); painting = true; try { overlayCanvas.setPointerCapture(evt.pointerId); } catch (_) {}
  paintAt(evt);
});
overlayCanvas.addEventListener('pointermove', (evt) => { if (painting) paintAt(evt); });
overlayCanvas.addEventListener('pointerup', (evt) => { painting = false; try { overlayCanvas.releasePointerCapture(evt.pointerId); } catch (_) {} });
overlayCanvas.addEventListener('pointercancel', () => { painting = false; });

function setClass(value) {
  activeClass = value;
  document.querySelectorAll('.cls').forEach(btn => btn.classList.toggle('active', Number(btn.dataset.class) === value));
}
function setBrush(size) {
  brushSize = size;
  document.querySelectorAll('.brush').forEach(btn => btn.classList.toggle('active', Number(btn.dataset.size) === size));
}
document.querySelectorAll('.cls').forEach(btn => btn.onclick = () => setClass(Number(btn.dataset.class)));
document.querySelectorAll('.brush').forEach(btn => btn.onclick = () => setBrush(Number(btn.dataset.size)));
document.getElementById('undoBtn').onclick = () => { if (!undoStack.length) return; redoStack.push(mask.slice()); mask = undoStack.pop(); drawOverlay(); updateCounts(); dirty = true; };
document.getElementById('redoBtn').onclick = () => { if (!redoStack.length) return; undoStack.push(mask.slice()); mask = redoStack.pop(); drawOverlay(); updateCounts(); dirty = true; };
document.getElementById('resetBtn').onclick = () => { if (!currentTile) return; if (!confirm('将当前瓦片全部清空为 0（其他/背景）？')) return; pushUndo(); mask = new Uint8Array(SRC * SRC); drawOverlay(); updateCounts(); dirty = true; updateStatus('已清空（未保存）', 'warn'); };
async function saveMask() {
  if (!currentTile || painting) return;
  const btn = document.getElementById('saveBtn'); btn.disabled = true; updateStatus('保存中...', '');
  try {
    const payload = { data_b64: encodeB64(mask), elapsed_seconds: Math.max(1, Math.round((Date.now() - startTime) / 1000)) };
    const resp = await fetch('/api/tiles/' + currentTile.tile_id + '/mask', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload) });
    const json = await resp.json();
    if (!resp.ok || !json.ok) throw new Error(json.error || '保存失败');
    dirty = false; currentTile.mask_exists = true; renderTileList();
    updateStatus('已保存 · 棉花 ' + json.counts['1'] + ' · 玉米 ' + json.counts['2'] + ' · 忽略 ' + json.counts['255'], 'ok');
  } catch (err) { setError(err.message || String(err)); updateStatus('保存失败', 'warn'); }
  finally { btn.disabled = false; }
}
document.getElementById('saveBtn').onclick = saveMask;
window.addEventListener('keydown', (evt) => {
  if (evt.target && ['INPUT','TEXTAREA'].includes(evt.target.tagName)) return;
  if ((evt.ctrlKey || evt.metaKey) && evt.key.toLowerCase() === 's') { evt.preventDefault(); saveMask(); return; }
  if (evt.key === '1') setClass(1); else if (evt.key === '2') setClass(2); else if (evt.key === '3') setClass(255); else if (evt.key === '0') setClass(0);
  else if (evt.key === '[') setBrush(Math.max(1, Math.floor(brushSize / 2))); else if (evt.key === ']') setBrush(Math.min(8, Math.max(2, brushSize * 2)));
});
window.addEventListener('beforeunload', (evt) => { if (dirty) { evt.preventDefault(); evt.returnValue = ''; } });
(async function init() {
  try {
    const resp = await fetch('/api/tiles'); const j = await resp.json(); tiles = j.tiles || [];
    if (!tiles.length) throw new Error('没有找到试标瓦片清单，请先运行 M2-01 脚本。');
    renderTileList(); await loadTile(0);
  } catch (err) { setError(err.message || String(err)); updateStatus('初始化失败', 'warn'); }
})();
</script>
</body>
</html>
"""


def load_tile_map() -> Dict[str, Dict[str, str]]:
    if not TILE_MANIFEST.exists():
        raise RuntimeError("Tile manifest not found: %s" % TILE_MANIFEST)
    with TILE_MANIFEST.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise RuntimeError("Tile manifest is empty: %s" % TILE_MANIFEST)
    return {row["tile_id"]: row for row in rows}


def read_mask_or_default(mask_path: Path) -> Tuple[np.ndarray, bool]:
    if mask_path.exists():
        with Image.open(mask_path) as img:
            arr = np.asarray(img.convert("L"), dtype=np.uint8)
        if arr.shape != (SIZE, SIZE):
            raise ValueError("Mask shape must be %dx%d, got %s" % (SIZE, SIZE, arr.shape))
        return arr.copy(), True
    return np.zeros((SIZE, SIZE), dtype=np.uint8), False


def save_mask(mask_path: Path, arr: np.ndarray) -> None:
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="L").save(mask_path)


def update_manifest_status(manifest_path: Path, tile_id: str, status: str) -> None:
    if not manifest_path.exists():
        return
    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    for row in rows:
        if row.get("tile_id") == tile_id:
            row["review_status"] = status
            break
    with manifest_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def append_log(log_path: Path, event: Dict[str, Any]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


def create_app(mask_dir: Optional[Path] = None, label_manifest: Optional[Path] = None, log_path: Optional[Path] = None) -> Flask:
    app = Flask(__name__)
    mask_dir = Path(mask_dir).resolve() if mask_dir else DEFAULT_MASK_DIR
    label_manifest = Path(label_manifest).resolve() if label_manifest else (mask_dir / "manifest.csv")
    log_path = Path(log_path).resolve() if log_path else DEFAULT_LOG_PATH

    @app.route("/", methods=["GET"])
    def index() -> str:
        return render_template_string(HTML)

    @app.route("/api/tiles", methods=["GET"])
    def api_tiles() -> Any:
        tiles = []
        for row in load_tile_map().values():
            tile_id = row["tile_id"]
            tiles.append({
                "tile_id": tile_id,
                "patch_id": row.get("patch_id", ""),
                "split": row.get("split", ""),
                "grid_row": row.get("grid_row", ""),
                "grid_col": row.get("grid_col", ""),
                "rgb_url": "/api/tiles/%s/rgb" % tile_id,
                "ndvi_url": "/api/tiles/%s/ndvi" % tile_id,
                "mask_exists": (mask_dir / (tile_id + "_mask.png")).exists(),
            })
        return jsonify({"tiles": tiles})

    @app.route("/api/tiles/<tile_id>/rgb", methods=["GET"])
    def tile_rgb(tile_id: str) -> Any:
        row = load_tile_map().get(tile_id)
        if not row:
            abort(404)
        path = (REPO_ROOT / row["rgb_preview"]).resolve()
        if not path.exists():
            abort(404)
        return send_file(path, mimetype="image/png")

    @app.route("/api/tiles/<tile_id>/ndvi", methods=["GET"])
    def tile_ndvi(tile_id: str) -> Any:
        row = load_tile_map().get(tile_id)
        if not row:
            abort(404)
        path = (REPO_ROOT / row["ndvi_preview"]).resolve()
        if not path.exists():
            abort(404)
        return send_file(path, mimetype="image/png")

    @app.route("/api/tiles/<tile_id>/mask", methods=["GET"])
    def get_mask(tile_id: str) -> Any:
        if tile_id not in load_tile_map():
            abort(404)
        mask_path = mask_dir / (tile_id + "_mask.png")
        try:
            arr, exists = read_mask_or_default(mask_path)
        except Exception as exc:
            return jsonify({"tile_id": tile_id, "exists": False, "width": SIZE, "height": SIZE, "data_b64": "", "error": str(exc)}), 400
        return jsonify({
            "tile_id": tile_id,
            "exists": exists,
            "width": SIZE,
            "height": SIZE,
            "data_b64": base64.b64encode(arr.tobytes()).decode("ascii"),
        })

    @app.route("/api/tiles/<tile_id>/mask", methods=["POST"])
    def save_mask_api(tile_id: str) -> Any:
        tile_map = load_tile_map()
        row = tile_map.get(tile_id)
        if not row:
            abort(404)
        payload = request.get_json(silent=True) or {}
        raw_b64 = payload.get("data_b64", "")
        try:
            raw = base64.b64decode(raw_b64, validate=True)
        except Exception:
            return jsonify({"ok": False, "error": "invalid_base64"}), 400
        if len(raw) != SIZE * SIZE:
            return jsonify({"ok": False, "error": "mask must contain %d bytes" % (SIZE * SIZE)}), 400
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((SIZE, SIZE)).copy()
        values = set(int(v) for v in np.unique(arr))
        if not values.issubset(ALLOWED_VALUES):
            return jsonify({"ok": False, "error": "invalid mask values: %s" % sorted(values)}), 400
        mask_path = mask_dir / (tile_id + "_mask.png")
        try:
            save_mask(mask_path, arr)
            update_manifest_status(label_manifest, tile_id, "annotated")
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500
        counts = {str(v): int((arr == v).sum()) for v in sorted(ALLOWED_VALUES)}
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tile_id": tile_id,
            "patch_id": row.get("patch_id", ""),
            "split": row.get("split", ""),
            "event": "save",
            "elapsed_seconds": int(payload.get("elapsed_seconds") or 0),
            "counts": counts,
        }
        append_log(log_path, event)
        return jsonify({"ok": True, "tile_id": tile_id, "review_status": "annotated", "counts": counts, "pixels": SIZE * SIZE})

    return app


def main() -> int:
    parser = argparse.ArgumentParser(description="M2-02 pilot tile annotation helper")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    app = create_app()
    print("M2-02 annotator: http://%s:%d" % (args.host, args.port))
    app.run(host=args.host, port=args.port, debug=False, use_reloader=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())