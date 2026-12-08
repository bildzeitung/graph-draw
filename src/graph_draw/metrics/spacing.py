"""Spacing: how much room boxes have along an axis and across it.

A drawing can be roomy overall and still cramped along one axis: a layered drawing squeezed
between its layers, or a flow so flattened that siblings touch side by side. This measures the
white space between neighbouring boxes, separately along a given axis and across it, in a
unit that doesn't depend on the drawing's scale.

* **Neighbours** are the pairs of vertex centres joined in the Delaunay triangulation, the
  boxes with nothing between them.
* Each pair is **along** the axis if its centres are further apart along it than across it,
  else **across**.
* Its **gap** is the white space between the two boxes on that side: the centres' distance
  along the pair's axis less the boxes' half-extents on it, and 0 if they overlap there.
* Gaps are in **line heights**, the median of each box's shorter side, so a gap of 1 is room
  for one more line of text. Without sizes, vertices are points, and the unit is the median
  distance between neighbours.

The summary is the median gap along and across, and their ratio ``balance`` = across / along:
above 1, boxes are packed more tightly along the axis than across it; below 1, the other way.
``fill`` is the share of the boxes' bounding box the boxes cover. Nothing here depends on the
drawing's position or scale, and with the axis turned with it, on its rotation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .registry import Drawing, MetricResult, register_metric


@dataclass(frozen=True)
class Spacing:
    along: float
    """Median gap between neighbours along the axis, in line heights."""
    across: float
    """Median gap between neighbours across the axis, in line heights."""
    balance: float
    """across / along: above 1, boxes are packed more tightly along the axis than across it."""
    share_along: float
    """Share of neighbour pairs that lie along the axis."""
    fill: float
    """Total box area over the boxes' bounding box area, 0-1 (if boxes don't overlap)."""
    axis: float
    """The axis used, in radians."""
    unit: float
    """The line height, in drawing units."""


def principal_axis(positions: np.ndarray) -> float:
    """The direction of the positions' widest spread, in radians (0 for fewer than 2)."""
    p = np.asarray(positions, dtype=float)[:, :2]
    if len(p) < 2:
        return 0.0
    w, v = np.linalg.eigh(np.cov(p.T))
    a = v[:, int(np.argmax(w))]
    return float(math.atan2(a[1], a[0]))


def neighbour_pairs(positions: np.ndarray) -> np.ndarray:
    """Delaunay edges ``(k, 2)``; for collinear or too few points, consecutive points on a line."""
    p = np.asarray(positions, dtype=float)[:, :2]
    n = len(p)
    if n < 2:
        return np.empty((0, 2), dtype=np.int64)
    if n >= 3:
        from scipy.spatial import Delaunay, QhullError

        try:
            tri = Delaunay(p)
        except QhullError:  # collinear or coincident
            pass
        else:
            s = tri.simplices
            e = np.vstack([s[:, [0, 1]], s[:, [1, 2]], s[:, [0, 2]]])
            return np.unique(np.sort(e, axis=1), axis=0).astype(np.int64)
    order = np.lexsort((p[:, 1], p[:, 0]))
    return np.c_[order[:-1], order[1:]].astype(np.int64)


def spacing(
    positions: np.ndarray,
    sizes: np.ndarray | None = None,
    axis: float | None = None,
) -> Spacing:
    """Gaps between neighbouring boxes along ``axis`` (radians; default the widest spread) and
    across it. ``sizes`` are each box's full width and height, ``(n, 2)``, centred on its vertex.
    """
    p = np.asarray(positions, dtype=float)[:, :2]
    n = len(p)
    size = np.zeros((n, 2)) if sizes is None else np.asarray(sizes, dtype=float).reshape(n, 2)
    theta = principal_axis(p) if axis is None else float(axis)
    pairs = neighbour_pairs(p)
    if not len(pairs):
        return Spacing(math.nan, math.nan, math.nan, math.nan, math.nan, theta, math.nan)
    a = np.array([math.cos(theta), math.sin(theta)])
    b = np.array([-a[1], a[0]])
    d = p[pairs[:, 1]] - p[pairs[:, 0]]
    da, db = np.abs(d @ a), np.abs(d @ b)
    # a box's full extent along a unit direction u is |u_x| w + |u_y| h
    ext_a = size @ np.abs(a)
    ext_b = size @ np.abs(b)
    half_a = 0.5 * (ext_a[pairs[:, 0]] + ext_a[pairs[:, 1]])
    half_b = 0.5 * (ext_b[pairs[:, 0]] + ext_b[pairs[:, 1]])
    is_along = da >= db
    gap = np.where(is_along, np.maximum(da - half_a, 0.0), np.maximum(db - half_b, 0.0))
    if sizes is not None and float(np.max(np.min(size, axis=1))) > 0:
        unit = float(np.median(size.min(axis=1)))
    else:
        unit = float(np.median(np.hypot(d[:, 0], d[:, 1])))
    unit = unit if unit > 0 else 1.0
    gap = gap / unit
    along = float(np.median(gap[is_along])) if is_along.any() else math.nan
    across = float(np.median(gap[~is_along])) if (~is_along).any() else math.nan
    if along > 0:
        balance = across / along
    elif across > 0:
        balance = math.inf
    else:
        balance = math.nan
    lo = (p - size / 2).min(axis=0)
    hi = (p + size / 2).max(axis=0)
    box = float(np.prod(hi - lo))
    fill = float(np.prod(size, axis=1).sum() / box) if box > 0 else math.nan
    return Spacing(along, across, balance, float(is_along.mean()), fill, theta, unit)


# --------------------------------------------------------------------------- registered metric


@register_metric(
    "spacing_imbalance",
    "|log2| of the median gap between neighbouring boxes across the widest spread over the gap "
    "along it: 0 is even, 1 is twice as tight one way (uses the drawing's sizes if it has them)",
)
def spacing_metric(drawing: Drawing, axis: float | None = None) -> MetricResult:
    s = spacing(drawing.positions, getattr(drawing, "sizes", None), axis)
    value = abs(math.log2(s.balance)) if 0 < s.balance < math.inf else math.inf
    return MetricResult(
        value=value,
        details={
            "balance": s.balance,
            "along": s.along,
            "across": s.across,
            "share_along": s.share_along,
            "fill": s.fill,
            "axis_deg": math.degrees(s.axis),
        },
    )
