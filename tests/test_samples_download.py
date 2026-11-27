"""Offline tests for samples/download_real_world.py (no network access)."""

import io
import tarfile

import networkx as nx
import numpy as np
import pytest
import scipy.io
import scipy.sparse as sp

import download_real_world as dl
from graph_draw import LayoutConfig, layout_graph, load_graphml


def test_matrix_pattern_becomes_simple_undirected_graph():
    # Unsymmetric pattern with a diagonal, both (0,1) and (1,0), and (2,1) only.
    m = sp.coo_array(([1, 1, 1, 1, 1], ([0, 0, 1, 2, 3], [0, 1, 0, 1, 2])), shape=(4, 4))
    n, edges, dropped = dl.matrix_to_graph(m)
    assert (n, dropped) == (4, 0)
    assert sorted(map(tuple, edges.tolist())) == [(0, 1), (1, 2), (2, 3)]


def test_only_largest_component_is_kept_and_renumbered():
    # Path 0-1-2 plus a separate edge 3-4 and an isolated vertex 5.
    m = sp.coo_array(([1, 1, 1], ([0, 1, 3], [1, 2, 4])), shape=(6, 6))
    n, edges, dropped = dl.matrix_to_graph(m)
    assert (n, dropped) == (3, 3)
    assert edges.max() == 2


def test_read_matrix_and_write_graphml_round_trip(tmp_path, monkeypatch):
    # Build a fake SuiteSparse archive holding a Petersen-graph pattern.
    g = nx.petersen_graph()
    buf = io.BytesIO()
    scipy.io.mmwrite(buf, sp.coo_array(nx.to_scipy_sparse_array(g)), field="pattern", symmetry="symmetric")
    data = buf.getvalue()
    archive = tmp_path / "pet.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo("pet/pet.mtx")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))

    n, edges, _ = dl.matrix_to_graph(dl.read_matrix(archive, "pet"))
    out = tmp_path / "pet.graphml"
    dl.write_graphml(out, n, edges, "test")

    loaded = load_graphml(out)
    assert nx.is_isomorphic(loaded, g)
    assert np.isfinite(layout_graph(loaded, LayoutConfig(seed=1, iterations=2)).positions).all()


def test_read_matrix_reports_missing_member(tmp_path):
    archive = tmp_path / "empty.tar.gz"
    with tarfile.open(archive, "w:gz"):
        pass
    with pytest.raises(KeyError):
        dl.read_matrix(archive, "nothing")


def test_unknown_graph_name_is_an_error(invoke):
    result = invoke(dl.app, "nope")
    assert result.exit_code == 2
    assert "unknown graph" in result.stderr


def test_list_shows_every_graph(invoke):
    result = invoke(dl.app, "--list")
    assert result.exit_code == 0
    for g in dl.GRAPHS:
        assert g.name in result.stdout


def test_fetch_uses_cache_and_reports_comparison(tmp_path, monkeypatch, invoke):
    # A cached archive for a fake entry: no network access.
    g = nx.petersen_graph()
    buf = io.BytesIO()
    scipy.io.mmwrite(buf, sp.coo_array(nx.to_scipy_sparse_array(g)), field="pattern", symmetry="symmetric")
    data = buf.getvalue()
    cache = tmp_path / "cache"
    cache.mkdir()
    with tarfile.open(cache / "pet.tar.gz", "w:gz") as tar:
        info = tarfile.TarInfo("pet/pet.mtx")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    fake = dl.RealWorldGraph("pet", "Test", "pet", "kind", 10, 16)
    monkeypatch.setattr(dl, "CACHE", cache)
    monkeypatch.setattr(dl, "OUT", tmp_path / "out")
    monkeypatch.setattr(dl, "HERE", tmp_path)
    monkeypatch.setattr(dl, "BY_NAME", {"pet": fake})

    result = invoke(dl.app, "pet")
    assert result.exit_code == 0, result.stderr
    assert "cache" in result.stderr
    assert "differs: |E| -1" in result.stderr  # Petersen has 15 edges, the fake entry claims 16
    assert nx.is_isomorphic(load_graphml(tmp_path / "out" / "pet.graphml"), g)
