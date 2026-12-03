import itertools
import math

import networkx as nx
import numpy as np
import pytest

from graph_draw.metrics import SimpleDrawing, evaluate, feedback_arc_set, feedback_share, progress
from graph_draw.metrics.flow import best_axis, drift, flow


def _rotate(pos, angle):
    c, s = math.cos(angle), math.sin(angle)
    return pos @ np.array([[c, s], [-s, c]])


def test_straight_chain_is_fully_coherent():
    pos = np.array([[0, 0], [0, -1], [0, -2], [0, -3]], dtype=float)
    f = flow(pos, np.array([[0, 1], [1, 2], [2, 3]]))
    assert f.coherence == pytest.approx(1)
    assert f.backward == 0
    assert math.degrees(f.direction) == pytest.approx(-90)


def test_one_reversed_arc():
    pos = np.array([[0, 0], [0, -1], [0, -2], [0, -3]], dtype=float)
    f = flow(pos, np.array([[0, 1], [2, 1], [2, 3]]))  # the middle arc points up
    assert f.coherence == pytest.approx(1 / 3)
    assert f.backward == pytest.approx(1 / 3)


def test_opposite_arcs_have_no_direction():
    pos = np.array([[0, 0], [1, 0], [3, 0], [2, 0]], dtype=float)
    f = flow(pos, np.array([[0, 1], [2, 3]]))
    assert f.coherence == pytest.approx(0, abs=1e-12)
    assert math.isnan(f.direction)


def test_fan_spread_evenly_over_90_degrees():
    angles = np.linspace(-math.pi / 4, math.pi / 4, 2001)
    pos = np.vstack([[0, 0], np.c_[np.cos(angles), np.sin(angles)]])
    arcs = np.array([[0, k] for k in range(1, len(pos))])
    assert flow(pos, arcs).coherence == pytest.approx(math.sin(math.pi / 4) / (math.pi / 4), rel=1e-3)


def test_rotation_and_scale_invariant():
    rng = np.random.default_rng(1)
    pos = rng.uniform(0, 10, (30, 2))
    arcs = np.array(list(nx.gnm_random_graph(30, 60, seed=1, directed=True).edges))
    f = flow(pos, arcs)
    g = flow(3.5 * _rotate(pos, 1.1) + [7, -2], arcs)
    assert g.coherence == pytest.approx(f.coherence)
    assert g.backward == pytest.approx(f.backward)
    assert drift(g.direction, f.direction) == pytest.approx(1.1)


def test_zero_length_arcs_are_left_out():
    pos = np.array([[0, 0], [0, 1], [0, 1]], dtype=float)
    f = flow(pos, np.array([[0, 1], [1, 2], [1, 1]]))
    assert f.arcs == 1
    assert f.coherence == pytest.approx(1)


def test_progress_and_drift():
    pos = np.array([[0, 0], [1, -1]], dtype=float)
    arcs = np.array([[0, 1]])
    assert progress(pos, arcs, (0.0, -1.0)) == pytest.approx(math.sqrt(0.5))
    assert progress(pos, arcs, -math.pi / 4) == pytest.approx(1)
    assert drift(math.radians(170), math.radians(-170)) == pytest.approx(math.radians(20))


# --------------------------------------------------------------------------- feedback arc set


def _is_valid_order(n, arcs, rank):
    """Removing the backward arcs leaves a DAG."""
    g = nx.DiGraph()
    g.add_nodes_from(range(n))
    g.add_edges_from((a, b) for a, b in arcs if rank[a] < rank[b])
    return nx.is_directed_acyclic_graph(g) and sorted(rank) == list(range(n))


def _minimum_fas(n, arcs):
    best = len(arcs)
    for perm in itertools.permutations(range(n)):
        rank = np.empty(n, dtype=int)
        rank[list(perm)] = np.arange(n)
        best = min(best, int(sum(rank[a] > rank[b] for a, b in arcs)))
    return best


def test_dag_needs_no_feedback_arcs():
    g = nx.gn_graph(50, seed=3)  # a random directed tree
    arcs = np.array(list(g.edges))
    assert feedback_share(50, arcs) == 0
    dag = np.array([(a, b) for a, b in nx.gnm_random_graph(40, 120, seed=2).edges])  # a < b
    assert feedback_share(40, dag) == 0


def test_cycles():
    assert feedback_share(3, np.array([[0, 1], [1, 2], [2, 0]])) == pytest.approx(1 / 3)
    two = np.array([[0, 1], [1, 2], [2, 0], [3, 4], [4, 3]])
    assert feedback_share(5, two) == pytest.approx(2 / 5)
    assert feedback_share(2, np.array([[0, 0], [0, 1]])) == 0  # loops ignored


@pytest.mark.parametrize("seed", range(12))
def test_heuristic_is_valid_and_near_optimal(seed):
    n = 7
    arcs = np.array(list(nx.gnm_random_graph(n, 16, seed=seed, directed=True).edges))
    rank = feedback_arc_set(n, arcs)
    assert _is_valid_order(n, arcs, rank)
    found = int(sum(rank[a] > rank[b] for a, b in arcs))
    assert _minimum_fas(n, arcs) <= found <= len(arcs) / 2 - n / 6  # Eades, Lin and Smyth's bound


def test_large_graph_is_valid():
    g = nx.gnm_random_graph(3000, 12000, seed=5, directed=True)
    arcs = np.array(list(g.edges))
    rank = feedback_arc_set(3000, arcs)
    assert _is_valid_order(3000, arcs, rank)
    assert (rank[arcs[:, 0]] > rank[arcs[:, 1]]).mean() < 0.5


def test_registered():
    pos = np.array([[0, 0], [0, -1], [0, -2]], dtype=float)
    out = evaluate(SimpleDrawing(pos, np.array([[0, 1], [1, 2], [2, 0]])), ["flow", "backward_arcs"])
    # two arcs down, one up twice as long: the mean of the unit vectors is 1/3 down
    assert out["flow"].value == pytest.approx(1 / 3)
    assert out["backward_arcs"].details["backward"] == pytest.approx(1 / 3)
    assert out["backward_arcs"].details["heuristic"] == pytest.approx(1 / 3)
    assert out["backward_arcs"].value == pytest.approx(0)


# --------------------------------------------------------------------------- best axis


def test_slanted_arcs_all_going_down_are_not_backward():
    # a wide layered drawing: both arcs go down a layer, one far left, one far right
    pos = np.array([[0, 0], [-10, -1], [10, -1]], dtype=float)
    f = flow(pos, np.array([[0, 1], [0, 2]]))
    assert f.backward == 0
    assert f.coherence == pytest.approx(1 / math.hypot(10, 1))  # steepness still counts in R


def test_opposite_arcs_are_half_backward():
    pos = np.array([[0, 0], [1, 0], [3, 0], [2, 0]], dtype=float)
    assert flow(pos, np.array([[0, 1], [2, 3]])).backward == pytest.approx(0.5)


@pytest.mark.parametrize("seed", range(20))
def test_best_axis_matches_a_scan(seed):
    rng = np.random.default_rng(seed)
    k = int(rng.integers(1, 40))
    angles = rng.normal(rng.uniform(-3, 3), rng.uniform(0.2, 3), k)
    units = np.c_[np.cos(angles), np.sin(angles)]
    count, axis = best_axis(units)
    scan = max(
        int((units @ [math.cos(t), math.sin(t)] > 1e-12).sum()) for t in np.linspace(-math.pi, math.pi, 20001)
    )
    assert count == scan
    assert int((units @ [math.cos(axis), math.sin(axis)] > 0).sum()) == count


@pytest.mark.parametrize("seed", range(10))
def test_backward_share_is_never_below_the_minimum_feedback_set(seed):
    n = 7
    rng = np.random.default_rng(seed)
    arcs = np.array(list(nx.gnm_random_graph(n, 14, seed=seed, directed=True).edges))
    f = flow(rng.uniform(0, 1, (n, 2)), arcs)
    assert f.backward >= _minimum_fas(n, arcs) / len(arcs) - 1e-12
