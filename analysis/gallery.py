"""Render the docs/gallery comparison images: default settings against the best found.

    uv run python analysis/gallery.py              # all images
    uv run python analysis/gallery.py crack tree   # just these

Each image shows one graph twice, side by side, with seed 0, and gives the
exact crossing count and layout time under each drawing. finan512 needs the
real-world graphs (samples/download_real_world.py).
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
CASES: dict[str, tuple[str, str, list[tuple[str, dict[str, Any]]]]] = {
    "crack": (
        "real_world/crack",
        "crack (10,240 vertices): thesis Table 4.2 reports 0 crossings",
        [
            ("default settings", {}),
            (
                "ω 1.2, centroid 1, strut 4, 160 iterations",
                {**TUNED, "interlevel_scale": 1.2, "iterations": 160},
            ),
        ],
    ),
    "sierpinski": (
        "sierpinski_3282",
        "Sierpinski triangle (3,282 vertices)",
        [("default settings", {}), ("ω 2.0, centroid 1, strut 4", {**TUNED, "interlevel_scale": 2.0})],
    ),
    "tree": (
        "tree_06_05",
        "6-ary tree (9,331 vertices)",
        [
            ("Walshaw coarsening, default settings", {}),
            (
                "pruned coarsening, ω 2.0, centroid 1, strut 4, 5 iterations",
                {**TUNED, "coarsening": "pruned", "interlevel_scale": 2.0, "iterations": 5},
            ),
        ],
    ),
    "finan512": (
        "real_world/finan512",
        "finan512 (74,752 vertices)",
        [
            ("default settings", {}),
            ("ω 1.8, centroid 1, strut 4 (tuned)", {**TUNED, "interlevel_scale": 1.8}),
        ],
    ),
}
DENSE = {"finan512"}  # drawn with thin edges and no node markers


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
    # "default settings" in the gallery are the thesis defaults.
    drawing = layout_graph(g, layout_preset("thesis", seed=0, **options))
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


app = typer.Typer(add_completion=False, rich_markup_mode="rich")


@app.command(help="Render the gallery comparison images into docs/gallery/.")
def main(
    names: Annotated[list[str] | None, typer.Argument(help=f"Images to render: {', '.join(CASES)}.")] = None,
    out: Annotated[Path, typer.Option("--out")] = OUT,
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    chosen = names or list(CASES)
    unknown = [n for n in chosen if n not in CASES]
    if unknown:
        raise typer.BadParameter(f"unknown image(s) {unknown}; choose from {list(CASES)}")
    jobs = [(CASES[n][0], opts, n in DENSE) for n in chosen for _, opts in CASES[n][2]]
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
        results = list(pool.map(render, *zip(*jobs, strict=True)))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 18)
        small = ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        font = small = ImageFont.load_default()
    out.mkdir(parents=True, exist_ok=True)
    panel, head = 640, 74
    it = iter(results)
    for name in chosen:
        _, title, options = CASES[name]
        sheet = Image.new("RGB", (2 * panel + 30, panel + head + 10), "white")
        draw = ImageDraw.Draw(sheet)
        draw.text((10, 8), title, fill="black", font=font)
        for col, (label, _) in enumerate(options):
            png, crossings, seconds = next(it)
            x0 = 10 + col * (panel + 10)
            draw.text((x0, 34), label, fill="#333", font=small)
            draw.text((x0, 54), f"{crossings:,} crossings · {seconds:.1f} s", fill="#777", font=small)
            sheet.paste(Image.open(io.BytesIO(png)), (x0, head + 4))
        sheet.save(out / f"{name}.png")
        typer.echo(f"wrote {out / f'{name}.png'}")


if __name__ == "__main__":
    app()
