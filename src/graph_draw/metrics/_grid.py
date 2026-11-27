"""A uniform grid over the segments of a drawing, for local geometric queries.

Each segment is registered in every cell its bounding box overlaps. Two
segments can only cross inside a cell where both are registered, so a metric
only needs to test pairs that share a cell. The cell size adapts to the
drawing: it starts near the typical segment length and grows until the total
number of (cell, segment) entries stays within a small multiple of the
segment count.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_MAX_CELLS_PER_AXIS = 1 << 15
_MAX_ENTRIES_PER_SEGMENT = 8.0


@dataclass(frozen=True)
class SegmentGrid:
    px: np.ndarray
    """``(m,)`` x of each segment's first endpoint (likewise py, qx, qy)."""
    py: np.ndarray
    qx: np.ndarray
    qy: np.ndarray
    u: np.ndarray
    """``(m,)`` vertex index of each segment's first endpoint."""
    v: np.ndarray
    """``(m,)`` vertex index of each segment's second endpoint."""
    x0: float
    """Grid origin."""
    y0: float
    cell: float
    """Cell side length."""
    nx: int
    """Number of cells along x."""
    ny: int
    lox: np.ndarray
    """``(m,)`` first cell column of each segment's bounding box (likewise loy, hix, hiy)."""
    loy: np.ndarray
    hix: np.ndarray
    hiy: np.ndarray
    cell_start: np.ndarray
    """``(nx*ny + 1,)`` offsets into ``cell_segs``; cell c holds cell_segs[start[c]:start[c+1]]."""
    cell_segs: np.ndarray
    """Segment indices grouped by cell (cell id = iy * nx + ix), ascending within each cell."""

    @property
    def m(self) -> int:
        return len(self.px)


def build_grid(positions: np.ndarray, edges: np.ndarray) -> SegmentGrid:
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    pos = np.asarray(positions, dtype=np.float64)
    m = len(edges)
    p = pos[edges[:, 0]]
    q = pos[edges[:, 1]]
    mins = np.minimum(p, q)
    maxs = np.maximum(p, q)

    if m == 0:
        origin = np.zeros(2)
        span = np.ones(2)
    else:
        origin = mins.min(axis=0)
        span = np.maximum(maxs.max(axis=0) - origin, 1e-12)

    sides = (maxs - mins).max(axis=1) if m else np.zeros(0)
    typical = float(np.median(sides)) if m else 1.0
    cell = max(
        typical,
        float(np.max(span)) / _MAX_CELLS_PER_AXIS,
        float(np.sqrt(span[0] * span[1] / (4 * m + 16))),
        1e-12,
    )
    for _ in range(64):
        n_cells = np.minimum(np.floor(span / cell).astype(np.int64) + 1, _MAX_CELLS_PER_AXIS)
        lo = np.clip(np.floor((mins - origin) / cell).astype(np.int64), 0, n_cells - 1)
        hi = np.clip(np.floor((maxs - origin) / cell).astype(np.int64), 0, n_cells - 1)
        counts = (hi - lo + 1).prod(axis=1)
        total = int(counts.sum())
        if total <= _MAX_ENTRIES_PER_SEGMENT * max(m, 1):
            break
        cell *= 1.25
    nx, ny = int(n_cells[0]), int(n_cells[1])

    # Enumerate every (cell, segment) entry.
    seg = np.repeat(np.arange(m, dtype=np.int64), counts)
    first = np.repeat(np.cumsum(counts) - counts, counts)
    k = np.arange(total, dtype=np.int64) - first
    width = (hi[:, 0] - lo[:, 0] + 1)[seg]
    ix = lo[seg, 0] + k % width
    iy = lo[seg, 1] + k // width
    cell_id = iy * nx + ix
    order = np.lexsort((seg, cell_id))
    cell_segs = seg[order]
    cell_start = np.zeros(nx * ny + 1, dtype=np.int64)
    np.cumsum(np.bincount(cell_id, minlength=nx * ny), out=cell_start[1:])

    return SegmentGrid(
        px=np.ascontiguousarray(p[:, 0]),
        py=np.ascontiguousarray(p[:, 1]),
        qx=np.ascontiguousarray(q[:, 0]),
        qy=np.ascontiguousarray(q[:, 1]),
        u=np.ascontiguousarray(edges[:, 0]),
        v=np.ascontiguousarray(edges[:, 1]),
        x0=float(origin[0]),
        y0=float(origin[1]),
        cell=cell,
        nx=nx,
        ny=ny,
        lox=np.ascontiguousarray(lo[:, 0]),
        loy=np.ascontiguousarray(lo[:, 1]),
        hix=np.ascontiguousarray(hi[:, 0]),
        hiy=np.ascontiguousarray(hi[:, 1]),
        cell_start=cell_start,
        cell_segs=cell_segs,
    )
