"""graph-draw's Graphviz engine against neato, sfdp, fdp and dot (research program 5.6).

The engine (graphviz/, `-Kgraphdraw`) runs the Rust core inside Graphviz. This study runs every
layout through Graphviz's own command line and scores the drawing Graphviz writes (-Tjson):
node boxes as Graphviz sized them from their labels, and edges as the splines it drew.

diagrams  the sized study's 285 graphs (225 Rome, 40 trees, 20 classic graphs) with box
          nodes labelled as long as that study's boxes, 3 seeds. Layouts: graphdraw (diagram
          preset; the mindmap preset on trees too), neato as it comes (overlaps allowed) and
          with overlap=prism (what users set for labelled nodes), sfdp the same two ways,
          fdp as it comes (it removes overlaps), and dot, Graphviz's layered layout.
scale     the 20 tsNET graphs (72-7,000 vertices), small fixed boxes, 1 seed: time,
          crossings and stress for graphdraw, sfdp and neato.

    cd graphviz && make install GRAPHVIZ=... && cd ..
    uv run python analysis/graphviz.py run --graphviz PREFIX
    uv run python analysis/graphviz.py scale --graphviz PREFIX
    uv run python analysis/graphviz.py analyse > docs/graphviz/tables.md
"""

from __future__ import annotations

import csv
import itertools
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mermaid as mm
import sized
import smallgraphs as sg
import tsnet

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "graphviz"
# layout -> (command, extra arguments); "{seed}" is replaced
LAYOUTS: dict[str, tuple[str, list[str]]] = {
    "graphdraw": ("dot", ["-Kgraphdraw", "-Gstart={seed}"]),
    "graphdraw-mindmap": ("dot", ["-Kgraphdraw", "-Ggd_preset=mindmap", "-Gstart={seed}"]),
    "neato": ("neato", ["-Gstart={seed}"]),
    "neato-prism": ("neato", ["-Goverlap=prism", "-Gstart={seed}"]),
    "sfdp": ("sfdp", ["-Gstart={seed}"]),
    "sfdp-prism": ("sfdp", ["-Goverlap=prism", "-Gstart={seed}"]),
    "fdp": ("fdp", ["-Gstart={seed}"]),
    "dot": ("dot", []),
}
TREES_ONLY = {"graphdraw-mindmap"}
DETERMINISTIC = {"dot"}
SCALE = ("graphdraw", "sfdp", "neato")
DEFAULT_GRAPHVIZ = Path.home() / ".local" / "opt" / "graphviz-16.1.2"

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def dot_text(name: str, n: int, edges: list[list[int]]) -> str:
    labels = mm._labels(name, n)
    lines = ["graph G {", '  node [shape=box, fontname="Helvetica"];']
    lines += [f'  n{i} [label="{labels[i]}"];' for i in range(n)]
    lines += [f"  n{a} -- n{b};" for a, b in edges]
    return "\n".join(lines) + "\n}\n"


def _bezier(points: list[tuple[float, ...]], per: int = 8) -> np.ndarray:
    """A Graphviz spline (1 + 3k control points) as a polyline."""
    p = np.array(points, dtype=float)
    if len(p) < 4 or (len(p) - 1) % 3:
        return p
    t = np.linspace(0, 1, per + 1)[:, None]
    out = [p[:1]]
    for k in range(0, len(p) - 1, 3):
        a, b, c, d = p[k], p[k + 1], p[k + 2], p[k + 3]
        seg = (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t**2 * c + t**3 * d
        out.append(seg[1:])
    return np.concatenate(out)


def _dense(poly: np.ndarray, step: float = 1.0) -> list[list[float]]:
    """The polyline resampled every `step` pt, so the edges-through-boxes score, which tests an
    edge's points, sees every box the edge crosses."""
    out = [poly[:1]]
    for a, b in itertools.pairwise(poly):
        k = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        out.append(a + (b - a) * np.linspace(0, 1, k + 1)[1:, None])
    return np.concatenate(out).tolist()


def geometry(drawing: dict[str, Any]) -> dict[str, Any]:
    """Node boxes (top-left corner, size) and edge polylines from Graphviz's -Tjson."""
    nodes = []
    for o in drawing.get("objects", []):
        if "pos" in o:
            x, y = map(float, o["pos"].split(","))
            w, h = 72 * float(o["width"]), 72 * float(o["height"])
            nodes.append([x - w / 2, y - h / 2, w, h])
    edges = []
    for e in drawing.get("edges", []):
        if not e.get("pos"):
            continue
        for spline in e["pos"].split(";"):
            pts = [tuple(map(float, tok.split(","))) for tok in spline.split() if tok[:2] not in ("e,", "s,")]
            if len(pts) >= 2:
                edges.append(_dense(_bezier(pts)))
    return {"nodes": nodes, "labels": [], "edges": edges}


def _env(prefix: Path) -> dict[str, str]:
    return os.environ | {"PATH": f"{prefix / 'bin'}:{os.environ['PATH']}"}


def _draw(job: dict[str, Any]) -> dict[str, Any]:
    command, args = LAYOUTS[job["algo"]]
    argv = [str(Path(job["prefix"]) / "bin" / command), "-Tjson", *(a.format(seed=job["seed"]) for a in args)]
    t0 = time.perf_counter()
    try:
        done = subprocess.run(argv, input=job["text"], capture_output=True, text=True, timeout=job["timeout"])
    except subprocess.TimeoutExpired:
        return {"error": f"timeout after {job['timeout']} s"}
    seconds = time.perf_counter() - t0
    if done.returncode != 0 or not done.stdout.strip():
        return {"error": (done.stderr.strip().splitlines() or ["no output"])[-1][:200]}
    return {"seconds": seconds, "drawing": json.loads(done.stdout)}


def _diagram(job: dict[str, Any]) -> dict[str, Any]:
    row = {k: job[k] for k in ("graph", "group", "vertices", "algo", "seed")}
    result = _draw(job)
    if "error" in result:
        return row | {"error": result["error"]}
    try:
        scores = mm.score(geometry(result["drawing"]), "")
    except Exception as e:  # record and go on
        return row | {"error": f"{type(e).__name__}: {e}"}
    scores.pop("flow", None)
    return (
        row
        | {k: round(v, 5) if isinstance(v, float) else v for k, v in scores.items()}
        | {"seconds": round(result["seconds"], 5)}
    )


def _write(rows: list[dict[str, Any]], name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


@app.command(help="Every layout on the sized corpus, through Graphviz (docs/graphviz/runs.csv).")
def run(
    graphviz: Annotated[
        Path, typer.Option(help="Graphviz prefix with the graphdraw plugin")
    ] = DEFAULT_GRAPHVIZ,
    seeds: Annotated[int, typer.Option(min=1)] = 3,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(12, sized.CPUS),
    limit: Annotated[int, typer.Option(help="only every Nth graph (a quick check)")] = 1,
) -> None:
    work = []
    for entry in sg.corpus()[::limit]:
        n, edges = sg.load_edges(entry["name"])
        text = dot_text(entry["name"], n, edges)
        for algo in LAYOUTS:
            if algo in TREES_ONLY and entry["group"] != "tree":
                continue
            for seed in range(1 if algo in DETERMINISTIC else seeds):
                job = {"graph": entry["name"], "group": entry["group"], "vertices": n, "algo": algo}
                work.append(job | {"seed": seed, "text": text, "prefix": str(graphviz), "timeout": 300})
    typer.echo(f"{len(work)} layouts")
    t0 = time.perf_counter()
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(_diagram, work, chunksize=4))
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    _write(rows, "runs.csv")
    typer.echo(
        f"wrote {OUT / 'runs.csv'} ({len(rows)} rows, {len(errors)} errors) "
        f"in {time.perf_counter() - t0:.0f} s"
    )


def _scale_one(job: dict[str, Any]) -> dict[str, Any]:
    from graph_draw.metrics import count_crossings

    row: dict[str, Any] = {
        "graph": job["graph"],
        "vertices": job["vertices"],
        "edges": job["m"],
        "algo": job["algo"],
    }
    result = _draw(job)
    if "error" in result:
        return row | {"error": result["error"]}
    pos = np.zeros((job["vertices"], 2))
    for o in result["drawing"].get("objects", []):
        if "pos" in o:
            pos[int(o["name"][1:])] = list(map(float, o["pos"].split(",")))
    n, edges = tsnet.load_edges(job["graph"])
    row["seconds"] = round(result["seconds"], 3)
    row["crossings"] = count_crossings(pos, edges)
    row["stress"] = round(tsnet.normalised_stress(pos, tsnet.distances(n, edges)), 5)
    return row


@app.command(help="Time and quality on the 20 tsNET graphs (docs/graphviz/scale.csv).")
def scale(
    graphviz: Annotated[
        Path, typer.Option(help="Graphviz prefix with the graphdraw plugin")
    ] = DEFAULT_GRAPHVIZ,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = 4,
    timeout: Annotated[int, typer.Option(help="seconds per layout")] = 900,
) -> None:
    work = []
    for name in tsnet.GRAPHS:
        n, edges = tsnet.load_edges(name)
        lines = ["graph G {", '  node [shape=box, label="", width=0.3, height=0.3, fixedsize=true];']
        lines += [f"  n{i};" for i in range(n)]
        lines += [f"  n{a} -- n{b};" for a, b in edges.tolist()]
        text = "\n".join(lines) + "\n}\n"
        for algo in SCALE:
            work.append({"graph": name, "vertices": n, "m": len(edges), "algo": algo, "seed": 0, "text": text,
                         "prefix": str(graphviz), "timeout": timeout})  # fmt: skip
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(_scale_one, work))
    _write(rows, "scale.csv")
    typer.echo(f"wrote {OUT / 'scale.csv'} ({len(rows)} rows)")


def _means() -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, dict[str, Any]], dict[str, int]]:
    raw: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    info: dict[str, dict[str, Any]] = {}
    errors: dict[str, int] = defaultdict(int)
    with open(OUT / "runs.csv") as fh:
        for r in csv.DictReader(fh):
            info[r["graph"]] = {"group": r["group"], "vertices": int(r["vertices"])}
            if r.get("error"):
                errors[r["algo"]] += 1
                continue
            raw[r["graph"], r["algo"]].append(r)
    means: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    for (g, algo), rows in raw.items():
        means[g][algo] = {m: float(np.mean([float(r[m]) for r in rows])) for m in [*mm.DIAGRAM, "seconds"]}
    return means, info, errors


@app.command(help="The tables in docs/graphviz/README.md.")
def analyse() -> None:
    means, info, errors = _means()
    algos = tuple(a for a in LAYOUTS if a not in TREES_ONLY)
    if errors:
        typer.echo("## Failed layouts\n")
        for a, k in sorted(errors.items()):
            typer.echo(f"- {a}: {k}")
    groups = {
        "all graphs": list(means),
        "Rome graphs": [g for g in means if info[g]["group"] == "rome"],
        "trees": [g for g in means if info[g]["group"] == "tree"],
        "classic graphs": [g for g in means if info[g]["group"] == "classic"],
    }
    for title, graphs in groups.items():
        lay = (*algos, "graphdraw-mindmap") if title == "trees" else algos
        typer.echo(f"\n## {title}: diagram scores, regret against the best per graph\n")
        mm.regret(means, graphs, mm.DIAGRAM, lay)
        typer.echo(f"\n{title}: medians\n")
        mm.medians(means, graphs, lay)
    for lo, hi in sized.BANDS:
        graphs = [g for g in groups["Rome graphs"] if lo <= info[g]["vertices"] <= hi]
        typer.echo(f"\n## Rome graphs, {lo}-{hi} vertices: diagram scores\n")
        mm.regret(means, graphs, mm.DIAGRAM, algos)
    typer.echo("\n## Paired comparisons")
    for title, me, others in (
        ("Rome graphs", "graphdraw", ("neato-prism", "sfdp-prism", "fdp", "dot")),
        ("trees", "graphdraw-mindmap", ("neato-prism", "sfdp-prism", "dot")),
        ("classic graphs", "graphdraw", ("neato-prism", "sfdp-prism")),
    ):
        for other in others:
            typer.echo(f"\n{title}:")
            mm.paired(means, groups[title], me, other)
    path = OUT / "scale.csv"
    if path.exists():
        typer.echo("\n## Larger graphs: the tsNET benchmark, 0.3 in boxes, one seed\n")
        rows: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
        with open(path) as fh:
            for r in csv.DictReader(fh):
                rows[r["graph"]][r["algo"]] = r
        head = " | ".join(f"{a} {k}" for k in ("s", "crossings", "stress") for a in SCALE)
        typer.echo(f"| Graph | Vertices | {head} |")
        typer.echo("|---|---:|" + "---:|" * (3 * len(SCALE)))
        fmt = {"seconds": "{:.2f}", "crossings": "{:,.0f}", "stress": "{:.3f}"}
        for g in tsnet.GRAPHS:
            cells = []
            for k in ("seconds", "crossings", "stress"):
                for a in SCALE:
                    r = rows[g].get(a, {})
                    cells.append(fmt[k].format(float(r[k])) if r.get(k) else r.get("error", "—")[:24])
            v = next((r["vertices"] for r in rows[g].values()), "")
            typer.echo(f"| {g} | {v} | " + " | ".join(cells) + " |")


@app.command(help="SVG drawings of chosen graphs with each layout (docs/graphviz/pictures/).")
def pictures(
    graphviz: Annotated[
        Path, typer.Option(help="Graphviz prefix with the graphdraw plugin")
    ] = DEFAULT_GRAPHVIZ,
    names: Annotated[
        str, typer.Option(help="comma-separated graph names")
    ] = "rome/grafo1437_52,tree/tree_40_2",
) -> None:
    out = OUT / "pictures"
    out.mkdir(parents=True, exist_ok=True)
    for name in names.split(","):
        n, edges = sg.load_edges(name)
        text = dot_text(name, n, edges)
        for algo in (
            "graphdraw",
            "neato-prism",
            "sfdp-prism",
            "dot",
            *(["graphdraw-mindmap"] if "tree" in name else []),
        ):
            command, args = LAYOUTS[algo]
            argv = [str(graphviz / "bin" / command), "-Tsvg", *(a.format(seed=0) for a in args)]
            svg = subprocess.run(argv, input=text, capture_output=True, text=True, check=True).stdout
            path = out / f"{name.replace('/', '_')}--{algo}.svg"
            path.write_text(svg)
            typer.echo(f"wrote {path}")


if __name__ == "__main__":
    app()
