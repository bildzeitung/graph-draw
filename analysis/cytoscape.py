"""graph-draw's Cytoscape.js extension against fcose and cose-bilkent (research program 5.3.1).

The extension (js/cytoscape-graph-draw/) runs the Rust core as WebAssembly inside
Cytoscape.js. This study runs it the way a Cytoscape.js user would, in Node through
analysis/baselines/layout.mjs, beside Cytoscape.js's own size-aware layouts.

diagrams  the sized study's corpus and boxes (analysis/sized.py: 225 Rome graphs, 40 trees,
          20 classic graphs), 5 seeds. Layouts: gd-cytoscape (diagram preset) and
          gd-cytoscape-mindmap (mindmap preset), 0.5 in between boxes; fcose and
          cose-bilkent at their defaults, given the same boxes. The Python package's
          gd_diagram and gd_mindmap runs (docs/sized/) are read back as the reference.
          Scored as in the sized study.
scale     the 20 tsNET graphs (72-7,000 vertices) as Cytoscape.js draws them by default
          (30 px nodes), 1 seed: time, crossings and stress, graph-draw against fcose.

    cd analysis/baselines && npm install && cd ../..
    uv run python analysis/cytoscape.py run
    uv run python analysis/cytoscape.py scale
    uv run python analysis/cytoscape.py analyse > docs/cytoscape/tables.md
"""

from __future__ import annotations

import csv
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
OUT = ROOT / "docs" / "cytoscape"
LAYOUTS = ("gd-cytoscape", "gd-cytoscape-mindmap", "fcose", "cose-bilkent")
REFERENCE = ("gd_diagram", "gd_mindmap")  # the Python package, from docs/sized/
SCALE = ("gd-cytoscape-points", "fcose-points")

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def _write(rows: list[dict[str, Any]], name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


@app.command(help="The extension, fcose and cose-bilkent on the sized corpus (docs/cytoscape/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 5,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(12, sized.CPUS),
    limit: Annotated[int, typer.Option(help="only the first N graphs (a quick check)")] = 0,
) -> None:
    work = []
    for entry in sg.corpus()[: limit or None]:
        n, edges = sg.load_edges(entry["name"])
        size = sized.boxes(entry["name"], n).round(3).tolist()
        for algo in LAYOUTS:
            for seed in range(seeds):
                work.append({"id": f"{entry['name']}|{algo}|{seed}", "graph": entry["name"], "n": n,
                             "edges": edges, "algo": algo, "seed": seed, "boxes": size})  # fmt: skip
    typer.echo(f"{len(work)} runs")
    t0 = time.perf_counter()
    results = {r["id"]: r for r in sg.run_js(work, jobs)}
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(sized.measure, [(j, results[j["id"]]) for j in work], chunksize=32))
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    _write(rows, "runs.csv")
    elapsed = time.perf_counter() - t0
    typer.echo(f"wrote {OUT / 'runs.csv'} ({len(rows)} runs, {len(errors)} errors) in {elapsed:.0f} s")


def _scale_measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    from graph_draw.metrics import count_crossings

    job, result = item
    n, edges = tsnet.load_edges(job["graph"])
    row: dict[str, Any] = {"graph": job["graph"], "vertices": n, "edges": len(edges), "algo": job["algo"]}
    if "error" in result:
        return row | {"error": result["error"]}
    pos = np.array(result["pos"], dtype=float)
    row["seconds"] = round(result["seconds"], 4)
    row["crossings"] = count_crossings(pos, edges)
    row["stress"] = round(tsnet.normalised_stress(pos, tsnet.distances(n, edges)), 5)
    return row


@app.command(help="Time and quality on the 20 tsNET graphs, 30 px nodes (docs/cytoscape/scale.csv).")
def scale(jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = 4) -> None:
    work = []
    for name in tsnet.GRAPHS:
        n, edges = tsnet.load_edges(name)
        for algo in SCALE:
            # Cytoscape.js's default node is 30 x 30 px: boxes of 30/72 in.
            work.append({"id": f"{name}|{algo}", "graph": name, "n": n, "edges": edges.tolist(),
                         "algo": algo.removesuffix("-points"), "seed": 0,
                         "boxes": [[30 / 72, 30 / 72]] * n, "label": algo})  # fmt: skip
    results = {r["id"]: r for r in sg.run_js(work, jobs)}
    with ProcessPoolExecutor(min(jobs, 8), mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(_scale_measure, [(dict(j, algo=j["label"]), results[j["id"]]) for j in work]))
    _write(rows, "scale.csv")
    typer.echo(f"wrote {OUT / 'scale.csv'} ({len(rows)} runs)")


def _means() -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, dict[str, Any]]]:
    raw: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    info: dict[str, dict[str, Any]] = {}
    files = [OUT / "runs.csv", *sorted(sized.OUT.glob("runs*.csv"))]
    for path in files:
        keep = LAYOUTS if path.parent == OUT else REFERENCE
        with open(path) as fh:
            for row in csv.DictReader(fh):
                if row["algo"] in keep and not row.get("error"):
                    raw[row["graph"], row["algo"]].append(row)
                    info[row["graph"]] = {"group": row["group"], "vertices": int(row["vertices"])}
    out: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    for (g, algo), rows in raw.items():
        out[g][algo] = {m: statistics.fmean(float(r[m]) for r in rows) for m in [*sized.METRICS, "seconds"]}
    return out, info


@app.command(help="The tables in docs/cytoscape/README.md.")
def analyse() -> None:
    means, info = _means()
    algos = [*LAYOUTS, *REFERENCE]
    groups = {
        "all graphs": list(means),
        "Rome graphs": [g for g in means if info[g]["group"] == "rome"],
        "trees": [g for g in means if info[g]["group"] == "tree"],
        "classic graphs": [g for g in means if info[g]["group"] == "classic"],
    }
    for title, graphs in groups.items():
        typer.echo(f"\n## {title} ({len(graphs)}): diagram scores, regret against the best per graph\n")
        sized.regret(means, graphs, sized.DIAGRAM, algos)
        typer.echo(f"\n{title}: all scores\n")
        sized.regret(means, graphs, list(sized.METRICS), algos)
        typer.echo(f"\n{title}: medians\n")
        typer.echo("| layout | crossings | area | edges through boxes | gap_cv | median ms |")
        typer.echo("|---|---:|---:|---:|---:|---:|")
        for algo in algos:
            vals = [means[g][algo] for g in graphs if algo in means[g]]
            med = {m: statistics.median(v[m] for v in vals) for m in [*sized.DIAGRAM, "seconds"]}
            typer.echo(f"| {algo} | {med['crossings']:.1f} | {med['area']:.1f} | {med['edge_node']:.1f} | "
                       f"{med['gap_cv']:.2f} | {1000 * med['seconds']:.1f} |")  # fmt: skip
    rome = groups["Rome graphs"]
    for lo, hi in sized.BANDS:
        graphs = [g for g in rome if lo <= info[g]["vertices"] <= hi]
        typer.echo(f"\n## Rome graphs, {lo}-{hi} vertices ({len(graphs)}): diagram scores\n")
        sized.regret(means, graphs, sized.DIAGRAM, algos)
    typer.echo("\n## Paired comparisons")
    for title, graphs, me, other in (
        ("Rome graphs", rome, "gd-cytoscape", "fcose"),
        ("Rome graphs", rome, "gd-cytoscape", "cose-bilkent"),
        ("Rome graphs", rome, "gd-cytoscape", "gd_diagram"),
        ("trees", groups["trees"], "gd-cytoscape-mindmap", "cose-bilkent"),
        ("trees", groups["trees"], "gd-cytoscape-mindmap", "gd_mindmap"),
    ):
        typer.echo(f"\n{title}:")
        sized.paired(means, graphs, me, other)
    path = OUT / "scale.csv"
    if path.exists():
        typer.echo("\n## Larger graphs: the tsNET benchmark, 30 px nodes, one seed\n")
        rows: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
        with open(path) as fh:
            for r in csv.DictReader(fh):
                rows[r["graph"]][r["algo"]] = r
        typer.echo("| Graph | Vertices | graph-draw s | fcose s | graph-draw crossings | fcose crossings | "
                   "graph-draw stress | fcose stress |")  # fmt: skip
        typer.echo("|---|---:|---:|---:|---:|---:|---:|---:|")
        for g in tsnet.GRAPHS:
            a, b = rows[g].get("gd-cytoscape-points", {}), rows[g].get("fcose-points", {})
            cell = lambda r, k, f: f.format(float(r[k])) if r.get(k) else r.get("error", "—")[:20]  # noqa: E731
            typer.echo(f"| {g} | {a.get('vertices', '')} | {cell(a, 'seconds', '{:.2f}')} | "
                       f"{cell(b, 'seconds', '{:.2f}')} | {cell(a, 'crossings', '{:,.0f}')} | "
                       f"{cell(b, 'crossings', '{:,.0f}')} | {cell(a, 'stress', '{:.3f}')} | "
                       f"{cell(b, 'stress', '{:.3f}')} |")  # fmt: skip


if __name__ == "__main__":
    app()
