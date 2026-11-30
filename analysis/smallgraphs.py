"""Small graphs against current layouts: the go / no-go test for research program pillar 5.

Diagrams have tens of vertices, where the multilevel scheme helps least. This
study lays out the small-graph corpus (samples/small_graphs.py: 225 Rome graphs,
40 random trees, 20 classic graphs) with graph-draw at its defaults and with
the layouts diagram tools ship today:

  graphdraw     graph-draw, current defaults (leaf discs, leaf spacing 0.25)
  graphdraw_s1  graph-draw, leaf spacing 1
  graphdraw_nodiscs  graph-draw without leaf discs
  neato         Graphviz stress majorisation   } Graphviz 12 (WebAssembly build),
  fdp, sfdp     Graphviz force-directed        } nodes as points
  fcose         Cytoscape.js; Mermaid architecture diagrams       } default options,
  cose-bilkent  Cytoscape.js; Mermaid mindmaps                    } headless
  cose          Cytoscape.js built-in
  fr, kk        networkx Fruchterman-Reingold and Kamada-Kawai

and scores each drawing on crossings, stress, Q_rng and Q_knn (the metric
registry), plus two measures that matter once vertices are boxes: the
coefficient of variation of edge lengths, and node separation (the smallest
vertex distance over the mean edge length).

run       every layout on every graph, 5 seeds (docs/smallgraphs/runs.csv).
analyse   the tables in docs/smallgraphs/README.md.
pictures  a sheet of drawings (docs/smallgraphs/drawings.png).

    (cd analysis/baselines && npm ci)
    uv run python samples/small_graphs.py
    uv run python analysis/smallgraphs.py run
    uv run python analysis/smallgraphs.py analyse
    uv run python analysis/smallgraphs.py pictures
"""

from __future__ import annotations

import csv
import json
import math
import os
import statistics
import subprocess
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import typer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "smallgraphs"
CORPUS = ROOT / "samples" / "graphs" / "small"
NODE_DIR = ROOT / "analysis" / "baselines"
CPUS = os.cpu_count() or 1
JS_ALGOS = ("neato", "fdp", "sfdp", "fcose", "cose-bilkent", "cose")
# graph-draw at its defaults, and two leaf-disc settings: leaf discs place leaves 0.25 of an edge
# from their hub by default, which shows as near-overlapping vertices in a small drawing.
GRAPHDRAW: dict[str, dict[str, Any]] = {
    "graphdraw": {},
    "graphdraw_s1": {"leaf_spacing": 1.0},
    "graphdraw_nodiscs": {"leaf_discs": False},
    # The defaults have nothing acting beyond two hops (centroid 0, no long-range struts), and
    # neighbour-of-neighbour struts 32 edges long: settings chosen on large graphs.
    "graphdraw_thesis": {"preset": "thesis"},
    "graphdraw_sf2": {"strut_factor": 2.0},
    "graphdraw_c2": {"centroid_factor": 2.0},
    "graphdraw_lr16": {"long_range_samples": 16, "long_range_weight": 4.0},
    "graphdraw_lr64": {"long_range_samples": 64, "long_range_weight": 16.0},
    # Finest-level stress refinement (docs/stress/): SGD epochs, and the initial step (0: Zheng's d_max^2).
    "graphdraw_sgd15": {"stress_epochs": 15},
    "graphdraw_sgd30": {"stress_epochs": 30},
    "graphdraw_sgd15_eta4": {"stress_epochs": 15, "stress_eta_max": 4.0},
    "graphdraw_sgd15_eta1": {"stress_epochs": 15, "stress_eta_max": 1.0},
    "graphdraw_lr16_sgd15_eta4": {
        "long_range_samples": 16,
        "long_range_weight": 4.0,
        "stress_epochs": 15,
        "stress_eta_max": 4.0,
    },
}
# sgd: Zheng et al.'s stress SGD alone, 30 epochs from a random start (the control for the
# graph-draw start).
PY_ALGOS = (*GRAPHDRAW, "fr", "kk", "sgd")
ALGOS = (*GRAPHDRAW, *JS_ALGOS, "fr", "kk", "sgd")
# metric -> higher is better
METRICS = {
    "crossings": False,
    "stress": False,
    "q_rng": True,
    "q_knn": True,
    "edge_cv": False,
    "separation": True,
}
BANDS = [(10, 29), (30, 49), (50, 69), (70, 89), (90, 110)]

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def corpus() -> list[dict[str, Any]]:
    with open(CORPUS / "manifest.csv") as fh:
        return list(csv.DictReader(fh))


def load_edges(name: str) -> tuple[int, list[list[int]]]:
    import networkx as nx

    g = nx.read_graphml(CORPUS / f"{name}.graphml")
    index = {v: i for i, v in enumerate(g.nodes)}
    return len(index), [[index[u], index[v]] for u, v in g.edges()]


# ---------------------------------------------------------------- layouts


def _python_layout(job: dict[str, Any]) -> dict[str, Any]:
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    import networkx as nx
    import numpy as np

    from graph_draw import layout_preset
    from graph_draw.algorithm import layout_connected

    n, edges = job["n"], np.array(job["edges"], dtype=np.int64).reshape(-1, 2)
    t0 = time.perf_counter()
    if job["algo"] in GRAPHDRAW:
        options = dict(GRAPHDRAW[job["algo"]])
        cfg = layout_preset(options.pop("preset", "default"), seed=job["seed"], **options)
        pos = layout_connected(n, edges, cfg, np.random.default_rng(job["seed"]))
    elif job["algo"] == "sgd":
        from graph_draw.algorithm.stress import refine

        rng = np.random.default_rng(job["seed"])
        pos = refine(rng.uniform(-1.0, 1.0, size=(n, 2)) * math.sqrt(n), n, edges, 30, 0.0, rng, n)
    else:
        g = nx.Graph()
        g.add_nodes_from(range(n))
        g.add_edges_from(edges.tolist())
        # kk: networkx starts from a circle, so every seed gives the same drawing
        p = nx.spring_layout(g, seed=job["seed"]) if job["algo"] == "fr" else nx.kamada_kawai_layout(g)
        pos = np.array([p[i] for i in range(n)])
    return {"id": job["id"], "pos": pos.tolist(), "seconds": time.perf_counter() - t0}


def _warm_up() -> None:
    # The first graph-draw layout in a process compiles the Numba kernels; keep that out of the timings.
    _python_layout({"id": "", "n": 6, "edges": [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0]],
                    "algo": "graphdraw", "seed": 0})  # fmt: skip


def run_js(jobs: list[dict[str, Any]], procs: int) -> list[dict[str, Any]]:
    """Run jobs through analysis/baselines/layout.mjs, split over several Node processes."""
    if not jobs:
        return []
    chunks = [jobs[i::procs] for i in range(min(procs, len(jobs)))]
    with tempfile.TemporaryDirectory() as tmp:
        running = []
        for k, chunk in enumerate(chunks):
            src, dst = Path(tmp) / f"jobs{k}.jsonl", Path(tmp) / f"out{k}.jsonl"
            src.write_text("".join(json.dumps(j) + "\n" for j in chunk))
            with open(src) as fin, open(dst, "w") as fout:
                running.append(
                    (subprocess.Popen(["node", "layout.mjs"], cwd=NODE_DIR, stdin=fin, stdout=fout), dst)
                )
        results = []
        for proc, dst in running:
            if proc.wait() != 0:
                raise RuntimeError(f"node layout.mjs exited with {proc.returncode}")
            results += [json.loads(line) for line in dst.read_text().splitlines() if line.strip()]
    return results


def run_python(jobs: list[dict[str, Any]], workers: int) -> list[dict[str, Any]]:
    if not jobs:
        return []
    with ProcessPoolExecutor(
        min(workers, len(jobs)), mp_context=get_context("spawn"), initializer=_warm_up
    ) as pool:
        return list(pool.map(_python_layout, jobs, chunksize=8))


def layouts(jobs: list[dict[str, Any]], workers: int) -> dict[str, dict[str, Any]]:
    js = [j for j in jobs if j["algo"] in JS_ALGOS]
    py = [j for j in jobs if j["algo"] in PY_ALGOS]
    results = run_js(js, max(1, workers // 2)) + run_python(py, workers)
    return {r["id"]: r for r in results}


# ---------------------------------------------------------------- metrics


def measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    import numpy as np
    from scipy.spatial.distance import pdist

    from graph_draw.metrics import count_crossings, shape_quality, stress

    job, result = item
    row = {"graph": job["graph"], "group": job["graph"].split("/")[0], "vertices": job["n"],
           "edges": len(job["edges"]), "algo": job["algo"], "seed": job["seed"]}  # fmt: skip
    if "error" in result or any(p is None for p in result["pos"]):
        row["error"] = result.get("error", "missing positions")
        return row
    pos = np.array(result["pos"], dtype=float)
    edges = np.array(job["edges"], dtype=np.int64).reshape(-1, 2)
    row["seconds"] = round(result["seconds"], 5)
    row["crossings"] = count_crossings(pos, edges)
    row["stress"] = round(stress(pos, edges), 5)
    for kind in ("rng", "knn"):
        row[f"q_{kind}"] = round(shape_quality(pos, edges, kind), 5)
    lengths = np.linalg.norm(pos[edges[:, 0]] - pos[edges[:, 1]], axis=1)
    mean = float(lengths.mean())
    row["edge_cv"] = round(float(lengths.std()) / mean, 5) if mean > 0 else math.inf
    row["separation"] = round(float(np.min(pdist(pos))) / mean, 5) if mean > 0 else 0.0
    return row


@app.command(help="Every layout on every graph of the corpus (docs/smallgraphs/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(12, CPUS),
    limit: Annotated[int, typer.Option(help="only the first N graphs (a quick check)")] = 0,
    algos: Annotated[str, typer.Option(help="comma-separated layouts (default: all)")] = "",
    out: Annotated[str, typer.Option(help="CSV name in docs/smallgraphs/")] = "runs.csv",
) -> None:
    graphs = corpus()[: limit or None]
    chosen = algos.split(",") if algos else list(ALGOS)
    unknown = set(chosen) - set(ALGOS)
    if unknown:
        raise typer.BadParameter(f"unknown layouts: {', '.join(sorted(unknown))}")
    work: list[dict[str, Any]] = []
    for entry in graphs:
        n, edges = load_edges(entry["name"])
        for algo in chosen:
            for seed in range(seeds):
                work.append({"id": f"{entry['name']}|{algo}|{seed}", "graph": entry["name"], "n": n,
                             "edges": edges, "algo": algo, "seed": seed})  # fmt: skip
    typer.echo(f"{len(graphs)} graphs x {len(chosen)} layouts x {seeds} seeds = {len(work)} runs")
    t0 = time.perf_counter()
    results = layouts(work, jobs)
    typer.echo(f"layouts done in {time.perf_counter() - t0:.0f} s")
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(measure, [(j, results[j["id"]]) for j in work], chunksize=32))
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    path = OUT / out
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    typer.echo(f"wrote {path} ({len(rows)} runs, {len(errors)} errors) in {time.perf_counter() - t0:.0f} s")


# ---------------------------------------------------------------- analysis


def _means(
    paths: list[Path], keep: set[str]
) -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, dict[str, Any]]]:
    """graph -> algo -> metric -> mean over seeds, for the layouts in keep; and graph -> info."""
    raw: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    info: dict[str, dict[str, Any]] = {}
    rows_in: list[dict[str, str]] = []
    for path in paths:
        with open(path) as fh:
            rows_in += list(csv.DictReader(fh))
    for row in rows_in:
        if row["algo"] in keep:
            if row.get("error"):
                continue
            raw[row["graph"], row["algo"]].append(row)
            info[row["graph"]] = {
                "group": row["group"],
                "vertices": int(row["vertices"]),
                "edges": int(row["edges"]),
            }
    out: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    for (g, algo), rows in raw.items():
        out[g][algo] = {m: statistics.fmean(float(r[m]) for r in rows) for m in [*METRICS, "seconds"]}
    return out, info


def _ratio(value: float, best: float, higher: bool) -> float:
    """How many times worse than the best (1 = best). Crossings get +1 so zero counts compare."""
    if higher:
        return (best + 1e-3) / (value + 1e-3)
    return (value + 1.0) / (best + 1.0) if best >= 1 or value >= 1 else (value + 1e-3) / (best + 1e-3)


def regret(means: dict[str, dict[str, dict[str, float]]], graphs: list[str], metrics: list[str]) -> None:
    """Geometric-mean regret of each layout against the best layout per graph and metric."""
    typer.echo("| layout | " + " | ".join([*metrics, "balanced", "median ms"]) + " |")
    typer.echo("|---|" + "---:|" * (len(metrics) + 2))
    rows = []
    for algo in ALGOS:
        logs: dict[str, list[float]] = defaultdict(list)
        times = []
        for g in graphs:
            s = means[g]
            if algo not in s:
                continue
            per = []
            for m in metrics:
                vals = [s[a][m] for a in s]
                best = max(vals) if METRICS[m] else min(vals)
                r = math.log(_ratio(s[algo][m], best, METRICS[m]))
                logs[m].append(r)
                per.append(r)
            logs["balanced"].append(statistics.fmean(per))
            times.append(s[algo]["seconds"] * 1000)
        if not times:
            continue
        cells = [f"{math.exp(statistics.fmean(logs[k])):.2f}" for k in [*metrics, "balanced"]]
        rows.append((math.exp(statistics.fmean(logs["balanced"])), algo, cells, statistics.median(times)))
    for _, algo, cells, ms in sorted(rows):
        typer.echo(f"| {algo} | " + " | ".join(cells) + f" | {ms:.1f} |")


def wins(
    means: dict[str, dict[str, dict[str, float]]], graphs: list[str], metric: str, me: str = "graphdraw"
) -> None:
    """Share of graphs where one graph-draw setting beats, ties and loses to each other layout."""
    higher = METRICS[metric]
    typer.echo(f"\n{metric}: {me} against each layout, share of graphs won / tied / lost\n")
    typer.echo("| against | won | tied | lost |")
    typer.echo("|---|---:|---:|---:|")
    for algo in ALGOS:
        if algo == me:
            continue
        w = t = lose = 0
        for g in graphs:
            s = means[g]
            if algo not in s or me not in s:
                continue
            a, b = s[me][metric], s[algo][metric]
            if math.isclose(a, b, rel_tol=1e-3, abs_tol=1e-9):
                t += 1
            elif (a > b) == higher:
                w += 1
            else:
                lose += 1
        total = w + t + lose
        if not total:
            continue
        typer.echo(f"| {algo} | {w / total:.0%} | {t / total:.0%} | {lose / total:.0%} |")


@app.command(help="The tables in docs/smallgraphs/README.md.")
def analyse(
    layouts: Annotated[str, typer.Option(help="comma-separated layouts (default: all)")] = "",
    me: Annotated[str, typer.Option(help="the graph-draw setting for the win / loss tables")] = "graphdraw",
) -> None:
    keep = set(layouts.split(",")) if layouts else set(ALGOS)
    means, info = _means(sorted(OUT.glob("runs*.csv")), keep)
    shown = [a for a in ALGOS if a in keep]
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
    rome = groups["Rome graphs"]
    for lo, hi in BANDS:
        graphs = [g for g in rome if lo <= info[g]["vertices"] <= hi]
        typer.echo(f"\n## Rome graphs, {lo}-{hi} vertices ({len(graphs)}): crossings, stress, Q_knn\n")
        regret(means, graphs, ["crossings", "stress", "q_knn"])
    for metric in ("crossings", "stress", "q_knn", "separation"):
        wins(means, rome, metric, me)
    typer.echo("\n## Classic graphs: mean crossings\n")
    typer.echo("| graph | " + " | ".join(shown) + " |")
    typer.echo("|---|" + "---:|" * len(shown))
    for g in groups["classic graphs"]:
        typer.echo(
            f"| {g.split('/')[1]} | " + " | ".join(f"{means[g][a]['crossings']:.1f}" for a in shown) + " |"
        )


# ---------------------------------------------------------------- pictures


@app.command(help="A sheet of drawings, seed 0 (docs/smallgraphs/drawings.png).")
def pictures(
    size: int = 200,
    algos: Annotated[str, typer.Option(help="comma-separated layouts, one row each")] = (
        "graphdraw,graphdraw_nodiscs,neato,sfdp,fcose,cose-bilkent"
    ),
    out: Annotated[str, typer.Option(help="file name in the output folder")] = "drawings.png",
    folder: Annotated[str, typer.Option(help="output folder under docs/")] = "smallgraphs",
    title: str = "Small graphs: graph-draw and the layouts diagram tools ship (seed 0)",
) -> None:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    try:
        bold, font = ImageFont.truetype("DejaVuSans-Bold.ttf", 16), ImageFont.truetype("DejaVuSans.ttf", 13)
    except OSError:
        bold = font = ImageFont.load_default()
    rome = sorted((r for r in corpus() if r["group"] == "rome"), key=lambda r: int(r["vertices"]))
    graphs = [
        "classic/dodecahedron",
        "classic/grid_6x6",
        "tree/tree_40_0",
        rome[len(rome) // 5]["name"],
        rome[len(rome) // 2]["name"],
        rome[-1]["name"],
    ]
    layouts_ = algos.split(",")
    work: list[dict[str, Any]] = []
    for name in graphs:
        n, edges = load_edges(name)
        work += [
            {"id": f"{name}|{a}", "graph": name, "n": n, "edges": edges, "algo": a, "seed": 0}
            for a in layouts_
        ]
    results = layouts(work, 4)
    left, head, cap = 160, 40, 22
    sheet = Image.new(
        "RGB", (left + len(graphs) * (size + 8), head + len(layouts_) * (size + cap + 8)), "white"
    )
    draw = ImageDraw.Draw(sheet)
    draw.text(
        (10, 10),
        title,
        fill="black",
        font=bold,
    )
    for i, algo in enumerate(layouts_):
        y0 = head + i * (size + cap + 8)
        draw.text((10, y0 + size // 2), algo, fill="#222", font=font)
        for j, job in enumerate(w for w in work if w["algo"] == algo):
            x0 = left + j * (size + 8)
            pos = np.array(results[job["id"]]["pos"], dtype=float)
            pos[:, 1] *= -1
            lo, hi = pos.min(axis=0), pos.max(axis=0)
            scale = (size - 16) / max(float((hi - lo).max()), 1e-12)
            xy = (pos - lo) * scale + (size - (hi - lo) * scale) / 2 + np.array([x0, y0])
            for a, b in job["edges"]:
                draw.line([tuple(xy[a]), tuple(xy[b])], fill=(150, 150, 150))
            for x, y in xy.tolist():
                draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(200, 60, 40))
            draw.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), outline="#ddd")
            if i == len(layouts_) - 1:
                label = job["graph"].split("/")[1]
                draw.text((x0 + 4, y0 + size + 3), f"{label} ({job['n']})", fill="#333", font=font)
    path = ROOT / "docs" / folder / out
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    typer.echo(f"wrote {path}")


if __name__ == "__main__":
    app()
