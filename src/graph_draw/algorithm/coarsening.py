"""Coarsening: Walshaw's matching (thesis §3.7, Algorithms 3 and 4), optionally pruned.

The pruned variant first collapses every leaf (degree-1 vertex) into its
neighbour, then matches the remaining vertices as Walshaw does. Trees and
other leaf-heavy graphs then coarsen a whole layer of leaves per level instead
of one pair at a time.
"""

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
    hub_of: np.ndarray | None = None
    """For pruned coarsening: the hub each collapsed leaf merged into, else -1."""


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


def coarsen(level: Level, rng: np.random.Generator, prune: bool = False) -> Level:
    """Collapse a maximal matching of ``level`` into a coarser graph.

    Vertices are visited in random order. Each unmatched vertex is matched with
    its unmatched neighbour of smallest weight (ties broken randomly), and the
    pair is collapsed into a single coarse vertex. Unmatchable vertices are
    carried over unchanged.

    With ``prune``, every leaf is first assigned to its neighbour (its hub), and
    a hub and all its leaves become one coarse vertex. Hubs and leaves take no
    further part in the matching, so each coarse vertex is a single vertex, a
    matched pair, or a hub with its leaves (recorded in ``level.hub_of``).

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
    leaves_of: dict[int, list[int]] = {}
    if prune and n > 2:  # in a connected graph with n > 2 no two leaves are adjacent
        hub_of = np.full(n, -1, dtype=np.int64)
        for v in range(n):
            if len(adj[v]) == 1:
                hub_of[v] = adj[v][0]
                leaves_of.setdefault(adj[v][0], []).append(v)
        level.hub_of = hub_of
    nc = 0
    for vm in rng.permutation(n).tolist():
        if coarse_of[vm] >= 0:
            continue
        if vm in leaves_of:  # a hub absorbs all of its leaves
            group = [vm, *leaves_of[vm]]
            coarse_of[group] = nc
            coarse_weights.append(float(weights[group].sum()))
            nc += 1
            continue
        if leaves_of and level.hub_of is not None and level.hub_of[vm] >= 0:
            continue  # a leaf: assigned when its hub is visited
        coarse_of[vm] = nc
        candidates = [u for u in adj[vm] if coarse_of[u] < 0 and u not in leaves_of]
        if leaves_of and level.hub_of is not None:
            candidates = [u for u in candidates if level.hub_of[u] < 0]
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


def build_hierarchy(
    n: int, edges: np.ndarray, coarsest_size: int, rng: np.random.Generator, prune: bool = False
) -> list[Level]:
    """Coarsen repeatedly until a graph has fewer than ``coarsest_size`` vertices.

    Returns ``[G_1, ..., G_n]``, finest first. ``prune`` selects pruned coarsening.
    """
    levels = [Level(n=n, edges=orient(edges), weights=np.ones(n, dtype=np.float64))]
    while levels[-1].n >= coarsest_size:
        nxt = coarsen(levels[-1], rng, prune)
        if nxt.n >= levels[-1].n:  # no progress possible (cannot happen when connected)
            levels[-1].coarse_of = None
            break
        levels.append(nxt)
    return levels
