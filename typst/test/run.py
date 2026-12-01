"""Checks the Typst package through Typst itself: make test (from typst/).

Each check writes a small document into typst/test/.out/ (Typst, a snap on some systems, can't
read /tmp) and reads back the layout the package records as metadata, or the error.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # typst/: the project root for Typst
OUT = HERE / ".out"
TYPST = os.environ.get("TYPST", "typst")
HEADER = '#import "/graph-draw/lib.typ": *\n#set page(width: auto, height: auto, margin: 1em)\n'

failed = 0


def report(name: str, ok: bool, detail: str = "") -> None:
    global failed
    print(("ok   " if ok else "FAIL ") + name + (f": {detail}" if detail and not ok else ""))
    failed += not ok


def run(name: str, body: str, query: str = "<graph-draw>") -> tuple[list | None, str]:
    """The metadata values at `query` in the document, or None and Typst's error."""
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{name}.typ"
    path.write_text(HEADER + body)
    proc = subprocess.run(
        [TYPST, "eval", f"query({query}).map(it => it.value)", "--in", str(path), "--root", str(ROOT)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None, proc.stderr
    return json.loads(proc.stdout), proc.stderr


def overlaps(m: dict) -> list[tuple[int, int]]:
    boxes = [
        (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        for (x, y), (w, h) in zip(m["centres"], m["sizes"], strict=True)
    ]
    return [
        (i, j)
        for i, a in enumerate(boxes)
        for j, b in enumerate(boxes[i + 1 :], i + 1)
        if a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5
    ]


G = """((("a", "b"), ("b", "c"), ("c", "d"), ("d", "e"), ("e", "a"), ("a", "c"), ("b", "d"), ("c", "e")),
  nodes: (a: [A rather long label], b: [B], c: [Another label], d: [D], e: [E e e e e]))"""


def main() -> int:
    # 1. a drawing, its boxes, and the core's own layout of the same boxes
    got, err = run("basic", f"#graph-draw{G}")
    if got is None:
        report("draws a graph", False, err)
        return 1
    m = got[0]
    report("draws a graph", len(m["names"]) == 5 and len(m["edges"]) == 8)
    report("boxes don't overlap", not overlaps(m), str(overlaps(m)))
    try:
        import graph_draw_core

        index = {k: i for i, k in enumerate(m["names"])}
        pairs = [
            (index[a], index[b])
            for a, b in [
                ("a", "b"),
                ("b", "c"),
                ("c", "d"),
                ("d", "e"),
                ("e", "a"),
                ("a", "c"),
                ("b", "d"),
                ("c", "e"),
            ]
        ]
        gap = 2.5 * 11  # 2.5em at Typst's default 11pt
        pos = graph_draw_core.layout(  # ty: ignore[missing-attribute]
            5,
            pairs,
            [tuple(s) for s in m["sizes"]],
            json.dumps({"preset": "diagram", "seed": 0, "edge_strut_length": gap}),
        )
        x0 = min(x - w / 2 for (x, _), (w, _) in zip(pos, m["sizes"], strict=True))
        y0 = min(y - h / 2 for (_, y), (_, h) in zip(pos, m["sizes"], strict=True))
        err_pt = max(
            max(abs(x - x0 - a), abs(y - y0 - b)) for (x, y), (a, b) in zip(pos, m["centres"], strict=True)
        )
        report("the same layout as the core run directly", err_pt < 1e-6, f"{err_pt:.3g} pt")
    except ImportError:
        print("skip the core comparison (no graph_draw_core module)")

    # 2. settings
    again, _ = run("again", f"#graph-draw{G}")
    report("the same drawing every time", again == got)
    seeded, _ = run("seed", f"#graph-draw{G[:-1]}, seed: 3)")
    report("seed changes the layout", seeded is not None and seeded[0]["centres"] != m["centres"])
    wide, _ = run("gap", f"#graph-draw{G[:-1]}, gap: 8em)")
    span = lambda r: max(x for x, _ in r["centres"]) - min(x for x, _ in r["centres"])  # noqa: E731
    report("gap spreads the drawing", wide is not None and span(wide[0]) > 1.5 * span(m))
    mind, err = run(
        "mindmap", '#graph-draw((("r", "a"), ("r", "b"), ("a", "c"), ("a", "d")), preset: "mindmap")'
    )
    report("preset: mindmap", mind is not None and not overlaps(mind[0]), err)
    _, err = run("bad", f"#graph-draw{G[:-1]}, settings: (no_such: 1))")
    report("unknown settings are refused", "no_such" in err, err)
    _, err = run("badedge", '#graph-draw((("a", "b", "c", "d"),))')
    report("a malformed edge is refused", "an edge is (a, b)" in err, err)

    # 3. awkward graphs
    awk, err = run(
        "awkward",
        '#graph-draw((("a", "b"), ("b", "c"), ("c", "a"), ("a", "a"), ("a", "b"), ("b", "a")),'
        " directed: true)",
    )
    report("directed, loops, repeated edges", awk is not None and len(awk[0]["edges"]) == 6, err)
    comp, err = run("components", '#graph-draw((("a", "b"), ("c", "d")), nodes: ("a", "b", "c", "d", "e"))')
    report(
        "several components", comp is not None and len(comp[0]["names"]) == 5 and not overlaps(comp[0]), err
    )
    one, err = run("one", '#graph-draw((), nodes: ("a",))')
    none, err2 = run("none", "#graph-draw(())")
    report("one node, and none", one is not None and len(one[0]["names"]) == 1 and none == [], err + err2)
    lab, err = run("labels", "#graph-draw(((1, 2, [label]), (2, 3)), nodes: (1, 2, 3))")
    report("integer names and edge labels", lab is not None and lab[0]["names"] == ["1", "2", "3"], err)

    # 4. the lower-level functions
    low, err = run(
        "layout",
        "#metadata(layout(3, ((0, 1), (1, 2)), sizes: ((20pt, 10pt),) * 3, gap: 30pt)) <out>",
        "<out>",
    )
    report("layout() gives centres", low is not None and len(low[0]) == 3, err)
    arr, err = run("arrange", f"#context [#metadata(arrange{G}) <out>]", "<out>")
    report("arrange() gives named centres", arr is not None and sorted(arr[0]) == list("abcde"), err)
    _, err = run("examples", (HERE / "examples.typ").read_text().split("\n", 1)[1])
    report("the Fletcher and CeTZ examples compile", "error" not in err, err)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
