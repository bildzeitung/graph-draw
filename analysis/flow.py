"""Flow: how well drawings of directed graphs share a direction (research program 5.2, directed input).

Scores drawings with graph_draw.metrics.flow, which doesn't depend on the drawing's rotation:
coherence R (the length of the arcs' mean unit vector, tail to head), the share of arcs against
the predominant direction, and that share less what Eades, Lin and Smyth's feedback-arc-set
heuristic leaves. Beside them, for comparison with the Mermaid study: progress along the
diagram's declared direction (top to bottom), the old share of arcs pointing down, the drift
between the two directions, and the diagram scores (analysis/mermaid.py's score).

Graphs:
  dag      the sized study's 225 Rome and 20 classic graphs, each edge pointed by a random vertex
           order (a DAG, so no arc need point back)
  cyclic   the same graphs, each edge pointed at random (cycles, so some arcs must point back)
  tree     the 40 trees, arcs from the centre outward (a hierarchy)
  docs     Mermaid's documentation examples with arrows and a declared direction, 4 nodes or more

Layouts: through Mermaid in headless Chrome (analysis/baselines/mermaid.mjs) dagre, elk,
layered and elk.stress, which follow direction except elk.stress, graph-draw (undirected), and
graph-draw with the core's directed settings (DIRECTED, DIRECTED_LIGHT; flow_angle from the
diagram's direction); through native Graphviz dot (directed), neato and sfdp with overlap=prism
(undirected), and graph-draw's engine (-Kgraphdraw) with the directed settings.

    uv run python analysis/flow.py run
    uv run python analysis/flow.py analyse > docs/flow/tables.md
"""

from __future__ import annotations

import csv
import json
import math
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

import importlib.util

import mermaid as mm
import sized
import smallgraphs as sg

from graph_draw.metrics.flow import drift, feedback_share, flow


def _study(name: str) -> Any:
    """Another study's module, by path (analysis/graphviz.py shadows the graphviz package)."""
    spec = importlib.util.spec_from_file_location(
        f"{name}_study", Path(__file__).resolve().parent / f"{name}.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gv = _study("graphviz")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "flow"
# The core's directed settings (a prototype): edge struts tilted towards the flow, a one-sided
# gap along it, and box repulsion with ellipse cores 1.25 times the box's corners.
DIRECTED = {"flow_tilt": 2.0, "flow_gap": 16.0, "box_repulsion": 1.0, "box_repulsion_scale": 1.25}
DIRECTED_LIGHT = DIRECTED | {"flow_tilt": 1.0, "flow_gap": 4.0}
# label: (registered Mermaid layout, graph-draw settings or None)
MERMAID_LAYOUTS: dict[str, tuple[str, dict[str, float] | None]] = {
    "graph-draw": ("graph-draw", None),
    "graph-draw.directed": ("graph-draw", DIRECTED),
    "graph-draw.directed-light": ("graph-draw", DIRECTED_LIGHT),
    **{name: (name, None) for name in ("dagre", "elk", "layered", "elk.stress")},
}


def _gd_settings(settings: dict[str, float]) -> str:
    # flow_angle 270: top to bottom in Graphviz's coordinates, y up; braces doubled for format()
    text = json.dumps(settings | {"flow_angle": 270.0})
    return "-Ggd_settings=" + text.replace("{", "{{").replace("}", "}}")


GRAPHVIZ_LAYOUTS = {
    "dot": ("dot", []),
    "graphdraw.directed": ("dot", ["-Kgraphdraw", "-Gstart=0", _gd_settings(DIRECTED)]),
    "graphdraw.directed-light": ("dot", ["-Kgraphdraw", "-Gstart=0", _gd_settings(DIRECTED_LIGHT)]),
    "neato-prism": ("neato", ["-Goverlap=prism", "-Gstart=0"]),
    "sfdp-prism": ("sfdp", ["-Goverlap=prism", "-Gstart=0"]),
}
LAYOUTS = (*MERMAID_LAYOUTS, *GRAPHVIZ_LAYOUTS)
DOWN = (0.0, 1.0)  # top to bottom, with y growing down as in SVG

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


# ---------------------------------------------------------------- graphs


def orient(name: str, n: int, edges: list[list[int]], how: str) -> list[list[int]]:
    """Arcs: 'dag' by a random vertex order, 'cyclic' each edge at random, 'tree' from the centre."""
    rng = np.random.default_rng(zlib.crc32(f"{name}|{how}".encode()))
    if how == "dag":
        rank = rng.permutation(n)
        return [[a, b] if rank[a] < rank[b] else [b, a] for a, b in edges]
    if how == "cyclic":
        return [[a, b] if rng.random() < 0.5 else [b, a] for a, b in edges]
    if how == "tree":
        import networkx as nx

        g = nx.Graph(edges)
        root = min(nx.center(g))
        return [list(e) for e in nx.bfs_edges(g, root)]
    raise ValueError(how)


def mermaid_text(n: int, arcs: list[list[int]], labels: list[str]) -> str:
    lines = ["flowchart TD"]
    lines += [f'  n{i}["{labels[i]}"]' for i in range(n)]
    lines += [f"  n{a} --> n{b}" for a, b in arcs]
    return "\n".join(lines) + "\n"


def dot_text(n: int, arcs: list[list[int]], labels: list[str]) -> str:
    lines = ["digraph G {", '  node [shape=box, fontname="Helvetica"];']
    lines += [f'  n{i} [label="{labels[i]}"];' for i in range(n)]
    lines += [f"  n{a} -> n{b};" for a, b in arcs]
    return "\n".join(lines) + "\n}\n"


def graphs() -> list[dict[str, Any]]:
    """Every graph of the study: name, group, orientation, n, arcs (None: read from the drawing)."""
    out = []
    for entry in sg.corpus():
        n, edges = sg.load_edges(entry["name"])
        labels = mm._labels(entry["name"], n)
        hows = ("tree",) if entry["group"] == "tree" else ("dag", "cyclic")
        for how in hows:
            arcs = orient(entry["name"], n, edges, how)
            out.append({
                "name": f"{entry['name']}|{how}", "group": entry["group"], "orientation": how, "n": n,
                "arcs": arcs, "mermaid": mermaid_text(n, arcs, labels), "dot": dot_text(n, arcs, labels),
            })  # fmt: skip
    for d in mm.diagrams():
        if d["group"] != "docs" or d["kind"] == "mindmap" or not mm._direction(d["text"]):
            continue
        out.append({"name": d["name"], "group": "docs", "orientation": d["kind"], "n": None, "arcs": None,
                    "mermaid": d["text"], "dot": None, "direction": mm._direction(d["text"])})  # fmt: skip
    return out


# ---------------------------------------------------------------- scores


def _arcs_from_drawing(result: dict[str, Any]) -> list[list[int]]:
    """Each drawn edge's tail and head: the boxes nearest its first and last points."""
    nodes = np.array(result["nodes"], dtype=float).reshape(-1, 4)
    arcs = []
    for e in result["edges"]:
        p = np.array(e, dtype=float)
        if len(p) < 2 or not np.isfinite(p).all():
            continue
        a = int(np.argmin(mm._box_distance(p[0], nodes)))
        b = int(np.argmin(mm._box_distance(p[-1], nodes)))
        arcs.append([a, b])
    return arcs


def flow_scores(
    centres: np.ndarray, arcs: list[list[int]], direction: tuple[float, float]
) -> dict[str, float]:
    a = np.array(arcs, dtype=np.int64).reshape(-1, 2)
    f = flow(centres, a)
    d = np.array(direction) / math.hypot(*direction)
    vec = centres[a[:, 1]] - centres[a[:, 0]]
    length = np.hypot(vec[:, 0], vec[:, 1])
    keep = length > 1e-9
    along = (vec[keep] @ d) / length[keep]
    fas = feedback_share(len(centres), a)
    return {
        "arcs": f.arcs,
        "coherence": f.coherence,
        "backward": f.backward,
        "heuristic": fas,
        "excess": f.backward - fas,
        "progress": float(along.mean()) if len(along) else 0.0,
        "down_share": float((vec[keep] @ d > 1.0).mean()) if keep.any() else 0.0,
        "drift_deg": math.degrees(drift(f.direction, math.atan2(d[1], d[0])))
        if f.coherence > 0
        else math.nan,
    }


def _graphviz(job: dict[str, Any]) -> dict[str, Any]:
    command, args = GRAPHVIZ_LAYOUTS[job["algo"]]
    gv.LAYOUTS[job["algo"]] = (command, args)  # _draw looks the layout up by name
    out = gv._draw({"algo": job["algo"], "prefix": job["prefix"], "seed": 0, "text": job["text"],
                    "timeout": 300})  # fmt: skip
    if "error" in out:
        return out
    geo = gv.geometry(out["drawing"])
    # y up in Graphviz: flip it, so top to bottom is +y as in Mermaid's SVG
    geo["nodes"] = [[x, -y - h, w, h] for x, y, w, h in geo["nodes"]]
    geo["edges"] = [[[x, -y] for x, y in e] for e in geo["edges"]]
    return {"seconds": out["seconds"], **geo}


def _measure(item: tuple[dict[str, Any], str, dict[str, Any]]) -> dict[str, Any]:
    d, algo, result = item
    row: dict[str, Any] = {
        "graph": d["name"],
        "group": d["group"],
        "orientation": d["orientation"],
        "algo": algo,
    }
    if "error" in result:
        return row | {"error": str(result["error"]).splitlines()[0][:200]}
    try:
        nodes = np.array(result["nodes"], dtype=float).reshape(-1, 4)
        centres = nodes[:, :2] + nodes[:, 2:] / 2
        if d["arcs"] is not None and len(nodes) == d["n"]:
            arcs = d["arcs"]
        elif d["arcs"] is not None:
            raise ValueError(f"{len(nodes)} boxes drawn for {d['n']} nodes")
        else:
            arcs = _arcs_from_drawing(result)
        if len(nodes) < 4 or not arcs:
            return row | {"error": "fewer than 4 nodes"}
        scores = flow_scores(centres, arcs, d.get("direction", DOWN))
        diagram = mm.score(result, "")
        scores |= {k: diagram[k] for k in mm.DIAGRAM}
        row |= {"nodes": len(nodes)} | {
            k: round(v, 5) if isinstance(v, float) else v for k, v in scores.items()
        }
        row["seconds"] = round(result["seconds"], 5)
    except Exception as e:  # record and go on
        row["error"] = f"{type(e).__name__}: {e}"
    return row


def _angle(d: dict[str, Any]) -> float:
    """The diagram's declared direction as graph-draw's flow_angle: in SVG coordinates (y down),
    degrees counter-clockwise from +x as the core reads them, so top to bottom is 90."""
    dx, dy = d.get("direction", DOWN)
    return math.degrees(math.atan2(dy, dx)) % 360


@app.command(help="Draw every graph with every layout and score it (docs/flow/runs.csv).")
def run(
    procs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = 6,
    limit: Annotated[int, typer.Option(help="only every Nth graph (a quick check)")] = 1,
    graphviz: Annotated[Path, typer.Option(help="Graphviz prefix")] = gv.DEFAULT_GRAPHVIZ,
) -> None:
    gs = graphs()[::limit]
    byname = {d["name"]: d for d in gs}
    work: list[dict[str, Any]] = [
        {"id": f"{d['name']}|{label}", "text": d["mermaid"], "layout": layout, "label": label}
        | ({"config": {"graphDraw": {"settings": settings | {"flow_angle": _angle(d)}}}} if settings else {})
        for d in gs
        for label, (layout, settings) in MERMAID_LAYOUTS.items()
    ]
    gwork = [{"graph": d["name"], "algo": a, "text": d["dot"], "prefix": str(graphviz)}
             for d in gs if d["dot"] for a in GRAPHVIZ_LAYOUTS]  # fmt: skip
    typer.echo(f"{len(gs)} graphs, {len(work)} Mermaid renders, {len(gwork)} Graphviz layouts")
    t0 = time.perf_counter()
    results = {r["id"]: r for r in mm.render(work, procs)}
    items = [(byname[w["id"].rsplit("|", 1)[0]], w["label"], results.get(w["id"], {"error": "no result"}))
             for w in work]  # fmt: skip
    with ProcessPoolExecutor(min(12, sized.CPUS)) as pool:
        items += [
            (byname[g["graph"]], g["algo"], r) for g, r in zip(gwork, pool.map(_graphviz, gwork), strict=True)
        ]
    with ProcessPoolExecutor(min(12, sized.CPUS), mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(_measure, items, chunksize=8))
    errors = [r for r in rows if "error" in r and r["error"] != "fewer than 4 nodes"]
    for r in errors[:15]:
        typer.echo(f"error: {r['graph']} {r['algo']}: {r['error']}")
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / "runs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    typer.echo(
        f"wrote {OUT / 'runs.csv'} ({len(rows)} rows, {len(errors)} errors) "
        f"in {time.perf_counter() - t0:.0f} s"
    )


# ---------------------------------------------------------------- tables

COLUMNS = [
    ("coherence", "{:.2f}"),
    ("backward", "{:.0%}"),
    ("excess", "{:+.0%}"),
    ("progress", "{:.2f}"),
    ("down_share", "{:.0%}"),
    ("drift_deg", "{:.0f}°"),
    ("crossings", "{:.0f}"),
    ("edge_node", "{:.0f}"),
    ("overlaps", "{:.0f}"),
]


def _load() -> list[dict[str, Any]]:
    with open(OUT / "runs.csv") as fh:
        return [r for r in csv.DictReader(fh) if not r.get("error")]


def _table(rows: list[dict[str, Any]], title: str) -> None:
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by[r["algo"]].append(r)
    graphs_ = {r["graph"] for r in rows}
    fas = _median(rows, "heuristic", "{:.0%}")
    print(f"## {title}\n\n{len(graphs_)} graphs; medians; the heuristic's backward share {fas}\n")
    print("| layout | " + " | ".join(c for c, _ in COLUMNS) + " |")
    print("|---|" + "---:|" * len(COLUMNS))
    order = sorted(by, key=lambda a: -statistics.median(float(r["coherence"]) for r in by[a]))
    for algo in order:
        print(f"| {algo} | " + " | ".join(_median(by[algo], c, f) for c, f in COLUMNS) + " |")
    print()


def _median(rows: list[dict[str, Any]], col: str, fmt: str) -> str:
    vals = [float(r[col]) for r in rows if r.get(col) not in (None, "") and not math.isnan(float(r[col]))]
    if not vals:
        return "—"
    # take the median per graph first (one row per layout and graph here), then over graphs
    return fmt.format(statistics.median(vals))


@app.command(help="The tables in docs/flow/README.md.")
def analyse() -> None:
    rows = _load()
    print("Columns: coherence R (0-1, higher better); backward, the share of arcs not forward along the")
    print("drawing's best axis; excess, that share less the feedback-arc-set heuristic's; progress, the")
    print("mean cosine of the arcs with top to bottom; down_share, the share pointing down by more than 1")
    print("unit (the Mermaid study's flow); drift, the angle between the predominant direction and top to")
    print("bottom; then the diagram scores (crossings, edges through boxes, overlapping box pairs).\n")
    for title, keep in (
        ("Rome graphs as DAGs", lambda r: r["group"] == "rome" and r["orientation"] == "dag"),
        (
            "Rome graphs with random arcs (cycles)",
            lambda r: r["group"] == "rome" and r["orientation"] == "cyclic",
        ),
        ("classic graphs as DAGs", lambda r: r["group"] == "classic" and r["orientation"] == "dag"),
        (
            "classic graphs with random arcs",
            lambda r: r["group"] == "classic" and r["orientation"] == "cyclic",
        ),
        ("trees, arcs from the centre", lambda r: r["group"] == "tree"),
        ("Mermaid's directed examples", lambda r: r["group"] == "docs"),
    ):
        _table([r for r in rows if keep(r)], title)
    print("## Agreement between the measures\n")
    print("Spearman correlation over every drawing of the Rome DAGs and Mermaid's examples:\n")
    from scipy.stats import spearmanr

    pick = [
        r
        for r in rows
        if (r["group"] in ("rome", "docs") and r["orientation"] in ("dag",)) or r["group"] == "docs"
    ]
    cols = ["coherence", "backward", "progress", "down_share"]
    print("| | " + " | ".join(cols) + " |")
    print("|---|" + "---:|" * len(cols))
    data = {c: np.array([float(r[c]) for r in pick]) for c in cols}
    for a in cols:
        print(f"| {a} | " + " | ".join(f"{spearmanr(data[a], data[b]).statistic:.2f}" for b in cols) + " |")
    print()
    print(json.dumps({"drawings": len(pick)}))


if __name__ == "__main__":
    app()
