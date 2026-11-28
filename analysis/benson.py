"""Experiments for the ideas in Dr. Maurice Benson's 2019-2020 emails.

One subcommand per idea; each writes a CSV of runs to docs/benson/.

sampling   (email 00) repulsion-strut sparsification: all struts vs the cap
           sampler at alpha 1-8; plus fixed iterations vs a stopping tolerance.
quality    (email 01) re-score existing results with shape-based quality.
threshold  (email 02) the round-robin strut builder's threshold, against cap.
dims       (email 02) 2D vs 3D layouts, compared by shape-based quality.
weights    (email 03) energy weights: thesis (1,1,1) vs local Kamada-Kawai.

Every run records layout time, the struts kept on the finest level, exact
crossings (2D), shape-based quality (Gabriel, RNG, kNN), stress, and, for
graphs with a "community" attribute, community separation.

    uv run python analysis/benson.py sampling
"""

from __future__ import annotations

import csv
import os
import time
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import typer

ROOT = Path(__file__).resolve().parent.parent
GRAPHS = ROOT / "samples" / "graphs"
LOCAL = ROOT / "emails" / "derived"  # graphs rebuilt from the emails' attachments (not in git)
OUT = ROOT / "docs" / "benson"
CPUS = os.cpu_count() or 1

SETTINGS: dict[str, dict[str, Any]] = {
    "default": {},
    "scenario2": {"strut_factor": 4.0, "centroid_factor": 1.0, "interlevel_scale": 1.5},
}


@dataclass(frozen=True)
class Run:
    graph: str
    label: str
    options: dict[str, Any] = field(hash=False)
    seed: int = 0


def graph_path(name: str) -> Path:
    for base in (GRAPHS, LOCAL):
        p = base / f"{name}.graphml"
        if p.exists():
            return p
    raise FileNotFoundError(name)


def available(names: Iterable[str]) -> list[str]:
    out = []
    for n in names:
        try:
            graph_path(n)
            out.append(n)
        except FileNotFoundError:
            typer.echo(f"skipping {n}: not found (see samples/ or emails/derived/)", err=True)
    return out


def measure(run: Run) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    import networkx as nx
    import numpy as np

    from graph_draw import LayoutError, layout_graph, layout_preset, load_graphml
    from graph_draw.algorithm.struts import choose_struts
    from graph_draw.metrics import community_separation, count_crossings, shape_quality, stress

    g = load_graphml(graph_path(run.graph))
    options = dict(run.options)
    row: dict[str, Any] = {"graph": run.graph, "label": run.label, "seed": run.seed, **options}
    # These experiments ran on the thesis defaults; unspecified settings stay at those values.
    cfg = layout_preset("thesis", seed=run.seed, **{k: v for k, v in options.items() if k != "dimensions"})
    t0 = time.perf_counter()
    try:
        d = layout_graph(g, cfg, dimensions=int(options.get("dimensions", 2)))
    except LayoutError:
        row["refused"] = 1
        return row
    row["seconds"] = round(time.perf_counter() - t0, 3)
    pos, edges = d.positions, d.edges
    n = len(pos)
    t1 = time.perf_counter()
    struts = choose_struts(n, edges, cfg.strut_sampling, cfg.strut_alpha, np.random.default_rng(run.seed))
    row["strut_seconds"] = round(time.perf_counter() - t1, 4)  # finest level only
    row["struts"] = len(struts)
    row["edges"] = len(edges)
    if pos.shape[1] == 2:
        row["crossings"] = count_crossings(pos, edges)
    for kind in ("gabriel", "rng", "knn"):
        row[f"q_{kind}"] = round(shape_quality(pos, edges, kind), 4)
    row["stress"] = round(stress(pos, edges), 4)
    communities = nx.get_node_attributes(g, "community")
    if communities:
        labels = np.array([communities[v] for v in g.nodes])
        row["community"] = round(community_separation(pos, labels), 4)
    return row


def execute(runs: list[Run], out: Path, jobs: int) -> None:
    rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(min(jobs, len(runs)), mp_context=get_context("spawn")) as pool:
        for fut in as_completed([pool.submit(measure, r) for r in runs]):
            rows.append(fut.result())
    rows.sort(key=lambda r: (r["graph"], r["label"], r["seed"]))
    fields = list(dict.fromkeys(k for r in rows for k in r))
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {out} ({len(rows)} runs)")


app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])
SeedsOpt = Annotated[int, typer.Option("--seeds", min=1)]
JobsOpt = Annotated[int, typer.Option("-j", "--jobs", min=1)]

SAMPLING_GRAPHS = [
    "lfr_1000", "maurice_lfr_1000", "real_world/3elt", "real_world/crack", "sierpinski_3282",
    "powerlaw_1000", "grid50_edges_removed_30", "real_world/add32",
]  # fmt: skip


@app.command(help="Email 00: strut sparsification (cap, alpha 1-8) and iteration stopping.")
def sampling(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    graphs = available(SAMPLING_GRAPHS)
    samplers: list[tuple[str, dict[str, Any]]] = [("all", {"strut_sampling": "all"})] + [
        (f"cap{a}", {"strut_sampling": "cap", "strut_alpha": float(a)}) for a in (1, 2, 4, 8)
    ]
    runs = [
        Run(g, f"{s}/{name}", {**opts, **SETTINGS[s]}, seed)
        for g in graphs
        for s in SETTINGS
        for name, opts in samplers
        for seed in range(seeds)
    ]
    # Iteration stopping: fixed 20 vs tolerance (max 1000), with all struts and with cap alpha=1.
    stops: list[tuple[str, dict[str, Any]]] = [
        ("fixed20", {"iterations": 20}),
        ("tol1e-3", {"iterations": 1000, "tolerance": 1e-3}),
        ("tol1e-4", {"iterations": 1000, "tolerance": 1e-4}),
    ]
    runs += [
        Run(g, f"stop/{stop}/{name}", {**sopts, **opts, **SETTINGS["scenario2"]}, seed)
        for g in graphs
        if g not in ("real_world/crack", "real_world/add32")  # keep the 1000-iteration runs affordable
        for stop, sopts in stops
        for name, opts in samplers[:2]
        for seed in range(seeds)
    ]
    execute(runs, OUT / "sampling.csv", jobs)


def _tuned(graph: str) -> dict[str, Any]:
    """The [layout] settings in samples/configs/tuned/<graph>.toml (seed excluded)."""
    from graph_draw.config import load_config

    layout = load_config(ROOT / "samples" / "configs" / "tuned" / f"{graph}.toml").layout
    keys = ("iterations", "strut_factor", "centroid_factor", "interlevel_scale")
    return {k: getattr(layout, k) for k in keys}


def _best_coarsening_settings() -> dict[tuple[str, str], dict[str, Any]]:
    """Each (graph, scheme)'s best setting in docs/coarsening/results.csv."""
    import statistics

    presets = {
        "default": {},
        "s2_w1.5_it20": {
            "strut_factor": 4.0,
            "centroid_factor": 1.0,
            "interlevel_scale": 1.5,
            "iterations": 20,
        },
        "s2_w2.0_it20": {
            "strut_factor": 4.0,
            "centroid_factor": 1.0,
            "interlevel_scale": 2.0,
            "iterations": 20,
        },
        "s2_w1.5_it5": {
            "strut_factor": 4.0,
            "centroid_factor": 1.0,
            "interlevel_scale": 1.5,
            "iterations": 5,
        },
        "s2_w2.0_it5": {
            "strut_factor": 4.0,
            "centroid_factor": 1.0,
            "interlevel_scale": 2.0,
            "iterations": 5,
        },
    }
    values: dict[tuple[str, str, str], list[float]] = {}
    refused: set[tuple[str, str, str]] = set()
    with open(ROOT / "docs" / "coarsening" / "results.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            key = (r["graph"], r["coarsening"], r["setting"])
            if r["crossings"] == "":
                refused.add(key)
            else:
                values.setdefault(key, []).append(float(r["crossings"]))
    best: dict[tuple[str, str], tuple[float, str]] = {}
    for (g, c, s), v in values.items():
        if (g, c, s) in refused:
            continue
        m = statistics.fmean(v)
        if (g, c) not in best or m < best[g, c][0]:
            best[g, c] = (m, s)
    return {k: {**presets[s], "coarsening": k[1]} for k, (_, s) in best.items()}


@app.command(help="Email 01: re-score tuned vs default and Walshaw vs pruned with shape-based quality.")
def quality(seeds: SeedsOpt = 3, jobs: JobsOpt = 12) -> None:
    real = available(
        f"real_world/{g}" for g in ("crack", "add32", "bcsstk33", "finan512", "bcsstk31", "fe_ocean", "3elt")
    )
    runs = [
        Run(g, label, opts, seed)
        for g in real
        for label, opts in (("default", {}), ("tuned", _tuned(g.split("/")[-1]) if "3elt" not in g else {}))
        if not ("3elt" in g and label == "tuned")
        for seed in range(seeds)
    ]
    best = _best_coarsening_settings()
    for tree in ("ba_tree_1000", "tree_06_04", "random_tree_1000", "binary_tree_1023"):
        for scheme in ("walshaw", "pruned"):
            runs += [Run(tree, f"{scheme}-best", best[tree, scheme], seed) for seed in range(seeds)]
    execute(runs, OUT / "quality.csv", jobs)


CORE_GRAPHS = [
    "real_world/3elt", "lfr_1000", "maurice_lfr_1000", "real_world/crack", "sierpinski_3282",
    "grid50_edges_removed_30", "binary_tree_1023",
]  # fmt: skip


@app.command(help="Email 02: round-robin strut builder threshold, against cap and all struts.")
def threshold(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    graphs = available([*CORE_GRAPHS, "real_world/add32", "powerlaw_1000"])
    variants: list[tuple[str, dict[str, Any]]] = [("all", {"strut_sampling": "all"})]
    for a in (0.5, 1.0, 2.0, 4.0):
        variants += [
            (f"cap{a:g}", {"strut_sampling": "cap", "strut_alpha": a}),
            (f"rr{a:g}", {"strut_sampling": "round_robin", "strut_alpha": a}),
        ]
    runs = [
        Run(g, f"scenario2/{name}", {**opts, **SETTINGS["scenario2"]}, seed)
        for g in graphs
        for name, opts in variants
        for seed in range(seeds)
    ]
    execute(runs, OUT / "threshold.csv", jobs)


@app.command(help="Email 02: 2D vs 3D layouts, scored by shape-based quality and stress.")
def dims(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    graphs = available(CORE_GRAPHS)
    struts: list[tuple[str, dict[str, Any]]] = [
        ("all", {"strut_sampling": "all"}),
        ("rr1", {"strut_sampling": "round_robin", "strut_alpha": 1.0}),
    ]
    runs = [
        Run(g, f"{s}/{name}/{d}d", {**opts, **SETTINGS[s], "dimensions": d}, seed)
        for g in graphs
        for s in SETTINGS
        for name, opts in struts
        for d in (2, 3)
        for seed in range(seeds)
    ]
    execute(runs, OUT / "dims.csv", jobs)


WEIGHTS: dict[str, dict[str, float]] = {
    "thesis": {"elastic_weight": 1.0, "edge_strut_weight": 1.0, "strut_weight": 1.0},
    # Kamada-Kawai stress for graph distance <= 2 (Benson, Apr 2020): alpha 0, beta 2, gamma 1/2, L_r = 2 L_e.
    "kk_local": {"elastic_weight": 0.0, "edge_strut_weight": 2.0, "strut_weight": 0.5},
}


@app.command(help="Email 03: energy weights, thesis (1,1,1) vs local Kamada-Kawai (0,2,1/2).")
def weights(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    graphs = available([*CORE_GRAPHS, "powerlaw_1000"])
    runs = [
        Run(
            g,
            f"{w}/c{c:g}/w{omega:g}/it{it}",
            {
                **WEIGHTS[w],
                "strut_factor": 2.0,
                "centroid_factor": c,
                "interlevel_scale": omega,
                "iterations": it,
            },
            seed,
        )
        for g in graphs
        for w in WEIGHTS
        for c in (0.0, 1.0, 2.0)
        for omega in (1.0, 1.5)
        for it in (20, 100)
        for seed in range(seeds)
    ]
    execute(runs, OUT / "weights.csv", jobs)


# --------------------------------------------------------------------------- pictures


def _project(pos: Any, dims: int) -> Any:
    """2D view of a layout: identity in 2D, a fixed oblique view in 3D."""
    import numpy as np

    if dims == 2:
        return pos
    centred = pos - pos.mean(axis=0)
    # Principal axes put the widest spread across the page; then tilt for depth.
    _, _, vt = np.linalg.svd(centred, full_matrices=False)
    p = centred @ vt.T
    a, b = np.radians(25), np.radians(-35)
    rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    return (p @ (ry @ rx).T)[:, :2]


def _panel_svg(pos: Any, edges: Any, colours: list[str] | None, size: int, edge_alpha: float) -> str:
    import numpy as np

    lo, hi = pos.min(axis=0), pos.max(axis=0)
    scale = (size - 24) / max(float((hi - lo).max()), 1e-12)
    xy = (pos - lo) * scale + (size - (hi - lo) * scale) / 2  # centred on both axes
    xy[:, 1] = size - xy[:, 1]
    lines = "".join(
        f'<line x1="{xy[a, 0]:.1f}" y1="{xy[a, 1]:.1f}" x2="{xy[b, 0]:.1f}" y2="{xy[b, 1]:.1f}"/>'
        for a, b in edges.tolist()
    )
    if colours is None:
        dots = ""
    else:
        order = np.random.default_rng(0).permutation(len(xy))  # no community always on top
        dots = "".join(
            f'<circle cx="{xy[i, 0]:.1f}" cy="{xy[i, 1]:.1f}" r="2.2" fill="{colours[i]}"/>' for i in order
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}">'
        f'<rect width="100%" height="100%" fill="white"/>'
        f'<g stroke="#5a6b80" stroke-width="0.35" stroke-opacity="{edge_alpha}">{lines}</g>{dots}</svg>'
    )


def render_panels(
    panels: list[tuple[str, str, dict[str, Any]]], title: str, out: Path, size: int = 520
) -> None:
    """Side-by-side drawings: each panel is (graph, caption, layout options incl. 'dimensions')."""
    import colorsys
    import io

    import cairosvg
    import networkx as nx
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    from graph_draw import layout_graph, layout_preset, load_graphml
    from graph_draw.metrics import community_separation, count_crossings, shape_quality

    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 17)
        small = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError:
        font = small = ImageFont.load_default()
    head = 82
    sheet = Image.new("RGB", (len(panels) * (size + 10) + 10, size + head + 10), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 8), title, fill="black", font=font)
    for k, (graph, caption, options) in enumerate(panels):
        g = load_graphml(graph_path(graph))
        dims = int(options.get("dimensions", 2))
        cfg = layout_preset("thesis", seed=0, **{key: v for key, v in options.items() if key != "dimensions"})
        d = layout_graph(g, cfg, dimensions=dims)
        comm = nx.get_node_attributes(g, "community")
        colours = None
        stats = f"Q_rng {shape_quality(d.positions, d.edges, 'rng'):.3f}"
        if comm:
            labels = np.array([comm[v] for v in g.nodes])
            uniq = sorted(set(labels.tolist()))
            hue = {c: i / len(uniq) for i, c in enumerate(uniq)}
            colours = [
                "#" + "".join(f"{int(255 * x):02x}" for x in colorsys.hls_to_rgb(hue[c], 0.45, 0.75))
                for c in labels
            ]
            stats += f" · communities {community_separation(d.positions, labels):.3f}"
        if dims == 2:
            stats = f"{count_crossings(d.positions, d.edges):,} crossings · " + stats
        svg = _panel_svg(_project(d.positions, dims), d.edges, colours, size, 0.25 if comm else 0.8)
        x0 = 10 + k * (size + 10)
        draw.text((x0, 34), caption, fill="#333", font=small)
        draw.text((x0, 54), stats, fill="#777", font=small)
        sheet.paste(Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))), (x0, head))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    typer.echo(f"wrote {out}")


@app.command(help="Pictures for the write-up (docs/benson/*.png).")
def pictures(which: Annotated[list[str] | None, typer.Argument()] = None) -> None:
    s2 = SETTINGS["scenario2"]
    lfr = "maurice_lfr_1000" if available(["maurice_lfr_1000"]) else "lfr_1000"
    sets: dict[str, tuple[str, list[tuple[str, str, dict[str, Any]]]]] = {
        "sampling": (
            f"Email 00 · {lfr}: all repulsion struts vs Benson's cap sampler (scenario-2 settings)",
            [
                (lfr, "all struts", {**s2}),
                (
                    lfr,
                    "cap, alpha 1 (about 20% of struts)",
                    {**s2, "strut_sampling": "cap", "strut_alpha": 1.0},
                ),
            ],
        ),
    }
    sets["samplers"] = (
        f"Email 02 · {lfr}: Benson's two samplers at alpha 1 (scenario-2 settings)",
        [
            (
                lfr,
                "cap: drops struts inside dense clusters",
                {**s2, "strut_sampling": "cap", "strut_alpha": 1.0},
            ),
            (lfr, "round-robin: keeps mostly within-cluster struts", {**s2, "strut_sampling": "round_robin"}),
        ],
    )
    sets["dims_3elt"] = (
        "Email 02 · 3elt (4,720 vertices): 2D vs 3D, default settings (3D shown in an oblique view)",
        [("real_world/3elt", "2D", {}), ("real_world/3elt", "3D", {"dimensions": 3})],
    )
    sets["dims_lfr"] = (
        f"Email 02 · {lfr}: 2D vs 3D, scenario-2 settings (3D shown in an oblique view)",
        [(lfr, "2D", {**s2}), (lfr, "3D", {**s2, "dimensions": 3})],
    )
    w15 = {"strut_factor": 2.0, "interlevel_scale": 1.5, "iterations": 20}
    sets["weights"] = (
        "Email 03 · Sierpinski (3,282 vertices), ω 1.5, strut 2, 20 iterations",
        [
            ("sierpinski_3282", "thesis weights, centroid 1", {**w15, "centroid_factor": 1.0}),
            ("sierpinski_3282", "thesis weights, centroid 0", {**w15, "centroid_factor": 0.0}),
            (
                "sierpinski_3282",
                "local Kamada-Kawai (0, 2, 1/2), centroid 0",
                {**w15, "centroid_factor": 0.0, **WEIGHTS["kk_local"]},
            ),
        ],
    )
    for name in which or list(sets):
        title, panels = sets[name]
        render_panels(panels, title, OUT / f"{name}.png")


if __name__ == "__main__":
    app()
