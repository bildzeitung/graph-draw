"""Small graphs with sized vertices: the small-graph test redone with boxes for vertices.

The small-graph test (analysis/smallgraphs.py, docs/smallgraphs/) treated vertices as
points. Diagram tools draw them as labelled boxes, often several times wider than
tall and of differing widths. This study gives every vertex a box, gives the same
boxes to every layout that can use them, and scores the drawings on what boxes make
matter.

Boxes: 0.5 in tall and 0.4 + 0.1 c in wide, for a label of c characters, c drawn
uniformly from 3..16 per vertex (fixed per graph, the same for every layout and seed).

Layouts:
  size-aware   neato, fdp, sfdp    Graphviz, fixed-size boxes, overlap=prism
               fcose, cose-bilkent, cose   Cytoscape.js, node width and height
               gdsized*            graph-draw given the boxes (layout_connected(..., sizes=)),
                                   0.5 in gaps; see GD_SIZED
  size-blind   graphdraw (defaults), graphdraw_nodiscs, graphdraw_lr16, graphdraw_sgd30,
               sgd, kk, fr, and neato_points, fcose_points (the point / default-node runs)
  + prism      graphdraw, graphdraw_nodiscs, graphdraw_lr16, sgd and kk, each followed by
               Graphviz's overlap removal (PRISM, neato -n), after scaling to a mean edge
               length of 1 in (neato's default)

Size-blind drawings are turned so their major axis is horizontal (the boxes are wide),
since their orientation is arbitrary.

Scores (all independent of the drawing's scale):
  crossings, stress, Q_knn   from the metric registry, as in the small-graph test
  area       the drawing is shrunk or grown to the smallest scale at which no two boxes
             overlap (with a 0.1 in gap); then the area of its bounding box over the total
             box area. 1 would be boxes packed with no gaps.
  edge_node  at that scale, the number of edges that pass through a box not their own
  gap_cv     at that scale, the coefficient of variation of edge lengths measured
             between box boundaries

run       every layout on every graph, 5 seeds (docs/sized/runs.csv).
analyse   the tables in docs/sized/README.md.
pictures  drawings with their boxes (docs/sized/drawings.png).

    uv run python analysis/sized.py run
    uv run python analysis/sized.py analyse > docs/sized/tables.md
    uv run python analysis/sized.py pictures
"""

from __future__ import annotations

import csv
import math
import os
import statistics
import sys
import time
import zlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smallgraphs as sg

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "sized"
CPUS = os.cpu_count() or 1
HEIGHT, BASE, PER_CHAR, CHARS = 0.5, 0.4, 0.1, (3, 16)  # inches
GAP = 0.1  # inches between boxes
POINTS = 72.0

SIZE_AWARE = ("neato", "fdp", "sfdp", "fcose", "cose-bilkent", "cose")
POINT_RUNS = {"neato_points": "neato", "fcose_points": "fcose"}  # JS runs without boxes
BLIND = ("graphdraw", "graphdraw_nodiscs", "graphdraw_lr16", "graphdraw_sgd30", "sgd", "kk", "fr")
PRISMED = ("graphdraw", "graphdraw_nodiscs", "graphdraw_lr16", "sgd", "kk")
# Size-aware graph-draw (layout_connected(..., sizes=boxes)): gaps of GAP_L inches between adjacent
# boxes, no edge elastics (weights 0, 2, 0.5), contact struts.
GAP_L = 0.5
_SIZED = {"edge_strut_length": GAP_L, "elastic_weight": 0.0, "edge_strut_weight": 2.0, "strut_weight": 0.5,
          "contact_gap": 1.0, "contact_weight": 4.0}  # fmt: skip
GD_SIZED: dict[str, dict[str, Any]] = {
    "gdsized": {"edge_strut_length": GAP_L},  # sizes, every other setting at its default
    "gdsized_sf8": {**_SIZED, "strut_factor": 8.0},
    "gdsized_sf8_c1": {**_SIZED, "strut_factor": 8.0, "contact_weight": 1.0},
    "gdsized_sf8_nodiscs": {**_SIZED, "strut_factor": 8.0, "leaf_discs": False},
    "gdsized_sf8_nodiscs_c1": {**_SIZED, "strut_factor": 8.0, "leaf_discs": False, "contact_weight": 1.0},
    "gdsized_sf8_lr16": {**_SIZED, "strut_factor": 8.0, "long_range_samples": 16, "long_range_weight": 4.0},
    # The first "diagram" preset (docs/sized/), and with leaf discs (for trees)
    "gdsized_diagram": {
        "preset": "diagram",
        "edge_strut_length": GAP_L,
        **(_FIRST := {"edge_strut_weight": 2.0, "even_edges": 0, "restarts": 1, "small_vertices": 0}),
    },
    "gdsized_diagram_discs": {"preset": "diagram", "edge_strut_length": GAP_L, "leaf_discs": True, **_FIRST},
    # The presets after sub-program 5.2.x (docs/sized-followups/): even edges, restarts, small graphs
    "gd_diagram": {"preset": "diagram", "edge_strut_length": GAP_L},
    "gd_mindmap": {"preset": "mindmap", "edge_strut_length": GAP_L},
}
ALGOS = (*SIZE_AWARE, *GD_SIZED, *POINT_RUNS, *BLIND, *(f"{a}+prism" for a in PRISMED))
# metric -> (higher is better, is a count)
METRICS = {
    "crossings": (False, True),
    "stress": (False, False),
    "q_knn": (True, False),
    "area": (False, False),
    "edge_node": (False, True),
    "gap_cv": (False, False),
}
# Stress and Q_knn compare centre distances with graph distances; boxes of differing widths make
# a good diagram distort those on purpose, so the tables also balance over these four alone.
DIAGRAM = ["crossings", "area", "edge_node", "gap_cv"]
BANDS = sg.BANDS

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def boxes(name: str, n: int) -> np.ndarray:
    """Box width and height (inches) per vertex, fixed per graph."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    chars = rng.integers(CHARS[0], CHARS[1] + 1, size=n)
    return np.column_stack([BASE + PER_CHAR * chars, np.full(n, HEIGHT)])


def level(pos: np.ndarray) -> np.ndarray:
    """Centre a drawing and turn its major axis horizontal."""
    p = pos - pos.mean(axis=0)
    _, vecs = np.linalg.eigh(p.T @ p)
    p = p @ vecs[:, ::-1]
    return p


def to_points(pos: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Scale a levelled drawing to a mean edge length of 1 in, in points (neato's default)."""
    mean = float(np.linalg.norm(pos[edges[:, 0]] - pos[edges[:, 1]], axis=1).mean())
    pos = pos * (POINTS / mean)
    # Graphviz's overlap removal returns nan for nearly collinear input (a path drawn almost
    # straight), though exactly collinear input works. Widen a minor axis under 10% of the major.
    span = np.ptp(pos, axis=0)
    if 0 < span[1] < 0.1 * span[0]:
        pos[:, 1] *= 0.1 * span[0] / span[1]
    return pos


# ---------------------------------------------------------------- scores


def free_scale(pos: np.ndarray, size: np.ndarray, gap: float = GAP) -> float:
    """The smallest s for which the boxes at s * pos leave at least gap between every pair."""
    i, j = np.triu_indices(len(pos), k=1)
    d = np.abs(pos[i] - pos[j])
    need = (size[i] + size[j]) / 2 + gap
    with np.errstate(divide="ignore"):
        s = np.where(d > 0, need / np.maximum(d, 1e-300), np.inf)
    return float(s.min(axis=1).max())


def edge_through_boxes(pos: np.ndarray, size: np.ndarray, edges: np.ndarray) -> int:
    """Edges (centre to centre) that cross the interior of a box other than their ends'."""
    a, b = pos[edges[:, 0]][:, None, :], pos[edges[:, 1]][:, None, :]  # E x 1 x 2
    lo, hi = (pos - size / 2)[None], (pos + size / 2)[None]  # 1 x V x 2
    delta = b - a
    with np.errstate(divide="ignore", invalid="ignore"):
        t0, t1 = (lo - a) / delta, (hi - a) / delta
    near, far = np.minimum(t0, t1), np.maximum(t0, t1)
    # axis-parallel segments: inside the slab or never
    inside = (a > lo) & (a < hi)
    near = np.where(delta == 0, np.where(inside, -np.inf, np.inf), near)
    far = np.where(delta == 0, np.where(inside, np.inf, -np.inf), far)
    enter, leave = np.maximum(near.max(axis=2), 0.0), np.minimum(far.min(axis=2), 1.0)
    hit = enter < leave - 1e-9
    own = np.zeros_like(hit)
    k = np.arange(len(edges))
    own[k, edges[:, 0]] = own[k, edges[:, 1]] = True
    return int((hit & ~own).sum())


def boundary_lengths(pos: np.ndarray, size: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Edge lengths between box boundaries."""
    vec = pos[edges[:, 1]] - pos[edges[:, 0]]
    length = np.linalg.norm(vec, axis=1)
    u = np.abs(vec) / np.maximum(length, 1e-300)[:, None]
    with np.errstate(divide="ignore"):
        reach = lambda half: np.min(np.where(u > 0, half / np.maximum(u, 1e-300), np.inf), axis=1)  # noqa: E731
        return length - reach(size[edges[:, 0]] / 2) - reach(size[edges[:, 1]] / 2)


def score(pos: np.ndarray, size: np.ndarray, edges: np.ndarray) -> dict[str, float]:
    """area, edge_node and gap_cv at the smallest overlap-free scale."""
    s = free_scale(pos, size)
    if not math.isfinite(s):
        return {"area": math.inf, "edge_node": math.inf, "gap_cv": math.inf}
    p = pos * s
    lo, hi = (p - size / 2).min(axis=0), (p + size / 2).max(axis=0)
    gaps = boundary_lengths(p, size, edges)
    mean = float(gaps.mean())
    return {
        "area": float(np.prod(hi - lo) / np.prod(size, axis=1).sum()),
        "edge_node": edge_through_boxes(p, size, edges),
        "gap_cv": float(gaps.std()) / mean if mean > 0 else math.inf,
    }


def measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    job, result = item
    row = {"graph": job["graph"], "group": job["graph"].split("/")[0], "vertices": job["n"],
           "edges": len(job["edges"]), "algo": job["algo"], "seed": job["seed"]}  # fmt: skip
    if "error" in result or any(p is None for p in result["pos"]):
        row["error"] = result.get("error", "missing positions")
        return row
    try:
        return _scores(row, job, result)
    except Exception as e:  # record and go on; the run is long
        row["error"] = f"{type(e).__name__}: {e}"
        return row


def _scores(row: dict[str, Any], job: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    from graph_draw.metrics import count_crossings, shape_quality, stress

    pos = np.array(result["pos"], dtype=float)
    edges = np.array(job["edges"], dtype=np.int64).reshape(-1, 2)
    size = boxes(job["graph"], job["n"])
    if job["algo"] in BLIND or job["algo"] in POINT_RUNS:
        pos = level(pos)
    row["seconds"] = round(result["seconds"], 5)
    row["crossings"] = count_crossings(pos, edges)
    row["stress"] = round(stress(pos, edges), 5)
    row["q_knn"] = round(shape_quality(pos, edges, "knn"), 5)
    row.update({k: round(v, 5) if math.isfinite(v) else v for k, v in score(pos, size, edges).items()})
    return row


# ---------------------------------------------------------------- layouts


def _sized_layout(job: dict[str, Any]) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    n, edges = job["n"], np.array(job["edges"], dtype=np.int64).reshape(-1, 2)
    t0 = time.perf_counter()
    options = dict(job.get("options") or GD_SIZED[job["algo"]])
    cfg = layout_preset(options.pop("preset", "default"), seed=job["seed"], **options)
    pos = layout_connected(n, edges, cfg, np.random.default_rng(job["seed"]), sizes=np.array(job["boxes"]))
    return {"id": job["id"], "pos": pos.tolist(), "seconds": time.perf_counter() - t0}


def _warm_up() -> None:
    _sized_layout({"id": "", "n": 4, "edges": [[0, 1], [1, 2], [2, 3]], "algo": "gdsized_sf8_lr16", "seed": 0,
                   "boxes": [[1.0, 0.5]] * 4})  # fmt: skip


def run_sized(jobs: list[dict[str, Any]], workers: int) -> list[dict[str, Any]]:
    if not jobs:
        return []
    from concurrent.futures import ProcessPoolExecutor as Pool

    with Pool(min(workers, len(jobs)), mp_context=get_context("spawn"), initializer=_warm_up) as pool:
        return list(pool.map(_sized_layout, jobs, chunksize=8))


def layouts(work: list[dict[str, Any]], workers: int) -> dict[str, dict[str, Any]]:
    """All layouts; the +prism runs reuse the size-blind run of the same graph and seed."""
    blind = [dict(j, id=j["id"]) for j in work if j["algo"] in BLIND]
    need = {
        (j["graph"], j["algo"].removesuffix("+prism"), j["seed"])
        for j in work
        if j["algo"].endswith("+prism")
    }
    have = {(j["graph"], j["algo"], j["seed"]) for j in blind}
    for j in work:
        key = (j["graph"], j["algo"].removesuffix("+prism"), j["seed"])
        if j["algo"].endswith("+prism") and key in need - have:
            blind.append(dict(j, id="|".join([key[0], key[1], str(key[2])]), algo=key[1]))
            have.add(key)
    t0 = time.perf_counter()
    py = {r["id"]: r for r in sg.run_python(blind, workers)}
    typer.echo(f"size-blind layouts done in {time.perf_counter() - t0:.0f} s")
    js = []
    for j in work:
        if j["algo"] in SIZE_AWARE:
            js.append(dict(j, boxes=j["boxes"]))
        elif j["algo"] in POINT_RUNS:
            js.append({k: v for k, v in j.items() if k != "boxes"} | {"algo": POINT_RUNS[j["algo"]]})
        elif j["algo"].endswith("+prism"):
            base = py[f"{j['graph']}|{j['algo'].removesuffix('+prism')}|{j['seed']}"]
            edges = np.array(j["edges"], dtype=np.int64).reshape(-1, 2)
            pos = to_points(level(np.array(base["pos"])), edges)
            js.append(dict(j, algo="prism", pos=np.round(pos, 3).tolist(), base_seconds=base["seconds"]))
    out = {r["id"]: r for r in sg.run_js(js, max(1, workers // 2))}
    for j in js:  # the +prism time includes the layout it started from
        if "base_seconds" in j and "seconds" in out[j["id"]]:
            out[j["id"]]["seconds"] += j["base_seconds"]
    for j in work:
        if j["algo"] in BLIND:
            out[j["id"]] = py[j["id"]]
    for r in run_sized([j for j in work if j["algo"] in GD_SIZED], workers):
        out[r["id"]] = r
    return out


@app.command(help="Every layout on every graph of the corpus (docs/sized/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(12, CPUS),
    limit: Annotated[int, typer.Option(help="only the first N graphs (a quick check)")] = 0,
    algos: Annotated[str, typer.Option(help="comma-separated layouts (default: all)")] = "",
    out: Annotated[str, typer.Option(help="CSV name in docs/sized/")] = "runs.csv",
    only: Annotated[str, typer.Option(help="comma-separated graph names (default: all)")] = "",
) -> None:
    graphs = sg.corpus()[: limit or None]
    if only:
        graphs = [g for g in graphs if g["name"] in only.split(",")]
    chosen = algos.split(",") if algos else list(ALGOS)
    unknown = set(chosen) - set(ALGOS)
    if unknown:
        raise typer.BadParameter(f"unknown layouts: {', '.join(sorted(unknown))}")
    work: list[dict[str, Any]] = []
    for entry in graphs:
        n, edges = sg.load_edges(entry["name"])
        size = boxes(entry["name"], n).round(3).tolist()
        for algo in chosen:
            for seed in range(seeds):
                work.append({"id": f"{entry['name']}|{algo}|{seed}", "graph": entry["name"], "n": n,
                             "edges": edges, "algo": algo, "seed": seed, "boxes": size})  # fmt: skip
    typer.echo(f"{len(graphs)} graphs x {len(chosen)} layouts x {seeds} seeds = {len(work)} runs")
    t0 = time.perf_counter()
    results = layouts(work, jobs)
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(measure, [(j, results[j["id"]]) for j in work], chunksize=32))
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    typer.echo(
        f"wrote {OUT / out} ({len(rows)} runs, {len(errors)} errors) in {time.perf_counter() - t0:.0f} s"
    )


# ---------------------------------------------------------------- analysis


def _means(keep: set[str]) -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, dict[str, Any]]]:
    raw: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    info: dict[str, dict[str, Any]] = {}
    for path in sorted(OUT.glob("runs*.csv")):
        with open(path) as fh:
            for row in csv.DictReader(fh):
                if row["algo"] in keep and not row.get("error"):
                    raw[row["graph"], row["algo"]].append(row)
                    info[row["graph"]] = {"group": row["group"], "vertices": int(row["vertices"])}
    out: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    for (g, algo), rows in raw.items():
        out[g][algo] = {m: statistics.fmean(float(r[m]) for r in rows) for m in [*METRICS, "seconds"]}
    return out, info


def _ratio(value: float, best: float, metric: str) -> float:
    higher, count = METRICS[metric]
    if count:
        return (value + 1.0) / (best + 1.0)
    if higher:
        return (best + 1e-3) / (value + 1e-3)
    return (value + 1e-3) / (best + 1e-3)


def regret(
    means: dict[str, dict[str, dict[str, float]]],
    graphs: list[str],
    metrics: list[str],
    algos: list[str] | None = None,
) -> None:
    typer.echo("| layout | " + " | ".join([*metrics, "balanced", "median ms"]) + " |")
    typer.echo("|---|" + "---:|" * (len(metrics) + 2))
    rows = []
    for algo in algos or ALGOS:
        logs: dict[str, list[float]] = defaultdict(list)
        times = []
        for g in graphs:
            s = means[g]
            if algo not in s:
                continue
            per = []
            for m in metrics:
                vals = [s[a][m] for a in s]
                best = max(vals) if METRICS[m][0] else min(vals)
                r = math.log(_ratio(s[algo][m], best, m))
                logs[m].append(r)
                per.append(r)
            logs["balanced"].append(statistics.fmean(per))
            times.append(s[algo]["seconds"] * 1000)
        if times:
            cells = [f"{math.exp(statistics.fmean(logs[k])):.2f}" for k in [*metrics, "balanced"]]
            rows.append((math.exp(statistics.fmean(logs["balanced"])), algo, cells, statistics.median(times)))
    for _, algo, cells, ms in sorted(rows):
        typer.echo(f"| {algo} | " + " | ".join(cells) + f" | {ms:.1f} |")


def medians(means: dict[str, dict[str, dict[str, float]]], graphs: list[str]) -> None:
    """Median raw values, to read the regrets against."""
    typer.echo("| layout | crossings | area | edges through boxes | gap_cv |")
    typer.echo("|---|---:|---:|---:|---:|")
    for algo in ALGOS:
        vals = [means[g][algo] for g in graphs if algo in means[g]]
        if vals:
            med = {
                m: statistics.median(v[m] for v in vals) for m in ("crossings", "area", "edge_node", "gap_cv")
            }
            cells = (
                f"{med['crossings']:.1f} | {med['area']:.1f} | {med['edge_node']:.1f} | {med['gap_cv']:.2f}"
            )
            typer.echo(f"| {algo} | {cells} |")


def paired(means: dict[str, dict[str, dict[str, float]]], graphs: list[str], me: str, other: str) -> None:
    from scipy.stats import wilcoxon

    typer.echo(f"\n{me} against {other}: share of graphs better / worse, Wilcoxon p\n")
    typer.echo("| score | better | worse | p |")
    typer.echo("|---|---:|---:|---:|")
    for m, (higher, _) in METRICS.items():
        pairs = [
            (means[g][me][m], means[g][other][m]) for g in graphs if me in means[g] and other in means[g]
        ]
        a, b = np.array(pairs).T
        diff = (a - b) if higher else (b - a)
        better, worse = (diff > 1e-9).mean(), (diff < -1e-9).mean()
        p = wilcoxon(a, b).pvalue if np.any(np.abs(a - b) > 1e-12) else 1.0
        typer.echo(f"| {m} | {better:.0%} | {worse:.0%} | {p:.2g} |")


@app.command(help="The tables in docs/sized/README.md.")
def analyse(
    layouts_: Annotated[str, typer.Option("--layouts", help="comma-separated layouts (default: all)")] = "",
) -> None:
    keep = set(layouts_.split(",")) if layouts_ else set(ALGOS)
    means, info = _means(keep)
    metrics = list(METRICS)
    groups = {
        "all graphs": list(means),
        "Rome graphs": [g for g in means if info[g]["group"] == "rome"],
        "trees": [g for g in means if info[g]["group"] == "tree"],
        "classic graphs": [g for g in means if info[g]["group"] == "classic"],
    }
    for title, graphs in groups.items():
        typer.echo(f"\n## {title} ({len(graphs)}): regret against the best layout per graph\n")
        regret(means, graphs, metrics)
        typer.echo(f"\n{title}: diagram scores only (no centre-distance scores)\n")
        regret(means, graphs, DIAGRAM)
        typer.echo(f"\n{title}: medians\n")
        medians(means, graphs)
    rome = groups["Rome graphs"]
    for lo, hi in BANDS:
        graphs = [g for g in rome if lo <= info[g]["vertices"] <= hi]
        typer.echo(f"\n## Rome graphs, {lo}-{hi} vertices ({len(graphs)}): diagram scores\n")
        regret(means, graphs, DIAGRAM)
    typer.echo("\n## Paired comparisons, Rome graphs")
    for me, other in (
        ("graphdraw+prism", "neato"),
        ("graphdraw+prism", "fcose"),
        ("graphdraw+prism", "sgd+prism"),
        ("graphdraw_lr16+prism", "sgd+prism"),
        ("graphdraw_lr16+prism", "neato"),
        ("graphdraw_nodiscs+prism", "graphdraw+prism"),
        ("gdsized_diagram", "fcose"),
        ("gdsized_diagram", "cose-bilkent"),
        ("gdsized_diagram", "neato"),
        ("gdsized_diagram", "sfdp"),
        ("gdsized_diagram", "graphdraw+prism"),
        ("gdsized_diagram_discs", "gdsized_diagram"),
        ("gd_diagram", "fcose"),
        ("gd_diagram", "cose-bilkent"),
        ("gd_diagram", "neato"),
        ("gd_diagram", "gdsized_diagram"),
    ):
        if all(a in keep for a in (me, other)):
            paired(means, rome, me, other)


# ---------------------------------------------------------------- pictures


@app.command(help="Candidate graph-draw settings on part of the corpus, against the stored baselines.")
def sweep(
    settings: Annotated[str, typer.Option(help="JSON {name: {preset?, option: value}} or @file.json")],
    group: Annotated[str, typer.Option(help="rome, tree, classic or all")] = "all",
    vertices: Annotated[str, typer.Option(help="vertex range lo-hi")] = "0-1000",
    every: Annotated[int, typer.Option(help="every k-th graph of the selection")] = 1,
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 2,
    against: Annotated[str, typer.Option(help="stored layouts to rank against")] = (
        "fcose,cose-bilkent,neato,gdsized_diagram,gdsized_diagram_discs"
    ),
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(12, CPUS),
) -> None:
    import json

    raw = Path(settings[1:]).read_text() if settings.startswith("@") else settings
    candidates: dict[str, dict[str, Any]] = json.loads(raw)
    lo, hi = (int(x) for x in vertices.split("-"))
    chosen = [
        g for g in sg.corpus()
        if (group == "all" or g["group"] == group) and lo <= int(g["vertices"]) <= hi
    ][::every]  # fmt: skip
    work: list[dict[str, Any]] = []
    for entry in chosen:
        n, edges = sg.load_edges(entry["name"])
        size = boxes(entry["name"], n).round(3).tolist()
        for name, options in candidates.items():
            opts = {"edge_strut_length": GAP_L, **options}
            for seed in range(seeds):
                work.append({"id": f"{entry['name']}|{name}|{seed}", "graph": entry["name"], "n": n,
                             "edges": edges, "algo": name, "seed": seed, "boxes": size,
                             "options": opts})  # fmt: skip
    results = {r["id"]: r for r in run_sized(work, jobs)}
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(measure, [(j, results[j["id"]]) for j in work], chunksize=16))
    base = against.split(",")
    means, _ = _means(set(base))
    names = {g["name"] for g in chosen}
    means = defaultdict(dict, {g: v for g, v in means.items() if g in names})
    per: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if "error" not in r:
            per[r["graph"], r["algo"]].append(r)
    for (g, algo), rs in per.items():
        means[g][algo] = {m: statistics.fmean(float(r[m]) for r in rs) for m in [*METRICS, "seconds"]}
    graphs = [g for g in names if all(a in means[g] for a in [*base, *candidates])]
    typer.echo(f"{len(graphs)} graphs ({group}, {lo}-{hi} vertices, every {every}), {seeds} seeds\n")
    regret(means, graphs, DIAGRAM, [*base, *candidates])
    typer.echo("")
    for algo in [*base, *candidates]:
        vals = [means[g][algo] for g in graphs]
        med = {m: statistics.median(v[m] for v in vals) for m in DIAGRAM}
        typer.echo(f"{algo:28s} median crossings {med['crossings']:.1f}, area {med['area']:.1f}, "
                   f"edges through boxes {med['edge_node']:.1f}, gap_cv {med['gap_cv']:.2f}")  # fmt: skip


@app.command(help="Drawings with their boxes at the smallest overlap-free scale, seed 0.")
def pictures(
    size: int = 240,
    algos: Annotated[str, typer.Option(help="comma-separated layouts, one row each")] = (
        "graphdraw,graphdraw+prism,gdsized_diagram,gdsized_diagram_discs,neato,fcose"
    ),
    out: str = "drawings.png",
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    try:
        bold, font = ImageFont.truetype("DejaVuSans-Bold.ttf", 16), ImageFont.truetype("DejaVuSans.ttf", 13)
    except OSError:
        bold = font = ImageFont.load_default()
    rome = sorted((r for r in sg.corpus() if r["group"] == "rome"), key=lambda r: int(r["vertices"]))
    graphs = ["classic/grid_6x6", "tree/tree_20_0", "tree/tree_40_0", rome[len(rome) // 10]["name"],
              rome[len(rome) // 3]["name"], rome[len(rome) // 2]["name"]]  # fmt: skip
    rows = algos.split(",")
    work: list[dict[str, Any]] = []
    for name in graphs:
        n, edges = sg.load_edges(name)
        bx = boxes(name, n).round(3).tolist()
        work += [
            {"id": f"{name}|{a}|0", "graph": name, "n": n, "edges": edges, "algo": a, "seed": 0, "boxes": bx}
            for a in rows
        ]
    results = layouts(work, 4)
    left, head, cap = 170, 40, 22
    sheet = Image.new("RGB", (left + len(graphs) * (size + 8), head + len(rows) * (size + cap + 8)), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 10), "Small graphs with boxes for vertices, at the smallest overlap-free scale (seed 0)",
              fill="black", font=bold)  # fmt: skip
    for i, algo in enumerate(rows):
        y0 = head + i * (size + cap + 8)
        draw.text((10, y0 + size // 2), algo, fill="#222", font=font)
        for j, job in enumerate(w for w in work if w["algo"] == algo):
            x0 = left + j * (size + 8)
            pos = np.array(results[job["id"]]["pos"], dtype=float)
            if algo in BLIND:
                pos = level(pos)
            bx = boxes(job["graph"], job["n"])
            pos = pos * free_scale(pos, bx)
            pos[:, 1] *= -1
            lo, hi = (pos - bx / 2).min(axis=0), (pos + bx / 2).max(axis=0)
            k = (size - 12) / float((hi - lo).max())
            off = np.array([x0, y0]) + (size - (hi - lo) * k) / 2
            xy = (pos - lo) * k + off
            for a, b in job["edges"]:
                draw.line([tuple(xy[a]), tuple(xy[b])], fill=(120, 120, 120))
            for (x, y), (w, h) in zip(xy.tolist(), (bx * k / 2).tolist(), strict=True):
                draw.rectangle((x - w, y - h, x + w, y + h), fill=(253, 236, 214), outline=(200, 90, 40))
            draw.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), outline="#ddd")
            if i == len(rows) - 1:
                draw.text((x0 + 4, y0 + size + 3), f"{job['graph'].split('/')[1]} ({job['n']})", fill="#333",
                          font=font)  # fmt: skip
    OUT.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT / out)
    typer.echo(f"wrote {OUT / out}")


if __name__ == "__main__":
    app()
