"""The elastic model and its smoothing iteration (thesis §3.1-3.6, Algorithm 2)."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve_triangular

from .graph_ops import COINCIDENT, adjacency_matrix, neighbour_of_neighbour_pairs, orient, unit_vectors
from .sizes import edge_conflicts, radii, reach, touching

if TYPE_CHECKING:
    from .longrange import LongRange
    from .neighbourhood import Neighbourhood


def strut_endpoints(
    pos: np.ndarray,
    pairs: np.ndarray,
    length: float,
    rng: np.random.Generator,
    extra: np.ndarray | None = None,
    lengths: np.ndarray | None = None,
    half: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Strut end points u_ij (on v_i's side) and u_ji (on v_j's side), eqs. (3.4), (3.5).

    If a pair of vertices coincide the strut direction is undefined, so a random
    one is used. ``extra`` (per vertex) lengthens each strut by extra_i + extra_j;
    ``lengths`` (per pair) replaces ``length`` altogether. ``half`` (per vertex box
    half-extents) then adds how far each end's box reaches along the strut, so the
    length is measured between box borders (``sizes``).
    """
    pi = pos[pairs[:, 0]]
    pj = pos[pairs[:, 1]]
    mid = 0.5 * (pi + pj)
    unit = unit_vectors(pi - pj, rng, COINCIDENT * length)
    if lengths is not None:
        full = lengths
    elif extra is None:
        full = np.full(len(pairs), length)
    else:
        full = length + extra[pairs[:, 0]] + extra[pairs[:, 1]]
    if half is not None:
        full = full + reach(half[pairs[:, 0]], unit) + reach(half[pairs[:, 1]], unit)
    step = 0.5 * full[:, None] * unit
    return mid + step, mid - step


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
    half: np.ndarray | None = None,
    contact: tuple[float, float] = (0.0, 0.0),
    neighbourhood: Neighbourhood | None = None,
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

    ``half`` (per vertex box half-extents) measures every strut and elastic
    between box borders instead of centres (``sizes``): each end's reach along
    the strut is added to its length, and an elastic pulls a vertex towards the
    border of its neighbour's box instead of its centre. Long-range struts, which have no direction to measure
    along until drawn, add each box's bounding radius instead.

    ``contact`` = (gap, weight), with ``half``: each iteration, every pair of boxes
    closer than ``gap`` along both axes that is not an edge gets a strut of length
    gap + reach_i + reach_j and that weight, so boxes push apart where they touch
    whatever their distance in the graph, and every box lying within ``gap`` of an
    edge not its own is pulled, with the same weight, to the point beside the edge
    where it clears it. A weight of 0 turns both off.

    ``neighbourhood`` adds zero-length elastics between vertices two hops apart
    (4.8, see ``neighbourhood.Neighbourhood``), entering each iteration like the
    long-range struts; the kernel's length is the neighbour-of-neighbour strut's.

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

    edge_set = set(map(tuple, orient(edges).tolist())) if half is not None and contact[1] > 0 else set()
    far_extra = extra
    if half is not None:
        far_extra = radii(half) if extra is None else extra + radii(half)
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
            u_ij, u_ji = strut_endpoints(pos, pairs, length, rng, extra if own is None else None, own, half)
            index += [pairs[:, 0], pairs[:, 1]]
            value += [weight * u_ij, weight * u_ji]
        b = np.zeros_like(pos)
        if index:
            idx, val = np.concatenate(index), np.concatenate(value)
            for k in range(pos.shape[1]):
                b[:, k] = np.bincount(idx, weights=val[:, k], minlength=n)
        if half is not None and alpha != 0.0 and len(edges):
            # Elastics measured between box borders: each pulls v_i towards the point on v_j's
            # side where the two boxes touch, v_j + (reach_i + reach_j) u_ji. The v_j part stays
            # in the matrix; the offset joins the right-hand side.
            i, j = edges[:, 0], edges[:, 1]
            unit = unit_vectors(pos[i] - pos[j], rng, COINCIDENT * edge_strut)
            off = alpha * (reach(half[i], unit) + reach(half[j], unit))[:, None] * unit
            for k in range(pos.shape[1]):
                b[:, k] += np.bincount(i, weights=off[:, k], minlength=n) - np.bincount(
                    j, weights=off[:, k], minlength=n
                )
        b += centroid_vertices(pos, centroid_len, rng, scale=edge_strut)
        system = lower
        added = np.zeros(n)
        if long_range is not None:
            far, weight = long_range.terms(pos, nn_strut, rng, extra=far_extra)
            b += far
            added += weight
        if neighbourhood is not None and len(neighbourhood):
            pull, weight = neighbourhood.terms(pos, nn_strut)
            b += pull
            added += weight
        if half is not None and contact[1] > 0.0:
            w = contact[1]
            near = touching(pos, half, contact[0], edge_set)
            if len(near):
                u_ij, u_ji = strut_endpoints(pos, near, contact[0], rng, half=half)
                for k in range(pos.shape[1]):
                    b[:, k] += np.bincount(near[:, 0], weights=w * u_ij[:, k], minlength=n)
                    b[:, k] += np.bincount(near[:, 1], weights=w * u_ji[:, k], minlength=n)
                added += w * np.bincount(near.ravel(), minlength=n)
            # Boxes sitting on edges that are not theirs: pushed off sideways, with the same weight.
            k_on, target = edge_conflicts(pos, half, edges, contact[0])
            if len(k_on):
                for c in range(pos.shape[1]):
                    b[:, c] += np.bincount(k_on, weights=w * target[:, c], minlength=n)
                added += w * np.bincount(k_on, minlength=n)
        if added.any():
            system = lower.copy()
            system.data[diagonal] += added  # only deg_H changes
        new = spsolve_triangular(system, b + upper @ pos, lower=True)
        moved = float(np.linalg.norm(new - pos, axis=1).mean()) / edge_strut
        pos = new
        if on_iteration is not None:
            on_iteration(it + 1, pos)
        if tolerance > 0.0 and moved < tolerance:
            break
    # Translate to the origin; the absolute position carries no meaning.
    return pos - pos.mean(axis=0)
