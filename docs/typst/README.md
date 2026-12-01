# A Typst package (5.4)

Typst loads WebAssembly plugins that take and return byte buffers. [`typst/graph-draw/`](../../typst/graph-draw/README.md) is a Typst package, `graph-draw`, that runs the Rust core as such a plugin, so Typst documents can lay out graphs with nothing outside Typst:

```typ
#import "@local/graph-draw:0.1.0": graph-draw
#graph-draw((("a", "b"), ("b", "c"), ("c", "a"), ("c", "d")), nodes: (a: [Alpha], d: [$x^2$]))
```

Each node is measured by Typst and laid out as a box of that size. The package draws straight edges clipped at the boxes, arrowheads, loops and edge labels, and `arrange` returns the positions for drawing with CeTZ or Fletcher. It was scored inside Typst 0.15.1 against the only automatic layouts Typst has so far: Graphviz compiled to WebAssembly, through `diagraph-layout` (which `autograph` draws with Fletcher) (research program 5.4, Nov 30, 2026).

**Result: the best diagram layout in Typst, but slower.**
- **Diagrams:** on the sized study's 285 graphs, drawn as labelled boxes, graph-draw's balanced diagram score is 2.44. dot scores 2.97, neato with `overlap=false` 3.44, sfdp with `overlap=false` 3.50 and fdp 3.82; neato and sfdp as they come (3.97, 4.25) leave boxes overlapping. Regret is against the best layout per graph, and 1 is best everywhere.
- **Where it leads:** edges are more even than neato's and sfdp's on every Rome graph (median edge-length variation 0.19 against 0.49 and 0.53), and drawings are smaller than neato's on 82%. It draws fewer crossings than neato on 58% of Rome graphs (31% more); against sfdp crossings are level (48% fewer, 41% more).
- **Where it loses:** edges through boxes. neato has fewer on 54% of Rome graphs (graph-draw on 33%), and dot routes every edge round the boxes.
- **By size:** it leads up to 69 Rome vertices (1.24 against 1.78 for the next best at 10–29, 2.22 against 2.94 at 30–49, 3.62 against dot's 3.75 at 50–69). From 70 vertices dot is ahead (4.40 against 4.83, then 4.98 against 5.63), though it draws two to three times the crossings.
- **Trees:** with `preset: "mindmap"`, 1.29 against 2.16 for neato, the best of Graphviz's. Edges are more even on every tree.
- **Classic graphs:** 1.43 against dot's 1.58.

**Speed: about ten times slower than Graphviz in Typst.** Typst interprets WebAssembly, so the core runs some 25 times slower than natively, and the `diagram` preset tries 8 starts. A median Rome graph takes 0.35 s at 10–29 vertices, 1.1 s at 30–49, 2.1 s at 50–69 and 4.8 s at 90–110. Graphviz in Typst takes 0.04–0.96 s over the same sizes. Typst caches plugin results, so `typst watch` only pays this when the graph changes.

**One start instead of eight (`settings: (restarts: 1)`)** is about 8 times faster, as fast as Graphviz (0.04 s at 10–29 vertices, 0.6 s at 90–110), and still the best overall score (2.71, against dot's 2.97). The cost is crossings: one start draws more than eight on 80% of Rome graphs (median 21 against 16), and more than neato on 67%. The package keeps eight as the default.

| 285 labelled graphs | graph-draw | 1 start | dot | neato, no overlap | sfdp, no overlap | fdp | neato | sfdp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| balanced diagram score | **2.44** | 2.71 | 2.97 | 3.44 | 3.50 | 3.82 | 3.97 | 4.25 |
| median crossings | 8 | 11 | 24 | 9 | 8 | 11 | 6 | 1 |
| median edges through boxes | 4 | 5 | 0 | 4 | 5 | 8 | 8 | 14 |
| median edge-length variation | 0.18 | 0.18 | 1.00 | 0.46 | 0.53 | 0.32 | 0.36 | 0.55 |
| median overlapping box pairs | 0 | 0 | 0 | 0 | 0 | 0 | 3 | 27 |
| median ms (Typst) | 1,144 | 153 | 113 | 197 | 180 | 547 | 205 | 160 |

Full tables, by group, size band and pair: [`tables.md`](tables.md).

**Large graphs.** On the 20 tsNET graphs (72–4,941 vertices, 0.3 in boxes), graph-draw is faster than sfdp in Typst on 10, including three of the four largest (us_powergrid 17 s against 49 s, 3elt 21 s against 117 s), and slower on dense graphs (CA-GrQc 277 s against 120 s). sfdp draws fewer crossings on 17 and has lower stress on 11. neato fails ("plugin panicked") on every graph of 2,000 vertices or more, and is slower than both from 135 vertices (price_1000: 130 s against 2.4 s), though it has the lowest stress where it runs.

## Against the Graphviz study

In native Graphviz ([`docs/graphviz/`](../graphviz/README.md)), neato and sfdp with PRISM drew fewer crossings than graphdraw on most Rome graphs. In Typst graph-draw draws fewer than neato and as many as sfdp. Two things differ. Here graph-draw's edges are straight lines between box borders, as the package draws them, where Graphviz routed them with neato's router. And diagraph-layout's Graphviz gives identical layouts with `overlap=prism` and `overlap=false`, so its build probably lacks GTS, which PRISM needs; that is why this study names the setting `overlap=false`. The balanced scores agree: graph-draw first, dot second.

## The study

- **Graphs:** the sized study's 225 Rome graphs, 40 trees and 20 classic graphs. Nodes are the package's default box (Libertinus Serif 11 pt, 6 pt and 4 pt insets), labelled with made-up words as long as the sized study's boxes (3–16 characters), as in the Graphviz and Mermaid studies. Every layout gets the same boxes, measured by Typst. 3 seeds per layout (`seed`, or Graphviz's `start`), 1 for dot.
- **Layouts:** graph-draw through the package's `layout()` (diagram preset, 2.5 em between boxes; also with one start; the mindmap preset on trees), and through diagraph-layout 0.0.1 neato and sfdp as they come and with `overlap=false`, fdp, and dot, all at their defaults.
- **Edges:** graph-draw's straight and clipped at the boxes, as the package draws them; Graphviz's as its splines. Both are resampled every point before scoring.
- **Scores:** the diagram score of the Mermaid and Graphviz studies: crossings between edges with no common node, area over node area, edges through boxes, variation of drawn edge lengths, and overlapping box pairs.
- **Times:** `typst eval` wall time of a document laying out the graph (all seeds), less that of the same document without the layout, per layout. 8 documents at a time on 24 cores.
- **Large graphs:** the 20 tsNET graphs with 0.3 in fixed boxes; graph-draw, sfdp and neato as they come; time, crossings and stress, 4 documents at a time.

## Pictures

SVG drawings of a 52-vertex Rome graph and a 40-vertex tree, each drawn in Typst: graph-draw by the package, the Graphviz layouts with their own splines: [`pictures/`](pictures/).

| graph-draw | neato, `overlap=false` |
|---|---|
| ![graph-draw](pictures/rome_grafo1437_52--graph-draw.svg) | ![neato](pictures/rome_grafo1437_52--neato-nooverlap.svg) |

## Reproducing

```bash
cd typst && make && make test && cd ..
uv run python analysis/typst.py run                  # 2,320 documents, about 12 minutes
uv run python analysis/typst.py scale                # the tsNET graphs, about 25 minutes
uv run python analysis/typst.py analyse > docs/typst/tables.md
uv run python analysis/typst.py pictures
```

Typst downloads diagraph-layout on first use.
