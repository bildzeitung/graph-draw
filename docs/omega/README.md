# Choosing ω per graph

Research program items 1.1 (adaptive interlevel scale) and 2.2 (regime detection). The [follow-up study](../followup/README.md) showed ω is the only layout parameter that matters at the new defaults, and that its best value depends on the graph. This study asks whether a rule can choose ω without tuning.

**Result:** one rule comes close. Keep ω 1.5, but raise it on any coarsening level that shrinks the graph by more than half. Matching can at most halve a graph, so such a level is one where pruning collapsed leaves.

This `excess` mode is identical to fixed ω on every graph without such levels: 16 of the 23 tested. On trees it cuts crossings 2–40× and multiplies shape quality. Across all 23 graphs, its regret against the best fixed ω for each graph is lower than that of the per-graph oracle itself.

| Policy | Crossings | Stress | RNG quality | kNN quality | Balanced |
|---|---:|---:|---:|---:|---:|
| Oracle: best fixed ω per graph | 1.14 | 1.12 | 1.06 | 1.03 | 1.09 |
| **excess, exponent 1.0** | 1.21 | 1.14 | **1.00** | **0.95** | **1.07** |
| excess, exponent 1.5 | 1.21 | 1.16 | 0.95 | 0.94 | 1.06 |
| vertex ratio ^ 0.75 | 1.22 | 1.23 | 1.00 | 0.97 | 1.10 |
| fixed ω 1.5 (current default) | 1.89 | 1.12 | 1.45 | 1.51 | 1.47 |
| fixed ω 2.0 | 1.32 | 1.59 | 1.42 | 1.41 | 1.43 |
| fixed ω 3.0 | 1.11 | 2.26 | 1.51 | 1.39 | 1.51 |
| diameter ratio ^ 1.25 | 2.03 | 1.09 | 1.60 | 1.77 | 1.58 |

**How to read the table:**
- Each value is a regret: the geometric mean over graphs of how many times worse a policy is than the best fixed ω for that graph and metric, so 1.00 means always best.
- Below 1 means better than every fixed ω. Adaptive modes can get there because they vary ω between levels.
- "Balanced" averages the four metrics' log regrets.
- The oracle has to pick one fixed ω per graph for all four metrics at once, so its regret on each metric is above 1.

The harness is [`analysis/omega.py`](../../analysis/omega.py); every run is in the CSVs here.

## Before and after

Seed 0, at the new defaults. Left: fixed ω 1.5. Right: `interlevel_mode = "excess"`. Each panel gives exact crossings and RNG quality.

![6-ary tree, 1,555 vertices](tree_06_04.png)

![6-ary tree, 9,331 vertices](tree_06_05.png)

![binary tree](binary_tree_1023.png)

![Barabási-Albert tree](ba_tree_1000.png)

![caterpillar](caterpillar_500.png)

crack has no leaves, so the two layouts are identical, as on every graph without pruned levels:

![crack, control](crack.png)

`before_after.png` stacks all six. `uv run python analysis/omega.py pictures` regenerates them, in about 12 s.

## Setup

- **Graphs:** 23 graphs from the follow-up set: the six real-world graphs and 3elt, leafy graphs, small graphs with few coarsening levels, LFR, power-law, Sierpinski and the damaged grid.
- **Base setting:** the new defaults (strut factor 4, centroid 0, pruned coarsening, 20 iterations); 3 seeds per setting.
- **Fixed ω:** 1.3, 1.5, 1.75, 2.0, 2.5 and 3.0.
- **Adaptive modes**, new option `interlevel_mode`, with exponent p (`interlevel_exponent`). The edge strut on level k is L_β · ω_0 ⋯ ω_(k−1), where:
  - `vertices`: ω_k = (|V_k| / |V_(k+1)|)^p, the vertex ratio from thesis §6.1, the right way up.
  - `diameter`: ω_k = (diam_k / diam_(k+1))^p, Hu's ratio of graph diameters, estimated by a double BFS sweep.
  - `excess`: ω_k = ω · max(1, |V_k| / (2 |V_(k+1)|))^p, fixed ω raised only where a level shrinks more than matching can.

## Findings

**The best fixed ω varies, but not where expected** (`features.csv`, and `analyse` prints the full table):
- Meshes, finite-element graphs and the Sierpinski graphs: ω 1.5 on most metrics.
- LFR and power-law graphs prefer 2–3, but their regret at 1.5 is only 4%. They're flat.
- Trees with heavy pruning (6-ary, binary, BA, caterpillar) want 2–3.

The diameter / √n regime test from the iteration study doesn't separate these groups at the new defaults. The 6-ary tree (0.10) and bcsstk33 (0.27) sit together but want ω 3 and 1.5. The Sierpinski graph (2.2) and the caterpillar (4.5) are both high but want 1.5 and 2. The signal that does separate them is the shrink ratio of the pruned levels.

**The vertex-ratio mode (§6.1) works, but only by accident on meshes.** Matching shrinks a mesh by about 1.8× per level, and 1.8^0.75 ≈ 1.55, so on meshes p = 0.75 is close to fixed 1.5. It's slightly worse on some meshes: Sierpinski kNN quality falls from 0.94 to 0.89, and crack stress rises from 0.011 to 0.015. Its gains all come from trees, where pruned levels shrink 2.3–7× and ω rises with them.

**The diameter mode is the worst policy tested.** Pruning a layer of leaves removes many vertices but shortens the diameter by only 2, so diameter ratios stay near 1.3–1.5 on trees, where a large ω is needed. On meshes the diameter ratio is about the square root of the vertex ratio, which makes ω too small at p ≤ 1.

**The excess mode isolates the useful part of the vertex ratio.** It changes nothing where matching alone coarsens the graph, and it raises ω exactly on the levels where pruning removed leaves. Ten seeds (`confirm.csv`):

| Graph | Setting | Crossings | Stress | RNG quality | kNN quality |
|---|---|---:|---:|---:|---:|
| 6-ary tree, 9,331 vertices | fixed 1.5 | 169,042 ± 1,188 | 0.189 | 0.000 | 0.001 |
| | excess | **4,487 ± 274** | 0.252 | **0.058** | **0.212** |
| 6-ary tree, 1,555 vertices | fixed 1.5 | 7,427 ± 54 | 0.171 | 0.001 | 0.002 |
| | excess | **497 ± 13** | 0.177 | **0.060** | **0.241** |
| binary tree | fixed 1.5 | 522 ± 46 | 0.164 | 0.140 | 0.165 |
| | excess | **210 ± 26** | 0.204 | **0.392** | **0.475** |
| BA tree | fixed 1.5 | 619 ± 49 | 0.179 | 0.150 | 0.256 |
| | excess | **260 ± 12** | 0.246 | **0.248** | **0.393** |
| caterpillar | fixed 1.5 | 6 ± 3 | 0.038 | 0.371 | 0.466 |
| | excess | **0 ± 0** | **0.022** | **0.415** | **0.568** |
| spider, star | either | the same within noise | | | |

On trees, stress rises (for example 0.189 → 0.252), as it does with any larger ω, while crossings and shape quality improve by large factors. Exponents 1.0 and 1.5 are within noise of each other. 1.0 is the simpler rule: on a pruned level, ω_k = 0.75 · |V_k| / |V_(k+1)|.

## What this changes

1. **`interlevel_mode = "excess"` with exponent 1.0 is now the default.** It's bit-identical to fixed ω on graphs without pruned levels, and much better on trees. It needs no graph statistics and costs nothing. The `thesis` preset keeps fixed ω.
2. **The regime question (2.2) mostly reduces to this rule.** The remaining ω preferences (LFR and power-law at 2–3) carry a 4% regret, too small to justify a classifier.
3. **Crossings versus stress on the large graphs** (from the follow-up) is untouched by this. It's a choice of objective, not something a rule can detect.

## Reproducing

```bash
uv run python analysis/omega.py features   # graph statistics, about 15 s
uv run python analysis/omega.py sweep      # fixed and adaptive omega, about 12 min on 24 cores
uv run python analysis/omega.py excess     # the excess mode, about 3 min
uv run python analysis/omega.py confirm    # 10 seeds on the graphs where excess differs, about 1 min
uv run python analysis/omega.py analyse    # the tables above
```
