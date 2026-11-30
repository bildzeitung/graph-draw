"""Vertex sizes: boxes instead of points (research program 5.2, docs/sized/).

Diagram tools draw vertices as labelled boxes, often wider than an edge is long.
Given each vertex's box (its full extent along each axis), the layout measures
lengths between box borders instead of centres:

* **Struts.** Every strut, edge or neighbour-of-neighbour, is lengthened by how
  far each end's box reaches along the strut: for a box of half-extents h and a
  unit direction u, reach(h, u) = min_k h_k / |u_k|, the distance from the
  centre to the border along u. An edge strut of length L then leaves a gap of
  about L between the two boxes, whatever their sizes and the edge's direction.
* **Coarse levels.** A coarse vertex gets a box with the total area (volume) of
  the boxes it stands for, shaped like their summed extents.
* **Overlap removal.** The struts keep neighbours and neighbours of neighbours
  apart, but nothing acts on vertices three or more hops apart. A final pass
  pushes overlapping boxes apart along the axis of least overlap.
"""

from __future__ import annotations

import numpy as np

from .coarsening import Level


def level_halves(levels: list[Level], sizes: np.ndarray) -> list[np.ndarray]:
    """Half-extents of every vertex on every level, finest first, from the finest boxes ``sizes``."""
    halves = [0.5 * np.asarray(sizes, dtype=np.float64)]
    for level in levels[:-1]:
        assert level.coarse_of is not None
        full = 2.0 * halves[-1]
        m = int(level.coarse_of.max()) + 1
        dims = full.shape[1]
        volume = np.bincount(level.coarse_of, weights=np.prod(full, axis=1), minlength=m)
        shape = np.column_stack(
            [np.bincount(level.coarse_of, weights=full[:, k], minlength=m) for k in range(dims)]
        )
        # Scale the summed extents to the summed volume, keeping their proportions.
        scale = (volume / np.prod(shape, axis=1)) ** (1.0 / dims)
        halves.append(0.5 * shape * scale[:, None])
    return halves


def reach(half: np.ndarray, unit: np.ndarray) -> np.ndarray:
    """Distance from each box's centre to its border along the matching unit vector."""
    with np.errstate(divide="ignore"):
        ratio = np.where(np.abs(unit) > 0, half / np.maximum(np.abs(unit), 1e-300), np.inf)
    out: np.ndarray = ratio.min(axis=1)
    return out


def radii(half: np.ndarray) -> np.ndarray:
    """Half the diagonal of each box: the radius of its bounding circle (sphere)."""
    out: np.ndarray = np.linalg.norm(half, axis=1)
    return out


def edge_gaps(pos: np.ndarray, half: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """The gap between the two boxes of every edge, along the edge."""
    vec = pos[edges[:, 1]] - pos[edges[:, 0]]
    length = np.linalg.norm(vec, axis=1)
    unit = vec / np.maximum(length, 1e-300)[:, None]
    out: np.ndarray = length - reach(half[edges[:, 0]], unit) - reach(half[edges[:, 1]], unit)
    return out


def core_gap(
    pos: np.ndarray, core_edges: np.ndarray, core: np.ndarray, half: np.ndarray, edge_len: float
) -> float:
    """The median gap between the boxes of the core's edges (core-indexed), at least ``edge_len``."""
    if len(core_edges) == 0:
        return edge_len
    i, j = core[core_edges[:, 0]], core[core_edges[:, 1]]
    vec = pos[j] - pos[i]
    length = np.linalg.norm(vec, axis=1)
    unit = vec / np.maximum(length, 1e-300)[:, None]
    gaps = length - reach(half[i], unit) - reach(half[j], unit)
    return max(edge_len, float(np.median(gaps)))


def touching(pos: np.ndarray, half: np.ndarray, gap: float, exclude: set[tuple[int, int]]) -> np.ndarray:
    """Pairs (i < j) of boxes less than ``gap`` apart along every axis, leaving out ``exclude``."""
    from scipy.spatial import KDTree

    if len(pos) < 2:
        return np.zeros((0, 2), dtype=np.int64)
    pairs = KDTree(pos).query_pairs(2.0 * float(radii(half).max()) + gap, output_type="ndarray")
    if len(pairs) == 0:
        return np.zeros((0, 2), dtype=np.int64)
    i, j = pairs[:, 0], pairs[:, 1]
    close = (np.abs(pos[i] - pos[j]) < half[i] + half[j] + gap).all(axis=1)
    pairs = np.sort(pairs[close], axis=1).astype(np.int64)
    if exclude and len(pairs):
        keep = np.array([(a, b) not in exclude for a, b in pairs.tolist()], dtype=bool)
        pairs = pairs[keep]
    return pairs


def edge_conflicts(
    pos: np.ndarray, half: np.ndarray, edges: np.ndarray, gap: float
) -> tuple[np.ndarray, np.ndarray]:
    """Boxes lying on (or within ``gap`` of) an edge that is not theirs, and where to move them.

    For each such box k and edge (i, j), the target is the point beside the edge,
    perpendicular to it through k's nearest point on it, far enough out for the box to
    clear the edge by ``gap``. Returns (k, targets).
    """
    from scipy.spatial import KDTree

    none = (np.zeros(0, dtype=np.int64), np.zeros((0, pos.shape[1])))
    if len(edges) == 0 or len(pos) < 3:
        return none
    a, b = pos[edges[:, 0]], pos[edges[:, 1]]
    mid, seg = 0.5 * (a + b), b - a
    length = np.linalg.norm(seg, axis=1)
    radius = 0.5 * length + float(radii(half).max()) + gap
    near = KDTree(pos).query_ball_point(mid, radius)
    counts = np.array([len(x) for x in near])
    if counts.sum() == 0:
        return none
    e = np.repeat(np.arange(len(edges)), counts)
    k = np.concatenate([np.asarray(x, dtype=np.int64) for x in near if len(x)])
    own = (k == edges[e, 0]) | (k == edges[e, 1])
    e, k = e[~own], k[~own]
    l2 = np.maximum(length[e] ** 2, 1e-300)
    t = ((pos[k] - a[e]) * seg[e]).sum(axis=1) / l2
    inside = (t > 0.0) & (t < 1.0)
    e, k, t = e[inside], k[inside], t[inside]
    foot = a[e] + t[:, None] * seg[e]
    off = pos[k] - foot
    dist = np.linalg.norm(off, axis=1)
    if pos.shape[1] == 2:
        perp = np.column_stack([-seg[e, 1], seg[e, 0]]) / np.maximum(length[e], 1e-300)[:, None]
    else:  # any direction perpendicular to the edge
        perp = np.cross(seg[e], np.roll(seg[e], 1, axis=1))
        perp /= np.maximum(np.linalg.norm(perp, axis=1), 1e-300)[:, None]
    unit = np.where((dist > 1e-12 * np.maximum(length[e], 1e-300))[:, None],
                    off / np.maximum(dist, 1e-300)[:, None], perp)  # fmt: skip
    clear = reach(half[k], unit) + gap
    hit = dist < clear
    if not hit.any():
        return none
    return k[hit], foot[hit] + clear[hit, None] * unit[hit]


def separate(pos: np.ndarray, half: np.ndarray, gap: float, max_rounds: int = 1000) -> np.ndarray:
    """Push overlapping boxes apart until every pair is at least ``gap`` apart along some axis.

    Each round finds the pairs of boxes near enough to overlap and resolves them one
    at a time, in a fixed order: a pair still overlapping moves apart along the axis
    where the overlap is smallest, each box half the way. Resolving pairs in turn,
    rather than all at once, converges even where many boxes overlap.
    """
    from scipy.spatial import KDTree

    pos = pos.copy()
    if len(pos) < 2:
        return pos
    reach_max = 2.0 * float(radii(half).max()) + gap
    tol = 1e-9 * max(gap, 1e-12)
    for _ in range(max_rounds):
        pairs = KDTree(pos).query_pairs(reach_max, output_type="ndarray")
        moved = False
        for i, j in pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))].tolist() if len(pairs) else []:
            d = pos[j] - pos[i]
            overlap = half[i] + half[j] + gap - np.abs(d)
            if (overlap <= tol).any():
                continue
            axis = int(np.argmin(overlap))
            sign = 1.0 if d[axis] > 0 or (d[axis] == 0 and i < j) else -1.0
            shift = 0.5 * (overlap[axis] + tol) * sign
            pos[i, axis] -= shift
            pos[j, axis] += shift
            moved = True
        if not moved:
            break
    return pos
