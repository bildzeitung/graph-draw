"""Averaging interpolation between levels (thesis §3.8, Algorithm 6)."""

from __future__ import annotations

import numpy as np

from .coarsening import Level
from .graph_ops import adjacency_matrix, random_unit_vectors


def interpolate(
    fine: Level, coarse_pos: np.ndarray, edge_strut: float, rng: np.random.Generator
) -> np.ndarray:
    """Initial positions for ``fine`` from the layout of the next coarser level.

    A fine vertex that is the sole constituent of its coarse vertex inherits its
    position. When two fine vertices were collapsed together, each one is placed
    at the mean of the coarse positions of its fine neighbours. If the pair ends
    up coincident it is perturbed randomly, less than one strut length apart.
    """
    coarse_of = fine.coarse_of
    if coarse_of is None:
        raise ValueError("level has no coarse mapping; it is the coarsest level")
    pos: np.ndarray = coarse_pos[coarse_of].copy()

    counts = np.bincount(coarse_of, minlength=len(coarse_pos))
    paired = counts[coarse_of] == 2
    if not paired.any():
        return pos

    a = adjacency_matrix(fine.n, fine.edges)
    deg = np.asarray(a.sum(axis=1)).ravel()
    avg = (a @ pos) / np.maximum(deg, 1.0)[:, None]
    pos[paired] = avg[paired]

    # Find each collapsed pair and nudge apart the ones that coincide.
    order = np.argsort(coarse_of, kind="stable")
    same = coarse_of[order][:-1] == coarse_of[order][1:]
    firsts = order[:-1][same]
    seconds = order[1:][same]
    d = np.hypot(*(pos[firsts] - pos[seconds]).T)
    close = d < 1e-9 * max(edge_strut, 1.0)
    if close.any():
        k = int(close.sum())
        offset = random_unit_vectors(rng, k) * rng.uniform(0.05, 0.25, size=(k, 1)) * edge_strut
        centre = 0.5 * (pos[firsts[close]] + pos[seconds[close]])
        pos[firsts[close]] = centre + offset
        pos[seconds[close]] = centre - offset
    return pos
