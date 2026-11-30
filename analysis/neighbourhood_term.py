"""A neighbourhood term in the finest level's objective (research program 4.8).

Runs graph-draw with long-range struts, with and without the neighbourhood term
(`neighbourhood_mode`, src/graph_draw/algorithm/neighbourhood.py), on the tsNET
benchmark (docs/tsnet/), and scores it with that study's metrics. Also runs a
hybrid: tsNET's own objective as a finest-level pass started from graph-draw's
layout, as tsNET* starts from PivotMDS (the numpy port in analysis/tsnet.py,
with tsNET*'s schedule and the perplexity calibrated per graph for tsNET*).

Variant names: "lr16/off", "lr16/<mode>:<weight>:<power>" and "lr16/tsnet".

    uv run python samples/download_tsnet.py
    uv run python analysis/neighbourhood_term.py run                       # the term
    uv run python analysis/neighbourhood_term.py run --variants lr16/tsnet --seeds 1 --out hybrid.csv
    uv run python analysis/neighbourhood_term.py analyse > docs/neighbourhood-term/tables.md
"""

from __future__ import annotations

import csv
import math
import os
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
from tsnet import (
    CORPUS,
    CPUS,
    GRAPHDRAW,
    GRAPHS,
    METRICS,
    ROOT,
    calibrated_tsnet,
    distances,
    load_edges,
    measure,
    published,
    tsnet,
)

OUT = ROOT / "docs" / "neighbourhood-term"
TERMS = ("kernel:0.3:0", "kernel:1:0", "kernel:4:1", "kernel:8:1", "shared:4:1")
VARIANTS = ["lr16/off", *(f"lr16/{t}" for t in TERMS)]

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def perplexities() -> dict[str, float]:
    """tsNET*'s calibrated starting perplexity per graph (80 where none was chosen)."""
    _, chosen = calibrated_tsnet(published())
    return {g: float(chosen.get((g, "tsnet_star"), "80")) for g in GRAPHS}


def layout(job: dict[str, Any]) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    n, edges = load_edges(job["graph"])
    term = job["algo"].split("/")[1]
    options = dict(GRAPHDRAW["graphdraw_lr16"])
    if term not in ("off", "tsnet"):
        mode, weight, power = term.split(":")
        options |= {"neighbourhood_mode": mode, "neighbourhood_weight": float(weight),
                    "neighbourhood_power": float(power)}  # fmt: skip
    cfg = layout_preset("default", seed=job["seed"], **options)
    t0 = time.perf_counter()
    extra: dict[str, Any] = {}
    try:
        pos = layout_connected(n, edges, cfg, np.random.default_rng(job["seed"]))
        if term == "tsnet":
            # Scaled to the spread of the article's PivotMDS start, which tsNET*'s schedule expects.
            pivot = np.load(CORPUS / "pivotmds" / f"{job['graph']}.npy")
            pos = (pos - pos.mean(axis=0)) * (np.sqrt((pivot.var(axis=0)).sum() / pos.var(axis=0).sum()))
            pos, epochs, perplexity = tsnet(distances(n, edges), pos, star=True,
                                            perplexity=job["perplexity"], seed=job["seed"] + 1)  # fmt: skip
            extra = {"epochs": epochs, "perplexity": round(perplexity, 1)}
    except Exception as exc:  # record and carry on
        return {"id": job["id"], "error": f"{type(exc).__name__}: {exc}"}
    return {"id": job["id"], "pos": pos.tolist(), "seconds": time.perf_counter() - t0, **extra}


def _warm_up() -> None:
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0]])
    layout_connected(6, edges, layout_preset("default", seed=0), np.random.default_rng(0))


@app.command(help="Every variant on every graph (docs/neighbourhood-term/<out>).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(20, CPUS),
    variants: Annotated[str, typer.Option(help="comma-separated variants (default: the term's)")] = "",
    graphs: Annotated[str, typer.Option(help="comma-separated graphs (default: all)")] = "",
    out: Annotated[str, typer.Option(help="CSV name in docs/neighbourhood-term/")] = "runs.csv",
) -> None:
    chosen = variants.split(",") if variants else VARIANTS
    names = graphs.split(",") if graphs else GRAPHS
    plex = perplexities() if any(v.endswith("/tsnet") for v in chosen) else {}
    work = [{"id": f"{g}|{v}|{s}", "graph": g, "algo": v, "seed": s, "perplexity": plex.get(g, 80.0)}
            for g in names for v in chosen for s in range(seeds)]  # fmt: skip
    work.sort(key=lambda j: -load_edges(j["graph"])[0])
    typer.echo(f"{len(names)} graphs, {len(chosen)} variants: {len(work)} runs")
    threads = max(1, CPUS // jobs)
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = str(threads)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn"), initializer=_warm_up) as pool:
        results = {r["id"]: r for r in pool.map(layout, work, chunksize=1)}
    with ProcessPoolExecutor(min(jobs, 12), mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(measure, [(j, results[j["id"]]) for j in work], chunksize=1))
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


def load(names: list[str]) -> dict[tuple[str, str], dict[str, float]]:
    acc: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for name in names:
        if not (OUT / name).exists():
            continue
        with open(OUT / name) as fh:
            for r in csv.DictReader(fh):
                if r.get("error"):
                    continue
                for m in (*METRICS, "seconds"):
                    if r.get(m) not in (None, ""):
                        acc[(r["graph"], r["algo"])][m].append(float(r[m]))
    return {k: {m: statistics.fmean(v) for m, v in ms.items()} for k, ms in acc.items()}


@app.command(help="Markdown tables: each variant against lr16/off, with tsNET* (article) for reference.")
def analyse(
    names: Annotated[str, typer.Option(help="comma-separated CSVs")] = "runs.csv,hybrid.csv",
) -> None:
    data = load(names.split(","))
    pub = published()
    variants = list(dict.fromkeys(a for _, a in data))
    nu = "\u03bd"
    print("## Each variant against graph-draw with long-range struts\n")
    print("Means over the graphs each variant ran on; better/worse counts graphs, with the sign-test p.")
    print("Crossings as the geometric mean of the ratio to lr16/off. tsNET*\u2020 is the article's.\n")
    header = ["Variant", "Graphs", "Stress", nu, "Crossings \u00d7", "kNN", f"{nu} better/worse (p)",
              "Crossings better/worse (p)", "Seconds"]  # fmt: skip
    print("| " + " | ".join(header) + " |")
    print("|---" + "|---:" * (len(header) - 1) + "|")
    for v in variants:
        base = "lr16/off"
        common = [g for g in GRAPHS if (g, v) in data and (g, base) in data]
        mean = {m: statistics.fmean(data[(g, v)][m] for g in common)
                for m in ("stress", "nu", "q_knn", "seconds")}  # fmt: skip
        ratio = math.exp(statistics.fmean(
            math.log((data[(g, v)]["crossings"] + 1) / (data[(g, base)]["crossings"] + 1)) for g in common
        ))  # fmt: skip
        cells = [v, str(len(common)), f"{mean['stress']:.3f}", f"{mean['nu']:.3f}", f"{ratio:.2f}",
                 f"{mean['q_knn']:.3f}"]  # fmt: skip
        for m, higher in (("nu", True), ("crossings", False)):
            diff = [data[(g, v)][m] - data[(g, base)][m] for g in common]
            w = sum(1 for x in diff if (x > 0) == higher and x != 0)
            lo = sum(1 for x in diff if (x < 0) == higher and x != 0)
            cells.append(f"{w}/{lo} ({sign_test(w, lo):.2g})" if v != base else "\u2014")
        cells.append(f"{mean['seconds']:.1f}")
        print("| " + " | ".join(cells) + " |")
        if v == base:
            have = [g for g in common if (g, "nu", "tsNET*") in pub]
            star = statistics.fmean(pub[(g, "stress", "tsNET*")] for g in have)
            stars = statistics.fmean(pub[(g, "nu", "tsNET*")] for g in have)
            dash = " | \u2014" * 5
            print(f"| tsNET*\u2020 | {len(have)} | {star:.3f} | {stars:.3f}{dash} |")
    for m in ("nu", "crossings"):
        print(f"\n## {nu if m == 'nu' else 'Crossings'} per graph\n")
        cols = variants + (["tsNET*\u2020"] if m == "nu" else [])
        print("| Graph | " + " | ".join(cols) + " |")
        print("|---" + "|---:" * len(cols) + "|")
        fmt = (lambda x: f"{x:,.0f}") if m == "crossings" else (lambda x: f"{x:.3f}")
        for g in GRAPHS:
            vals = [data.get((g, c), {}).get(m) for c in variants]
            if m == "nu":
                vals.append(pub.get((g, "nu", "tsNET*")))
            print(f"| {g} | " + " | ".join("\u2014" if x is None else fmt(x) for x in vals) + " |")


if __name__ == "__main__":
    app()
