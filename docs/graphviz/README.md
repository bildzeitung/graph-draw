# A Graphviz layout engine (5.6)

Graphviz loads layout engines as plugins, chosen with `-K`. [`graphviz/`](../../graphviz/README.md) is now such a plugin, `graphdraw`, built over the Rust core's static C library ([`docs/port/`](../port/README.md)):

```bash
dot -Kgraphdraw -Tsvg diagram.gv > diagram.svg
```

Each node is laid out as a box of the size Graphviz gives it, and edges are routed by neato's own router, so `splines`, every output format and every Graphviz binding work as with neato. It was scored through Graphviz's own command line, beside neato, sfdp, fdp and dot (research program 5.6, Nov 30, 2026).

**Result: the best-scoring diagram layout in Graphviz, but not on every count.**
- **Diagrams:** on the sized study's 285 graphs, drawn as labelled boxes, graphdraw's balanced diagram score is 2.26. dot scores 2.66, neato with `overlap=prism` 2.92, sfdp with `overlap=prism` 2.94 and fdp 3.55; neato and sfdp as they come (3.41, 3.79) leave boxes overlapping. Regret is against the best layout per graph, and 1 is best everywhere.
- **Where it leads:** edges. Against neato with PRISM on the Rome graphs, edges are more even on 95% of graphs (median edge-length variation 0.21 against 0.45) and fewer run through boxes on 76% (median 10 against 14). Areas are level.
- **Where it loses: crossings.** neato with PRISM draws fewer on 64% of Rome graphs and sfdp with PRISM on 75% (medians 15, 11 and 9). Counted on the straight lines between node centres instead of the drawn edges, the three are level (361, 370 and 365 crossings over 12 graphs), so the difference lies in crossings close to nodes, where drawn edges stop at the box border.
- **By size:** it leads at 10–49 Rome vertices (1.29 against 1.94 for the next best, then 2.09 against 2.67). From 50 vertices dot is ahead, narrowly at 50–69 (3.16 against 3.23), then 3.38 against 3.92 and 3.68 against 4.40. dot draws three times the crossings but routes every edge round the boxes.
- **Trees:** with `gd_preset=mindmap`, 1.30 against 2.21 for sfdp with PRISM, the best of Graphviz's own. Edges are more even on every tree, and drawings smaller than neato's with PRISM on 70%.
- **Classic graphs** (cubes, Petersen, ...): 1.52 against dot's 1.62 and 2.00 for neato with PRISM.

**Speed.** A median graph takes 63 ms, against 13–20 ms for neato and sfdp and 11 ms for dot. That is the `diagram` preset's restarts on graphs of up to 100 vertices.

**Large graphs.** On the 20 tsNET graphs (72–4,941 vertices, small fixed boxes), native sfdp is better: faster on every graph (0.8–1.4 s for the four graphs over 4,000 vertices, against 1.4–18 s), with fewer crossings on 17 of 20 and lower stress on 11. graphdraw is faster than neato on 10, including the four largest (1.4–18 s against 35–72 s), with fewer crossings on 14. neato has the lowest stress throughout. In Cytoscape.js, graphdraw beat fcose on these graphs ([`docs/cytoscape/`](../cytoscape/README.md)); sfdp is a stronger opponent.

| 285 labelled graphs | graphdraw | dot | neato, PRISM | sfdp, PRISM | neato | fdp | sfdp |
|---|---:|---:|---:|---:|---:|---:|---:|
| balanced diagram score | **2.26** | 2.66 | 2.92 | 2.94 | 3.41 | 3.55 | 3.79 |
| median crossings | 7 | 24 | 7 | 5 | 1 | 10 | 2 |
| median edges through boxes | 5 | 0 | 7 | 8 | 4 | 9 | 6 |
| median edge-length variation | 0.20 | 1.11 | 0.44 | 0.57 | 0.51 | 0.34 | 0.50 |
| median overlapping box pairs | 0 | 0 | 0 | 0 | 20 | 0 | 13 |
| median ms | 63 | 11 | 17 | 20 | 13 | 69 | 16 |

Full tables, by group, size band and pair: [`tables.md`](tables.md).

## Against the sized study

The sized study ([`docs/sized/`](../sized/README.md)) found graph-draw drawing fewer crossings than neato with PRISM on 72% of Rome graphs. Here it draws more. Three things differ. Here Graphviz is native 16.1.2, not the WebAssembly build in `analysis/baselines/`. Boxes are sized by Graphviz from label text, not set directly. And crossings are counted on the drawn edges, between edges with no common node, rather than on centre lines. On centre lines the layouts are level, so most of the difference is in what is counted. Edge evenness and edges through boxes agree with the sized study.

## The study

- **Graphs:** the sized study's 225 Rome graphs, 40 trees and 20 classic graphs. Nodes are boxes (`shape=box`, Helvetica) labelled with made-up words as long as the sized study's boxes (3–16 characters), as in the Mermaid study ([`docs/mermaid/`](../mermaid/README.md)). 3 seeds per layout (`start`), 1 for dot.
- **Layouts**, as Graphviz users run them: `neato` and `sfdp` as they come, the same with `overlap=prism` (the usual setting for labelled nodes), `fdp` (which removes overlaps itself), `dot`, and graphdraw (`-Kgraphdraw`, diagram preset, 0.5 in between boxes; the mindmap preset too on trees).
- **Scores** on what Graphviz wrote (`-Tjson`): node boxes as sized, edges as drawn splines, resampled every point. (Until Nov 30, 2026 they were sampled at 9 points per spline, which missed some edges through boxes for every layout; the tables were rerun with the fix, and nothing else changed.) The diagram score of the Mermaid study: crossings between edges with no common node, area over node area, edges through boxes, variation of drawn edge lengths, and overlapping box pairs.
- **Large graphs:** the 20 tsNET graphs with 0.3 in fixed boxes. graphdraw, sfdp and neato as they come; time, crossings and stress.
- **Graphviz** 16.1.2, built from source with GTS, which PRISM needs. Debian and Ubuntu packages include GTS.

## The plugin

- **Starts as neato does**: binds Graphviz's records, sizes each node from its label and shape, then calls `gd_layout` with the boxes in points, the gap and the settings from graph attributes (`gd_preset`, `gd_gap`, `gd_settings`, `start`).
- **Edges** go through neato's `spline_edges`, which the neato plugin exports, so `splines=true`, `ortho` and the others work. If it can't be found, edges are straight and loops go round the node's right side.
- **Graphviz doesn't install the headers** for its layout helpers, so the plugin declares the ten functions and two globals it uses as libgvc 16 exports them. That is the usual way for engines outside Graphviz's tree, but it ties the plugin to that ABI. Only the plugin's library record is exported; the core is linked in statically.
- **Checked** by [`graphviz/test.sh`](../../graphviz/test.sh) through `dot` and `neato`: no overlapping boxes, seeds, presets, the gap, settings and refused settings, `splines=true`, digraphs with loops and repeated edges, components, and empty graphs. The engine's positions match the core's run directly to within 0.05 pt (JSON rounding).

## Pictures

SVG drawings of a 52-vertex Rome graph and a 40-vertex tree with each layout: [`pictures/`](pictures/).

| graphdraw | neato, `overlap=prism` |
|---|---|
| ![graphdraw](pictures/rome_grafo1437_52--graphdraw.svg) | ![neato with PRISM](pictures/rome_grafo1437_52--neato-prism.svg) |

## Reproducing

```bash
cd graphviz && make install && make test && cd ..                 # GRAPHVIZ=prefix for a local Graphviz
uv run python analysis/graphviz.py run --graphviz PREFIX           # 5,535 layouts, a minute or two
uv run python analysis/graphviz.py scale --graphviz PREFIX         # the tsNET graphs, a few minutes
uv run python analysis/graphviz.py analyse > docs/graphviz/tables.md
uv run python analysis/graphviz.py pictures --graphviz PREFIX
```

`PREFIX` defaults to `~/.local/opt/graphviz-16.1.2`.
