"""Vertex sizes: boxes instead of points (docs/sized/)."""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph, layout_preset
from graph_draw.algorithm import layout_connected
from graph_draw.algorithm.coarsening import build_hierarchy
from graph_draw.algorithm.multiscale import LayoutError
from graph_draw.algorithm.sizes import edge_conflicts, level_halves, reach, separate


def _graph(g: nx.Graph) -> tuple[int, np.ndarray]:
    g = nx.convert_node_labels_to_integers(g)
    return g.number_of_nodes(), np.array(list(g.edges), dtype=np.int64)


def _boxes(n: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.column_stack([rng.uniform(1.0, 4.0, n), np.ones(n)])


def _overlapping_pairs(pos: np.ndarray, size: np.ndarray) -> int:
    i, j = np.triu_indices(len(pos), k=1)
    apart = np.abs(pos[i] - pos[j]) >= (size[i] + size[j]) / 2
    return int((~apart.any(axis=1)).sum())


def test_reach_is_the_distance_to_the_border() -> None:
    half = np.array([[2.0, 1.0], [2.0, 1.0], [2.0, 1.0]])
    unit = np.array([[1.0, 0.0], [0.0, -1.0], [np.sqrt(0.5), np.sqrt(0.5)]])
    np.testing.assert_allclose(reach(half, unit), [2.0, 1.0, np.sqrt(2.0)])


def test_coarse_boxes_keep_the_total_area() -> None:
    n, edges = _graph(nx.random_labeled_tree(60, seed=3))
    levels = build_hierarchy(n, edges, 5, np.random.default_rng(0), prune=True)
    sizes = _boxes(n)
    total = np.prod(sizes, axis=1).sum()
    for half in level_halves(levels, sizes):
        assert np.prod(2 * half, axis=1).sum() == pytest.approx(total)
    assert len(level_halves(levels, sizes)) == len(levels)


def test_separate_removes_overlaps() -> None:
    rng = np.random.default_rng(1)
    pos = rng.uniform(0.0, 3.0, size=(30, 2))
    size = _boxes(30)
    out = separate(pos, size / 2, 0.1)
    assert _overlapping_pairs(pos, size) > 0
    assert _overlapping_pairs(out, size) == 0


def test_edge_conflicts_finds_a_box_on_an_edge() -> None:
    pos = np.array([[0.0, 0.0], [10.0, 0.0], [5.0, 0.2]])
    half = np.array([[0.5, 0.5], [0.5, 0.5], [1.0, 0.5]])
    k, target = edge_conflicts(pos, half, np.array([[0, 1]]), 0.25)
    assert k.tolist() == [2]
    assert target[0, 0] == pytest.approx(5.0)
    assert target[0, 1] == pytest.approx(0.75)  # half its height plus the gap above the edge
    far = pos.copy()
    far[2, 1] = 3.0
    assert len(edge_conflicts(far, half, np.array([[0, 1]]), 0.25)[0]) == 0


@pytest.mark.parametrize(
    "g", [nx.random_labeled_tree(40, seed=2), nx.grid_2d_graph(5, 5), nx.petersen_graph(), nx.star_graph(12)]
)
@pytest.mark.parametrize("preset", ["default", "diagram"])
def test_sized_layouts_have_no_overlapping_boxes(g: nx.Graph, preset: str) -> None:
    n, edges = _graph(g)
    sizes = _boxes(n)
    pos = layout_connected(n, edges, layout_preset(preset, seed=0), np.random.default_rng(0), sizes=sizes)
    assert np.isfinite(pos).all()
    assert _overlapping_pairs(pos, sizes) == 0


def test_adjacent_boxes_sit_about_a_gap_apart() -> None:
    n, edges = _graph(nx.path_graph(6))
    sizes = np.tile([3.0, 1.0], (n, 1))
    pos = layout_connected(n, edges, layout_preset("diagram", seed=0), np.random.default_rng(0), sizes=sizes)
    vec = pos[edges[:, 1]] - pos[edges[:, 0]]
    length = np.linalg.norm(vec, axis=1)
    unit = vec / length[:, None]
    gaps = length - 2 * reach(np.tile([1.5, 0.5], (len(edges), 1)), unit)
    assert np.all(gaps > 0.0)
    assert np.median(gaps) < 4.0  # edge strut length 1: boxes stay close, not strut-factor far


def test_no_sizes_is_unchanged() -> None:
    n, edges = _graph(nx.random_labeled_tree(30, seed=5))
    cfg = LayoutConfig(seed=4)
    a = layout_connected(n, edges, cfg, np.random.default_rng(4))
    b = layout_connected(n, edges, cfg, np.random.default_rng(4), sizes=None)
    np.testing.assert_array_equal(a, b)


def test_sized_layout_is_deterministic_and_works_in_3d() -> None:
    n, edges = _graph(nx.hypercube_graph(3))
    sizes = np.ones((n, 3))
    cfg = layout_preset("diagram", seed=1)
    a = layout_connected(n, edges, cfg, np.random.default_rng(1), sizes=sizes, dimensions=3)
    b = layout_connected(n, edges, cfg, np.random.default_rng(1), sizes=sizes, dimensions=3)
    np.testing.assert_array_equal(a, b)
    assert a.shape == (n, 3)


def test_layout_graph_takes_sizes_by_node() -> None:
    g = nx.Graph([("a", "b"), ("b", "c"), ("c", "a"), ("c", "d")])
    sizes = {"a": (2.0, 1.0), "b": (1.0, 1.0), "c": (3.0, 1.0), "d": (1.0, 2.0)}
    out = layout_graph(g, layout_preset("diagram", seed=0), sizes=sizes)
    assert _overlapping_pairs(out.positions, np.array([sizes[v] for v in g.nodes])) == 0


def test_bad_sizes_are_rejected() -> None:
    n, edges = _graph(nx.cycle_graph(5))
    rng = np.random.default_rng(0)
    cfg = LayoutConfig(seed=0)
    with pytest.raises(LayoutError):
        layout_connected(n, edges, cfg, rng, sizes=np.ones((n, 3)))
    with pytest.raises(LayoutError):
        layout_connected(n, edges, cfg, rng, sizes=-np.ones((n, 2)))
    with pytest.raises(LayoutError):
        layout_connected(n, edges, cfg, rng, sizes=np.ones((n, 2)), dimensions=3, flatten_levels=1)
    bads: list[dict[str, Any]] = [{"contact_gap": -1.0}, {"contact_weight": -1.0}]
    for bad in bads:
        with pytest.raises(ValueError):
            LayoutConfig(**bad).validate()


def test_even_edges_evens_out_gaps() -> None:
    n, edges = _graph(nx.random_labeled_tree(30, seed=4))
    sizes = _boxes(n)
    base = layout_preset("diagram", seed=0, even_edges=0, restarts=1)
    plain = layout_connected(n, edges, base, np.random.default_rng(0), sizes=sizes)
    even = layout_connected(
        n, edges, layout_preset("diagram", seed=0, restarts=1), np.random.default_rng(0), sizes=sizes
    )
    from graph_draw.algorithm.sizes import edge_gaps

    def cv(pos: np.ndarray) -> float:
        g = edge_gaps(pos, sizes / 2, edges)
        return float(g.std() / g.mean())

    assert cv(even) < cv(plain)
    assert _overlapping_pairs(even, sizes) == 0


def test_restarts_keep_the_best_start() -> None:
    n, edges = _graph(nx.random_labeled_tree(20, seed=1))
    sizes = _boxes(n)
    one = layout_connected(
        n, edges, layout_preset("diagram", seed=3, restarts=1), np.random.default_rng(3), sizes=sizes
    )
    many = layout_connected(
        n, edges, layout_preset("diagram", seed=3, restarts=6), np.random.default_rng(3), sizes=sizes
    )
    assert one.shape == many.shape
    again = layout_connected(
        n, edges, layout_preset("diagram", seed=3, restarts=6), np.random.default_rng(3), sizes=sizes
    )
    np.testing.assert_array_equal(many, again)
    assert _overlapping_pairs(many, sizes) == 0


def test_mindmap_preset() -> None:
    cfg = layout_preset("mindmap")
    assert cfg.leaf_discs and cfg.strut_factor == 3.0 and cfg.small_vertices == 0
    n, edges = _graph(nx.random_labeled_tree(25, seed=6))
    sizes = _boxes(n)
    pos = layout_connected(n, edges, layout_preset("mindmap", seed=0), np.random.default_rng(0), sizes=sizes)
    assert _overlapping_pairs(pos, sizes) == 0


def test_small_graphs_use_the_small_strut_factor() -> None:
    n, edges = _graph(nx.cycle_graph(12))
    sizes = _boxes(n)
    a = layout_connected(
        n, edges, layout_preset("diagram", seed=0, restarts=1), np.random.default_rng(0), sizes=sizes
    )
    b = layout_connected(
        n, edges, layout_preset("diagram", seed=0, restarts=1, small_vertices=0, strut_factor=4.0),
        np.random.default_rng(0), sizes=sizes,
    )  # fmt: skip
    np.testing.assert_array_equal(a, b)
