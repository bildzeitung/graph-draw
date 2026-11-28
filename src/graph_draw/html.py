"""A self-contained interactive HTML viewer for 2D and 3D layouts.

The page embeds the positions and edges as JSON and draws them on a canvas
with no external scripts, so it opens offline. Drag to rotate (3D) or pan
(2D), scroll to zoom, double-click to reset. In 3D, nearer edges and vertices
are drawn darker, so depth reads without lighting.
"""

from __future__ import annotations

import json
from xml.sax.saxutils import escape

import numpy as np

from .config import RenderConfig
from .graph import LaidOutGraph

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  html, body { margin: 0; height: 100%; background: __BACKGROUND__; overflow: hidden; }
  canvas { display: block; width: 100vw; height: 100vh; cursor: grab; touch-action: none; }
  canvas:active { cursor: grabbing; }
  #info { position: fixed; left: 12px; bottom: 10px; font: 12px/1.4 system-ui, sans-serif;
          color: __LABEL__; opacity: 0.75; pointer-events: none; }
  #tip { position: fixed; font: 12px system-ui, sans-serif; color: __LABEL__; background: __BACKGROUND__;
         padding: 2px 6px; border-radius: 4px; box-shadow: 0 1px 4px #0003; pointer-events: none;
         display: none; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<div id="info"></div>
<div id="tip"></div>
<script>
const G = __DATA__;
const canvas = document.getElementById("c"), ctx = canvas.getContext("2d");
const info = document.getElementById("info"), tip = document.getElementById("tip");
const n = G.pos.length / G.dim, three = G.dim === 3;
info.textContent = `${n.toLocaleString()} vertices · ${(G.edges.length / 2).toLocaleString()} edges · ` +
  (three ? "drag to rotate (shift: pan)" : "drag to pan") + ", scroll to zoom, double-click to reset";
// Centre the layout and scale it to unit radius.
const P = new Float64Array(n * 3);
let mean = [0, 0, 0], radius = 1e-12;
for (let i = 0; i < n; i++) for (let d = 0; d < G.dim; d++) mean[d] += G.pos[i * G.dim + d] / n;
for (let i = 0; i < n; i++) {
  let r2 = 0;
  for (let d = 0; d < G.dim; d++) { const v = G.pos[i * G.dim + d] - mean[d]; P[i * 3 + d] = v; r2 += v * v; }
  radius = Math.max(radius, Math.sqrt(r2));
}
for (let k = 0; k < P.length; k++) P[k] /= radius;
let yaw, pitch, zoom, panX, panY;
function reset() { yaw = three ? 0.6 : 0; pitch = three ? -0.4 : 0; zoom = 1; panX = 0; panY = 0; draw(); }
const X = new Float64Array(n), Y = new Float64Array(n), Z = new Float64Array(n);
function project() {
  const w = canvas.width, h = canvas.height, s = 0.46 * Math.min(w, h) * zoom;
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  for (let i = 0; i < n; i++) {
    const x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2];
    const x1 = cy * x + sy * z, z1 = -sy * x + cy * z;
    const y2 = cp * y - sp * z1, z2 = sp * y + cp * z1;
    X[i] = w / 2 + panX + s * x1; Y[i] = h / 2 + panY - s * y2; Z[i] = z2;
  }
}
const BANDS = 4;
function draw() {
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(innerWidth * dpr); canvas.height = Math.round(innerHeight * dpr);
  ctx.fillStyle = G.background; ctx.fillRect(0, 0, canvas.width, canvas.height);
  project();
  // Far to near, in depth bands: nearer bands are more opaque.
  const band = z => three ? Math.min(BANDS - 1, Math.floor((z + 1) / 2 * BANDS)) : BANDS - 1;
  const alpha = b => G.edgeOpacity * (three ? 0.25 + 0.75 * (b + 1) / BANDS : 1);
  ctx.lineWidth = G.edgeWidth * dpr; ctx.strokeStyle = G.edgeColor; ctx.lineCap = "round";
  for (let b = 0; b < BANDS; b++) {
    ctx.globalAlpha = alpha(b); ctx.beginPath();
    for (let k = 0; k < G.edges.length; k += 2) {
      const i = G.edges[k], j = G.edges[k + 1];
      if (band((Z[i] + Z[j]) / 2) !== b) continue;
      ctx.moveTo(X[i], Y[i]); ctx.lineTo(X[j], Y[j]);
    }
    ctx.stroke();
  }
  if (G.nodeRadius > 0) {
    const r = G.nodeRadius * dpr;
    ctx.fillStyle = G.nodeColor;
    for (let b = 0; b < BANDS; b++) {
      ctx.globalAlpha = three ? 0.35 + 0.65 * (b + 1) / BANDS : 1; ctx.beginPath();
      for (let i = 0; i < n; i++) {
        if (band(Z[i]) !== b) continue;
        ctx.moveTo(X[i] + r, Y[i]); ctx.arc(X[i], Y[i], r, 0, 2 * Math.PI);
      }
      ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
}
let drag = null;
canvas.addEventListener("pointerdown", e => {
  drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener("pointerup", () => { drag = null; });
canvas.addEventListener("pointermove", e => {
  if (drag) {
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y, dpr = window.devicePixelRatio || 1;
    drag = { x: e.clientX, y: e.clientY };
    if (three && !e.shiftKey) {
      yaw += dx * 0.008; pitch = Math.max(-1.57, Math.min(1.57, pitch + dy * 0.008));
    }
    else { panX += dx * dpr; panY += dy * dpr; }
    tip.style.display = "none"; draw(); return;
  }
  // Nearest vertex under the pointer, if any, labels itself.
  const dpr = window.devicePixelRatio || 1, mx = e.clientX * dpr, my = e.clientY * dpr;
  let best = -1, bd = (8 * dpr) ** 2;
  for (let i = 0; i < n; i++) {
    const d = (X[i] - mx) ** 2 + (Y[i] - my) ** 2;
    if (d < bd) { bd = d; best = i; }
  }
  if (best < 0) { tip.style.display = "none"; return; }
  tip.textContent = G.labels[best]; tip.style.display = "block";
  tip.style.left = (e.clientX + 12) + "px"; tip.style.top = (e.clientY + 12) + "px";
});
canvas.addEventListener("wheel", e => {
  e.preventDefault();
  const f = Math.exp(-e.deltaY * 0.0015), dpr = window.devicePixelRatio || 1;
  const mx = e.clientX * dpr - canvas.width / 2 - panX, my = e.clientY * dpr - canvas.height / 2 - panY;
  panX -= mx * (f - 1); panY -= my * (f - 1); zoom *= f; draw();
}, { passive: false });
canvas.addEventListener("dblclick", reset);
addEventListener("resize", draw);
reset();
</script>
</body>
</html>
"""


def _significant(values: np.ndarray, digits: int = 5) -> list[float]:
    """Values rounded to about ``digits`` significant figures of the layout's extent."""
    extent = float(np.abs(values).max()) if values.size else 1.0
    decimals = max(0, digits - 1 - int(np.floor(np.log10(extent)))) if extent > 0 else 0
    out: list[float] = np.round(values, decimals).ravel().tolist()
    return out


def render_html(g: LaidOutGraph, cfg: RenderConfig, title: str = "graph-draw") -> str:
    """An interactive page for a 2D or 3D layout, using the render colours and sizes."""
    pos = np.asarray(g.positions, dtype=np.float64)
    dim = int(pos.shape[1]) if pos.ndim == 2 else 2
    data = {
        "dim": dim,
        "pos": _significant(pos),
        "edges": np.asarray(g.edges, dtype=np.int64).ravel().tolist(),
        "labels": g.labels,
        "background": cfg.background,
        "edgeColor": cfg.edge_stroke,
        "edgeWidth": cfg.edge_width,
        "edgeOpacity": cfg.edge_opacity,
        "nodeColor": cfg.node_fill,
        "nodeRadius": cfg.node_radius,
    }
    # "</" can't appear inside the script element; JSON allows "<\\/".
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return (
        _PAGE.replace("__TITLE__", escape(title))
        .replace("__BACKGROUND__", cfg.background)
        .replace("__LABEL__", cfg.label_color)
        .replace("__DATA__", blob)
    )
