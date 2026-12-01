# mermaid-layout-graph-draw

A [Mermaid](https://mermaid.js.org/) layout for diagrams of labelled boxes: few crossings, even edges, boxes and labels kept apart. It is graph-draw's elastic multi-scale layout (D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009) with its diagram extensions, compiled from Rust to WebAssembly ([`graph-draw-wasm`](../graph-draw-wasm/README.md)).

On Mermaid's own documentation examples it draws mindmaps with more even branches than cose-bilkent (Mermaid's default) and tidy-tree, and other diagrams with fewer crossings and more even edges than dagre and ELK. It ignores arrow direction, though, so flowcharts that should read top to bottom are better left to dagre or ELK ([`docs/mermaid/`](../../docs/mermaid/README.md)).

## Use

```js
import mermaid from "mermaid";
import graphDraw from "mermaid-layout-graph-draw";

mermaid.registerLayoutLoaders(graphDraw);
```

Then choose it for one diagram:

```
---
config:
  layout: graph-draw
---
mindmap
  root((Plans))
    Build
    Test
```

or for every diagram, with `mermaid.initialize({ layout: "graph-draw" })`.

| Layout name | Preset |
|---|---|
| `graph-draw` | `mindmap` for mindmaps, `diagram` for everything else |
| `graph-draw.diagram` | `diagram`: boxes of any size, any graph |
| `graph-draw.mindmap` | `mindmap`: trees |

## Diagram types

Mermaid 12 hands a registered layout these diagram types: mindmaps, flowcharts, and state, class, entity-relationship, requirement, use-case and agentflow diagrams. Architecture diagrams call Cytoscape.js's fcose directly, so they can't use it. In Cytoscape.js itself, use [`cytoscape-graph-draw`](../cytoscape-graph-draw/README.md).

## How it draws

- **Boxes:** every node is drawn first and measured, and every edge label too. A labelled edge runs through its label, which gets room of its own like a node.
- **Groups** (subgraphs, composite states) are laid out from the inside out. A group's members are laid out first, and the group then takes part as one box of that size, so nothing outside a group lies inside it.
- **Direction:** the layout is undirected. Of the drawing and its mirror images, it keeps the one whose arrows best follow the diagram's direction (`TD`, `LR`, ...).
- **Edges** are drawn from centre to centre, through the label if there is one, in the diagram's curve style. Loops go round a node's top right corner. Repeated edges between the same two nodes share a path.

## Settings

`graphDraw` in the site configuration sets the seed, the gap between boxes (default 40 px), and any other graph-draw setting by its Python name:

```js
mermaid.initialize({
  layout: "graph-draw",
  graphDraw: { seed: 3, edgeGap: 60, settings: { restarts: 4 } },
});
```

Unknown settings are refused. The same seed gives the same layout in every browser. A diagram's front matter can choose the layout but not these settings: Mermaid drops configuration keys it doesn't know from front matter.

## Building and tests

```bash
npm install
npm run build    # builds ../graph-draw-wasm (needs cargo and wasm-bindgen-cli)
npm test         # the layout without a browser; analysis/mermaid.py renders in headless Chrome
```
