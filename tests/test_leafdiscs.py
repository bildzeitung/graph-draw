"""Leaf discs: hubs and their leaves laid out as one disc."""

from __future__ import annotations

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph
from graph_draw.algorithm.leafdiscs import (
    _shares,
    column_half_lengths,
    edge_lengths,
    leaf_hubs,
    place_on_rings,
    place_twins,
    room,
    twin_reps,
)


def _star_of_stars(arms: int, leaves: int) -> nx.Graph:
    """A centre joined to ``arms`` hubs, each with ``leaves`` leaves (like bench_starOfStars)."""
    g = nx.Graph()
    nxt = arms + 1
    for a in range(1, arms + 1):
        g.add_edge(0, a)
        for _ in range(leaves):
            g.add_edge(a, nxt)
            nxt += 1
    h = nx.Graph()
    h.add_nodes_from(sorted(g))  # node order = label: position row v is vertex v
    h.add_edges_from(g.edges)
    return h


def test_leaf_hubs() -> None:
    star = np.array([[0, k] for k in range(1, 6)])
    assert leaf_hubs(6, star).tolist() == [-1, 0, 0, 0, 0, 0]
    path = np.array([[0, 1], [1, 2], [2, 3]])
    assert leaf_hubs(4, path).tolist() == [1, -1, -1, 2]
    assert leaf_hubs(2, np.array([[0, 1]])).tolist() == [-1, -1]  # no hub in a single edge


def test_shares_are_proportional_and_complete() -> None:
    counts = _shares(10, np.array([1.0, 2.0, 7.0]))
    assert counts.sum() == 10 and counts.tolist() == [1, 2, 7]
    assert _shares(3, np.array([1.0, 1.0, 1.0, 1.0])).sum() == 3


def test_leaves_go_on_the_ring_between_the_other_neighbours() -> None:
    # Hub 0 with core neighbours 1 (east) and 2 (west), joined to each other, and leaves 3..8.
    edges = np.array([[0, 1], [0, 2], [1, 2], *[[0, k] for k in range(3, 9)]])
    pos = np.zeros((9, 2))
    pos[1], pos[2] = [5.0, 0.0], [-5.0, 0.0]
    hub_of = leaf_hubs(9, edges)
    rho = np.full(9, 2.0)
    out = place_on_rings(pos, hub_of, edges, rho, np.random.default_rng(0))
    leaf = out[3:]
    np.testing.assert_allclose(np.linalg.norm(leaf, axis=1), 2.0)
    assert (np.abs(leaf[:, 1]) > 1e-9).all()  # none on the east-west line of the core edges
    assert (leaf[:, 1] > 0).sum() == 3  # two equal gaps share the six leaves evenly


def test_edges_hold_neighbouring_discs_apart() -> None:
    # A centre (0) with six disc neighbours: its edges reach the ring their discs fit on.
    edges = np.array([[0, k] for k in range(1, 7)])
    extra = np.array([0.0, *[4.0] * 6])
    np.testing.assert_allclose(edge_lengths(7, edges, extra, 1.0), 24.0 / np.pi)  # beats L + e = 5
    np.testing.assert_allclose(edge_lengths(4, edges[:3], extra[:4], 1.0), 5.0)  # three fit at L + e
    assert (edge_lengths(7, edges, np.zeros(7), 1.0) == 1.0).all()  # no discs: plain edge struts


def test_room_is_half_the_nearest_distance() -> None:
    pos = np.array([[0.0, 0.0], [4.0, 0.0], [10.0, 0.0]])
    out = room(pos, np.arange(3), np.full(3, 100.0))
    np.testing.assert_allclose(out, [2.0, 2.0, 3.0])


@pytest.mark.parametrize("dims", [2, 3])
def test_discs_do_not_overlap(dims: int) -> None:
    g = _star_of_stars(12, 60)
    d = layout_graph(g, LayoutConfig(seed=0, leaf_discs=True), dimensions=dims)
    pos = d.positions
    assert pos.shape == (g.number_of_nodes(), dims) and np.isfinite(pos).all()
    hubs = list(range(1, 13))
    radius = {h: max(np.linalg.norm(pos[v] - pos[h]) for v in g[h] if v != 0) for h in hubs}
    for k, a in enumerate(hubs):
        for b in hubs[k + 1 :]:
            assert np.linalg.norm(pos[a] - pos[b]) >= radius[a] + radius[b] - 1e-9
        # Every leaf of a hub sits at the same distance from it: a ring.
        dist = [np.linalg.norm(pos[v] - pos[a]) for v in g[a] if v != 0]
        np.testing.assert_allclose(dist, radius[a], rtol=1e-9)


def test_leaf_discs_draw_fewer_crossings_on_a_tree() -> None:
    from graph_draw.metrics import count_crossings

    g = nx.convert_node_labels_to_integers(nx.balanced_tree(4, 4))
    e = np.array(g.edges)
    off = count_crossings(layout_graph(g, LayoutConfig(seed=0, leaf_discs=False)).positions, e)
    on = count_crossings(layout_graph(g, LayoutConfig(seed=0)).positions, e)
    assert on < off


def test_on_by_default_and_off_in_the_thesis_preset() -> None:
    from graph_draw import layout_preset

    assert LayoutConfig().leaf_discs and not layout_preset("thesis").leaf_discs
    g = nx.convert_node_labels_to_integers(nx.balanced_tree(3, 4))
    a = layout_graph(g, LayoutConfig(seed=1)).positions
    b = layout_graph(g, LayoutConfig(seed=1, leaf_discs=True, leaf_spacing=0.25)).positions
    c = layout_graph(g, LayoutConfig(seed=1, leaf_discs=False)).positions
    np.testing.assert_array_equal(a, b)
    assert not np.array_equal(a, c)
    # With no leaves on any level (a cycle coarsens to cycles) the option changes nothing.
    grid = nx.cycle_graph(60)
    np.testing.assert_array_equal(
        layout_graph(grid, LayoutConfig(seed=1)).positions,
        layout_graph(grid, LayoutConfig(seed=1, leaf_discs=False)).positions,
    )


def _triangle_with_twins(per_side: int) -> nx.Graph:
    """A triangle 0-1-2 with ``per_side`` degree-2 twins between each pair of its corners."""
    g = nx.Graph([(0, 1), (1, 2), (0, 2)])
    v = 3
    for a, b in ((0, 1), (1, 2), (0, 2)):
        for _ in range(per_side):
            g.add_edges_from([(v, a), (v, b)])
            v += 1
    return g


def test_twin_reps_group_by_neighbour_pair() -> None:
    g = _triangle_with_twins(3)
    e = np.array(g.edges)
    rep = twin_reps(g.number_of_nodes(), e, leaf_hubs(g.number_of_nodes(), e))
    assert rep[:3].tolist() == [-1, -1, -1]  # corners are hubs
    assert rep[3:].tolist() == [-1, 3, 3, -1, 6, 6, -1, 9, 9]  # lowest id represents each group
    np.testing.assert_allclose(column_half_lengths(12, rep, 2.0)[[3, 6, 9]], 2.0)
    # A path's degree-2 vertices have degree-2 neighbours: never twins.
    path = np.array([[k, k + 1] for k in range(5)])
    assert (twin_reps(6, path, leaf_hubs(6, path)) == -1).all()


def test_twins_go_in_a_column_across_the_hubs() -> None:
    # Hubs 0 (west) and 1 (east), each with a third neighbour (2, 3) so they have degree >= 3;
    # twins 4..8 between them, represented by 4 at the midpoint.
    edges = np.array([[0, 2], [1, 3], *[[t, 0] for t in range(4, 9)], *[[t, 1] for t in range(4, 9)]])
    rep = twin_reps(9, edges, leaf_hubs(9, edges))
    assert rep.tolist() == [-1, -1, -1, -1, -1, 4, 4, 4, 4]
    pos = np.zeros((9, 2))
    pos[0], pos[1], pos[2], pos[3] = [-1.0, 0.0], [1.0, 0.0], [-50.0, 0.0], [50.0, 0.0]
    core = np.array([0, 1, 2, 3, 4])
    out = place_twins(pos, rep, edges, 0.1, core, np.random.default_rng(0))
    np.testing.assert_allclose(out[5:, 0], 0.0, atol=1e-12)  # on the perpendicular bisector
    assert sorted(np.round(out[5:, 1], 6).tolist()) == [-0.2, -0.1, 0.1, 0.2]


def test_twin_fans_draw_twins_without_crossings() -> None:
    from graph_draw.metrics import count_crossings

    g = _triangle_with_twins(40)
    e = np.array(g.edges)
    on = layout_graph(g, LayoutConfig(seed=0, twin_fans=True)).positions
    assert np.isfinite(on).all()
    assert count_crossings(on, e) == 0
    assert count_crossings(layout_graph(g, LayoutConfig(seed=0)).positions, e) > 0
    three = layout_graph(g, LayoutConfig(seed=0, twin_fans=True), dimensions=3).positions
    assert three.shape == (g.number_of_nodes(), 3) and np.isfinite(three).all()


def test_config_validation() -> None:
    with pytest.raises(ValueError, match="leaf_spacing"):
        LayoutConfig(leaf_spacing=0).validate()
