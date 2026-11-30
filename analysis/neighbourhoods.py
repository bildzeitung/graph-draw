"""Neighbourhood-preserving coarsening (research program 4.7.4).

Walshaw's matching pairs each vertex with its lightest unmatched neighbour. The
`matching` option instead prefers the neighbour sharing the most of its
neighbourhood ("shared": most common neighbours, the entry of A squared;
"jaccard": largest overlap of closed neighbourhoods), so coarse vertices stand
for parts of dense groups. This script runs each matching, at graph-draw's
defaults and with long-range struts, on the tsNET benchmark (docs/tsnet/), and
scores it with the tsNET study's metrics. It also measures the hierarchy
itself: the fraction of each level's matched pairs whose two vertices share a
neighbour ("in-group pairs").

    uv run python samples/download_tsnet.py
    uv run python analysis/neighbourhoods.py run          # docs/neighbourhoods/runs.csv
    uv run python analysis/neighbourhoods.py analyse > docs/neighbourhoods/tables.md
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dimensions import sign_test
from tsnet import CPUS, GRAPHDRAW, GRAPHS, METRICS, ROOT, load_edges, measure

OUT = ROOT / "docs" / "neighbourhoods"
BASES = ("graphdraw", "graphdraw_lr16")
MATCHINGS = ("lightest", "shared", "jaccard", "lightest_shared", "lightest_jaccard")
VARIANTS = [f"{b}/{m}" for b in BASES for m in MATCHINGS]

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def in_group(levels: list[Any]) -> float:
    """Fraction of collapsed pairs (over all levels) whose vertices have a common neighbour."""
    together = pairs = 0
    for level in levels[:-1]:
        if level.coarse_of is None:
            continue
        adj: list[set[int]] = [set() for _ in range(level.n)]
        for i, j in level.edges.tolist():
            adj[i].add(j)
            adj[j].add(i)
        members: dict[int, list[int]] = defaultdict(list)
        for v, c in enumerate(level.coarse_of.tolist()):
            members[c].append(v)
        for group in members.values():
            if len(group) == 2:
                pairs += 1
                together += bool(adj[group[0]] & adj[group[1]])
    return together / pairs if pairs else 1.0


def layout(job: dict[str, Any]) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected
    from graph_draw.algorithm.coarsening import build_hierarchy

    n, edges = load_edges(job["graph"])
    base, matching = job["algo"].split("/")
    options = dict(GRAPHDRAW[base])
    cfg = layout_preset(options.pop("preset", "default"), seed=job["seed"], matching=matching, **options)
    t0 = time.perf_counter()
    try:
        pos = layout_connected(n, edges, cfg, np.random.default_rng(job["seed"]))
    except Exception as exc:  # record and carry on
        return {"id": job["id"], "error": f"{type(exc).__name__}: {exc}"}
    seconds = time.perf_counter() - t0
    levels = build_hierarchy(n, edges, cfg.coarsest_size, np.random.default_rng(job["seed"]),
                             prune=cfg.coarsening == "pruned", matching=matching)  # fmt: skip
    return {"id": job["id"], "pos": pos.tolist(), "seconds": seconds,
            "levels": len(levels), "in_group": in_group(levels)}  # fmt: skip


def _warm_up() -> None:
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0]])
    layout_connected(6, edges, layout_preset("default", seed=0), np.random.default_rng(0))


def _measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    row = measure(item)
    for key in ("levels", "in_group"):
        if key in item[1]:
            row[key] = round(item[1][key], 4)
    return row


@app.command(help="Every matching on every graph (docs/neighbourhoods/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(20, CPUS),
    variants: Annotated[str, typer.Option(help="comma-separated variants (default: all)")] = "",
    graphs: Annotated[str, typer.Option(help="comma-separated graphs (default: all)")] = "",
    out: Annotated[str, typer.Option(help="CSV name in docs/neighbourhoods/")] = "runs.csv",
) -> None:
    chosen = variants.split(",") if variants else VARIANTS
    names = graphs.split(",") if graphs else GRAPHS
    work = [{"id": f"{g}|{v}|{s}", "graph": g, "algo": v, "seed": s}
            for g in names for v in chosen for s in range(seeds)]  # fmt: skip
    work.sort(key=lambda j: -load_edges(j["graph"])[0])
    typer.echo(f"{len(names)} graphs, {len(chosen)} variants: {len(work)} runs")
    t0 = time.perf_counter()
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn"), initializer=_warm_up) as pool:
        results = {r["id"]: r for r in pool.map(layout, work, chunksize=1)}
        rows = list(pool.map(_measure, [(j, results[j["id"]]) for j in work], chunksize=1))
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    elapsed = time.perf_counter() - t0
    typer.echo(f"wrote {OUT / out} ({len(rows)} runs, {len(errors)} errors) in {elapsed:.0f} s")


def load(name: str) -> dict[tuple[str, str], dict[str, float]]:
    acc: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    with open(OUT / name) as fh:
        for r in csv.DictReader(fh):
            if r.get("error"):
                continue
            for m in (*METRICS, "seconds", "levels", "in_group"):
                if r.get(m) not in (None, ""):
                    acc[(r["graph"], r["algo"])][m].append(float(r[m]))
    return {k: {m: statistics.fmean(v) for m, v in ms.items()} for k, ms in acc.items()}


@app.command(help="Markdown tables: each matching against Walshaw's (lightest) with the same setting.")
def analyse(name: Annotated[str, typer.Option(help="CSV in docs/neighbourhoods/")] = "runs.csv") -> None:
    data = load(name)
    variants = list(dict.fromkeys(a for _, a in data))
    graphs = [g for g in GRAPHS if any((g, v) in data for v in variants)]
    nu = "\u03bd"
    print("## Each matching against lightest-neighbour matching\n")
    print("Means over graphs; better/worse counts graphs, with the sign-test p.")
    print("Crossings as the geometric mean of the ratio to lightest.\n")
    header = ["Variant", "Stress", nu, "Crossings \u00d7", "kNN", f"{nu} better/worse (p)",
              "Crossings better/worse (p)", "In-group pairs", "Levels", "Seconds"]  # fmt: skip
    print("| " + " | ".join(header) + " |")
    print("|---" + "|---:" * (len(header) - 1) + "|")
    for v in variants:
        base = v.split("/")[0] + "/lightest"
        common = [g for g in graphs if (g, v) in data and (g, base) in data]
        mean = {m: statistics.fmean(data[(g, v)][m] for g in common)
                for m in ("stress", "nu", "q_knn", "in_group", "levels", "seconds")}  # fmt: skip
        ratio = math.exp(statistics.fmean(
            math.log((data[(g, v)]["crossings"] + 1) / (data[(g, base)]["crossings"] + 1)) for g in common
        ))  # fmt: skip
        cells = [v, f"{mean['stress']:.3f}", f"{mean['nu']:.3f}", f"{ratio:.2f}", f"{mean['q_knn']:.3f}"]
        for m, higher in (("nu", True), ("crossings", False)):
            diff = [data[(g, v)][m] - data[(g, base)][m] for g in common]
            w = sum(1 for x in diff if (x > 0) == higher and x != 0)
            lo = sum(1 for x in diff if (x < 0) == higher and x != 0)
            cells.append(f"{w}/{lo} ({sign_test(w, lo):.2g})" if v != base else "\u2014")
        cells += [f"{mean['in_group']:.2f}", f"{mean['levels']:.1f}", f"{mean['seconds']:.2f}"]
        print("| " + " | ".join(cells) + " |")
    for m in ("nu", "crossings", "in_group"):
        title = {"nu": nu, "crossings": "Crossings", "in_group": "In-group pairs"}[m]
        print(f"\n## {title} per graph\n")
        cols = [c.replace("graphdraw_", "").replace("graphdraw", "default") for c in variants]
        print("| Graph | " + " | ".join(cols) + " |")
        print("|---" + "|---:" * len(variants) + "|")
        fmt = (lambda x: f"{x:,.0f}") if m == "crossings" else (lambda x: f"{x:.3f}")
        for g in graphs:
            vals = [data.get((g, c), {}).get(m) for c in variants]
            print(f"| {g} | " + " | ".join("\u2014" if x is None else fmt(x) for x in vals) + " |")


if __name__ == "__main__":
    app()
