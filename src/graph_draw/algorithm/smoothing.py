"""The elastic model and its smoothing iteration (thesis §3.1-3.6, Algorithm 2)."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve_triangular

from .graph_ops import COINCIDENT, adjacency_matrix, neighbour_of_neighbour_pairs, unit_vectors

if TYPE_CHECKING:
    from .longrange import LongRange


def strut_endpoints(
    pos: np.ndarray,
    pairs: np.ndarray,
    length: float,
    rng: np.random.Generator,
    extra: np.ndarray | None = None,
    lengths: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Strut end points u_ij (on v_i's side) and u_ji (on v_j's side), eqs. (3.4), (3.5).

    If a pair of vertices coincide the strut direction is undefined, so a random
    one is used. ``extra`` (per vertex) lengthens each strut by extra_i + extra_j;
    ``lengths`` (per pair) replaces ``length`` altogether.
    """
    pi = pos[pairs[:, 0]]
    pj = pos[pairs[:, 1]]
    mid = 0.5 * (pi + pj)
    unit = unit_vectors(pi - pj, rng, COINCIDENT * length)
    if lengths is not None:
        half = 0.5 * lengths[:, None] * unit
    elif extra is None:
        half = 0.5 * length * unit
    else:
        half = (0.5 * (length + extra[pairs[:, 0]] + extra[pairs[:, 1]]))[:, None] * unit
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
    *,
    nn_pairs: np.ndarray | None = None,
    tolerance: float = 0.0,
    weights: tuple[float, float, float] = (1.0, 1.0, 1.0),
    long_range: LongRange | None = None,
    extra: np.ndarray | None = None,
    edge_lengths: np.ndarray | None = None,
) -> np.ndarray:
    """Run up to ``iterations`` smoothing iterations on a layout and return the new positions.

    Each iteration first positions the temporarily fixed vertices of H (strut end
    points and centroid repulsion vertices) from the current layout. It then
    performs one Gauss-Seidel sweep over the free vertices using update formulas
    (3.9)/(3.10), generalised with weights (alpha, beta, gamma) on the edge
    elastics, edge struts and neighbour-of-neighbour struts (Benson, 2020):

        v_i = ( alpha * sum_{v_j in N^1(v_i)} v_j + beta * sum_edge-struts u_ij
                + gamma * sum_nn-struts u_ij + c_i ) / deg_H(v_i)

    with deg_H(v_i) = (alpha + beta) * deg(v_i) + gamma * #nn-struts(v_i) + 1.
    The thesis is (1, 1, 1). The sweep is computed exactly, as a sparse
    lower-triangular solve.

    ``nn_pairs`` are the neighbour-of-neighbour struts to use (default: all of
    them, as in the thesis). With ``tolerance`` > 0, iterations stop early once
    the mean vertex movement in an iteration falls below ``tolerance`` edge strut
    lengths, so ``iterations`` becomes a maximum (thesis §6.1).

    ``long_range`` adds sampled long-range struts (4.5): each iteration they join
    the strut end points on the right-hand side and their weight joins deg_H.

    ``extra`` (per vertex) lengthens every neighbour-of-neighbour strut by
    extra_i + extra_j, and ``edge_lengths`` (per edge) sets each edge strut's
    length: the discs of leaf discs.

    ``on_iteration(i, pos)`` is called after each iteration (i = 1..iterations)
    with the current positions, for convergence studies. It must not modify pos.
    """
    n = len(pos)
    if n <= 1 or iterations == 0:
        return pos
    alpha, beta, gamma = weights
    if nn_pairs is None:
        nn_pairs = neighbour_of_neighbour_pairs(n, edges)
    a = adjacency_matrix(n, edges)

    deg_g = np.asarray(a.sum(axis=1)).ravel()
    nn_count = np.bincount(nn_pairs.ravel(), minlength=n).astype(np.float64)
    # deg_H(v_i): weighted graph neighbours + one strut end point per edge strut
    # and per neighbour-of-neighbour strut + the centroid repulsion vertex.
    deg_h = (alpha + beta) * deg_g + gamma * nn_count + 1.0

    # Linear system for the free vertices: (D_H - alpha A) x = b(fixed vertices).
    # Gauss-Seidel splits it into (D_H - alpha A_lower) and -alpha A_upper.
    lower = (sp.diags(deg_h) - alpha * sp.tril(a, k=-1)).tocsr()
    upper = (alpha * sp.triu(a, k=1)).tocsr()
    lower.sort_indices()
    # Row i of the lower triangle ends with its diagonal entry (deg_H > 0, so it is stored).
    diagonal = lower.indptr[1:] - 1

    pos = pos.copy()
    for it in range(iterations):
        # Sum each vertex's strut end points. One bincount per coordinate over all
        # end points, in the order np.add.at would visit them, so the floating-point
        # sums are identical to adding them one at a time, but much faster.
        index: list[np.ndarray] = []
        value: list[np.ndarray] = []
        for pairs, length, weight, own in (
            (edges, edge_strut, beta, edge_lengths),
            (nn_pairs, nn_strut, gamma, None),
        ):
            if len(pairs) == 0 or weight == 0.0:
                continue
            u_ij, u_ji = strut_endpoints(pos, pairs, length, rng, extra if own is None else None, own)
            index += [pairs[:, 0], pairs[:, 1]]
            value += [weight * u_ij, weight * u_ji]
        b = np.zeros_like(pos)
        if index:
            idx, val = np.concatenate(index), np.concatenate(value)
            for k in range(pos.shape[1]):
                b[:, k] = np.bincount(idx, weights=val[:, k], minlength=n)
        b += centroid_vertices(pos, centroid_len, rng, scale=edge_strut)
        system = lower
        if long_range is not None:
            far, weight = long_range.terms(pos, nn_strut, rng, extra=extra)
            b += far
            system = lower.copy()
            system.data[diagonal] += weight  # only deg_H changes
        new = spsolve_triangular(system, b + upper @ pos, lower=True)
        moved = float(np.linalg.norm(new - pos, axis=1).mean()) / edge_strut
        pos = new
        if on_iteration is not None:
            on_iteration(it + 1, pos)
        if tolerance > 0.0 and moved < tolerance:
            break
    # Translate to the origin; the absolute position carries no meaning.
    return pos - pos.mean(axis=0)
