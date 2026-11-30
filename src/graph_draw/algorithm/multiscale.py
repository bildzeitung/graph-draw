"""The multi-scale driver (thesis §3.8-3.9, Algorithm 5)."""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable

import numpy as np
from scipy.sparse.csgraph import shortest_path

from ..config import LayoutConfig
from .coarsening import Level, build_hierarchy
from .graph_ops import adjacency_matrix
from .interpolation import interpolate
from .leafdiscs import (
    column_half_lengths,
    disc_radii,
    leaf_hubs,
    place_on_rings,
    place_twins,
    room,
    sized_disc_radii,
    twin_reps,
)
from .leafdiscs import edge_lengths as disc_edge_lengths
from .longrange import LongRange
from .neighbourhood import Neighbourhood
from .sizes import core_gap, edge_gaps, level_halves, separate
from .smoothing import smooth
from .stress import refine as stress_refine
from .struts import choose_struts

SEPARATION_GAP = 0.1
"""Overlap removal leaves boxes at least this many edge strut lengths apart."""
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


def _diameter(level: Level) -> int:
    """Lower bound on a connected level's diameter from a double BFS sweep (exact on trees)."""
    if level.n <= 1:
        return 0
    a = adjacency_matrix(level.n, level.edges)
    far = int(np.argmax(shortest_path(a, unweighted=True, directed=False, indices=0)))
    return int(shortest_path(a, unweighted=True, directed=False, indices=far).max())


def _excess_boost(cfg: LayoutConfig, levels: list[Level]) -> np.ndarray:
    """max(1, |V_k| / (2 |V_k+1|)) ** exponent per level step: exactly 1.0 where matching alone coarsened."""
    ratio = np.array([levels[k].n / levels[k + 1].n for k in range(len(levels) - 1)], dtype=np.float64)
    boost: np.ndarray = np.maximum(ratio / 2.0, 1.0) ** cfg.interlevel_exponent
    return boost


def interlevel_factors(cfg: LayoutConfig, levels: list[Level]) -> np.ndarray:
    """omega_k for k = 0 .. top-1: the edge strut grows by omega_k from level k to level k + 1.

    "fixed" uses interlevel_scale everywhere (§3.9). "excess" (the default) keeps
    interlevel_scale but multiplies it by (|V_k| / (2 |V_k+1|)) ** exponent where a
    level shrinks by more than half. Matching can at most halve a graph, so that
    happens only where pruning collapsed leaves; elsewhere it equals "fixed"
    (docs/omega/). "vertices" uses the vertex ratio |V_k| / |V_k+1| (§6.1) and
    "diameter" the ratio of graph diameters (Hu), each raised to interlevel_exponent.
    """
    top = len(levels) - 1
    if cfg.interlevel_mode == "fixed":
        return np.full(top, cfg.interlevel_scale)
    if cfg.interlevel_mode == "excess":
        excess: np.ndarray = cfg.interlevel_scale * _excess_boost(cfg, levels)
        return excess
    if cfg.interlevel_mode == "vertices":
        ratio = np.array([levels[k].n / levels[k + 1].n for k in range(top)], dtype=np.float64)
    else:
        diam = np.array([max(_diameter(lv), 1) for lv in levels], dtype=np.float64)
        # Coarsening never lengthens a diameter, so the ratio is >= 1 up to the BFS estimate.
        ratio = np.maximum(diam[:-1] / diam[1:], 1.0)
    out: np.ndarray = ratio**cfg.interlevel_exponent
    return out


def edge_strut_lengths(cfg: LayoutConfig, levels: list[Level]) -> np.ndarray:
    """The edge strut length on every level, finest first, refusing a range beyond MAX_STRUT_RANGE.

    The edge strut on level k is L_beta times the product of omega_0 .. omega_k-1.
    Over a deep hierarchy (stars and trees under Walshaw coarsening shrink by as
    little as one pair per level) that overflows or underflows, and well before
    then double precision can no longer represent fine-level detail at
    coarse-level coordinates.

    In the fixed and excess modes the omega**k part is computed with Python's
    scalar pow, as in the thesis code, and the excess boost (exactly 1.0 on
    levels matching alone produced) multiplies it, so on graphs without pruned
    levels both modes give bit-identical lengths.
    """
    top = len(levels) - 1
    mode = cfg.interlevel_mode
    boost = _excess_boost(cfg, levels) if mode == "excess" else np.ones(top)
    plain = mode == "fixed" or (mode == "excess" and bool((boost == 1.0).all()))
    factors = interlevel_factors(cfg, levels)
    log_lengths = np.concatenate([[0.0], np.cumsum(np.log10(factors))])
    log_range = float(log_lengths.max() - log_lengths.min())
    if log_range > math.log10(MAX_STRUT_RANGE):
        if plain:
            omega = cfg.interlevel_scale
            limit = MAX_STRUT_RANGE ** (1.0 / top)
            bound = f"<= {limit:.4g}" if omega > 1 else f">= {1 / limit:.4g}"
            advice = f"use interlevel_scale {bound} for this graph"
            what = f"interlevel_scale {omega:g}"
        else:
            advice = 'lower interlevel_scale or interlevel_exponent, or use coarsening = "pruned"'
            what = f"interlevel_mode {mode!r}"
        raise LayoutError(
            f"{what} over this graph's {top + 1} coarsening levels makes strut lengths "
            f"span a factor of 1e{log_range:.0f}; {advice}"
        )
    if mode in ("fixed", "excess"):
        # Python's scalar pow, not NumPy's vectorised one, which can differ in the last bit.
        fixed = np.array([cfg.edge_strut_length * cfg.interlevel_scale**k for k in range(top + 1)])
        lengths: np.ndarray = fixed * np.concatenate([[1.0], np.cumprod(boost)])
        return lengths
    out: np.ndarray = cfg.edge_strut_length * np.concatenate([[1.0], np.cumprod(factors)])
    return out


def principal_projection(pos: np.ndarray, dims: int) -> np.ndarray:
    """Positions projected onto their ``dims`` principal axes (largest spread first)."""
    centred = pos - pos.mean(axis=0)
    if len(pos) <= 1:
        return centred[:, :dims].copy()
    _, _, vt = np.linalg.svd(centred, full_matrices=False)
    projected: np.ndarray = centred @ vt[:dims].T
    return projected


def _smooth_level(
    cfg: LayoutConfig,
    pos: np.ndarray,
    n: int,
    edges: np.ndarray,
    iterations: int,
    edge_len: float,
    nn_len: float,
    c_len: float,
    rng: np.random.Generator,
    watch: Callable[[int, np.ndarray], None] | None,
    extra: np.ndarray | None = None,
    edge_lengths: np.ndarray | None = None,
    half: np.ndarray | None = None,
    contact_len: float | None = None,
    neighbourhood: bool = False,
) -> np.ndarray:
    """Choose the struts of one level and smooth it. Contact struts hold boxes ``contact_len``
    apart (default: contact_gap edge strut lengths). ``neighbourhood`` adds the neighbourhood
    term (cfg.neighbourhood_mode) on this level."""
    struts = choose_struts(n, edges, cfg.strut_sampling, cfg.strut_alpha, rng, cfg.hub_degree, cfg.hub_struts)
    far = None
    if cfg.long_range_samples > 0 and n > 3:
        far = LongRange(
            n,
            edges,
            cfg.long_range_samples,
            cfg.long_range_weight,
            cfg.long_range_mode,
            cfg.long_range_pivots,
            rng,
        )
    near = None
    if neighbourhood and cfg.neighbourhood_mode != "off" and cfg.neighbourhood_weight > 0:
        near = Neighbourhood(
            n, edges, cfg.neighbourhood_weight, cfg.neighbourhood_mode, cfg.neighbourhood_power
        )
    return smooth(
        pos,
        edges,
        iterations,
        edge_len,
        nn_len,
        c_len,
        rng,
        on_iteration=watch,
        nn_pairs=struts,
        tolerance=cfg.tolerance,
        weights=(cfg.elastic_weight, cfg.edge_strut_weight, cfg.strut_weight),
        long_range=far,
        extra=extra,
        edge_lengths=edge_lengths,
        half=half,
        contact=(cfg.contact_gap * edge_len if contact_len is None else contact_len, cfg.contact_weight),
        neighbourhood=near,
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
    flatten_levels: int = 0,
    sizes: np.ndarray | None = None,
) -> np.ndarray:
    """Lay out a simple connected graph and return its ``(n, dimensions)`` vertex positions.

    With ``cfg.restarts`` > 1 and at most ``cfg.restart_max_vertices`` vertices (2D only), the graph is laid
    out that many times from different random starts, and the layout with the lowest
    (crossings + 1) x area is kept, area being the bounding box of the boxes over their total area
    (1 without ``sizes``). Small diagrams are cheap, and their layouts vary from start to start.
    Graphs of at most ``cfg.small_vertices`` vertices use ``cfg.small_strut_factor`` as their
    strut factor. Otherwise see ``_layout_once``.
    """

    if n <= cfg.small_vertices:
        cfg = dataclasses.replace(cfg, strut_factor=cfg.small_strut_factor)

    def once(r: np.random.Generator) -> np.ndarray:
        return _layout_once(
            n, edges, cfg, r, progress, on_work, schedule=schedule, observer=observer,
            dimensions=dimensions, flatten_levels=flatten_levels, sizes=sizes,
        )  # fmt: skip

    if cfg.restarts <= 1 or n > cfg.restart_max_vertices or n < 3 or dimensions != 2 or flatten_levels:
        return once(rng)
    from ..metrics import count_crossings

    best, best_score = None, math.inf
    for seed in rng.integers(0, 2**63 - 1, size=cfg.restarts).tolist():
        pos = once(np.random.default_rng(seed))
        score = float(count_crossings(pos, edges) + 1)
        if sizes is not None:
            half = 0.5 * np.asarray(sizes, dtype=np.float64)
            span = (pos + half).max(axis=0) - (pos - half).min(axis=0)
            score *= float(np.prod(span) / max(float(np.prod(2 * half, axis=1).sum()), 1e-300))
        if score < best_score:
            best, best_score = pos, score
    assert best is not None
    return best


def _layout_once(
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
    flatten_levels: int = 0,
    sizes: np.ndarray | None = None,
) -> np.ndarray:
    """One layout of a simple connected graph: its ``(n, dimensions)`` vertex positions.

    ``dimensions`` = 3 gives a 3D layout (Benson, 2019): the model never uses
    the dimension except through vector lengths, so the cost is about the same.

    The coarsest graph is placed at random and smoothed. Each finer graph is
    then initialised by interpolation from the one above and smoothed in turn.

    ``on_work`` is called once the hierarchy is built and after each level is
    smoothed, with the number of vertices smoothed so far and in total. Work is
    counted in vertices because smoothing time grows with level size.

    ``schedule`` and ``observer`` support studies of the iteration count: the
    first overrides cfg.iterations per level, the second sees every iteration.

    ``flatten_levels`` > 0 (with ``dimensions`` = 3) lays out the coarse levels
    in 3D and the finest ``flatten_levels`` levels in 2D: on reaching them the
    3D layout is projected onto its two principal axes. The result is 2D.

    ``sizes`` (``(n, dimensions)``, each vertex's box extent along each axis, in
    the units of ``cfg.edge_strut_length``) makes the layout size-aware
    (``algorithm.sizes``): struts are measured between box borders, so adjacent
    boxes end up about an edge strut length apart, coarse vertices carry the area
    of the boxes they stand for, leaf rings clear their boxes, and a final pass
    removes any overlaps left. Without ``sizes`` vertices are points, as before.
    """
    out_dims = 2 if flatten_levels > 0 else dimensions
    if n <= 1:
        return np.zeros((n, out_dims))

    levels = build_hierarchy(
        n, edges, cfg.coarsest_size, rng, prune=cfg.coarsening == "pruned", matching=cfg.matching
    )
    edge_lengths = edge_strut_lengths(cfg, levels)
    halves: list[np.ndarray] | None = None
    if sizes is not None:
        sizes = np.asarray(sizes, dtype=np.float64)
        if sizes.shape != (n, out_dims) or not np.isfinite(sizes).all() or (sizes < 0).any():
            raise LayoutError(f"sizes must be a finite, non-negative ({n}, {out_dims}) array")
        if flatten_levels > 0:
            raise LayoutError("sizes cannot be combined with flatten_levels")
        halves = level_halves(levels, sizes)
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
        edge_len = float(edge_lengths[k])
        nn_len, c_len = cfg.strut_factor * edge_len, cfg.centroid_factor * edge_len
        dims_k = out_dims if k < flatten_levels else dimensions
        if k == top:  # random initial placement of the coarsest graph
            spread = edge_len * max(1.0, float(np.sqrt(level.n)))
            pos = rng.uniform(-spread, spread, size=(level.n, dims_k))
        else:
            pos = interpolate(level, pos, edge_len, rng)
            if pos.shape[1] > dims_k:
                pos = principal_projection(pos, dims_k)
        iterations = schedule(k, top, level) if schedule else cfg.iterations
        watch = (lambda i, p, k=k, level=level: observer(k, level, i, p)) if observer else None
        hub_of = leaf_hubs(level.n, level.edges) if cfg.leaf_discs else None
        rep_of = twin_reps(level.n, level.edges, hub_of) if hub_of is not None and cfg.twin_fans else None
        leaves = hub_of is not None and bool((hub_of >= 0).any())
        twins = rep_of is not None and bool((rep_of >= 0).any())
        half = halves[k] if halves is not None else None
        near_on = cfg.neighbourhood_levels == 0 or k < cfg.neighbourhood_levels
        if hub_of is not None and (leaves or twins):
            # Leaf discs: smooth the vertices that are not leaves (or twins), then put the leaves on
            # rings (and the twins in columns).
            sized_extra = None
            if half is not None:
                rho, sized_extra = sized_disc_radii(
                    level.n, level.edges, hub_of, edge_len, cfg.leaf_spacing, half
                )
            else:
                rho = disc_radii(level.n, level.edges, hub_of, edge_len, cfg.leaf_spacing, dims_k)
            keep = hub_of < 0
            spacing = cfg.leaf_spacing * edge_len
            column = np.zeros(level.n)
            if rep_of is not None and twins:
                keep &= rep_of < 0
                column = column_half_lengths(level.n, rep_of, spacing)
            core = np.flatnonzero(keep)
            index = np.full(level.n, -1, dtype=np.int64)
            index[core] = np.arange(len(core))
            core_edges = index[level.edges]
            core_edges = core_edges[(core_edges >= 0).all(axis=1)]
            extra = (rho - edge_len)[core] if sized_extra is None else sized_extra[core]
            lengths = disc_edge_lengths(len(core), core_edges, extra, edge_len)
            core_pos = _smooth_level(
                cfg, pos[core], len(core), core_edges, iterations, edge_len, nn_len, c_len, rng, watch,
                extra=extra + column[core], edge_lengths=lengths, half=None if half is None else half[core],
                neighbourhood=near_on,
            )  # fmt: skip
            pos = pos.copy()
            pos[core] = core_pos
            if rep_of is not None and twins:
                pos = place_twins(pos, rep_of, level.edges, spacing, core, rng)
            if leaves:
                # With boxes, leaves sit as far from their hub's border as core edges are long.
                leaf_gap = edge_len if half is None else core_gap(pos, core_edges, core, half, edge_len)
                pos = place_on_rings(pos, hub_of, level.edges, room(pos, core, rho), rng, half, leaf_gap)
            pos -= pos.mean(axis=0)
        else:
            pos = _smooth_level(
                cfg, pos, level.n, level.edges, iterations, edge_len, nn_len, c_len, rng, watch, half=half,
                neighbourhood=near_on,
            )  # fmt: skip
        done += level.n
        if on_work:
            on_work(done, total)
    if halves is not None and cfg.even_edges > 0:
        # Even out edge gaps (5.2.1). Short edges (chains) sit at the bare gap while edges round
        # busy vertices are stretched by the neighbour-of-neighbour struts. Smooth the finest level
        # again in a few rounds, each edge strut aiming at the median gap drawn: an edge that came
        # out short gets a longer target next round, one that came out long a shorter one.
        base = float(edge_lengths[0])
        nn0, c0 = cfg.strut_factor * base, cfg.centroid_factor * base
        target: np.ndarray | None = None
        for _ in range(cfg.even_rounds):
            gaps = edge_gaps(pos, halves[0], edges)
            median = max(base, float(np.median(gaps)))
            if target is None:
                target = np.full(len(edges), median)
            else:
                target = target * np.clip(median / np.maximum(gaps, 1e-3 * median), 0.5, 2.0)
            pos = _smooth_level(
                cfg, pos, n, edges, cfg.even_edges, median, nn0, c0, rng, None,
                edge_lengths=target, half=halves[0], contact_len=cfg.contact_gap * base,
            )  # fmt: skip
    if cfg.stress_epochs > 0:
        pos = stress_refine(
            pos, n, edges, cfg.stress_epochs, cfg.stress_eta_max, rng, cfg.stress_max_vertices
        )
    if halves is not None and cfg.overlap_removal:
        pos = separate(pos, halves[0], SEPARATION_GAP * cfg.edge_strut_length)
        pos -= pos.mean(axis=0)
    return pos
