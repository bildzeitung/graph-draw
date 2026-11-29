"""Numba kernel for the stress refinement. Imported only when Numba is installed.

It follows ``epoch`` in :mod:`.stress` step for step, with the pair order drawn
by the caller, so the results agree to rounding.
"""

from __future__ import annotations

import math

from numba import njit


@njit(cache=True)
def epoch(pos, i, j, d, w, eta, order):  # pragma: no cover
    """One SGD epoch over the pairs in ``order``, updating ``pos`` in place."""
    dim = pos.shape[1]
    for k in order:
        a = i[k]
        b = j[k]
        r2 = 0.0
        for c in range(dim):
            x = pos[a, c] - pos[b, c]
            r2 += x * x
        mag = math.sqrt(r2)
        if mag < 1e-12:
            continue
        mu = min(w[k] * eta, 1.0)
        r = mu * (mag - d[k]) / (2.0 * mag)
        for c in range(dim):
            x = r * (pos[a, c] - pos[b, c])
            pos[a, c] -= x
            pos[b, c] += x
