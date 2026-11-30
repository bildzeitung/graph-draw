"""Leaf discs: a hub and its leaves laid out as one disc.

A hub with k leaves gets about k^2 / 2 neighbour-of-neighbour struts among
them, and smoothing spends them only on spreading the leaves round the hub,
which can be done directly. With leaf discs, each level is smoothed without
its leaves (degree-1 vertices). Every vertex with leaves becomes a disc: its
neighbours, leaves and others, lie on a ring of radius

    rho = max(L, spacing x L x deg / (2 pi))            (2D)
    rho = max(L, spacing x L x sqrt(deg / (4 pi)))      (3D: a sphere)

around it, so neighbours are about ``spacing`` edge lengths apart. In the
smoothing every neighbour-of-neighbour strut at a disc is lengthened by
e = rho - L, and one between two discs by both, so discs push each other apart
like bounding circles. An edge strut gets length max(L + e_i + e_j, R_i, R_j):
R_v = sum of e_j / pi over v's neighbours is the ring on which v's neighbouring
discs fit side by side, so a vertex joined to many discs (a star of stars)
holds them out far enough not to overlap. Vertices next to no disc keep L.
After smoothing, the leaves go on the ring, shrunk where needed to half the
distance to the nearest other vertex (``room``), shared out among the angular gaps
between the hub's other neighbours in proportion to the gap widths. Leaves
then cost nothing in the smoothing, and hub edges never cross their own leaves.
"""

from __future__ import annotations

import numpy as np

from .graph_ops import random_unit_vectors

# Twin fans (``twin_fans``): degree-2 vertices whose two neighbours are the same pair of vertices of
# degree >= 3 ("twins between hubs") are smoothed as one representative. The others then go in a
# column through it, perpendicular to the line between the two neighbours, where the group's edges
# cannot cross each other. In the smoothing the representative's struts are lengthened by half the
# column, as a disc's are by its radius.


def twin_reps(n: int, edges: np.ndarray, hub_of: np.ndarray) -> np.ndarray:
    """For each twin that is not its group's representative, the representative (lowest id); else -1."""
    rep_of = np.full(n, -1, dtype=np.int64)
    deg = np.bincount(edges.ravel(), minlength=n)
    cand = (deg == 2) & (hub_of < 0)
    if not cand.any():
        return rep_of
    a, b = edges[:, 0], edges[:, 1]
    ends = np.concatenate([np.column_stack([a, b])[cand[a]], np.column_stack([b, a])[cand[b]]])
    ends = ends[np.lexsort((ends[:, 1], ends[:, 0]))]  # each candidate's two rows, neighbours ascending
    v, p, q = ends[0::2, 0], ends[0::2, 1], ends[1::2, 1]
    ok = (deg[p] >= 3) & (deg[q] >= 3)  # so no twin's neighbour is itself a twin
    v, p, q = v[ok], p[ok], q[ok]
    if len(v) == 0:
        return rep_of
    _, group = np.unique(np.column_stack([p, q]), axis=0, return_inverse=True)
    group = group.ravel()
    _, first = np.unique(group, return_index=True)  # v ascends, so the first member is the lowest id
    rep = v[first][group]
    moved = rep != v
    rep_of[v[moved]] = rep[moved]
    return rep_of


def column_half_lengths(n: int, rep_of: np.ndarray, spacing: float) -> np.ndarray:
    """Half the length of each representative's column (k others at ``spacing``: k x spacing / 2), else 0."""
    k = np.bincount(rep_of[rep_of >= 0], minlength=n).astype(np.float64)
    out: np.ndarray = 0.5 * spacing * k
    return out


def place_twins(
    pos: np.ndarray,
    rep_of: np.ndarray,
    edges: np.ndarray,
    spacing: float,
    core: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """Put each group's twins in a column through its representative, across the line between the hubs.

    The twins alternate sides, ``spacing`` apart, closer if the column would come within half the
    distance from the representative to the nearest core vertex other than its two hubs.
    """
    from scipy.spatial import KDTree

    pos = pos.copy()
    members: dict[int, list[int]] = {}
    for t in np.flatnonzero(rep_of >= 0).tolist():
        members.setdefault(int(rep_of[t]), []).append(t)
    hubs: dict[int, list[int]] = {r: [] for r in members}
    a, b = edges[:, 0], edges[:, 1]
    is_rep = np.zeros(len(pos), dtype=bool)
    is_rep[list(members)] = True
    for x, y in np.concatenate(
        [np.column_stack([a, b])[is_rep[a]], np.column_stack([b, a])[is_rep[b]]]
    ).tolist():
        hubs[x].append(y)
    reps = np.array(sorted(members), dtype=np.int64)
    tree = KDTree(pos[core])
    k = min(3, len(core))
    dist, idx = tree.query(pos[reps], k=k)
    dist, idx = dist.reshape(len(reps), k), core[idx.reshape(len(reps), k)]
    dims = pos.shape[1]
    for row, r in enumerate(reps.tolist()):
        h0, h1 = hubs[r]
        near = [d for d, j in zip(dist[row], idx[row], strict=True) if j not in (r, h0, h1)]
        room_r = 0.5 * near[0] if near else np.inf
        twins = members[r]
        per_side = (len(twins) + 1) // 2
        step = min(spacing, room_r / per_side)
        axis = pos[h1] - pos[h0]
        if dims == 2:
            w = np.array([-axis[1], axis[0]])
        else:
            w = np.cross(axis, rng.normal(size=dims)) if dims == 3 else rng.normal(size=dims)
        norm = float(np.linalg.norm(w))
        w = w / norm if norm > 0 else random_unit_vectors(rng, 1, dims)[0]
        j = np.arange(len(twins))
        offset = step * ((j // 2) + 1) * np.where(j % 2 == 0, 1.0, -1.0)
        pos[twins] = pos[r] + offset[:, None] * w
    return pos


def leaf_hubs(n: int, edges: np.ndarray) -> np.ndarray:
    """The hub of every leaf (degree-1 vertex), else -1. Graphs of two vertices or fewer have no hubs."""
    hub_of = np.full(n, -1, dtype=np.int64)
    if n <= 2 or len(edges) == 0:
        return hub_of
    deg = np.bincount(edges.ravel(), minlength=n)
    a, b = edges[:, 0], edges[:, 1]
    # No two leaves are adjacent when n > 2 and the graph is connected, so each leaf has one edge.
    hub_of[a[deg[a] == 1]] = b[deg[a] == 1]
    hub_of[b[deg[b] == 1]] = a[deg[b] == 1]
    return hub_of


def disc_radii(
    n: int, edges: np.ndarray, hub_of: np.ndarray, edge_len: float, spacing: float, dims: int
) -> np.ndarray:
    """rho per vertex: the ring its neighbours lie on if it has leaves, else edge_len."""
    deg = np.bincount(edges.ravel(), minlength=n).astype(np.float64)
    has = np.bincount(hub_of[hub_of >= 0], minlength=n) > 0
    s = spacing * edge_len
    ring = s * deg / (2.0 * np.pi) if dims == 2 else s * np.sqrt(deg / (4.0 * np.pi))
    rho = np.full(n, edge_len)
    rho[has] = np.maximum(edge_len, ring[has])
    return rho


def sized_disc_radii(
    n: int, edges: np.ndarray, hub_of: np.ndarray, edge_len: float, spacing: float, half: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """With vertex boxes: (ring radius, extra) per vertex.

    A hub's ring must clear its own box, the gap and its largest leaf, and have
    room for every neighbour's box, ``spacing`` edge lengths apart, around it:

        ring = max(r_hub + L + r_leaf, sum over neighbours of (2 r_j + s L) / 2 pi)    (2D)

    with r a box's bounding radius (a sphere's area in 3D). ``extra`` is how much
    further the disc reaches than an ordinary vertex with neighbours a gap away,
    ring - (r_hub + L + r_leaf), as ``rho - L`` is without boxes. Vertices without
    leaves get ring 0 and extra 0.
    """
    dims = half.shape[1]
    r = np.linalg.norm(half, axis=1)
    has = np.bincount(hub_of[hub_of >= 0], minlength=n) > 0
    leaf = hub_of >= 0
    r_leaf = np.zeros(n)
    np.maximum.at(r_leaf, hub_of[leaf], r[leaf])
    a, b = edges[:, 0], edges[:, 1]
    s = spacing * edge_len
    if dims == 2:
        around = (np.bincount(a, weights=2 * r[b] + s, minlength=n)
                  + np.bincount(b, weights=2 * r[a] + s, minlength=n)) / (2.0 * np.pi)  # fmt: skip
    else:
        cap = np.bincount(a, weights=(r[b] + s / 2) ** 2, minlength=n) + np.bincount(
            b, weights=(r[a] + s / 2) ** 2, minlength=n
        )
        around = np.sqrt(cap / 4.0)
    tight = r + edge_len + r_leaf
    ring = np.where(has, np.maximum(tight, around), 0.0)
    extra = np.where(has, ring - tight, 0.0)
    return ring, extra


def edge_lengths(n: int, edges: np.ndarray, extra: np.ndarray, edge_len: float) -> np.ndarray:
    """Edge strut lengths max(L + e_i + e_j, R_i, R_j), with R_v = sum of e_j / pi over v's neighbours."""
    ring = (np.bincount(edges[:, 0], weights=extra[edges[:, 1]], minlength=n)
            + np.bincount(edges[:, 1], weights=extra[edges[:, 0]], minlength=n)) / np.pi  # fmt: skip
    i, j = edges[:, 0], edges[:, 1]
    out: np.ndarray = np.maximum(np.maximum(edge_len + extra[i] + extra[j], ring[i]), ring[j])
    return out


def room(pos: np.ndarray, core: np.ndarray, rho: np.ndarray) -> np.ndarray:
    """Ring radius per vertex: rho, but at most half the distance to the nearest other core vertex.

    The smoothing draws distances that differ from its strut lengths (elastics
    shorten edges, long neighbour-of-neighbour struts stretch them), so rho
    alone can overlap a neighbouring disc. Half the nearest distance cannot.
    """
    from scipy.spatial import KDTree

    out = rho.copy()
    if len(core) < 2:
        return out
    dist, _ = KDTree(pos[core]).query(pos[core], k=2)
    out[core] = np.minimum(rho[core], 0.5 * dist[:, 1])
    return out


def place_on_rings(
    pos: np.ndarray,
    hub_of: np.ndarray,
    edges: np.ndarray,
    rho: np.ndarray,
    rng: np.random.Generator,
    half: np.ndarray | None = None,
    gap: float = 0.0,
) -> np.ndarray:
    """Put each hub's leaves on its ring, shared among the gaps between its other neighbours by width.

    With ``half`` (box half-extents), a leaf goes at least far enough out along its
    direction for the two boxes to be ``gap`` apart.
    """
    pos = pos.copy()
    leaves_by_hub: dict[int, list[int]] = {}
    for leaf in np.flatnonzero(hub_of >= 0).tolist():
        leaves_by_hub.setdefault(int(hub_of[leaf]), []).append(leaf)
    others: dict[int, list[int]] = {h: [] for h in leaves_by_hub}
    hub = np.bincount(hub_of[hub_of >= 0], minlength=len(pos)) > 0
    a, b = edges[:, 0], edges[:, 1]
    # (hub, other neighbour) pairs, from both ends of each edge
    pairs = np.concatenate(
        [np.column_stack([a, b])[hub[a] & (hub_of[b] < 0)], np.column_stack([b, a])[hub[b] & (hub_of[a] < 0)]]
    )
    for x, y in pairs.tolist():
        others[x].append(y)
    dims = pos.shape[1]
    for hub, leaves in leaves_by_hub.items():
        k, r = len(leaves), float(rho[hub])
        if dims != 2:
            unit = _sphere(k, rng, dims)
            dist = np.full(k, r)
            if half is not None:
                from .sizes import reach

                clear = reach(np.broadcast_to(half[hub], unit.shape), unit) + gap + reach(half[leaves], unit)
                dist = np.maximum(dist, clear)
            pos[leaves] = pos[hub] + dist[:, None] * unit
            continue
        nbrs = others[hub]
        if not nbrs:  # a star: the whole circle
            angles = rng.uniform(0.0, 2.0 * np.pi) + 2.0 * np.pi * np.arange(k) / k
        else:
            d = pos[nbrs] - pos[hub]
            theta = np.sort(np.arctan2(d[:, 1], d[:, 0]))
            gaps = np.diff(np.r_[theta, theta[0] + 2.0 * np.pi])
            counts = _shares(k, gaps)
            angles = np.concatenate(
                [
                    t + g * np.arange(1, c + 1) / (c + 1)
                    for t, g, c in zip(theta, gaps, counts, strict=True)
                    if c
                ]
            )
        unit = np.column_stack([np.cos(angles), np.sin(angles)])
        dist = np.full(k, r)
        if half is not None:
            from .sizes import reach

            clear = reach(np.broadcast_to(half[hub], unit.shape), unit) + gap + reach(half[leaves], unit)
            dist = np.maximum(dist, clear)
        pos[leaves] = pos[hub] + dist[:, None] * unit
    return pos


def _shares(k: int, gaps: np.ndarray) -> np.ndarray:
    """k items shared out in proportion to ``gaps`` (largest remainder)."""
    exact = k * gaps / gaps.sum()
    counts = np.floor(exact).astype(np.int64)
    rest = k - int(counts.sum())
    if rest:
        counts[np.argsort(counts - exact)[:rest]] += 1
    return counts


def _sphere(k: int, rng: np.random.Generator, dims: int) -> np.ndarray:
    """k nearly even directions (a Fibonacci sphere in 3D), randomly rotated."""
    if dims != 3:
        return random_unit_vectors(rng, k, dims)
    i = np.arange(k) + 0.5
    z = 1.0 - 2.0 * i / k
    phi = np.pi * (1.0 + 5.0**0.5) * i
    r = np.sqrt(1.0 - z * z)
    pts = np.column_stack([r * np.cos(phi), r * np.sin(phi), z])
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    out: np.ndarray = pts @ q
    return out
