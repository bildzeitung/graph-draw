"""The multi-scale driver (thesis §3.8-3.9, Algorithm 5)."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from ..config import LayoutConfig
from .coarsening import build_hierarchy
from .interpolation import interpolate
from .smoothing import smooth

ProgressFn = Callable[[str], None]
"""Receives human-readable progress messages."""
WorkFn = Callable[[int, int], None]
"""Receives (work done, total work), measured in vertices smoothed across all levels."""


def strut_lengths(cfg: LayoutConfig, level: int) -> tuple[float, float, float]:
    """(edge strut, neighbour-of-neighbour strut, L_c) on a level; 0 is the finest.

    The edge strut length is omega**level * L_beta (§3.9). The other two are
    multiples of it (§5.1).
    """
    edge = cfg.edge_strut_length * cfg.interlevel_scale**level
    return edge, cfg.strut_factor * edge, cfg.centroid_factor * edge


def layout_connected(
    n: int,
    edges: np.ndarray,
    cfg: LayoutConfig,
    rng: np.random.Generator,
    progress: ProgressFn | None = None,
    on_work: WorkFn | None = None,
) -> np.ndarray:
    """Lay out a simple connected graph and return its ``(n, 2)`` vertex positions.

    The coarsest graph is placed at random and smoothed. Each finer graph is
    then initialised by interpolation from the one above and smoothed in turn.

    ``on_work`` is called once the hierarchy is built and after each level is
    smoothed, with the number of vertices smoothed so far and in total. Work is
    counted in vertices because smoothing time grows with level size.
    """
    if n <= 1:
        return np.zeros((n, 2))

    levels = build_hierarchy(n, edges, cfg.coarsest_size, rng)
    if progress:
        progress("levels: " + " -> ".join(str(lv.n) for lv in levels))
    total = sum(lv.n for lv in levels)
    done = 0
    if on_work:
        on_work(done, total)

    top = len(levels) - 1
    edge_len, nn_len, c_len = strut_lengths(cfg, top)
    coarsest = levels[top]
    spread = edge_len * max(1.0, float(np.sqrt(coarsest.n)))
    pos = rng.uniform(-spread, spread, size=(coarsest.n, 2))
    pos = smooth(pos, coarsest.edges, cfg.iterations, edge_len, nn_len, c_len, rng)
    done += coarsest.n
    if on_work:
        on_work(done, total)

    for k in range(top - 1, -1, -1):
        edge_len, nn_len, c_len = strut_lengths(cfg, k)
        pos = interpolate(levels[k], pos, edge_len, rng)
        pos = smooth(pos, levels[k].edges, cfg.iterations, edge_len, nn_len, c_len, rng)
        done += levels[k].n
        if on_work:
            on_work(done, total)
    return pos
