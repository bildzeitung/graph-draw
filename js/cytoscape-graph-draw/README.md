# cytoscape-graph-draw

A [Cytoscape.js](https://js.cytoscape.org/) layout for diagrams: labelled boxes of any size, kept apart, with few crossings and even gaps between connected boxes. It is graph-draw's elastic multi-scale layout (D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009) with its diagram extensions, compiled from Rust to WebAssembly.

On 285 diagram-sized graphs with boxes it draws fewer crossings than fcose on 78% of graphs and than cose-bilkent on 82%, with more even edges and a smaller drawing ([`docs/cytoscape/`](../../docs/cytoscape/README.md)).

## Use

```js
import cytoscape from "cytoscape";
import graphDraw from "cytoscape-graph-draw";

cytoscape.use(graphDraw);
cy.layout({ name: "graph-draw" }).run();
```

With a `<script>` tag after Cytoscape.js, it registers itself.

## Options

```js
{
  name: "graph-draw",
  preset: "diagram",   // "diagram" (any graph), "mindmap" (trees), "default" or "thesis"
  edgeGap: 40,         // space wanted between adjacent boxes, px
  seed: 0,             // the same seed gives the same layout, in every browser
  settings: {},        // other graph-draw settings, by their names in graph_draw.config.LayoutConfig
  nodeDimensionsIncludeLabels: false,
  // the usual layout options: fit, padding, boundingBox (its centre), animate, animationDuration,
  // animationEasing, animateFilter, spacingFactor, transform, ready, stop
}
```

Node boxes are their rendered sizes. Several components are laid out separately and packed in rows. Loops and parallel edges are ignored, and so is edge direction. Compound parents are not laid out as groups: their children are placed as ordinary nodes.

## Building

The layout runs in [`graph-draw-wasm`](../graph-draw-wasm/README.md), the Rust core as inlined WebAssembly, so it loads synchronously. Building it needs cargo with the `wasm32-unknown-unknown` target and `wasm-bindgen-cli`.

```bash
npm install
npm run build    # builds ../graph-draw-wasm
npm test
```
