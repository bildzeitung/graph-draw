"""Sampled long-range struts (research program 4.5).

The thesis model has no repulsion beyond two hops: neighbour-of-neighbour
struts are its only push. Vertices further apart never interact, so nearly
disjoint communities can sit on top of each other, where Fruchterman-Reingold's
all-pairs repulsion pulls them apart.

Long-range struts extend the strut rule to every graph distance, sampled. In
each smoothing iteration every vertex draws ``samples`` random partners. A
partner at graph distance d >= 3 gets a strut of length (d / 2) x the
neighbour-of-neighbour strut length, which is that strut's own rule at d = 2.
The strut acts on the sampling vertex only, so every vertex has exactly
``samples`` of them.

* ``push`` (default): the strut only pushes. A pair drawn further apart than
  its length leaves the vertex alone, so it is a repulsion, not a spring.
* ``spring``: the strut also pulls pairs drawn too far apart, like a sampled
  stress term.

Graph distances are exact on levels of up to ``EXACT_LIMIT`` vertices. On
larger levels they are estimated from breadth-first distances to ``pivots``
spread-out vertices (farthest-point order) as the landmark lower bound
max_p |d(i, p) - d(j, p)|. Building them costs O(pivots x (|V| + |E|)) per level.

The per-iteration step is compiled with Numba when it is installed
(``_longrange_numba``); the NumPy version below is the reference.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import shortest_path

from .graph_ops import COINCIDENT, adjacency_matrix

EXACT_LIMIT = 2000
"""Levels with at most this many vertices use exact all-pairs graph distances."""
LONG_RANGE_MODES = ("push", "spring")


def _bfs(a: sp.csr_matrix, sources: np.ndarray | int) -> np.ndarray:
    d: np.ndarray = shortest_path(a, unweighted=True, directed=False, indices=sources)
    d[~np.isfinite(d)] = 0.0  # disconnected levels never reach here; keep it finite anyway
    return d.astype(np.int32)


def pivot_distances(n: int, edges: np.ndarray, pivots: int, rng: np.random.Generator) -> np.ndarray:
    """Breadth-first distances from ``pivots`` vertices chosen in farthest-point order, as (pivots, n)."""
    a = adjacency_matrix(n, edges)
    k = min(pivots, n)
    out = np.empty((k, n), dtype=np.int32)
    nearest = np.full(n, np.iinfo(np.int32).max, dtype=np.int64)
    p = int(rng.integers(n))
    for t in range(k):
        out[t] = _bfs(a, p)
        nearest = np.minimum(nearest, out[t])
        p = int(np.argmax(nearest))
    return out


class LongRange:
    """Long-range struts for one level: graph distances, and endpoints per iteration."""

    def __init__(
        self,
        n: int,
        edges: np.ndarray,
        samples: int,
        weight: float,
        mode: str,
        pivots: int,
        rng: np.random.Generator,
    ) -> None:
        if mode not in LONG_RANGE_MODES:
            raise ValueError(f"long-range mode must be one of {', '.join(LONG_RANGE_MODES)}")
        self.n, self.samples, self.weight, self.mode = n, samples, weight, mode
        if n <= EXACT_LIMIT:
            self.exact: np.ndarray | None = _bfs(adjacency_matrix(n, edges), np.arange(n))
            self.landmarks: np.ndarray | None = None
        else:
            self.exact = None
            # Row-major (n, pivots) and 16-bit, so each vertex's distances are one contiguous read.
            far = np.minimum(pivot_distances(n, edges, pivots, rng), np.iinfo(np.int16).max)
            self.landmarks = np.ascontiguousarray(far.T.astype(np.int16))

    def distances(self, i: np.ndarray, j: np.ndarray) -> np.ndarray:
        """Graph distance between i and j: exact, or the landmark lower bound."""
        if self.exact is not None:
            return self.exact[i, j]
        assert self.landmarks is not None
        diff = self.landmarks[i] - self.landmarks[j]  # int16: |diff| < 2 ** 15 since both are >= 0
        d: np.ndarray = np.abs(diff).max(axis=1)
        return d

    def terms(
        self,
        pos: np.ndarray,
        nn_len: float,
        rng: np.random.Generator,
        compiled: bool = True,
        extra: np.ndarray | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """This iteration's active struts, as (weighted endpoint sum, total weight) per vertex.

        ``extra`` (per vertex) lengthens each strut by extra_i + extra_j: the
        disc radii of leaf discs, so that discs far apart in the graph push
        each other apart too.

        The endpoint u_ij lies on the line through v_i and v_j, half the strut
        length from their midpoint on v_i's side, as for every strut (eq. 3.4).
        A pair drawn on the same point has no direction, and is skipped.
        """
        n, s = self.n, self.samples
        i = np.repeat(np.arange(n), s)
        j = rng.integers(0, n - 1, size=n * s)
        j += j >= i  # uniform over the other vertices
        tol = COINCIDENT * nn_len
        add = np.zeros(n) if extra is None else np.asarray(extra, dtype=np.float64)
        kernels = _kernels() if compiled else None
        if kernels is not None:
            exact = self.exact if self.exact is not None else np.zeros((0, 0), dtype=np.int32)
            marks = self.landmarks if self.landmarks is not None else np.zeros((0, 0), dtype=np.int16)
            total, count = kernels.far_terms(
                pos, j, s, exact, marks, self.exact is not None, 0.5 * nn_len, self.mode == "push", tol, add
            )
            return self.weight * total, self.weight * count
        d = self.distances(i, j)
        keep = d >= 3  # nearer pairs already have an edge or a neighbour-of-neighbour strut
        i, j = i[keep], j[keep]
        length = 0.5 * nn_len * d[keep] + add[i] + add[j]
        pi, pj = pos[i], pos[j]
        diff = pi - pj
        dist = np.sqrt((diff * diff).sum(axis=1))
        use = dist > tol
        if self.mode == "push":
            use &= dist < length
        i, length, pi, pj, diff, dist = i[use], length[use], pi[use], pj[use], diff[use], dist[use]
        end = 0.5 * (pi + pj) + (0.5 * length / dist)[:, None] * diff
        total = np.zeros_like(pos)
        for k in range(pos.shape[1]):
            total[:, k] = np.bincount(i, weights=end[:, k], minlength=n)
        count = np.bincount(i, minlength=n).astype(np.float64)
        return self.weight * total, self.weight * count


def _kernels() -> Any:
    """The compiled kernel module, or None without Numba."""
    try:
        from . import _longrange_numba
    except ImportError:
        return None
    return _longrange_numba
