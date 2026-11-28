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
    is_leaf = fine.hub_of >= 0 if fine.hub_of is not None else np.zeros(fine.n, dtype=bool)
    group_has_leaf = np.bincount(coarse_of[is_leaf], minlength=len(coarse_pos)) > 0
    paired = (counts[coarse_of] == 2) & ~group_has_leaf[coarse_of]
    if paired.any():
        a = adjacency_matrix(fine.n, fine.edges)
        deg = np.asarray(a.sum(axis=1)).ravel()
        avg = (a @ pos) / np.maximum(deg, 1.0)[:, None]
        pos[paired] = avg[paired]
    if is_leaf.any():
        assert fine.hub_of is not None
        pos = place_leaves(pos, fine.hub_of, fine.edges, edge_strut, rng)
    return separate_coincident(pos, edge_strut, rng)


def place_leaves(
    pos: np.ndarray, hub_of: np.ndarray, edges: np.ndarray, radius: float, rng: np.random.Generator
) -> np.ndarray:
    """Fan each hub's collapsed leaves out into the widest gap between its other neighbours.

    Used with pruned coarsening, where a hub and all its leaves share one coarse
    vertex. The hub keeps the coarse position; its leaves go on a circle of
    ``radius`` around it, evenly spaced inside the largest angular gap between
    the hub's non-leaf neighbours, so they point away from the rest of the
    graph. A hub whose neighbours are all leaves (a star) spreads them round the
    whole circle, with a random rotation.
    """
    pos = pos.copy()
    leaves_by_hub: dict[int, list[int]] = {}
    for leaf in np.flatnonzero(hub_of >= 0).tolist():
        leaves_by_hub.setdefault(int(hub_of[leaf]), []).append(leaf)
    others: dict[int, list[int]] = {h: [] for h in leaves_by_hub}
    for a, b in edges.tolist():
        if a in others and hub_of[b] < 0:
            others[a].append(b)
        if b in others and hub_of[a] < 0:
            others[b].append(a)
    if pos.shape[1] != 2:  # 3D and up: spread leaves evenly-ish over a sphere around the hub
        for hub, leaves in leaves_by_hub.items():
            pos[leaves] = pos[hub] + radius * random_unit_vectors(rng, len(leaves), pos.shape[1])
        return pos
    for hub, leaves in leaves_by_hub.items():
        k = len(leaves)
        nbrs = others[hub]
        if nbrs:
            d = pos[nbrs] - pos[hub]
            theta = np.sort(np.arctan2(d[:, 1], d[:, 0]))
            gaps = np.diff(np.r_[theta, theta[0] + 2.0 * np.pi])
            g = int(np.argmax(gaps))
            angles = theta[g] + gaps[g] * (np.arange(1, k + 1) / (k + 1))
        else:
            angles = rng.uniform(0.0, 2.0 * np.pi) + 2.0 * np.pi * np.arange(k) / k
        pos[leaves] = pos[hub] + radius * np.column_stack([np.cos(angles), np.sin(angles)])
    return pos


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
        offset = random_unit_vectors(rng, k, pos.shape[1])
        pos[shared] += offset * rng.uniform(0.05, 0.25, size=(k, 1)) * edge_strut
    return pos
