"""The Rust port (rust/, research program 5.1) against the Python package.

Skipped unless the port's Python module is installed (see rust/README.md). The
layouts can't match draw for draw, since the two use different random number
generators; docs/port/ compares their scores. These tests keep the two configs
in step and check the binding.
"""

from __future__ import annotations

import dataclasses
import json

import networkx as nx
import numpy as np
import pytest

from graph_draw import PRESETS, layout_preset
from graph_draw.metrics import count_crossings

core = pytest.importorskip("graph_draw_core")


def settings(cfg) -> str:
    return json.dumps(dataclasses.asdict(cfg))


@pytest.mark.parametrize("preset", list(PRESETS))
def test_every_python_setting_is_accepted(preset):
    """The port knows every LayoutConfig field and every preset, so whole configs can be passed."""
    edges = list(nx.convert_node_labels_to_integers(nx.petersen_graph()).edges())
    cfg = layout_preset(preset, seed=1)
    by_config = core.layout(10, edges, None, settings(cfg))
    by_name = core.layout(10, edges, None, json.dumps({"preset": preset, "seed": 1}))
    assert by_config == by_name


def test_unported_settings_are_refused():
    edges = [(0, 1), (1, 2)]
    for name, value in (("long_range_samples", 16), ("stress_epochs", 30), ("neighbourhood_mode", "shared")):
        with pytest.raises(ValueError, match="not ported"):
            core.layout(3, edges, None, json.dumps({name: value}))
    with pytest.raises(ValueError, match="self-loops"):
        core.layout(2, [(0, 0)])


def test_disconnected_graphs_are_packed():
    """The reference refuses them; the port lays out each component and packs them apart."""
    edges = [(0, 1), (1, 2), (2, 0), (3, 4)]
    pos = np.array(core.layout(6, edges, [(1.0, 0.5)] * 6, json.dumps({"preset": "diagram"})))
    assert np.isfinite(pos).all()
    i, j = np.triu_indices(6, k=1)
    assert ((np.abs(pos[i] - pos[j]) - 1.0 * np.array([1.0, 0.5])).max(axis=1) > 0).all()


def test_boxes_are_kept_apart():
    g = nx.convert_node_labels_to_integers(nx.random_labeled_tree(40, seed=3))
    edges = list(g.edges())
    sizes = [(1.0 + 0.1 * (v % 9), 0.5) for v in range(40)]
    pos = np.array(core.layout(40, edges, sizes, json.dumps({"preset": "mindmap", "seed": 2})))
    half = np.array(sizes) / 2
    i, j = np.triu_indices(40, k=1)
    gap = np.abs(pos[i] - pos[j]) - (half[i] + half[j])
    assert (gap.max(axis=1) > 0).all()


def test_crossing_counts_agree():
    rng = np.random.default_rng(0)
    g = nx.convert_node_labels_to_integers(nx.gnm_random_graph(40, 90, seed=1))
    edges = np.array(g.edges())
    pos = rng.uniform(size=(40, 2))
    assert core.count_crossings(pos.tolist(), edges.tolist()) == count_crossings(pos, edges)
