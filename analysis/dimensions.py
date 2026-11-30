"""Extra dimensions, then collapse to 2D (research program 4.7.3).

Lays the tsNET benchmark graphs (docs/tsnet/) out in d > 2 dimensions and
brings them down to 2D in one of three ways:

  project   lay out fully in d dimensions, then project onto the two principal axes
            (the hard projection 2.10 found harmful in 3D)
  flatten   lay out the coarse levels in d dimensions and the finest k levels in 2D,
            projecting on reaching them (2.10's flatten_levels)
  squeeze   lay out in d dimensions, but over the finest k levels cap the spread of the
            minor principal components after every smoothing iteration, the cap falling
            linearly to 0; the struts keep working in d dimensions while the layout is
            pressed flat, so parts can still move past each other until late

Variant names: "<base>/2d", "<base>/d<D>_project", "<base>/d<D>_flatten<k>",
"<base>/d<D>_squeeze<k>" (k = "all" for every level), where base is a graph-draw
setting from analysis/tsnet.py (graphdraw, graphdraw_lr16). Scored with the
tsNET study's metrics: normalised stress, neighbourhood preservation nu,
crossings, kNN shape quality.

    uv run python samples/download_tsnet.py
    uv run python analysis/dimensions.py run                 # docs/dimensions/runs.csv
    uv run python analysis/dimensions.py analyse > docs/dimensions/tables.md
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

from tsnet import CPUS, GRAPHDRAW, GRAPHS, METRICS, ROOT, load_edges, measure

OUT = ROOT / "docs" / "dimensions"
BASES = ("graphdraw", "graphdraw_lr16")

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def parse(variant: str) -> tuple[str, int, str, int]:
    """'<base>/d<D>_<mode><k>' -> (base, D, mode, k); k = 0 means every level."""
    base, rest = variant.split("/")
    if rest == "2d":
        return base, 2, "none", 0
    dims, mode = rest.split("_")
    for name in ("project", "flatten", "squeeze"):
        if mode.startswith(name):
            k = mode[len(name) :]
            return base, int(dims[1:]), name, 0 if k in ("", "all") else int(k)
    raise ValueError(variant)


class Squeeze:
    """Observer that presses the layout flat over the finest ``levels`` levels (all if 0).

    After every smoothing iteration the minor principal components (beyond the second) are
    scaled so their spread is at most a target, relative to the second component's spread.
    The target starts at the ratio found when squeezing begins and falls linearly to 0 at
    the last iteration, so the struts keep working in every dimension while the room in the
    extra ones closes. (Shrinking by a constant factor per iteration does not work: the
    struts restore the extra spread within an iteration.)"""

    def __init__(self, levels: int, iterations: int) -> None:
        self.levels, self.iterations = levels, iterations
        self.first = -1
        self.steps = 0
        self.done = 0
        self.start = 0.0

    def __call__(self, k: int, level: Any, i: int, pos: np.ndarray) -> None:
        if self.first < 0:  # first call: the coarsest level, k = top
            span = k + 1 if self.levels == 0 else min(self.levels, k + 1)
            self.first, self.steps = span - 1, span * self.iterations
        if k > self.first:
            return
        self.done += 1
        if len(pos) < 3:
            return
        mean = pos.mean(axis=0)
        centred = pos - mean
        _, sv, vt = np.linalg.svd(centred, full_matrices=False)
        minor = float(np.sqrt((sv[2:] ** 2).sum()))
        if self.done == 1:
            self.start = minor / max(float(sv[1]), 1e-300)
        target = self.start * max(0.0, 1.0 - self.done / self.steps) * float(sv[1])
        if minor <= target:
            return
        coords = centred @ vt.T
        coords[:, 2:] *= target / minor
        # The smoother hands over its own array: changing it in place changes the next iteration.
        pos[:] = mean + coords @ vt


def layout(job: dict[str, Any]) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected
    from graph_draw.algorithm.multiscale import principal_projection

    n, edges = load_edges(job["graph"])
    base, dims, mode, k = parse(job["algo"])
    options = dict(GRAPHDRAW[base])
    cfg = layout_preset(options.pop("preset", "default"), seed=job["seed"], **options)
    rng = np.random.default_rng(job["seed"])
    t0 = time.perf_counter()
    try:
        if mode == "flatten":
            pos = layout_connected(n, edges, cfg, rng, dimensions=dims, flatten_levels=k)
        elif mode == "squeeze":
            squeeze = Squeeze(k, cfg.iterations)
            pos = layout_connected(n, edges, cfg, rng, dimensions=dims, observer=squeeze)
        else:
            pos = layout_connected(n, edges, cfg, rng, dimensions=dims)
        flat = principal_projection(pos, 2) if pos.shape[1] > 2 else pos
        # How much was left in the minor components (0 for 2D), relative to the second axis.
        residual = 0.0
        if pos.shape[1] > 2:
            sv = np.linalg.svd(pos - pos.mean(axis=0), compute_uv=False)
            residual = float(sv[2] / sv[1])
    except Exception as exc:  # record and carry on
        return {"id": job["id"], "error": f"{type(exc).__name__}: {exc}"}
    return {"id": job["id"], "pos": flat.tolist(), "seconds": time.perf_counter() - t0, "residual": residual}


def _warm_up() -> None:
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0]])
    layout_connected(6, edges, layout_preset("default", seed=0), np.random.default_rng(0), dimensions=3)


def _measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    row = measure(item)
    if "residual" in item[1]:
        row["residual"] = round(item[1]["residual"], 5)
    return row


DEFAULT_VARIANTS = [
    f"{b}/{v}"
    for b in BASES
    for v in (
        "2d",
        *(f"d{d}_project" for d in (3, 4, 6, 8)),
        "d4_flatten1",
        *(f"d{d}_squeeze{k}" for d in (3, 4, 8) for k in ("all", "3", "1")),
    )
]


@app.command(help="Every variant on every graph (docs/dimensions/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(20, CPUS),
    variants: Annotated[str, typer.Option(help="comma-separated variants (default: the standard set)")] = "",
    graphs: Annotated[str, typer.Option(help="comma-separated graphs (default: all)")] = "",
    out: Annotated[str, typer.Option(help="CSV name in docs/dimensions/")] = "runs.csv",
    merge: Annotated[bool, typer.Option(help="replace only these variants' rows in an existing CSV")] = False,
) -> None:
    chosen = variants.split(",") if variants else DEFAULT_VARIANTS
    for v in chosen:
        if parse(v)[0] not in GRAPHDRAW:
            raise typer.BadParameter(f"unknown base in {v}")
    names = graphs.split(",") if graphs else GRAPHS
    work = [{"id": f"{g}|{v}|{s}", "graph": g, "algo": v, "seed": s}
            for g in names for v in chosen for s in range(seeds)]  # fmt: skip
    work.sort(key=lambda j: -load_edges(j["graph"])[0])
    typer.echo(f"{len(names)} graphs, {len(chosen)} variants: {len(work)} runs")
    t0 = time.perf_counter()
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn"), initializer=_warm_up) as pool:
        results = {r["id"]: r for r in pool.map(layout, work, chunksize=1)}
        typer.echo(f"layouts done in {time.perf_counter() - t0:.0f} s")
        rows = list(pool.map(_measure, [(j, results[j["id"]]) for j in work], chunksize=1))
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / out
    if merge and path.exists():
        redone = {r["algo"] for r in rows}
        with open(path) as fh:
            kept = [r for r in csv.DictReader(fh) if r["algo"] not in redone]
        rows = kept + rows
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {path} ({len(rows)} runs, {len(errors)} errors) in {time.perf_counter() - t0:.0f} s")


def load(name: str) -> dict[tuple[str, str], dict[str, float]]:
    acc: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    with open(OUT / name) as fh:
        for r in csv.DictReader(fh):
            if r.get("error"):
                continue
            for m in (*METRICS, "seconds", "residual"):
                if r.get(m) not in (None, ""):
                    acc[(r["graph"], r["algo"])][m].append(float(r[m]))
    return {k: {m: statistics.fmean(v) for m, v in ms.items()} for k, ms in acc.items()}


def sign_test(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n
    return min(1.0, 2 * tail)


@app.command(help="Markdown tables: each variant against its base's 2D layout.")
def analyse(name: Annotated[str, typer.Option(help="CSV in docs/dimensions/")] = "runs.csv") -> None:
    data = load(name)
    variants = list(dict.fromkeys(a for _, a in data))
    graphs = [g for g in GRAPHS if any((g, v) in data for v in variants)]
    shown = ("stress", "nu", "crossings", "q_knn")
    print("## Each variant against 2D with the same setting\n")
    print(
        "Mean over graphs, then the graphs where the variant is better / worse than 2D, and the sign-test p."
    )
    print("Crossings as the geometric mean of the ratio to 2D.\n")
    nu = "\u03bd"
    header = ["Variant", "Stress", nu, "Crossings \u00d7", "kNN", f"{nu} better/worse (p)",
              "Crossings better/worse (p)", "Residual", "Seconds"]  # fmt: skip
    print("| " + " | ".join(header) + " |")
    print("|---" + "|---:" * (len(header) - 1) + "|")
    for v in variants:
        base = v.split("/")[0] + "/2d"
        common = [g for g in graphs if (g, v) in data and (g, base) in data]
        if not common:
            continue
        mean = {m: statistics.fmean(data[(g, v)][m] for g in common) for m in shown}
        ratio = math.exp(statistics.fmean(
            math.log((data[(g, v)]["crossings"] + 1) / (data[(g, base)]["crossings"] + 1)) for g in common
        ))  # fmt: skip
        cells = [v, f"{mean['stress']:.3f}", f"{mean['nu']:.3f}", f"{ratio:.2f}", f"{mean['q_knn']:.3f}"]
        for m, higher in (("nu", True), ("crossings", False)):
            diff = [data[(g, v)][m] - data[(g, base)][m] for g in common]
            w = sum(1 for x in diff if (x > 0) == higher and x != 0)
            lo = sum(1 for x in diff if (x < 0) == higher and x != 0)
            cells.append(f"{w}/{lo} ({sign_test(w, lo):.2g})" if v != base else "—")
        cells.append(f"{statistics.fmean(data[(g, v)].get('residual', 0.0) for g in common):.3f}")
        cells.append(f"{statistics.fmean(data[(g, v)]['seconds'] for g in common):.2f}")
        print("| " + " | ".join(cells) + " |")
    for m in ("nu", "crossings"):
        print(f"\n## {nu if m == 'nu' else 'Crossings'} per graph\n")
        cols = [v for v in variants if v.endswith(("/2d", "_project", "squeezeall", "squeeze3"))]
        print(
            "| Graph | "
            + " | ".join(c.replace("graphdraw_", "").replace("graphdraw", "default") for c in cols)
            + " |"
        )
        print("|---" + "|---:" * len(cols) + "|")
        for g in graphs:
            vals = [data.get((g, c), {}).get(m) for c in cols]
            fmt = (lambda x: f"{x:.3f}") if m == "nu" else (lambda x: f"{x:,.0f}")
            print(f"| {g} | " + " | ".join("—" if x is None else fmt(x) for x in vals) + " |")


if __name__ == "__main__":
    app()
