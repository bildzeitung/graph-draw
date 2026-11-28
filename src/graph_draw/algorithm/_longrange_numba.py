"""Numba kernel for the long-range struts. Imported only when Numba is installed.

It follows ``LongRange.terms`` in :mod:`.longrange` step for step, with the
partners drawn by the caller, so the results agree to rounding.
"""

from __future__ import annotations

import math

import numpy as np
from numba import njit


@njit(cache=True)
def far_terms(
    pos, partners, samples, exact, marks, use_exact, half_unit, push, tol, extra
):  # pragma: no cover
    """Weighted-by-1 endpoint sums and counts of each vertex's active long-range struts."""
    n, dim = pos.shape
    total = np.zeros((n, dim))
    count = np.zeros(n)
    pivots = marks.shape[1]
    for v in range(n):
        for t in range(samples):
            w = partners[v * samples + t]
            if use_exact:
                d = exact[v, w]
            else:
                d = 0
                for p in range(pivots):
                    x = abs(np.int32(marks[v, p]) - np.int32(marks[w, p]))
                    if x > d:
                        d = x
            if d < 3:
                continue  # an edge or a neighbour-of-neighbour strut already
            length = half_unit * d + extra[v] + extra[w]
            r2 = 0.0
            for k in range(dim):
                x = pos[v, k] - pos[w, k]
                r2 += x * x
            dist = math.sqrt(r2)
            if dist <= tol or (push and dist >= length):
                continue
            f = 0.5 * length / dist
            for k in range(dim):
                total[v, k] += 0.5 * (pos[v, k] + pos[w, k]) + f * (pos[v, k] - pos[w, k])
            count[v] += 1.0
    return total, count
