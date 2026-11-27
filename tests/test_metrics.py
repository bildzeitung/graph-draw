import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph
from graph_draw.metrics import (
    MetricResult,
    SimpleDrawing,
    available_metrics,
    brute_force_crossings,
    count_crossings,
    crossings_per_segment,
    estimate_crossings,
    evaluate,
    get_metric,
    numba_available,
    register_metric,
)
from graph_draw.metrics import registry as registry_module

BACKENDS = [
    "numpy",
    pytest.param("numba", marks=pytest.mark.skipif(not numba_available(), reason="no numba")),
]


def _random_drawing(n, m, seed):
    rng = np.random.default_rng(seed)
    return rng.uniform(0, 1, (n, 2)), np.array(list(nx.gnm_random_graph(n, m, seed=seed).edges))


# --------------------------------------------------------------------------- crossing definition


def test_two_crossing_segments():
    pos = np.array([[0, 0], [2, 2], [0, 2], [2, 0]], dtype=float)
    assert count_crossings(pos, np.array([[0, 1], [2, 3]])) == 1


@pytest.mark.parametrize(
    ("positions", "edges", "why"),
    [
        ([[0, 0], [1, 1], [2, 0]], [[0, 1], [1, 2]], "shared vertex"),
        ([[0, 0], [2, 0], [1, 0], [1, 1]], [[0, 1], [2, 3]], "T-junction: endpoint touches interior"),
        ([[0, 0], [2, 0], [1, 0], [3, 0]], [[0, 1], [2, 3]], "collinear overlap"),
        ([[0, 0], [1, 0], [0, 1], [1, 1]], [[0, 1], [2, 3]], "parallel"),
        ([[0, 0], [1, 1], [3, 0], [2, 1]], [[0, 1], [2, 3]], "lines cross outside both segments"),
    ],
)
def test_non_crossings(positions, edges, why):
    pos, e = np.array(positions, dtype=float), np.array(edges)
    assert count_crossings(pos, e) == 0, why
    assert brute_force_crossings(pos, e) == 0, why


def test_planar_layouts_have_no_crossings():
    # Grid drawn on its integer lattice: every edge is axis-aligned and edges only meet at vertices.
    g = nx.convert_node_labels_to_integers(nx.grid_2d_graph(20, 20), label_attribute="xy")
    pos = np.array([g.nodes[v]["xy"] for v in g.nodes], dtype=float)
    assert count_crossings(pos, np.array(list(g.edges))) == 0


# --------------------------------------------------------------------------- agreement


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize(("n", "m", "seed"), [(30, 50, 1), (200, 600, 2), (400, 3000, 3)])
def test_grid_count_matches_brute_force(backend, n, m, seed):
    pos, e = _random_drawing(n, m, seed)
    assert count_crossings(pos, e, backend=backend) == brute_force_crossings(pos, e)


@pytest.mark.parametrize("backend", BACKENDS)
def test_count_matches_brute_force_on_real_layout(backend):
    d = layout_graph(nx.barabasi_albert_graph(300, 2, seed=1), LayoutConfig(seed=1))
    assert count_crossings(d.positions, d.edges, backend=backend) == brute_force_crossings(
        d.positions, d.edges
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_per_segment_counts_sum_to_twice_total(backend):
    pos, e = _random_drawing(150, 500, 4)
    per = crossings_per_segment(pos, e, np.arange(len(e)), backend=backend)
    assert per.sum() == 2 * brute_force_crossings(pos, e)


def test_long_edges_and_degenerate_extent():
    # One very long edge crossing many short ones exercises cells far outside the typical size.
    short = [[[i, -0.1], [i, 0.1]] for i in range(1, 100)]
    segs = np.array([[[0, 0], [100, 0]], *short], dtype=float)
    pos = segs.reshape(-1, 2)
    edges = np.arange(len(pos)).reshape(-1, 2)
    assert count_crossings(pos, edges) == 99
    # All vertices on one line: zero-height extent.
    pos = np.column_stack([np.arange(6.0), np.zeros(6)])
    assert count_crossings(pos, np.array([[0, 3], [1, 4], [2, 5]])) == 0


# --------------------------------------------------------------------------- distinct points (CGAL style)


def test_distinct_points_merges_concurrent_crossings():
    # K6 on a regular hexagon: 15 crossing pairs, but the 3 long diagonals meet at the centre.
    th = np.linspace(0, 2 * np.pi, 7)[:-1]
    pos = np.column_stack([np.cos(th), np.sin(th)])
    e = np.array(list(nx.complete_graph(6).edges))
    assert count_crossings(pos, e) == 15
    assert count_crossings(pos, e, distinct_points=True) == 13


def test_distinct_points_keeps_nearby_but_distinct_crossings():
    pos, e = _random_drawing(1000, 3000, 0)
    assert count_crossings(pos, e, distinct_points=True) == count_crossings(pos, e)


# --------------------------------------------------------------------------- estimate


def test_estimate_is_exact_when_every_edge_sampled():
    pos, e = _random_drawing(100, 300, 5)
    est, err = estimate_crossings(pos, e, samples=10_000, rng=np.random.default_rng(0))
    assert (est, err) == (brute_force_crossings(pos, e), 0.0)


def test_estimate_is_within_a_few_standard_errors():
    pos, e = _random_drawing(500, 4000, 6)
    exact = count_crossings(pos, e)
    est, err = estimate_crossings(pos, e, samples=800, rng=np.random.default_rng(1))
    assert err > 0
    assert abs(est - exact) < 4 * err


# --------------------------------------------------------------------------- registry


def test_builtin_metrics_are_registered():
    names = {m.name for m in available_metrics()}
    assert {"crossings", "crossing_points", "crossings_estimate"} <= names
    assert get_metric("crossings").lower_is_better


def test_evaluate_with_options():
    pos, e = _random_drawing(80, 200, 7)
    results = evaluate(
        SimpleDrawing(pos, e),
        ["crossings", "crossings_estimate"],
        {"crossings_estimate": {"samples": 50, "seed": 3}},
    )
    exact = brute_force_crossings(pos, e)
    assert results["crossings"].value == exact
    assert results["crossings"].details["per_edge"] == pytest.approx(exact / len(e))
    assert results["crossings_estimate"].stderr is not None


def test_register_custom_metric(monkeypatch):
    monkeypatch.setattr(registry_module, "_REGISTRY", dict(registry_module._REGISTRY))

    @register_metric("mean_edge_length", "Mean edge length")
    def mean_edge_length(drawing):
        p = drawing.positions
        return MetricResult(
            float(np.linalg.norm(p[drawing.edges[:, 0]] - p[drawing.edges[:, 1]], axis=1).mean())
        )

    d = SimpleDrawing(np.array([[0.0, 0.0], [3.0, 4.0]]), np.array([[0, 1]]))
    assert evaluate(d, ["mean_edge_length"])["mean_edge_length"].value == 5.0
    with pytest.raises(ValueError, match="already registered"):
        register_metric("mean_edge_length", "again")(mean_edge_length)


def test_unknown_metric():
    with pytest.raises(KeyError, match="unknown metric"):
        get_metric("nope")
