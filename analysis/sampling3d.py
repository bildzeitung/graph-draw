"""Strut samplers per graph, and 3D layouts: research program items 2.9 and 2.10.

samplers  every graph at the current defaults with all struts, cap sampling
          (alpha 0.5, 1, 2) and round-robin (alpha 1, 2), in 2D.
dims      the same graphs in 3D, with all struts and with cap sampling.
flatten   3D as a start for 2D: the coarse levels in 3D, the finest k levels
          in 2D after projecting onto the principal axes; and plain projection.
features  graph statistics that might pick a sampler.
analyse   the tables in docs/sampling3d/README.md.

    uv run python analysis/sampling3d.py samplers
    uv run python analysis/sampling3d.py dims
    uv run python analysis/sampling3d.py flatten
    uv run python analysis/sampling3d.py features
    uv run python analysis/sampling3d.py analyse
"""

from __future__ import annotations

import csv
import json
import math
import os
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benson import available, graph_path
from omega import GRAPHS as OMEGA_GRAPHS

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "sampling3d"
CLUSTER_GRAPHS = ["noack_0.4", "noack_0.5", "lfr_0.06", "lfr_0.1", "lfr_0.2"]  # built in memory
CPUS = os.cpu_count() or 1
SAMPLERS: dict[str, dict[str, Any]] = {
    "all": {},
    "cap0.5": {"strut_sampling": "cap", "strut_alpha": 0.5},
    "cap1": {"strut_sampling": "cap", "strut_alpha": 1.0},
    "cap2": {"strut_sampling": "cap", "strut_alpha": 2.0},
    "rr1": {"strut_sampling": "round_robin", "strut_alpha": 1.0},
    "rr2": {"strut_sampling": "round_robin", "strut_alpha": 2.0},
}
FLATTEN = (1, 2, 4, 8)
METRICS = {"crossings": False, "stress": False, "q_rng": True, "q_knn": True, "community": True}

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])
SeedsOpt = Annotated[int, typer.Option("--seeds", min=1)]
JobsOpt = Annotated[int, typer.Option("-j", "--jobs", min=1)]


@dataclass(frozen=True)
class Run:
    graph: str
    label: str
    options: dict[str, Any] = field(hash=False)
    seed: int = 0
    dimensions: int = 2
    flatten: int = 0  # finest levels laid out in 2D after a 3D start; -1: 3D projected at the end


def load(name: str) -> Any:
    if name in CLUSTER_GRAPHS:
        from clustering import build

        return build(name)
    from graph_draw import load_graphml

    return load_graphml(graph_path(name))


def graphs() -> list[str]:
    return available(OMEGA_GRAPHS) + CLUSTER_GRAPHS


def measure(run: Run) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    import networkx as nx
    import numpy as np

    from graph_draw import LayoutConfig, layout_graph
    from graph_draw.algorithm.multiscale import principal_projection
    from graph_draw.algorithm.struts import choose_struts
    from graph_draw.metrics import community_separation, count_crossings, shape_quality, stress

    g = load(run.graph)
    row: dict[str, Any] = {
        "graph": run.graph,
        "label": run.label,
        "seed": run.seed,
        "dimensions": run.dimensions,
        "flatten": run.flatten,
    }
    cfg = LayoutConfig(seed=run.seed, **run.options)  # the current defaults, plus the options
    t0 = time.perf_counter()
    if run.flatten > 0:
        d = layout_graph(g, cfg, dimensions=3, flatten_levels=run.flatten)
    else:
        d = layout_graph(g, cfg, dimensions=run.dimensions)
    row["seconds"] = round(time.perf_counter() - t0, 3)
    pos, edges = d.positions, d.edges
    if run.flatten < 0:
        pos = principal_projection(pos, 2)
    t1 = time.perf_counter()
    struts = choose_struts(len(pos), edges, cfg.strut_sampling, cfg.strut_alpha, np.random.default_rng(0))
    row["strut_seconds"] = round(time.perf_counter() - t1, 4)  # finest level only
    row["struts"] = len(struts)
    row["edges"] = len(edges)
    if pos.shape[1] == 2:
        row["crossings"] = count_crossings(pos, edges)
    for kind in ("rng", "knn"):
        row[f"q_{kind}"] = round(shape_quality(pos, edges, kind), 4)
    row["stress"] = round(stress(pos, edges), 4)
    communities = nx.get_node_attributes(g, "community")
    if communities:
        labels = np.array([communities[v] for v in g.nodes])
        row["community"] = round(community_separation(pos, labels, k=10), 4)
    return row


def execute(runs: list[Run], out: Path, jobs: int) -> None:
    # Largest graphs first, so the pool doesn't end on one long run.
    big = {"real_world/finan512": 0, "real_world/bcsstk31": 1, "real_world/fe_ocean": 2}
    runs = sorted(runs, key=lambda r: big.get(r.graph, 9))
    # Each finished run is appended to a .partial.jsonl file, and a restart skips the runs it holds,
    # so a crash or interruption loses nothing that finished.
    partial = out.with_suffix(".partial.jsonl")
    rows: list[dict[str, Any]] = []
    if partial.exists():
        rows = [json.loads(line) for line in partial.read_text().splitlines() if line.strip()]
    done = {_run_key(r) for r in rows}
    todo = [r for r in runs if (r.graph, r.label, r.seed, r.dimensions, r.flatten) not in done]
    if rows:
        typer.echo(f"resuming: {len(rows)} runs already in {partial.name}, {len(todo)} to go")
    OUT.mkdir(parents=True, exist_ok=True)
    if todo:
        with (
            ProcessPoolExecutor(min(jobs, len(todo)), mp_context=get_context("spawn")) as pool,
            open(partial, "a") as log,
        ):
            for fut in as_completed([pool.submit(measure, r) for r in todo]):
                rows.append(fut.result())
                log.write(json.dumps(rows[-1], default=lambda x: x.item()) + "\n")  # numpy scalars
                log.flush()
    rows.sort(key=lambda r: (r["graph"], r["label"], r["seed"]))
    fields = list(dict.fromkeys(k for r in rows for k in r))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    partial.unlink(missing_ok=True)
    typer.echo(f"wrote {out} ({len(rows)} runs)")


def _run_key(row: dict[str, Any]) -> tuple[str, str, int, int, int]:
    return (row["graph"], row["label"], int(row["seed"]), int(row["dimensions"]), int(row["flatten"]))


@app.command(help="All struts, cap and round-robin sampling at the current defaults, 2D.")
def samplers(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    runs = [Run(g, name, opts, s) for g in graphs() for name, opts in SAMPLERS.items() for s in range(seeds)]
    execute(runs, OUT / "samplers.csv", jobs)


@app.command(help="3D layouts, all struts and cap sampling.")
def dims(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    runs = [
        Run(g, f"{name}/3d", SAMPLERS[name], s, dimensions=3)
        for g in graphs()
        for name in ("all", "cap1")
        for s in range(seeds)
    ]
    execute(runs, OUT / "dims.csv", jobs)


@app.command(help="3D as a start for 2D: flatten the finest k levels, or project the 3D layout.")
def flatten(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    runs = [Run(g, "project", {}, s, flatten=-1, dimensions=3) for g in graphs() for s in range(seeds)]
    runs += [Run(g, f"flatten{k}", {}, s, flatten=k) for g in graphs() for k in FLATTEN for s in range(seeds)]
    execute(runs, OUT / "flatten.csv", jobs)


@app.command(help="Graph statistics that might pick a sampler.")
def features() -> None:
    import networkx as nx
    import numpy as np

    from graph_draw.algorithm.graph_ops import neighbour_of_neighbour_pairs
    from graph_draw.algorithm.struts import cap_struts

    rows = []
    for name in graphs():
        g = nx.convert_node_labels_to_integers(load(name))
        n = g.number_of_nodes()
        e = np.array(list(g.edges), dtype=np.int64)
        deg = np.bincount(e.ravel(), minlength=n)
        pairs = neighbour_of_neighbour_pairs(n, e)
        kept = cap_struts(pairs, deg, 1.0, np.random.default_rng(0))
        rows.append(
            {
                "graph": name,
                "n": n,
                "mean_degree": round(float(deg.mean()), 2),
                "degree_cv": round(float(deg.std() / deg.mean()), 3),
                "clustering": round(nx.average_clustering(g), 4),
                "struts_per_edge": round(len(pairs) / len(e), 3),
                "cap_keeps": round(len(kept) / max(len(pairs), 1), 3),
            }
        )
        typer.echo(rows[-1])
    with open(OUT / "features.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _means(name: str) -> dict[str, dict[str, dict[str, float]]]:
    """graph -> label -> metric -> mean over seeds."""
    raw: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    with open(OUT / name) as fh:
        for row in csv.DictReader(fh):
            raw[row["graph"], row["label"]].append(row)
    out: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    for (g, label), rows in raw.items():
        out[g][label] = {
            m: statistics.fmean(float(r[m]) for r in rows)
            for m in [*METRICS, "seconds", "struts"]
            if rows[0].get(m) not in (None, "")
        }
    return out


def _ratio(value: float, best: float, higher: bool) -> float:
    """How many times worse than the best (1 = best). Crossings get +1 so zero counts compare."""
    if higher:
        return (best + 1e-3) / (value + 1e-3)
    return (value + 1.0) / (best + 1.0) if best >= 1 or value >= 1 else (value + 1e-3) / (best + 1e-3)


def regret_table(
    means: dict[str, dict[str, dict[str, float]]], labels: list[str], metrics: list[str]
) -> None:
    """Geometric-mean regret of each label against the best label per graph and metric."""
    typer.echo("| setting | " + " | ".join([*metrics, "balanced", "time"]) + " |")
    typer.echo("|---|" + "---:|" * (len(metrics) + 2))
    for label in labels:
        logs: dict[str, list[float]] = defaultdict(list)
        for settings in means.values():
            if label not in settings:
                continue
            per = []
            for m in metrics:
                vals = [settings[s][m] for s in labels if s in settings and m in settings[s]]
                if m not in settings[label] or not vals:
                    continue
                higher = METRICS[m]
                r = math.log(_ratio(settings[label][m], max(vals) if higher else min(vals), higher))
                logs[m].append(r)
                per.append(r)
            logs["balanced"].append(statistics.fmean(per))
            logs["time"].append(math.log(settings[label]["seconds"] / settings[labels[0]]["seconds"]))
        cells = [
            f"{math.exp(statistics.fmean(logs[k])):.2f}" if logs[k] else "-" for k in [*metrics, "balanced"]
        ]
        cells.append(f"{math.exp(statistics.fmean(logs['time'])):.2f}x")
        typer.echo(f"| {label} | " + " | ".join(cells) + " |")


def per_graph(means: dict[str, dict[str, dict[str, float]]], labels: list[str], metric: str) -> None:
    typer.echo(f"\n{metric} per graph\n")
    typer.echo("| graph | " + " | ".join(labels) + " |")
    typer.echo("|---|" + "---:|" * len(labels))
    for g, settings in sorted(means.items()):
        if not all(metric in settings.get(lb, {}) for lb in labels):
            continue
        cells = [f"{settings[lb][metric]:.4g}" for lb in labels]
        typer.echo(f"| {g} | " + " | ".join(cells) + " |")


@app.command(help="The tables in docs/sampling3d/README.md.")
def analyse() -> None:
    two = [*METRICS]
    three = ["stress", "q_rng", "q_knn", "community"]
    if (OUT / "samplers.csv").exists():
        m = _means("samplers.csv")
        typer.echo("## Samplers, 2D: regret against the best sampler per graph\n")
        regret_table(m, list(SAMPLERS), two)
        for metric in ("crossings", "q_knn", "community", "seconds"):
            per_graph(m, list(SAMPLERS), metric)
    if (OUT / "dims.csv").exists() and (OUT / "samplers.csv").exists():
        m = _means("samplers.csv")
        for g, settings in _means("dims.csv").items():
            m[g].update(settings)
        labels = ["all", "cap1", "all/3d", "cap1/3d"]
        typer.echo("\n## 2D against 3D: regret against the best per graph\n")
        regret_table(m, labels, three)
        for metric in ("q_knn", "stress", "community", "seconds"):
            per_graph(m, labels, metric)
    if (OUT / "flatten.csv").exists() and (OUT / "samplers.csv").exists():
        m = _means("samplers.csv")
        for g, settings in _means("flatten.csv").items():
            m[g].update(settings)
        labels = ["all", "project", *[f"flatten{k}" for k in FLATTEN]]
        typer.echo("\n## 3D as a start for 2D: regret against the best per graph\n")
        regret_table(m, labels, two)
        for metric in ("crossings", "q_knn", "stress"):
            per_graph(m, labels, metric)


if __name__ == "__main__":
    app()
