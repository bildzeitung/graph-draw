"""Sparse-graph helpers shared by the algorithm modules.

Graphs are represented as a vertex count ``n`` and an ``(m, 2)`` integer edge
array. Every graph handed to these functions is simple: each undirected edge
appears once and there are no self-loops.
"""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp

COINCIDENT = 1e-12
"""Points closer than this fraction of the relevant strut length count as coincident."""


def orient(edges: np.ndarray) -> np.ndarray:
    """Return the edges as an ``(m, 2)`` int64 array with each row ordered (min, max)."""
    return np.sort(np.asarray(edges, dtype=np.int64).reshape(-1, 2), axis=1)


def adjacency_matrix(n: int, edges: np.ndarray) -> sp.csr_matrix:
    """Symmetric 0/1 adjacency matrix of a simple graph."""
    if len(edges) == 0:
        return sp.csr_matrix((n, n), dtype=np.float64)
    rows = np.concatenate([edges[:, 0], edges[:, 1]])
    cols = np.concatenate([edges[:, 1], edges[:, 0]])
    data = np.ones(len(rows), dtype=np.float64)
    return sp.csr_matrix((data, (rows, cols)), shape=(n, n))


def neighbour_of_neighbour_pairs(n: int, edges: np.ndarray) -> np.ndarray:
    """Pairs (i, j), i < j, with j in N^2(i): distance exactly two (thesis eq. 3.1)."""
    if len(edges) == 0:
        return np.zeros((0, 2), dtype=np.int64)
    a = adjacency_matrix(n, edges)
    a2 = (a @ a).tocsr()
    a2.setdiag(0)
    a2.eliminate_zeros()
    # Remove pairs that are already edges (they get an edge strut instead).
    a2 = a2 - a2.multiply(a)
    a2.eliminate_zeros()
    upper = sp.triu(a2, k=1).tocoo()
    return np.column_stack([upper.row, upper.col]).astype(np.int64)


def random_unit_vectors(rng: np.random.Generator, k: int, dim: int = 2) -> np.ndarray:
    """``k`` uniformly random unit vectors in ``dim`` dimensions, as a ``(k, dim)`` array."""
    if dim == 2:
        theta = rng.uniform(0.0, 2.0 * np.pi, size=k)
        return np.column_stack([np.cos(theta), np.sin(theta)])
    v = rng.normal(size=(k, dim))
    out: np.ndarray = v / np.linalg.norm(v, axis=1, keepdims=True)
    return out


def unit_vectors(diff: np.ndarray, rng: np.random.Generator, tol: float) -> np.ndarray:
    """Normalise each row of ``diff``; rows shorter than ``tol`` get a random direction.

    ``tol`` should scale with the drawing (e.g. COINCIDENT x strut length) so the
    model stays scale-invariant.
    """
    dim = diff.shape[1]
    dist = np.hypot(diff[:, 0], diff[:, 1]) if dim == 2 else np.linalg.norm(diff, axis=1)
    ok = dist > tol
    if ok.all():  # the common case: skip the masked copies
        out: np.ndarray = diff / dist[:, None]
        return out
    unit = np.empty_like(diff)
    unit[ok] = diff[ok] / dist[ok, None]
    if not ok.all():
        unit[~ok] = random_unit_vectors(rng, int((~ok).sum()), dim)
    return unit
