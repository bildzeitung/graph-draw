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

import math
import random
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import networkx as nx
import typer
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table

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


def caterpillar(spine: int, legs: int) -> nx.Graph:
    """A path of ``spine`` vertices with ``legs`` leaves attached to each."""
    g = nx.path_graph(spine)
    nxt = spine
    for v in range(spine):
        for _ in range(legs):
            g.add_edge(v, nxt)
            nxt += 1
    return g


def grid_with_pendants(n: int, fraction: float, rng: random.Random) -> nx.Graph:
    """n x n grid where each vertex gets a pendant leaf with probability ``fraction``."""
    g = nx.convert_node_labels_to_integers(nx.grid_2d_graph(n, n))
    nxt = g.number_of_nodes()
    for v in list(g.nodes):
        if rng.random() < fraction:
            g.add_edge(v, nxt)
            nxt += 1
    return g


def lfr(n: int, mu: float, seed: int) -> nx.Graph:
    """LFR community benchmark (Lancichinetti, Fortunato, Radicchi 2008) with integer community labels.

    Parameters chosen to resemble the graph in Dr. Maurice Benson's 2019 strut
    sampling experiments: mean degree 15, max degree 50, communities of 20-50,
    measured mixing about 0.10.
    """
    g = nx.LFR_benchmark_graph(
        n, 2.5, 1.5, mu, average_degree=15, max_degree=50, min_community=20, max_community=50, seed=seed
    )
    g = nx.Graph(g)
    g.remove_edges_from(nx.selfloop_edges(g))
    groups = sorted({frozenset(g.nodes[v]["community"]) for v in g}, key=min)
    label = {v: k for k, grp in enumerate(groups) for v in grp}
    for v in g:
        g.nodes[v].clear()
        g.nodes[v]["community"] = label[v]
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


def write(name: str, g: nx.Graph, labels: bool = False) -> tuple[int, int]:
    assert not g.is_directed() and nx.is_connected(g) and nx.number_of_selfloops(g) == 0
    g = nx.convert_node_labels_to_integers(g, ordering="sorted")
    h = nx.Graph()
    for v in g.nodes:
        attrs: dict[str, str | int] = {"label": f"v{v + 1}"} if labels else {}
        if "community" in g.nodes[v]:  # ground truth for community-separation metrics
            attrs["community"] = int(g.nodes[v]["community"])
        h.add_node(f"n{v}", **attrs)
    h.add_edges_from((f"n{u}", f"n{v}") for u, v in g.edges)
    nx.write_graphml(h, GRAPHS / f"{name}.graphml")
    return h.number_of_nodes(), h.number_of_edges()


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


def write_configs() -> int:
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
    return len(CONFIGS_TOML) + len(FIGURE_CONFIGS)


Job = tuple[str, str, Callable[[], nx.Graph], bool]  # section, file name, builder, labels


def jobs(rng: random.Random, large: bool) -> list[Job]:
    """Every graph to write, in a fixed order (the builders share one seeded RNG)."""
    out: list[Job] = [("Appendix A", name, (lambda g=g: g), True) for name, g in appendix_a().items()]
    for pct in (0, 10, 20, 30):
        out.append(
            (
                "Ch. 4, Fig. 4.1",
                f"grid50_edges_removed_{pct:02d}",
                lambda p=pct: grid_edges_removed(50, p / 100, rng),
                False,
            )
        )
    out += [
        ("Ch. 4, Fig. 4.2", "hexagon_294", lambda: hexagon_rings(7), False),
        ("Ch. 4, Table 4.1", "rnd_grid_032", lambda: grid_vertices_removed(32, 0.03, rng), False),
        ("Ch. 4, Table 4.1", "rnd_grid_100", lambda: grid_vertices_removed(100, 0.03, rng), False),
        ("Ch. 4, Table 4.1", "sierpinski_06", lambda: sierpinski(6), False),
        ("Ch. 4, Table 4.1", "sierpinski_08", lambda: sierpinski(8), False),
        ("Ch. 4, Table 4.1", "tree_06_04", lambda: k_ary_tree(6, 4), False),
        ("Ch. 4, Table 4.1", "tree_06_05", lambda: k_ary_tree(6, 5), False),
        ("Ch. 4, Table 4.1", "spider_a", lambda: spider(1000), False),
        ("Ch. 4, Table 4.1", "spider_b", lambda: spider(10000), False),
        ("Ch. 5", "sierpinski_3282", lambda: sierpinski(7), False),
        ("Ch. 5", "powerlaw_1000", lambda: power_law(1000, 2, SEED), False),
    ]
    # Leaf-heavy graphs for comparing coarsening schemes (research program 1.3 / 3.1).
    # They use their own RNG so the graphs above stay byte-identical.
    leafy = random.Random(7)
    out += [
        ("Coarsening", "star_100", lambda: nx.star_graph(99), False),
        ("Coarsening", "ba_tree_1000", lambda: nx.barabasi_albert_graph(1000, 1, seed=3), False),
        ("Coarsening", "random_tree_1000", lambda: nx.random_labeled_tree(1000, seed=5), False),
        ("Coarsening", "binary_tree_1023", lambda: nx.balanced_tree(2, 9), False),
        ("Coarsening", "caterpillar_500", lambda: caterpillar(100, 4), False),
        ("Coarsening", "grid30_pendants", lambda: grid_with_pendants(30, 0.3, leafy), False),
        ("Communities", "lfr_1000", lambda: lfr(1000, 0.06, 1), False),
    ]
    if large:
        out += [
            ("Large, Fig. 4.3", "hexagon_60000", lambda: hexagon_rings(100), False),
            ("Large, Ch. 5", "grid_250x250", lambda: nx.grid_2d_graph(250, 250), False),
            ("Large, Table 4.1", "rnd_grid_320", lambda: grid_vertices_removed(320, 0.03, rng), False),
            ("Large, Table 4.1", "sierpinski_10", lambda: sierpinski(10), False),
            ("Large, Table 4.1", "tree_06_06", lambda: k_ary_tree(6, 6), False),
            ("Large, Table 4.1", "spider_c", lambda: spider(100000), False),
        ]
    return out


app = typer.Typer(add_completion=False, rich_markup_mode="rich")


@app.command(help="Generate the thesis's synthetic test graphs and the sample configs.")
def main(
    large: Annotated[bool, typer.Option("--large", help="Also generate the 55k-100k vertex graphs.")] = False,
) -> None:
    GRAPHS.mkdir(exist_ok=True)
    CONFIGS.mkdir(exist_ok=True)
    console = Console(stderr=True, highlight=False)
    todo = jobs(random.Random(SEED), large)

    table = Table(
        title=f"Graphs written to {GRAPHS.relative_to(HERE.parent)}/",
        title_justify="left",
        header_style="bold",
    )
    for col, justify in (("source", "left"), ("file", "left"), ("|V|", "right"), ("|E|", "right")):
        table.add_column(col, justify=justify)

    progress = Progress(
        SpinnerColumn(),
        TextColumn("{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=True,
        disable=not console.is_terminal,
    )
    with progress:
        task = progress.add_task("Generating", total=len(todo))
        for section, name, build, labels in todo:
            progress.update(task, description=f"Generating {name}")
            n, m = write(name, build(), labels=labels)
            table.add_row(section, f"{name}.graphml", f"{n:,}", f"{m:,}")
            progress.advance(task)
        n_configs = write_configs()

    console.print(table)
    console.print(f"[dim]wrote {n_configs} configs to {CONFIGS.relative_to(HERE.parent)}/[/]")


if __name__ == "__main__":
    app()
