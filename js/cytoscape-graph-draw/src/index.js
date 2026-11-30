// graph-draw's layout for Cytoscape.js (research program 5.3.1).
//
//   import cytoscape from "cytoscape";
//   import graphDraw from "cytoscape-graph-draw";
//   cytoscape.use(graphDraw);
//   cy.layout({ name: "graph-draw" }).run();
//
// The layout is graph-draw's elastic multi-scale algorithm (D. M. Klein, MSc thesis, Lakehead
// University, 2009) with its diagram extensions, run by the Rust core compiled to WebAssembly.
// Each node's box is its rendered size, and the layout keeps boxes apart, so labelled boxes of
// different widths don't overlap. A seed fixes the layout, the same in every browser.

import { initSync, layout as coreLayout } from "../wasm/graph_draw_core.js";
import wasmBase64 from "../wasm/inline.js";

let ready = false;

function decode(base64) {
  if (typeof Buffer !== "undefined") return Buffer.from(base64, "base64");
  const text = atob(base64);
  const bytes = new Uint8Array(text.length);
  for (let i = 0; i < text.length; i++) bytes[i] = text.charCodeAt(i);
  return bytes;
}

function load() {
  if (!ready) {
    initSync({ module: decode(wasmBase64) });
    ready = true;
  }
}

const defaults = {
  // graph-draw preset: "diagram" (boxes, any graph), "mindmap" (trees), "default" or "thesis".
  preset: "diagram",
  // Space wanted between the borders of adjacent boxes, in model units (px).
  edgeGap: 40,
  // Random seed: the same seed gives the same layout.
  seed: 0,
  // Any other graph-draw settings, by their names in graph_draw.config.LayoutConfig.
  settings: {},
  // Whether node boxes include their labels.
  nodeDimensionsIncludeLabels: false,
  // The usual Cytoscape.js layout options.
  fit: true,
  padding: 30,
  boundingBox: undefined,
  animate: false,
  animationDuration: 500,
  animationEasing: undefined,
  animateFilter: () => true,
  spacingFactor: undefined,
  ready: undefined,
  stop: undefined,
  transform: (node, position) => position,
};

function GraphDrawLayout(options) {
  this.options = Object.assign({}, defaults, options);
}

/** The layout's input: node index, edges (loops and parallel edges dropped) and boxes. */
export function graphOf(eles, options) {
  const nodes = eles.nodes().filter((n) => !n.isParent());
  const index = new Map();
  nodes.forEach((n, i) => index.set(n.id(), i));
  const seen = new Set();
  const edges = [];
  eles.edges().forEach((e) => {
    const a = index.get(e.source().id());
    const b = index.get(e.target().id());
    if (a === undefined || b === undefined || a === b) return;
    const key = a < b ? `${a} ${b}` : `${b} ${a}`;
    if (seen.has(key)) return;
    seen.add(key);
    edges.push(a, b);
  });
  const sizes = new Float64Array(2 * nodes.length);
  nodes.forEach((n, i) => {
    const d = n.layoutDimensions(options);
    sizes[2 * i] = d.w;
    sizes[2 * i + 1] = d.h;
  });
  return { nodes, edges: Uint32Array.from(edges), sizes };
}

GraphDrawLayout.prototype.run = function () {
  const options = this.options;
  const eles = options.eles;
  const { nodes, edges, sizes } = graphOf(eles, options);
  let pos = new Float64Array(0);
  if (nodes.length > 0) {
    load();
    const settings = Object.assign(
      { preset: options.preset, seed: options.seed, edge_strut_length: options.edgeGap },
      options.settings,
    );
    pos = coreLayout(nodes.length, edges, sizes, JSON.stringify(settings));
  }
  let cx = 0;
  let cy = 0;
  if (options.boundingBox) {
    const bb = options.boundingBox;
    cx = bb.x1 + (bb.w ?? bb.x2 - bb.x1) / 2;
    cy = bb.y1 + (bb.h ?? bb.y2 - bb.y1) / 2;
  }
  const at = new Map();
  nodes.forEach((n, i) => at.set(n.id(), { x: cx + pos[2 * i], y: cy + pos[2 * i + 1] }));
  eles.nodes().layoutPositions(this, options, (node) => at.get(node.id()) ?? node.position());
  return this;
};

GraphDrawLayout.prototype.stop = function () {
  return this;
};

/** Register with `cytoscape.use(graphDraw)`. */
export default function register(cytoscape) {
  if (!cytoscape) return;
  cytoscape("layout", "graph-draw", GraphDrawLayout);
}

// Self-register with a global Cytoscape (a <script> tag).
if (typeof window !== "undefined" && window.cytoscape) register(window.cytoscape);
