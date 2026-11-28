"""Numba kernels for the strut samplers. Imported only when Numba is installed.

Each kernel follows its pure-Python twin in :mod:`.struts` step for step, and
takes the same random draws from the caller, so the struts are identical.
"""

from __future__ import annotations

import numpy as np
from numba import njit, types
from numba.typed import Dict


@njit(cache=True)
def cap_keep(pairs, count, limit, order):  # pragma: no cover - compiled
    """Visit struts in ``order``; drop one whenever both ends would still keep more than their limit."""
    keep = np.ones(len(pairs), dtype=np.bool_)
    for k in order:
        a = pairs[k, 0]
        b = pairs[k, 1]
        if count[a] > limit[a] and count[b] > limit[b]:
            keep[k] = False
            count[a] -= 1
            count[b] -= 1
    return keep


@njit(cache=True)
def round_robin(indptr, nbrs, threshold, active):  # pragma: no cover - compiled
    """Benson's round-robin builder over a CSR adjacency whose neighbour lists are already shuffled.

    Returns the struts as keys v * n + w with v < w, unsorted.
    """
    n = len(indptr) - 1
    # Neighbour membership: mark[w] == v + 1 while scanning v's candidates.
    mark = np.zeros(n, dtype=np.int64)
    count = np.zeros(n, dtype=np.int64)
    ci = np.zeros(n, dtype=np.int64)  # index into v's neighbour list
    cj = np.zeros(n, dtype=np.int64)  # index into that neighbour's list
    have = Dict.empty(key_type=types.int64, value_type=types.boolean)
    still = np.empty(n, dtype=np.int64)
    m = len(active)
    while m > 0:
        s = 0
        for t in range(m):
            v = active[t]
            if count[v] >= threshold[v]:
                continue
            for p in range(indptr[v], indptr[v + 1]):
                mark[nbrs[p]] = v + 1
            while True:
                # next candidate of v: a vertex two steps away that is not v or a neighbour
                w = -1
                i = ci[v]
                j = cj[v]
                deg = indptr[v + 1] - indptr[v]
                while i < deg:
                    u = nbrs[indptr[v] + i]
                    lo = indptr[u]
                    while j < indptr[u + 1] - lo:
                        x = nbrs[lo + j]
                        j += 1
                        if x != v and mark[x] != v + 1:
                            w = x
                            break
                    if w >= 0:
                        break
                    i += 1
                    j = 0
                ci[v] = i
                cj[v] = j
                if w < 0:
                    break  # candidates exhausted: v leaves the rotation
                key = v * n + w if v < w else w * n + v
                if key in have or (count[w] >= threshold[w] and count[v] >= threshold[v]):
                    continue
                have[key] = True
                count[v] += 1
                count[w] += 1
                still[s] = v  # suspend after one new strut
                s += 1
                break
            for p in range(indptr[v], indptr[v + 1]):
                mark[nbrs[p]] = 0
        active = still[:s].copy()
        m = s
    keys = np.empty(len(have), dtype=np.int64)
    for q, key in enumerate(have):
        keys[q] = key
    return keys
