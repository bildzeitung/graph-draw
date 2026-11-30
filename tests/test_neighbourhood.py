import networkx as nx
import numpy as np
import pytest

from graph_draw import layout_preset
from graph_draw.algorithm import layout_connected
from graph_draw.algorithm.neighbourhood import Neighbourhood


def _edges(g):
    return np.array(list(g.edges))


def test_pairs_are_two_hops_apart_with_jaccard_weights():
    # A path 0-1-2-3: pairs (0, 2) and (1, 3), each sharing one neighbour.
    nb = Neighbourhood(4, np.array([[0, 1], [1, 2], [2, 3]]), weight=2.0, mode="shared")
    assert sorted(zip(nb.i.tolist(), nb.j.tolist(), strict=True)) == [(0, 2), (1, 3)]
    # Closed neighbourhoods {0, 1} and {1, 2, 3}: Jaccard 1/4; {0, 1, 2} and {2, 3}: 1/4.
    assert np.allclose(nb.base, 2.0 * 0.25)


def test_kernel_lets_go_of_pairs_drawn_far_apart():
    nb = Neighbourhood(3, np.array([[0, 1], [1, 2]]), weight=1.0, mode="kernel")
    near = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 0.0]])
    far = np.array([[0.0, 0.0], [1.0, 0.0], [100.0, 0.0]])
    _, w_near = nb.terms(near, 1.0)
    _, w_far = nb.terms(far, 1.0)
    assert w_far[0] < 0.01 * w_near[0]


def test_terms_pull_each_vertex_towards_its_partners():
    nb = Neighbourhood(3, np.array([[0, 1], [1, 2]]), weight=1.0, mode="shared")
    pos = np.array([[0.0, 0.0], [1.0, 1.0], [4.0, 0.0]])
    total, weight = nb.terms(pos, 1.0)
    assert np.allclose(total[0] / weight[0], pos[2]) and np.allclose(total[2] / weight[2], pos[0])
    assert weight[1] == 0.0


def test_off_is_rejected():
    with pytest.raises(ValueError):
        Neighbourhood(3, np.array([[0, 1], [1, 2]]), weight=1.0, mode="off")


@pytest.mark.parametrize("mode", ["shared", "kernel"])
def test_layouts_with_the_term_are_finite(mode):
    g = nx.convert_node_labels_to_integers(nx.les_miserables_graph())
    cfg = layout_preset("default", seed=0, neighbourhood_mode=mode, neighbourhood_levels=0)
    pos = layout_connected(g.number_of_nodes(), _edges(g), cfg, np.random.default_rng(0))
    assert pos.shape == (g.number_of_nodes(), 2) and np.isfinite(pos).all()


def test_the_term_pulls_dense_groups_together():
    # Two 8-cliques joined by a path: with the term, each clique is drawn smaller relative to the path.
    g = nx.barbell_graph(8, 6)
    edges = _edges(g)

    def spread(mode):
        cfg = layout_preset("default", seed=1, neighbourhood_mode=mode, neighbourhood_weight=8.0)
        pos = layout_connected(g.number_of_nodes(), edges, cfg, np.random.default_rng(1))
        clique = pos[:8]
        path = np.linalg.norm(np.diff(pos[8:14], axis=0), axis=1).mean()
        return np.linalg.norm(clique - clique.mean(axis=0), axis=1).mean() / path

    assert spread("shared") < spread("off")
