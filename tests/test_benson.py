"""Strut sparsification, stopping tolerance and weighted energy (M. Benson, 2019-2020)."""

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph
from graph_draw.algorithm.graph_ops import neighbour_of_neighbour_pairs
from graph_draw.algorithm.smoothing import smooth
from graph_draw.algorithm.struts import cap_struts, choose_struts, round_robin_struts
from graph_draw.config import load_config


def _graph(seed=1):
    g = nx.convert_node_labels_to_integers(nx.barabasi_albert_graph(200, 3, seed=seed))
    return g.number_of_nodes(), np.array(list(g.edges)), g


def _as_set(pairs):
    return {tuple(p) for p in pairs.tolist()}


@pytest.mark.parametrize("scheme", ["cap", "round_robin"])
def test_sparsified_struts_are_a_subset_of_distance_two_pairs(scheme):
    n, e, _ = _graph()
    all_pairs = _as_set(neighbour_of_neighbour_pairs(n, e))
    chosen = choose_struts(n, e, scheme, 1.0, np.random.default_rng(0))
    assert _as_set(chosen) <= all_pairs
    assert len(chosen) == len(_as_set(chosen))  # no duplicates
    assert (chosen[:, 0] < chosen[:, 1]).all()
    assert len(chosen) < len(all_pairs) / 2


def test_cap_keeps_at_least_the_limit_where_possible():
    n, e, _ = _graph()
    pairs = neighbour_of_neighbour_pairs(n, e)
    degree = np.bincount(e.ravel(), minlength=n)
    available = np.bincount(pairs.ravel(), minlength=n)
    kept = cap_struts(pairs, degree, 2.0, np.random.default_rng(1))
    count = np.bincount(kept.ravel(), minlength=n)
    # A strut is only dropped while both ends stay above their limit, so no
    # vertex falls below min(limit, struts it had).
    assert (count >= np.minimum(np.maximum(1, 2.0 * degree), available) - 1e-9).all()


def test_round_robin_gives_every_vertex_a_strut_and_respects_threshold():
    n, e, _ = _graph()
    degree = np.bincount(e.ravel(), minlength=n)
    pairs = round_robin_struts(n, e, degree, 1.0, np.random.default_rng(2))
    count = np.bincount(pairs.ravel(), minlength=n)
    has_candidates = np.bincount(neighbour_of_neighbour_pairs(n, e).ravel(), minlength=n) > 0
    assert (count[has_candidates] >= 1).all()
    # A vertex only adds struts while below its threshold; others may add to it.
    assert len(pairs) <= int(np.ceil(degree).sum())


@pytest.mark.parametrize("alpha", [0.5, 1.0, 3.0])
@pytest.mark.parametrize("graph", ["ba", "grid", "tree", "star"])
def test_compiled_samplers_match_python(graph, alpha):
    pytest.importorskip("numba")
    g = {
        "ba": nx.barabasi_albert_graph(300, 4, seed=3),
        "grid": nx.grid_2d_graph(12, 15),
        "tree": nx.balanced_tree(3, 4),
        "star": nx.star_graph(40),
    }[graph]
    g = nx.convert_node_labels_to_integers(g)
    n, e = g.number_of_nodes(), np.array(list(g.edges))
    degree = np.bincount(e.ravel(), minlength=n)
    pairs = neighbour_of_neighbour_pairs(n, e)
    for seed in range(3):
        fast = cap_struts(pairs, degree, alpha, np.random.default_rng(seed))
        slow = cap_struts(pairs, degree, alpha, np.random.default_rng(seed), compiled=False)
        assert np.array_equal(fast, slow)
        fast = round_robin_struts(n, e, degree, alpha, np.random.default_rng(seed))
        slow = round_robin_struts(n, e, degree, alpha, np.random.default_rng(seed), compiled=False)
        assert np.array_equal(fast, slow)


def test_more_alpha_keeps_more_struts():
    n, e, _ = _graph()
    sizes = [len(choose_struts(n, e, "cap", a, np.random.default_rng(0))) for a in (1, 2, 4, 8)]
    assert sizes == sorted(sizes)


def test_tolerance_stops_early():
    _, e, g = _graph()
    pos = np.random.default_rng(0).uniform(-10, 10, (g.number_of_nodes(), 2))
    seen = []
    smooth(
        pos,
        e,
        500,
        1.0,
        2.0,
        1.0,
        np.random.default_rng(0),
        on_iteration=lambda i, p: seen.append(i),
        tolerance=1e-2,
    )
    assert 1 < len(seen) < 500


def test_local_kamada_kawai_weights_straighten_a_path():
    # alpha=0, beta=2, gamma=1/2 with strut lengths 1 and 2 is Kamada-Kawai stress at distance <= 2:
    # its minimum is the straight path with unit edges (Benson, 2020).
    pos = np.random.default_rng(1).uniform(-1, 1, (3, 2))
    # Convergence is slow (the centroid term still damps each step), so run long.
    out = smooth(
        pos,
        np.array([[0, 1], [1, 2]]),
        4000,
        1.0,
        2.0,
        0.0,
        np.random.default_rng(0),
        weights=(0.0, 2.0, 0.5),
    )
    assert np.linalg.norm(out[0] - out[1]) == pytest.approx(1.0, abs=1e-3)
    assert np.linalg.norm(out[0] - out[2]) == pytest.approx(2.0, abs=1e-3)


def test_default_sampling_and_weights_are_the_thesis_model():
    _, _, g = _graph()
    base = layout_graph(g, LayoutConfig(seed=3)).positions
    explicit = layout_graph(
        g,
        LayoutConfig(seed=3, strut_sampling="all", elastic_weight=1, edge_strut_weight=1, strut_weight=1),
    ).positions
    assert np.array_equal(base, explicit)


@pytest.mark.parametrize("scheme", ["cap", "round_robin"])
def test_layout_with_sparsified_struts(scheme):
    _, _, g = _graph()
    d = layout_graph(g, LayoutConfig(seed=4, strut_sampling=scheme, strut_alpha=2.0))
    assert np.isfinite(d.positions).all()


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[layout]\nstrut_sampling = "half"\n', "strut_sampling must be one of"),
        ("[layout]\nstrut_alpha = -1\n", "strut_alpha"),
        ("[layout]\nelastic_weight = -0.5\n", "elastic_weight"),
    ],
)
def test_config_validation(tmp_path, text, message):
    p = tmp_path / "c.toml"
    p.write_text(text)
    with pytest.raises(ValueError, match=message):
        load_config(p)
