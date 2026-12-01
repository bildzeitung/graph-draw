"""graph-draw's Mermaid layout against Mermaid's own layouts (research program 5.3.2).

The layout loader (js/mermaid-layout-graph-draw/) runs the Rust core as WebAssembly inside
Mermaid. This study renders diagrams with real Mermaid in headless Chrome
(analysis/baselines/mermaid.mjs) and scores what Mermaid draws: node and edge-label boxes as
rendered, edges as the drawn paths, so routed edges (dagre, ELK) are scored as routed.

examples  Mermaid's documentation examples (docs/syntax/*.md, the diagram types that take a
          registered layout), taken from a Mermaid checkout into docs/mermaid/examples.jsonl.
corpus    the sized study's graphs written as Mermaid, labels as long as the sized study's boxes:
          the 225 Rome and 20 classic graphs as flowcharts, the 40 trees as mindmaps.

Layouts: mindmaps with cose-bilkent (Mermaid's default), tidy-tree (@mermaid-js/layout-tidy-tree)
and graph-draw; every other diagram with dagre (the default), elk, layered, elk.stress and
graph-draw.

    cd analysis/baselines && npm install && cd ../..
    uv run python analysis/mermaid.py examples PATH/TO/mermaid   # once; the result is committed
    uv run python analysis/mermaid.py run
    uv run python analysis/mermaid.py analyse > docs/mermaid/tables.md
    uv run python analysis/mermaid.py pictures
"""

from __future__ import annotations

import csv
import itertools
import json
import math
import re
import statistics
import subprocess
import sys
import tempfile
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

import sized
import smallgraphs as sg

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "mermaid"
EXAMPLES = OUT / "examples.jsonl"
NODE_DIR = ROOT / "analysis" / "baselines"
MINDMAP_LAYOUTS = ("graph-draw", "cose-bilkent", "tidy-tree")
DIAGRAM_LAYOUTS = ("graph-draw", "dagre", "elk", "layered", "elk.stress")
# Diagram types that take a registered layout (Mermaid 12.4), by their first keyword.
SUPPORTED = {
    "flowchart": "flowchart", "graph": "flowchart", "stateDiagram": "state", "stateDiagram-v2": "state",
    "classDiagram": "class", "erDiagram": "er", "requirementDiagram": "requirement", "mindmap": "mindmap",
    "usecase-beta": "usecase", "agentflow-beta": "agentflow",
}  # fmt: skip
MIN_NODES = 4  # smaller drawings are syntax demonstrations, not layouts

# metric -> (higher is better, is a count)
METRICS = {
    "crossings": (False, True),
    "area": (False, False),
    "edge_node": (False, True),
    "gap_cv": (False, False),
    "overlaps": (False, True),
    "flow": (True, False),
}
# The sized study's diagram score, with box overlaps: there every layout's boxes were kept apart,
# here elk.stress's are not.
DIAGRAM = ["crossings", "area", "edge_node", "gap_cv", "overlaps"]

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


# ---------------------------------------------------------------- diagrams


def _strip_layout(text: str) -> str:
    """Drop a diagram's own layout choice (front matter or %%{init}%%), so the run chooses."""
    text = re.sub(r"(?m)^\s*(layout|defaultRenderer)\s*:\s*\S+\s*$\n?", "", text)
    text = re.sub(r'"(layout|defaultRenderer)"\s*:\s*"[^"]*"\s*,?', "", text)
    text = re.sub(r"(?m)^---\s*\n\s*config:\s*\n---\s*\n", "", text)  # front matter left empty
    return re.sub(r"(?m)^---\s*\n---\s*\n", "", text)


def _kind(text: str) -> str | None:
    body = re.sub(r"(?s)^---\n.*?\n---\n", "", text.strip() + "\n")
    for line in body.splitlines():
        line = line.strip()
        if line and not line.startswith("%%"):
            return SUPPORTED.get(line.split()[0])
    return None


@app.command(help="Mermaid's documentation examples, from a Mermaid checkout (docs/mermaid/examples.jsonl).")
def examples(checkout: Path) -> None:
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=checkout, capture_output=True, text=True
    ).stdout.strip()
    rows, seen = [], set()
    for page in sorted((checkout / "docs" / "syntax").glob("*.md")):
        if page.stem == "grid-layout":  # placements for the grid layout, not diagrams to lay out
            continue
        blocks = re.findall(r"```mermaid-example\n(.*?)```", page.read_text(), re.S)
        for k, block in enumerate(blocks):
            kind = _kind(block)
            text = _strip_layout(block)
            # Skip what would fetch from the web while rendering (images, icons by URL).
            if kind and text not in seen and "http" not in text:
                seen.add(text)
                rows.append({"name": f"docs/{page.stem}-{k + 1}", "kind": kind, "text": text})
    OUT.mkdir(parents=True, exist_ok=True)
    with open(EXAMPLES, "w") as fh:
        fh.write(json.dumps({"source": "https://github.com/mermaid-js/mermaid", "commit": commit,
                             "licence": "MIT"}) + "\n")  # fmt: skip
        fh.writelines(json.dumps(r) + "\n" for r in rows)
    kinds = defaultdict(int)
    for r in rows:
        kinds[r["kind"]] += 1
    typer.echo(f"wrote {EXAMPLES}: {len(rows)} examples {dict(kinds)} from {commit[:10]}")


SYLLABLES = ["ka", "lo", "mi", "ne", "ru", "ta", "vo", "si", "de", "pa", "ul", "or", "en", "is", "an"]


def _labels(name: str, n: int) -> list[str]:
    """Labels as long as the sized study's boxes (sized.boxes): words of syllables."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    chars = rng.integers(sized.CHARS[0], sized.CHARS[1] + 1, size=n)
    words = np.random.default_rng(zlib.crc32(name.encode()) + 1)
    out = []
    for c in chars:
        s = ""
        while len(s) < c:
            s += SYLLABLES[words.integers(len(SYLLABLES))]
            if len(s) < c - 2 and words.random() < 0.3:
                s += " "
        out.append(s[:c].strip().capitalize())
    return out


def _mindmap(n: int, edges: list[list[int]], labels: list[str]) -> str:
    adj: list[list[int]] = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)

    def far(src: int) -> tuple[int, list[int]]:
        dist, parent, order = [-1] * n, [-1] * n, [src]
        dist[src] = 0
        for v in order:
            for w in adj[v]:
                if dist[w] < 0:
                    dist[w], parent[w] = dist[v] + 1, v
                    order.append(w)
        end = max(range(n), key=lambda v: dist[v])
        path = [end]
        while parent[path[-1]] >= 0:
            path.append(parent[path[-1]])
        return end, path

    root = far(far(0)[0])[1]
    root_v = root[len(root) // 2]  # the tree's centre
    lines = ["mindmap", f"  root(({labels[root_v]}))"]

    def walk(v: int, parent: int, depth: int) -> None:
        for w in sorted(adj[v]):
            if w != parent:
                lines.append("  " * (depth + 1) + labels[w])
                walk(w, v, depth + 1)

    sys.setrecursionlimit(10_000)
    walk(root_v, -1, 1)
    return "\n".join(lines) + "\n"


def _flowchart(n: int, edges: list[list[int]], labels: list[str]) -> str:
    lines = ["flowchart TD"]
    lines += [f'  n{i}["{labels[i]}"]' for i in range(n)]
    lines += [f"  n{a} --- n{b}" for a, b in edges]
    return "\n".join(lines) + "\n"


def diagrams() -> list[dict[str, Any]]:
    """Every diagram of the study: name, kind, group, text, layouts."""
    out = []
    lines = EXAMPLES.read_text().splitlines()[1:]
    for line in lines:
        r = json.loads(line)
        out.append(r | {"group": "docs"})
    for entry in sg.corpus():
        n, edges = sg.load_edges(entry["name"])
        labels = _labels(entry["name"], n)
        if entry["group"] == "tree":
            out.append({"name": entry["name"], "kind": "mindmap", "group": "tree",
                        "text": _mindmap(n, edges, labels)})  # fmt: skip
        else:
            out.append({"name": entry["name"], "kind": "flowchart", "group": entry["group"],
                        "text": _flowchart(n, edges, labels)})  # fmt: skip
    for d in out:
        d["layouts"] = MINDMAP_LAYOUTS if d["kind"] == "mindmap" else DIAGRAM_LAYOUTS
    return out


def render(jobs: list[dict[str, Any]], procs: int) -> list[dict[str, Any]]:
    """Render jobs ({"id", "text", "layout"[, "png"]}) through analysis/baselines/mermaid.mjs."""
    chunks = [jobs[i::procs] for i in range(min(procs, len(jobs)))]
    with tempfile.TemporaryDirectory() as tmp:
        running = []
        for k, chunk in enumerate(chunks):
            src, dst = Path(tmp) / f"jobs{k}.jsonl", Path(tmp) / f"out{k}.jsonl"
            src.write_text("".join(json.dumps(j) + "\n" for j in chunk))
            with open(src) as fin, open(dst, "w") as fout:
                running.append(
                    (subprocess.Popen(["node", "mermaid.mjs"], cwd=NODE_DIR, stdin=fin, stdout=fout), dst)
                )
        results = []
        for proc, dst in running:
            if proc.wait() != 0:
                raise RuntimeError(f"node mermaid.mjs exited with {proc.returncode}")
            results += [json.loads(line) for line in dst.read_text().splitlines() if line.strip()]
    return results


# ---------------------------------------------------------------- scores


def dense(poly: np.ndarray | list[list[float]], step: float = 1.0) -> list[list[float]]:
    """The polyline resampled every `step` units, so the edges-through-boxes score, which tests
    an edge's points, sees every box the edge crosses. The Graphviz, Typst and TikZ studies
    resample their edges with it; Mermaid's are sampled every 4 px in the browser."""
    p = np.asarray(poly, dtype=float)
    out = [p[:1]]
    for a, b in itertools.pairwise(p):
        k = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        out.append(a + (b - a) * np.linspace(0, 1, k + 1)[1:, None])
    return np.concatenate(out).tolist()


def _inside(points: np.ndarray, box: np.ndarray, margin: float) -> np.ndarray:
    x, y, w, h = box
    return (
        (points[:, 0] > x + margin)
        & (points[:, 0] < x + w - margin)
        & (points[:, 1] > y + margin)
        & (points[:, 1] < y + h - margin)
    )


def _box_distance(p: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    dx = np.maximum(0, np.maximum(boxes[:, 0] - p[0], p[0] - boxes[:, 0] - boxes[:, 2]))
    dy = np.maximum(0, np.maximum(boxes[:, 1] - p[1], p[1] - boxes[:, 1] - boxes[:, 3]))
    return np.hypot(dx, dy)


def _crossings(polys: list[np.ndarray], ends: list[set[int]], boxes: np.ndarray) -> int:
    """Points where two drawn edges without a common node cross, away from their own nodes.
    Crossings hidden under other boxes count: boxes may overlap (elk.stress)."""
    segs = [np.stack([p[:-1], p[1:]], axis=1) for p in polys]
    bbs = [np.concatenate([p.min(axis=0), p.max(axis=0)]) for p in polys]
    found: list[tuple[float, float]] = []
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            a, b = bbs[i], bbs[j]
            if ends[i] & ends[j]:
                continue
            if a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]:
                continue
            p, r = segs[i][:, None, 0], segs[i][:, None, 1] - segs[i][:, None, 0]
            q, s = segs[j][None, :, 0], segs[j][None, :, 1] - segs[j][None, :, 0]
            rxs = r[..., 0] * s[..., 1] - r[..., 1] * s[..., 0]
            qp = q - p
            with np.errstate(divide="ignore", invalid="ignore"):
                t = (qp[..., 0] * s[..., 1] - qp[..., 1] * s[..., 0]) / rxs
                u = (qp[..., 0] * r[..., 1] - qp[..., 1] * r[..., 0]) / rxs
            hit = (np.abs(rxs) > 1e-9) & (t >= 0) & (t < 1) & (u >= 0) & (u < 1)
            for ki, kj in zip(*np.nonzero(hit), strict=True):
                x = p[ki, 0] + t[ki, kj] * r[ki, 0]
                near = list(ends[i] | ends[j])
                if near and _box_distance(x, boxes[near]).min() < 3.0:  # where the edges meet their nodes
                    continue
                if any(abs(x[0] - f[0]) < 1.5 and abs(x[1] - f[1]) < 1.5 for f in found[-8:]):
                    continue
                found.append((float(x[0]), float(x[1])))
    return len(found)


def _direction(text: str) -> tuple[float, float] | None:
    body = re.sub(r"(?s)^---\n.*?\n---\n", "", text.strip() + "\n")
    m = re.search(r"(?m)^\s*(?:flowchart|graph)\s+(TB|TD|BT|LR|RL)\b", body) or re.search(
        r"(?m)^\s*direction\s+(TB|TD|BT|LR|RL)\b", body
    )
    if not m or not re.search(r"-->|==>|-\.->|->", body):  # undirected links only
        return None
    return {"TB": (0, 1), "TD": (0, 1), "BT": (0, -1), "LR": (1, 0), "RL": (-1, 0)}[m.group(1)]


def score(result: dict[str, Any], text: str) -> dict[str, float]:
    nodes = np.array(result["nodes"], dtype=float).reshape(-1, 4)
    labels = np.array(result["labels"], dtype=float).reshape(-1, 4)
    polys = [np.array(e, dtype=float) for e in result["edges"] if len(e) >= 2]
    polys = [p for p in polys if np.isfinite(p).all() and np.ptp(p, axis=0).max() > 0.5]
    if not len(nodes):
        raise ValueError("no nodes drawn")
    row: dict[str, float] = {"nodes": len(nodes), "drawn_edges": len(polys)}
    # An edge's nodes: the boxes nearest its two ends.
    near = lambda p: int(np.argmin(_box_distance(p, nodes)))  # noqa: E731
    ends = [{near(p[0]), near(p[-1])} for p in polys]
    row["crossings"] = _crossings(polys, ends, nodes)
    through = 0
    lengths = []
    for p, end in zip(polys, ends, strict=True):
        through += sum(1 for k in range(len(nodes)) if k not in end and _inside(p, nodes[k], 2.0).any())
        lengths.append(float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()))
    row["edge_node"] = through
    row["gap_cv"] = statistics.pstdev(lengths) / statistics.fmean(lengths) if len(lengths) > 1 else 0.0
    allb = np.concatenate([nodes, labels])
    overlaps = 0
    for i in range(len(allb)):
        a = allb[i]
        b = allb[i + 1 :]
        ox = np.minimum(a[0] + a[2], b[:, 0] + b[:, 2]) - np.maximum(a[0], b[:, 0])
        oy = np.minimum(a[1] + a[3], b[:, 1] + b[:, 3]) - np.maximum(a[1], b[:, 1])
        overlaps += int(((ox > 2) & (oy > 2)).sum())
    row["overlaps"] = overlaps
    pts = [allb[:, :2], allb[:, :2] + allb[:, 2:], *polys]
    every = np.concatenate([p for p in pts if len(p)])
    span = np.ptp(every, axis=0)
    row["area"] = float(span[0] * span[1] / max(1e-9, (nodes[:, 2] * nodes[:, 3]).sum()))
    flow = _direction(text)
    if flow and polys:
        prog = [float(np.dot(p[-1] - p[0], flow)) for p in polys]
        row["flow"] = sum(1 for d in prog if d > 1.0) / len(prog)
    return row


def _measure(item: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    d, result = item
    row: dict[str, Any] = {
        "graph": d["name"],
        "group": d["group"],
        "kind": d["kind"],
        "algo": result["layout"],
    }
    if "error" in result:
        return row | {"error": result["error"].splitlines()[0][:200]}
    try:
        row.update(
            {k: round(v, 5) if isinstance(v, float) else v for k, v in score(result, d["text"]).items()}
        )
        row["seconds"] = round(result["seconds"], 5)
    except Exception as e:  # record and go on
        row["error"] = f"{type(e).__name__}: {e}"
    return row


@app.command(help="Render every diagram with every layout and score it (docs/mermaid/runs.csv).")
def run(
    procs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = 6,
    limit: Annotated[int, typer.Option(help="only every Nth diagram (a quick check)")] = 1,
) -> None:
    ds = diagrams()[::limit]
    work = [
        {"id": f"{d['name']}|{lay}", "text": d["text"], "layout": lay} for d in ds for lay in d["layouts"]
    ]
    typer.echo(f"{len(ds)} diagrams, {len(work)} renders")
    t0 = time.perf_counter()
    results = {r["id"]: r for r in render(work, procs)}
    byname = {d["name"]: d for d in ds}
    items = []
    for w in work:
        r = results.get(w["id"], {"error": "no result"}) | {"layout": w["layout"]}
        items.append((byname[w["id"].rsplit("|", 1)[0]], r))
    with ProcessPoolExecutor(min(12, sized.CPUS), mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(_measure, items, chunksize=8))
    errors = [r for r in rows if "error" in r]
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


def _load() -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, dict[str, Any]], dict[str, set[str]]]:
    means: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    info: dict[str, dict[str, Any]] = {}
    failed: dict[str, set[str]] = defaultdict(set)
    with open(OUT / "runs.csv") as fh:
        for r in csv.DictReader(fh):
            info[r["graph"]] = {"group": r["group"], "kind": r["kind"]}
            if r.get("error"):
                failed[r["graph"]].add(r["algo"])
                continue
            means[r["graph"]][r["algo"]] = {
                k: float(r[k]) for k in [*METRICS, "seconds", "nodes"] if r.get(k)
            }
    return means, info, failed


def _ratio(value: float, best: float, metric: str) -> float:
    higher, count = METRICS[metric]
    if count:
        return (value + 1.0) / (best + 1.0)
    if higher:
        return (best + 1e-3) / (value + 1e-3)
    return (value + 1e-3) / (best + 1e-3)


def regret(means: dict[str, dict[str, dict[str, float]]], graphs: list[str], metrics: list[str],
           algos: tuple[str, ...]) -> None:  # fmt: skip
    """Geometric mean of each layout's ratio to the best layout per graph (1 = best on every graph),
    over the graphs every layout drew."""
    graphs = [g for g in graphs if all(a in means[g] for a in algos)]
    typer.echo(f"{len(graphs)} diagrams\n")
    typer.echo("| layout | " + " | ".join([*metrics, "balanced", "median ms"]) + " |")
    typer.echo("|---|" + "---:|" * (len(metrics) + 2))
    rows = []
    for algo in algos:
        logs: dict[str, list[float]] = defaultdict(list)
        for g in graphs:
            per = []
            for m in metrics:
                have = [means[g][a][m] for a in algos if m in means[g][a]]
                if m not in means[g][algo]:
                    continue
                best = max(have) if METRICS[m][0] else min(have)
                r = math.log(_ratio(means[g][algo][m], best, m))
                logs[m].append(r)
                per.append(r)
            if per:
                logs["balanced"].append(statistics.fmean(per))
        ms = statistics.median(means[g][algo]["seconds"] * 1000 for g in graphs) if graphs else math.nan
        cells = [
            f"{math.exp(statistics.fmean(logs[k])):.2f}" if logs[k] else "—" for k in [*metrics, "balanced"]
        ]
        bal = math.exp(statistics.fmean(logs["balanced"])) if logs["balanced"] else math.inf
        rows.append((bal, algo, cells, ms))
    for _, algo, cells, ms in sorted(rows):
        typer.echo(f"| {algo} | " + " | ".join(cells) + f" | {ms:.0f} |")


def medians(means: dict[str, dict[str, dict[str, float]]], graphs: list[str], algos: tuple[str, ...]) -> None:
    graphs = [g for g in graphs if all(a in means[g] for a in algos)]
    typer.echo("| layout | crossings | area | edges through boxes | gap_cv | overlaps | flow |")
    typer.echo("|---|---:|---:|---:|---:|---:|---:|")
    for algo in algos:
        cells = []
        formats = {"crossings": "{:.0f}", "area": "{:.1f}", "edge_node": "{:.0f}", "gap_cv": "{:.2f}",
                   "overlaps": "{:.0f}", "flow": "{:.0%}"}  # fmt: skip
        for m, f in formats.items():
            vals = [means[g][algo][m] for g in graphs if m in means[g][algo]]
            cells.append(f.format(statistics.median(vals)) if vals else "—")
        typer.echo(f"| {algo} | " + " | ".join(cells) + " |")


def paired(means: dict[str, dict[str, dict[str, float]]], graphs: list[str], me: str, other: str) -> None:
    from scipy.stats import wilcoxon

    typer.echo(f"\n{me} against {other}: share of diagrams better / worse, Wilcoxon p\n")
    typer.echo("| score | diagrams | better | worse | p |")
    typer.echo("|---|---:|---:|---:|---:|")
    for m, (higher, _) in METRICS.items():
        both = [g for g in graphs if me in means[g] and other in means[g]]
        pairs = [
            (means[g][me][m], means[g][other][m]) for g in both if m in means[g][me] and m in means[g][other]
        ]
        if len(pairs) < 2:
            continue
        a, b = np.array(pairs).T
        diff = (a - b) if higher else (b - a)
        p = wilcoxon(a, b).pvalue if np.any(np.abs(a - b) > 1e-12) else 1.0
        typer.echo(
            f"| {m} | {len(pairs)} | {(diff > 1e-9).mean():.0%} | {(diff < -1e-9).mean():.0%} | {p:.2g} |"
        )


@app.command(help="The tables in docs/mermaid/README.md.")
def analyse() -> None:
    means, info, failed = _load()
    big = [g for g in means if any(v.get("nodes", 0) >= MIN_NODES for v in means[g].values())]
    typer.echo("## Failures\n")
    typer.echo("| layout | diagrams it failed to draw |")
    typer.echo("|---|---|")
    per: dict[str, list[str]] = defaultdict(list)
    for g, algos in failed.items():
        for a in algos:
            per[a].append(g)
    for a in sorted(per):
        more = " …" if len(per[a]) > 6 else ""
        typer.echo(f"| {a} | {len(per[a])}: {', '.join(sorted(per[a])[:6])}{more} |")
    docs = [g for g in big if info[g]["group"] == "docs"]
    sets = {
        "Mermaid's examples: mindmaps": ([g for g in docs if info[g]["kind"] == "mindmap"], MINDMAP_LAYOUTS),
        "trees as mindmaps": ([g for g in big if info[g]["group"] == "tree"], MINDMAP_LAYOUTS),
        "Mermaid's examples: other diagrams": (
            [g for g in docs if info[g]["kind"] != "mindmap"],
            DIAGRAM_LAYOUTS,
        ),
        "Rome graphs as flowcharts": ([g for g in big if info[g]["group"] == "rome"], DIAGRAM_LAYOUTS),
        "classic graphs as flowcharts": ([g for g in big if info[g]["group"] == "classic"], DIAGRAM_LAYOUTS),
    }
    for title, (graphs, algos) in sets.items():
        typer.echo(f"\n## {title}: diagram scores, regret against the best per diagram\n")
        regret(means, graphs, DIAGRAM, algos)
        typer.echo(f"\n{title}: medians\n")
        medians(means, graphs, algos)
    for k in sorted({info[g]["kind"] for g in docs} - {"mindmap"}):
        graphs = [g for g in docs if info[g]["kind"] == k]
        typer.echo(f"\n## Mermaid's examples, {k}\n")
        regret(means, graphs, DIAGRAM, DIAGRAM_LAYOUTS)
    typer.echo("\n## Paired comparisons")
    for title, (graphs, _) in sets.items():
        for other in ("cose-bilkent", "tidy-tree") if "mindmap" in title else ("dagre", "elk", "elk.stress"):
            typer.echo(f"\n{title}:")
            paired(means, graphs, "graph-draw", other)


@app.command(help="Pictures of chosen diagrams with every layout (docs/mermaid/pictures/).")
def pictures(
    names: Annotated[str, typer.Option(help="comma-separated diagram names")] = (
        "docs/mindmap-1,docs/all-examples-2,docs/all-examples-26,tree/tree_40_2,rome/grafo1437_52"),
) -> None:  # fmt: skip
    ds = {d["name"]: d for d in diagrams()}
    out = OUT / "pictures"
    out.mkdir(parents=True, exist_ok=True)
    work = []
    for name in names.split(","):
        d = ds[name]
        for lay in d["layouts"]:
            png = out / f"{name.replace('/', '_')}--{lay}.png"
            work.append({"id": f"{name}|{lay}", "text": d["text"], "layout": lay, "png": str(png)})
    for r in render(work, 1):
        typer.echo(f"{r['id']}: {r.get('error', 'ok')}")


if __name__ == "__main__":
    app()
