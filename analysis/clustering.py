"""Clustering: research program item 1.5 (thesis §6.4).

Does the layout separate clusters? Two families of graphs, generated in memory
from fixed seeds (no files needed):

- Noack's G(8, 50, 1.0, p), as in thesis Fig. 6.1: eight 50-vertex cliques,
  with each pair of vertices in different cliques joined with probability p.
- LFR community benchmarks with 1,000 vertices, swept over the mixing parameter.

Each graph is laid out several ways (the thesis preset, the current defaults,
the defaults with Benson's cap sampler, 3D, and Fruchterman-Reingold from
networkx as an outside baseline) and scored by community separation (the share
of each vertex's 10 nearest drawn neighbours in its own community) and the
silhouette of the communities in the drawing.

    uv run python analysis/clustering.py run
    uv run python analysis/clustering.py report
    uv run python analysis/clustering.py pictures
"""

from __future__ import annotations

import csv
import os
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import typer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "clustering"
sys.path.insert(0, str(ROOT / "samples"))

NOACK_P = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)
LFR_MU = (0.03, 0.06, 0.1, 0.15, 0.2, 0.3, 0.4)  # nominal; the measured mixing is reported
GRAPHS = [f"noack_{p}" for p in NOACK_P] + [f"lfr_{mu}" for mu in LFR_MU]
# "default" is the default setting at the time of this study, strut factor 4; the
# default has since become 32, which is the s32 methods without cap sampling.
OLD = {"strut_factor": 4.0}
METHODS: dict[str, dict[str, Any]] = {
    "thesis": {"preset": "thesis"},
    "default": {**OLD},
    "default_cap": {**OLD, "strut_sampling": "cap", "strut_alpha": 1.0},
    "default_3d": {**OLD, "dimensions": 3},
    "default_cap_3d": {**OLD, "strut_sampling": "cap", "strut_alpha": 1.0, "dimensions": 3},
    "s32_cap": {"strut_factor": 32.0, "strut_sampling": "cap", "strut_alpha": 1.0},
    "s32_cap_3d": {"strut_factor": 32.0, "strut_sampling": "cap", "strut_alpha": 1.0, "dimensions": 3},
    "fruchterman_reingold": {"fr": True},
}
# Not in the study's tables: the current defaults, used by the gallery (analysis/gallery.py).
EXTRA_METHODS: dict[str, dict[str, Any]] = {
    "current": {},
    "current_cap_3d": {"strut_sampling": "cap", "strut_alpha": 1.0, "dimensions": 3},
    # The community recipe from docs/longrange/: cap sampling with strong long-range struts.
    "current_cap_lr": {
        "strut_sampling": "cap",
        "strut_alpha": 1.0,
        "long_range_samples": 256,
        "long_range_weight": 64.0,
    },
}

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])
CPUS = os.cpu_count() or 1
SeedsOpt = Annotated[int, typer.Option("--seeds", min=1)]
JobsOpt = Annotated[int, typer.Option("-j", "--jobs", min=1)]


def noack(p: float, seed: int = 1, k: int = 8, n: int = 50) -> Any:
    """G(k, n, 1.0, p): k cliques of n vertices; vertices in different cliques joined with probability p."""
    import networkx as nx
    import numpy as np

    rng = np.random.default_rng(seed)
    g = nx.Graph()
    for c in range(k):
        members = range(c * n, (c + 1) * n)
        g.add_nodes_from(members, community=c)
        g.add_edges_from((a, b) for a in members for b in members if a < b)
    for a in range(k * n):
        for b in range((a // n + 1) * n, k * n):  # only vertices in later cliques
            if rng.random() < p:
                g.add_edge(a, b)
    return g


def build(name: str) -> Any:
    """The graph for a name like noack_0.2 or lfr_0.1. LFR generation can fail for a seed,
    so seeds 1, 2, ... are tried in order: the result is still deterministic."""
    import networkx as nx
    from generate import lfr

    kind, value = name.split("_")
    if kind == "noack":
        return noack(float(value))
    for seed in range(1, 50):
        try:
            return lfr(1000, float(value), seed)
        except nx.ExceededMaxIterations:
            continue
    raise RuntimeError(f"could not generate {name}")


def silhouette(pos: Any, labels: Any) -> float:
    """Mean silhouette of the communities in the drawing (Rousseeuw 1987), in [-1, 1]."""
    import numpy as np
    from scipy.spatial.distance import cdist

    d = cdist(pos, pos)
    groups = {c: np.flatnonzero(labels == c) for c in np.unique(labels)}
    a = np.empty(len(pos))
    b = np.full(len(pos), np.inf)
    for c, idx in groups.items():
        within = d[np.ix_(idx, idx)]
        a[idx] = within.sum(axis=1) / max(len(idx) - 1, 1)
        for c2, idx2 in groups.items():
            if c2 != c:
                b[idx] = np.minimum(b[idx], d[np.ix_(idx, idx2)].mean(axis=1))
    s = (b - a) / np.maximum(a, b)
    return float(np.nanmean(s))


def measure(graph: str, method: str, seed: int) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    import networkx as nx
    import numpy as np

    from graph_draw import LayoutConfig, layout_graph, layout_preset
    from graph_draw.metrics import community_separation

    g = build(graph)
    nodes = list(g.nodes)
    labels = np.array([g.nodes[v]["community"] for v in nodes])
    options = dict(METHODS[method])
    t0 = time.perf_counter()
    if options.pop("fr", False):
        layout = nx.spring_layout(g, seed=seed)
        pos = np.array([layout[v] for v in nodes])
    else:
        dims = int(options.pop("dimensions", 2))
        preset = options.pop("preset", None)
        cfg = layout_preset(preset, seed=seed, **options) if preset else LayoutConfig(seed=seed, **options)
        pos = layout_graph(g, cfg, dimensions=dims).positions
    seconds = time.perf_counter() - t0
    cut = sum(1 for a, b in g.edges if g.nodes[a]["community"] != g.nodes[b]["community"])
    sizes = np.bincount(labels)
    n = len(nodes)
    return {
        "graph": graph,
        "method": method,
        "seed": seed,
        "n": n,
        "m": g.number_of_edges(),
        "communities": len(sizes),
        "mixing": round(cut / g.number_of_edges(), 4),
        "chance": round(float((sizes * (sizes - 1)).sum() / (n * (n - 1))), 4),
        "community": round(community_separation(pos, labels), 4),
        "silhouette": round(silhouette(pos, labels), 4),
        "seconds": round(seconds, 3),
    }


@app.command(help="Lay out every graph with every method and score the clusters.")
def run(seeds: SeedsOpt = 5, jobs: JobsOpt = CPUS) -> None:
    tasks = [(g, m, s) for g in GRAPHS for m in METHODS for s in range(seeds)]
    rows = []
    with ProcessPoolExecutor(min(jobs, len(tasks)), mp_context=get_context("spawn")) as pool:
        for fut in as_completed([pool.submit(measure, *t) for t in tasks]):
            rows.append(fut.result())
    rows.sort(key=lambda r: (r["graph"], r["method"], r["seed"]))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "results.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {OUT / 'results.csv'} ({len(rows)} runs)")


STRUT_SWEEP = {
    f"s{sf:g}_{name}": {"strut_factor": sf, **opts}
    for sf in (2.0, 4.0, 8.0, 16.0, 32.0)
    for name, opts in (
        ("all", {}),
        ("cap0.5", {"strut_sampling": "cap", "strut_alpha": 0.5}),
        ("cap1", {"strut_sampling": "cap", "strut_alpha": 1.0}),
    )
}


def _measure_with(extra: dict[str, dict[str, Any]], graph: str, method: str, seed: int) -> dict[str, Any]:
    METHODS.update(extra)  # spawned workers start from the module's own METHODS
    return measure(graph, method, seed)


@app.command(help="Why LFR is harder: strut factor x strut sampling, 2D, at the defaults otherwise.")
def struts(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    graphs = [g for g in GRAPHS if g.startswith("lfr")] + ["noack_0.3", "noack_0.4"]
    tasks = [(g, m, s) for g in graphs for m in STRUT_SWEEP for s in range(seeds)]
    rows = []
    with ProcessPoolExecutor(min(jobs, len(tasks)), mp_context=get_context("spawn")) as pool:
        for fut in as_completed([pool.submit(_measure_with, STRUT_SWEEP, *t) for t in tasks]):
            rows.append(fut.result())
    rows.sort(key=lambda r: (r["graph"], r["method"], r["seed"]))
    with open(OUT / "struts.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {OUT / 'struts.csv'} ({len(rows)} runs)")


@app.command(help="Community separation and silhouette per graph and method (mean ± 95% half-width).")
def report(metric: str = "community", csv_name: str = "results.csv") -> None:
    from scipy.stats import t

    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    with open(OUT / csv_name) as fh:
        for row in csv.DictReader(fh):
            groups[row["graph"], row["method"]].append(row)
    methods = list(dict.fromkeys(m for _, m in groups))
    graphs = [g for g in GRAPHS if any(k[0] == g for k in groups)]
    typer.echo("| graph | mixing | chance | " + " | ".join(methods) + " |")
    typer.echo("|---|---:|---:|" + "---:|" * len(methods))
    for graph in graphs:
        cells = []
        first = groups[graph, methods[0]][0]
        for method in methods:
            xs = [float(r[metric]) for r in groups[graph, method]]
            half = t.ppf(0.975, len(xs) - 1) * statistics.stdev(xs) / len(xs) ** 0.5
            cells.append(f"{statistics.fmean(xs):.3f} ± {half:.3f}")
        typer.echo(f"| {graph} | {first['mixing']} | {first['chance']} | " + " | ".join(cells) + " |")


@app.command(
    help="Does a longer strut factor hurt other graphs? The omega-study graph set at the current defaults."
)
def general(seeds: SeedsOpt = 3, jobs: JobsOpt = 12) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from benson import Run, available, execute
    from omega import BASE
    from omega import GRAPHS as OMEGA_GRAPHS

    base = {**BASE, "interlevel_mode": "excess", "interlevel_scale": 1.5, "interlevel_exponent": 1.0}
    runs = [
        Run(g, f"s{sf:g}", {**base, "strut_factor": sf}, seed)
        for g in available(OMEGA_GRAPHS)
        for sf in (4.0, 8.0, 16.0, 32.0)
        for seed in range(seeds)
    ]
    execute(runs, OUT / "general.csv", jobs)


# Okabe-Ito: eight hues that stay distinct under the common colour-vision deficiencies.
OKABE_ITO = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7", "#000000"]


def _colours(labels: Any) -> list[str]:
    import colorsys

    uniq = sorted(set(labels.tolist()))
    if len(uniq) <= len(OKABE_ITO):
        return [OKABE_ITO[uniq.index(c)] for c in labels]
    hue = {c: (i * 0.618034) % 1.0 for i, c in enumerate(uniq)}  # golden-ratio steps spread the hues
    return [
        "#" + "".join(f"{int(255 * x):02x}" for x in colorsys.hls_to_rgb(hue[c], 0.45, 0.8)) for c in labels
    ]


def _dots(graph: str, method: str, size: int) -> tuple[Any, str]:
    """A vertices-only drawing (as in thesis Fig. 6.1) and its community separation."""
    import networkx as nx
    import numpy as np
    from benson import _project
    from PIL import Image, ImageDraw

    from graph_draw import LayoutConfig, layout_graph, layout_preset
    from graph_draw.metrics import community_separation

    g = build(graph)
    nodes = list(g.nodes)
    labels = np.array([g.nodes[v]["community"] for v in nodes])
    options = dict(METHODS.get(method) or EXTRA_METHODS[method])
    dims = int(options.pop("dimensions", 2))
    if options.pop("fr", False):
        layout = nx.spring_layout(g, seed=0)
        pos = np.array([layout[v] for v in nodes])
    else:
        preset = options.pop("preset", None)
        cfg = layout_preset(preset, seed=0, **options) if preset else LayoutConfig(seed=0, **options)
        pos = layout_graph(g, cfg, dimensions=dims).positions
    score = community_separation(pos, labels)
    xy = _project(pos, dims)
    lo, hi = xy.min(axis=0), xy.max(axis=0)
    scale = (size - 16) / max(float((hi - lo).max()), 1e-12)
    xy = (xy - lo) * scale + (size - (hi - lo) * scale) / 2
    img = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(img)
    r = 2.6 if len(nodes) <= 400 else 1.8
    colours = _colours(labels)
    for i in np.random.default_rng(0).permutation(len(nodes)):  # no community always on top
        x, y = xy[i, 0], size - xy[i, 1]
        draw.ellipse((x - r, y - r, x + r, y + r), fill=colours[i])
    return img, f"separation {score:.2f}"


def _grid(rows: list[tuple[str, list[tuple[str, str, str]]]], title: str, out: Path, size: int = 260) -> None:
    """rows: (row label, [(graph, method, column caption)]); vertices-only panels."""
    from PIL import Image, ImageDraw, ImageFont

    try:
        bold, font = ImageFont.truetype("DejaVuSans-Bold.ttf", 16), ImageFont.truetype("DejaVuSans.ttf", 13)
    except OSError:
        bold = font = ImageFont.load_default()
    left, head, cap = 170, 40, 36
    cols = max(len(r[1]) for r in rows)
    sheet = Image.new("RGB", (left + cols * (size + 8), head + len(rows) * (size + cap + 8)), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 10), title, fill="black", font=bold)
    for i, (label, panels) in enumerate(rows):
        y0 = head + i * (size + cap + 8)
        draw.text((10, y0 + size // 2), label, fill="#222", font=font)
        for j, (graph, method, caption) in enumerate(panels):
            img, stat = _dots(graph, method, size)
            x0 = left + j * (size + 8)
            sheet.paste(img, (x0, y0))
            draw.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), outline="#ddd")
            draw.text((x0 + 4, y0 + size + 2), caption, fill="#333", font=font)
            draw.text((x0 + 4, y0 + size + 18), stat, fill="#777", font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    typer.echo(f"wrote {out}")


@app.command(help="Pictures: thesis Fig. 6.1 reproduced, and the LFR comparison (docs/clustering/*.png).")
def pictures() -> None:
    noack_cols = [(f"noack_{p}", f"p = {p}") for p in (0.1, 0.2, 0.4, 0.6)]
    _grid(
        [
            (label, [(g, method, cap) for g, cap in noack_cols])
            for label, method in (
                ("thesis preset", "thesis"),
                ("old defaults\n(strut factor 4)", "default"),
                ("strut factor 32\n+ cap sampling", "s32_cap"),
                ("Fruchterman-\nReingold", "fruchterman_reingold"),
            )
        ],
        "Noack's G(8, 50, 1.0, p), as in thesis Fig. 6.1: vertices only, coloured by cluster, seed 0",
        OUT / "noack.png",
    )
    lfr_cols = [("lfr_0.06", "mixing 0.10"), ("lfr_0.15", "mixing 0.23"), ("lfr_0.3", "mixing 0.44")]
    _grid(
        [
            (label, [(g, method, cap) for g, cap in lfr_cols])
            for label, method in (
                ("old defaults\n(strut factor 4)", "default"),
                ("strut factor 32\n+ cap sampling", "s32_cap"),
                ("strut factor 32\n+ cap, 3D", "s32_cap_3d"),
                ("Fruchterman-\nReingold", "fruchterman_reingold"),
            )
        ],
        "LFR benchmark, 1,000 vertices, 34 communities: vertices only, coloured by community, seed 0",
        OUT / "lfr.png",
    )


if __name__ == "__main__":
    app()
