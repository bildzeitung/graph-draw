"""Finest-level stress refinement (research program 4.3)."""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph
from graph_draw.algorithm import stress as sgd
from graph_draw.metrics import stress


def _edges(g: nx.Graph) -> np.ndarray:
    g = nx.convert_node_labels_to_integers(g)
    return np.array(list(g.edges), dtype=np.int64)


def test_schedule_runs_from_eta_max_down_to_eta_min() -> None:
    etas = sgd.schedule(10, 0.0, 6.0)
    assert etas[0] == pytest.approx(36.0)
    assert etas[-1] == pytest.approx(sgd.ETA_MIN)
    assert np.all(np.diff(etas) < 0)
    assert sgd.schedule(5, 2.0, 6.0)[0] == pytest.approx(2.0)
    assert len(sgd.schedule(1, 0.0, 3.0)) == 1


def test_compiled_epoch_matches_reference() -> None:
    kernels = sgd._kernels()
    if kernels is None:
        pytest.skip("Numba not installed")
    n = 30
    edges = _edges(nx.random_labeled_tree(n, seed=1))
    rng = np.random.default_rng(0)
    pos = rng.normal(size=(n, 2))
    i, j = np.triu_indices(n, k=1)
    from scipy.sparse.csgraph import shortest_path

    from graph_draw.algorithm.graph_ops import adjacency_matrix

    d = shortest_path(adjacency_matrix(n, edges), unweighted=True, directed=False)[i, j]
    w = d**-2.0
    order = rng.permutation(len(d))
    a, b = pos.copy(), pos.copy()
    sgd.epoch(a, i, j, d, w, 3.0, order)
    kernels.epoch(b, i, j, d, w, 3.0, order)
    np.testing.assert_allclose(a, b, rtol=1e-10, atol=1e-12)


@pytest.mark.parametrize("eta_max", [0.0, 1.0])
def test_refinement_lowers_stress_and_keeps_scale(eta_max: float) -> None:
    g = nx.grid_2d_graph(8, 8)
    edges = _edges(g)
    plain = layout_graph(g, LayoutConfig(seed=0)).positions
    refined = layout_graph(g, LayoutConfig(seed=0, stress_epochs=15, stress_eta_max=eta_max)).positions
    assert stress(refined, edges) < stress(plain, edges)
    size = np.ptp(plain, axis=0).max()
    assert 0.5 * size < np.ptp(refined, axis=0).max() < 2.0 * size


def test_refinement_is_off_by_default_and_skips_large_graphs() -> None:
    g = nx.cycle_graph(40)
    plain = layout_graph(g, LayoutConfig(seed=2)).positions
    skipped = layout_graph(g, LayoutConfig(seed=2, stress_epochs=10, stress_max_vertices=39)).positions
    np.testing.assert_array_equal(plain, skipped)


def test_refinement_is_deterministic() -> None:
    g = nx.petersen_graph()
    cfg = LayoutConfig(seed=5, stress_epochs=10)
    np.testing.assert_array_equal(layout_graph(g, cfg).positions, layout_graph(g, cfg).positions)


def test_refinement_works_in_3d() -> None:
    g = nx.hypercube_graph(4)
    pos = layout_graph(g, LayoutConfig(seed=0, stress_epochs=10), dimensions=3).positions
    assert pos.shape == (16, 3) and np.isfinite(pos).all()


def test_negative_settings_are_rejected() -> None:
    bads: list[dict[str, Any]] = [
        {"stress_epochs": -1},
        {"stress_eta_max": -1.0},
        {"stress_max_vertices": -1},
    ]
    for bad in bads:
        with pytest.raises(ValueError):
            LayoutConfig(**bad).validate()
