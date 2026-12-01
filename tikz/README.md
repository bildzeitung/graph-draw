# graphdraw: a TikZ graph drawing library

graph-draw's elastic multi-scale layout (D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009) as a layout for TikZ's graph drawing library, declared in Lua as TikZ's spring layouts are. Each node is laid out as a box of its size, so labelled nodes don't overlap, and edges come out even in length.

```latex
\usetikzlibrary{graphs, graphdrawing}
\usegdlibrary{graphdraw}

\tikz \graph [graph-draw layout, nodes={draw}] {
  a/"A rather long label" -- b/B -- c/"Another one" -- a;
  c -- d/d;
};
```

Compile with `lualatex`, as for any TikZ graph drawing. The study is in [`docs/tikz/`](../docs/tikz/README.md).

## Two ways to run

- **With `lualatex --shell-escape`**, the library runs the compiled Rust core ([`rust/`](../rust/README.md)) through LuaTeX's `ffi`, at native speed.
- **Without it**, LuaTeX won't load compiled code, so the library runs [`core.lua`](pgf/gd/graphdraw/core.lua), a Lua port of the same algorithm. It takes about 16 times as long inside TikZ: some 10 s for a 100-node diagram, against 24–85 s for TikZ's own spring layouts on the same graph. It draws the core's layout for 98% of graphs with the `diagram` preset and 60% with `mindmap`. For the rest it keeps a different one of its 8 starts, no better or worse, because the last bits of `sin`, `cos` and `atan2` differ between the C library and Rust's.

`graph-draw backend=auto` (the default) picks `ffi` when it can and the Lua port otherwise; `ffi` or `lua` forces one.

## Options

| Key | Meaning |
|---|---|
| `graph-draw layout` | the layout |
| `node distance` | the space wanted between the boxes of adjacent nodes (TikZ's default, 1 cm) |
| `graph-draw preset` | `diagram` (default), `mindmap` (trees), `default` or `thesis` |
| `graph-draw settings` | any other graph-draw setting, as JSON: `graph-draw settings={"restarts": 1}` |
| `random seed` | the same seed gives the same layout |
| `graph-draw backend` | `auto` (default), `ffi` or `lua` |

Edge direction is ignored, and loops and repeated edges don't affect the layout. Several components are laid out separately and packed by TikZ, as for its other layouts. The drawing isn't rotated afterwards, since the boxes must stay upright, so `grow` and `orient` have no effect.

## Building and installing

```bash
make            # builds the core (cargo), then pgf/gd/graphdraw/libgraph_draw_core.so
make install    # copies pgf/gd/graphdraw/ into TEXMFHOME, beside pgf's own libraries
make test       # checks both backends through lualatex
```

The Lua port needs nothing built: copying `pgf/gd/graphdraw/library.lua`, `backends.lua` and `core.lua` anywhere LuaTeX finds Lua files (`TEXMFHOME/tex/generic/pgf/graphdrawing/lua/pgf/gd/graphdraw/`) is enough. The `ffi` backend loads the shared library from beside `backends.lua`, or from `GRAPHDRAW_CORE`.

## How it fits into TikZ

[`library.lua`](pgf/gd/graphdraw/library.lua) declares the algorithm with pgf's `declare`. Its `run` takes the undirected graph, measures each node's bounding box, and hands the boxes and edges to a backend ([`backends.lua`](pgf/gd/graphdraw/backends.lua)). It asks pgf for connected, loop-free graphs, so pgf splits and packs components, and declares the result `fixed`, so pgf doesn't rotate it.

[`test/run.py`](test/run.py) compiles small documents with and without `--shell-escape` and reads back what TikZ drew through [`test/gdcapture.lua`](test/gdcapture.lua), which records every graph's vertices, edges and layout time from pgf's binding.
