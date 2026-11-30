// A JavaScript caller (Node), through the WebAssembly build:
//   cargo build --release --features wasm --target wasm32-unknown-unknown
//   wasm-bindgen --target nodejs --out-dir target/pkg-node target/wasm32-unknown-unknown/release/graph_draw_core.wasm
//   node examples/layout.mjs
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const gd = require("../target/pkg-node/graph_draw_core.js");

const n = 30;
const edges = [];
for (let v = 1; v < n; v++) edges.push((v - 1) >> 1, v);
edges.push(0, 29, 5, 20);
const sizes = [];
for (let v = 0; v < n; v++) sizes.push(0.8 + 0.2 * (v % 7), 0.5);
for (const preset of ["diagram", "mindmap", "default"]) {
  const pos = gd.layout(n, Uint32Array.from(edges), Float64Array.from(sizes), JSON.stringify({ preset, seed: 4 }));
  console.log(preset, JSON.stringify(Array.from(pos)));
}
try {
  gd.layout(3, Uint32Array.from([0, 1]), undefined, "{}");
} catch (e) {
  console.log("error:", e.message);
}
