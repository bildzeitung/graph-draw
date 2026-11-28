# How the iteration count affects layout quality

The tuning study ([`../tuning/`](../tuning/README.md)) fixed the smoothing at 20 Gauss-Seidel iterations per level, as Chapter 5 does. This study asks how much that choice matters, how it interacts with the other parameters, and whether anything observable could choose it.

*Note (Nov 2026): the defaults have since changed to the centroid-free setting. "Default settings" here means the thesis defaults (strut 2, centroid 2, ω 1, Walshaw coarsening), now available as the `thesis` preset; the scripts below use it, so results reproduce.*

All results are mean exact edge-crossing counts over 3 seeds. They were produced with [`analysis/iterations.py`](../../analysis/iterations.py) and `graph-draw-tune`. Two settings were used throughout:
- **default:** strut 2, centroid 2, ω 1
- **scenario 2:** strut 4, centroid 1, ω 1.5, a representative setting from the real-world tuning

## Graphs

| Graph | \|V\| | Mean degree | Max degree | Diameter | Levels | diam / √\|V\| |
|---|---:|---:|---:|---:|---:|---:|
| hexagon_294 | 294 | 2.86 | 3 | 27 | 9 | 1.57 |
| grid50_edges_removed_00 | 2,500 | 3.92 | 4 | 98 | 12 | 1.96 |
| grid50_edges_removed_30 | 2,500 | 2.74 | 4 | 101 | 13 | 2.02 |
| rnd_grid_032 | 993 | 3.76 | 4 | 62 | 11 | 1.97 |
| sierpinski_3282 | 3,282 | 4.00 | 4 | 128 | 13 | 2.23 |
| crack | 10,240 | 5.93 | 9 | 88 | 14 | 0.87 |
| spider_a | 1,000 | 4.50 | 13 | 209 | 10 | 6.61 |
| add32 | 4,960 | 3.82 | 31 | 28 | 16 | 0.40 |
| powerlaw_1000 | 1,000 | 3.99 | 76 | 6 | 11 | 0.19 |
| tree_06_04 | 1,555 | 2.00 | 7 | 8 | 60 | 0.20 |

## 1. Crossings against finest-level iterations (`trace.csv`)

Coarse levels get 20 iterations, and the finest level runs on to 640.

| Graph | Setting | 1 | 5 | 20 | 80 | 320 | 640 |
|---|---|---:|---:|---:|---:|---:|---:|
| crack | default | 47,649 | 70,730 | 101,969 | 88,097 | 27,350 | **3,594** |
| crack | scenario 2 | 109 | 16 | 10 | 8 | 6 | 6 |
| sierpinski_3282 | default | 2,264 | 2,835 | 3,377 | 2,602 | 1,243 | 806 |
| sierpinski_3282 | scenario 2 | 174 | 93 | 94 | 103 | 115 | 136 |
| grid50_edges_removed_30 | default | 523 | 694 | 893 | 728 | 289 | 150 |
| grid50_edges_removed_30 | scenario 2 | 78 | 70 | 68 | 83 | 83 | 86 |
| add32 | default | 63,571 | 88,478 | 98,286 | 90,825 | 76,130 | 73,919 |
| add32 | scenario 2 | **15,367** | 17,085 | 20,482 | 29,072 | 57,102 | 82,902 |
| tree_06_04 | default | **4,442** | 5,260 | 6,182 | 8,976 | 14,999 | 20,711 |
| tree_06_04 | scenario 2 | **2,532** | 2,564 | 3,452 | 6,048 | 12,798 | 14,099 |
| powerlaw_1000 | either | 83–87k | | 89–91k | | 89–94k | 88–94k |

The hexagon and the plain and random grids have 0–5 crossings almost everywhere. Every row is in `trace.csv`.

What the trace shows:
- **Meshes at the default settings get much better with more iterations,** after an initial rise while the drawing expands into its fisheye. They are far from converged at 20.
- **At scenario 2 the same meshes are good almost immediately.** crack has 109 crossings after a single finest-level iteration. Further iterations change little, and Sierpinski slowly gets worse.
- **Trees and small-world graphs get worse with more iterations** at both settings, and are best at 1–3 finest-level iterations.

## 2. Coarse and finest budgets separately (`split.csv`)

Mean crossings for coarse-level × finest-level iteration counts:

| Graph | Setting | coarse 5 / fine 5 | 5 / 320 | 20 / 20 | 20 / 320 | 80 / 5 | 80 / 320 |
|---|---|---:|---:|---:|---:|---:|---:|
| crack | default | 528,231 | 85,251 | 101,969 | 27,350 | **576** | 971 |
| crack | scenario 2 | 10,853 | 10,359 | 10 | 6 | 16 | 7 |
| grid50_edges_removed_00 | default | 10,085 | 0 | 193 | 0 | **0** | 0 |
| sierpinski_3282 | default | 13,879 | 2,671 | 3,377 | 1,243 | 933 | **656** |
| add32 | scenario 2 | **11,151** | 36,536 | 20,482 | 57,102 | 51,083 | 104,686 |
| tree_06_04 | scenario 2 | **2,059** | 20,030 | 3,452 | 12,798 | 4,186 | 12,517 |

Iterations pay off on the coarse levels. All the coarse levels together are about as large as the finest level, so 80 coarse + 5 finest iterations cost about the same as 20 + 65. Yet on crack at the default settings, 80 + 5 gives 576 crossings, against 27,350 for 20 + 320. This is the usual multigrid intuition: global structure settles quickly where the graph is small. Trees and small-world graphs again prefer few iterations at every level.

## 3. Iterations × ω (`*_iter_x_omega.csv/.svg`)

Strut 4 and centroid 1, sweeping iterations × ω:

| Graph | Best ω at 10 iterations | 20 | 40 | 80 | 160 | Best cell |
|---|---|---|---|---|---|---|
| crack | 2.0 | 1.4 | 1.4 | 1.4 | 1.2 | **0** crossings at ω 1.2, 160 iterations (all 3 seeds) |
| sierpinski_3282 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 40 at ω 2.0, 20 iterations |
| add32 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 11,229 at ω 2.0, 10 iterations |
| powerlaw_1000 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 82,713 at ω 2.0, 10 iterations |

- **On crack, iterations and ω are interchangeable.** The more iterations, the lower the best ω. Both provide global spreading, and enough of either works. crack reaches the thesis's 0 crossings with ω 1.2 and 160 iterations.
- **Sierpinski is partly interchangeable.** At ω 1.0, iterations cut crossings from 18,175 (10 iterations) to 500 (160). At ω 2.0, which is best at every iteration count, they barely matter.
- **On add32 and powerlaw_1000 there's no trade-off:** the highest ω with the fewest iterations is best.

## 4. Can anything predict the right iteration count?

**Graph shape does, roughly.** The graphs fall into two groups by diam/√|V| and maximum degree:
- **2-D mesh-like** (diam/√|V| ≈ 0.9–2.2, max degree ≤ 9): the model's fine-level equilibrium is a good drawing that Gauss-Seidel approaches slowly. More iterations help, especially on coarse levels, and they can stand in for a larger ω.
- **Tree-like and small-world** (diam/√|V| ≤ 0.4, or hubs): the good structure comes from coarsening, interpolation and the ω spread. The fine-level equilibrium pulls it back together, so few iterations are best.
- **The spider** (long sparse legs on a dense ring, diam/√|V| = 6.6) sits between the two.

**Per-iteration movement doesn't predict quality on its own.** Mean vertex movement per iteration, relative to the median edge length (`rel_move` in `trace.csv`), decays smoothly in every run. It measures convergence, not quality. On meshes, large movement means more iterations will help. On trees the drawing is also still moving, but stopping early is better. A movement threshold could decide *when converging is done*, but something like diam/√|V| would have to decide *whether converging is worth it*.

## Leads

These are observations, not changes to the algorithm:
- **Uneven budgets:** iteration budgets weighted toward coarse levels (e.g. 80 coarse / 5 finest) were consistently better than uniform ones for mesh-like graphs, at no extra cost.
- **Small-world graphs:** a very small finest-level budget (1–5 iterations) with large ω was best on every one tested.
- **Picking the regime:** diameter relative to √|V| is cheap to estimate (a few BFS sweeps) and separated the two regimes in every case here.

## Caveats

- **Seeds:** 3 per setting, so differences under about one standard deviation (often 10–20%) aren't meaningful. The patterns described above are much larger than that.
- **Two settings only:** the trace and split experiments used the default and one scenario-2 setting. Their best iteration counts may shift with other settings, as the ω interaction shows.
- **Crossings aren't everything:** crossings are the only quality measure used. The thesis notes that the fewest crossings doesn't always mean the most readable drawing (§5, Sierpinski).

## Reproducing

```bash
G=samples/graphs
GRAPHS="$G/hexagon_294.graphml $G/grid50_edges_removed_00.graphml $G/grid50_edges_removed_30.graphml \
  $G/rnd_grid_032.graphml $G/sierpinski_3282.graphml $G/powerlaw_1000.graphml $G/tree_06_04.graphml \
  $G/spider_a.graphml $G/real_world/crack.graphml $G/real_world/add32.graphml"
uv run python analysis/iterations.py trace $GRAPHS --seeds 3 --max-iterations 640 --out docs/iterations
uv run python analysis/iterations.py split $GRAPHS --seeds 3 --coarse 5,20,80 --fine 5,20,80,320 --out docs/iterations
uv run graph-draw-tune $G/real_world/crack.graphml --preset thesis --seeds 3 -p iterations=10,20,40,80,160 \
  -p interlevel_scale=1.0:2.0:0.2 -p strut_factor=4 -p centroid_factor=1 \
  --csv docs/iterations/crack_iter_x_omega.csv --heatmap docs/iterations/crack_iter_x_omega.svg
```

On 24 cores the trace takes about 15 minutes, the split about 4, and each iterations × ω sweep under a minute.
