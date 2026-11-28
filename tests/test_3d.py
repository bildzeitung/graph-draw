"""3D layouts: CLI output, the HTML viewer, and 3D-then-2D flattening (research program 2.10)."""

import json
import xml.etree.ElementTree as ET

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, RenderConfig, layout_graph
from graph_draw.algorithm.multiscale import principal_projection
from graph_draw.cli import app
from graph_draw.html import render_html


def _data(page: str) -> dict:
    blob = page.split("const G = ", 1)[1].split(";\n", 1)[0]
    return json.loads(blob.replace("<\\/", "</"))


def test_html_viewer_embeds_positions_edges_and_labels():
    g = nx.relabel_nodes(nx.petersen_graph(), {0: "</script>"})
    d = layout_graph(g, LayoutConfig(seed=1, iterations=5), dimensions=3)
    page = render_html(d, RenderConfig(), title="t<x>")
    assert page.count("</script>") == 1  # the label can't close the script early
    assert "<title>t&lt;x&gt;</title>" in page
    data = _data(page)
    assert data["dim"] == 3
    assert len(data["pos"]) == 3 * 10
    assert len(data["edges"]) == 2 * 15
    assert "</script>" in data["labels"]
    assert np.allclose(
        np.reshape(data["pos"], (10, 3)), d.positions, rtol=1e-3, atol=1e-3 * np.abs(d.positions).max()
    )


def test_cli_3d_defaults_to_html(petersen_graphml, invoke):
    assert invoke(app, petersen_graphml, "-d", 3).exit_code == 0
    page = petersen_graphml.with_suffix(".html").read_text()
    assert _data(page)["dim"] == 3


def test_cli_3d_svg_is_a_flat_projection(tmp_path, petersen_graphml, invoke):
    out = tmp_path / "g.svg"
    assert invoke(app, petersen_graphml, "-d", 3, "-o", out).exit_code == 0
    assert len(ET.parse(out).getroot().findall(".//{http://www.w3.org/2000/svg}line")) == 15


def test_cli_2d_html_by_suffix_and_by_format(tmp_path, petersen_graphml, invoke):
    out = tmp_path / "g.html"
    assert invoke(app, petersen_graphml, "-o", out).exit_code == 0
    assert _data(out.read_text())["dim"] == 2
    result = invoke(app, petersen_graphml, "-o", "-", "-f", "html")
    assert result.exit_code == 0
    assert result.stdout.startswith("<!doctype html>")


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["-d", 3, "-m", "crossings"], "needs a 2D layout"),
        (["-f", "png"], "--format must be one of"),
        (["-d", 4], "Usage"),
    ],
)
def test_cli_3d_errors(petersen_graphml, invoke, args, message):
    result = invoke(app, petersen_graphml, *args)
    assert result.exit_code == 2
    assert message in result.stderr


def test_cli_3d_shape_metrics_work(petersen_graphml, invoke):
    result = invoke(app, petersen_graphml, "-d", 3, "-m", "stress,shape_knn")
    assert result.exit_code == 0
    assert "shape_knn" in result.stderr


def test_principal_projection_keeps_the_widest_axes():
    rng = np.random.default_rng(0)
    pos = rng.normal(size=(500, 3)) * [1.0, 10.0, 0.1] + [5, 5, 5]
    flat = principal_projection(pos, 2)
    assert flat.shape == (500, 2)
    assert np.allclose(flat.mean(axis=0), 0, atol=1e-9)
    assert flat[:, 0].std() > 8 and 0.8 < flat[:, 1].std() < 1.2


@pytest.mark.parametrize("levels", [1, 3, 99])
def test_flattening_gives_a_2d_layout(levels):
    g = nx.grid_2d_graph(20, 20)
    d = layout_graph(g, LayoutConfig(seed=0), dimensions=3, flatten_levels=levels)
    assert d.positions.shape == (400, 2)
    assert np.isfinite(d.positions).all()


def test_flattening_every_level_is_a_2d_layout():
    g = nx.grid_2d_graph(15, 15)
    flat = layout_graph(g, LayoutConfig(seed=0), dimensions=3, flatten_levels=99).positions
    plain = layout_graph(g, LayoutConfig(seed=0)).positions
    assert np.array_equal(flat, plain)
