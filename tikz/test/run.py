"""Checks the TikZ library through lualatex itself: make test (from tikz/).

Each check writes a small document into tikz/test/.out/, runs lualatex on it, and reads back
the graphs it drew (test/gdcapture.lua) or the error in its log. Both backends are checked:
ffi (with --shell-escape) and the Lua port (without it).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TIKZ = HERE.parent
OUT = HERE / ".out"
HEADER = r"""\documentclass{article}
\usepackage{tikz}
\usetikzlibrary{graphs, graphdrawing}
\usegdlibrary{graphdraw}
\directlua{require("gdcapture")}
\pagestyle{empty}
\begin{document}
"""

failed = 0


def report(name: str, ok: bool, detail: str = "") -> None:
    global failed
    print(("ok   " if ok else "FAIL ") + name + (f": {detail}" if detail and not ok else ""))
    failed += not ok


def run(name: str, body: str, escape: bool = True) -> tuple[list[dict], str]:
    """The graphs drawn, and lualatex's errors (lines starting '!' and graph-draw messages)."""
    OUT.mkdir(exist_ok=True)
    tex = OUT / f"{name}.tex"
    capture = OUT / f"{name}.jsonl"
    tex.write_text(HEADER + body + "\n\\end{document}\n")
    capture.unlink(missing_ok=True)
    env = os.environ | {
        "LUAINPUTS": f"{TIKZ}//:{HERE}//:",
        "GDCAPTURE": str(capture),
        "max_print_line": "10000",
    }
    argv = [
        "lualatex",
        "--interaction=nonstopmode",
        "--halt-on-error",
        *(["--shell-escape"] if escape else []),
        tex.name,
    ]
    done = subprocess.run(argv, cwd=OUT, env=env, capture_output=True, text=True, errors="replace")
    log = done.stdout
    errors = "\n".join(line for line in log.splitlines() if line.startswith("!") or "graph-draw:" in line)
    graphs = [json.loads(line) for line in capture.read_text().splitlines()] if capture.exists() else []
    return graphs, errors


def boxes(g: dict) -> list[tuple[float, float, float, float]]:
    return [(x + x1, y + y1, x + x2, y + y2) for _, x, y, x1, y1, x2, y2 in g["vertices"]]


def overlaps(g: dict) -> list[tuple[int, int]]:
    b = boxes(g)
    return [
        (i, j)
        for i in range(len(b))
        for j in range(i + 1, len(b))
        if b[i][0] < b[j][2] - 0.5
        and b[j][0] < b[i][2] - 0.5
        and b[i][1] < b[j][3] - 0.5
        and b[j][1] < b[i][3] - 0.5
    ]


G = r"""\tikz \graph [graph-draw layout, nodes={draw}OPTS] {
  a/"A rather long label" -- b/B -- c/"Another label" -- d/D -- e/"E e e e e" -- a;
  a -- c; b -- d; c -- e;
};"""
NAMES = ["a", "b", "c", "d", "e"]


def core_match(g: dict) -> float | None:
    """Largest distance (pt) between the drawn centres and the core's own layout of the request
    the library sent, after moving both so the first vertex is at the origin; None without the
    module."""
    try:
        import graph_draw_core
    except ImportError:
        return None
    q = g["request"]
    centres = [(x + (x1 + x2) / 2, y + (y1 + y2) / 2) for _, x, y, x1, y1, x2, y2 in g["vertices"]]
    pos = graph_draw_core.layout(  # ty: ignore[missing-attribute]
        q["n"], [tuple(e) for e in q["edges"]], [tuple(s) for s in q["sizes"]], q["settings"]
    )
    (ax, ay), (bx, by) = centres[0], pos[0]
    return max(
        max(abs((x - ax) - (p - bx)), abs((y - ay) - (q - by)))
        for (x, y), (p, q) in zip(centres, pos, strict=True)
    )


def checks(backend: str) -> None:
    escape = backend == "ffi"
    key = f", graph-draw backend={backend}"
    tag = f"[{backend}] "
    got, err = run(f"basic-{backend}", G.replace("OPTS", key), escape)
    if not got:
        report(tag + "draws a graph", False, err)
        return
    g = got[0]
    report(tag + "draws a graph", g["backend"] == backend and [v[0] for v in g["vertices"]] == NAMES, err)
    report(tag + "boxes don't overlap", not overlaps(g), str(overlaps(g)))
    if backend == "ffi":
        d = core_match(g)
        if d is None:
            print("skip the core comparison (no graph_draw_core module)")
        else:
            report(tag + "the same layout as the core run directly", d < 1e-3, f"{d:.3g} pt")
    again, _ = run(f"again-{backend}", G.replace("OPTS", key), escape)
    report(tag + "the same drawing every time", bool(again) and again[0]["vertices"] == g["vertices"])
    seeded, _ = run(f"seed-{backend}", G.replace("OPTS", key + ", random seed=3"), escape)
    report(tag + "random seed changes the layout", bool(seeded) and seeded[0]["vertices"] != g["vertices"])
    wide, _ = run(f"gap-{backend}", G.replace("OPTS", key + ", node distance=3cm"), escape)
    span = lambda r: max(v[1] for v in r["vertices"]) - min(v[1] for v in r["vertices"])  # noqa: E731
    report(tag + "node distance spreads the drawing", bool(wide) and span(wide[0]) > 1.5 * span(g))
    tree = r"\tikz \graph [graph-draw layout, graph-draw preset=mindmap, nodes={draw}OPTS]"
    tree += r" { r -- {a -- {c, d}, b} };"
    mind, err = run(f"mindmap-{backend}", tree.replace("OPTS", key), escape)
    report(tag + "graph-draw preset=mindmap", bool(mind) and not overlaps(mind[0]), err)
    _, err = run(
        f"settings-{backend}", G.replace("OPTS", key + ', graph-draw settings={"restarts": 1}'), escape
    )
    report(tag + "graph-draw settings are passed on", not err, err)
    _, err = run(f"bad-{backend}", G.replace("OPTS", key + ', graph-draw settings={"no_such": 1}'), escape)
    report(tag + "unknown settings are refused", "no_such" in err, err)
    awk = r"\tikz \graph [graph-draw layout, nodes={draw}OPTS] { a -> b -> c -> a; a -> b; b -> a; a -- d };"
    got, err = run(f"awkward-{backend}", awk.replace("OPTS", key), escape)
    report(
        tag + "a digraph, repeated edges",
        bool(got) and len(got[0]["vertices"]) == 4 and not overlaps(got[0]),
        err,
    )
    comp = r"\tikz \graph [graph-draw layout, nodes={draw}OPTS] { a -- b; c -- d -- e; f };"
    got, err = run(f"components-{backend}", comp.replace("OPTS", key), escape)
    report(
        tag + "several components", bool(got) and len(got[0]["vertices"]) == 6 and not overlaps(got[0]), err
    )
    one, err = run(
        f"one-{backend}", r"\tikz \graph [graph-draw layoutOPTS] { a };".replace("OPTS", key), escape
    )
    report(tag + "one node", bool(one) and len(one[0]["vertices"]) == 1, err)


def main() -> int:
    checks("ffi")
    checks("lua")
    got, err = run("auto-escape", G.replace("OPTS", ""))
    report("auto: ffi with --shell-escape", bool(got) and got[0]["backend"] == "ffi", err)
    got, err = run("auto-plain", G.replace("OPTS", ""), escape=False)
    report("auto: the Lua port without it", bool(got) and got[0]["backend"] == "lua", err)
    _, err = run("ffi-plain", G.replace("OPTS", ", graph-draw backend=ffi"), escape=False)
    report("ffi without --shell-escape says why", "--shell-escape" in err, err)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
