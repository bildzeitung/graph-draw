# graph-draw

A command-line tool that reads a GraphML file and a TOML config file, then writes an SVG of the graph. The layout comes from the elastic-based multi-scale algorithm in D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009 ([`docs/thesis-main.pdf`](docs/thesis-main.pdf)).

## Installation

The project uses [uv](https://docs.astral.sh/uv/) and needs Python 3.11 or newer.

```bash
uv sync
```

To install the commands outside the project:

```bash
uv tool install '.[fast]'
```

The `fast` extra adds [Numba](https://numba.pydata.org/), which runs the edge-crossing metrics in parallel and compiles the strut samplers and long-range struts. Without it they fall back to slower NumPy and Python implementations with the same results. `uv sync` installs Numba as a development dependency.

## Usage

```bash
uv run graph-draw samples/graphs/hexagon_294.graphml -c samples/configs/default.toml -o hexagon.svg
uv run graph-draw samples/graphs/real_world/3elt.graphml -d 3          # 3elt.html, a 3D viewer
```

The HTML viewer is a single file with no external scripts, so it opens offline.

| Option | Meaning |
|---|---|
| `input` | GraphML file. The graph must be simple (no self-loops or duplicate edges), undirected and connected (thesis §1.1). Any other input is rejected with exit code 1 |
| `-c, --config` | TOML config file. If you leave it out, the defaults are used |
| `--preset NAME` | Starts `[layout]` from a preset: `default`, `thesis` for the thesis defaults, or `diagram` and `mindmap` for boxes ([`docs/sized-followups/`](docs/sized-followups/README.md)). Overrides the config file's `preset` key |
| `--label-boxes` | Draws vertices as boxes sized to fit their labels, laid out so they never overlap. Implies `--preset diagram` unless a preset or config file is given. SVG, 2D only |
| `--sizes W,H` | Draws vertices as boxes sized by two numeric GraphML node attributes, e.g. `--sizes width,height` |
| `--gap N` | With boxes: the space between adjacent boxes, in the boxes' units (default: twice `render.font_size`) |
| `-o, --output` | Output file, `.svg` or `.html`. The default is the input path with the format's suffix; `-` writes to stdout |
| `-f, --format` | `svg`, or `html` for an interactive viewer: drag, zoom, hover for labels, and rotate in 3D. The default comes from the output suffix, else `svg` in 2D and `html` in 3D |
| `-d, --dimensions` | `2` (default) or `3`. An SVG of a 3D layout shows its two widest principal axes, and crossing metrics are refused in 3D |
| `--seed N` | Random seed. Overrides `layout.seed` |
| `-v` | Prints the coarsening levels and timing to stderr |
| `-m, --metrics NAMES` | Computes layout metrics (comma-separated, e.g. `crossings`) and prints them to stderr |
| `--list-metrics` | Lists the available metrics |
| `--print-default-config` | Prints a commented config with every key set to its default |

Exit codes: 0 on success, 1 for an unreadable or unsupported graph, 2 for a bad config or bad arguments.

The command-line tools are built with [Typer](https://typer.tiangolo.com/), so `--help` gives formatted help. Their output uses [Rich](https://rich.readthedocs.io/):
- **Progress:** in a terminal, a progress display goes to stderr. It moves through reading, layout (a bar with an ETA, weighted by the size of each coarsening level), metrics and writing.
- **Results:** metric results print as a table on stderr.
- **Pipes and logs:** when output isn't a terminal, the progress display is switched off, and stdout carries only the SVG (with `-o -`) or the results.

The package can also be used from Python:

```python
from graph_draw import layout_graph, load_config, load_graphml, render_svg

cfg = load_config("config.toml")
drawing = layout_graph(load_graphml("graph.graphml"), cfg.layout)
svg = render_svg(drawing, cfg.render)
```

`layout_preset("thesis", seed=1)` gives a `LayoutConfig` with the thesis defaults, and `load_config(path, preset="thesis")` applies the file's settings on top of them.

**Vertex sizes.** For diagrams, pass each vertex's box (its width and height) and use the `diagram` preset:

```python
sizes = {v: (len(str(v)) + 4, 2) for v in g}  # width, height, in units of the gap between boxes
drawing = layout_graph(g, layout_preset("diagram", seed=1), sizes=sizes)
```

Lengths are then measured between box borders, so adjacent boxes end up about `edge_strut_length` apart and no boxes overlap ([`docs/sized/`](docs/sized/README.md), [`docs/sized-followups/`](docs/sized-followups/README.md)). Use the `mindmap` preset for trees. From the command line, `--label-boxes` sizes boxes to their labels, and `--sizes width,height` reads them from GraphML:

```bash
uv run graph-draw docs/sized-followups/architecture.graphml --label-boxes -o architecture.svg
```

![An architecture diagram drawn with --label-boxes](docs/sized-followups/architecture.svg)

## Configuration

Run `uv run graph-draw --print-default-config` to get the full file. The `[layout]` section maps to the thesis parameters.

**Defaults changed in Nov 2026.** They are now centroid-free: strut factor 32, centroid 0, ω 1.5 and pruned coarsening. This setting won or tied on nearly every test graph ([`docs/followup/`](docs/followup/README.md)). ω is also raised on levels where pruning collapsed leaves (`interlevel_mode = "excess"`, [`docs/omega/`](docs/omega/README.md)). That changes nothing on graphs without leaves, and draws trees far better. The strut factor went from 4 to 32 after the clustering study ([`docs/clustering/`](docs/clustering/README.md)): it separates communities far better and is slightly better or equal on almost every other graph. Leaf discs became the default on Nov 28 ([`docs/leafdiscs/`](docs/leafdiscs/README.md)): leaves skip smoothing and go on a ring round their hub, which is much faster on hub-heavy graphs and draws far fewer crossings on trees. The thesis defaults are kept as a preset, so earlier results reproduce exactly. Set `preset = "thesis"` at the top of `[layout]`, or pass `--preset thesis`. The sample configs and analysis scripts use it. Settings in the file apply on top of the preset.

| Key | Thesis | Default | `thesis` preset |
|---|---|---|---|
| `preset` | Starting point for every other key: `"default"` or `"thesis"` | `"default"` | |
| `iterations` | Smoothing (Gauss-Seidel) iterations per level, §3.6 | 20 | 20 |
| `edge_strut_length` | L_β, the strut length along edges, §3.1/§3.3 | 1.0 | 1.0 |
| `strut_factor` | Neighbour-of-neighbour strut length × L_β ("size of strut", §5.1) | 32.0 | 2.0 |
| `centroid_factor` | Centroid repulsion distance L_c × L_β, §3.2. 0 turns it off; needs ω ≥ 1.5 | 0 | 2.0 |
| `interlevel_scale` | ω. The strut length on level k is ω^k·L_β, §3.9. Trees do better at 2–2.5 | 1.5 | 1.0 |
| `interlevel_mode` | How ω is set per level: `"fixed"` (ω everywhere), `"vertices"` (vertex ratio between levels, §6.1), `"diameter"` (diameter ratio, Hu), or `"excess"` (ω, raised on levels where pruning collapsed leaves). `excess` is best on trees and identical to `fixed` on graphs without leaves; see [`docs/omega/`](docs/omega/README.md) | `"excess"` | `"fixed"` |
| `interlevel_exponent` | Exponent p: `excess` uses ω·max(1, ratio/2)^p, `vertices` and `diameter` use ratio^p | 1.0 | 1.0 |
| `coarsest_size` | Coarsening stops below this many vertices, §3.7 | 5 | 5 |
| `coarsening` | `"walshaw"` (§3.7), or `"pruned"`: collapse leaves into their neighbours before matching, and pair vertices two hops apart when matching stalls (vertices between hubs). Better and faster on trees and leaf-heavy graphs, identical on graphs without leaves; see [`docs/coarsening/`](docs/coarsening/README.md) | `"pruned"` | `"walshaw"` |
| `strut_sampling` | Neighbour-of-neighbour struts: `"all"` (thesis), or Benson's sparsifiers `"cap"` (best for clustered graphs) and `"round_robin"` (best for meshes); see [`docs/benson/`](docs/benson/README.md) | `"all"` | `"all"` |
| `strut_alpha` | Sparsifiers keep about max(1, α·degree) struts per vertex | 1.0 | 1.0 |
| `tolerance` | > 0 stops a level's iterations once mean movement < tolerance × strut length (`iterations` becomes a maximum). Tested and found unhelpful | 0 | 0 |
| `long_range_samples` | Sampled long-range struts: random partners per vertex per iteration, each braced at (graph distance / 2) × the neighbour-of-neighbour strut length. 0 turns them off. For community graphs use 256 with `long_range_weight = 64` and cap sampling; see [`docs/longrange/`](docs/longrange/README.md) | 0 | 0 |
| `long_range_weight` | Weight of each long-range strut | 1.0 | 1.0 |
| `long_range_mode` | `"push"`: a long-range strut only pushes (a repulsion); `"spring"`: it also pulls | `"push"` | `"push"` |
| `long_range_pivots` | Pivots for estimating graph distances on levels above 2,000 vertices | 16 | 16 |
| `leaf_discs` | Smooth each level without its leaves. Each hub becomes a disc that pushes other discs apart, and its leaves go on a ring round it afterwards. Much faster on hub-heavy graphs, with fewer crossings on trees; see [`docs/leafdiscs/`](docs/leafdiscs/README.md) | `true` | `false` |
| `leaf_spacing` | Leaf discs: the spacing of a hub's neighbours on its ring, in edge lengths, which sets the disc size | 0.25 | 1.0 |
| `twin_fans` | With leaf discs: degree-2 vertices between the same two hubs are smoothed as one and drawn as a column across the line between the hubs, with no crossings among them. Neutral overall; see [`docs/leafdiscs/`](docs/leafdiscs/README.md) | `false` | `false` |
| `hub_degree` | With all struts: a vertex of higher degree gets a random cycle of `hub_struts` struts per neighbour instead of struts between all its neighbours. A speed option for hubs with thousands of non-leaf neighbours (npmMix4: 32 s → 2 s) that costs crossings; 0 turns it off. See [`docs/leafdiscs/`](docs/leafdiscs/README.md) | 0 | 0 |
| `hub_struts` | Hub thinning: struts per hub neighbour | 4 | 4 |
| `stress_epochs` | Epochs of stress SGD (Zheng et al. 2019) after the finest level, over all vertex pairs; 0 turns it off. See [`docs/stress/`](docs/stress/README.md) | 0 | 0 |
| `stress_eta_max` | Initial SGD step: 0 is Zheng et al.'s d_max², which lays the graph out afresh from the multilevel start; smaller keeps more of it | 0 | 0 |
| `stress_max_vertices` | Graphs above this many vertices are not refined (all-pairs distances need n² memory) | 3000 | 3000 |
| `elastic_weight`, `edge_strut_weight`, `strut_weight` | Weights on edge elastics, edge struts and neighbour-of-neighbour struts. (0, 2, 0.5) with `strut_factor = 2` is local Kamada–Kawai | 1, 1, 1 | 1, 1, 1 |
| `overlap_removal` | With vertex sizes: push apart any boxes still overlapping after the layout. See [`docs/sized/`](docs/sized/README.md) | true | true |
| `even_edges`, `even_rounds` | With vertex sizes: after the finest level, rounds of this many iterations with each edge strut aimed at the median edge gap drawn, so short edges lengthen to match the rest. See [`docs/sized-followups/`](docs/sized-followups/README.md) | 0, 1 | 0, 1 |
| `restarts`, `restart_max_vertices` | Lay out graphs of up to `restart_max_vertices` vertices `restarts` times from different random starts, keeping the one with the fewest crossings and least area (2D only) | 1, 100 | 1, 100 |
| `small_vertices`, `small_strut_factor` | Graphs of at most `small_vertices` vertices use `small_strut_factor` as their strut factor; 0 turns it off | 0, 4 | 0, 4 |
| `contact_gap`, `contact_weight` | With vertex sizes: boxes closer than `contact_gap` edge strut lengths that are not joined by an edge, and boxes that close to an edge not their own, get struts pushing them apart, with this weight (0 turns them off) | 2, 1 | 2, 1 |
| `seed` | Seed for the RNG (coarsening order and initial layout) | random | random |

The thesis gives two good tuning scenarios (§3.9, ch. 5), both starting from the `thesis` preset:
1. Keep `interlevel_scale = 1` and vary `strut_factor` and `centroid_factor`.
2. Keep `centroid_factor = 1` and vary `interlevel_scale` (1.0–2.0) and `strut_factor`.

Configs for the settings in the Chapter 5 figures are in [`samples/configs/`](samples/configs).

**Caution with ω > 1:** the multiplier grows as ω^k. Under Walshaw coarsening, graphs that coarsen slowly, such as trees and stars, can have dozens of levels (a 500-node tree has 56). On such graphs the struts on the coarse levels become huge, and layouts where ω^k passes 10^12 are refused. Pruned coarsening, the default, keeps these graphs to a few levels.

`[render]` sets canvas size, margins, colours, node radius, edge width/opacity and labels. Set `node_radius = 0` to hide nodes on large graphs.

## Layout metrics

```bash
uv run graph-draw samples/graphs/real_world/crack.graphml -o crack.svg -m crossings,crossings_estimate
```

| Metric | What it measures |
|---|---|
| `crossings` | Exact number of edge crossings. Details include `per_edge`, the crossings / \|E\| ratio of Table 4.2 |
| `crossing_points` | Distinct crossing points, matching CGAL's sweep-line `compute_intersection_points`, which the thesis used: three edges through one point count once |
| `crossings_estimate` | Estimate from the exact crossings of a random sample of edges, with a standard error. Options: `samples` (default 2000), `seed` |

A crossing is two edges whose interiors meet at a single point. Edges that only share a vertex don't count, and neither do touching or collinear edges. Counting uses a uniform grid, so only nearby edges are tested, and each crossing is counted in the one cell that contains it. With Numba installed, the grid cells are processed in parallel. On a 24-core machine bcsstk31 (573k edges, 311 million crossings) takes about 5 s, and all the generated sample graphs take under 0.02 s.

Metrics live in a registry (`graph_draw.metrics`). To add one, such as Hachul and Jünger's edge-length uniformity, write a function in a new module under `src/graph_draw/metrics/`, decorate it with `@register_metric(name, description)`, and import the module in `metrics/__init__.py`. It then works with `--metrics`, `evaluate()` and the tuner.

## Parameter tuning

`graph-draw-tune` grid-searches `[layout]` parameters, as in the Chapter 5 study. Every combination runs with several seeds in parallel worker processes and is scored by a metric (by default `crossings`). The results are ranked by their mean over the seeds.

```bash
uv run graph-draw-tune samples/graphs/sierpinski_3282.graphml --preset thesis \
    -p strut_factor=1,2,4,8,16,32 -p centroid_factor=1,2,4,8,16,32 \
    --seeds 5 --csv runs.csv --best best.toml --heatmap heatmap.svg
```

| Option | Meaning |
|---|---|
| `-c CONFIG` | Base config. The swept parameters override it |
| `--preset NAME` | Starts the base config from a preset (`default` or `thesis`), as in `graph-draw` |
| `-p NAME=VALUES` | A parameter to sweep, as a list (`1,2,4`) or an inclusive range (`1.0:2.0:0.1`). Repeatable. Without `-p`, it sweeps `strut_factor` and `centroid_factor` over 1–32, the grid behind Figs. 5.1–5.4 |
| `--seeds N`, `--seed-start S` | Seeds per combination (default 5, starting at 0) |
| `--metric NAME`, `--metric-option K=V` | Metric to optimise and its options |
| `-j N` | Worker processes (default: all cores) |
| `--csv FILE` | Writes every run, with timings |
| `--best FILE` | Writes the base config with the best parameters, ready for `graph-draw -c` |
| `--heatmap FILE` | Writes an SVG heatmap of the mean metric, like Figs. 5.1(a)–5.4(a). Needs exactly two swept parameters |

[`docs/tuning/`](docs/tuning/README.md) has the results of tuning the six real-world graphs. With the settings found there, every one matches or beats its thesis Table 4.2 crossing count. [`docs/iterations/`](docs/iterations/README.md) studies how the smoothing iteration count interacts with those settings. The example above runs 180 layouts in about 15 s on 24 cores. In a terminal, a progress bar shows runs done, the best single run so far and an ETA. The ranked table goes to stdout; progress, the best setting and the files written go to stderr. `-q` turns off everything except the table.

## Project layout

```
src/graph_draw/
  cli.py                  command-line entry point
  config.py               TOML config: [layout] and [render]
  graph.py                GraphML loading, input checks, layout of a whole graph
  svg.py                  SVG rendering
  html.py                 interactive HTML viewer (2D and 3D)
  tune.py                 graph-draw-tune: parameter grid search and heatmap
  algorithm/              the thesis algorithm (chapter 3)
    smoothing.py          elastics, struts, centroid repulsion, Gauss-Seidel (§3.1-3.6, Alg. 2)
    coarsening.py         Walshaw matching (§3.7, Algs. 3-4)
    interpolation.py      averaging interpolation (§3.8, Alg. 6)
    multiscale.py         multi-scale driver, interlevel scale factor (§3.8-3.9, Alg. 5)
    graph_ops.py          sparse adjacency, neighbour-of-neighbour pairs
    struts.py             strut samplers (Benson); _struts_numba.py compiles them
    longrange.py          sampled long-range struts; _longrange_numba.py compiles them
    leafdiscs.py          leaf discs: hubs and their leaves laid out as one disc
  metrics/                layout-quality metrics
    registry.py           register_metric, evaluate, MetricResult
    crossings.py          exact, CGAL-style and sampled crossing counts
    _grid.py              uniform segment grid shared by geometric metrics
    _crossings_numba.py   parallel kernels (used when Numba is installed)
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

The tests check the code against the thesis's worked examples (§3.2, §3.3, Fig. 3.3, Appendix A). Where a printed value disagrees with the equations, the code follows the equations. The known typos:
- **§3.2 example:** gives c₂ = (4.80, 1.55); eq. 3.3 gives (4.89, 1.55).
- **§3.3 example:** every printed u_ij / u_ji pair is swapped relative to eq. 3.4 and the prose ("u_ij adjacent to v_i"). For example, u₁,₂ is (−0.35, 0.55), not (5.35, 2.46). The swapped version would pull each vertex past its neighbour and collapse the layout.
- **Eqs. 3.7/3.8:** the right-hand side should read c_i, not c_j.
- **§3.7:** the worst-case coarsening ratio should be |V_{k−1}|/(|V_{k−1}| − 1), not |V_{k−1}|/(|V_{k−1}| + 1).
- **§6.1:** the proposed per-level interlevel factor is ω_n = |V_n| / |V_{n+1}| (fine over coarse, so at least 1); the thesis prints it inverted. The author confirmed this.

## Gallery

[`docs/gallery/`](docs/gallery/README.md) shows default and best-found layouts side by side: crack drawn with 0 crossings, the Sierpinski fractal emerging at ω 2.0, a 9,331-vertex tree under pruned coarsening and leaf discs, finan512's ring of linked blocks, a star of stars drawn as leaf discs, and LFR communities separated by long-range struts.

## Benson's extensions (2019–2020)

[`docs/benson/`](docs/benson/README.md) implements and tests the ideas in Dr. Maurice Benson's emails:
- repulsion-strut sparsification (`strut_sampling`, `strut_alpha`)
- a stopping tolerance (`tolerance`)
- weighted energies, including local Kamada–Kawai (`elastic_weight`, `edge_strut_weight`, `strut_weight`)
- 3D layouts
- shape-based quality and stress metrics

The most useful finding: with ω around 1.5, centroid repulsion can be switched off, and that gives the best mesh layouts seen so far.

[`docs/followup/`](docs/followup/README.md) tests that finding across 28 graphs. Centroid repulsion can go whenever ω ≥ 1.5 and the strut factor is at least 4. ω is the only parameter that matters, with ω 1.5 giving the lowest stress and ω 1.9–2.8 the fewest crossings on large graphs. [`docs/omega/`](docs/omega/README.md) finds a rule for choosing ω per graph: keep ω 1.5, but raise it on coarsening levels where pruning collapsed leaves (`interlevel_mode = "excess"`). It is identical on graphs without leaves, cuts crossings 2–40× on trees, and is now the default. [`docs/clustering/`](docs/clustering/README.md) reproduces thesis Fig. 6.1: the layout separates clusters far better than Fruchterman–Reingold, and with strut factor 32, cap sampling and 3D it also separates sparse LFR communities. Strut factor 32 is now the default. [`docs/sampling3d/`](docs/sampling3d/README.md) compiles the strut samplers, which makes sampling a real speed-up (finan512 13.1 s → 5.8 s), but finds no graph statistic that picks a sampler: keep all struts, and use `strut_sampling = "cap"` for community graphs. 3D layouts are better on almost every graph that isn't a flat mesh (bcsstk33 kNN quality 0.19 → 0.87), so the CLI now writes them, with an interactive viewer. A 3D start doesn't improve a 2D layout. [`docs/longrange/`](docs/longrange/README.md) adds sampled long-range struts, the global repulsion the model lacked. With cap sampling they separate LFR communities almost perfectly (separation 0.95 at mixing 0.15 in 2D, 0.99 in 3D, against 0.37 for Fruchterman–Reingold), but they hurt large meshes, so they are off by default. [`docs/leafdiscs/`](docs/leafdiscs/README.md) leaves the leaves out of smoothing: each hub becomes a disc that pushes other discs apart, and its leaves go on a ring round it. On the 75-graph anvaka corpus it is the best setting tried (balanced regret 1.04 against 1.46 for the defaults), with megaStars down from 18,704 crossings to 12 and from 17 s to 0.4 s. It is now the default.

## Research program

[`docs/research-program.md`](docs/research-program.md) sets out the next steps in five pillars: future work from the thesis, leads from the tuning and iteration studies, the author's own ideas, the state of the art since 2009, and integration with diagram tools (Mermaid, Typst, LaTeX/TikZ, Graphviz).

## Samples

[`samples/`](samples/README.md) holds the test graphs from the thesis (Appendix A, Chapters 4 and 5), rebuilt by `samples/generate.py`, and configs for the parameter settings in the Chapter 5 figures. `samples/download_real_world.py` fetches the six real-world graphs of §4.4 (crack, finan512, fe_ocean, add32, bcsstk31, bcsstk33) from the SuiteSparse Matrix Collection, with download progress bars and a table comparing each graph with Table 4.1. `samples/download_anvaka.py` fetches 77 more (real networks, SuiteSparse shapes, the ngraph.forcelayout layout benchmark) from [anvaka's library comparison](https://github.com/anvaka/graph-drawing-libraries). `samples/render_all.sh` renders them to `samples/svg/`, which is not tracked by git.

## License

MIT. See [LICENSE](LICENSE).
