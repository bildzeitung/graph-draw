"""The multi-scale driver (thesis §3.8-3.9, Algorithm 5)."""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np

from ..config import LayoutConfig
from .coarsening import Level, build_hierarchy
from .interpolation import interpolate
from .smoothing import smooth
from .struts import choose_struts

MAX_STRUT_RANGE = 1e12
"""Largest allowed ratio between strut lengths on different levels (omega**levels)."""


class LayoutError(ValueError):
    """The parameters cannot be applied to this graph."""


ProgressFn = Callable[[str], None]
"""Receives human-readable progress messages."""
WorkFn = Callable[[int, int], None]
"""Receives (work done, total work), measured in vertices smoothed across all levels."""
IterationSchedule = Callable[[int, int, Level], int]
"""Chooses the iteration count for a level: (level index k, coarsest index, level) -> iterations.
k = 0 is the finest level. The default uses cfg.iterations everywhere (§3.6)."""
IterationObserver = Callable[[int, Level, int, np.ndarray], None]
"""Called after every smoothing iteration with (level index k, level, iteration i, positions)."""


def strut_lengths(cfg: LayoutConfig, level: int) -> tuple[float, float, float]:
    """(edge strut, neighbour-of-neighbour strut, L_c) on a level; 0 is the finest.

    The edge strut length is omega**level * L_beta (§3.9). The other two are
    multiples of it (§5.1).
    """
    edge = cfg.edge_strut_length * cfg.interlevel_scale**level
    return edge, cfg.strut_factor * edge, cfg.centroid_factor * edge


def check_strut_range(cfg: LayoutConfig, top: int) -> None:
    """Refuse omega values whose strut lengths span more than MAX_STRUT_RANGE.

    The edge strut on level k is omega**k * L_beta. Over a deep hierarchy (stars
    and trees coarsen by as little as one pair per level) that overflows or
    underflows, and well before then double precision can no longer represent
    fine-level detail at coarse-level coordinates.
    """
    omega = cfg.interlevel_scale
    if top == 0 or omega == 1.0:
        return
    log_range = top * abs(math.log10(omega))
    if log_range > math.log10(MAX_STRUT_RANGE):
        limit = MAX_STRUT_RANGE ** (1.0 / top)
        bound = f"<= {limit:.4g}" if omega > 1 else f">= {1 / limit:.4g}"
        raise LayoutError(
            f"interlevel_scale {omega:g} over this graph's {top + 1} coarsening levels makes strut lengths "
            f"span a factor of 1e{log_range:.0f}; use interlevel_scale {bound} for this graph"
        )


def layout_connected(
    n: int,
    edges: np.ndarray,
    cfg: LayoutConfig,
    rng: np.random.Generator,
    progress: ProgressFn | None = None,
    on_work: WorkFn | None = None,
    *,
    schedule: IterationSchedule | None = None,
    observer: IterationObserver | None = None,
    dimensions: int = 2,
) -> np.ndarray:
    """Lay out a simple connected graph and return its ``(n, dimensions)`` vertex positions.

    ``dimensions`` = 3 gives a 3D layout (Benson, 2019): the model never uses
    the dimension except through vector lengths, so the cost is about the same.

    The coarsest graph is placed at random and smoothed. Each finer graph is
    then initialised by interpolation from the one above and smoothed in turn.

    ``on_work`` is called once the hierarchy is built and after each level is
    smoothed, with the number of vertices smoothed so far and in total. Work is
    counted in vertices because smoothing time grows with level size.

    ``schedule`` and ``observer`` support studies of the iteration count: the
    first overrides cfg.iterations per level, the second sees every iteration.
    """
    if n <= 1:
        return np.zeros((n, dimensions))

    levels = build_hierarchy(n, edges, cfg.coarsest_size, rng, prune=cfg.coarsening == "pruned")
    check_strut_range(cfg, len(levels) - 1)
    if progress:
        progress("levels: " + " -> ".join(str(lv.n) for lv in levels))
    total = sum(lv.n for lv in levels)
    done = 0
    if on_work:
        on_work(done, total)

    top = len(levels) - 1
    pos = np.zeros((0, dimensions))
    for k in range(top, -1, -1):
        level = levels[k]
        edge_len, nn_len, c_len = strut_lengths(cfg, k)
        if k == top:  # random initial placement of the coarsest graph
            spread = edge_len * max(1.0, float(np.sqrt(level.n)))
            pos = rng.uniform(-spread, spread, size=(level.n, dimensions))
        else:
            pos = interpolate(level, pos, edge_len, rng)
        iterations = schedule(k, top, level) if schedule else cfg.iterations
        watch = (lambda i, p, k=k, level=level: observer(k, level, i, p)) if observer else None
        struts = choose_struts(level.n, level.edges, cfg.strut_sampling, cfg.strut_alpha, rng)
        pos = smooth(
            pos,
            level.edges,
            iterations,
            edge_len,
            nn_len,
            c_len,
            rng,
            on_iteration=watch,
            nn_pairs=struts,
            tolerance=cfg.tolerance,
            weights=(cfg.elastic_weight, cfg.edge_strut_weight, cfg.strut_weight),
        )
        done += level.n
        if on_work:
            on_work(done, total)
    return pos
