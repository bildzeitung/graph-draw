// graph-draw's layout for Mermaid (research program 5.3.2).
//
//   import mermaid from "mermaid";
//   import graphDraw from "mermaid-layout-graph-draw";
//   mermaid.registerLayoutLoaders(graphDraw);
//
// then choose it in a diagram's front matter (`config: {layout: graph-draw}`) or for every
// diagram (`mermaid.initialize({layout: "graph-draw"})`). It applies to the diagram types that take
// a registered layout: mindmaps, flowcharts, and state, class, ER, requirement, use-case and
// agentflow diagrams. Architecture diagrams call Cytoscape.js's fcose directly and don't.
//
//   graph-draw          the mindmap preset for mindmaps, the diagram preset for the rest
//   graph-draw.diagram  the diagram preset (boxes of any size, any graph)
//   graph-draw.mindmap  the mindmap preset (trees)
//
// The layout is graph-draw's elastic multi-scale algorithm (D. M. Klein, MSc thesis, Lakehead
// University, 2009) with its diagram extensions, run by the Rust core compiled to WebAssembly.

const loader = async () => await import("./render.js");

const loaders = [
  { name: "graph-draw", loader, algorithm: "auto" },
  { name: "graph-draw.diagram", loader, algorithm: "diagram" },
  { name: "graph-draw.mindmap", loader, algorithm: "mindmap" },
];

export default loaders;
