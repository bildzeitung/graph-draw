"""Render the docs/gallery comparison images: thesis defaults, best found, current defaults.

    uv run python analysis/gallery.py              # all images
    uv run python analysis/gallery.py crack tree   # just these

Each image shows one graph three times, side by side, with seed 0, and gives the
exact crossing count and layout time under each drawing. The first two panels use
the thesis preset; the third uses the current defaults. crack and finan512 need
the real-world graphs (samples/download_real_world.py), and stars the anvaka
corpus (samples/download_anvaka.py).
"""

from __future__ import annotations

import io
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import typer

ROOT = Path(__file__).resolve().parent.parent
GRAPHS = ROOT / "samples" / "graphs"
OUT = ROOT / "docs" / "gallery"

TUNED = {"strut_factor": 4.0, "centroid_factor": 1.0}
CURRENT = ("current defaults", {"preset": "default"})
CASES: dict[str, tuple[str, str, list[tuple[str, dict[str, Any]]]]] = {
    "crack": (
        "real_world/crack",
        "crack (10,240 vertices): thesis Table 4.2 reports 0 crossings",
        [
            ("thesis defaults", {}),
            (
                "ω 1.2, centroid 1, strut 4, 160 iterations",
                {**TUNED, "interlevel_scale": 1.2, "iterations": 160},
            ),
            CURRENT,
        ],
    ),
    "sierpinski": (
        "sierpinski_3282",
        "Sierpinski triangle (3,282 vertices)",
        [
            ("thesis defaults", {}),
            ("ω 2.0, centroid 1, strut 4", {**TUNED, "interlevel_scale": 2.0}),
            CURRENT,
        ],
    ),
    "tree": (
        "tree_06_05",
        "6-ary tree (9,331 vertices)",
        [
            ("thesis defaults (Walshaw coarsening)", {}),
            (
                "pruned coarsening, ω 2.0, centroid 1, strut 4, 5 iterations",
                {**TUNED, "coarsening": "pruned", "interlevel_scale": 2.0, "iterations": 5},
            ),
            CURRENT,
        ],
    ),
    "finan512": (
        "real_world/finan512",
        "finan512 (74,752 vertices)",
        [
            ("thesis defaults", {}),
            ("ω 1.8, centroid 1, strut 4 (tuned)", {**TUNED, "interlevel_scale": 1.8}),
            CURRENT,
        ],
    ),
    "stars": (
        "anvaka/bench_starOfStars",
        "starOfStars (4,795 vertices, 25 hubs with 39-299 leaves each), from anvaka's library comparison",
        [
            ("thesis defaults", {}),
            ("current defaults without leaf discs", {"preset": "default", "leaf_discs": False}),
            CURRENT,
        ],
    ),
}
DENSE = {"finan512"}  # drawn with thin edges and no node markers

# Cluster images: vertices only, coloured by community, as in thesis Fig. 6.1 (docs/clustering/).
# name -> (graph name from analysis/clustering.py, title, [(label, method name there)])
CLUSTER_PANELS = [
    ("thesis defaults", "thesis"),
    ("Fruchterman–Reingold", "fruchterman_reingold"),  # noqa: RUF001
    ("current defaults", "current"),
    ("current defaults + cap sampling, 3D", "current_cap_3d"),
]
CLUSTERS: dict[str, tuple[str, str, list[tuple[str, str]]]] = {
    "noack": (
        "noack_0.4",
        "Noack's clique graph G(8, 50, 1.0, 0.4), as in thesis Fig. 6.1: 400 vertices, coloured by cluster",
        CLUSTER_PANELS,
    ),
    "lfr": (
        "lfr_0.1",
        "LFR benchmark, mixing 0.15: 1,000 vertices, 34 communities, coloured by community",
        [
            *CLUSTER_PANELS[:3],
            ("current defaults + cap sampling + long-range struts (256 x 64)", "current_cap_lr"),
        ],
    ),
}
# Diagram images: labelled boxes with directed edges, through the Graphviz engine
# (docs/flow/, docs/graphviz/). name -> (graph name from analysis/flow.py, title, [(label, layout)]),
# where a layout is a key of flow.GRAPHVIZ_LAYOUTS or of STRAIGHT below.
STRAIGHT = {"graphdraw.directed.straight": ("graphdraw.directed", ["-Gsplines=line"])}
DIAGRAMS: dict[str, tuple[str, str, list[tuple[str, str]]]] = {
    "directed": (
        "rome/grafo2321_38|dag",
        "A Rome graph as a DAG (38 labelled boxes, 58 arcs), through Graphviz, flowing down",
        [
            ("dot", "dot"),
            ("graph-draw directed, straight edges", "graphdraw.directed.straight"),
            ("graph-draw directed, routed (the engine's default)", "graphdraw.directed"),
        ],
    ),
}
DIAGRAM_WIDTH = 2600  # the whole sheet; every panel shares one scale, so box sizes compare
NAMES = [*CASES, *CLUSTERS, *DIAGRAMS]


def render(graph: str, options: dict[str, Any], dense: bool) -> tuple[bytes, int, float]:
    try:
        import numba

        numba.set_num_threads(4)
    except ImportError:
        pass
    import cairosvg

    from graph_draw import RenderConfig, layout_graph, layout_preset, load_graphml, render_svg
    from graph_draw.metrics import count_crossings

    g = load_graphml(GRAPHS / f"{graph}.graphml")
    t0 = time.perf_counter()
    # "default settings" in the gallery are the thesis defaults; CURRENT names its preset.
    options = dict(options)
    preset = options.pop("preset", "thesis")
    drawing = layout_graph(g, layout_preset(preset, seed=0, **options))
    seconds = time.perf_counter() - t0
    crossings = count_crossings(drawing.positions, drawing.edges)
    rc = RenderConfig(
        width=640,
        height=640,
        margin=12,
        node_radius=0 if dense else 1.2,
        node_stroke_width=0,
        edge_width=0.15 if dense else 0.4,
        edge_opacity=0.55 if dense else 0.85,
        edge_stroke="#2a4d7a",
    )
    png: bytes = cairosvg.svg2png(bytestring=render_svg(drawing, rc).encode())
    return png, crossings, seconds


def render_clusters(graph: str, method: str) -> tuple[bytes, str]:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from clustering import _dots

    img, stat = _dots(graph, method, 640)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue(), f"community {stat}"


def render_diagram(graph: str, layout: str) -> tuple[str, str]:
    import subprocess
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import flow
    import mermaid

    for name, (base, extra) in STRAIGHT.items():
        command, args = flow.GRAPHVIZ_LAYOUTS[base]
        flow.GRAPHVIZ_LAYOUTS[name] = (command, [*args, *extra])
    text = next(d for d in flow.graphs() if d["name"] == graph)["dot"]
    prefix = flow.gv.DEFAULT_GRAPHVIZ
    result = flow._graphviz({"algo": layout, "text": text, "prefix": str(prefix)})
    if "error" in result:
        raise RuntimeError(f"{graph} {layout}: {result['error']}")
    scores = mermaid.score(result, "")
    command, args = flow.GRAPHVIZ_LAYOUTS[layout]
    argv = [str(prefix / "bin" / command), "-Tsvg", *(a.format(seed=0) for a in args)]
    svg = subprocess.run(argv, input=text, capture_output=True, text=True, check=True).stdout
    caption = (
        f"{scores['crossings']:,} crossings · {scores['edge_node']} edges through boxes"
        f" · {result['seconds']:.2f} s"
    )
    return svg, caption


def _svg_width(svg: str) -> float:
    import re

    found = re.search(r'<svg[^>]*\swidth="([\d.]+)pt"', svg)
    if not found:
        raise ValueError("no width in pt on the svg element")
    return float(found.group(1))


app = typer.Typer(add_completion=False, rich_markup_mode="rich")


@app.command(help="Render the gallery comparison images into docs/gallery/.")
def main(
    names: Annotated[list[str] | None, typer.Argument(help=f"Images to render: {', '.join(NAMES)}.")] = None,
    out: Annotated[Path, typer.Option("--out")] = OUT,
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    chosen = names or NAMES
    unknown = [n for n in chosen if n not in NAMES]
    if unknown:
        raise typer.BadParameter(f"unknown image(s) {unknown}; choose from {NAMES}")
    drawn = [n for n in chosen if n in CASES]
    dotted = [n for n in chosen if n in CLUSTERS]
    jobs = [(CASES[n][0], opts, n in DENSE) for n in drawn for _, opts in CASES[n][2]]
    dot_jobs = [(CLUSTERS[n][0], method) for n in dotted for _, method in CLUSTERS[n][2]]
    diagrams = [n for n in chosen if n in DIAGRAMS]
    diagram_jobs = [(DIAGRAMS[n][0], layout) for n in diagrams for _, layout in DIAGRAMS[n][2]]
    with ProcessPoolExecutor(6, mp_context=get_context("spawn")) as pool:
        results = list(pool.map(render, *zip(*jobs, strict=True))) if jobs else []
        dots = list(pool.map(render_clusters, *zip(*dot_jobs, strict=True))) if dot_jobs else []
        drawn_diagrams = (
            list(pool.map(render_diagram, *zip(*diagram_jobs, strict=True))) if diagram_jobs else []
        )
    captions = [(png, f"{crossings:,} crossings · {seconds:.1f} s") for png, crossings, seconds in results]
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 18)
        small = ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        font = small = ImageFont.load_default()
    out.mkdir(parents=True, exist_ok=True)
    panel, head = 640, 74
    it = iter(captions + dots)
    for name in drawn + dotted:
        _, title, options = CASES[name] if name in CASES else CLUSTERS[name]
        sheet = Image.new("RGB", (len(options) * (panel + 10) + 10, panel + head + 10), "white")
        draw = ImageDraw.Draw(sheet)
        draw.text((10, 8), title, fill="black", font=font)
        for col, (label, _) in enumerate(options):
            png, caption = next(it)
            x0 = 10 + col * (panel + 10)
            draw.text((x0, 34), label, fill="#333", font=small)
            draw.text((x0, 54), caption, fill="#777", font=small)
            sheet.paste(Image.open(io.BytesIO(png)), (x0, head + 4))
        sheet.save(out / f"{name}.png")
        typer.echo(f"wrote {out / f'{name}.png'}")
    import cairosvg

    it = iter(drawn_diagrams)
    for name in diagrams:
        _, title, layouts = DIAGRAMS[name]
        svgs = [(label, *next(it)) for label, _ in layouts]
        # cairosvg draws 1 pt as 4/3 px
        scale = 0.75 * (DIAGRAM_WIDTH - 10 * (len(svgs) + 1)) / sum(_svg_width(svg) for _, svg, _ in svgs)
        panels = [
            (
                label,
                Image.open(
                    io.BytesIO(
                        cairosvg.svg2png(bytestring=svg.encode(), scale=scale, background_color="white")
                    )
                ),
                caption,
            )
            for label, svg, caption in svgs
        ]
        height = max(img.height for _, img, _ in panels)
        sheet = Image.new(
            "RGB", (sum(img.width + 10 for _, img, _ in panels) + 10, height + head + 10), "white"
        )
        draw = ImageDraw.Draw(sheet)
        draw.text((10, 8), title, fill="black", font=font)
        x0 = 10
        for label, img, caption in panels:
            draw.text((x0, 34), label, fill="#333", font=small)
            draw.text((x0, 54), caption, fill="#777", font=small)
            sheet.paste(img, (x0, head + 4 + height - img.height))
            x0 += img.width + 10
        sheet.save(out / f"{name}.png")
        typer.echo(f"wrote {out / f'{name}.png'}")


if __name__ == "__main__":
    app()
