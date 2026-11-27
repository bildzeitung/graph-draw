"""Walshaw's matching-based coarsening (thesis §3.7, Algorithms 3 and 4)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .graph_ops import orient


@dataclass
class Level:
    """One graph in the coarsening hierarchy G_1 (finest) ... G_n (coarsest)."""

    n: int
    edges: np.ndarray
    """``(m, 2)`` int array; each undirected edge once, ordered (i < j)."""
    weights: np.ndarray
    """``(n,)`` vertex weights: the number of original vertices aggregated."""
    coarse_of: np.ndarray | None = None
    """Mapping from this level's vertices to the next coarser level's vertices."""


def coarse_edges(mapped: np.ndarray) -> np.ndarray:
    """Edge set of a coarse graph from fine edges mapped onto coarse vertices.

    Collapsing a matched pair turns the edge between them into a self-loop and
    can map several fine edges onto one coarse edge. Algorithm 4 forms the
    union of neighbourhoods, so both are removed here.
    """
    oriented = orient(mapped)
    e: np.ndarray = oriented[oriented[:, 0] != oriented[:, 1]]
    if len(e) == 0:
        return e
    unique: np.ndarray = np.unique(e, axis=0)
    return unique


def coarsen(level: Level, rng: np.random.Generator) -> Level:
    """Collapse a maximal matching of ``level`` into a coarser graph.

    Vertices are visited in random order. Each unmatched vertex is matched with
    its unmatched neighbour of smallest weight (ties broken randomly), and the
    pair is collapsed into a single coarse vertex. Unmatchable vertices are
    carried over unchanged.

    Contract: given a simple connected graph, this sets ``level.coarse_of`` (the
    fine -> coarse vertex mapping used by interpolation) and returns a coarse
    graph that is again simple and connected: no self-loops, no repeated edges.
    Collapsing creates both, and they are removed here, so smoothing and further
    coarsening never see them.
    """
    n = level.n
    adj: list[list[int]] = [[] for _ in range(n)]
    for i, j in level.edges.tolist():
        adj[i].append(j)
        adj[j].append(i)

    weights = level.weights
    coarse_of = np.full(n, -1, dtype=np.int64)
    coarse_weights: list[float] = []
    nc = 0
    for vm in rng.permutation(n).tolist():
        if coarse_of[vm] >= 0:
            continue
        coarse_of[vm] = nc
        candidates = [u for u in adj[vm] if coarse_of[u] < 0]
        w = weights[vm]
        if candidates:
            wmin = min(weights[u] for u in candidates)
            lightest = [u for u in candidates if weights[u] == wmin]
            vn = lightest[int(rng.integers(len(lightest)))]
            coarse_of[vn] = nc
            w = w + weights[vn]
        coarse_weights.append(w)
        nc += 1

    level.coarse_of = coarse_of
    return Level(
        n=nc,
        edges=coarse_edges(coarse_of[level.edges]),
        weights=np.asarray(coarse_weights, dtype=np.float64),
    )


def build_hierarchy(n: int, edges: np.ndarray, coarsest_size: int, rng: np.random.Generator) -> list[Level]:
    """Coarsen repeatedly until a graph has fewer than ``coarsest_size`` vertices.

    Returns ``[G_1, ..., G_n]``, finest first.
    """
    levels = [Level(n=n, edges=orient(edges), weights=np.ones(n, dtype=np.float64))]
    while levels[-1].n >= coarsest_size:
        nxt = coarsen(levels[-1], rng)
        if nxt.n >= levels[-1].n:  # no progress possible (cannot happen when connected)
            levels[-1].coarse_of = None
            break
        levels.append(nxt)
    return levels
