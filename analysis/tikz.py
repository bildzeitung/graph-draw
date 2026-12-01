"""graph-draw's TikZ library against TikZ's own graph drawing layouts (research program 5.5).

The library (tikz/pgf/gd/graphdraw/) declares `graph-draw layout` in TikZ's graph drawing layer,
as TikZ's spring layouts are declared. It runs the Rust core through LuaTeX's ffi when lualatex
has --shell-escape, and a Lua port of the core otherwise. This study runs every layout through
lualatex and scores what TikZ drew: node boxes as TikZ sized them, and edges as TikZ drew them,
clipped at the boxes.

run       the sized study's 285 graphs (225 Rome, 40 trees, 20 classic graphs) with box nodes
          labelled as in the Graphviz, Mermaid and Typst studies, 3 seeds. Layouts: graph-draw
          through ffi (diagram preset; mindmap on trees too) and through the Lua port, and
          TikZ's spring layout (Hu 2006), spring electrical layout (Hu 2006), spring electrical
          Walshaw 2000 layout and layered layout (Sugiyama), all at their defaults, the three
          spring layouts again with node distance=2.5cm (they treat nodes as points, and at
          the default 1 cm labelled boxes pile up), and tree layout on trees. Times are the
          layout's CPU seconds inside LuaTeX.
scale     the 20 tsNET graphs (72-4,941 vertices) with 0.3 in boxes, 1 seed: time, crossings
          and stress for graph-draw (ffi and Lua) and the two Hu layouts.

    cd tikz && make && cd ..
    uv run python analysis/tikz.py run
    uv run python analysis/tikz.py scale
    uv run python analysis/tikz.py analyse > docs/tikz/tables.md
    uv run python analysis/tikz.py pictures
"""

from __future__ import annotations

import csv
import json
import os
import shutil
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
OUT = ROOT / "docs" / "tikz"
TIKZ = Path(os.environ.get("GD_TIKZ", ROOT / "tikz"))  # GD_TIKZ: a snapshot of tikz/ to run from
WORK = TIKZ / "test" / ".out" / "study"
LUAINPUTS = f"{TIKZ}//:{TIKZ / 'test'}//:"  # the library, and test/gdcapture.lua
# layout -> (TikZ graph options, gd libraries, needs --shell-escape)
LAYOUTS: dict[str, tuple[str, str, bool]] = {
    "graph-draw": ("graph-draw layout, graph-draw backend=ffi", "graphdraw", True),
    "graph-draw-lua": ("graph-draw layout, graph-draw backend=lua", "graphdraw", False),
    "graph-draw-mindmap": (
        "graph-draw layout, graph-draw preset=mindmap, graph-draw backend=ffi",
        "graphdraw",
        True,
    ),
    "spring": ("spring layout", "force", False),
    "spring-electrical": ("spring electrical layout", "force", False),
    "walshaw": ("spring electrical Walshaw 2000 layout", "force", False),
    # the same with room for labelled boxes
    "spring-wide": ("spring layout, node distance=2.5cm", "force", False),
    "spring-electrical-wide": ("spring electrical layout, node distance=2.5cm", "force", False),
    "walshaw-wide": ("spring electrical Walshaw 2000 layout, node distance=2.5cm", "force", False),
    "layered": ("layered layout", "layered", False),
    "tree": ("tree layout", "trees", False),
}
TREES_ONLY = {"graph-draw-mindmap", "tree"}
DETERMINISTIC = {"layered", "tree"}
SCALE = ("graph-draw", "graph-draw-lua", "spring", "spring-electrical")

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def _tex_label(s: str) -> str:
    return s.replace("\\", "").replace("{", "").replace("}", "").replace('"', "")


def _lines(items: list[str]) -> str:
    """Items joined by commas, 100 to a line: TeX reads at most 200,000 characters a line."""
    return ",\n  ".join(", ".join(items[i : i + 100]) for i in range(0, len(items), 100))


def picture(n: int, edges: list[list[int]], labels: list[str] | None, algo: str, seed: int,
            fixed: float | None = None) -> str:  # fmt: skip
    """One tikzpicture of the graph with `algo`. Labels None: empty fixed boxes `fixed` pt."""
    options = LAYOUTS[algo][0]
    if labels is None:
        nodes = f"draw, rectangle, minimum size={fixed}pt, inner sep=0pt, as="
        names = _lines([f"n{i}" for i in range(n)])
    else:
        nodes = "draw, rectangle"
        names = _lines([f'n{i}/"{_tex_label(s)}"' for i, s in enumerate(labels)])
    body = _lines([f"n{a} -- n{b}" for a, b in edges])
    return (f"\\begin{{tikzpicture}}\\graph [{options}, random seed={seed + 1}, nodes={{{nodes}}}] {{\n"
            f"  {names};\n  {body}\n}};\\end{{tikzpicture}}\n")  # fmt: skip


def document(pictures: list[str], libraries: set[str]) -> str:
    return (
        "\\documentclass{article}\n\\usepackage{tikz}\n\\usetikzlibrary{graphs, graphdrawing}\n"
        f"\\usegdlibrary{{{', '.join(sorted(libraries))}}}\n"
        '\\directlua{require("gdcapture")}\n\\pagestyle{empty}\n\\begin{document}\n'
        + "\n".join(pictures)
        + "\\end{document}\n"
    )


def _lualatex(text: str, escape: bool, timeout: float) -> list[dict[str, Any]]:
    """The graphs lualatex drew from the document (test/gdcapture.lua)."""
    WORK.mkdir(parents=True, exist_ok=True)
    d = Path(tempfile.mkdtemp(dir=WORK))
    try:
        (d / "doc.tex").write_text(text)
        env = os.environ | {
            "LUAINPUTS": LUAINPUTS,
            "GDCAPTURE": str(d / "doc.jsonl"),
            "max_print_line": "10000",
        }
        argv = ["lualatex", "--interaction=nonstopmode", "--halt-on-error", "--draftmode"]
        argv += ["--shell-escape"] if escape else []
        done = subprocess.run([*argv, "doc.tex"], cwd=d, env=env, capture_output=True, text=True,
                              errors="replace", timeout=timeout)  # fmt: skip
        captured = d / "doc.jsonl"
        graphs = [json.loads(line) for line in captured.read_text().splitlines()] if captured.exists() else []
        if done.returncode != 0:
            msg = next((line for line in done.stdout.splitlines() if line.startswith("!")), "lualatex failed")
            raise RuntimeError(msg[:200])
        return graphs
    finally:
        shutil.rmtree(d, ignore_errors=True)


def geometry(g: dict[str, Any]) -> dict[str, Any]:
    """Node boxes (bottom-left, size) and edge polylines, as TikZ drew them."""
    names = {v[0]: i for i, v in enumerate(g["vertices"])}
    centre = {}
    nodes = []
    for name, x, y, x1, y1, x2, y2 in g["vertices"]:
        nodes.append([x + x1, y + y1, x2 - x1, y2 - y1])
        centre[name] = (x + (x1 + x2) / 2, y + (y1 + y2) / 2)
    polys = []
    for a, b, path in g["edges"]:
        pts = path if len(path) >= 2 else [list(centre[a]), list(centre[b])]
        polys.append(mm.dense(pts))
    order = sorted(names, key=lambda k: int(k[1:]))
    return {"nodes": nodes, "labels": [], "edges": polys, "centres": np.array([centre[k] for k in order])}


def _job(job: dict[str, Any]) -> list[dict[str, Any]]:
    base = {k: job[k] for k in ("graph", "group", "vertices", "algo")}
    n, edges = sg.load_edges(job["graph"])
    labels = mm._labels(job["graph"], n)
    seeds = range(1 if job["algo"] in DETERMINISTIC else job["seeds"])
    _, library, escape = LAYOUTS[job["algo"]]
    text = document([picture(n, edges, labels, job["algo"], s) for s in seeds], {library})
    try:
        graphs = _lualatex(text, escape, job["timeout"])
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        return [base | {"seed": 0, "error": str(e)[:200]}]
    rows = []
    for seed, g in zip(seeds, graphs, strict=False):
        scores = mm.score(geometry(g), "")
        scores.pop("flow", None)
        rows.append(
            base
            | {"seed": seed}
            | {k: round(v, 5) if isinstance(v, float) else v for k, v in scores.items()}
            | {"seconds": round(g["seconds"], 5)}
        )
    return rows


def _write(rows: list[dict[str, Any]], name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


@app.command(help="Every layout on the sized corpus, through lualatex (docs/tikz/runs.csv).")
def run(
    seeds: Annotated[int, typer.Option(min=1)] = 3,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(8, sized.CPUS),
    limit: Annotated[int, typer.Option(help="only every Nth graph (a quick check)")] = 1,
    only: Annotated[str, typer.Option(help="comma-separated layouts (default: all)")] = "",
) -> None:
    algos = only.split(",") if only else list(LAYOUTS)
    work = []
    for entry in sg.corpus()[::limit]:
        n, _ = sg.load_edges(entry["name"])
        for algo in algos:
            if algo in TREES_ONLY and entry["group"] != "tree":
                continue
            work.append({"graph": entry["name"], "group": entry["group"], "vertices": n, "algo": algo,
                         "seeds": seeds, "timeout": 1800})  # fmt: skip
    typer.echo(f"{len(work)} documents")
    t0 = time.perf_counter()
    with ProcessPoolExecutor(jobs) as pool:
        rows = [r for rs in pool.map(_job, work) for r in rs]
    errors = [r for r in rows if "error" in r]
    for r in errors[:10]:
        typer.echo(f"error: {r['graph']} {r['algo']}: {r['error']}")
    if only and (OUT / "runs.csv").exists():  # replace those layouts' rows, keep the rest
        with open(OUT / "runs.csv") as fh:
            rows = [r for r in csv.DictReader(fh) if r["algo"] not in algos] + rows
    _write(rows, "runs.csv")
    typer.echo(
        f"wrote {OUT / 'runs.csv'} ({len(rows)} rows, {len(errors)} errors) "
        f"in {time.perf_counter() - t0:.0f} s"
    )


def _scale_one(job: dict[str, Any]) -> dict[str, Any]:
    from graph_draw.metrics import count_crossings

    n, edges = tsnet.load_edges(job["graph"])
    row: dict[str, Any] = {"graph": job["graph"], "vertices": n, "edges": len(edges), "algo": job["algo"]}
    _, library, escape = LAYOUTS[job["algo"]]
    text = document([picture(n, edges.tolist(), None, job["algo"], 0, fixed=21.6)], {library})
    try:
        graphs = _lualatex(text, escape, job["timeout"])
    except subprocess.TimeoutExpired:
        return row | {"error": f"timeout after {job['timeout']} s"}
    except RuntimeError as e:
        return row | {"error": str(e)[:200]}
    if not graphs:
        return row | {"error": "nothing drawn"}
    pos = geometry(graphs[0])["centres"]
    row["seconds"] = round(graphs[0]["seconds"], 3)
    row["crossings"] = count_crossings(pos, edges)
    row["stress"] = round(tsnet.normalised_stress(pos, tsnet.distances(n, edges)), 5)
    return row


@app.command(help="Time and quality on the 20 tsNET graphs (docs/tikz/scale.csv).")
def scale(
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = 4,
    timeout: Annotated[int, typer.Option(help="seconds per layout")] = 1800,
    only: Annotated[str, typer.Option(help="comma-separated graphs (default: all)")] = "",
) -> None:
    graphs = only.split(",") if only else list(tsnet.GRAPHS)
    work = [{"graph": g, "algo": a, "timeout": timeout} for g in graphs for a in SCALE]
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(_scale_one, work))
    if only and (OUT / "scale.csv").exists():  # replace those graphs' rows, keep the rest in order
        new = {(r["graph"], r["algo"]): r for r in rows}
        with open(OUT / "scale.csv") as fh:
            rows = [new.get((r["graph"], r["algo"]), r) for r in csv.DictReader(fh)]
    _write(rows, "scale.csv")
    typer.echo(f"wrote {OUT / 'scale.csv'} ({len(rows)} rows)")


PORT_RUNNER = r"""
package.path = arg[1] .. "/?.lua;" .. package.path
local core = require "pgf.gd.graphdraw.core"
local cases = dofile(arg[2])
for _, c in ipairs(cases) do
  local t0 = os.clock()
  local ok, pos = pcall(core.layout_json, c.n, c.edges, c.sizes, c.settings)
  local secs = os.clock() - t0
  if ok then
    local out = {}
    for v, p in ipairs(pos) do out[v] = string.format("%.17g %.17g", p[1], p[2]) end
    io.write(c.id, " ", string.format("%.6f", secs), " ", table.concat(out, " "), "\n")
  else
    io.write(c.id, " error ", tostring(pos):gsub("\n", " "), "\n")
  end
  io.flush()
end
"""


def _lua_table(cases: list[dict[str, Any]]) -> str:
    def one(c: dict[str, Any]) -> str:
        edges = ",".join(f"{{{a},{b}}}" for a, b in c["edges"])
        sizes = ",".join(f"{{{w!r},{h!r}}}" for w, h in c["sizes"])
        settings = json.dumps(c["settings"])
        return f"{{id={c['id']},n={c['n']},edges={{{edges}}},sizes={{{sizes}}},settings={settings}}}"

    return "return {\n" + ",\n".join(one(c) for c in cases) + "\n}\n"


def _port_chunk(cases: list[dict[str, Any]]) -> dict[int, tuple[float, list[list[float]] | str]]:
    WORK.mkdir(parents=True, exist_ok=True)
    d = Path(tempfile.mkdtemp(dir=WORK))
    try:
        (d / "cases.lua").write_text(_lua_table(cases))
        (d / "run.lua").write_text(PORT_RUNNER)
        done = subprocess.run(["texlua", str(d / "run.lua"), str(TIKZ), str(d / "cases.lua")],
                              capture_output=True, text=True, check=True)  # fmt: skip
        out: dict[int, tuple[float, list[list[float]] | str]] = {}
        for line in done.stdout.splitlines():
            parts = line.split(" ")
            if parts[1] == "error":
                out[int(parts[0])] = (0.0, " ".join(parts[2:]))
            else:
                v = [float(x) for x in parts[2:]]
                out[int(parts[0])] = (float(parts[1]), [v[k : k + 2] for k in range(0, len(v), 2)])
        return out
    finally:
        shutil.rmtree(d, ignore_errors=True)


@app.command(help="The Lua port against the core on the 285 graphs (docs/tikz/port.csv).")
def port(
    seeds: Annotated[int, typer.Option(min=1)] = 3,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = 8,
    limit: Annotated[int, typer.Option(help="only every Nth graph (a quick check)")] = 1,
) -> None:
    import graph_draw_core

    cases: list[dict[str, Any]] = []
    for entry in sg.corpus()[::limit]:
        n, edges = sg.load_edges(entry["name"])
        labels = mm._labels(entry["name"], n)
        sizes = [(5.0 * len(s) + 7.0, 16.0) for s in labels]  # about TikZ's boxes, in pt
        presets = ["diagram", "mindmap"] if entry["group"] == "tree" else ["diagram"]
        for preset in presets:
            for seed in range(seeds):
                settings = json.dumps({"preset": preset, "seed": seed, "edge_strut_length": 28.45274})
                cases.append({"id": len(cases), "graph": entry["name"], "group": entry["group"], "n": n,
                              "edges": edges, "sizes": sizes, "preset": preset, "seed": seed,
                              "settings": settings})  # fmt: skip
    chunks = [cases[k::jobs] for k in range(jobs)]
    with ProcessPoolExecutor(jobs) as pool:
        lua = {k: v for part in pool.map(_port_chunk, chunks) for k, v in part.items()}
    rows: list[dict[str, Any]] = []
    for c in cases:
        t0 = time.perf_counter()
        ref = graph_draw_core.layout(c["n"], [tuple(e) for e in c["edges"]], c["sizes"], c["settings"])  # ty: ignore[missing-attribute]
        native = time.perf_counter() - t0
        secs, got = lua[c["id"]]
        row = {k: c[k] for k in ("graph", "group", "n", "preset", "seed")}
        if isinstance(got, str):
            rows.append(row | {"error": got})
            continue
        geo = {}
        for name, pos in (("core", ref), ("lua", got)):
            p = np.array(pos)
            sz = np.array(c["sizes"])
            lo, hi = (p - sz / 2).min(axis=0), (p + sz / 2).max(axis=0)
            geo[name] = {
                "crossings": graph_draw_core.count_crossings(  # ty: ignore[missing-attribute]
                    [tuple(q) for q in pos], [tuple(e) for e in c["edges"]]
                ),
                "area": float(np.prod(hi - lo) / (sz[:, 0] * sz[:, 1]).sum()),
            }
        dev = float(np.abs(np.array(ref) - np.array(got)).max())
        rows.append(row | {
            "max_deviation": dev,
            "core_crossings": geo["core"]["crossings"], "lua_crossings": geo["lua"]["crossings"],
            "core_area": round(geo["core"]["area"], 4), "lua_area": round(geo["lua"]["area"], 4),
            "core_seconds": round(native, 5), "lua_seconds": round(secs, 5),
        })  # fmt: skip
    _write(rows, "port.csv")
    ok = [r for r in rows if "error" not in r]
    same = sum(1 for r in ok if r["max_deviation"] < 1e-6)
    typer.echo(f"{len(rows)} layouts, {len(rows) - len(ok)} errors; within 1e-6 pt of the core: {same}")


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


@app.command(help="The tables in docs/tikz/README.md.")
def analyse() -> None:
    means, info, errors = _means()
    present = {a for g in means.values() for a in g}
    algos = tuple(a for a in LAYOUTS if a not in TREES_ONLY and a in present)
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
        lay = (
            (*algos, *(a for a in ("graph-draw-mindmap", "tree") if a in present))
            if title == "trees"
            else algos
        )
        typer.echo(f"\n## {title}: diagram scores, regret against the best per graph\n")
        mm.regret(means, graphs, mm.DIAGRAM, lay)
        typer.echo(f"\n{title}: medians (seconds: CPU time of the layout in LuaTeX)\n")
        mm.medians(means, graphs, lay)
    for lo, hi in sized.BANDS:
        graphs = [g for g in groups["Rome graphs"] if lo <= info[g]["vertices"] <= hi]
        typer.echo(f"\n## Rome graphs, {lo}-{hi} vertices: diagram scores\n")
        mm.regret(means, graphs, mm.DIAGRAM, algos)
        secs = {a: np.median([means[g][a]["seconds"] for g in graphs if a in means[g]]) for a in algos}
        typer.echo("\nmedian seconds: " + ", ".join(f"{a} {s:.3f}" for a, s in secs.items()))
    typer.echo("\n## Paired comparisons")
    pairs = [
        (
            "Rome graphs",
            "graph-draw",
            ("graph-draw-lua", "spring-wide", "spring-electrical-wide", "walshaw-wide", "layered"),
        ),
        ("trees", "graph-draw-mindmap", ("spring-wide", "spring-electrical-wide", "walshaw-wide", "tree")),
        ("classic graphs", "graph-draw", ("spring-wide", "spring-electrical-wide", "walshaw-wide")),
    ]
    for title, me, others in pairs:
        for other in others:
            if me in present and other in present:
                typer.echo(f"\n{title}:")
                mm.paired(means, groups[title], me, other)
    path = OUT / "scale.csv"
    if path.exists():
        typer.echo("\n## Larger graphs: the tsNET benchmark, 0.3 in boxes, one seed, CPU seconds in LuaTeX\n")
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


PICTURE_GRAPHS = "rome/grafo1437_52,tree/tree_40_2"
SHOW = r"""\newbox\gdpic
\newcommand\gdshow[1]{\setbox\gdpic\hbox{#1}\pagewidth=\dimexpr\wd\gdpic+8pt\relax
  \pageheight=\dimexpr\ht\gdpic+\dp\gdpic+8pt\relax\hoffset=-1in\voffset=-1in
  \shipout\vbox{\kern4pt\hbox{\kern4pt\box\gdpic}}}
"""


@app.command(help="SVG drawings of chosen graphs with each layout (docs/tikz/pictures/).")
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
        algos = ["graph-draw", "spring-electrical", "spring-electrical-wide", "layered"]
        algos += ["graph-draw-mindmap", "tree"] if "tree" in name else []
        for algo in algos:
            _, library, escape = LAYOUTS[algo]
            text = document([f"\\gdshow{{{picture(n, edges, labels, algo, 0)}}}"], {library})
            text = text.replace("\\begin{document}", SHOW + "\\begin{document}")
            d = Path(tempfile.mkdtemp(dir=WORK))
            (d / "doc.tex").write_text(text)
            env = os.environ | {
                "LUAINPUTS": LUAINPUTS,
                "GDCAPTURE": str(d / "doc.jsonl"),
            }
            argv = [
                "lualatex",
                "--interaction=nonstopmode",
                *(["--shell-escape"] if escape else []),
                "doc.tex",
            ]
            subprocess.run(argv, cwd=d, env=env, capture_output=True, check=True)
            path = out / f"{name.replace('/', '_')}--{algo}.svg"
            subprocess.run(["pdftocairo", "-svg", str(d / "doc.pdf"), str(path)], check=True)
            shutil.rmtree(d, ignore_errors=True)
            typer.echo(f"wrote {path}")


if __name__ == "__main__":
    app()
