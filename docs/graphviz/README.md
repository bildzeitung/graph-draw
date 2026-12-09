# A Graphviz layout engine (5.6)

Graphviz loads layout engines as plugins, chosen with `-K`. [`graphviz/`](../../graphviz/README.md) is now such a plugin, `graphdraw`, built over the Rust core's static C library ([`docs/port/`](../port/README.md)):

```bash
dot -Kgraphdraw -Tsvg diagram.gv > diagram.svg
```

Each node is laid out as a box of the size Graphviz gives it, and edges are routed by neato's own router, so `splines`, every output format and every Graphviz binding work as with neato. It was scored through Graphviz's own command line, beside neato, sfdp, fdp and dot (research program 5.6, Nov 30, 2026; rerun Dec 8 with edges routed round the boxes by default).

**Result: the best-scoring diagram layout in Graphviz, at every size.**
- **Diagrams:** on the sized study's 285 graphs, drawn as labelled boxes, graphdraw's balanced diagram score is 1.66. dot scores 2.64, neato with `overlap=prism` 2.90, sfdp with `overlap=prism` 2.92 and fdp 3.52; neato and sfdp as they come (3.39, 3.77) leave boxes overlapping. Regret is against the best layout per graph, and 1 is best everywhere.
- **Edges round the boxes.** Since Dec 8 the engine routes edges with `splines=true` by default, keeping 1 pt round each box (`esep=+1`); neato's own margin, 3.2 pt, made the router give up on almost every drawing. No edge runs through a box on any of the 285 graphs. With straight lines, the median was 5, and the score 2.26.
- **Where it leads:** edges. Against neato with PRISM on the Rome graphs, edges are more even on 94% of graphs (median edge-length variation 0.22 against 0.45), and fewer run through boxes on 86% (0 against 14).
- **Where it loses: crossings.** Routed edges bend round boxes and cross more: a median 21 on Rome graphs, against 15 with straight lines, 11 for neato with PRISM and 9 for sfdp with PRISM. dot draws 47.
- **By size:** it now leads in every Rome size band, by more as graphs grow: 1.22 against 1.94 at 10–29 vertices, and 2.23 against dot's 3.62 at 90–110. With straight lines, dot was ahead from 50 vertices.
- **Trees:** 1.29, and 1.30 with `gd_preset=mindmap`, against 2.21 for sfdp with PRISM, the best of Graphviz's own. Edges are more even on every tree.
- **Classic graphs** (cubes, Petersen, ...): 1.40 against dot's 1.62.

**Speed.** A median graph takes 94 ms, against 14–19 ms for neato and sfdp and 11 ms for dot: the `diagram` preset's restarts on graphs of up to 110 vertices, and the routing. Routing grows steeply with size (about 2 s at 200 nodes, a minute at 1,000), so the engine routes by default only graphs of at most 600 nodes and edges together, and draws straight lines above that. `splines` set on the graph always wins.

**Large graphs.** On the 20 tsNET graphs (72–4,941 vertices, small fixed boxes), native sfdp is better: faster on every graph (0.8–1.4 s for the four graphs over 4,000 vertices, against 1.4–18 s), with fewer crossings on 17 of 20 and lower stress on 11. graphdraw is faster than neato on 10, including the four largest (1.5–18 s against 34–72 s), with fewer crossings on 14. The five smallest are within the routing limit, so their edges are now routed, which takes 0.1–2.7 s; the positions, and so these crossings and stress, are as before. neato has the lowest stress throughout. In Cytoscape.js, graphdraw beat fcose on these graphs ([`docs/cytoscape/`](../cytoscape/README.md)); sfdp is a stronger opponent.

| 285 labelled graphs | graphdraw | dot | neato, PRISM | sfdp, PRISM | neato | fdp | sfdp |
|---|---:|---:|---:|---:|---:|---:|---:|
| balanced diagram score | **1.66** | 2.64 | 2.90 | 2.92 | 3.39 | 3.52 | 3.77 |
| median crossings | 10 | 24 | 7 | 5 | 1 | 10 | 2 |
| median edges through boxes | **0** | **0** | 7 | 8 | 4 | 9 | 6 |
| median edge-length variation | 0.21 | 1.11 | 0.44 | 0.57 | 0.51 | 0.34 | 0.50 |
| median overlapping box pairs | 0 | 0 | 0 | 0 | 20 | 0 | 13 |
| median ms | 94 | 11 | 17 | 19 | 14 | 64 | 16 |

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
- **Edges** go through neato's `spline_edges`, which the neato plugin exports, so `splines=true`, `ortho` and the others work. Unset, `splines` is `true` up to 600 nodes and edges together and `line` above, with `esep=+1` unless given. If the router can't be found, edges are straight and loops go round the node's right side.
- **Graphviz doesn't install the headers** for its layout helpers, so the plugin declares the ten functions and two globals it uses as libgvc 16 exports them. That is the usual way for engines outside Graphviz's tree, but it ties the plugin to that ABI. Only the plugin's library record is exported; the core is linked in statically.
- **Checked** by [`graphviz/test.sh`](../../graphviz/test.sh) through `dot` and `neato`: no overlapping boxes, seeds, presets, the gap, settings and refused settings, `splines=true`, routing by default, `esep`, the size limit, digraphs with loops and repeated edges, components, and empty graphs. The engine's positions match the core's run directly to within 0.05 pt (JSON rounding).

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
