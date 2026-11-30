"""graph-draw on the benchmark of Kruiger et al., Graph Layouts by t-SNE (research program 4.7.1-4.7.2).

The article (Computer Graphics Forum 36(3), 2017) lays out 20 graphs (72-4,941
vertices) with tsNET, tsNET* and seven other layouts, and scores them on
normalised stress (its Table 2) and neighbourhood preservation (its Table 3).
This script runs graph-draw, Graphviz neato and sfdp, PivotMDS (the article's
own starting layouts) and a numpy port of tsNET and tsNET* on the same graphs,
scores them the same way, and adds crossings and the shape scores used
elsewhere here. The columns not run here (IDMAP, LSP, LinLog, GRIP) are quoted
from the article (docs/tsnet/published.csv).

  stress   normalised stress, mean over vertex pairs of ((s|y_i - y_j| - d_ij) / d_ij)^2 at
           the scale s that minimises it (reproduces the article's PMDS column exactly)
  nu       neighbourhood preservation: per vertex, the Jaccard index of the vertices within
           2 hops (itself included) and as many nearest vertices in the drawing (itself
           included), averaged (reproduces the article's PMDS column to +-0.002)

    uv run python samples/download_tsnet.py
    uv run python analysis/tsnet.py check                  # metrics against the article
    uv run python analysis/tsnet.py run                    # docs/tsnet/runs.csv
    uv run python analysis/tsnet.py analyse > docs/tsnet/tables.md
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
from functools import cache
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "samples" / "graphs" / "tsnet"
OUT = ROOT / "docs" / "tsnet"
CPUS = os.cpu_count() or 1

GRAPHS = [
    "dwt_72", "lesmis", "can_96", "rajat11", "jazz", "visbrazil", "grid17", "mesh3e1",
    "netscience", "dwt_419", "price_1000", "dwt_1005", "cage8", "bcsstk09", "block_2000",
    "sierpinski3d", "CA-GrQc", "EVA", "3elt", "us_powergrid",
]  # fmt: skip
PUBLISHED = ("tsNET", "tsNET*", "IDMAP", "LSP", "PMDS", "SFDP", "LinLog", "GRIP", "NEATO")

GRAPHDRAW: dict[str, dict[str, Any]] = {
    "graphdraw": {},
    "graphdraw_thesis": {"preset": "thesis"},
    "graphdraw_lr16": {"long_range_samples": 16, "long_range_weight": 4.0},
    "graphdraw_sgd30": {"stress_epochs": 30},
}
JS_ALGOS = ("neato", "sfdp")
# Deterministic: run once.
FIXED = ("pivotmds", "tsnet_star")
PY_ALGOS = (*GRAPHDRAW, "pivotmds", "tsnet", "tsnet_star")
ALGOS = (*GRAPHDRAW, *JS_ALGOS, "pivotmds", "tsnet", "tsnet_star")
# metric -> higher is better
METRICS = {"stress": False, "nu": True, "crossings": False, "q_knn": True, "edge_cv": False}

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


# ---------------------------------------------------------------- corpus


@cache
def load_edges(name: str) -> tuple[int, np.ndarray]:
    import networkx as nx

    g = nx.read_graphml(CORPUS / f"{name}.graphml")
    index = {v: i for i, v in enumerate(g.nodes)}
    return len(index), np.array([[index[u], index[v]] for u, v in g.edges()], dtype=np.int64)


def distances(n: int, edges: np.ndarray) -> np.ndarray:
    import scipy.sparse as sp
    from scipy.sparse.csgraph import shortest_path

    a = sp.coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(n, n)).tocsr()
    return shortest_path(a, directed=False, unweighted=True)


# ---------------------------------------------------------------- the article's metrics


def normalised_stress(pos: np.ndarray, d: np.ndarray) -> float:
    """Mean over pairs of ((s e - d) / d)^2, at the optimal uniform scale s."""
    from scipy.spatial.distance import pdist

    iu = np.triu_indices(len(pos), 1)
    ratio = pdist(pos) / d[iu]
    denom = float((ratio**2).sum())
    s = float(ratio.sum()) / denom if denom > 0 else 1.0
    return float(((s * ratio - 1.0) ** 2).mean())


def neighbourhood_preservation(pos: np.ndarray, d: np.ndarray, radius: int = 2) -> float:
    """Mean Jaccard index of each vertex's radius-hop ball and as many nearest drawn vertices
    (both including the vertex itself, as the article's values imply)."""
    from scipy.spatial import KDTree

    tree = KDTree(pos)
    n = len(pos)
    total = 0.0
    for i in range(n):
        ball = np.flatnonzero(d[i] <= radius)
        _, near = tree.query(pos[i], k=len(ball))
        shared = np.intersect1d(ball, np.atleast_1d(near), assume_unique=True).size
        total += shared / (2 * len(ball) - shared)
    return total / n


# ---------------------------------------------------------------- tsNET (numpy port)


def _sigmas(x2: np.ndarray, perplexity: float, iters: int = 50) -> np.ndarray:
    """Per-vertex Gaussian widths for the target perplexity (thesne.find_sigma's bisection)."""
    n = len(x2)
    target = math.log(perplexity)
    sigma = np.ones(n, dtype=x2.dtype)
    lo = np.full(n, math.sqrt(1e-16), dtype=x2.dtype)
    hi = np.full(n, np.inf, dtype=x2.dtype)
    for _ in range(iters):
        p = _conditional(x2, sigma)
        p = np.maximum(p, 1e-16)
        entropy = -(p * np.log(p)).sum(axis=1)
        lo = np.where(entropy < target, sigma, lo)
        hi = np.where(entropy > target, sigma, hi)
        sigma = np.where(np.isinf(hi), sigma * 2, (lo + hi) / 2)
    return sigma


def _conditional(x2: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    e = np.exp(-x2 / (2 * sigma**2)[:, None])
    np.fill_diagonal(e, 0)
    return e / e.sum(axis=1, keepdims=True)


def tsnet(
    d: np.ndarray,
    init: np.ndarray | None = None,
    star: bool = False,
    perplexity: float = 80.0,
    learning_rate: float = 50.0,
    seed: int = 1,
    max_epochs: int = 5000,
    tolerance: float = 1e-7,
    window: int = 40,
    r_eps: float = 0.05,
) -> tuple[np.ndarray, int, float]:
    """tsNET (or tsNET* with ``star`` and a PivotMDS ``init``), as tsnet.py in the authors'
    repository: two phases of momentum gradient descent on KL + compression + log repulsion,
    switching at convergence or halfway, float32. Returns positions, epochs used and the perplexity.

    The perplexity starts at the article's average (80) and is raised 1.5x while any vertex's
    probabilities underflow (a vertex with more neighbours at distance 1 than the perplexity
    cannot reach it), where the original raises "perplexity is probably too low" and the
    authors chose a higher value by hand."""
    f = np.float32
    n = len(d)
    x = (d / d.max()).astype(f)
    x2 = x * x
    while True:
        with np.errstate(invalid="ignore", divide="ignore"):
            p = _conditional(x2, _sigmas(x2, perplexity))
        if np.isfinite(p).all() or perplexity > n:
            break
        perplexity *= 1.5
    p = ((p + p.T) / (2 * n)).astype(f)
    rng = np.random.RandomState(seed)
    y = (init if init is not None else rng.normal(0, 1e-4, size=(n, 2))).astype(f)
    v = np.zeros_like(y)
    lam = [(1.0, 0.1 if star else 1.2, 0.0), (1.0, 0.01, 0.6)]
    switch = max_epochs // 2
    steps: list[float] = []
    phase = 0
    epoch = 0
    for epoch in range(max_epochs):
        if epoch == switch:
            phase = 1
        l_kl, l_c, l_r = lam[phase]
        l_sum = l_kl + l_c + l_r
        norms = (y * y).sum(axis=1)
        sq = np.maximum(norms[:, None] + norms[None, :] - 2 * (y @ y.T), f(0))
        w = 1.0 / (1.0 + sq)
        np.fill_diagonal(w, 0)
        q = w / w.sum()
        # KL: 4 sum_j (p_ij - q_ij) w_ij (y_i - y_j)
        coef = 4 * (p - q) * w * (l_kl / l_sum)
        if l_r > 0:
            e = np.sqrt(np.maximum(sq, f(1e-16)))
            rep = 1.0 / (e * (e + r_eps))
            np.fill_diagonal(rep, 0)
            coef = coef - rep * (l_r / l_sum / n**2)
        grad = (coef.sum(axis=1)[:, None] * y - coef @ y) + y * (l_c / l_sum / n)
        v = 0.5 * v - learning_rate * grad
        y = y + v
        span = float((y.max(axis=0) - y.min(axis=0)).max())
        steps.append(float(np.linalg.norm(v, axis=1).sum()) / (n * learning_rate * max(span, 1e-30)))
        if not np.isfinite(y).all():
            raise FloatingPointError("tsNET diverged")
        if epoch > window and max(steps[epoch - window : epoch]) < tolerance:
            if phase == 0:
                switch = epoch + 1
            elif epoch > switch + window:
                break
    return y.astype(np.float64), epoch + 1, perplexity


# ---------------------------------------------------------------- layouts


def _python_layout(job: dict[str, Any]) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    n, edges = load_edges(job["graph"])
    algo = job["algo"]
    extra: dict[str, Any] = {}
    t0 = time.perf_counter()
    try:
        if algo in GRAPHDRAW:
            options = dict(GRAPHDRAW[algo])
            cfg = layout_preset(options.pop("preset", "default"), seed=job["seed"], **options)
            pos = layout_connected(n, edges, cfg, np.random.default_rng(job["seed"]))
        elif algo == "pivotmds":
            pos = np.load(CORPUS / "pivotmds" / f"{job['graph']}.npy")
        else:
            init = np.load(CORPUS / "pivotmds" / f"{job['graph']}.npy") if algo == "tsnet_star" else None
            pos, epochs, perplexity = tsnet(
                distances(n, edges), init, star=init is not None, seed=job["seed"] + 1
            )
            extra |= {"epochs": epochs, "perplexity": round(perplexity, 1)}
    except Exception as exc:  # record and carry on
        return {"id": job["id"], "error": f"{type(exc).__name__}: {exc}"}
    return {"id": job["id"], "pos": pos.tolist(), "seconds": time.perf_counter() - t0, **extra}


def _warm_up() -> None:
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0]])
    layout_connected(6, edges, layout_preset("default", seed=0), np.random.default_rng(0))


def layouts(jobs: list[dict[str, Any]], workers: int) -> dict[str, dict[str, Any]]:
    from smallgraphs import run_js

    # Share the cores between worker processes (tsNET's matrix products are threaded).
    threads = max(1, CPUS // workers)
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = str(threads)
    js =[{**j, "n": load_edges(j["graph"])[0], "edges": load_edges(j["graph"])[1].tolist()}
          for j in jobs if j["algo"] in JS_ALGOS]  # fmt: skip
    py = [j for j in jobs if j["algo"] in PY_ALGOS]
    # Biggest first, so the slow tsNET runs on the largest graphs start early.
    py.sort(key=lambda j: (-load_edges(j["graph"])[0], j["algo"] not in ("tsnet", "tsnet_star")))
    results = run_js(js, max(1, workers // 3))
    with ProcessPoolExecutor(min(workers, len(py) or 1), mp_context=get_context("spawn"),
                             initializer=_warm_up) as pool:  # fmt: skip
        results += list(pool.map(_python_layout, py, chunksize=1))
    return {r["id"]: r for r in results}


# ---------------------------------------------------------------- metrics


def measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    from graph_draw.metrics import count_crossings, shape_quality

    job, result = item
    n, edges = load_edges(job["graph"])
    row: dict[str, Any] = {"graph": job["graph"], "vertices": n, "edges": len(edges),
                           "algo": job["algo"], "seed": job["seed"]}  # fmt: skip
    if "error" in result or any(p is None for p in result["pos"]):
        row["error"] = result.get("error", "missing positions")
        return row
    pos = np.array(result["pos"], dtype=float)
    d = distances(n, edges)
    row["seconds"] = round(result["seconds"], 4)
    if "epochs" in result:
        row["epochs"] = result["epochs"]
        row["perplexity"] = result["perplexity"]
    row["stress"] = round(normalised_stress(pos, d), 5)
    row["nu"] = round(neighbourhood_preservation(pos, d), 5)
    row["crossings"] = count_crossings(pos, edges)
    row["q_knn"] = round(shape_quality(pos, edges, "knn"), 5)
    lengths = np.linalg.norm(pos[edges[:, 0]] - pos[edges[:, 1]], axis=1)
    row["edge_cv"] = round(float(lengths.std() / lengths.mean()), 5)
    return row


def published() -> dict[tuple[str, str, str], float]:
    """(graph, metric, layout) -> the article's value."""
    out = {}
    with open(OUT / "published.csv") as fh:
        for r in csv.DictReader(fh):
            for algo in PUBLISHED:
                out[(r["graph"], r["metric"], algo)] = float(r[algo])
    return out


@app.command(help="The two metrics on the article's PivotMDS layouts, against its PMDS column.")
def check() -> None:
    pub = published()
    worst = {"stress": 0.0, "nu": 0.0}
    for name in GRAPHS:
        n, edges = load_edges(name)
        d = distances(n, edges)
        pos = np.load(CORPUS / "pivotmds" / f"{name}.npy")
        s, nu = normalised_stress(pos, d), neighbourhood_preservation(pos, d)
        ps, pn = pub[(name, "stress", "PMDS")], pub[(name, "nu", "PMDS")]
        worst["stress"] = max(worst["stress"], abs(round(s, 3) - ps))
        worst["nu"] = max(worst["nu"], abs(round(nu, 3) - pn))
        typer.echo(f"{name:14} stress {s:.3f} (article {ps:.3f})   nu {nu:.3f} (article {pn:.3f})")
    typer.echo(f"largest difference: stress {worst['stress']:.3f}, nu {worst['nu']:.3f}")


@app.command(help="Every layout on every graph (docs/tsnet/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(20, CPUS),
    algos: Annotated[str, typer.Option(help="comma-separated layouts (default: all)")] = "",
    graphs: Annotated[str, typer.Option(help="comma-separated graphs (default: all)")] = "",
    tsnet_seeds: Annotated[int, typer.Option(help="seeds for tsNET (slow)")] = 3,
    out: Annotated[str, typer.Option(help="CSV name in docs/tsnet/")] = "runs.csv",
    merge: Annotated[bool, typer.Option(help="replace only these layouts' rows in an existing CSV")] = False,
) -> None:
    chosen = algos.split(",") if algos else list(ALGOS)
    names = graphs.split(",") if graphs else GRAPHS
    unknown = (set(chosen) - set(ALGOS)) | (set(names) - set(GRAPHS))
    if unknown:
        raise typer.BadParameter(f"unknown: {', '.join(sorted(unknown))}")
    work: list[dict[str, Any]] = []
    for name in names:
        for algo in chosen:
            k = 1 if algo in FIXED else tsnet_seeds if algo == "tsnet" else seeds
            for seed in range(k):
                work.append({"id": f"{name}|{algo}|{seed}", "graph": name, "algo": algo, "seed": seed})
    typer.echo(f"{len(names)} graphs, {len(chosen)} layouts: {len(work)} runs")
    t0 = time.perf_counter()
    results = layouts(work, jobs)
    typer.echo(f"layouts done in {time.perf_counter() - t0:.0f} s")
    with ProcessPoolExecutor(min(jobs, 12), mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(measure, [(j, results[j["id"]]) for j in work], chunksize=1))
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / out
    if merge and path.exists():
        redone = {(r["graph"], r["algo"]) for r in rows}
        with open(path) as fh:
            kept = [r for r in csv.DictReader(fh) if (r["graph"], r["algo"]) not in redone]
        rows = kept + rows
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {path} ({len(rows)} runs, {len(errors)} errors) in {time.perf_counter() - t0:.0f} s")


# ---------------------------------------------------------------- analysis


def load_runs(files: list[str]) -> dict[tuple[str, str], dict[str, float]]:
    """(graph, algo) -> mean of each metric over seeds."""
    acc: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for name in files:
        with open(OUT / name) as fh:
            for r in csv.DictReader(fh):
                if r.get("error"):
                    continue
                for m in (*METRICS, "seconds"):
                    if r.get(m) not in (None, ""):
                        acc[(r["graph"], r["algo"])][m].append(float(r[m]))
    return {k: {m: statistics.fmean(v) for m, v in ms.items()} for k, ms in acc.items()}


# The tsNET port's runs, at two starting perplexities: the repository default (40) and the
# article's average (80, raised 1.5x while probabilities underflow).
TSNET_RUNS = {"40": "runs_tsnet_p40.csv", "80": "runs_tsnet_p80.csv"}


def calibrated_tsnet(
    pub: dict[tuple[str, str, str], float],
) -> tuple[dict[tuple[str, str], dict[str, float]], dict[tuple[str, str], str]]:
    """Per graph, the tsNET (tsNET*) port run set whose stress and nu come closest to the
    article's tsNET (tsNET*) values (relative difference, summed): the article tuned perplexity
    per graph and did not publish it. Never chosen on crossings."""
    sets = {k: load_runs([f]) for k, f in TSNET_RUNS.items() if (OUT / f).exists()}
    out: dict[tuple[str, str], dict[str, float]] = {}
    chosen: dict[tuple[str, str], str] = {}
    for g in GRAPHS:
        for algo, ref in (("tsnet", "tsNET"), ("tsnet_star", "tsNET*")):
            best, gap = "", math.inf
            for k, runs in sets.items():
                r = runs.get((g, algo))
                if r is None:
                    continue
                miss = sum(abs(r[m] - pub[(g, m, ref)]) / pub[(g, m, ref)] for m in ("stress", "nu"))
                if miss < gap:
                    best, gap = k, miss
            if best:
                out[(g, algo)] = sets[best][(g, algo)]
                chosen[(g, algo)] = best
    return out, chosen


LABELS = {
    "graphdraw": "graph-draw", "graphdraw_thesis": "graph-draw (thesis)",
    "graphdraw_lr16": "graph-draw + long-range", "graphdraw_sgd30": "graph-draw + stress pass",
    "neato": "neato", "sfdp": "sfdp", "pivotmds": "PivotMDS", "tsnet": "tsNET (port)",
    "tsnet_star": "tsNET* (port)",
}  # fmt: skip


def _table(rows: list[list[str]], header: list[str], right: int = 1) -> str:
    lines = ["| " + " | ".join(header) + " |",
             "|" + "|".join(["---"] * right + ["---:"] * (len(header) - right)) + "|"]  # fmt: skip
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


@app.command(help="Markdown tables for docs/tsnet/README.md.")
def analyse(
    files: Annotated[str, typer.Option(help="comma-separated CSVs in docs/tsnet/")] = "runs.csv",
) -> None:
    pub = published()
    runs = load_runs(files.split(","))
    tsnet_runs, chosen = calibrated_tsnet(pub)
    runs |= tsnet_runs
    ours = [a for a in ALGOS if any((g, a) in runs for g in GRAPHS)]
    quoted = [a for a in PUBLISHED if a not in ("PMDS",)]

    # Per-graph tables in the article's layout: ours, then the article's columns.
    for metric, title in (("stress", "Normalised stress (lower is better)"),
                          ("nu", "Neighbourhood preservation \u03bd, r = 2 (higher is better)")):  # fmt: skip
        header = ["Graph", *[LABELS[a] for a in ours], *[f"{a}†" for a in quoted]]
        body = []
        cols: dict[str, list[float]] = defaultdict(list)
        for g in GRAPHS:
            vals: list[tuple[str, float | None]] = [
                (a, runs[(g, a)][metric] if (g, a) in runs else None) for a in ours
            ]
            vals += [(f"{a}†", pub[(g, metric, a)]) for a in quoted]
            best = (max if METRICS[metric] else min)(v for _, v in vals if v is not None)
            cells = []
            for key, v in vals:
                if v is None:
                    cells.append("—")
                    continue
                cols[key].append(v)
                cell = f"{v:.3f}"
                cells.append(f"**{cell}**" if abs(v - best) < 5e-4 else cell)
            body.append([g, *cells])
        body.append(["**mean**", *[f"{statistics.fmean(cols[k]):.3f}" for k in
                                   [*ours, *[f"{a}†" for a in quoted]]]])  # fmt: skip
        print(f"### {title}\n")
        print(_table(body, header))
        print("\n† quoted from the article (Tables 2 and 3).\n")

    # Rank-based summary over everything comparable: mean rank per metric among all columns.
    print("### Mean rank over the 20 graphs (1 = best)\n")
    header = ["Layout", "Stress", "\u03bd", "Crossings", "kNN quality", "Median seconds"]
    keys = [*ours, *quoted]
    ranks: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for metric in METRICS:
        for g in GRAPHS:
            scores = {a: runs[(g, a)][metric] for a in ours if (g, a) in runs and metric in runs[(g, a)]}
            if metric in ("stress", "nu"):
                scores |= {a: pub[(g, metric, a)] for a in quoted}
            order = sorted(scores, key=lambda a: -scores[a] if METRICS[metric] else scores[a])
            for r, a in enumerate(order, 1):
                ranks[a][metric].append(r)
    body = []
    for a in keys:
        cells = [LABELS.get(a, f"{a}†")]
        for metric in ("stress", "nu", "crossings", "q_knn"):
            rs = ranks[a].get(metric)
            cells.append(f"{statistics.fmean(rs):.1f}" if rs else "—")
        secs = [runs[(g, a)]["seconds"] for g in GRAPHS if (g, a) in runs and "seconds" in runs[(g, a)]]
        cells.append(f"{statistics.median(secs):.2f}" if secs and a != "pivotmds" else "—")
        body.append(cells)
    body.sort(key=lambda c: float(c[2]) if c[2] != "—" else 99)
    print(_table(body, header))
    print(
        "\nStress and \u03bd rank among all columns (ours and the article's); crossings and kNN quality"
        " among the layouts run here.\n"
    )

    # Crossings per graph for the layouts run here.
    print("### Crossings\n")
    header = ["Graph", *[LABELS[a] for a in ours]]
    body = []
    for g in GRAPHS:
        counts = [runs[(g, a)]["crossings"] if (g, a) in runs else None for a in ours]
        fewest = min(v for v in counts if v is not None)
        body.append([g, *["—" if v is None else f"**{v:,.0f}**" if v == fewest else f"{v:,.0f}"
                          for v in counts]])  # fmt: skip
    print(_table(body, header))

    print("\n### tsNET port: starting perplexity used per graph\n")
    print("Chosen by closeness to the article's stress and \u03bd (not by crossings).\n")
    body = [[g, chosen.get((g, "tsnet"), "—"), chosen.get((g, "tsnet_star"), "—")] for g in GRAPHS]
    print(_table(body, ["Graph", "tsNET", "tsNET*"]))


if __name__ == "__main__":
    app()
