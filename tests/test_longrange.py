"""Sampled long-range struts (research program 4.5)."""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph
from graph_draw.algorithm import longrange
from graph_draw.algorithm.longrange import LongRange, pivot_distances
from graph_draw.metrics import community_separation


def _grid(side: int) -> tuple[int, np.ndarray, np.ndarray]:
    """A side x side grid: vertex count, edges, and exact distances (Manhattan)."""
    g = nx.convert_node_labels_to_integers(nx.grid_2d_graph(side, side), ordering="sorted")
    xy = np.array([(k // side, k % side) for k in range(side * side)])
    exact = np.abs(xy[:, None] - xy[None]).sum(axis=2)
    return side * side, np.array(list(g.edges), dtype=np.int64), exact


def test_landmark_distance_is_a_lower_bound() -> None:
    n, edges, exact = _grid(15)
    marks = pivot_distances(n, edges, 6, np.random.default_rng(0))
    assert marks.shape == (6, n)
    i, j = np.triu_indices(n, k=1)
    lower = np.abs(marks[:, i] - marks[:, j]).max(axis=0)
    assert (lower <= exact[i, j]).all()
    # Farthest-point pivots start at the corners of a grid, where the bound is exact along rows and columns.
    assert (lower == exact[i, j]).mean() > 0.5


@pytest.mark.parametrize("mode", ["push", "spring"])
@pytest.mark.parametrize("dim", [2, 3])
@pytest.mark.parametrize("exact", [True, False])
def test_compiled_matches_numpy(monkeypatch: pytest.MonkeyPatch, mode: str, dim: int, exact: bool) -> None:
    pytest.importorskip("numba")
    if not exact:
        monkeypatch.setattr(longrange, "EXACT_LIMIT", 10)
    n, edges, _ = _grid(30)
    far = LongRange(n, edges, 8, 2.0, mode, 8, np.random.default_rng(0))
    assert (far.exact is not None) == exact
    pos = np.random.default_rng(1).normal(size=(n, dim)) * 20.0
    a = far.terms(pos, 4.0, np.random.default_rng(2))
    b = far.terms(pos, 4.0, np.random.default_rng(2), compiled=False)
    np.testing.assert_allclose(a[0], b[0], rtol=1e-12, atol=1e-9)
    np.testing.assert_array_equal(a[1], b[1])


def test_push_only_acts_on_pairs_drawn_too_close() -> None:
    n, edges, _ = _grid(10)
    pos = np.random.default_rng(1).normal(size=(n, 2))
    push = LongRange(n, edges, 6, 1.0, "push", 4, np.random.default_rng(0))
    spring = LongRange(n, edges, 6, 1.0, "spring", 4, np.random.default_rng(0))
    # Tiny struts: every pair is drawn further apart than its length, so nothing pushes.
    total, count = push.terms(pos * 1e3, 1e-3, np.random.default_rng(2))
    assert count.sum() == 0 and not total.any()
    # A spring acts on every sampled pair at distance >= 3, near or far.
    _, count = spring.terms(pos * 1e3, 1e-3, np.random.default_rng(2))
    assert count.sum() > 0.5 * 6 * n
    # Huge struts: every pair at distance >= 3 is too close, so push and spring agree.
    a = push.terms(pos, 1e3, np.random.default_rng(2))
    b = spring.terms(pos, 1e3, np.random.default_rng(2))
    np.testing.assert_array_equal(a[1], b[1])


def test_struts_point_away_from_the_partner() -> None:
    # A path: far ends get pushed outwards along it.
    n = 20
    edges = np.array([[k, k + 1] for k in range(n - 1)])
    pos = np.column_stack([np.arange(n) * 0.1, np.zeros(n)])
    far = LongRange(n, edges, 30, 1.0, "push", 4, np.random.default_rng(0))
    total, count = far.terms(pos, 2.0, np.random.default_rng(1))
    assert count[0] > 0 and count[-1] > 0
    mean_end = total / np.maximum(count, 1)[:, None]
    assert mean_end[0, 0] < pos[0, 0] and mean_end[-1, 0] > pos[-1, 0]


def test_layout_with_long_range_struts() -> None:
    g = nx.connected_caveman_graph(6, 8)  # cliques: also exercises levels with no pair at distance >= 3
    for dims in (2, 3):
        cfg = LayoutConfig(seed=0, long_range_samples=8, long_range_weight=4.0)
        d = layout_graph(g, cfg, dimensions=dims)
        assert d.positions.shape == (48, dims) and np.isfinite(d.positions).all()
    # Off by default, and the default layout draws no extra random numbers.
    a = layout_graph(g, LayoutConfig(seed=3)).positions
    b = layout_graph(g, LayoutConfig(seed=3, long_range_samples=0, long_range_mode="spring")).positions
    np.testing.assert_array_equal(a, b)


def test_long_range_separates_sparse_communities() -> None:
    # Ten sparse 30-vertex communities, almost disjoint: the case 4.5 is for.
    g = nx.planted_partition_graph(10, 30, 0.25, 0.003, seed=0)
    labels = np.repeat(np.arange(10), 30)

    def separation(seed: int, **options: Any) -> float:
        return community_separation(layout_graph(g, LayoutConfig(seed=seed, **options)).positions, labels)

    off = [separation(s) for s in range(2)]
    on = [separation(s, long_range_samples=8, long_range_weight=4.0) for s in range(2)]
    assert min(on) > max(off) + 0.15


@pytest.mark.parametrize(
    "bad",
    [
        {"long_range_samples": -1},
        {"long_range_pivots": 0},
        {"long_range_mode": "pull"},
        {"long_range_weight": -1},
    ],
)
def test_config_validation(bad: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="long_range"):
        LayoutConfig(**bad).validate()  # ty: ignore[invalid-argument-type]


def test_disc_radii_lengthen_long_range_struts() -> None:
    n, edges, _ = _grid(30)
    far = LongRange(n, edges, 8, 1.0, "push", 8, np.random.default_rng(0))
    pos = np.random.default_rng(1).normal(size=(n, 2)) * 20.0
    extra = np.random.default_rng(3).uniform(0.0, 5.0, n)
    plain = far.terms(pos, 4.0, np.random.default_rng(2))
    wide = far.terms(pos, 4.0, np.random.default_rng(2), extra=extra)
    assert wide[1].sum() > plain[1].sum()  # longer push struts: more pairs drawn too close
    if longrange._kernels() is not None:
        slow = far.terms(pos, 4.0, np.random.default_rng(2), compiled=False, extra=extra)
        np.testing.assert_allclose(wide[0], slow[0], rtol=1e-12, atol=1e-9)
        np.testing.assert_array_equal(wide[1], slow[1])
