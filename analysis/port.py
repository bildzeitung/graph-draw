"""The Rust port against the Python reference (research program 5.1).

The port (rust/) uses its own random number generator, so it can't reproduce the
Python layouts draw for draw. It is checked on scores instead: both are run with
the same settings and seeds on two corpora, and their per-graph means are compared.

* diagrams: the small-graph corpus with boxes (analysis/sized.py: 225 Rome graphs,
  40 trees, 20 classic graphs), with the `diagram` and `mindmap` presets as the
  sized study runs them (gaps of 0.5 in), and the default preset without boxes.
  Scored on crossings, stress, Q_knn, area, edges through boxes and gap_cv.
* tsnet: the 20 graphs of the tsNET benchmark (72-7,000 vertices), with the
  default and thesis presets. Scored on stress, neighbourhood preservation,
  crossings, Q_knn and edge-length spread.

Variants are "<impl>/<setting>": impl "py" or "rs"; setting "diagram", "mindmap"
(both with boxes), "default" or "thesis".

The port's Python module must be installed into the project environment first:

    uvx maturin build --release -m rust/Cargo.toml -o rust/target/wheels
    uv pip install --reinstall rust/target/wheels/graph_draw_core-*.whl
    uv run --no-sync python analysis/port.py run                    # both corpora
    uv run --no-sync python analysis/port.py analyse > docs/port/tables.md
"""

from __future__ import annotations

import csv
import dataclasses
import json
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

import sized
import smallgraphs as sg
import tsnet

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "port"
CPUS = os.cpu_count() or 1
SETTINGS: dict[str, dict[str, Any]] = {
    "diagram": {"preset": "diagram", "edge_strut_length": sized.GAP_L},
    "mindmap": {"preset": "mindmap", "edge_strut_length": sized.GAP_L},
    "default": {"preset": "default"},
    "thesis": {"preset": "thesis"},
}
BOXED = ("diagram", "mindmap")
CORPORA = {"diagrams": ("diagram", "mindmap", "default"), "tsnet": ("default", "thesis")}
METRICS = {  # metric -> (higher is better, is a count)
    "diagrams": {"crossings": (False, True), "stress": (False, False), "q_knn": (True, False),
                 "area": (False, False), "edge_node": (False, True), "gap_cv": (False, False)},
    "tsnet": {"crossings": (False, True), "stress": (False, False), "nu": (True, False),
              "q_knn": (True, False), "edge_cv": (False, False)},
}  # fmt: skip

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def graph(corpus: str, name: str) -> tuple[int, np.ndarray]:
    if corpus == "tsnet":
        return tsnet.load_edges(name)
    n, edges = sg.load_edges(name)
    return n, np.array(edges, dtype=np.int64).reshape(-1, 2)


def layout(job: dict[str, Any]) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    n, edges = graph(job["corpus"], job["graph"])
    impl, setting = job["algo"].split("/")
    options = dict(SETTINGS[setting])
    cfg = layout_preset(options.pop("preset"), seed=job["seed"], **options)
    size = sized.boxes(job["graph"], n) if setting in BOXED else None
    t0 = time.perf_counter()
    try:
        if impl == "py":
            pos = layout_connected(n, edges, cfg, np.random.default_rng(job["seed"]), sizes=size)
        else:
            import graph_draw_core

            boxes = None if size is None else size.tolist()
            settings = json.dumps(dataclasses.asdict(cfg))
            pos = np.array(graph_draw_core.layout(n, edges.tolist(), boxes, settings))
    except Exception as exc:  # record and carry on
        return {"id": job["id"], "error": f"{type(exc).__name__}: {exc}"}
    return {"id": job["id"], "pos": pos.tolist(), "seconds": time.perf_counter() - t0}


def measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    from graph_draw.metrics import count_crossings, shape_quality, stress

    job, result = item
    if job["corpus"] == "tsnet":
        return {"corpus": "tsnet", **tsnet.measure(item)}
    n, edges = graph("diagrams", job["graph"])
    row: dict[str, Any] = {"corpus": "diagrams", "graph": job["graph"], "group": job["graph"].split("/")[0],
                           "vertices": n, "algo": job["algo"], "seed": job["seed"]}  # fmt: skip
    if "error" in result:
        return row | {"error": result["error"]}
    pos = np.array(result["pos"], dtype=float)
    row["seconds"] = round(result["seconds"], 5)
    row["crossings"] = count_crossings(pos, edges)
    row["stress"] = round(stress(pos, edges), 5)
    row["q_knn"] = round(shape_quality(pos, edges, "knn"), 5)
    if job["algo"].split("/")[1] in BOXED:
        scores = sized.score(pos, sized.boxes(job["graph"], n), edges)
        row.update({k: round(v, 5) if math.isfinite(v) else v for k, v in scores.items()})
    return row


def _warm_up() -> None:
    layout({"id": "", "corpus": "tsnet", "graph": "dwt_72", "algo": "py/default", "seed": 0})


@app.command(help="Both implementations on both corpora (docs/port/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    tsnet_seeds: Annotated[int, typer.Option("--tsnet-seeds", min=1)] = 3,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(12, CPUS),
    corpora: Annotated[str, typer.Option(help="comma-separated: diagrams, tsnet")] = "diagrams,tsnet",
    limit: Annotated[int, typer.Option(help="only the first N graphs of each corpus (a quick check)")] = 0,
    out: Annotated[str, typer.Option(help="CSV name in docs/port/")] = "runs.csv",
) -> None:
    work: list[dict[str, Any]] = []
    for corpus in corpora.split(","):
        names = tsnet.GRAPHS if corpus == "tsnet" else [g["name"] for g in sg.corpus()]
        k = tsnet_seeds if corpus == "tsnet" else seeds
        for name in names[: limit or None]:
            for setting in CORPORA[corpus]:
                for impl in ("py", "rs"):
                    for seed in range(k):
                        algo = f"{impl}/{setting}"
                        work.append({"id": f"{corpus}|{name}|{algo}|{seed}", "corpus": corpus, "graph": name,
                                     "algo": algo, "seed": seed})  # fmt: skip
    work.sort(key=lambda j: -graph(j["corpus"], j["graph"])[0])
    typer.echo(f"{len(work)} runs")
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"
    t0 = time.perf_counter()
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn"), initializer=_warm_up) as pool:
        results = {r["id"]: r for r in pool.map(layout, work, chunksize=1)}
        rows = list(pool.map(measure, [(j, results[j["id"]]) for j in work], chunksize=4))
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


def load(name: str) -> dict[tuple[str, str, str], dict[str, float]]:
    """(corpus, graph, algo) -> mean of each score over seeds."""
    acc: dict[tuple[str, str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    with open(OUT / name) as fh:
        for r in csv.DictReader(fh):
            if r.get("error"):
                continue
            for m in (*METRICS[r["corpus"]], "seconds"):
                if r.get(m) not in (None, ""):
                    acc[(r["corpus"], r["graph"], r["algo"])][m].append(float(r[m]))
    return {k: {m: statistics.fmean(v) for m, v in ms.items()} for k, ms in acc.items()}


def _log_ratio(rs: float, py: float, count: bool) -> float:
    eps = 1.0 if count else 1e-3
    return math.log((rs + eps) / (py + eps))


def _ci(values: list[float], reps: int = 2000) -> tuple[float, float]:
    rng = np.random.default_rng(0)
    v = np.array(values)
    means = v[rng.integers(0, len(v), size=(reps, len(v)))].mean(axis=1)
    return float(np.exp(np.quantile(means, 0.025))), float(np.exp(np.quantile(means, 0.975)))


@app.command(help="Markdown tables: the port against Python, per corpus and setting.")
def analyse(name: Annotated[str, typer.Option(help="CSV in docs/port/")] = "runs.csv") -> None:
    from scipy.stats import wilcoxon

    data = load(name)
    for corpus, settings in CORPORA.items():
        for setting in settings:
            py, rs = f"py/{setting}", f"rs/{setting}"
            graphs = sorted({g for c, g, a in data if c == corpus and a == py and (c, g, rs) in data})
            if not graphs:
                continue
            boxes = " with boxes" if setting in BOXED else ""
            print(f"\n## {corpus}, {setting}{boxes} ({len(graphs)} graphs)\n")
            print("Per-graph means over seeds. Ratio: geometric mean of port / Python over graphs (+1 for")
            print("counts), with a bootstrap 95% interval. Better/worse: share of graphs where the port is")
            print("better/worse.\n")
            header = ["Score", "Python median", "Port median", "Ratio", "95% interval", "Better", "Worse",
                      "Wilcoxon p"]  # fmt: skip
            print("| " + " | ".join(header) + " |")
            print("|---|---:|---:|---:|---:|---:|---:|---:|")
            metrics = METRICS[corpus]
            if setting not in BOXED:
                metrics = {m: v for m, v in metrics.items() if m not in ("area", "edge_node", "gap_cv")}
            for m, (higher, count) in metrics.items():
                a = [data[(corpus, g, py)][m] for g in graphs]
                b = [data[(corpus, g, rs)][m] for g in graphs]
                logs = [_log_ratio(y, x, count) for x, y in zip(a, b, strict=True)]
                lo, hi = _ci(logs)
                diff = [(y - x) if higher else (x - y) for x, y in zip(a, b, strict=True)]
                better = sum(d > 1e-9 for d in diff) / len(diff)
                worse = sum(d < -1e-9 for d in diff) / len(diff)
                moved = any(abs(x - y) > 1e-12 for x, y in zip(a, b, strict=True))
                p = wilcoxon(a, b).pvalue if moved else 1.0
                fmt = (lambda x: f"{x:.1f}") if count else (lambda x: f"{x:.3f}")
                ratio = math.exp(statistics.fmean(logs))
                cells = [m, fmt(statistics.median(a)), fmt(statistics.median(b)), f"{ratio:.3f}",
                         f"{lo:.3f}-{hi:.3f}", f"{better:.0%}", f"{worse:.0%}", f"{p:.2g}"]  # fmt: skip
                print("| " + " | ".join(cells) + " |")
            ta = [data[(corpus, g, py)]["seconds"] for g in graphs]
            tb = [data[(corpus, g, rs)]["seconds"] for g in graphs]
            speed = [x / max(y, 1e-9) for x, y in zip(ta, tb, strict=True)]
            print(f"\nTime per layout: Python median {1000 * statistics.median(ta):.1f} ms, port "
                  f"{1000 * statistics.median(tb):.2f} ms; the port is {statistics.median(speed):.0f}x "
                  f"faster (median over graphs, range {min(speed):.0f}-{max(speed):.0f}x).")  # fmt: skip


if __name__ == "__main__":
    app()
