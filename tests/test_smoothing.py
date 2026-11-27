import networkx as nx
import numpy as np

from graph_draw.algorithm.graph_ops import neighbour_of_neighbour_pairs
from graph_draw.algorithm.smoothing import centroid_vertices, smooth, strut_endpoints


def test_strut_endpoints_match_thesis_example(rng):
    # §3.3, Figure 3.5: v1=(1,1), v2=(4,2), L_beta=6. u_12 lies on v1's side (eq. 3.4).
    pos = np.array([[1.0, 1.0], [4.0, 2.0]])
    u12, u21 = strut_endpoints(pos, np.array([[0, 1]]), 6.0, rng)
    assert np.allclose(u12[0], [-0.35, 0.55], atol=0.01)
    assert np.allclose(u21[0], [5.35, 2.45], atol=0.01)


def test_strut_endpoints_for_coincident_vertices_are_a_strut_length_apart(rng):
    pos = np.array([[2.0, 3.0], [2.0, 3.0]])
    u12, u21 = strut_endpoints(pos, np.array([[0, 1]]), 4.0, rng)
    assert np.isclose(np.linalg.norm(u12[0] - u21[0]), 4.0)


def test_centroid_vertices_match_thesis_example(rng):
    # §3.2: v1=(1,1), v2=(4,2), v3=(5,4), L_c=1. The thesis prints c2 = (4.80, 1.55);
    # equation (3.3) gives 4 + 0.667/0.745 = 4.89, so the printed value is a typo.
    pos = np.array([[1.0, 1.0], [4.0, 2.0], [5.0, 4.0]])
    c = centroid_vertices(pos, 1.0, rng)
    assert np.allclose(c, [[0.13, 0.50], [4.89, 1.55], [5.71, 4.71]], atol=0.01)


def test_neighbour_of_neighbour_pairs_figure_3_3():
    # Four-vertex graph: triangle v1 v2 v3 with pendant v4 on v3.
    edges = np.array([[0, 1], [0, 2], [1, 2], [2, 3]])
    pairs = {tuple(p) for p in neighbour_of_neighbour_pairs(4, edges).tolist()}
    assert pairs == {(0, 3), (1, 3)}


def _bend_degrees(p):
    a, b = p[0] - p[1], p[2] - p[1]
    cos = a @ b / np.linalg.norm(a) / np.linalg.norm(b)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))


def test_appendix_a_path_straightens_without_centroid_repulsion(rng):
    # Appendix A: "the struts ensure that a linear configuration is straightened".
    pos = rng.uniform(-1, 1, size=(3, 2))
    out = smooth(pos, np.array([[0, 1], [1, 2]]), 200, 1.0, 2.0, 0.0, rng)
    assert _bend_degrees(out) > 179.9


def test_appendix_a_triangle_is_equilateral(rng):
    pos = rng.uniform(-1, 1, size=(3, 2))
    edges = np.array(list(nx.complete_graph(3).edges))
    out = smooth(pos, edges, 200, 1.0, 2.0, 0.0, rng)
    lengths = [np.linalg.norm(out[i] - out[j]) for i, j in edges]
    assert np.ptp(lengths) < 1e-6


def test_smooth_recentres_layout(rng):
    pos = rng.uniform(5, 10, size=(5, 2))
    out = smooth(pos, np.array(list(nx.cycle_graph(5).edges)), 5, 1.0, 2.0, 2.0, rng)
    assert np.allclose(out.mean(axis=0), 0.0)
