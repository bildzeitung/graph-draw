import xml.etree.ElementTree as ET

import networkx as nx
import numpy as np

from graph_draw import LayoutConfig, RenderConfig, layout_graph, render_svg

NS = "{http://www.w3.org/2000/svg}"


def _render(g, **render):
    return ET.fromstring(render_svg(layout_graph(g, LayoutConfig(seed=1)), RenderConfig(**render)))


def test_one_line_per_edge_and_one_circle_per_node():
    g = nx.petersen_graph()
    root = _render(g)
    assert len(root.findall(f".//{NS}line")) == g.number_of_edges()
    assert len(root.findall(f".//{NS}circle")) == g.number_of_nodes()
    assert root.findall(f".//{NS}text") == []


def test_drawing_fits_inside_margins():
    root = _render(nx.cycle_graph(12), width=400, height=300, margin=25)
    xs = np.array([float(c.get("cx")) for c in root.iter(f"{NS}circle")])
    ys = np.array([float(c.get("cy")) for c in root.iter(f"{NS}circle")])
    assert xs.min() >= 25 - 0.01 and xs.max() <= 375 + 0.01
    assert ys.min() >= 25 - 0.01 and ys.max() <= 275 + 0.01


def test_zero_radius_hides_nodes():
    assert _render(nx.path_graph(3), node_radius=0).findall(f".//{NS}circle") == []


def test_labels_are_escaped():
    g = nx.path_graph(2)
    g.nodes[0]["label"] = "<a & b>"
    root = _render(g, labels=True)
    assert [t.text for t in root.iter(f"{NS}text")] == ["<a & b>", "1"]
