"""The elastic model and its smoothing iteration (thesis §3.1-3.6, Algorithm 2)."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve_triangular

from .graph_ops import COINCIDENT, adjacency_matrix, neighbour_of_neighbour_pairs, unit_vectors


def strut_endpoints(
    pos: np.ndarray, pairs: np.ndarray, length: float, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    """Strut end points u_ij (on v_i's side) and u_ji (on v_j's side), eqs. (3.4), (3.5).

    If a pair of vertices coincide the strut direction is undefined, so a random
    one is used.
    """
    pi = pos[pairs[:, 0]]
    pj = pos[pairs[:, 1]]
    mid = 0.5 * (pi + pj)
    half = 0.5 * length * unit_vectors(pi - pj, rng, COINCIDENT * length)
    return mid + half, mid - half


def centroid_vertices(
    pos: np.ndarray, lc: float, rng: np.random.Generator, scale: float | None = None
) -> np.ndarray:
    """Centroid repulsion vertices c_i, at distance L_c beyond each vertex, eq. (3.3).

    A vertex on the centroid (within COINCIDENT x ``scale``, default L_c) gets a
    random direction. With L_c = 0, c_i is the vertex's own current position.
    """
    tol = COINCIDENT * (scale if scale is not None else lc)
    return pos + lc * unit_vectors(pos - pos.mean(axis=0), rng, tol)


def smooth(
    pos: np.ndarray,
    edges: np.ndarray,
    iterations: int,
    edge_strut: float,
    nn_strut: float,
    centroid_len: float,
    rng: np.random.Generator,
    on_iteration: Callable[[int, np.ndarray], None] | None = None,
) -> np.ndarray:
    """Run ``iterations`` smoothing iterations on a layout and return the new positions.

    Each iteration first positions the temporarily fixed vertices of H (strut end
    points and centroid repulsion vertices) from the current layout. It then
    performs one Gauss-Seidel sweep over the free vertices using update formulas
    (3.9)/(3.10):

        v_i = ( sum_{v_j in N^1(v_i)} v_j + sum_j u_ij + c_i ) / deg_H(v_i)

    The sweep is computed exactly, as a sparse lower-triangular solve.

    ``on_iteration(i, pos)`` is called after each iteration (i = 1..iterations)
    with the current positions, for convergence studies. It must not modify pos.
    """
    n = len(pos)
    if n <= 1 or iterations == 0:
        return pos
    nn_pairs = neighbour_of_neighbour_pairs(n, edges)
    a = adjacency_matrix(n, edges)

    deg_g = np.asarray(a.sum(axis=1)).ravel()
    nn_count = np.bincount(nn_pairs.ravel(), minlength=n).astype(np.float64)
    # deg_H(v_i): graph neighbours + one strut end point per edge strut and per
    # neighbour-of-neighbour strut + the centroid repulsion vertex.
    deg_h = 2.0 * deg_g + nn_count + 1.0

    # Linear system for the free vertices: (D_H - A) x = b(fixed vertices).
    # Gauss-Seidel splits D_H - A into (D_H - A_lower) and -A_upper.
    lower = (sp.diags(deg_h) - sp.tril(a, k=-1)).tocsr()
    upper = sp.triu(a, k=1).tocsr()

    pos = pos.copy()
    for it in range(iterations):
        b = np.zeros_like(pos)
        for pairs, length in ((edges, edge_strut), (nn_pairs, nn_strut)):
            if len(pairs) == 0:
                continue
            u_ij, u_ji = strut_endpoints(pos, pairs, length, rng)
            np.add.at(b, pairs[:, 0], u_ij)
            np.add.at(b, pairs[:, 1], u_ji)
        b += centroid_vertices(pos, centroid_len, rng, scale=edge_strut)
        pos = spsolve_triangular(lower, b + upper @ pos, lower=True)
        if on_iteration is not None:
            on_iteration(it + 1, pos)
    # Translate to the origin; the absolute position carries no meaning.
    return pos - pos.mean(axis=0)
