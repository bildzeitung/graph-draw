import networkx as nx
import numpy as np
import pytest


@pytest.fixture
def rng() -> np.random.Generator:
    return np.random.default_rng(0)


@pytest.fixture
def make_graphml(tmp_path):
    """Write a GraphML file from raw <node>/<edge> markup and return its path."""

    def make(body: str, name: str = "g.graphml"):
        path = tmp_path / name
        path.write_text(
            '<?xml version="1.0"?>\n'
            '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">'
            f'<graph edgedefault="undirected">{body}</graph></graphml>'
        )
        return path

    return make


@pytest.fixture
def petersen_graphml(tmp_path):
    path = tmp_path / "petersen.graphml"
    nx.write_graphml(nx.petersen_graph(), path)
    return path


@pytest.fixture
def invoke():
    """Run a Typer app in-process: invoke(app, *args) -> Result with exit_code, stdout, stderr."""
    from typer.testing import CliRunner

    runner = CliRunner(env={"COLUMNS": "200", "NO_COLOR": "1"})

    def run(app, *args):
        return runner.invoke(app, [str(a) for a in args])

    return run
