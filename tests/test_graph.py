import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, UnsupportedGraphError, layout_graph, load_graphml


def test_edge_strut_length_sets_scale():
    out = layout_graph(nx.path_graph(2), LayoutConfig(seed=3))
    d = np.linalg.norm(out.positions[0] - out.positions[1])
    assert 0.1 < d < 10


def test_layout_is_seeded_and_non_degenerate():
    g = nx.grid_2d_graph(8, 8)
    a = layout_graph(g, LayoutConfig(seed=11)).positions
    b = layout_graph(g, LayoutConfig(seed=11)).positions
    assert np.allclose(a, b)
    assert np.isfinite(a).all()
    diff = a[:, None, :] - a[None, :, :]
    dist = np.hypot(diff[..., 0], diff[..., 1]) + np.eye(len(a)) * 1e9
    assert dist.min() > 1e-3


def test_single_vertex_graph():
    out = layout_graph(nx.empty_graph(1), LayoutConfig(seed=1))
    assert out.positions.shape == (1, 2)


def test_labels_come_from_attribute_or_id():
    g = nx.path_graph(2)
    g.nodes[0]["label"] = "first"
    out = layout_graph(g, LayoutConfig(seed=1))
    assert out.labels == ["first", "1"]


@pytest.mark.parametrize(
    ("graph", "message"),
    [
        (nx.disjoint_union(nx.cycle_graph(6), nx.complete_graph(4)), "connected"),
        (nx.cycle_graph(5, create_using=nx.DiGraph), "directed"),
        (nx.Graph([(0, 1), (1, 2), (2, 2)]), "self-loops"),
        (nx.empty_graph(0), "no vertices"),
    ],
)
def test_unsupported_graphs_are_rejected(graph, message):
    with pytest.raises(UnsupportedGraphError, match=message):
        layout_graph(graph, LayoutConfig(seed=5))


def test_duplicate_edge_in_graphml_is_rejected(make_graphml):
    src = make_graphml(
        '<node id="a"/><node id="b"/><node id="c"/>'
        '<edge source="a" target="b"/><edge source="b" target="a"/>'
        '<edge source="b" target="c"/>',
    )
    with pytest.raises(UnsupportedGraphError, match="duplicate edges"):
        layout_graph(load_graphml(src), LayoutConfig(seed=5))
