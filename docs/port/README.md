# The portable core (5.1)

Pillar 5 needs graph-draw in four runtimes: JavaScript or WebAssembly for Mermaid and Cytoscape.js, WebAssembly for Typst, C for Graphviz and TikZ, and Python. The diagram path is now ported to Rust in [`rust/`](../../rust/README.md), with a C interface, a WebAssembly build and a Python module from the one codebase (research program 5.1, Nov 30, 2026).

**Result: the port draws the same as Python, 18–180× faster.**
- **Same scores.** On 285 diagram-sized graphs with boxes and the 20 graphs of the tsNET benchmark, no score differs significantly between the port and the Python reference (Wilcoxon p ≥ 0.14 on all 25 comparisons). The mean ratio port / Python is within 1% on every diagram score, and within 3% on the tsNET graphs, where there are fewer graphs and the intervals are wider.
- **Faster.** The `diagram` preset takes a median of 53 ms per graph against 3.4 s, with its 8 restarts. Without boxes it takes 0.4 ms against 74 ms. On the tsNET graphs (up to 7,000 vertices) the port takes 10 ms against 164 ms; block_2000 takes 81 ms against 0.77 s. All timings are on one core, with 12 jobs running side by side.
- **Deterministic everywhere.** A seed gives the same layout bit for bit natively and in WebAssembly. The port uses its own random number generator and takes its trigonometry from the `libm` crate, not the platform. Before that change, native and WebAssembly layouts differed by about 1e-14, enough to tip a restart one way or the other.

## What was ported

The answer to 5.1's question is Rust. One crate builds:
- a static and a shared library with a C header ([`include/graph_draw.h`](../../rust/include/graph_draw.h));
- a 360 kB WebAssembly module, through wasm-bindgen;
- a Python module, through PyO3 and maturin.

The C and JavaScript examples in `rust/examples/` run.

It covers what the `default`, `thesis`, `diagram` and `mindmap` presets use:
- the model and smoothing;
- Walshaw and pruned coarsening, with two-hop matching;
- interpolation and the fixed and excess interlevel factors;
- leaf discs;
- vertex sizes with contact struts;
- even edges, overlap removal, restarts and small-graph struts.

Long-range struts, the stress pass, the neighbourhood term, twin fans, hub thinning, the strut samplers, the other matchings and 3D are not ported. The port refuses them with an error rather than ignoring them. Settings are JSON with the Python names, so a whole `LayoutConfig` can be passed, as [`tests/test_port.py`](../../tests/test_port.py) checks for every preset.

The Rust is about 1,500 lines, as the Python it replaces is. It needs only `serde`, `serde_json` and `libm`, plus `pyo3` or `wasm-bindgen` for those bindings. Two parts are simpler than in Python:
- **Gauss-Seidel sweep:** a plain loop instead of SciPy's triangular solve.
- **Neighbour searches:** a hash grid and a sorted sweep instead of SciPy's k-d tree.

## How it was checked

The port's generator is not NumPy's, so the two can't give the same layout for a seed. Both were run with the same settings and seeds, and their per-graph means compared ([`analysis/port.py`](../../analysis/port.py)):
- **Diagrams:** the sized study's corpus ([`docs/sized/`](../sized/README.md): 225 Rome graphs, 40 trees, 20 classic graphs), 5 seeds. It was run with `diagram` and `mindmap` with boxes (0.5 in gaps, as the sized study runs them), and with `default` without boxes. Scored on crossings, stress, Q_knn, area, edges through boxes and gap_cv.
- **tsNET benchmark:** [`docs/tsnet/`](../tsnet/README.md), 3 seeds, `default` and `thesis`. Scored on stress, ν, crossings, Q_knn and edge-length spread.

| Setting | Graphs | Crossings | Stress | Area | Edges through boxes | gap_cv | ν | Speed-up |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| diagram, boxes | 285 | 0.999 | 0.995 | 0.994 | 0.997 | 1.002 | — | 65× |
| mindmap, boxes | 285 | 0.998 | 0.993 | 0.995 | 1.001 | 1.004 | — | 67× |
| default | 285 | 0.993 | 1.001 | — | — | — | — | 178× |
| default (tsNET) | 20 | 1.030 | 1.021 | — | — | — | 1.000 | 18× |
| thesis (tsNET) | 20 | 1.012 | 0.999 | — | — | — | 1.001 | 23× |

Ratios are geometric means of port / Python over graphs: below 1 is lower for the port, which is better for every score but ν. Speed-ups are medians over graphs. All 95% intervals include 1. Full tables, with intervals, medians and better/worse shares, are in [`tables.md`](tables.md).

A grid folds in a few percent of starts in both implementations (30 of 400 6×6 grids for the port, 27 for Python, at the defaults without leaf discs). A spot check on that and on trees found the port's failure cases to be Python's too.

## What it means for pillar 5

The algorithm can now go to every target in the pillar 5 table. Diagrams that took seconds in Python take tens of milliseconds, fast enough to lay out interactively in a browser. Next steps, each its own item:
- **Plugins:** a Cytoscape.js layout extension and a Mermaid layout loader around the WebAssembly build; a Graphviz `-K` plugin and a Typst plugin around the C and WebAssembly builds.
- **Input the core still refuses:** disconnected and directed graphs, which diagram tools produce often (pillar 5's list).
- **The Python package on the port:** it could call the port for the ported settings and keep NumPy for the rest. That would give the command line the speed, but its layouts for a seed would change.

## Reproducing

```bash
cd rust && cargo test --release && cd ..
uvx maturin build --release -m rust/Cargo.toml -o rust/target/wheels
uv pip install --reinstall rust/target/wheels/graph_draw_core-*.whl
uv run --no-sync python analysis/port.py run                 # 8,790 layouts, about 30 min on 12 cores
uv run --no-sync python analysis/port.py analyse > docs/port/tables.md
```
