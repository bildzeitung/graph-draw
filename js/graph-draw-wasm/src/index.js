// graph-draw's Rust core (rust/) as WebAssembly, shared by the JavaScript plugins
// (cytoscape-graph-draw, mermaid-layout-graph-draw).
//
//   import { layout } from "graph-draw-wasm";
//   const pos = layout(n, edges, sizes, { preset: "diagram", seed: 0 });
//
// The WebAssembly is inlined (build.mjs), so it is compiled synchronously on first use, in
// browsers, bundlers and Node alike.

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

/**
 * Lay out a graph of `n` vertices.
 *
 * - `edges`: vertex pairs, flat (`Uint32Array` or array, length 2m). No loops or repeated pairs.
 * - `sizes`: box width and height per vertex, flat (length 2n), or `null` for points.
 * - `settings`: graph-draw settings by their Python names (graph_draw.config.LayoutConfig), and
 *   optionally `preset` ("default", "thesis", "diagram" or "mindmap") and `seed`.
 *
 * Returns the box centres, flat: a `Float64Array` of length 2n.
 * Throws on invalid input or unknown settings.
 */
export function layout(n, edges, sizes = null, settings = {}) {
  if (n === 0) return new Float64Array(0);
  load();
  const e = edges instanceof Uint32Array ? edges : Uint32Array.from(edges);
  const s = sizes == null ? undefined : sizes instanceof Float64Array ? sizes : Float64Array.from(sizes);
  return coreLayout(n, e, s, JSON.stringify(settings));
}
