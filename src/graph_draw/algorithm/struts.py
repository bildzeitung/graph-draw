"""Choosing the neighbour-of-neighbour ("repulsion") struts for a level.

The thesis places a strut between every pair of vertices at graph distance 2
(§3.1). Around hubs that is the sum of squared degrees, which dominates the
cost on dense or hub-heavy graphs. M. Benson (2019) found that most of those
struts can be dropped with little loss, and proposed two ways to choose a
subset, both balancing a vertex's struts against its degree:

* ``cap`` (email of Mar 2019): enumerate all struts, visit them in random
  order, and drop one whenever both endpoints would still keep more than
  max(minimum, alpha * degree).
* ``round_robin`` (email of Jun 2019): build struts directly, without
  enumerating them all. Vertices take turns, each adding one strut to a
  randomly chosen vertex two steps away, until every vertex has reached its
  threshold or run out of candidates.

Both are compiled with Numba when it is installed (``_struts_numba``), with
identical results; the pure-Python versions below are the reference.

``hub_degree`` thins struts only round very high-degree vertices (hubs). Pairs
at distance 2 through an ordinary vertex keep their struts. A hub's neighbours
are put in a random cycle, and each is strutted to the next ``hub_struts`` of
them, instead of to all the others: about hub_struts x degree struts in place
of degree^2 / 2. The all-pairs list through a hub is never built.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .graph_ops import neighbour_of_neighbour_pairs, orient

SAMPLING_SCHEMES = ("all", "cap", "round_robin")


def _kernels() -> Any:
    """The compiled samplers, or None without Numba."""
    try:
        from . import _struts_numba
    except ImportError:
        return None
    return _struts_numba


def hub_thinned_pairs(
    n: int, edges: np.ndarray, hub_degree: int, hub_struts: int, rng: np.random.Generator
) -> np.ndarray:
    """Distance-2 pairs through ordinary vertices, plus a cycle sample round each hub."""
    import scipy.sparse as sp

    from .graph_ops import adjacency_matrix

    if len(edges) == 0:
        return np.zeros((0, 2), dtype=np.int64)
    degree = np.bincount(edges.ravel(), minlength=n)
    hubs = np.flatnonzero(degree > hub_degree)
    a = adjacency_matrix(n, edges)
    keep = np.ones(n, dtype=bool)
    keep[hubs] = False
    through = a[:, keep]  # paths v - m - w with an ordinary middle vertex m
    a2 = (through @ through.T).tocsr()
    a2.setdiag(0)
    a2.eliminate_zeros()
    a2 = a2 - a2.multiply(a)
    a2.eliminate_zeros()
    upper = sp.triu(a2, k=1).tocoo()
    parts = [np.column_stack([upper.row, upper.col]).astype(np.int64)]
    for h in hubs.tolist():
        ring = a.indices[a.indptr[h] : a.indptr[h + 1]].astype(np.int64)
        ring = ring[rng.permutation(len(ring))]
        for step in range(1, min(hub_struts, len(ring) // 2) + 1):
            parts.append(np.column_stack([ring, np.roll(ring, -step)]))
    pairs = orient(np.concatenate(parts))
    pairs = pairs[pairs[:, 0] != pairs[:, 1]]
    pairs = np.unique(pairs, axis=0)
    # Hub samples can land on edges; those already have edge struts.
    is_edge = np.asarray(a[pairs[:, 0], pairs[:, 1]]).ravel() > 0
    out: np.ndarray = pairs[~is_edge]
    return out


def cap_struts(
    pairs: np.ndarray,
    degree: np.ndarray,
    alpha: float,
    rng: np.random.Generator,
    minimum: int = 1,
    compiled: bool = True,
) -> np.ndarray:
    """Benson's cap sampler: keep about max(minimum, alpha * degree) struts per vertex."""
    if len(pairs) == 0:
        return pairs
    count = np.bincount(pairs.ravel(), minlength=len(degree)).astype(np.int64)
    limit = np.maximum(minimum, alpha * degree).astype(np.float64)
    order = rng.permutation(len(pairs))
    kernels = _kernels() if compiled else None
    if kernels is not None:
        kept_fast: np.ndarray = pairs[kernels.cap_keep(np.ascontiguousarray(pairs), count, limit, order)]
        return kept_fast
    keep = np.ones(len(pairs), dtype=bool)
    for k in order.tolist():
        a, b = int(pairs[k, 0]), int(pairs[k, 1])
        if count[a] > limit[a] and count[b] > limit[b]:
            keep[k] = False
            count[a] -= 1
            count[b] -= 1
    kept: np.ndarray = pairs[keep]
    return kept


def round_robin_struts(
    n: int,
    edges: np.ndarray,
    degree: np.ndarray,
    alpha: float,
    rng: np.random.Generator,
    minimum: int = 1,
    compiled: bool = True,
) -> np.ndarray:
    """Benson's round-robin builder: struts grown in turns up to a per-vertex threshold.

    Each vertex walks its neighbours, and their neighbours, in random order.
    On its turn it adds the first strut it finds to a vertex at distance 2
    that is not yet strutted to it, then yields ("suspends") to the next
    vertex. A vertex leaves the rotation once it holds ``threshold`` struts or
    has no candidates left. A candidate is skipped when the strut already
    exists, or when both of its ends are already at their thresholds.
    """
    kernels = _kernels() if compiled else None
    if kernels is not None:
        return _round_robin_compiled(kernels, n, edges, degree, alpha, rng, minimum)
    adj: list[list[int]] = [[] for _ in range(n)]
    for a, b in edges.tolist():
        adj[a].append(b)
        adj[b].append(a)
    for nbrs in adj:
        rng.shuffle(nbrs)
    threshold = [max(minimum, math.ceil(alpha * d)) for d in degree.tolist()]
    neighbour_set = [set(nbrs) for nbrs in adj]
    count = [0] * n
    have: set[tuple[int, int]] = set()
    # Per-vertex search position: index into its neighbour list, and into that neighbour's list.
    cursor = [[0, 0] for _ in range(n)]

    def next_candidate(v: int) -> int | None:
        i, j = cursor[v]
        nbrs = adj[v]
        while i < len(nbrs):
            second = adj[nbrs[i]]
            while j < len(second):
                w = second[j]
                j += 1
                if w != v and w not in neighbour_set[v]:
                    cursor[v] = [i, j]
                    return w
            i, j = i + 1, 0
        cursor[v] = [i, j]
        return None

    active = rng.permutation(n).tolist()
    while active:
        still: list[int] = []
        for v in active:
            if count[v] >= threshold[v]:
                continue
            while True:
                w = next_candidate(v)
                if w is None:
                    break  # candidates exhausted: v leaves the rotation
                key = (v, w) if v < w else (w, v)
                if key in have or (count[w] >= threshold[w] and count[v] >= threshold[v]):
                    continue
                have.add(key)
                count[v] += 1
                count[w] += 1
                still.append(v)  # suspend after one new strut
                break
        active = still
    if not have:
        return np.zeros((0, 2), dtype=np.int64)
    return orient(np.array(sorted(have), dtype=np.int64))


def _round_robin_compiled(
    kernels: Any,
    n: int,
    edges: np.ndarray,
    degree: np.ndarray,
    alpha: float,
    rng: np.random.Generator,
    minimum: int,
) -> np.ndarray:
    """round_robin_struts through the Numba kernel, with the same random draws in the same order."""
    # Neighbour lists in the order the Python version appends them: edge by edge, a->b then b->a.
    src = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    tails = np.column_stack([src[:, 0], src[:, 1]]).ravel()
    heads = np.column_stack([src[:, 1], src[:, 0]]).ravel()
    order = np.argsort(tails, kind="stable")
    nbrs = heads[order].copy()
    indptr = np.zeros(n + 1, dtype=np.int64)
    np.cumsum(np.bincount(tails, minlength=n), out=indptr[1:])
    for v in range(n):
        rng.shuffle(nbrs[indptr[v] : indptr[v + 1]])
    threshold = np.array([max(minimum, math.ceil(alpha * d)) for d in degree.tolist()], dtype=np.int64)
    active = rng.permutation(n).astype(np.int64)
    keys = np.sort(kernels.round_robin(indptr, nbrs, threshold, active))
    if len(keys) == 0:
        return np.zeros((0, 2), dtype=np.int64)
    return np.column_stack([keys // n, keys % n]).astype(np.int64)


def choose_struts(
    n: int,
    edges: np.ndarray,
    scheme: str,
    alpha: float,
    rng: np.random.Generator,
    hub_degree: int = 0,
    hub_struts: int = 4,
) -> np.ndarray:
    """The neighbour-of-neighbour struts for one level under ``scheme``.

    With ``scheme`` "all" and ``hub_degree`` > 0, struts through vertices of
    degree above ``hub_degree`` are thinned (``hub_thinned_pairs``).
    """
    if scheme == "all":
        degree = np.bincount(edges.ravel(), minlength=n) if len(edges) else np.zeros(n, dtype=np.int64)
        if hub_degree > 0 and int(np.max(degree, initial=0)) > hub_degree:
            return hub_thinned_pairs(n, edges, hub_degree, hub_struts, rng)
        return neighbour_of_neighbour_pairs(n, edges)
    degree = np.bincount(edges.ravel(), minlength=n)
    if scheme == "cap":
        return cap_struts(neighbour_of_neighbour_pairs(n, edges), degree, alpha, rng)
    if scheme == "round_robin":
        return round_robin_struts(n, edges, degree, alpha, rng)
    raise ValueError(f"unknown strut sampling scheme {scheme!r}")
