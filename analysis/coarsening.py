"""Compare Walshaw and pruned coarsening (research program 1.3 / 3.1).

compare  Lays out each graph with both schemes at five settings and five
         seeds, recording exact crossings and run time. Settings where omega**k
         exceeds the strut-range guard are recorded as refused.

picture  Draws each graph with both schemes side by side, each at its best
         setting from the compare results (uses cairosvg and pillow, which are
         dev dependencies).

    uv run python analysis/coarsening.py compare
    uv run python analysis/coarsening.py picture
"""

from __future__ import annotations

import csv
import io
import os
import statistics
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import typer

ROOT = Path(__file__).resolve().parent.parent
GRAPHS = ROOT / "samples" / "graphs"
OUT = ROOT / "docs" / "coarsening"
DEFAULT_GRAPHS = [
    "star_100", "ba_tree_1000", "random_tree_1000", "binary_tree_1023", "caterpillar_500",
    "grid30_pendants", "tree_06_04", "real_world/add32", "grid50_edges_removed_30", "spider_a",
    "real_world/crack",
]  # fmt: skip
SETTINGS: dict[str, dict[str, float]] = {
    "default": {"strut_factor": 2.0, "centroid_factor": 2.0, "interlevel_scale": 1.0, "iterations": 20},
    "s2_w1.5_it20": {"strut_factor": 4.0, "centroid_factor": 1.0, "interlevel_scale": 1.5, "iterations": 20},
    "s2_w2.0_it20": {"strut_factor": 4.0, "centroid_factor": 1.0, "interlevel_scale": 2.0, "iterations": 20},
    "s2_w1.5_it5": {"strut_factor": 4.0, "centroid_factor": 1.0, "interlevel_scale": 1.5, "iterations": 5},
    "s2_w2.0_it5": {"strut_factor": 4.0, "centroid_factor": 1.0, "interlevel_scale": 2.0, "iterations": 5},
}
SCHEMES = ("walshaw", "pruned")
PICTURE_GRAPHS = {
    "ba_tree_1000": "Power-law tree (1,000 vertices)",
    "tree_06_04": "6-ary tree (1,555 vertices)",
    "random_tree_1000": "Random tree (1,000 vertices)",
    "binary_tree_1023": "Binary tree (1,023 vertices)",
}


def _config(setting: str, scheme: str, seed: int) -> Any:
    from graph_draw import layout_preset

    s = SETTINGS[setting]
    return layout_preset(
        "thesis",
        seed=seed,
        coarsening=scheme,
        strut_factor=s["strut_factor"],
        centroid_factor=s["centroid_factor"],
        interlevel_scale=s["interlevel_scale"],
        iterations=int(s["iterations"]),
    )


def run_one(graph: str, setting: str, scheme: str, seed: int) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    from graph_draw import LayoutError, layout_graph, load_graphml
    from graph_draw.metrics import count_crossings

    g = load_graphml(GRAPHS / f"{graph}.graphml")
    t0 = time.perf_counter()
    try:
        d = layout_graph(g, _config(setting, scheme, seed))
        crossings: int | str = count_crossings(d.positions, d.edges)
    except LayoutError:
        crossings = ""  # refused: omega too strong for this hierarchy's depth
    return {
        "graph": Path(graph).name,
        "setting": setting,
        "coarsening": scheme,
        "seed": seed,
        "crossings": crossings,
        "seconds": round(time.perf_counter() - t0, 3),
    }


app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


@app.command(help="Run both coarsening schemes over graphs, settings and seeds; write results.csv.")
def compare(
    graphs: Annotated[
        list[str] | None, typer.Argument(help="Sample graph names (default: the leafy set).")
    ] = None,
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = os.cpu_count() or 1,
    out: Annotated[Path, typer.Option("--out")] = OUT / "results.csv",
) -> None:
    tasks = [
        (g, s, c, seed)
        for g in graphs or DEFAULT_GRAPHS
        for s in SETTINGS
        for c in SCHEMES
        for seed in range(seeds)
    ]
    rows = []
    with ProcessPoolExecutor(min(jobs, len(tasks)), mp_context=get_context("spawn")) as pool:
        for fut in as_completed([pool.submit(run_one, *t) for t in tasks]):
            rows.append(fut.result())
    rows.sort(key=lambda r: (r["graph"], r["setting"], r["coarsening"], r["seed"]))
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {out} ({len(rows)} runs)")


def best_settings(results: Path) -> dict[tuple[str, str], tuple[str, float]]:
    """(graph, scheme) -> (best setting, mean crossings), ignoring refused settings."""
    values: dict[tuple[str, str, str], list[float | None]] = defaultdict(list)
    with open(results, newline="") as fh:
        for r in csv.DictReader(fh):
            values[r["graph"], r["setting"], r["coarsening"]].append(
                None if r["crossings"] == "" else float(r["crossings"])
            )
    best: dict[tuple[str, str], tuple[str, float]] = {}
    for (g, s, c), v in values.items():
        if None in v:
            continue
        mean = statistics.fmean(x for x in v if x is not None)
        if (g, c) not in best or mean < best[g, c][1]:
            best[g, c] = (s, mean)
    return best


@app.command(help="Draw Walshaw and pruned layouts side by side at their best settings.")
def picture(
    results: Annotated[Path, typer.Option("--results")] = OUT / "results.csv",
    out: Annotated[Path, typer.Option("--out")] = OUT / "pruned_vs_walshaw.png",
) -> None:
    import cairosvg
    from PIL import Image, ImageDraw, ImageFont

    from graph_draw import RenderConfig, layout_graph, load_graphml, render_svg
    from graph_draw.metrics import count_crossings

    best = best_settings(results)
    rc = RenderConfig(
        width=520,
        height=520,
        margin=14,
        node_radius=1.6,
        node_stroke_width=0,
        edge_width=0.6,
        edge_opacity=0.9,
    )
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 17)
        small = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError:
        font = small = ImageFont.load_default()
    panel, head = 520, 70
    sheet = Image.new("RGB", (2 * panel + 30, len(PICTURE_GRAPHS) * (panel + head) + 10), "white")
    draw = ImageDraw.Draw(sheet)
    for row, (name, title) in enumerate(PICTURE_GRAPHS.items()):
        g = load_graphml(GRAPHS / f"{name}.graphml")
        y0 = row * (panel + head) + 10
        draw.text((10, y0), title, fill="black", font=font)
        for col, scheme in enumerate(SCHEMES):
            setting, mean = best[name, scheme]
            t0 = time.perf_counter()
            drawing = layout_graph(g, _config(setting, scheme, 0))
            seconds = time.perf_counter() - t0
            crossings = count_crossings(drawing.positions, drawing.edges)
            png = cairosvg.svg2png(bytestring=render_svg(drawing, rc).encode())
            x0 = 10 + col * (panel + 10)
            sheet.paste(Image.open(io.BytesIO(png)), (x0, y0 + head - 18))
            caption = f"{scheme.title()}: {crossings:,} crossings (5-seed mean {mean:,.0f}), {seconds:.2f}s"
            draw.text((x0, y0 + 26), caption, fill="#333", font=small)
            draw.text((x0, y0 + 44), f"setting {setting}", fill="#777", font=small)
    sheet.save(out)
    typer.echo(f"wrote {out}")


if __name__ == "__main__":
    app()
