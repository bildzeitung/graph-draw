"""SVG rendering of a laid-out graph."""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

import numpy as np

from .config import RenderConfig
from .graph import LaidOutGraph


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def render_svg(g: LaidOutGraph, cfg: RenderConfig) -> str:
    w, h, m = cfg.width, cfg.height, cfg.margin
    pos = g.positions
    out: list[str] = []
    half = None if g.sizes is None else 0.5 * np.asarray(g.sizes, dtype=np.float64)[:, :2]

    if len(pos):
        lo = pos.min(axis=0) if half is None else (pos - half).min(axis=0)
        hi = pos.max(axis=0) if half is None else (pos + half).max(axis=0)
        span = hi - lo
        if half is not None:
            # Boxes are drawn at their own size (labels must fit them), so the picture fits the drawing.
            w, h = float(span[0]) + 2 * m, float(span[1]) + 2 * m
        avail = np.array([w - 2 * m, h - 2 * m])
        nonzero = span > 1e-12
        scale = (
            1.0
            if half is not None
            else float(np.min(avail[nonzero] / span[nonzero]))
            if nonzero.any()
            else 1.0
        )
        # Centre the drawing; flip y so the layout's +y points up.
        offset = (avail - span * scale) / 2 + m
        xy = np.empty_like(pos)
        xy[:, 0] = (pos[:, 0] - lo[0]) * scale + offset[0]
        xy[:, 1] = h - ((pos[:, 1] - lo[1]) * scale + offset[1])
    else:
        xy = pos
        scale = 1.0

    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(w)}" height="{_fmt(h)}" '
        f'viewBox="0 0 {_fmt(w)} {_fmt(h)}">'
    )
    out.append(f'<rect width="100%" height="100%" fill={quoteattr(cfg.background)}/>')

    # Edges
    out.append(
        f'<g stroke={quoteattr(cfg.edge_stroke)} stroke-width="{_fmt(cfg.edge_width)}" '
        f'stroke-opacity="{_fmt(cfg.edge_opacity)}" stroke-linecap="round">'
    )
    for i, j in g.edges.tolist():
        (x1, y1), (x2, y2) = xy[i], xy[j]
        out.append(f'<line x1="{_fmt(x1)}" y1="{_fmt(y1)}" x2="{_fmt(x2)}" y2="{_fmt(y2)}"/>')
    out.append("</g>")

    if half is not None:
        return "\n".join([*out, *_boxes(xy, half * scale, g, cfg), "</svg>"]) + "\n"

    # Nodes
    if cfg.node_radius > 0:
        out.append(
            f"<g fill={quoteattr(cfg.node_fill)} stroke={quoteattr(cfg.node_stroke)} "
            f'stroke-width="{_fmt(cfg.node_stroke_width)}">'
        )
        r = _fmt(cfg.node_radius)
        for (x, y), nid in zip(xy.tolist(), g.node_ids, strict=True):
            out.append(f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="{r}"><title>{escape(nid)}</title></circle>')
        out.append("</g>")

    # Labels
    if cfg.labels:
        out.append(
            f'<g font-family={quoteattr(cfg.font_family)} font-size="{_fmt(cfg.font_size)}" '
            f"fill={quoteattr(cfg.label_color)}>"
        )
        dx = cfg.node_radius + 2
        for (x, y), label in zip(xy.tolist(), g.labels, strict=True):
            out.append(f'<text x="{_fmt(x + dx)}" y="{_fmt(y - dx)}">{escape(label)}</text>')
        out.append("</g>")

    out.append("</svg>")
    return "\n".join(out) + "\n"


def _boxes(xy: np.ndarray, half: np.ndarray, g: LaidOutGraph, cfg: RenderConfig) -> list[str]:
    """Vertices drawn as their boxes, labels centred inside (a layout with sizes, in render units)."""
    out = [
        f"<g fill={quoteattr(cfg.box_fill)} stroke={quoteattr(cfg.box_stroke)} "
        f'stroke-width="{_fmt(max(cfg.node_stroke_width, 1.0))}">'
    ]
    for (x, y), (hx, hy), nid in zip(xy.tolist(), half.tolist(), g.node_ids, strict=True):
        out.append(
            f'<rect x="{_fmt(x - hx)}" y="{_fmt(y - hy)}" width="{_fmt(2 * hx)}" height="{_fmt(2 * hy)}" '
            f'rx="{_fmt(min(hx, hy) * 0.2)}"><title>{escape(nid)}</title></rect>'
        )
    out.append("</g>")
    if cfg.labels:
        out.append(
            f'<g font-family={quoteattr(cfg.font_family)} font-size="{_fmt(cfg.font_size)}" '
            f'fill={quoteattr(cfg.label_color)} text-anchor="middle" dominant-baseline="central">'
        )
        for (x, y), label in zip(xy.tolist(), g.labels, strict=True):
            out.append(f'<text x="{_fmt(x)}" y="{_fmt(y)}">{escape(label)}</text>')
        out.append("</g>")
    return out
