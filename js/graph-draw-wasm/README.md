# graph-draw-wasm

graph-draw's Rust layout core ([`rust/`](../../rust/README.md)) as WebAssembly, for the JavaScript plugins: [`cytoscape-graph-draw`](../cytoscape-graph-draw/README.md) and [`mermaid-layout-graph-draw`](../mermaid-layout-graph-draw/README.md). The WebAssembly (about 370 kB) is inlined as base64, so it compiles synchronously on first use in browsers, bundlers and Node.

```js
import { layout } from "graph-draw-wasm";

// a 4-cycle of 80 x 30 px boxes
const pos = layout(4, [0, 1, 1, 2, 2, 3, 3, 0], [80, 30, 80, 30, 80, 30, 80, 30], { preset: "diagram", seed: 0 });
// Float64Array [x0, y0, x1, y1, ...], box centres
```

- `edges`: vertex pairs, flat. No loops or repeated pairs. Several components are laid out separately and packed in rows.
- `sizes`: box width and height per vertex, flat, or `null` for points.
- `settings`: `preset` (`default`, `thesis`, `diagram` or `mindmap`), `seed`, and any graph-draw setting by its Python name (`graph_draw.config.LayoutConfig`). Unknown settings are refused.

The same seed gives the same layout, bit for bit, in every browser and natively.

## Building

You need cargo with the `wasm32-unknown-unknown` target and `wasm-bindgen-cli` at the crate's `wasm-bindgen` version, both on the `PATH`.

```bash
npm run build    # wasm/
npm test
```
