"""Leaf discs: hubs and their leaves laid out as one disc (an idea of the author's, Nov 2026).

run       every graph of a corpus at the current defaults, with and without leaf
          discs, all struts and cap sampling, 2D. --corpus study (the omega
          study's 23 graphs plus the cluster graphs) or anvaka.
analyse   the tables in docs/leafdiscs/README.md.
pictures  drawings with and without leaf discs (docs/leafdiscs/discs.png).

    uv run python analysis/leafdiscs.py run --corpus study
    uv run python analysis/leafdiscs.py run --corpus anvaka
    uv run python analysis/leafdiscs.py run --corpus anvaka --study twins
    uv run python analysis/leafdiscs.py run --corpus anvaka --study hubs
    uv run python analysis/leafdiscs.py run --corpus anvaka --study longrange
    uv run python analysis/leafdiscs.py analyse
    uv run python analysis/leafdiscs.py pictures
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Annotated, Any

import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sampling3d
from longrange import anvaka_graphs

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "leafdiscs"
CPUS = os.cpu_count() or 1
CAP = {"strut_sampling": "cap", "strut_alpha": 1.0}
SETTINGS: dict[str, dict[str, Any]] = {
    "all": {},
    "cap1": CAP,
    "discs": {"leaf_discs": True, "leaf_spacing": 0.25},
    "discs_s1": {"leaf_discs": True, "leaf_spacing": 1.0},
    "discs_cap1": {"leaf_discs": True, "leaf_spacing": 0.25, **CAP},
}
# Twin fans (docs/leafdiscs/, "Twins between hubs"): the current defaults with and without them.
TWINS: dict[str, dict[str, Any]] = {"discs": {}, "twins": {"twin_fans": True}}
# Hub thinning (docs/leafdiscs/, "Thinning struts round hubs"): the current defaults and two thresholds.
HUBS: dict[str, dict[str, Any]] = {"discs": {}, "hub128": {"hub_degree": 128}, "hub256": {"hub_degree": 256}}


def _lr(weight: float, samples: int) -> dict[str, Any]:
    return {"long_range_samples": samples, "long_range_weight": weight}


# Leaf discs with long-range struts (docs/leafdiscs/, "With long-range struts"): the current defaults
# plus the long-range settings of docs/longrange/, and that study's best setting without discs.
LONGRANGE: dict[str, dict[str, Any]] = {
    "discs": {},
    "discs_lr4": _lr(4, 16),
    "discs_s64_w16": _lr(16, 64),
    "discs_s256_w64": _lr(64, 256),
    "discs_cap1_s64_w16": {**CAP, **_lr(16, 64)},
    "nodiscs_cap1_s64_w16": {"leaf_discs": False, **CAP, **_lr(16, 64)},
}
# --study name -> (settings, CSV prefix)
STUDIES: dict[str, tuple[dict[str, dict[str, Any]], str, str]] = {
    "main": (SETTINGS, "", "leaf discs"),
    "twins": (TWINS, "twins_", "twin fans"),
    "hubs": (HUBS, "hubs_", "hub thinning"),
    "longrange": (LONGRANGE, "longrange_", "leaf discs with long-range struts"),
}
CORPORA = ("study", "anvaka")

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


@app.command(help="Every graph of a corpus under one study's settings, 2D (<prefix><corpus>.csv).")
def run(
    corpus: Annotated[str, typer.Option(help="study or anvaka")] = "study",
    study: Annotated[str, typer.Option(help="main, twins, hubs or longrange")] = "main",
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 3,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = CPUS,
) -> None:
    if corpus not in CORPORA:
        raise typer.BadParameter(f"corpus must be one of {', '.join(CORPORA)}")
    names = anvaka_graphs() if corpus == "anvaka" else sampling3d.graphs()
    if study not in STUDIES:
        raise typer.BadParameter(f"study must be one of {', '.join(STUDIES)}")
    settings, prefix, _ = STUDIES[study]
    runs = [sampling3d.Run(g, k, o, s) for g in names for k, o in settings.items() for s in range(seeds)]
    sampling3d.OUT = OUT  # execute() writes to sampling3d.OUT
    sampling3d.execute(runs, OUT / f"{prefix}{corpus}.csv", jobs)


@app.command(help="The tables in docs/leafdiscs/README.md.")
def analyse() -> None:
    sampling3d.OUT = OUT
    for corpus in CORPORA:
        if not (OUT / f"{corpus}.csv").exists():
            continue
        m = sampling3d._means(f"{corpus}.csv")
        typer.echo(f"\n## {corpus}: regret against the best setting per graph\n")
        sampling3d.regret_table(m, list(SETTINGS), list(sampling3d.METRICS))
        for metric in ("crossings", "stress", "q_knn", "community", "seconds"):
            sampling3d.per_graph(m, list(SETTINGS), metric)
    for settings, prefix, title in [STUDIES[k] for k in ("twins", "hubs", "longrange")]:
        for corpus in CORPORA:
            if not (OUT / f"{prefix}{corpus}.csv").exists():
                continue
            m = sampling3d._means(f"{prefix}{corpus}.csv")
            typer.echo(f"\n## {title}, {corpus}: regret against the best setting per graph\n")
            sampling3d.regret_table(m, list(settings), list(sampling3d.METRICS))
            same = ("crossings", "stress")
            changed = {
                g: v for g, v in m.items() if any(v[k].get(x) != v["discs"].get(x) for k in v for x in same)
            }
            typer.echo(f"\n{len(changed)} of {len(m)} graphs change")
            for metric in ("crossings", "stress", "q_knn", "seconds"):
                sampling3d.per_graph(changed, list(settings), metric)


def _panel(graph: str, options: dict[str, Any], size: int) -> Any:
    """One drawing: edges grey, leaves blue, other vertices red, fitted to a size x size image."""
    import networkx as nx
    import numpy as np
    from PIL import Image, ImageDraw

    from graph_draw import LayoutConfig, layout_graph

    g = sampling3d.load(graph)
    h = nx.convert_node_labels_to_integers(g)
    e = np.array(h.edges)
    deg = np.bincount(e.ravel(), minlength=h.number_of_nodes())
    pos = layout_graph(g, LayoutConfig(seed=0, **options)).positions
    lo, hi = pos.min(axis=0), pos.max(axis=0)
    scale = (size - 16) / max(float((hi - lo).max()), 1e-12)
    xy = (pos - lo) * scale + (size - (hi - lo) * scale) / 2
    img = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(img)
    for a, b in e.tolist():
        draw.line([tuple(xy[a]), tuple(xy[b])], fill=(190, 190, 190))
    for v, (x, y) in enumerate(xy.tolist()):
        draw.point((x, y), fill=(30, 80, 160) if deg[v] == 1 else (200, 60, 40))
    return img


@app.command(help="Drawings with and without leaf discs (docs/leafdiscs/discs.png).")
def pictures(size: int = 300) -> None:
    from PIL import Image, ImageDraw, ImageFont

    try:
        bold, font = ImageFont.truetype("DejaVuSans-Bold.ttf", 16), ImageFont.truetype("DejaVuSans.ttf", 13)
    except OSError:
        bold = font = ImageFont.load_default()
    graphs = [
        ("anvaka/bench_starOfStars", "starOfStars"),
        ("anvaka/bench_megaStars", "megaStars"),
        ("anvaka/bench_EVA", "EVA"),
        ("anvaka/chess_openings", "chess openings"),
        ("tree_06_04", "6-ary tree"),
    ]
    rows = [("all struts\n(default)", "all"), ("cap sampling", "cap1"), ("leaf discs", "discs")]
    left, head, cap = 150, 40, 22
    sheet = Image.new("RGB", (left + len(graphs) * (size + 8), head + len(rows) * (size + cap + 8)), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 10), "Leaf discs: leaves left out of smoothing, placed on a ring round their hub (seed 0)",
              fill="black", font=bold)  # fmt: skip
    for i, (label, method) in enumerate(rows):
        y0 = head + i * (size + cap + 8)
        draw.text((10, y0 + size // 2), label, fill="#222", font=font)
        for j, (graph, caption) in enumerate(graphs):
            x0 = left + j * (size + 8)
            sheet.paste(_panel(graph, SETTINGS[method], size), (x0, y0))
            draw.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), outline="#ddd")
            draw.text((x0 + 4, y0 + size + 3), caption, fill="#333", font=font)
    OUT.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT / "discs.png")
    typer.echo(f"wrote {OUT / 'discs.png'}")


if __name__ == "__main__":
    app()
