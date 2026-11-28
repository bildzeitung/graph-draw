"""Thinning struts only round hubs (hub_degree)."""

from __future__ import annotations

from itertools import pairwise

import networkx as nx
import numpy as np
import pytest

from graph_draw import LayoutConfig, layout_graph
from graph_draw.algorithm.graph_ops import neighbour_of_neighbour_pairs
from graph_draw.algorithm.struts import choose_struts, hub_thinned_pairs


def _two_stars_joined(k: int) -> tuple[int, np.ndarray]:
    """Hubs 0 and 1, each with k neighbours forming a path (so they are not leaves), hubs joined."""
    g = nx.Graph([(0, 1)])
    for hub, base in ((0, 2), (1, 2 + k)):
        nbrs = list(range(base, base + k))
        g.add_edges_from((hub, v) for v in nbrs)
        g.add_edges_from(pairwise(nbrs))
    return g.number_of_nodes(), np.array(g.edges, dtype=np.int64)


def test_thinned_struts_are_distance_two_pairs() -> None:
    n, e = _two_stars_joined(60)
    full = {tuple(p) for p in neighbour_of_neighbour_pairs(n, e).tolist()}
    thin = hub_thinned_pairs(n, e, 10, 3, np.random.default_rng(0))
    assert len(thin) and {tuple(p) for p in thin.tolist()} <= full
    assert (thin[:, 0] < thin[:, 1]).all() and len(np.unique(thin, axis=0)) == len(thin)
    # Struts through hubs shrink from about k^2 / 2 per hub to about 3 k.
    assert len(thin) < 0.2 * len(full)


def test_each_hub_neighbour_gets_its_cycle_struts() -> None:
    star = nx.star_graph(40)  # hub 0; neighbours are leaves, but the strut rule doesn't care
    e = np.array(star.edges, dtype=np.int64)
    thin = hub_thinned_pairs(41, e, 10, 2, np.random.default_rng(1))
    count = np.bincount(thin.ravel(), minlength=41)
    assert count[0] == 0 and (count[1:] == 4).all()  # two steps either way round the cycle


def test_off_and_below_threshold_change_nothing() -> None:
    n, e = _two_stars_joined(30)
    full = neighbour_of_neighbour_pairs(n, e)
    rng = np.random.default_rng(0)
    np.testing.assert_array_equal(choose_struts(n, e, "all", 1.0, rng), full)
    np.testing.assert_array_equal(
        choose_struts(n, e, "all", 1.0, rng, hub_degree=100), full
    )  # no vertex above


def test_layout_with_hub_thinning() -> None:
    _, e = _two_stars_joined(80)
    g = nx.Graph(e.tolist())
    d = layout_graph(g, LayoutConfig(seed=0, hub_degree=32))
    assert np.isfinite(d.positions).all()
    a = layout_graph(g, LayoutConfig(seed=0)).positions
    b = layout_graph(g, LayoutConfig(seed=0, hub_degree=0)).positions
    np.testing.assert_array_equal(a, b)  # off by default


@pytest.mark.parametrize("bad", [{"hub_degree": -1}, {"hub_struts": 0}])
def test_config_validation(bad: dict[str, int]) -> None:
    with pytest.raises(ValueError, match="hub_"):
        LayoutConfig(**bad).validate()  # ty: ignore[invalid-argument-type]
