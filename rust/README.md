# graph-draw-core

The layout algorithm of [graph-draw](../README.md), ported to Rust so one implementation can serve WebAssembly, C and Python hosts (research program 5.1). The Python package in [`src/graph_draw/`](../src/graph_draw/) stays the reference: the port is checked against it on scores, on the 285-graph diagram corpus and the 20-graph tsNET benchmark ([`docs/port/`](../docs/port/README.md)).

## What it covers

The diagram path: the elastic model and Gauss-Seidel smoothing (thesis §3.1–3.6), Walshaw and pruned coarsening with two-hop matching (§3.7), interpolation (§3.8), fixed and excess interlevel factors (§3.9), leaf discs, vertex sizes with contact struts, even edges, overlap removal, restarts and small-graph struts. So the `default`, `thesis`, `diagram` and `mindmap` presets all run.

**Beyond the reference:** graphs of several components, which the Python package refuses, are accepted. Each component is laid out on its own, with a seed drawn from the given one, and the drawings are packed in rows, tallest first, two edge lengths apart (`pack`). A connected graph is laid out exactly as before.

Not ported, and refused unless left at their defaults: `long_range_*`, `stress_epochs`, `neighbourhood_mode`, `twin_fans`, `hub_degree`, `strut_sampling` other than `"all"`, `matching` other than `"lightest"`, and the `vertices` and `diameter` interlevel modes. Layouts are 2D only.

## Determinism

The port has its own random number generator (xoshiro256\*\*) and takes its trigonometry from the [`libm`](https://crates.io/crates/libm) crate rather than the platform. So a seed gives the same layout, bit for bit, natively and in WebAssembly. It can't reproduce the Python package's layouts, which use NumPy's generator. Without a seed the port uses seed 0, so it is never nondeterministic.

## Settings

Settings are a JSON object with the names of `graph_draw.config.LayoutConfig`. An optional `"preset"` sets the starting point:

```json
{"preset": "diagram", "edge_strut_length": 0.5, "seed": 3}
```

Unknown names are refused. Box sizes are in the same units as `edge_strut_length`.

## Building and using it

You need [rustup](https://rustup.rs/), and for WebAssembly the `wasm32-unknown-unknown` target and [`wasm-bindgen-cli`](https://crates.io/crates/wasm-bindgen-cli) at the crate's `wasm-bindgen` version.

```bash
cargo test --release                       # the crate's tests
cargo build --release                      # target/release/libgraph_draw_core.{a,so}
```

**C.** Include [`include/graph_draw.h`](include/graph_draw.h) and link the static or shared library. [`examples/layout.c`](examples/layout.c) is a complete caller:

```bash
cc examples/layout.c -Iinclude target/release/libgraph_draw_core.a -lm -lpthread -ldl -o target/layout
```

**WebAssembly.** One function, `layout(n, edges, sizes, settings)`, takes flat `Uint32Array` edges and an optional `Float64Array` of sizes, and returns flat positions. [`examples/layout.mjs`](examples/layout.mjs) calls it from Node:

```bash
cargo build --release --features wasm --target wasm32-unknown-unknown
wasm-bindgen --target nodejs --out-dir target/pkg-node target/wasm32-unknown-unknown/release/graph_draw_core.wasm
node examples/layout.mjs
```

Use `--target web` for browsers and bundlers.

**Typst.** Typst's `plugin()` speaks its own WebAssembly protocol, byte buffers in and out, so the `typst` feature builds a second module with no wasm-bindgen. It exports `layout(request)`, where the request is JSON (`{"n", "edges", "sizes", "settings"}`) and the result the flat positions as JSON. The Typst package in [`typst/`](../typst/README.md) builds and wraps it:

```bash
cargo build --release --lib --features typst --target wasm32-unknown-unknown --target-dir target/typst
```

**Python.** `graph_draw_core.layout(n, edges, sizes=None, settings="{}")` returns a list of positions, and `count_crossings(positions, edges)` counts crossings. Build the module with [maturin](https://www.maturin.rs/) from the repository root:

```bash
uvx maturin build --release -m rust/Cargo.toml -o rust/target/wheels
uv pip install --reinstall rust/target/wheels/graph_draw_core-*.whl
```

`uv sync` removes the module again, since it isn't in the lock file. Run with `uv run --no-sync` to keep it.

## Layout of the code

| Module | Python reference |
|---|---|
| `coarsen` | `algorithm/coarsening.py` |
| `interp` | `algorithm/interpolation.py` |
| `smooth` | `algorithm/smoothing.py` |
| `sizes` | `algorithm/sizes.py` |
| `discs` | `algorithm/leafdiscs.py` |
| `multiscale` | `algorithm/multiscale.py` |
| `config` | `config.py` (`LayoutConfig`, presets) |
| `geom` | `algorithm/graph_ops.py`, `metrics/crossings.py` (crossing count) |
| `pack` | (none: the Python package refuses disconnected graphs) |
| `rng` | NumPy's generator |
| `ffi`, `python`, `wasm`, `typst` | the bindings |
