"""Per-level interlevel scale: fixed omega and the adaptive modes (thesis §6.1, Hu)."""

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph
from graph_draw.algorithm.coarsening import build_hierarchy
from graph_draw.algorithm.multiscale import edge_strut_lengths, interlevel_factors
from graph_draw.config import load_config


def _levels(g, prune=True, seed=0):
    g = nx.convert_node_labels_to_integers(g)
    return build_hierarchy(
        g.number_of_nodes(), np.array(list(g.edges)), 5, np.random.default_rng(seed), prune=prune
    )


def test_fixed_mode_is_omega_to_the_k():
    levels = _levels(nx.grid_2d_graph(20, 20))
    lengths = edge_strut_lengths(LayoutConfig(interlevel_scale=1.7, edge_strut_length=2.0), levels)
    assert lengths.tolist() == [2.0 * 1.7**k for k in range(len(levels))]


def test_vertices_mode_uses_the_vertex_ratio():
    levels = _levels(nx.grid_2d_graph(20, 20))
    cfg = LayoutConfig(interlevel_mode="vertices", interlevel_exponent=0.5)
    expected = [(levels[k].n / levels[k + 1].n) ** 0.5 for k in range(len(levels) - 1)]
    assert interlevel_factors(cfg, levels) == pytest.approx(expected)
    lengths = edge_strut_lengths(cfg, levels)
    assert lengths[0] == 1.0
    assert lengths[1:] / lengths[:-1] == pytest.approx(expected)


def test_diameter_mode_on_a_path_halves_with_each_level():
    # Matching a path roughly halves both its vertex count and its diameter.
    levels = _levels(nx.path_graph(257), prune=False)
    factors = interlevel_factors(LayoutConfig(interlevel_mode="diameter"), levels)
    assert (factors >= 1.0).all()
    assert np.median(factors) == pytest.approx(2.0, rel=0.25)


@pytest.mark.parametrize("mode", ["vertices", "diameter"])
def test_adaptive_layouts_are_finite(mode):
    for g in (nx.grid_2d_graph(15, 15), nx.balanced_tree(3, 5), nx.star_graph(60)):
        d = layout_graph(nx.convert_node_labels_to_integers(g), LayoutConfig(seed=1, interlevel_mode=mode))
        assert np.isfinite(d.positions).all()


def test_thesis_preset_keeps_fixed_omega():
    from graph_draw import layout_preset

    assert layout_preset("thesis").interlevel_mode == "fixed"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[layout]\ninterlevel_mode = "auto"\n', "interlevel_mode must be one of"),
        ("[layout]\ninterlevel_exponent = 0\n", "interlevel_exponent must be > 0"),
    ],
)
def test_config_validation(tmp_path, text, message):
    p = tmp_path / "c.toml"
    p.write_text(text)
    with pytest.raises(ValueError, match=message):
        load_config(p)


def test_excess_mode_equals_fixed_without_pruned_levels():
    # Matching alone never more than halves a graph, so "excess" is plain fixed omega here.
    levels = _levels(nx.grid_2d_graph(20, 20))
    fixed = interlevel_factors(LayoutConfig(interlevel_scale=1.5), levels)
    excess = interlevel_factors(LayoutConfig(interlevel_mode="excess", interlevel_scale=1.5), levels)
    assert excess.tolist() == fixed.tolist()


def test_excess_mode_raises_omega_where_leaves_are_pruned():
    levels = _levels(nx.balanced_tree(6, 4))
    cfg = LayoutConfig(interlevel_mode="excess", interlevel_scale=1.5, interlevel_exponent=1.0)
    factors = interlevel_factors(cfg, levels)
    ratios = np.array([levels[k].n / levels[k + 1].n for k in range(len(levels) - 1)])
    assert factors == pytest.approx(1.5 * np.maximum(ratios / 2, 1.0))
    assert factors.max() > 1.5


def test_default_mode_is_excess():
    assert LayoutConfig().interlevel_mode == "excess"


def test_default_layout_is_bit_identical_to_fixed_without_pruned_levels():
    g = nx.convert_node_labels_to_integers(nx.grid_2d_graph(25, 25))
    a = layout_graph(g, LayoutConfig(seed=4)).positions
    b = layout_graph(g, LayoutConfig(seed=4, interlevel_mode="fixed")).positions
    assert np.array_equal(a, b)
