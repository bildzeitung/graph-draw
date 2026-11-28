"""Averaging interpolation between levels (thesis §3.8, Algorithm 6)."""

from __future__ import annotations

import numpy as np

from .coarsening import Level
from .graph_ops import adjacency_matrix, random_unit_vectors

_SAME_POINT = 1e-9
"""Vertices closer than this fraction of the edge strut length count as coincident."""


def interpolate(
    fine: Level, coarse_pos: np.ndarray, edge_strut: float, rng: np.random.Generator
) -> np.ndarray:
    """Initial positions for ``fine`` from the layout of the next coarser level.

    A fine vertex that is the sole constituent of its coarse vertex inherits its
    position. When two fine vertices were collapsed together, each one is placed
    at the mean of the coarse positions of its fine neighbours.

    Any vertices that end up at the same point are then perturbed randomly, so
    that they lie less than one strut length apart (§3.8). The thesis expects
    this only for a collapsed pair with identical neighbourhoods, but averaging
    can also make vertices from different pairs coincide: in a chain x-y-v-t
    matched as (x, y) and (v, t), y and v both land midway between the two
    coarse vertices.
    """
    coarse_of = fine.coarse_of
    if coarse_of is None:
        raise ValueError("level has no coarse mapping; it is the coarsest level")
    pos: np.ndarray = coarse_pos[coarse_of].copy()

    counts = np.bincount(coarse_of, minlength=len(coarse_pos))
    paired = counts[coarse_of] == 2
    if paired.any():
        a = adjacency_matrix(fine.n, fine.edges)
        deg = np.asarray(a.sum(axis=1)).ravel()
        avg = (a @ pos) / np.maximum(deg, 1.0)[:, None]
        pos[paired] = avg[paired]
    return separate_coincident(pos, edge_strut, rng)


def separate_coincident(pos: np.ndarray, edge_strut: float, rng: np.random.Generator) -> np.ndarray:
    """Move every vertex that shares its position with another by 0.05-0.25 strut lengths.

    Displacements are independent random directions, so the vertices of a
    coincident group end up at most half a strut length apart.
    """
    tol = _SAME_POINT * edge_strut
    keys = np.round((pos - pos.min(axis=0)) / tol)
    _, inverse, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    shared = counts[inverse.ravel()] > 1
    if shared.any():
        k = int(shared.sum())
        pos = pos.copy()
        pos[shared] += random_unit_vectors(rng, k) * rng.uniform(0.05, 0.25, size=(k, 1)) * edge_strut
    return pos
