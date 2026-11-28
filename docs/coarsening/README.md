# Pruned Walshaw coarsening

Research program items 1.3 (alternative coarsening) and 3.1 (pruned Walshaw coarsening). The idea: collapse leaves into their neighbours before matching, because graphs with many leaves coarsen badly under Walshaw's pairwise matching.

*Note (Nov 2026): the defaults have since changed to the centroid-free setting. "Default settings" here means the thesis defaults (strut 2, centroid 2, ω 1, Walshaw coarsening), now available as the `thesis` preset; the scripts below use it, so results reproduce.*

**Result:** pruning makes leaf-heavy graphs coarsen in a handful of levels instead of dozens. It draws trees as trees instead of stretched lines, and it never refuses a strong ω because of hierarchy depth. On the power-law tree it cuts crossings 5.3× and runs 6× faster. On graphs without leaves it changes nothing.

![Walshaw (left) and pruned coarsening (right) on four trees, each at its best setting](pruned_vs_walshaw.png)

## The scheme

Set `coarsening = "pruned"` in `[layout]`; the default stays `"walshaw"`, so existing results are unchanged.

1. **Collapse leaves.** At every coarsening step, each leaf (degree-1 vertex) is assigned to its neighbour. A hub and all its leaves become one coarse vertex.
2. **Match the rest.** The remaining vertices are matched as in Walshaw's algorithm (§3.7). Hubs and leaves take no part in the matching, so each coarse vertex is a single vertex, a matched pair, or a hub with its leaves.
3. **Interpolate.** A hub keeps its coarse position. Its leaves are fanned out one strut length away, evenly spaced inside the widest angular gap between the hub's other neighbours, so they point away from the rest of the graph. Matched pairs use the thesis's averaging (Algorithm 6) as before.

Removing a layer of leaves creates new leaves, so a tree is peeled one layer per level:

| Graph | Leaves | Walshaw levels | Pruned levels |
|---|---:|---:|---:|
| 6-ary tree, 1,555 vertices | 83% | 60 | 5 |
| 6-ary tree, 9,331 vertices | 83% | 91 | 5 |
| star, 301 vertices | 99.7% | 298 | 2 |
| add32 | 5.9% | 16 | 14 |
| crack, Sierpinski, power-law (m = 2) | 0% | unchanged | unchanged |

## Comparison

Each graph was drawn with both schemes at five settings, with five seeds each, scored by exact crossings (`results.csv`):
- **default:** strut 2, centroid 2, ω 1, 20 iterations
- **scenario 2:** strut 4, centroid 1, with ω ∈ {1.5, 2.0} × iterations ∈ {5, 20}

| Graph | Walshaw best | Pruned best | Time per run (default setting) |
|---|---:|---:|---|
| ba_tree_1000 (power-law tree) | 1,586 | **297** | 2.07 s → 0.34 s |
| tree_06_04 (6-ary tree) | 2,089 | **1,374** | 1.60 s → 0.19 s |
| random_tree_1000 | 44 | **21** | 0.43 s → 0.40 s |
| binary_tree_1023 | 149 | **109** | 0.49 s → 0.26 s |
| star_100 | 0 | 0 | 2.74 s → 0.06 s |
| caterpillar_500 | 0 | 0 | 0.38 s → 0.20 s |
| grid30_pendants | 0 | 0 | 0.49 s → 0.48 s |
| grid50_edges_removed_30 | 58 | 52 | 0.59 s → 0.65 s |
| add32 | 10,162 | 10,347 | 2.62 s → 2.60 s |
| spider_a | 6,051 | 5,814 | 0.36 s → 0.37 s |
| crack (no leaves) | 10 | 10 | 2.84 s → 2.87 s |

Best is the lowest mean over the five settings.

- **The scheme is safe to use broadly.** It's a clear win on trees and leaf-heavy graphs, and neutral within noise elsewhere. With no leaves it's identical to Walshaw.
- **ω is no longer refused on trees.** Walshaw's hierarchy on trees and stars is so deep that ω 2.0 trips the strut-range guard. Pruned hierarchies are shallow, so strong ω becomes usable, and that's where the trees found their best results.
- **Leaf placement matters.** A first version spread leaves around the full circle. Fanning them into the widest gap cut crossings at short iteration budgets: grid30_pendants at ω 2.0, 5 iterations fell from 126 to 2. It also brought the caterpillar back in line with Walshaw.
- **Crossings undersell the difference.** The random and binary trees have similar crossing counts under both schemes, but the pictures show Walshaw collapsing them into near-straight lines and pruning showing their branching. That's another argument for quality measures beyond crossings (research program 2.6).

## Reproducing

```bash
uv run python samples/generate.py                   # includes the leafy graphs
uv run python analysis/coarsening.py compare        # results.csv, about 30 s on 24 cores
uv run python analysis/coarsening.py picture        # pruned_vs_walshaw.png
uv run graph-draw-tune samples/graphs/ba_tree_1000.graphml --preset thesis -p coarsening=walshaw,pruned -p interlevel_scale=1.5,2.0
```
