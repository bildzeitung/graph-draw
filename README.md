# graph-draw

A command-line tool that reads a GraphML file and a TOML config file, then writes an SVG of the graph. The layout comes from the elastic-based multi-scale algorithm in D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009 ([`docs/thesis-main.pdf`](docs/thesis-main.pdf)).

## Installation

The project uses [uv](https://docs.astral.sh/uv/) and needs Python 3.11 or newer.

```bash
uv sync
```

To install the `graph-draw` command outside the project:

```bash
uv tool install .
```

## Usage

```bash
uv run graph-draw samples/graphs/hexagon_294.graphml -c samples/configs/default.toml -o hexagon.svg
```

| Option | Meaning |
|---|---|
| `input` | GraphML file. The graph must be simple (no self-loops or duplicate edges), undirected and connected (thesis §1.1). Any other input is rejected with exit code 1 |
| `-c, --config` | TOML config file. If you leave it out, the defaults are used |
| `-o, --output` | Output SVG. The default is the input path with `.svg`; `-` writes to stdout |
| `--seed N` | Random seed. Overrides `layout.seed` |
| `-v` | Prints the coarsening levels and timing to stderr |
| `--print-default-config` | Prints a commented config with every key set to its default |

Exit codes: 0 on success, 1 for an unreadable or unsupported graph, 2 for a bad config or bad arguments.

The package can also be used from Python:

```python
from graph_draw import layout_graph, load_config, load_graphml, render_svg

cfg = load_config("config.toml")
drawing = layout_graph(load_graphml("graph.graphml"), cfg.layout)
svg = render_svg(drawing, cfg.render)
```

## Configuration

Run `uv run graph-draw --print-default-config` to get the full file. The `[layout]` section maps to the thesis parameters:

| Key | Thesis | Default |
|---|---|---|
| `iterations` | Smoothing (Gauss-Seidel) iterations per level, §3.6 | 20 |
| `edge_strut_length` | L_β, the strut length along edges, §3.1/§3.3 | 1.0 |
| `strut_factor` | Neighbour-of-neighbour strut length × L_β ("size of strut", §5.1) | 2.0 |
| `centroid_factor` | Centroid repulsion distance L_c × L_β, §3.2 | 2.0 |
| `interlevel_scale` | ω. The strut length on level k is ω^k·L_β, §3.9 | 1.0 |
| `coarsest_size` | Coarsening stops below this many vertices, §3.7 | 5 |
| `seed` | Seed for the RNG (coarsening order and initial layout) | random |

The thesis gives two good tuning scenarios (§3.9, ch. 5):
1. Keep `interlevel_scale = 1` and vary `strut_factor` and `centroid_factor`.
2. Keep `centroid_factor = 1` and vary `interlevel_scale` (1.0–2.0) and `strut_factor`.

Configs for the settings in the Chapter 5 figures are in [`samples/configs/`](samples/configs).

**Caution with ω > 1:** the multiplier grows as ω^k. Graphs that coarsen slowly, such as trees and stars, can have dozens of levels (a 500-node tree has 56). On such graphs the struts on the coarse levels become huge and the final drawing stays stretched.

`[render]` sets canvas size, margins, colours, node radius, edge width/opacity and labels. Set `node_radius = 0` to hide nodes on large graphs.

## Project layout

```
src/graph_draw/
  cli.py                  command-line entry point
  config.py               TOML config: [layout] and [render]
  graph.py                GraphML loading, input checks, layout of a whole graph
  svg.py                  SVG rendering
  algorithm/              the thesis algorithm (chapter 3)
    smoothing.py          elastics, struts, centroid repulsion, Gauss-Seidel (§3.1-3.6, Alg. 2)
    coarsening.py         Walshaw matching (§3.7, Algs. 3-4)
    interpolation.py      averaging interpolation (§3.8, Alg. 6)
    multiscale.py         multi-scale driver, interlevel scale factor (§3.8-3.9, Alg. 5)
    graph_ops.py          sparse adjacency, neighbour-of-neighbour pairs
tests/                    pytest suite, one file per module
samples/                  thesis test graphs, configs, generator, downloader and render scripts
docs/thesis-main.pdf      the thesis
```

Some notes on how the code relates to the thesis:
- **Input checks.** `graph.check_supported` rejects directed graphs, disconnected graphs, self-loops and duplicate edges, which the thesis does not consider. The algorithm code assumes a simple connected graph and does no cleanup of its own.
- **Coarse graphs.** `coarsening.coarsen` removes the self-loops and repeated edges that collapsing creates, so every level it returns is simple and connected.
- **Gauss-Seidel.** Each sweep of (3.9)/(3.10) is computed exactly, as a sparse lower-triangular solve.

## Development

```bash
uv run pytest                 # tests
uv run pytest --cov           # with coverage
uv run ruff check .           # lint
uv run ruff format .          # format
uv run ty check               # type check (ty, from Astral)
```

The tests check the code against the thesis's worked examples (§3.2, §3.3, Fig. 3.3, Appendix A). One printed value in the thesis is a typo: §3.2 gives c₂ = (4.80, 1.55), but eq. 3.3 gives (4.89, 1.55).

## Samples

[`samples/`](samples/README.md) holds the test graphs from the thesis (Appendix A, Chapters 4 and 5), rebuilt by `samples/generate.py`, and configs for the parameter settings in the Chapter 5 figures. `samples/download_real_world.py` fetches the six real-world graphs of §4.4 (crack, finan512, fe_ocean, add32, bcsstk31, bcsstk33) from the SuiteSparse Matrix Collection. `samples/render_all.sh` renders them to `samples/svg/`, which is not tracked by git.

## License

MIT. See [LICENSE](LICENSE).
