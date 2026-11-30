# Small graphs: the go / no-go test for pillar 5

Research program pillar 5 is about getting graph-draw into diagram tools (Mermaid, Cytoscape.js, Typst, TikZ, Graphviz). Diagrams have tens of vertices, where the multilevel scheme helps least. Before any porting, this study asks whether graph-draw beats the layouts those tools ship today on graphs of that size (Nov 28, 2026).

**Verdict: no-go at the current defaults.** On diagram-sized graphs graph-draw draws few crossings and the best shape quality (Q_rng, Q_knn). But it has the worst stress, the most uneven edge lengths and the most crowded vertices of the eleven layouts. When vertices become labelled boxes, those last three decide whether a diagram is readable. The gap is widest on the smallest graphs, 10–29 vertices, and closes by 90–110. No existing option closes it. It is an algorithmic problem, not a tuning one, so porting should wait for a fix.

![Drawings of six small graphs by graph-draw and four baselines](drawings.png)

**Follow-up (4.3):** a finest-level stress pass closes the gap, but SGD alone does as well. See [`docs/stress/`](../stress/README.md).

**Follow-up (sized vertices):** with a box for every vertex, the verdict stands. graph-draw's drawings need 60× fcose's area to avoid overlaps, Graphviz's overlap removal brings it level with neato, and the size-aware fcose and cose-bilkent lead. Made size-aware itself, with a `diagram` preset, graph-draw comes second to fcose overall and is best from 50 vertices up. See [`docs/sized/`](../sized/README.md).

## Setup

**Corpus** (`samples/small_graphs.py`, 285 graphs):
- **Rome graphs:** 225 graphs. The Rome graphs (Di Battista et al., 1997) are 11,534 graphs of 10–110 vertices, built from 112 real software-engineering and database diagrams, and are the standard small-graph benchmark. 25 connected graphs are drawn at random (seed 0) from each band of ten vertices.
- **Trees:** 40 random labelled trees of 10, 20, 40 and 80 vertices, standing in for mindmaps.
- **Classic graphs:** 20 small graphs whose best drawing is known (grids, platonic solids, Petersen, K₆, K₃,₃, wheel, hypercube).

**Layouts:**

| Layout | What it is |
|---|---|
| `graphdraw` | graph-draw, current defaults (leaf discs, centroid 0, strut factor 32) |
| `neato`, `fdp`, `sfdp` | Graphviz 12.1.2 (WebAssembly build, `@hpcc-js/wasm-graphviz`), nodes as points, overlaps allowed |
| `fcose`, `cose-bilkent`, `cose` | Cytoscape.js 3.30, headless, default options. fcose draws Mermaid's architecture diagrams, cose-bilkent its mindmaps |
| `fr`, `kk` | networkx Fruchterman–Reingold and Kamada–Kawai |

Plus seven graph-draw variants made from existing options (below). Each layout runs with 5 seeds. `kk` is deterministic.

**Scores:** each drawing gets six scores:
- crossings, stress, Q_rng and Q_knn, from the metric registry
- **edge_cv:** the coefficient of variation of edge lengths
- **separation:** the smallest distance between two vertices, over the mean edge length

The last two stand in for what node sizes will demand. They live in the study script, not the registry, since adding metrics to the registry is on hold.

Each table gives the geometric-mean regret against the best layout per graph (1.00 = always the best), averaged over seeds. "Balanced" is the mean over the scores shown.

## Results

### Rome graphs (225)

| Layout | Crossings | Stress | Q_rng | Q_knn | edge_cv | Separation | Balanced |
|---|---:|---:|---:|---:|---:|---:|---:|
| kk | 1.23 | **1.02** | 1.55 | 1.24 | 1.34 | 1.67 | **1.33** |
| fcose | 1.66 | 1.33 | 2.01 | 1.50 | **1.05** | **1.09** | 1.40 |
| neato | 1.75 | 1.05 | 1.57 | 1.25 | 1.37 | 1.80 | 1.44 |
| cose-bilkent | 1.61 | 1.48 | 2.05 | 1.54 | 1.15 | 1.39 | 1.51 |
| sfdp | 1.85 | 1.39 | 1.44 | 1.17 | 2.28 | 1.88 | 1.63 |
| graphdraw_nodiscs | 1.63 | 1.59 | 1.24 | 1.12 | 3.03 | 4.62 | 1.92 |
| **graphdraw** | 1.63 | 2.03 | 1.18 | 1.25 | 4.38 | 7.78 | 2.34 |
| graphdraw_lr16 | **1.29** | 1.99 | 1.11 | 1.14 | 5.16 | 10.74 | 2.38 |

On the Rome graphs, against each baseline graph-draw wins (a lower mean over seeds) on this share of graphs:

| Against | Crossings | Stress | Q_knn | Separation |
|---|---:|---:|---:|---:|
| neato | 64% | 0% | 48% | 0% |
| sfdp | 50% | 0% | 27% | 0% |
| fcose | 76% | 0% | 78% | 0% |
| cose-bilkent | 75% | 4% | 80% | 0% |
| kk | 49% | 0% | 47% | 0% |

### By size (Rome graphs; balanced over crossings, stress and Q_knn)

| Vertices | graphdraw | graphdraw_lr16 | neato | sfdp | fcose | cose-bilkent | kk |
|---|---:|---:|---:|---:|---:|---:|---:|
| 10–29 | 2.72 | 2.38 | 1.78 | 2.31 | 1.62 | 1.73 | **1.10** |
| 30–49 | 1.44 | 1.32 | 1.18 | 1.31 | 1.43 | 1.44 | **1.13** |
| 50–69 | 1.35 | 1.23 | 1.17 | 1.22 | 1.43 | 1.46 | **1.15** |
| 70–89 | 1.35 | **1.20** | 1.24 | 1.24 | 1.47 | 1.54 | 1.22 |
| 90–110 | 1.38 | **1.19** | 1.30 | 1.26 | 1.52 | 1.60 | 1.26 |

From about 70 vertices up, graph-draw with long-range struts is the best of all layouts on crossings, stress and Q_knn together. Below 30 vertices it is far behind.

### Trees and classic graphs

- **Trees** (mindmaps) are graph-draw's worst group: balanced regret 3.63, against 1.27 for cose-bilkent, the layout Mermaid uses for mindmaps. The edge_cv regret is 21, and the chains in the drawing above show why. Without leaf discs it is 2.76.
- **Classic graphs:** graph-draw leaves crossings in drawings that have a planar optimum: 1.8 on the 4×4 grid, 1.4 on the wheel, 5 on the triangular lattice. Most baselines draw all three with no crossings, and none draws the dodecahedron's symmetric drawing the way sfdp and neato do.

See `tables.md` for every table, including per-graph crossings on the classic graphs.

## Why: three causes

A check on 53 Rome graphs and trees (seed 0) found which pair of vertices is closest in each drawing:

| Setting | Closest pair is a leaf on its own edge | An edge between two non-leaves | ≥ 3 hops apart | Longest / shortest edge (median) |
|---|---:|---:|---:|---:|
| defaults | 41 | 4 | 8 | 19.6× |
| no leaf discs | 12 | 14 | 27 | 9.3× |

1. **Leaf rings shrink.** A hub's ring is shrunk to half the distance to its nearest other vertex. In a crowded small drawing that puts the leaves nearly on top of their hub. `leaf_spacing` changes nothing here: the ring radius is max(L, s · deg / 2π), and at diagram degrees L always wins.
2. **Nothing acts beyond two hops.** With centroid 0 and no long-range struts, vertices three or more hops apart can sit on top of each other. Turning on centroid repulsion or long-range struts did not fix this. Both improve crossings, but the long-range struts (lengths d/2 × 32 edge lengths) stretch the drawing unevenly, which makes separation *worse* relative to the mean edge length (regret 10.7–15.3).
3. **Edge lengths vary 10–20×.** Strut lengths grow by ω per level and neighbour-of-neighbour struts are 32 edge lengths long, so the finest level does not even out edge lengths. Stress and edge_cv suffer. A strut factor of 2 helps a little (Rome balanced 2.00).

### The graph-draw variants

| Setting | Rome balanced | Trees balanced | Classic balanced |
|---|---:|---:|---:|
| defaults | 2.34 | 3.63 | 1.96 |
| `leaf_spacing = 1` | 2.34 | 3.63 | 1.96 |
| `leaf_discs = false` | 1.92 | 2.76 | 1.97 |
| `strut_factor = 2` | 2.00 | 2.40 | 1.72 |
| `thesis` preset | 2.00 | 3.93 | 2.12 |
| `centroid_factor = 2` | 2.31 | 3.55 | 2.00 |
| long-range, 16 samples, weight 4 | 2.38 | 4.42 | 2.21 |
| long-range, 64 samples, weight 16 | 2.76 | 4.65 | 2.15 |

For comparison, fcose scores 1.40, 1.79 and 1.37 on the same three groups, and neato 1.44, 1.49 and 1.35.

## What it means for pillar 5

- **Don't port yet.** At the current defaults graph-draw would give Mermaid and Cytoscape.js users worse diagrams than fcose and cose-bilkent already do. The porting work (5.1) can't change that.
- **The large-graph defaults don't carry over.** Leaf discs and strut factor 32 were chosen on graphs of thousands of vertices and hurt here. A size-dependent default (as in 2.2 regime detection) is one way to keep both.
- **The likely fix is at the finest level.** All three causes are about the final drawing, not the hierarchy. A finest-level stress pass (4.3) targets stress, edge_cv and separation together, and neato's lead on stress suggests it would work. Overlap removal (5.2) would fix separation once vertices have sizes, but not stress or edge lengths.
- **There is something to keep.** graph-draw's crossing counts and shape quality are competitive or best, and with long-range struts it is the best layout tested from about 70 vertices up.

## Caveats

- **Point vertices.** Graphviz draws points, and Cytoscape.js uses its default 30 px nodes. The cose family is node-size aware, which helps its separation score.
- **Timings are rough.** graph-draw took 85–430 ms per graph, against 5–110 ms for Graphviz and Cytoscape.js and 0.7–2 s for networkx's Kamada–Kawai. The machine was shared, and graph-draw's own times varied fourfold between runs. They are not in the conclusions.
- **Default options only.** Each baseline ran at its defaults. fcose's `quality: "proof"` or neato's other modes might do better, as might a graph-draw setting not tried here.

## Reproducing

```bash
(cd analysis/baselines && npm ci)
uv run python samples/small_graphs.py
uv run python analysis/smallgraphs.py run                    # runs.csv: defaults and baselines, ~15 min
uv run python analysis/smallgraphs.py run --out runs_variants.csv \
    --algos graphdraw_thesis,graphdraw_sf2,graphdraw_c2,graphdraw_lr16,graphdraw_lr64
uv run python analysis/smallgraphs.py analyse > docs/smallgraphs/tables.md
uv run python analysis/smallgraphs.py pictures
```

`analysis/baselines/layout.mjs` runs the Graphviz and Cytoscape.js layouts in Node, reading jobs as JSON lines. It replaces `Math.random` with a seeded generator, since fcose and cose-bilkent ignore their seed.
