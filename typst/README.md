# A Typst package (5.4)

[`graph-draw/`](graph-draw/README.md) is a Typst package, `graph-draw`, that lays out graphs inside Typst with the Rust core ([`rust/`](../rust/README.md)) as a WebAssembly plugin. The study is in [`docs/typst/`](../docs/typst/README.md).

```bash
make            # builds the core for Typst, then graph-draw/graph_draw.wasm
make install    # installs it as @local/graph-draw:0.1.0
make test       # checks it through typst itself
```

Needs cargo with the `wasm32-unknown-unknown` target (`rustup target add wasm32-unknown-unknown`), and Typst 0.13 or later.

## How it fits into Typst

Typst loads WebAssembly plugins that take and return byte buffers, through two imported functions (`wasm_minimal_protocol_write_args_to_buffer`, `wasm_minimal_protocol_send_result_to_host`). The core's `typst` feature ([`rust/src/typst.rs`](../rust/src/typst.rs)) implements that protocol directly, so the module has no JavaScript glue and no WASI imports. It exports one function, `layout`, which takes the graph, box sizes and settings as JSON and returns the centres as JSON.

The package ([`graph-draw/lib.typ`](graph-draw/lib.typ)) measures each node with `measure()`, calls the plugin, and draws the nodes with `place` and the edges with `line`, `curve` and `polygon`, all built into Typst. Typst calls plugins as pure functions and caches their results, which the core already is: the same seed gives the same layout.

## Tests

[`test/run.py`](test/run.py) writes small documents into `test/.out/`, compiles them with `typst eval`, and reads back the layout the package records as metadata (`<graph-draw>`). It checks that boxes don't overlap, that the layout is the core's own to within 10⁻⁶ pt, seeds, presets, the gap, settings and refused settings, malformed edges, digraphs with loops and repeated edges, components, empty graphs, `layout()`, `arrange()`, and that the Fletcher and CeTZ examples ([`test/examples.typ`](test/examples.typ)) compile.
