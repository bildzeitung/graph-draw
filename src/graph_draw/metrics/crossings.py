"""Edge-crossing metrics.

A *crossing* is a pair of edges whose interiors meet at a single point. Edges
that only share a vertex do not cross, and touching or collinear-overlapping
edges are not counted either. This is the usual definition, and matches what
the thesis measured with CGAL's sweep-line ``compute_intersection_points``,
except that CGAL counts distinct crossing *points*: three edges through one
point are one point but three crossing pairs. ``distinct_points=True`` gives
the CGAL-style count.

Counting uses a uniform grid (:mod:`._grid`) so that only nearby edges are
tested, and each crossing is attributed to the one cell containing its
crossing point. With Numba installed (the ``fast`` extra) the cells are
processed in parallel; otherwise a vectorised NumPy implementation is used.
"""

from __future__ import annotations

from typing import Any, Literal

import numpy as np

from ._grid import SegmentGrid, build_grid
from .registry import Drawing, MetricResult, register_metric

Backend = Literal["auto", "numba", "numpy"]

_PAIR_BUDGET = 1 << 22  # candidate pairs per NumPy chunk


def numba_available() -> bool:
    try:
        from . import _crossings_numba  # noqa: F401
    except ImportError:
        return False
    return True


def _use_numba(backend: Backend) -> bool:
    if backend == "numpy":
        return False
    available = numba_available()
    if backend == "numba" and not available:
        raise RuntimeError(
            "backend='numba' requested but Numba is not installed; install the 'fast' extra "
            "(uv sync --extra fast, or uv tool install '.[fast]')"
        )
    return available


def _grid_args(g: SegmentGrid) -> tuple[Any, ...]:
    return (
        g.px, g.py, g.qx, g.qy, g.u, g.v, g.lox, g.loy, g.hix, g.hiy,
        g.x0, g.y0, g.cell, g.nx, g.cell_start, g.cell_segs,
    )  # fmt: skip


# --------------------------------------------------------------------------- NumPy implementation


def _pair_crossings(g: SegmentGrid, i: np.ndarray, j: np.ndarray):
    """Vectorised crossing test for segment pairs (i, j), i < j.

    Returns (crosses, x, y, kx, ky): a mask, the crossing points, and the cell
    each crossing is attributed to (only meaningful where ``crosses``).
    """
    shared = (g.u[i] == g.u[j]) | (g.u[i] == g.v[j]) | (g.v[i] == g.u[j]) | (g.v[i] == g.v[j])
    rx = g.qx[i] - g.px[i]
    ry = g.qy[i] - g.py[i]
    sx = g.qx[j] - g.px[j]
    sy = g.qy[j] - g.py[j]
    d1 = rx * (g.py[j] - g.py[i]) - ry * (g.px[j] - g.px[i])
    d2 = rx * (g.qy[j] - g.py[i]) - ry * (g.qx[j] - g.px[i])
    d3 = sx * (g.py[i] - g.py[j]) - sy * (g.px[i] - g.px[j])
    d4 = sx * (g.qy[i] - g.py[j]) - sy * (g.qx[i] - g.px[j])
    crosses = ~shared & (((d1 > 0) & (d2 < 0)) | ((d1 < 0) & (d2 > 0)))
    crosses &= ((d3 > 0) & (d4 < 0)) | ((d3 < 0) & (d4 > 0))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(crosses, d3 / np.where(crosses, d3 - d4, 1.0), 0.0)
    x = g.px[i] + t * rx
    y = g.py[i] + t * ry
    kx = np.floor((x - g.x0) / g.cell).astype(np.int64)
    ky = np.floor((y - g.y0) / g.cell).astype(np.int64)
    kx = np.minimum(np.maximum(kx, np.maximum(g.lox[i], g.lox[j])), np.minimum(g.hix[i], g.hix[j]))
    ky = np.minimum(np.maximum(ky, np.maximum(g.loy[i], g.loy[j])), np.minimum(g.hiy[i], g.hiy[j]))
    return crosses, x, y, kx, ky


def _cell_pairs(g: SegmentGrid):
    """Yield chunks (i, j, cell) of all segment pairs sharing a cell, with i < j."""
    sizes = np.diff(g.cell_start)
    entry_cell = np.repeat(np.arange(len(sizes), dtype=np.int64), sizes)
    entry_end = g.cell_start[1:][entry_cell]
    partners = entry_end - np.arange(len(entry_cell), dtype=np.int64) - 1  # later entries in the same cell
    cum = np.cumsum(partners)
    start = 0
    while start < len(partners):
        base = cum[start - 1] if start else 0
        stop = int(np.searchsorted(cum, base + _PAIR_BUDGET, side="right"))
        stop = max(stop, start + 1)
        r = partners[start:stop]
        n_pairs = int(r.sum())
        if n_pairs:
            first = np.repeat(np.arange(start, stop, dtype=np.int64), r)
            offset = np.arange(n_pairs, dtype=np.int64) - np.repeat(np.cumsum(r) - r, r)
            second = first + 1 + offset
            yield g.cell_segs[first], g.cell_segs[second], entry_cell[first]
        start = stop


def _count_numpy(g: SegmentGrid, distinct_points: bool) -> int:
    total = 0
    point_keys = []
    # Merge only points that differ by floating-point rounding: genuinely
    # distinct crossings can lie much closer together than a grid cell.
    tol = 1e-12 * g.cell * max(g.nx, g.ny)
    for i, j, c in _cell_pairs(g):
        crosses, x, y, kx, ky = _pair_crossings(g, i, j)
        here = crosses & (kx == c % g.nx) & (ky == c // g.nx)
        if distinct_points:
            # Crossings at the same point are attributed to the same cell, so
            # duplicates can be found by quantising the point within each cell.
            point_keys.append(np.column_stack([c[here], np.round(x[here] / tol), np.round(y[here] / tol)]))
        else:
            total += int(here.sum())
    if distinct_points:
        if not point_keys:
            return 0
        keys = np.concatenate(point_keys)
        return len(np.unique(keys, axis=0)) if len(keys) else 0
    return total


def _count_for_segments_numpy(g: SegmentGrid, which: np.ndarray) -> np.ndarray:
    out = np.zeros(len(which), dtype=np.int64)
    for s, i in enumerate(which.tolist()):
        cxs = np.arange(g.lox[i], g.hix[i] + 1)
        cys = np.arange(g.loy[i], g.hiy[i] + 1)
        cells = (cys[:, None] * g.nx + cxs[None, :]).ravel()
        lengths = g.cell_start[cells + 1] - g.cell_start[cells]
        idx = np.repeat(g.cell_start[cells], lengths) + (
            np.arange(lengths.sum()) - np.repeat(np.cumsum(lengths) - lengths, lengths)
        )
        j = g.cell_segs[idx]
        cell_of = np.repeat(cells, lengths)
        keep = j != i
        j, cell_of = j[keep], cell_of[keep]
        a = np.minimum(i, j)
        b = np.maximum(i, j)
        crosses, _, _, kx, ky = _pair_crossings(g, a, b)
        out[s] = int((crosses & (kx == cell_of % g.nx) & (ky == cell_of // g.nx)).sum())
    return out


# --------------------------------------------------------------------------- public API


def count_crossings(
    positions: np.ndarray,
    edges: np.ndarray,
    *,
    distinct_points: bool = False,
    backend: Backend = "auto",
) -> int:
    """Exact number of edge crossings in a straight-line drawing.

    With ``distinct_points=True``, crossings at the same point (to within
    1e-12 of the drawing's extent, i.e. floating-point rounding) count once,
    as in CGAL's ``compute_intersection_points``.
    That mode always uses the NumPy implementation.
    """
    g = build_grid(positions, edges)
    if g.m < 2:
        return 0
    if not distinct_points and _use_numba(backend):
        from . import _crossings_numba

        return int(_crossings_numba.count_all(*_grid_args(g)))
    return _count_numpy(g, distinct_points)


def crossings_per_segment(
    positions: np.ndarray, edges: np.ndarray, which: np.ndarray, *, backend: Backend = "auto"
) -> np.ndarray:
    """Number of crossings of each edge in ``which`` (edge indices) with all other edges."""
    g = build_grid(positions, edges)
    which = np.asarray(which, dtype=np.int64)
    if _use_numba(backend):
        from . import _crossings_numba

        return _crossings_numba.count_for_segments(*_grid_args(g), which)
    return _count_for_segments_numpy(g, which)


def estimate_crossings(
    positions: np.ndarray,
    edges: np.ndarray,
    *,
    samples: int = 2000,
    rng: np.random.Generator | None = None,
    backend: Backend = "auto",
) -> tuple[float, float]:
    """Estimate the crossing count from a random sample of edges.

    Counts the crossings of ``samples`` randomly chosen edges exactly and
    scales up: each crossing involves two edges, so the estimate is
    ``m * mean(per-edge count) / 2``. Returns (estimate, standard error); the
    error includes the finite-population correction and is 0 when every edge
    is sampled.

    Sampling edges rather than edge pairs keeps the relative error reasonable
    even when crossings are rare among all pairs.
    """
    m = len(edges)
    if m < 2:
        return 0.0, 0.0
    rng = rng or np.random.default_rng()
    k = min(samples, m)
    which = rng.choice(m, size=k, replace=False)
    c = crossings_per_segment(positions, edges, which, backend=backend).astype(np.float64)
    estimate = m * c.mean() / 2.0
    if k == m or k < 2:
        return float(estimate), 0.0
    stderr = m / 2.0 * c.std(ddof=1) / np.sqrt(k) * np.sqrt(1.0 - k / m)
    return float(estimate), float(stderr)


def brute_force_crossings(positions: np.ndarray, edges: np.ndarray) -> int:
    """Reference O(m^2) count with the same definition. For testing and tiny graphs."""
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    pos = np.asarray(positions, dtype=np.float64)
    m = len(edges)
    p, q = pos[edges[:, 0]], pos[edges[:, 1]]
    total = 0
    for i in range(m - 1):
        j = np.arange(i + 1, m)
        shared = np.isin(edges[j], edges[i]).any(axis=1)
        r = q[i] - p[i]
        s = q[j] - p[j]
        d1 = r[0] * (p[j, 1] - p[i, 1]) - r[1] * (p[j, 0] - p[i, 0])
        d2 = r[0] * (q[j, 1] - p[i, 1]) - r[1] * (q[j, 0] - p[i, 0])
        d3 = s[:, 0] * (p[i, 1] - p[j, 1]) - s[:, 1] * (p[i, 0] - p[j, 0])
        d4 = s[:, 0] * (q[i, 1] - p[j, 1]) - s[:, 1] * (q[i, 0] - p[j, 0])
        crosses = (d1 * d2 < 0) & (d3 * d4 < 0) & ~shared
        total += int(crosses.sum())
    return total


# --------------------------------------------------------------------------- registered metrics


@register_metric("crossings", "Exact number of edge crossings (details: per_edge = crossings / |E|)")
def crossings_metric(drawing: Drawing, *, backend: Backend = "auto") -> MetricResult:
    n = count_crossings(drawing.positions, drawing.edges, backend=backend)
    m = max(len(drawing.edges), 1)
    return MetricResult(value=float(n), details={"per_edge": n / m})


@register_metric(
    "crossing_points",
    "Number of distinct crossing points, as counted by CGAL's sweep line (the thesis's measure)",
)
def crossing_points_metric(drawing: Drawing) -> MetricResult:
    n = count_crossings(drawing.positions, drawing.edges, distinct_points=True)
    m = max(len(drawing.edges), 1)
    return MetricResult(value=float(n), details={"per_edge": n / m})


@register_metric(
    "crossings_estimate",
    "Edge-sampled estimate of the crossing count, with standard error (options: samples, seed)",
)
def crossings_estimate_metric(
    drawing: Drawing, *, samples: int = 2000, seed: int | None = None, backend: Backend = "auto"
) -> MetricResult:
    est, err = estimate_crossings(
        drawing.positions, drawing.edges, samples=samples, rng=np.random.default_rng(seed), backend=backend
    )
    m = max(len(drawing.edges), 1)
    return MetricResult(value=est, stderr=err, details={"per_edge": est / m})
