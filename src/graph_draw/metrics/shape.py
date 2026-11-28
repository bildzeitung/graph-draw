"""Shape-based quality metrics, community separation and stress.

Shape-based metrics (P. Eades, S.-H. Hong, A. Nguyen, K. Klein, "Shape-Based
Quality Metrics for Large Graph Visualization", JGAA 21(1), 2017): forget the
edges of a drawing, build a proximity ("shape") graph on the vertex positions,
and score the drawing by the mean Jaccard similarity between each vertex's
neighbourhood in the graph and in the shape graph. 1 is perfect, 0 is no
overlap. The paper's human-preference data favours the Gabriel graph and the
relative neighbourhood graph. ``knn`` uses each vertex's ``degree`` nearest
drawn neighbours, as in M. Benson's 2019 implementation.

All of these work on positions of any dimension, so 2D and 3D layouts can be
compared directly.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import minimum_spanning_tree, shortest_path
from scipy.spatial import Delaunay, KDTree

from .registry import Drawing, MetricResult, register_metric

SHAPE_GRAPHS = ("gabriel", "rng", "emst", "knn")


def _adjacency(n: int, edges: np.ndarray) -> sp.csr_matrix:
    e = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    rows, cols = np.concatenate([e[:, 0], e[:, 1]]), np.concatenate([e[:, 1], e[:, 0]])
    a = sp.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    a.data[:] = 1.0  # a repeated edge counts once
    return a


def mean_jaccard(n: int, edges_a: np.ndarray, edges_b: np.ndarray) -> float:
    """Mean over vertices of |N_a(v) & N_b(v)| / |N_a(v) | N_b(v)| (vertices with no neighbours score 1)."""
    if n == 0:
        return 0.0
    a, b = _adjacency(n, edges_a), _adjacency(n, edges_b)
    inter = np.asarray(a.multiply(b).sum(axis=1)).ravel()
    union = np.asarray(a.sum(axis=1)).ravel() + np.asarray(b.sum(axis=1)).ravel() - inter
    score = np.divide(inter, union, out=np.ones(n), where=union > 0)
    return float(score.mean())


def _delaunay_edges(pos: np.ndarray) -> np.ndarray:
    n, dim = pos.shape
    if n <= dim + 1:  # too few points for a triangulation: everything is adjacent
        i, j = np.triu_indices(n, k=1)
        return np.column_stack([i, j])
    tri = Delaunay(pos, qhull_options="QJ")  # joggle: robust to collinear / cospherical inputs
    simplices = tri.simplices
    pairs = [simplices[:, [a, b]] for a in range(dim + 1) for b in range(a + 1, dim + 1)]
    e = np.sort(np.vstack(pairs), axis=1)
    out: np.ndarray = np.unique(e, axis=0)
    return out


def shape_graph(pos: np.ndarray, kind: str, degree: np.ndarray | None = None) -> np.ndarray:
    """Edges of the shape graph of a point set: gabriel, rng, emst, or knn (k = degree per point)."""
    pos = np.asarray(pos, dtype=np.float64)
    n = len(pos)
    if n < 2:
        return np.zeros((0, 2), dtype=np.int64)
    if kind == "knn":
        if degree is None:
            raise ValueError("knn shape graph needs the vertex degrees")
        k_max = int(min(n - 1, max(1, degree.max())))
        _, idx = KDTree(pos).query(pos, k=k_max + 1)
        idx = np.asarray(idx).reshape(n, -1)
        rank = np.arange(idx.shape[1])
        take = (rank[None, :] >= 1) & (rank[None, :] <= degree[:, None]) & (idx != np.arange(n)[:, None])
        e = np.sort(np.column_stack([np.repeat(np.arange(n), idx.shape[1])[take.ravel()], idx[take]]), axis=1)
        return np.unique(e, axis=0) if len(e) else e
    d = _delaunay_edges(pos)
    if kind == "emst":
        w = np.linalg.norm(pos[d[:, 0]] - pos[d[:, 1]], axis=1) + 1e-300
        t = minimum_spanning_tree(sp.coo_matrix((w, (d[:, 0], d[:, 1])), shape=(n, n))).tocoo()
        return np.sort(np.column_stack([t.row, t.col]), axis=1).astype(np.int64)
    if kind not in ("gabriel", "rng"):
        raise ValueError(f"unknown shape graph {kind!r}; choose from {', '.join(SHAPE_GRAPHS)}")
    tree = KDTree(pos)
    # Gabriel: no other point strictly inside the ball with diameter pq. The
    # nearest point to the centre other than p and q is among its 3 nearest.
    p, q = pos[d[:, 0]], pos[d[:, 1]]
    length = np.linalg.norm(p - q, axis=1)
    near_d, near_i = tree.query(0.5 * (p + q), k=min(3, n))
    near_d, near_i = np.asarray(near_d).reshape(len(d), -1), np.asarray(near_i).reshape(len(d), -1)
    other = (near_i != d[:, :1]) & (near_i != d[:, 1:])
    first = np.where(other.any(axis=1), other.argmax(axis=1), 0)
    other_d = np.where(other.any(axis=1), near_d[np.arange(len(d)), first], np.inf)
    keep = other_d > 0.5 * length * (1 - 1e-12)
    if kind == "rng":
        # RNG: no point r with max(|pr|, |qr|) < |pq|. A point inside pq's Gabriel
        # ball is such a point, so RNG edges are Gabriel edges; test only those.
        for k in np.flatnonzero(keep):
            a, b = d[k]
            found = tree.query_ball_point(p[k], length[k] * (1 - 1e-12))
            cand = [v for v in found if v != a and v != b]
            if cand and (np.linalg.norm(pos[cand] - q[k], axis=1) < length[k] * (1 - 1e-12)).any():
                keep[k] = False
    out: np.ndarray = d[keep]
    return out


def shape_quality(positions: np.ndarray, edges: np.ndarray, kind: str = "gabriel") -> float:
    """Eades et al.'s Q_mu: mean Jaccard similarity between the graph and the drawing's shape graph."""
    n = len(positions)
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    degree = np.bincount(edges.ravel(), minlength=n)
    return mean_jaccard(n, edges, shape_graph(positions, kind, degree))


def community_separation(positions: np.ndarray, communities: np.ndarray, k: int = 10) -> float:
    """Mean fraction of each vertex's k nearest drawn neighbours that share its community."""
    n = len(positions)
    k = min(k, n - 1)
    _, idx = KDTree(np.asarray(positions, dtype=np.float64)).query(positions, k=k + 1)
    labels = np.asarray(communities)
    return float((labels[idx[:, 1:]] == labels[:, None]).mean())


def stress(
    positions: np.ndarray, edges: np.ndarray, max_pivots: int = 300, rng: np.random.Generator | None = None
) -> float:
    """Normalised Kamada-Kawai stress at the best uniform scale; lower is better.

    sum w (s |p_i - p_j| - d_ij)^2 / sum w d_ij^2 with w = d^-2, over all pairs
    when there are at most ``max_pivots`` vertices, otherwise over the pairs
    from ``max_pivots`` random pivot vertices to all others. The scale s is the
    least-squares optimum, so the value doesn't depend on drawing size.
    """
    pos = np.asarray(positions, dtype=np.float64)
    n = len(pos)
    if n < 2:
        return 0.0
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    a = sp.coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(n, n)).tocsr()
    rng = rng or np.random.default_rng(0)
    sources = np.arange(n) if n <= max_pivots else rng.choice(n, size=max_pivots, replace=False)
    dist = shortest_path(a, unweighted=True, directed=False, indices=sources)
    euclid = np.linalg.norm(pos[sources][:, None, :] - pos[None, :, :], axis=2)
    mask = np.isfinite(dist) & (dist > 0)
    d, e = dist[mask], euclid[mask]
    w = d**-2.0
    scale = float((w * d * e).sum() / max((w * e * e).sum(), 1e-300))
    return float((w * (scale * e - d) ** 2).sum() / (w * d * d).sum())


def _shape_metric(kind: str) -> Any:
    def metric(drawing: Drawing) -> MetricResult:
        return MetricResult(value=shape_quality(drawing.positions, drawing.edges, kind))

    return metric


for _kind, _label in (
    ("gabriel", "Gabriel graph"),
    ("rng", "relative neighbourhood graph"),
    ("emst", "Euclidean minimum spanning tree"),
    ("knn", "k nearest neighbours, k = degree"),
):
    register_metric(
        f"shape_{_kind}",
        f"Shape-based quality (Eades et al. 2017) with the {_label}: 0-1, higher is better",
        lower_is_better=False,
    )(_shape_metric(_kind))


@register_metric("stress", "Normalised Kamada-Kawai stress at the best scale (pivot-sampled on large graphs)")
def stress_metric(drawing: Drawing, *, pivots: int = 300, seed: int = 0) -> MetricResult:
    return MetricResult(value=stress(drawing.positions, drawing.edges, pivots, np.random.default_rng(seed)))
