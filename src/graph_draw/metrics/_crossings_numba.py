"""Parallel Numba kernels for crossing counts. Imported only when Numba is installed.

The rules match the NumPy implementation in :mod:`.crossings` exactly:

* a crossing is a pair of segments whose interiors meet at a single point, so
  segments sharing a vertex, touching or collinear segments don't count;
* each crossing is counted only in the grid cell containing the crossing
  point, clamped to the cells both segments are registered in, so a pair that
  shares several cells is still counted once.
"""

from __future__ import annotations

import math

import numpy as np
from numba import njit, prange


@njit(cache=True, inline="always")
def _crossing_cell(px, py, qx, qy, u, v, lox, loy, hix, hiy, x0, y0, cell, i, j):
    """Cell (kx, ky) holding the crossing of segments i and j, or (-1, -1) if they don't cross."""
    if u[i] == u[j] or u[i] == v[j] or v[i] == u[j] or v[i] == v[j]:
        return -1, -1
    rx = qx[i] - px[i]
    ry = qy[i] - py[i]
    sx = qx[j] - px[j]
    sy = qy[j] - py[j]
    d1 = rx * (py[j] - py[i]) - ry * (px[j] - px[i])
    d2 = rx * (qy[j] - py[i]) - ry * (qx[j] - px[i])
    if not ((d1 > 0.0 and d2 < 0.0) or (d1 < 0.0 and d2 > 0.0)):
        return -1, -1
    d3 = sx * (py[i] - py[j]) - sy * (px[i] - px[j])
    d4 = sx * (qy[i] - py[j]) - sy * (qx[i] - px[j])
    if not ((d3 > 0.0 and d4 < 0.0) or (d3 < 0.0 and d4 > 0.0)):
        return -1, -1
    t = d3 / (d3 - d4)
    x = px[i] + t * rx
    y = py[i] + t * ry
    kx = math.floor((x - x0) / cell)
    ky = math.floor((y - y0) / cell)
    kx = min(max(kx, max(lox[i], lox[j])), min(hix[i], hix[j]))
    ky = min(max(ky, max(loy[i], loy[j])), min(hiy[i], hiy[j]))
    return kx, ky


@njit(parallel=True, cache=True)
def count_all(px, py, qx, qy, u, v, lox, loy, hix, hiy, x0, y0, cell, nx, cell_start, cell_segs):
    n_cells = len(cell_start) - 1
    per_cell = np.zeros(n_cells, dtype=np.int64)  # one slot per cell: no shared reduction
    for c in prange(n_cells):
        a0 = cell_start[c]
        a1 = cell_start[c + 1]
        cx = c % nx
        cy = c // nx
        local = 0
        for ia in range(a0, a1):
            i = cell_segs[ia]
            for ib in range(ia + 1, a1):
                j = cell_segs[ib]
                kx, ky = _crossing_cell(px, py, qx, qy, u, v, lox, loy, hix, hiy, x0, y0, cell, i, j)
                if kx == cx and ky == cy:
                    local += 1
        per_cell[c] = local
    return per_cell.sum()


@njit(parallel=True, cache=True)
def count_for_segments(
    px, py, qx, qy, u, v, lox, loy, hix, hiy, x0, y0, cell, nx, cell_start, cell_segs, which
):
    """Number of crossings of each segment in ``which`` with every other segment."""
    out = np.zeros(len(which), dtype=np.int64)
    for s in prange(len(which)):
        i = which[s]
        local = 0
        for cy in range(loy[i], hiy[i] + 1):
            for cx in range(lox[i], hix[i] + 1):
                c = cy * nx + cx
                for ib in range(cell_start[c], cell_start[c + 1]):
                    j = cell_segs[ib]
                    if j == i:
                        continue
                    a = min(i, j)  # same evaluation order as count_all, so the
                    b = max(i, j)  # crossing point lands in the same cell
                    kx, ky = _crossing_cell(px, py, qx, qy, u, v, lox, loy, hix, hiy, x0, y0, cell, a, b)
                    if kx == cx and ky == cy:
                        local += 1
        out[s] = local
    return out
