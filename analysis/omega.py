"""Choosing omega per graph: research program items 2.2 (regime detection) and 1.1 (adaptive omega).

features  graph statistics that might predict the best omega (diameter / sqrt(n),
          degrees, leaves, clustering, ratios between coarsening levels).
sweep     every graph at the current defaults with fixed omega 1.3-3.0, and with
          the adaptive modes (vertex ratio, diameter ratio) at several exponents.
analyse   per graph and metric, the best fixed omega; then the regret of each
          policy (one fixed omega, an adaptive mode, a feature rule) against it.

    uv run python analysis/omega.py features
    uv run python analysis/omega.py sweep
    uv run python analysis/omega.py analyse
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Annotated, Any

import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benson import Run, available, execute, graph_path, render_panels
from followup import LEAFY, OTHER, REAL_WORLD, SHALLOW

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "omega"
GRAPHS = [f"real_world/{g}" for g in REAL_WORLD] + LEAFY + SHALLOW + OTHER
# The current defaults, spelled out: the harness starts from the thesis preset.
BASE: dict[str, Any] = {"strut_factor": 4.0, "centroid_factor": 0.0, "coarsening": "pruned"}
FIXED = (1.3, 1.5, 1.75, 2.0, 2.5, 3.0)
ADAPTIVE = {"vertices": (0.5, 0.75, 1.0), "diameter": (0.75, 1.0, 1.25), "excess": (0.5, 1.0, 1.5)}
# metric -> True if higher is better
METRICS = {"crossings": False, "stress": False, "q_rng": True, "q_knn": True}

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])
SeedsOpt = Annotated[int, typer.Option("--seeds", min=1)]
JobsOpt = Annotated[int, typer.Option("-j", "--jobs", min=1)]


def _settings() -> list[tuple[str, dict[str, Any]]]:
    out = [(f"fixed/{w}", {**BASE, "interlevel_scale": w}) for w in FIXED]
    for mode, exponents in ADAPTIVE.items():
        out += [
            (
                f"{mode}/{p}",
                {**BASE, "interlevel_mode": mode, "interlevel_scale": 1.5, "interlevel_exponent": p},
            )
            for p in exponents
        ]
    return out


def _features(name: str) -> dict[str, Any]:
    import networkx as nx
    import numpy as np

    from graph_draw import load_graphml
    from graph_draw.algorithm.coarsening import build_hierarchy
    from graph_draw.algorithm.multiscale import _diameter

    g = nx.convert_node_labels_to_integers(load_graphml(graph_path(name)))
    n, m = g.number_of_nodes(), g.number_of_edges()
    deg = np.array([d for _, d in g.degree()])
    edges = np.array(list(g.edges))
    levels = build_hierarchy(n, edges, 5, np.random.default_rng(0), prune=True)
    diam = [max(_diameter(lv), 1) for lv in levels]
    v_ratio = [levels[k].n / levels[k + 1].n for k in range(len(levels) - 1)]
    d_ratio = [max(diam[k] / diam[k + 1], 1.0) for k in range(len(levels) - 1)]
    return {
        "graph": name,
        "n": n,
        "m": m,
        "mean_degree": round(2 * m / n, 3),
        "max_degree": int(deg.max()),
        "leaf_fraction": round(float((deg == 1).mean()), 4),
        "diameter": diam[0],
        "diam_per_sqrt_n": round(diam[0] / math.sqrt(n), 4),
        "clustering": round(nx.average_clustering(g), 4),
        "levels": len(levels),
        "mean_vertex_ratio": round(statistics.fmean(v_ratio), 4) if v_ratio else 1.0,
        "mean_diameter_ratio": round(statistics.fmean(d_ratio), 4) if d_ratio else 1.0,
    }


@app.command(help="Graph statistics for regime detection (2.2).")
def features(jobs: JobsOpt = 12) -> None:
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    names = available(GRAPHS)
    with ProcessPoolExecutor(min(jobs, len(names)), mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(_features, names))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "features.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {OUT / 'features.csv'} ({len(rows)} graphs)")


@app.command(help="Fixed omega sweep and adaptive modes on every graph (1.1, 2.2).")
def sweep(seeds: SeedsOpt = 3, jobs: JobsOpt = 12) -> None:
    runs = [
        Run(g, label, opts, seed)
        for g in available(GRAPHS)
        for label, opts in _settings()
        for seed in range(seeds)
    ]
    execute(runs, OUT / "sweep.csv", jobs)


@app.command(help="Add the 'excess' mode (fixed omega 1.5, raised on pruned levels) to sweep.csv.")
def excess(seeds: SeedsOpt = 3, jobs: JobsOpt = 12) -> None:
    graphs = available(GRAPHS)
    settings = [
        (
            f"excess/{p}",
            {**BASE, "interlevel_mode": "excess", "interlevel_scale": 1.5, "interlevel_exponent": p},
        )
        for p in ADAPTIVE["excess"]
    ]
    runs = [Run(g, label, opts, seed) for g in graphs for label, opts in settings for seed in range(seeds)]
    execute(runs, OUT / "excess.csv", jobs)


LEAF_DIFFER = [
    "ba_tree_1000",
    "binary_tree_1023",
    "caterpillar_500",
    "tree_06_04",
    "tree_06_05",
    "star_100",
    "spider_a",
]


@app.command(help="Fixed omega 1.5 vs the excess mode with 10 seeds, on the graphs where they differ.")
def confirm(seeds: SeedsOpt = 10, jobs: JobsOpt = 12) -> None:
    settings = [
        ("fixed/1.5", {**BASE, "interlevel_scale": 1.5}),
        (
            "excess/1.0",
            {**BASE, "interlevel_mode": "excess", "interlevel_scale": 1.5, "interlevel_exponent": 1.0},
        ),
    ]
    graphs = available(LEAF_DIFFER)
    runs = [Run(g, label, opts, seed) for g in graphs for label, opts in settings for seed in range(seeds)]
    execute(runs, OUT / "confirm.csv", jobs)


PICTURES = [
    ("tree_06_05", "6-ary tree, 9,331 vertices"),
    ("tree_06_04", "6-ary tree, 1,555 vertices"),
    ("binary_tree_1023", "binary tree, 1,023 vertices"),
    ("ba_tree_1000", "Barabási-Albert tree, 1,000 vertices"),
    ("caterpillar_500", "caterpillar, 500 vertices"),
    ("real_world/crack", "crack, 10,240 vertices (no leaves: control)"),
]


@app.command(help="Before / after pictures: fixed omega 1.5 vs the excess mode (docs/omega/*.png).")
def pictures(which: Annotated[list[str] | None, typer.Argument()] = None) -> None:
    from PIL import Image

    fixed = {**BASE, "interlevel_scale": 1.5}
    excess_opts = {**BASE, "interlevel_mode": "excess", "interlevel_scale": 1.5, "interlevel_exponent": 1.0}
    files = []
    for graph, title in PICTURES:
        stem = graph.split("/")[-1]
        if which and stem not in which:
            continue
        out = OUT / f"{stem}.png"
        render_panels(
            [
                (graph, "before: fixed omega 1.5", fixed),
                (graph, "after: interlevel_mode = excess", excess_opts),
            ],
            f"{title} · seed 0",
            out,
        )
        files.append(out)
    if not which:  # stack the per-graph sheets into one overview
        sheets = [Image.open(f) for f in files]
        overview = Image.new("RGB", (max(s.width for s in sheets), sum(s.height for s in sheets)), "white")
        y = 0
        for sheet in sheets:
            overview.paste(sheet, (0, y))
            y += sheet.height
        overview.save(OUT / "before_after.png")
        typer.echo(f"wrote {OUT / 'before_after.png'}")


def _means() -> dict[str, dict[str, dict[str, float]]]:
    """graph -> setting -> metric -> mean over seeds (refused settings left out)."""
    raw: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for name in ("sweep.csv", "excess.csv"):
        if not (OUT / name).exists():
            continue
        with open(OUT / name) as fh:
            for row in csv.DictReader(fh):
                raw[row["graph"], row["label"]].append(row)
    out: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    for (g, label), rows in raw.items():
        if any(r.get("refused") for r in rows):
            continue
        out[g][label] = {m: statistics.fmean(float(r[m]) for r in rows) for m in METRICS}
    return out


def _ratio(value: float, best: float, higher: bool) -> float:
    """How many times worse than the best (1 = best). Crossings get +1 so zero counts compare."""
    if higher:
        return (best + 1e-3) / (value + 1e-3)
    return (value + 1.0) / (best + 1.0) if best >= 1 or value >= 1 else (value + 1e-3) / (best + 1e-3)


def _regret(means: dict[str, dict[str, dict[str, float]]], pick: Any) -> dict[str, float]:
    """Geometric-mean regret over graphs, per metric and balanced (mean of the metrics' log regrets)."""
    logs: dict[str, list[float]] = defaultdict(list)
    for g, settings in means.items():
        label = pick(g, settings)
        if label not in settings:
            continue
        per = []
        for m, higher in METRICS.items():
            fixed = [settings[s][m] for s in settings if s.startswith("fixed/")]
            best = max(fixed) if higher else min(fixed)
            r = math.log(_ratio(settings[label][m], best, higher))
            logs[m].append(r)
            per.append(r)
        logs["balanced"].append(statistics.fmean(per))
    return {k: round(math.exp(statistics.fmean(v)), 3) for k, v in logs.items()}


@app.command(help="Best fixed omega per graph and metric; regret of each policy.")
def analyse() -> None:
    means = _means()
    with open(OUT / "features.csv") as fh:
        feats = {r["graph"]: r for r in csv.DictReader(fh)}

    def best_fixed(settings: dict[str, dict[str, float]], metric: str | None) -> str:
        fixed = [s for s in settings if s.startswith("fixed/")]
        if metric is None:  # balanced: lowest mean log regret across metrics

            def score(s: str) -> float:
                total = 0.0
                for m, higher in METRICS.items():
                    vals = [settings[x][m] for x in fixed]
                    total += math.log(_ratio(settings[s][m], max(vals) if higher else min(vals), higher))
                return total

            return min(fixed, key=score)
        higher = METRICS[metric]
        return (max if higher else min)(fixed, key=lambda s: settings[s][metric])

    typer.echo("## Best fixed omega per graph\n")
    cols = ["crossings", "stress", "q_rng", "q_knn", "balanced"]
    typer.echo("| graph | diam/√n | leaves | clustering | v-ratio | " + " | ".join(cols) + " |")
    typer.echo("|---|---:|---:|---:|---:|" + "---:|" * len(cols))
    for g in sorted(means, key=lambda x: float(feats[x]["diam_per_sqrt_n"])):
        f = feats[g]
        picks = [best_fixed(means[g], None if c == "balanced" else c).split("/")[1] for c in cols]
        typer.echo(
            f"| {g} | {f['diam_per_sqrt_n']} | {f['leaf_fraction']} | {f['clustering']} | "
            f"{f['mean_vertex_ratio']} | " + " | ".join(picks) + " |"
        )

    typer.echo("\n## Regret against the best fixed omega per graph (1.00 = always best)\n")
    policies: list[tuple[str, Any]] = [
        ("oracle: best fixed per graph (balanced)", lambda g, s: best_fixed(s, None))
    ]
    policies += [(f"fixed omega {w}", lambda g, s, w=w: f"fixed/{w}") for w in FIXED]
    for mode, exponents in ADAPTIVE.items():
        policies += [(f"{mode} ratio ^ {p}", lambda g, s, mode=mode, p=p: f"{mode}/{p}") for p in exponents]
    keys = [*METRICS, "balanced"]
    typer.echo("| policy | " + " | ".join(keys) + " |")
    typer.echo("|---|" + "---:|" * len(keys))
    for name, pick in policies:
        r = _regret(means, pick)
        typer.echo(f"| {name} | " + " | ".join(f"{r.get(k, float('nan')):.3f}" for k in keys) + " |")


if __name__ == "__main__":
    app()
