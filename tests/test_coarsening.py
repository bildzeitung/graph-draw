from itertools import pairwise

import networkx as nx
import numpy as np

from graph_draw.algorithm.coarsening import build_hierarchy
from graph_draw.algorithm.interpolation import interpolate


def _edges(g):
    return np.array(list(g.edges))


def test_hierarchy_shrinks_until_coarsest_size():
    g = nx.convert_node_labels_to_integers(nx.grid_2d_graph(10, 10))
    levels = build_hierarchy(100, _edges(g), 5, np.random.default_rng(1))
    sizes = [lv.n for lv in levels]
    assert sizes[0] == 100 and sizes[-1] < 5
    assert all(a > b for a, b in pairwise(sizes))
    # Each coarse vertex aggregates one or two fine vertices; weights are preserved.
    for fine, coarse in pairwise(levels):
        assert fine.coarse_of is not None
        counts = np.bincount(fine.coarse_of)
        assert set(counts.tolist()) <= {1, 2}
        assert coarse.weights.sum() == fine.weights.sum()


def test_coarse_graphs_stay_simple_and_connected():
    g = nx.convert_node_labels_to_integers(nx.triangular_lattice_graph(8, 12))
    levels = build_hierarchy(g.number_of_nodes(), _edges(g), 5, np.random.default_rng(2))
    for lv in levels:
        assert (lv.edges[:, 0] < lv.edges[:, 1]).all()
        assert len(np.unique(lv.edges, axis=0)) == len(lv.edges)
        h = nx.Graph(lv.edges.tolist())
        h.add_nodes_from(range(lv.n))
        assert nx.is_connected(h)


def test_coarsest_level_has_no_mapping():
    g = nx.convert_node_labels_to_integers(nx.cycle_graph(20))
    levels = build_hierarchy(20, _edges(g), 5, np.random.default_rng(3))
    assert levels[-1].coarse_of is None
    assert all(lv.coarse_of is not None for lv in levels[:-1])


def test_interpolation_separates_collapsed_pairs():
    # A single edge collapses to one coarse vertex; both ends start at the same place
    # and must be pulled apart so the strut direction is defined.
    rng = np.random.default_rng(4)
    levels = build_hierarchy(2, np.array([[0, 1]]), 2, rng)
    pos = interpolate(levels[0], np.zeros((1, 2)), 1.0, rng)
    assert np.linalg.norm(pos[0] - pos[1]) > 0


def test_interpolation_separates_coincident_vertices_from_different_pairs():
    # Chain matched as (0,1), (2,3), (4,5): Algorithm 6 puts 1 and 2 (and 3 and 4) at the same point.
    from graph_draw.algorithm.coarsening import Level

    lv = Level(n=6, edges=np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5]]), weights=np.ones(6))
    lv.coarse_of = np.array([0, 0, 1, 1, 2, 2])
    pos = interpolate(lv, np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]]), 1.0, np.random.default_rng(0))
    d = np.linalg.norm(pos[:, None] - pos[None, :], axis=2) + np.eye(6)
    assert d.min() > 0.01
    assert d.min() < 1.0  # perturbation stays under one strut length
