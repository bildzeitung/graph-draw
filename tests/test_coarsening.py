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


# --------------------------------------------------------------------------- pruned coarsening


def _groups(level):
    groups = {}
    for v, c in enumerate(level.coarse_of.tolist()):
        groups.setdefault(c, []).append(v)
    return list(groups.values())


def test_pruned_coarsening_peels_trees_and_stars():
    tree = nx.balanced_tree(6, 4)  # 1,555 vertices
    walshaw = build_hierarchy(tree.number_of_nodes(), _edges(tree), 5, np.random.default_rng(0))
    pruned = build_hierarchy(tree.number_of_nodes(), _edges(tree), 5, np.random.default_rng(0), prune=True)
    assert len(walshaw) > 50
    assert len(pruned) <= 6
    star = nx.star_graph(200)
    assert len(build_hierarchy(201, _edges(star), 5, np.random.default_rng(0), prune=True)) == 2


def test_pruned_groups_are_single_pair_or_hub_with_leaves():
    g = nx.convert_node_labels_to_integers(nx.barabasi_albert_graph(300, 1, seed=2))
    levels = build_hierarchy(300, _edges(g), 5, np.random.default_rng(3), prune=True)
    for fine, coarse in pairwise(levels):
        h = nx.Graph(fine.edges.tolist())
        h.add_nodes_from(range(fine.n))
        for group in _groups(fine):
            hub_of = fine.hub_of if fine.hub_of is not None else np.full(fine.n, -1)
            leaves = [v for v in group if hub_of[v] >= 0]
            if leaves:
                hubs = {int(hub_of[v]) for v in leaves}
                assert len(hubs) == 1 and set(group) == hubs | set(leaves)
                assert all(h.degree(v) == 1 for v in leaves)
            else:
                assert len(group) <= 2
                if len(group) == 2:
                    assert h.has_edge(*group)
        assert coarse.weights.sum() == fine.weights.sum()
        c = nx.Graph(coarse.edges.tolist())
        c.add_nodes_from(range(coarse.n))
        assert nx.is_connected(c)


def test_without_prune_hub_of_is_unset():
    g = nx.convert_node_labels_to_integers(nx.balanced_tree(2, 5))
    levels = build_hierarchy(g.number_of_nodes(), _edges(g), 5, np.random.default_rng(0))
    assert all(lv.hub_of is None for lv in levels)


def test_leaves_fan_into_the_widest_gap():
    from graph_draw.algorithm.interpolation import place_leaves

    # Hub 0 at the origin with non-leaf neighbours to the east (1) and north (2); leaves 3 and 4.
    pos = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 0.0], [0.0, 0.0]])
    edges = np.array([[0, 1], [0, 2], [0, 3], [0, 4]])
    hub_of = np.array([-1, -1, -1, 0, 0])
    out = place_leaves(pos, hub_of, edges, 2.0, np.random.default_rng(0))
    assert np.allclose(np.linalg.norm(out[3:] - out[0], axis=1), 2.0)
    # The widest gap runs from north round through west and south to east: leaves land west/south-west.
    assert (out[3:, 0] < 0).any() and (out[3:, 1] < 0).any()
    assert np.allclose(out[:3], pos[:3])


# --------------------------------------------------------------------------- two-hop matching


def _between_hubs(hubs: int, middle: int) -> nx.Graph:
    """``middle`` degree-2 vertices, each joined to a pair of ``hubs`` hubs: matching alone stalls."""
    g = nx.Graph()
    for k in range(middle):
        a, b = k % hubs, (k // hubs + k + 1) % hubs
        g.add_edges_from([(hubs + k, a), (hubs + k, b if b != a else (a + 1) % hubs)])
    return g


def test_two_hop_matching_unsticks_vertices_between_hubs():
    g = nx.convert_node_labels_to_integers(nx.complete_bipartite_graph(2, 300))
    walshaw = build_hierarchy(302, _edges(g), 5, np.random.default_rng(0))
    pruned = build_hierarchy(302, _edges(g), 5, np.random.default_rng(0), prune=True)
    assert len(walshaw) > 100  # one hub-neighbour pair per level
    assert len(pruned) <= 12
    for fine, coarse in pairwise(pruned):
        h = nx.Graph(fine.edges.tolist())
        for group in _groups(fine):
            assert len(group) <= 2
            if len(group) == 2:  # matched along an edge, or two hops apart through a shared neighbour
                u, v = group
                assert h.has_edge(u, v) or set(h[u]) & set(h[v])
        assert coarse.weights.sum() == fine.weights.sum()
        c = nx.Graph(coarse.edges.tolist())
        c.add_nodes_from(range(coarse.n))
        assert nx.is_connected(c)


def test_vertices_between_hubs_lay_out():
    from graph_draw import LayoutConfig, layout_graph

    g = _between_hubs(6, 600)  # was a LayoutError: 100+ levels overflow the strut lengths
    d = layout_graph(g, LayoutConfig(seed=0))
    assert np.isfinite(d.positions).all()


def test_two_hop_matching_leaves_levels_that_do_not_stall_alone(monkeypatch):
    from graph_draw.algorithm import coarsening

    def fail(*args):
        raise AssertionError("two-hop matching ran on a level that did not stall")

    monkeypatch.setattr(coarsening, "two_hop_pairs", fail)
    for g in (nx.grid_2d_graph(30, 30), nx.balanced_tree(3, 6), nx.barabasi_albert_graph(500, 2, seed=1)):
        g = nx.convert_node_labels_to_integers(g)
        for seed in range(3):
            build_hierarchy(g.number_of_nodes(), _edges(g), 5, np.random.default_rng(seed), prune=True)


def test_neighbourhood_matchings_pair_inside_dense_groups():
    # Ten 6-cliques in a ring: shared-neighbour matchings pair across cliques far less often.
    g = nx.connected_caveman_graph(10, 6)
    edges = _edges(g)

    def across(matching):
        count = 0
        for seed in range(20):
            levels = build_hierarchy(60, edges, 5, np.random.default_rng(seed), matching=matching)
            c = levels[0].coarse_of
            assert c is not None
            count += sum(1 for u, v in edges.tolist() if c[u] == c[v] and u // 6 != v // 6)
        return count

    lightest = across("lightest")
    assert across("shared") < lightest / 3
    assert across("jaccard") < lightest / 2


def test_neighbourhood_matchings_keep_hierarchies_valid():
    g = nx.convert_node_labels_to_integers(nx.les_miserables_graph())
    for matching in ("shared", "jaccard", "lightest_shared", "lightest_jaccard"):
        for prune in (False, True):
            levels = build_hierarchy(
                g.number_of_nodes(), _edges(g), 5, np.random.default_rng(0), prune, matching
            )
            assert levels[-1].n < 5
            for fine, coarse in pairwise(levels):
                assert coarse.weights.sum() == fine.weights.sum()
                h = nx.Graph(coarse.edges.tolist())
                h.add_nodes_from(range(coarse.n))
                assert nx.is_connected(h)
