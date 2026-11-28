"""Sampled long-range struts: research program item 4.5.

clusters  community separation on Noack's and the LFR graphs, with and without
          long-range struts, cap sampling and 3D, against Fruchterman-Reingold.
strength  samples x weight on the community graphs (cap sampling, 2D).
general   the 23 graphs of the omega study plus the cluster graphs: does the
          option hurt elsewhere, and can it replace struts around hubs?
          --corpus anvaka runs it on the 75 distinct graphs of
          samples/download_anvaka.py instead (general_anvaka.csv).
analyse   the tables in docs/longrange/README.md.
timing    layout time on the large graphs, fastest of three.
pictures  LFR drawings with and without long-range struts.

    uv run python analysis/longrange.py clusters
    uv run python analysis/longrange.py strength
    uv run python analysis/longrange.py general
    uv run python analysis/longrange.py general --corpus anvaka
    uv run python analysis/longrange.py analyse
    uv run python analysis/longrange.py timing
    uv run python analysis/longrange.py pictures
"""

from __future__ import annotations

import csv
import math
import os
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sampling3d
from clustering import GRAPHS as CLUSTER_GRAPHS
from clustering import _measure_with

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "longrange"
CPUS = os.cpu_count() or 1
CAP = {"strut_sampling": "cap", "strut_alpha": 1.0}


def lr(weight: float, samples: int = 16, mode: str = "push") -> dict[str, Any]:
    return {"long_range_samples": samples, "long_range_weight": weight, "long_range_mode": mode}


CLUSTER_METHODS: dict[str, dict[str, Any]] = {
    "current": {},
    "lr4": lr(4),
    "lr4_spring": lr(4, mode="spring"),
    "s256_w64": lr(64, 256),
    "cap": CAP,
    "cap_lr4": {**CAP, **lr(4)},
    "cap_s256_w64": {**CAP, **lr(64, 256)},
    "cap_s256_w64_spring": {**CAP, **lr(64, 256, "spring")},
    "cap_3d": {**CAP, "dimensions": 3},
    "cap_lr4_3d": {**CAP, **lr(4), "dimensions": 3},
    "cap_s256_w64_3d": {**CAP, **lr(64, 256), "dimensions": 3},
    "fruchterman_reingold": {"fr": True},
}
STRENGTH = {f"cap_s{s}_w{w:g}": {**CAP, **lr(w, s)} for s in (4, 16, 64, 256) for w in (1.0, 4.0, 16.0, 64.0)}
STRENGTH_GRAPHS = ["lfr_0.03", "lfr_0.1", "lfr_0.15", "lfr_0.3", "noack_0.5"]
GENERAL: dict[str, dict[str, Any]] = {
    "all": {},
    "cap1": CAP,
    "lr4": lr(4),
    "cap1_lr4": {**CAP, **lr(4)},
    "s64_w16": lr(16, 64),
    "cap1_s64_w16": {**CAP, **lr(16, 64)},
    "s256_w64": lr(64, 256),
    "cap1_s256_w64": {**CAP, **lr(64, 256)},
}

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])
SeedsOpt = Annotated[int, typer.Option("--seeds", min=1)]
JobsOpt = Annotated[int, typer.Option("-j", "--jobs", min=1)]


def _write(rows: list[dict[str, Any]], name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {OUT / name} ({len(rows)} runs)")


def _cluster_runs(
    methods: dict[str, dict[str, Any]], graphs: list[str], seeds: int, jobs: int, name: str
) -> None:
    tasks = [(g, m, s) for g in graphs for m in methods for s in range(seeds)]
    rows = []
    with ProcessPoolExecutor(min(jobs, len(tasks)), mp_context=get_context("spawn")) as pool:
        for fut in as_completed([pool.submit(_measure_with, methods, *t) for t in tasks]):
            rows.append(fut.result())
    rows.sort(key=lambda r: (r["graph"], r["method"], r["seed"]))
    _write(rows, name)


@app.command(help="Community separation with long-range struts, cap sampling and 3D, against FR.")
def clusters(seeds: SeedsOpt = 5, jobs: JobsOpt = CPUS) -> None:
    _cluster_runs(CLUSTER_METHODS, CLUSTER_GRAPHS, seeds, jobs, "clusters.csv")


@app.command(help="Samples x weight, with cap sampling, on the community graphs.")
def strength(seeds: SeedsOpt = 3, jobs: JobsOpt = CPUS) -> None:
    _cluster_runs(STRENGTH, STRENGTH_GRAPHS, seeds, jobs, "strength.csv")


ANVAKA = ROOT / "samples" / "graphs" / "anvaka"
ANVAKA_DUPLICATES = {"bench_CSphd", "bench_powerGrid"}  # same graphs as ss_CSphd and ss_USpowerGrid


def anvaka_graphs() -> list[str]:
    """The anvaka corpus, largest first (so the pool doesn't end on one long run)."""
    manifest = ANVAKA / "manifest.csv"
    if not manifest.exists():
        raise typer.BadParameter("run samples/download_anvaka.py first")
    with open(manifest, newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["name"] not in ANVAKA_DUPLICATES]
    rows.sort(key=lambda r: -int(r["edges"]))
    return [f"anvaka/{r['name']}" for r in rows]


@app.command(help="Every omega-study graph and the cluster graphs, 2D, with and without long-range struts.")
def general(
    seeds: SeedsOpt = 3,
    jobs: JobsOpt = CPUS,
    corpus: Annotated[str, typer.Option(help="study (omega + cluster graphs) or anvaka")] = "study",
) -> None:
    if corpus not in ("study", "anvaka"):
        raise typer.BadParameter("corpus must be study or anvaka")
    names = anvaka_graphs() if corpus == "anvaka" else sampling3d.graphs()
    runs = [
        sampling3d.Run(g, name, opts, s)
        for g in names
        for name, opts in GENERAL.items()
        for s in range(seeds)
    ]
    sampling3d.OUT = OUT  # execute() writes to sampling3d.OUT
    sampling3d.execute(runs, OUT / ("general.csv" if corpus == "study" else "general_anvaka.csv"), jobs)


def _cluster_table(name: str, methods: list[str], metric: str = "community") -> None:
    from scipy.stats import t

    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    mixing: dict[str, str] = {}
    with open(OUT / name) as fh:
        for row in csv.DictReader(fh):
            groups[row["graph"], row["method"]].append(float(row[metric]))
            mixing[row["graph"]] = row["mixing"]
    typer.echo("| graph | mixing | " + " | ".join(methods) + " |")
    typer.echo("|---|---:|" + "---:|" * len(methods))
    for graph in [g for g in CLUSTER_GRAPHS if g in mixing]:
        cells = []
        for m in methods:
            xs = groups[graph, m]
            half = t.ppf(0.975, len(xs) - 1) * statistics.stdev(xs) / len(xs) ** 0.5 if len(xs) > 1 else 0.0
            cells.append(f"{statistics.fmean(xs):.2f} ± {half:.2f}")
        typer.echo(f"| {graph} | {mixing[graph]} | " + " | ".join(cells) + " |")


def _seconds(name: str, methods: list[str]) -> None:
    groups: dict[str, list[float]] = defaultdict(list)
    with open(OUT / name) as fh:
        for row in csv.DictReader(fh):
            groups[row["method"]].append(float(row["seconds"]))
    typer.echo("\nmean seconds: " + ", ".join(f"{m} {statistics.fmean(groups[m]):.2f}" for m in methods))


@app.command(help="The tables in docs/longrange/README.md.")
def analyse() -> None:
    if (OUT / "clusters.csv").exists():
        typer.echo("## Community separation\n")
        _cluster_table("clusters.csv", list(CLUSTER_METHODS))
        _seconds("clusters.csv", list(CLUSTER_METHODS))
        typer.echo("\n## Silhouette\n")
        _cluster_table("clusters.csv", list(CLUSTER_METHODS), "silhouette")
    if (OUT / "strength.csv").exists():
        typer.echo("\n## Strength (cap sampling, 2D)\n")
        _cluster_table("strength.csv", list(STRENGTH))
        _seconds("strength.csv", list(STRENGTH))
    for name, title in (("general.csv", "General"), ("general_anvaka.csv", "General, anvaka corpus")):
        if (OUT / name).exists():
            sampling3d.OUT = OUT
            m = sampling3d._means(name)
            typer.echo(f"\n## {title}: regret against the best setting per graph\n")
            sampling3d.regret_table(m, list(GENERAL), list(sampling3d.METRICS))
            for metric in ("crossings", "stress", "q_knn", "community", "seconds"):
                sampling3d.per_graph(m, list(GENERAL), metric)


TIMING = {k: GENERAL[k] for k in ("all", "cap1", "cap1_lr4", "cap1_s64_w16", "cap1_s256_w64")}


@app.command(help="Layout time on the large graphs: settings interleaved, fastest of --repeats (timing.txt).")
def timing(repeats: Annotated[int, typer.Option(min=1)] = 3) -> None:
    import time

    from benson import graph_path

    from graph_draw import LayoutConfig, layout_graph, load_graphml

    warm = load_graphml(graph_path("ba_tree_1000"))
    layout_graph(warm, LayoutConfig(seed=0, long_range_samples=4))  # load the compiled kernels
    lines = ["graph " + " ".join(TIMING)]
    for name in ("bcsstk33", "bcsstk31", "finan512", "fe_ocean"):
        g = load_graphml(graph_path(f"real_world/{name}"))
        best = {k: math.inf for k in TIMING}
        for _ in range(repeats):
            for k, opts in TIMING.items():
                t0 = time.perf_counter()
                layout_graph(g, LayoutConfig(seed=0, **opts))
                best[k] = min(best[k], time.perf_counter() - t0)
        lines.append(name + " " + " ".join(f"{best[k]:.1f}" for k in TIMING))
        typer.echo(lines[-1])
    (OUT / "timing.txt").write_text("\n".join(lines) + "\n")


@app.command(help="LFR pictures with and without long-range struts (docs/longrange/lfr.png).")
def pictures() -> None:
    import clustering

    clustering.METHODS.update(CLUSTER_METHODS)
    cols = [("lfr_0.03", "mixing 0.03"), ("lfr_0.1", "mixing 0.15"), ("lfr_0.3", "mixing 0.44")]
    rows = [
        ("current defaults", "current"),
        ("cap sampling", "cap"),
        ("cap + long-range\n(256 x 64, push)", "cap_s256_w64"),
        ("cap + long-range,\n3D", "cap_s256_w64_3d"),
        ("Fruchterman-\nReingold", "fruchterman_reingold"),
    ]
    clustering._grid(
        [(label, [(g, method, cap) for g, cap in cols]) for label, method in rows],
        "LFR benchmark, 1,000 vertices, 34 communities: vertices only, coloured by community, seed 0",
        OUT / "lfr.png",
    )


if __name__ == "__main__":
    app()
