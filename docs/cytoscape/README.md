# A Cytoscape.js extension (5.3.1)

Cytoscape.js is the graph library behind Mermaid's architecture diagrams and mindmaps, and behind many network viewers. Its size-aware layouts are fcose and cose-bilkent. [`js/cytoscape-graph-draw/`](../../js/cytoscape-graph-draw/README.md) is now a Cytoscape.js layout extension that runs graph-draw's Rust core ([`docs/port/`](../port/README.md)) as WebAssembly. It is used like any other layout:

```js
cytoscape.use(graphDraw);
cy.layout({ name: "graph-draw" }).run();
```

It was scored the way a Cytoscape.js user would run it, in Node beside fcose and cose-bilkent at their defaults, on the sized study's 285 diagrams with boxes ([`docs/sized/`](../sized/README.md)), 5 seeds each (research program 5.3.1, Nov 30, 2026).

**Result: it is the best diagram layout in Cytoscape.js.**
- **Diagrams:** balanced diagram score 1.28 over all 285 graphs, against fcose's 1.53 and cose-bilkent's 1.59 (regret against the best layout per graph; 1 is best everywhere). On the Rome graphs it scores 1.31 against 1.57 and 1.73, and it leads every size band from 10 to 110 vertices.
- **Against fcose:** fewer crossings on 78% of Rome graphs, more even edge gaps on 91%, and a smaller drawing on 66% (all p < 10⁻⁹).
- **Against cose-bilkent:** fewer crossings on 82%, smaller on 78% and more even on 88%. Only on edges through boxes does cose-bilkent win (65% of graphs). It leaves big gaps for edges to pass through, at four times the area.
- **Mindmaps:** with `preset: "mindmap"` it beats cose-bilkent, Mermaid's mindmap layout, on trees: 1.10 against 1.17. Drawings are smaller on 68% of trees (p = 0.02) and edges more even on 72% (p = 0.003), with crossings and edges through boxes level.
- **Same layouts as the Python package.** On every score the extension is level with the Python `diagram` and `mindmap` presets (all p ≥ 0.10), at about 30× the speed in the median.
- **Where it loses:** on the 20 classic graphs (cubes, Petersen, platonic solids) cose-bilkent is a little better, 1.19 against 1.25, mostly on edge evenness. These are symmetric graphs, where cose-bilkent's drawings are the familiar ones.

**Speed.** A median diagram takes 118 ms, against 29 ms for fcose and 39 ms for cose-bilkent. Most of that is the `diagram` preset's 8 restarts, which it spends on graphs of up to 100 vertices. Up to 110 vertices it stays under half a second, fast enough to lay out as a user edits. On the 20 tsNET graphs (72–4,941 vertices, 30 px nodes, Cytoscape.js's default) it is faster than fcose on 10 of them:
- 3elt (4,720 vertices): 2.7 s against 6.4 s.
- us_powergrid: 2.4 s against 6.9 s.
- CA-GrQc: 29 s against 201 s.

Its slowest cases are the dense graphs, block_2000 and CA-GrQc, where neighbour-of-neighbour struts are many. On those 20 graphs it also draws fewer crossings than fcose on 14 (EVA 7,198 against 43,473), and more on 5, but its stress is higher on most.

## What it adds to the core

- **Disconnected graphs.** Cytoscape.js graphs often have several components, and the Python reference refuses them. The core now lays out each component on its own, seeded from the given seed, and packs the drawings in rows: tallest first, two edge lengths apart, about square overall (`rust/src/pack.rs`). A connected graph is laid out exactly as before.
- **Faster contacts.** The search for boxes lying on edges they aren't part of was a scan of every box for every edge. It now looks only in the grid cells round each edge, and the core's hash maps use FxHash instead of SipHash. Layouts are unchanged bit for bit, and large graphs with boxes run 2.5–4× faster natively and up to 6× in WebAssembly (3elt 17 s → 2.7 s).

## The extension

- **Boxes:** each node's box is its rendered size (`layoutDimensions`, with `nodeDimensionsIncludeLabels` as Cytoscape.js's own layouts take it).
- **Spacing:** `edgeGap` (default 40 px) is the space wanted between adjacent boxes.
- **Options:** `preset` chooses `diagram` (default), `mindmap`, `default` or `thesis`. `seed` fixes the layout, the same in every browser. `settings` passes any other graph-draw setting by its Python name.
- **Cleaning the input:** loops and parallel edges are dropped, and edge direction is ignored. Compound parents aren't laid out as groups yet: their children are laid out as ordinary nodes, and Cytoscape.js draws the parents round them.
- **Packaging:** the WebAssembly (360 kB) is inlined, so the layout loads synchronously in browsers, bundlers and Node, as Cytoscape.js expects. It needs no other dependency than Cytoscape.js.
- **Tests:** [`test/`](../../js/cytoscape-graph-draw/test/) checks overlaps, events, seeds, the gap, components, loops, parallel edges and refused settings. A run with Node's `Buffer` removed checked the browser path.

## Reproducing

```bash
cd js/cytoscape-graph-draw && npm install && npm run build && npm test && cd ../..
cd analysis/baselines && npm install && cd ../..          # links the extension
uv run python analysis/cytoscape.py run                    # 5,700 layouts, about 4 min
uv run python analysis/cytoscape.py scale                  # the 20 tsNET graphs
uv run python analysis/cytoscape.py analyse > docs/cytoscape/tables.md
```

`analyse` reads the Python package's `gd_diagram` and `gd_mindmap` runs from `docs/sized/runs*.csv`.
