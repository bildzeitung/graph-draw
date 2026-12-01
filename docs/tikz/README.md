# A TikZ graph drawing library (5.5)

TikZ's graph drawing library (pgf, `\usetikzlibrary{graphdrawing}`) runs layouts written in Lua inside LuaTeX. [`tikz/`](../../tikz/README.md) is such a library, `graphdraw`, declared just like TikZ's own spring layouts:

```latex
\usetikzlibrary{graphs, graphdrawing}
\usegdlibrary{graphdraw}
\tikz \graph [graph-draw layout, nodes={draw}] { a/"A rather long label" -- b/B -- c/"Another one" -- a; c -- d };
```

Each node is laid out as a box of its TikZ size. LuaTeX loads compiled code only with `--shell-escape`, so the library has two backends:
- **`ffi`** runs the Rust core through LuaTeX's `ffi`, and needs `lualatex --shell-escape`.
- **`lua`** runs [`core.lua`](../../tikz/pgf/gd/graphdraw/core.lua), a port of the whole core to Lua (about 900 lines), and needs nothing at all.

With the default, `graph-draw backend=auto`, the library uses `ffi` when it can and the Lua port otherwise. Both backends were scored inside LuaTeX 1.17 (TeX Live 2023) with pgf 3.1.10, against TikZ's own automatic layouts (research program 5.5, Dec 1, 2026).

**Result: the best diagram layout in TikZ, and far faster than TikZ's force-directed layouts, even in pure Lua.**
- **Diagrams:** on the sized study's 285 graphs, drawn as labelled boxes, graph-draw's balanced diagram score is 2.91. The best of TikZ's is Walshaw's spring-electrical layout with 2.5 cm between nodes, at 4.86. At TikZ's default 1 cm, its spring layouts pile labelled boxes on top of each other (median 248 overlapping pairs for `spring layout`, 74 for `spring electrical layout`), so they also ran with 2.5 cm. Regret is against the best layout per graph, and 1 is best everywhere.
- **Where it leads:** against each of TikZ's spring layouts at 2.5 cm, edges are more even on 98–100% of Rome graphs (median edge-length variation 0.18 against 0.33–0.74), with fewer edges through boxes on 92–97% and fewer overlapping boxes on 94–99%. Its drawings are smaller than Walshaw-wide's on 62%.
- **Where it loses:** crossings. The spring layouts draw fewer on 75–85% of Rome graphs, mostly by overlapping boxes: walshaw-wide, which overlaps least, still has 4 overlapping pairs and 11 crossings at the median, against graph-draw's 0 and 17. `layered layout` never overlaps, but draws seven times the crossings (median 120).
- **By size:** graph-draw leads every Rome size band, from 1.65 against 2.74 at 10–29 vertices to 5.28 against 8.40 at 90–110.
- **Trees:** with `graph-draw preset=mindmap`, 1.88, against 2.50 for `tree layout`, which draws half the area but much less even edges (median variation 0.54 against 0.08). Plain `diagram` scores 1.89.
- **Classic graphs:** 1.80 against `layered layout`'s 2.48.

**Speed.** With `ffi`, a median Rome graph takes 0.04 s at 10–29 vertices and 0.59 s at 90–110 (CPU time of the layout in LuaTeX). TikZ's spring layouts take 0.7–1.9 s and 24–85 s over the same sizes, Walshaw's 0.7 s and 24 s, and `layered layout` 0.12 s and 6.2 s.

| 285 labelled graphs | graph-draw (ffi) | graph-draw (Lua) | Walshaw, 2.5 cm | Walshaw | spring electrical, 2.5 cm | spring, 2.5 cm | spring electrical | layered | spring |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| balanced diagram score | **2.91** | **2.91** | 4.86 | 5.50 | 5.53 | 6.03 | 6.31 | 7.45 | 8.06 |
| median crossings | 8 | 8 | 6 | 0 | 2 | 0 | 0 | 76 | 0 |
| median edges through boxes | 3 | 3 | 8 | 26 | 14 | 45 | 59 | 36 | 252 |
| median edge-length variation | 0.17 | 0.17 | 0.33 | 0.53 | 0.54 | 0.69 | 0.66 | 1.15 | 0.59 |
| median overlapping box pairs | 0 | 0 | 3 | 33 | 10 | 48 | 74 | 0 | 248 |
| median ms (LuaTeX) | 139 | 2,265 | 5,145 | 5,059 | 15,537 | 5,178 | 15,310 | 1,020 | 5,367 |

Full tables, by group, size band and pair: [`tables.md`](tables.md).

## The Lua port

Without `--shell-escape` the library runs the Lua port, which gives the same layouts as the core, only slower.

**Same layouts.** [`port.csv`](port.csv) runs the port under `texlua` and the core on the same 975 requests: the 285 graphs with 3 seeds, with boxes about TikZ's size, plus the 40 trees with the mindmap preset.
- **`diagram` preset:** 834 of 855 layouts are the core's to within 10⁻⁶ pt (the largest difference among them is 2.4 × 10⁻¹⁰ pt).
- **`mindmap` preset:** 72 of 120 are the same.
- **Why some differ:** the others keep a different one of the 8 starts. A start is chosen by score, and the last bits of `sin`, `cos`, `atan2` and `hypot` differ between the C library LuaTeX calls and Rust's, which tips near-ties. With one start the port and the core agree to 10⁻⁹ pt on every graph.
- **Neither way better:** where they differ, the port draws more crossings in 1 and 2 layouts and fewer in none, and smaller drawings in 12 and 28, larger in 9 and 20.
- **Inside TikZ:** the two backends score the same, 2.91 on all graphs and 3.28 on Rome graphs. On the paired Rome comparison they differ on 0–2% of graphs for each score.

**Slower, but still faster than TikZ's spring layouts.** Under `texlua` the port takes a median 24 times the core's time (1.3 s against 0.055 s per layout). Inside TikZ the gap is 16 times: a median of 2.3 s against 0.14 s, and 10.4 s against 0.59 s at 90–110 Rome vertices. That is level with TikZ's fastest force-directed layout, Walshaw's, at 10–29 vertices (0.72 s against 0.70 s) and faster than all of them from 30 vertices: 10.4 s against 24–85 s at 90–110. A thesis or paper with a few diagrams compiles in seconds either way.

**Large graphs.** On the 20 tsNET graphs (72–4,941 vertices, 0.3 in boxes), graph-draw lays out every graph with both backends: `ffi` in 0.07–51 s, the Lua port in 6–13 times as long (0.9–549 s; CA-GrQc, the densest, is the slowest for both). TikZ's `spring layout` and `spring electrical layout` take 7–21 s at 72 vertices and 405–928 s at 419, and time out (900 s) on every graph of 1,000 vertices or more. On the 10 graphs both run, `spring layout` never draws fewer crossings than graph-draw, but has lower stress on 6; `spring electrical layout` draws fewer crossings on 5 (can_96, rajat11, visbrazil, netscience, dwt_419) and has lower stress on 1. The two backends give the same crossings and stress on 16 of the 20 graphs; on price_1000, CA-GrQc, EVA and us_powergrid crossings differ by 0.02–3%.

## The study

- **Graphs:** the sized study's 225 Rome graphs, 40 trees and 20 classic graphs, as in the Graphviz, Mermaid and Typst studies. Nodes are TikZ's `draw, rectangle` in LaTeX's default 10 pt font, labelled with made-up words of 3–16 characters. Every layout gets the same nodes. 3 seeds per layout (`random seed`), 1 for the deterministic `layered` and `tree` layouts.
- **Layouts:** graph-draw with `ffi` and with the Lua port (diagram preset, TikZ's default `node distance` of 1 cm between boxes), and with the mindmap preset on trees. TikZ 3.1.10's `spring layout`, `spring electrical layout` and `spring electrical Walshaw 2000 layout`, each at its default and with `node distance=2.5cm`, `layered layout`, and `tree layout` on trees, all otherwise at their defaults.
- **Edges:** as TikZ drew them, straight between the node borders, read back from pgf's binding by [`gdcapture.lua`](../../tikz/test/gdcapture.lua) and resampled every point before scoring.
- **Scores:** the diagram score of the Mermaid, Graphviz and Typst studies: crossings between edges with no common node, area over node area, edges through boxes, variation of drawn edge lengths, and overlapping box pairs.
- **Times:** CPU time (`os.clock`) of pgf's run of the layout in LuaTeX, per graph, so TeX's own start-up isn't counted. 16 documents at a time on 24 cores.
- **Large graphs:** the 20 tsNET graphs with 0.3 in fixed boxes; graph-draw with both backends, `spring layout` and `spring electrical layout`; time, crossings and stress, 4–8 documents at a time.
- **The port check:** [`analysis/tikz.py port`](../../analysis/tikz.py) runs `core.lua` under `texlua` and the Python module of the core on the same requests, with boxes 5 pt a character plus 7 pt wide and 16 pt high.

## Pictures

PDF drawings by lualatex of a 52-vertex Rome graph and a 40-vertex tree, converted to SVG: [`pictures/`](pictures/).

| graph-draw | spring electrical, 2.5 cm |
|---|---|
| ![graph-draw](pictures/rome_grafo1437_52--graph-draw.svg) | ![spring electrical, 2.5 cm](pictures/rome_grafo1437_52--spring-electrical-wide.svg) |
| ![graph-draw mindmap](pictures/tree_tree_40_2--graph-draw-mindmap.svg) | ![tree layout](pictures/tree_tree_40_2--tree.svg) |

## Reproducing

```bash
cd tikz && make && make test && cd ..
uv run python analysis/tikz.py run -j 16             # 7,285 layouts, about 55 minutes
uv run python analysis/tikz.py scale --timeout 900   # the tsNET graphs, about 2 hours
uv run python analysis/tikz.py port                  # the Lua port against the core
uv run python analysis/tikz.py analyse > docs/tikz/tables.md
uv run python analysis/tikz.py pictures
```

`run`, `scale` and `pictures` need `lualatex` with pgf's graph drawing library (TeX Live), and `pictures` needs `pdftocairo`.
