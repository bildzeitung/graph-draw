"""Generate the sample graphs and configs described in the thesis.

Rebuilds the synthetic test graphs of Klein (2009), chapters 4 and 5 and
appendix A, as GraphML files in samples/graphs/, plus configs in samples/configs/
that reproduce the parameter settings named in the thesis figures.

    uv run python samples/generate.py           # graphs up to ~10k vertices
    uv run python samples/generate.py --large   # also the 55k-100k vertex graphs

Every graph is simple, undirected and connected, as graph-draw requires.
Generation is seeded, so the files are reproducible.
"""

from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
GRAPHS = HERE / "graphs"
CONFIGS = HERE / "configs"
SEED = 2009


# --------------------------------------------------------------------------- builders


def grid_edges_removed(n: int, fraction: float, rng: random.Random) -> nx.Graph:
    """n x n grid with a fraction of its edges removed at random, kept connected (Fig. 4.1)."""
    g = nx.grid_2d_graph(n, n)
    target = round(fraction * g.number_of_edges())
    edges = list(g.edges())
    rng.shuffle(edges)
    removed = 0
    for u, v in edges:
        if removed == target:
            break
        g.remove_edge(u, v)
        if nx.has_path(g, u, v):
            removed += 1
        else:
            g.add_edge(u, v)  # edge was a bridge
    return g


def grid_vertices_removed(n: int, fraction: float, rng: random.Random) -> nx.Graph:
    """n x n grid with a fraction of its vertices removed, kept connected ("rnd grid", Table 4.1)."""
    g = nx.grid_2d_graph(n, n)
    target = round(fraction * g.number_of_nodes())
    nodes = list(g.nodes())
    rng.shuffle(nodes)
    removed = 0
    for v in nodes:
        if removed == target:
            break
        nbrs = list(g.neighbors(v))
        g.remove_node(v)
        if all(nx.has_path(g, nbrs[0], w) for w in nbrs[1:]):
            removed += 1
        else:
            g.add_node(v)
            g.add_edges_from((v, w) for w in nbrs)
    return g


def hexagon_rings(rings: int) -> nx.Graph:
    """Concentric rings of hexagons around a central hexagon (Frick's graph, Fig. 4.2).

    With `rings` layers of hexagons (the centre counts as layer 1) the graph has
    6 * rings**2 vertices: 7 layers gives the 294-vertex graph, 100 gives 60 000.
    """
    g = nx.Graph()
    r = rings - 1
    for q in range(-r, r + 1):
        for s in range(max(-r, -q - r), min(r, -q + r) + 1):
            # Centre of a pointy-top hexagon in axial coordinates (q, s).
            cx = math.sqrt(3) * (q + s / 2)
            cy = 1.5 * s
            corners = []
            for k in range(6):
                a = math.radians(60 * k + 30)
                corners.append((round(cx + math.cos(a), 6), round(cy + math.sin(a), 6)))
            for k in range(6):
                g.add_edge(corners[k], corners[(k + 1) % 6])
    return g


def sierpinski(order: int) -> nx.Graph:
    """Sierpinski triangle graph with 3**order smallest triangles.

    It has (3**(order+1) + 3) / 2 vertices and 3**(order+1) edges: order 6 is
    "sierpinski 06" (1 095 vertices) in Table 4.1, and order 7 is the 3 282-vertex
    graph of Chapter 5.
    """
    tris = [((0, 0), (2**order, 0), (0, 2**order))]  # integer lattice corners
    for _ in range(order):
        nxt = []
        for a, b, c in tris:
            ab = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
            bc = ((b[0] + c[0]) // 2, (b[1] + c[1]) // 2)
            ca = ((c[0] + a[0]) // 2, (c[1] + a[1]) // 2)
            nxt += [(a, ab, ca), (ab, b, bc), (ca, bc, c)]
        tris = nxt
    g = nx.Graph()
    for a, b, c in tris:
        g.add_edges_from([(a, b), (b, c), (c, a)])
    return g


def k_ary_tree(k: int, depth: int) -> nx.Graph:
    """Complete k-ary tree with `depth` levels below the root ("tree 06 0x")."""
    return nx.balanced_tree(k, depth)


def spider(n: int) -> nx.Graph:
    """Hachul and Juenger's spider graph, as described in thesis §4.4.

    A ring holding 25% of the vertices, each ring vertex joined to the six
    vertices on either side of it, plus eight legs (paths) sharing the other 75%,
    attached at evenly spaced ring vertices.
    """
    ring = n // 4
    g = nx.circulant_graph(ring, range(1, 7))
    legs = 8
    rest = n - ring
    nxt = ring
    for leg in range(legs):
        length = rest // legs + (1 if leg < rest % legs else 0)
        prev = leg * ring // legs  # attachment point on the ring
        for _ in range(length):
            g.add_edge(prev, nxt)
            prev = nxt
            nxt += 1
    return g


def power_law(n: int, m: int, seed: int) -> nx.Graph:
    """Barabasi-Albert random power-law graph (Chapter 5)."""
    return nx.barabasi_albert_graph(n, m, seed=seed)


def appendix_a() -> dict[str, nx.Graph]:
    """All connected graphs with two, three and four vertices (Appendix A)."""
    four = {
        "a3a_path4": nx.path_graph(4),
        "a3b_star4": nx.star_graph(3),
        "a3c_cycle4": nx.cycle_graph(4),
        "a3d_paw": nx.Graph([(0, 1), (1, 2), (2, 0), (2, 3)]),
        "a3e_diamond": nx.Graph([(0, 1), (1, 2), (2, 3), (3, 0), (0, 2)]),
        "a3f_k4": nx.complete_graph(4),
    }
    return {
        "a1_two_vertex": nx.path_graph(2),
        "a2a_path3": nx.path_graph(3),
        "a2b_triangle": nx.complete_graph(3),
        **four,
    }


# --------------------------------------------------------------------------- output


def write(name: str, g: nx.Graph, labels: bool = False) -> None:
    assert not g.is_directed() and nx.is_connected(g) and nx.number_of_selfloops(g) == 0
    g = nx.convert_node_labels_to_integers(g, ordering="sorted")
    h = nx.Graph()
    for v in g.nodes:
        h.add_node(f"n{v}", **({"label": f"v{v + 1}"} if labels else {}))
    h.add_edges_from((f"n{u}", f"n{v}") for u, v in g.edges)
    nx.write_graphml(h, GRAPHS / f"{name}.graphml")
    print(f"  {name:28s} |V|={h.number_of_nodes():>7}  |E|={h.number_of_edges():>7}")


THIN = """
[render]
width = 1000
height = 1000
node_radius = 0.8
node_stroke_width = 0
edge_width = 0.4
"""

CONFIGS_TOML = {
    "default.toml": (
        "# Defaults: 20 iterations, strut factor 2, centroid factor 2, omega 1.\n[layout]\nseed = 1\n"
    ),
    "small.toml": """\
# For the tiny Appendix A graphs: large nodes and labels.
# No centroid repulsion (L_c = 0), which gives the stable shapes Appendix A
# describes: the three-vertex path straightens, the triangle is equilateral.
[layout]
centroid_factor = 0.0
seed = 1

[render]
width = 300
height = 300
margin = 40
node_radius = 8
edge_width = 2
labels = true
font_size = 14
""",
    "large.toml": "# For graphs with thousands of vertices: hide node markers, thin edges.\n"
    "[layout]\nseed = 1\n" + THIN.replace("node_radius = 0.8", "node_radius = 0"),
}

# Parameter settings named in the captions of thesis Figures 5.1-5.5.
FIGURE_CONFIGS = {
    "fig5_centroid2_strut16.toml": ("Fig. 5.1(b), 5.3(b)", 2, 16, 1.0),
    "fig5_centroid16_strut2.toml": ("Fig. 5.1(c)", 16, 2, 1.0),
    "fig5_centroid1_strut32.toml": ("Fig. 5.2(b), 5.4(c)", 1, 32, 1.0),
    "fig5_centroid16_strut16.toml": ("Fig. 5.2(c)", 16, 16, 1.0),
    "fig5_centroid8_strut2.toml": ("Fig. 5.3(c)", 8, 2, 1.0),
    "fig5_centroid16_strut4.toml": ("Fig. 5.4(b)", 16, 4, 1.0),
    "fig5_strut8_interlevel1.2.toml": ("Fig. 5.5(b)", 1, 8, 1.2),
    "fig5_strut8_interlevel1.9.toml": ("Fig. 5.5(c)", 1, 8, 1.9),
}


def write_configs() -> None:
    for name, text in CONFIGS_TOML.items():
        (CONFIGS / name).write_text(text)
    for name, (fig, centroid, strut, omega) in FIGURE_CONFIGS.items():
        (CONFIGS / name).write_text(
            f"# Thesis {fig}: centroid factor {centroid}, strut factor {strut}, "
            f"interlevel scale {omega}, 20 iterations.\n"
            "[layout]\n"
            "iterations = 20\n"
            f"strut_factor = {float(strut)}\n"
            f"centroid_factor = {float(centroid)}\n"
            f"interlevel_scale = {omega}\n"
            "seed = 1\n" + THIN
        )
    print(f"  wrote {len(CONFIGS_TOML) + len(FIGURE_CONFIGS)} configs to {CONFIGS.relative_to(HERE.parent)}/")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--large", action="store_true", help="also generate the 55k-100k vertex graphs")
    args = ap.parse_args()
    GRAPHS.mkdir(exist_ok=True)
    CONFIGS.mkdir(exist_ok=True)
    rng = random.Random(SEED)

    print("Appendix A: small graphs")
    for name, g in appendix_a().items():
        write(name, g, labels=True)

    print("Chapter 4: grids with edges removed (Fig. 4.1)")
    for pct in (0, 10, 20, 30):
        write(f"grid50_edges_removed_{pct:02d}", grid_edges_removed(50, pct / 100, rng))

    print("Chapter 4: hexagon grids (Figs. 4.2, 4.3)")
    write("hexagon_294", hexagon_rings(7))

    print("Chapter 4: Hachul-Juenger test graphs (Table 4.1)")
    write("rnd_grid_032", grid_vertices_removed(32, 0.03, rng))
    write("rnd_grid_100", grid_vertices_removed(100, 0.03, rng))
    write("sierpinski_06", sierpinski(6))
    write("sierpinski_08", sierpinski(8))
    write("tree_06_04", k_ary_tree(6, 4))
    write("tree_06_05", k_ary_tree(6, 5))
    write("spider_a", spider(1000))
    write("spider_b", spider(10000))

    print("Chapter 5: parameter study graphs")
    write("sierpinski_3282", sierpinski(7))
    write("powerlaw_1000", power_law(1000, 2, SEED))

    if args.large:
        print("Large graphs (--large)")
        write("hexagon_60000", hexagon_rings(100))
        write("grid_250x250", nx.grid_2d_graph(250, 250))
        write("rnd_grid_320", grid_vertices_removed(320, 0.03, rng))
        write("sierpinski_10", sierpinski(10))
        write("tree_06_06", k_ary_tree(6, 6))
        write("spider_c", spider(100000))

    print("Configs")
    write_configs()


if __name__ == "__main__":
    main()
