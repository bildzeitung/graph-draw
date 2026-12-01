"""graph-draw's Typst package against Graphviz in Typst (research program 5.4).

The package (typst/graph-draw/) runs the Rust core as a Typst plugin. Typst's other automatic
graph layouts all run Graphviz compiled to WebAssembly: diagraph, and diagraph-layout, which
autograph draws with Fletcher. This study lays out each graph inside Typst both ways, with
every node a box measured by Typst from its label, and scores what each would draw.

run       the sized study's 285 graphs (225 Rome, 40 trees, 20 classic graphs) with box nodes
          labelled as in the Graphviz and Mermaid studies, 3 seeds. Layouts: graph-draw
          (diagram preset, also with 1 restart instead of 8 for speed; the mindmap preset on
          trees too) through the package's layout(), and
          through diagraph-layout neato and sfdp as they come and with overlap=false (no
          overlapping boxes), fdp, and dot. Edges: straight and clipped at the boxes for
          graph-draw, as the package draws them; Graphviz's own edges for the others.
          Times are typst compile times less that of the same document without a layout.
scale     the 20 tsNET graphs (72-4,941 vertices) with 0.3 in boxes, 1 seed: compile time,
          crossings and stress for graph-draw, sfdp and neato.

    cd typst && make && cd ..
    uv run python analysis/typst.py run
    uv run python analysis/typst.py scale
    uv run python analysis/typst.py analyse > docs/typst/tables.md
    uv run python analysis/typst.py pictures
"""

from __future__ import annotations

import csv
import itertools
import json
import os
import subprocess
import sys
import tempfile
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
OUT = ROOT / "docs" / "typst"
PROJECT = ROOT / "typst"  # Typst's project root: the package is /graph-draw/lib.typ
WORK = PROJECT / "test" / ".out" / "study"  # Typst as a snap can't read /tmp
TYPST = os.environ.get("TYPST", "typst")
DGL = "@preview/diagraph-layout:0.0.1"
# layout -> how to lay it out: ("graph-draw", preset, {settings}) or ("graphviz", engine, {graph attributes})
LAYOUTS: dict[str, tuple] = {
    "graph-draw": ("graph-draw", "diagram", {}),
    "graph-draw-1": ("graph-draw", "diagram", {"restarts": 1}),
    "graph-draw-mindmap": ("graph-draw", "mindmap", {}),
    "neato": ("graphviz", "neato", {}),
    "neato-nooverlap": ("graphviz", "neato", {"overlap": "false"}),
    "sfdp": ("graphviz", "sfdp", {}),
    "sfdp-nooverlap": ("graphviz", "sfdp", {"overlap": "false"}),
    "fdp": ("graphviz", "fdp", {}),
    "dot": ("graphviz", "dot", {}),
}
TREES_ONLY = {"graph-draw-mindmap"}
DETERMINISTIC = {"dot"}
SCALE = ("graph-draw", "sfdp", "neato")

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def _node(fixed: float | None) -> str:
    """The node every layout measures: the package's default box, or a fixed square (in pt)."""
    if fixed is None:
        return "default-node"
    return f"l => box(width: {fixed}pt, height: {fixed}pt, stroke: 0.6pt)"


def _typst_dict(d: dict[str, Any]) -> str:
    return "(" + ", ".join(f"{k}: {json.dumps(v)}" for k, v in d.items()) + ")" if d else "(:)"


def document(n: int, edges: list[list[int]], labels: list[str], algo: str | None, seeds: int,
             fixed: float | None = None) -> str:  # fmt: skip
    """A Typst document laying out the graph with `algo` (None: measure the boxes only)."""
    lines = [
        '#import "/graph-draw/lib.typ": layout, default-node',
        f'#import "{DGL}" as dgl',
        f"#let labels = ({', '.join(json.dumps(s) for s in labels)},)",
        f"#let edges = ({''.join(f'({a}, {b}), ' for a, b in edges)})",
        f"#let node = {_node(fixed)}",
        "#context {",
        "  let sizes = labels.map(l => { let s = measure(node(l)); (s.width, s.height) })",
        "  [#metadata(sizes.map(s => (s.at(0).pt(), s.at(1).pt()))) <sizes>]",
    ]
    if algo is not None:
        how = LAYOUTS[algo]
        lines.append(f"  for seed in range({seeds}) {{")
        if how[0] == "graph-draw":
            lines += [
                f'    let pos = layout({n}, edges, sizes: sizes, gap: 2.5em, preset: "{how[1]}", seed: seed,',
                f"      settings: {_typst_dict(how[2])})",
                "    [#metadata((seed: seed, centres: pos.map(p => (p.at(0).pt(), p.at(1).pt())))) <out>]",
            ]
        else:
            attrs = "".join(f'dgl.graph-attribute("GRAPH", "{k}", "{v}"), ' for k, v in how[2].items())
            lines += [
                f'    let r = dgl.layout-graph(engine: "{how[1]}",',
                f'      dgl.graph-attribute("GRAPH", "start", str(seed)), {attrs}',
                f"      ..range({n}).map(i => dgl.node(",
                '        "n" + str(i), width: sizes.at(i).at(0), height: sizes.at(i).at(1))),',
                '      ..edges.map(((a, b)) => dgl.edge("n" + str(a), "n" + str(b))))',
                "    [#metadata((seed: seed, errored: r.errored,",
                "      nodes: r.nodes.map(v => (v.name, v.x.pt(), v.y.pt())),",
                "      edges: r.edges.map(e => e.points.map(p => (p.x.pt(), p.y.pt()))))) <out>]",
            ]
        lines.append("  }")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _bezier(points: list[tuple[float, ...]], per: int = 8) -> np.ndarray:
    """A Graphviz spline (1 + 3k control points) as a polyline."""
    p = np.array(points, dtype=float)
    if len(p) < 4 or (len(p) - 1) % 3:
        return p
    t = np.linspace(0, 1, per + 1)[:, None]
    out = [p[:1]]
    for k in range(0, len(p) - 1, 3):
        a, b, c, d = p[k], p[k + 1], p[k + 2], p[k + 3]
        out.append(((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t**2 * c + t**3 * d)[1:])
    return np.concatenate(out)


def _dense(poly: list[list[float]], step: float = 1.0) -> list[list[float]]:
    """The polyline resampled every `step` pt, so the edges-through-boxes score, which tests an
    edge's points, sees every box the edge crosses."""
    p = np.array(poly, dtype=float)
    out = [p[:1]]
    for a, b in itertools.pairwise(p):
        k = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        t = np.linspace(0, 1, k + 1)[1:, None]
        out.append(a + (b - a) * t)
    return np.concatenate(out).tolist()


def _clip(c: np.ndarray, p: np.ndarray, size: np.ndarray) -> np.ndarray:
    d = p - c
    with np.errstate(divide="ignore"):
        t = np.min(np.where(d != 0, size / 2 / np.abs(d), np.inf))
    return c + d * min(t, 1.0)


def geometry(record: dict[str, Any], sizes: np.ndarray, edges: list[list[int]]) -> dict[str, Any]:
    """Node boxes (top-left, size) and edge polylines, as the layout would be drawn."""
    if "centres" in record:  # graph-draw: straight edges, clipped at the boxes
        pos = np.array(record["centres"], dtype=float)
        polys = [
            [_clip(pos[a], pos[b], sizes[a]).tolist(), _clip(pos[b], pos[a], sizes[b]).tolist()]
            for a, b in edges
        ]
    else:
        pos = np.zeros((len(sizes), 2))
        for name, x, y in record["nodes"]:
            pos[int(name[1:])] = (x, y)
        polys = [_bezier([tuple(p) for p in e]).tolist() for e in record["edges"] if len(e) >= 2]
    nodes = np.column_stack([pos - sizes / 2, sizes]).tolist()
    return {"nodes": nodes, "labels": [], "edges": [_dense(p) for p in polys], "centres": pos}


def _compile(text: str, timeout: float) -> tuple[float, Any]:
    """Seconds for `typst eval` of the document, and (sizes, records)."""
    WORK.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".typ", dir=WORK, delete=False) as fh:
        fh.write(text)
    try:
        query = "(query(<sizes>).first().value, query(<out>).map(it => it.value))"
        argv = [TYPST, "eval", query, "--in", fh.name, "--root", str(PROJECT)]
        t0 = time.perf_counter()
        done = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        seconds = time.perf_counter() - t0
    finally:
        os.unlink(fh.name)
    if done.returncode != 0:
        raise RuntimeError(" ".join((done.stderr.strip().splitlines() or ["typst failed"])[:1])[:200])
    return seconds, json.loads(done.stdout)


def _job(job: dict[str, Any]) -> list[dict[str, Any]]:
    base = {k: job[k] for k in ("graph", "group", "vertices", "algo")}
    n, edges = sg.load_edges(job["graph"])
    labels = mm._labels(job["graph"], n)
    seeds = 1 if job["algo"] in DETERMINISTIC else job["seeds"]
    try:
        empty, _ = _compile(document(n, edges, labels, None, 0), job["timeout"])
        seconds, (sizes, records) = _compile(document(n, edges, labels, job["algo"], seeds), job["timeout"])
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        return [base | {"seed": 0, "error": str(e)[:200]}]
    per = max(0.0, seconds - empty) / seeds
    rows = []
    for rec in records:
        row = base | {"seed": rec["seed"]}
        if rec.get("errored"):
            rows.append(row | {"error": "Graphviz failed"})
            continue
        scores = mm.score(geometry(rec, np.array(sizes), edges), "")
        scores.pop("flow", None)
        rows.append(
            row
            | {k: round(v, 5) if isinstance(v, float) else v for k, v in scores.items()}
            | {"seconds": round(per, 4), "compile_seconds": round(seconds, 3)}
        )
    return rows


@app.command(help="Every layout on the sized corpus, inside Typst (docs/typst/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option(min=1)] = 3,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(8, sized.CPUS),
    limit: Annotated[int, typer.Option(help="only every Nth graph (a quick check)")] = 1,
) -> None:
    work = []
    for entry in sg.corpus()[::limit]:
        n, _ = sg.load_edges(entry["name"])
        for algo in LAYOUTS:
            if algo in TREES_ONLY and entry["group"] != "tree":
                continue
            work.append({"graph": entry["name"], "group": entry["group"], "vertices": n, "algo": algo,
                         "seeds": seeds, "timeout": 600})  # fmt: skip
    typer.echo(f"{len(work)} documents")
    t0 = time.perf_counter()
    with ProcessPoolExecutor(jobs) as pool:
        rows = [r for rs in pool.map(_job, work) for r in rs]
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']} seed {r['seed']}: {r['error']}")
    _write(rows, "runs.csv")
    typer.echo(
        f"wrote {OUT / 'runs.csv'} ({len(rows)} rows, {len(errors)} errors) "
        f"in {time.perf_counter() - t0:.0f} s"
    )


def _write(rows: list[dict[str, Any]], name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _scale_one(job: dict[str, Any]) -> dict[str, Any]:
    from graph_draw.metrics import count_crossings

    n, edges = tsnet.load_edges(job["graph"])
    row: dict[str, Any] = {"graph": job["graph"], "vertices": n, "edges": len(edges), "algo": job["algo"]}
    pairs = edges.tolist()
    labels = [""] * n
    try:
        empty, _ = _compile(document(n, pairs, labels, None, 0, fixed=21.6), job["timeout"])
        seconds, (sizes, records) = _compile(
            document(n, pairs, labels, job["algo"], 1, fixed=21.6), job["timeout"]
        )
    except subprocess.TimeoutExpired:
        return row | {"error": f"timeout after {job['timeout']} s"}
    except RuntimeError as e:
        return row | {"error": str(e)[:200]}
    pos = geometry(records[0], np.array(sizes), pairs)["centres"]
    row["seconds"] = round(max(0.0, seconds - empty), 3)
    row["crossings"] = count_crossings(pos, edges)
    row["stress"] = round(tsnet.normalised_stress(pos, tsnet.distances(n, edges)), 5)
    return row


@app.command(help="Compile time and quality on the 20 tsNET graphs (docs/typst/scale.csv).")
def scale(
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = 4,
    timeout: Annotated[int, typer.Option(help="seconds per document")] = 1800,
) -> None:
    work = [{"graph": g, "algo": a, "timeout": timeout} for g in tsnet.GRAPHS for a in SCALE]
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


@app.command(help="The tables in docs/typst/README.md.")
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
        lay = (*algos, "graph-draw-mindmap") if title == "trees" else algos
        typer.echo(f"\n## {title}: diagram scores, regret against the best per graph\n")
        mm.regret(means, graphs, mm.DIAGRAM, lay)
        typer.echo(f"\n{title}: medians (seconds: Typst compile time per layout)\n")
        mm.medians(means, graphs, lay)
    for lo, hi in sized.BANDS:
        graphs = [g for g in groups["Rome graphs"] if lo <= info[g]["vertices"] <= hi]
        typer.echo(f"\n## Rome graphs, {lo}-{hi} vertices: diagram scores\n")
        mm.regret(means, graphs, mm.DIAGRAM, algos)
        secs = {a: np.median([means[g][a]["seconds"] for g in graphs if a in means[g]]) for a in algos}
        typer.echo("\nmedian seconds: " + ", ".join(f"{a} {s:.3f}" for a, s in secs.items()))
    typer.echo("\n## Paired comparisons")
    for title, me, others in (
        ("Rome graphs", "graph-draw", ("graph-draw-1", "neato-nooverlap", "sfdp-nooverlap", "fdp", "dot")),
        ("Rome graphs", "graph-draw-1", ("neato-nooverlap", "sfdp-nooverlap", "dot")),
        ("trees", "graph-draw-mindmap", ("neato-nooverlap", "sfdp-nooverlap", "dot")),
        ("classic graphs", "graph-draw", ("neato-nooverlap", "sfdp-nooverlap")),
    ):
        for other in others:
            typer.echo(f"\n{title}:")
            mm.paired(means, groups[title], me, other)
    path = OUT / "scale.csv"
    if path.exists():
        typer.echo("\n## Larger graphs: the tsNET benchmark, 0.3 in boxes, one seed, Typst compile seconds\n")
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


PICTURE = """#import "/graph-draw/lib.typ": graph-draw, default-node
#import "@preview/diagraph-layout:0.0.1" as dgl
#set page(width: auto, height: auto, margin: 8pt)
#let labels = ({labels},)
#let edges = ({edges})
"""


@app.command(help="SVG drawings of chosen graphs with each layout (docs/typst/pictures/).")
def pictures(
    names: Annotated[
        str, typer.Option(help="comma-separated graph names")
    ] = "rome/grafo1437_52,tree/tree_40_2",
) -> None:
    out = OUT / "pictures"
    out.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    for name in names.split(","):
        n, edges = sg.load_edges(name)
        labels = mm._labels(name, n)
        head = PICTURE.format(labels=", ".join(json.dumps(s) for s in labels),
                              edges="".join(f"({a}, {b}), " for a, b in edges))  # fmt: skip
        algos = ["graph-draw", "neato-nooverlap", "sfdp-nooverlap", "dot"] + (
            ["graph-draw-mindmap"] if "tree" in name else []
        )
        for algo in algos:
            how = LAYOUTS[algo]
            if how[0] == "graph-draw":
                body = (f"#graph-draw(edges.map(((a, b)) => (str(a), str(b))), preset: \"{how[1]}\","
                        f" nodes: range({n}).map(str).zip(labels).to-dict())\n")  # fmt: skip
            else:
                # Graphviz's layout, drawn with diagraph-layout's own renderer
                attrs = "".join(f'dgl.graph-attribute("GRAPH", "{k}", "{v}"), ' for k, v in how[2].items())
                body = (
                    "#context {\n"
                    "  let sizes = labels.map(l => measure(default-node(l)))\n"
                    f'  let r = dgl.layout-graph(engine: "{how[1]}",\n'
                    f'    dgl.graph-attribute("GRAPH", "start", "0"), {attrs}\n'
                    f"    ..range({n}).map(i => dgl.node(\n"
                    '      "n" + str(i), width: sizes.at(i).width, height: sizes.at(i).height)),\n'
                    '    ..edges.map(((a, b)) => dgl.edge("n" + str(a), "n" + str(b))))\n'
                    "  let at = r.nodes.map(v => (v.name, v)).to-dict()\n"
                    "  box(width: r.width, height: r.height, {\n"
                    "    for e in r.edges {\n"
                    "      let p = e.points\n"
                    "      place(curve(stroke: 0.6pt, curve.move((p.at(0).x, p.at(0).y)),\n"
                    "        ..range(1, p.len() - 2, step: 3).map(k => curve.cubic((p.at(k).x, p.at(k).y),\n"
                    "          (p.at(k + 1).x, p.at(k + 1).y), (p.at(k + 2).x, p.at(k + 2).y)))))\n"
                    "    }\n"
                    f"    for i in range({n}) {{\n"
                    '      let v = at.at("n" + str(i))\n'
                    "      let s = sizes.at(i)\n"
                    "      place(dx: v.x - s.width / 2, dy: v.y - s.height / 2, default-node(labels.at(i)))\n"
                    "    }\n"
                    "  })\n"
                    "}\n"
                )
            src = WORK / f"picture-{algo}.typ"
            src.write_text(head + body)
            path = out / f"{name.replace('/', '_')}--{algo}.svg"
            subprocess.run([TYPST, "compile", str(src), str(path), "--root", str(PROJECT)], check=True)
            typer.echo(f"wrote {path}")


if __name__ == "__main__":
    app()
