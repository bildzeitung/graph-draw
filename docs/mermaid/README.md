# A Mermaid layout loader (5.3.2)

Mermaid lets a page add layouts with `registerLayoutLoaders()`, and a diagram choose one by name. [`js/mermaid-layout-graph-draw/`](../../js/mermaid-layout-graph-draw/README.md) is now such a loader, running graph-draw's Rust core as WebAssembly ([`js/graph-draw-wasm/`](../../js/graph-draw-wasm/README.md)):

```js
import graphDraw from "mermaid-layout-graph-draw";
mermaid.registerLayoutLoaders(graphDraw);
```

```
---
config:
  layout: graph-draw
---
mindmap
  ...
```

It was scored in real Mermaid 12.4, rendered in headless Chrome, against the layouts Mermaid offers for each diagram type (research program 5.3.2, Nov 30, 2026).

**Result: Mermaid diagrams can choose it, and it draws mindmaps best and most other diagrams better, except for direction.**
- **Reach:** eight diagram types take a registered layout in Mermaid 12.4: mindmaps, flowcharts, and state, class, ER, requirement, use-case and agentflow diagrams. Architecture diagrams still call Cytoscape.js's fcose directly, so they need [the Cytoscape.js extension](../cytoscape/README.md) and a change upstream.
- **Mindmaps:** best on Mermaid's mindmap examples (balanced score 1.07, against tidy-tree's 1.48 and cose-bilkent's 1.75) and on the 40 trees drawn as mindmaps (1.07, against 1.37 and 1.50). Branches are more even on every diagram. Drawings are smaller than cose-bilkent's on 92% of trees, but larger than tidy-tree's on 88%.
- **Mermaid's other examples** (80 diagrams of at least 4 nodes): 1.29, against 1.45 for ELK, 1.46 for Mermaid's layered layout and 1.49 for dagre, Mermaid's default. Almost all of the lead comes from more even edges (more even than dagre on 61% of diagrams, than ELK on 78%). Crossings are level. Drawings are larger than ELK's on 71%, and on 10% more edges run through boxes than with dagre or ELK, which route edges round boxes.
- **By type:** it leads on state (1.16 against 1.60), ER (1.22 against 1.41), class (1.26 against 1.28) and flowcharts (1.37 against 1.46). It is behind on use-case diagrams (1.38 against 1.31) and agentflow (1.38 against 1.16). The requirement examples (2) are too few to say.
- **Direction is its weakness.** The layout is undirected, so it only picks the mirror image that best follows the diagram's direction. In a top-to-bottom flowchart a median 75% of arrows point down, against 86% for dagre and all of them for ELK and layered (29 directed examples; worse than dagre on 66%, p = 0.02). For flowcharts meant to read in one direction, dagre and ELK stay better.
- **Larger diagrams:** on the 225 Rome graphs as flowcharts it scores 2.61, against 3.31 for layered, 3.44 for ELK and 6.83 for dagre: a median 13 crossings against 74–95, a third to a half of the area, much more even edges. But its straight edges run through a median 16 boxes, where ELK and layered route round them (0). elk.stress, the only other force-style layout, draws boxes on top of each other (a median 47 overlapping pairs) and scores 4.83.

**Speed.** A median documentation example takes 35 ms to render, against 30–44 ms for Mermaid's layouts. A Rome graph takes 254 ms, against 113–168 ms for the layered layouts and 2.5 s for elk.stress.

| Mermaid's examples | graph-draw | dagre | ELK | layered | elk.stress |
|---|---:|---:|---:|---:|---:|
| state (19) | **1.16** | 1.61 | 1.68 | 1.60 | 1.99 |
| ER (10) | **1.22** | 1.45 | 1.41 | 1.53 | 2.17 |
| class (8) | **1.26** | 1.42 | 1.28 | 1.50 | 3.40 |
| flowchart (21) | **1.37** | 1.46 | 1.51 | 1.46 | 2.23 |
| use case (15) | 1.38 | 1.46 | 1.34 | **1.31** | 2.19 |
| agentflow (5) | 1.38 | 1.33 | 1.20 | **1.16** | 2.06 |

| Mindmaps | graph-draw | tidy-tree | cose-bilkent |
|---|---:|---:|---:|
| Mermaid's examples (8) | **1.07** | 1.48 | 1.75 |
| trees (40) | **1.07** | 1.37 | 1.50 |

Balanced diagram scores, regret against the best layout per diagram (1 is best on every diagram). Full tables: [`tables.md`](tables.md).

## The study

- **Diagrams.** Mermaid's documentation examples of the eight types (271, from `docs/syntax/*.md` at Mermaid commit 0962e7fc45, MIT licence: [`examples.jsonl`](examples.jsonl)), leaving out the grid-layout page and examples that load images from the web. 88 have at least 4 nodes and are scored; the rest are syntax demonstrations of one to three nodes. Then the sized study's 285 graphs ([`docs/sized/`](../sized/README.md)) written as Mermaid, with labels as long as that study's boxes: the 225 Rome and 20 classic graphs as flowcharts, the 40 trees as mindmaps rooted at their centre.
- **Layouts.** Mindmaps: cose-bilkent (Mermaid's default), tidy-tree (`@mermaid-js/layout-tidy-tree`, Mermaid's official tree layout) and graph-draw. Everything else: dagre (the default), ELK (`elk`, layered), Mermaid's own `layered`, `elk.stress` and graph-draw. cose-bilkent only takes mindmaps in Mermaid 12.4. All at their defaults; graph-draw with a 40 px gap between boxes.
- **Scores**, measured on what Mermaid drew ([`analysis/baselines/mermaid.mjs`](../../analysis/baselines/mermaid.mjs)): node and edge-label boxes as rendered, and each edge as its drawn path, so routed and curved edges are scored as drawn. The sized study's diagram score (crossings, area, edges through boxes, edge evenness) with box overlaps added, since elk.stress lets boxes overlap. Crossings are counted between edges without a common node. Area is the drawing's bounding box over the total node area. Edge evenness is the coefficient of variation of drawn edge lengths. *Flow*, the share of arrows pointing the diagram's way, is reported for directed diagrams but not scored.

## What the loader does

- **Measures, then lays out.** Every node and edge label is drawn once to get its size. A labelled edge becomes two edges through a vertex for its label, so labels get room of their own.
- **Groups from the inside out.** Subgraphs and composite states are laid out innermost first, then take part in their parent's layout as one box of that size. A first version tied members to a hub vertex instead, and boxes outside a group landed inside it (state diagram `all-examples-26`).
- **Direction:** of the drawing and its three mirror images, the one whose arrows best follow the diagram's direction. Mirroring keeps the core's spacing exactly. Turning by 90° would not, because boxes aren't square.
- **Edges** from centre to centre through their label, clipped to node outlines by Mermaid. Labels are put where the layout placed them: Mermaid would shift them by however much clipping moved the path.
- **Settings** go in the site configuration (`mermaid.initialize({graphDraw: {...}})`): seed, gap, and any graph-draw setting. Mermaid drops unknown keys from a diagram's front matter, so per diagram only the layout name (`graph-draw`, `graph-draw.diagram`, `graph-draw.mindmap`) can be chosen.
- **Shared core.** The WebAssembly core moved from the Cytoscape.js extension into its own package, `graph-draw-wasm`, which both plugins use.

## Pictures

[`pictures/`](pictures/): each layout on a mindmap example, a flowchart and a state diagram from the documentation, a 40-vertex tree and a 52-vertex Rome graph. For example, the documentation's order-tracking state diagram:

| graph-draw | dagre |
|---|---|
| ![graph-draw](pictures/docs_all-examples-26--graph-draw.png) | ![dagre](pictures/docs_all-examples-26--dagre.png) |

## Next

Direction is what keeps it from being the better choice for flowcharts. A directed variant could add the arrows' direction as a force or constraint in the core (research item 5.2 lists directed input), and could then be scored on the same examples. The edges through boxes on large diagrams could be routed round boxes after layout.

## Reproducing

```bash
cd js/graph-draw-wasm && npm run build && cd ../..       # needs cargo and wasm-bindgen-cli
cd js/mermaid-layout-graph-draw && npm install && npm test && cd ../..
cd analysis/baselines && npm install && cd ../..          # Mermaid, tidy-tree, puppeteer (downloads Chrome)
uv run python analysis/mermaid.py run                     # 2,666 renders, about 8 min
uv run python analysis/mermaid.py analyse > docs/mermaid/tables.md
uv run python analysis/mermaid.py pictures
```

`examples` rebuilds `examples.jsonl` from a Mermaid checkout.
