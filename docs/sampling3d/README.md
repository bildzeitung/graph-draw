# Strut sampling and 3D

Research program items 2.9 (graph-adaptive strut sampling) and 2.10 (3D layouts), at the current defaults (strut factor 32).

**Results:**
- **Compiled samplers.** The cap and round-robin samplers now run under Numba, 15–20× faster and with identical struts. Sampling now makes large layouts faster: finan512 takes 5.8 s with cap sampling against 13.1 s with all struts.
- **No sampler rule.** Keeping all struts stays the best general choice. Cap sampling helps sparse communities and the 6-ary trees, and hurts meshes and other trees. No graph statistic picks it reliably: the best rule found only rediscovers the three LFR graphs.
- **3D is better almost everywhere.** It is the best setting on almost every graph that isn't a flat mesh, and much better on the real-world graphs: bcsstk33 kNN quality rises from 0.19 to 0.87. Large graphs take 1.3–2× as long. The CLI now writes 3D layouts as an interactive HTML viewer.
- **3D doesn't help as a start for 2D.** Laying out the coarse levels in 3D and projecting to 2D gives more crossings than 2D throughout.

The harness is [`analysis/sampling3d.py`](../../analysis/sampling3d.py); every run is in the CSVs here.

## Setup

- **Graphs:** the 23 graphs of the [ω study](../omega/README.md), plus two Noack clique graphs (p = 0.4, 0.5) and two more LFR graphs (nominal μ 0.1 and 0.2) from the [clustering study](../clustering/README.md). `lfr_1000` and `lfr_0.06` are the same graph, so it counts once in the regret tables.
- **Settings:** the current defaults, 3 seeds each.
- **Metrics:**
  - crossings, in 2D only;
  - stress;
  - RNG and kNN shape quality;
  - community separation, on graphs with communities.
- **Regret:** each table gives the geometric-mean regret against the best setting in that table for each graph and metric, so 1.00 means always best. "Balanced" averages the metrics' log regrets. "Time" is the geometric-mean layout time relative to the first row.
- **Timing:** the CSVs' times were measured with 24 runs in parallel. The timings quoted below come from a separate run on an otherwise idle machine (`timing.txt`).

## Compiled samplers

[`_struts_numba.py`](../../src/graph_draw/algorithm/_struts_numba.py) ports both samplers.
- **Same draws, same struts.** Each kernel takes the same random draws as the Python version, in the same order, so its struts are identical. A test checks that on four graph types, three α values and three seeds.
- **Fallback.** Without Numba (`pip install graph-draw[fast]`), the Python versions run.

| Graph | Cap, Python | Cap, compiled | Round-robin, Python | Round-robin, compiled |
|---|---:|---:|---:|---:|
| bcsstk33 | 0.77 s | 0.04 s | 1.85 s | 0.10 s |
| finan512 | 1.83 s | 0.10 s | 2.68 s | 0.20 s |

Finest level only, α = 1. Before this, the cap sampler took 2.2 s of a 5.2 s bcsstk33 layout and cancelled the time saved by smoothing fewer struts. Now sampling is a real speed-up (seconds, seed 0, idle machine):

| Graph | All struts | Cap α 2 | Cap α 1 |
|---|---:|---:|---:|
| bcsstk33 | 4.8 | 3.6 | 2.9 |
| bcsstk31 | 9.4 | 9.2 | 9.3 |
| finan512 | 13.1 | 8.6 | 5.8 |
| fe_ocean | 21.8 | 21.3 | 18.9 |

The saving follows how many struts the cap drops. finan512 keeps 14% of its struts and bcsstk33 30%, while bcsstk31 and fe_ocean keep about a third and spend their time elsewhere.

## Which sampler, for which graph? (`samplers.csv`)

| Setting | Crossings | Stress | RNG quality | kNN quality | Community | Balanced | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| **all struts** | 1.16 | **1.00** | **1.12** | 1.13 | 1.48 | **1.11** | 1.00× |
| cap α 0.5 | 4.06 | 1.51 | 1.44 | 1.33 | **1.03** | 1.85 | 0.77× |
| cap α 1 | 1.58 | 1.20 | 1.18 | 1.13 | 1.04 | 1.26 | 0.76× |
| cap α 2 | **1.16** | 1.07 | 1.14 | **1.09** | 1.16 | 1.12 | 0.83× |
| round-robin α 1 | 2.07 | 1.26 | 1.28 | 1.21 | 1.76 | 1.43 | 0.80× |
| round-robin α 2 | 1.23 | 1.11 | 1.15 | 1.14 | 1.76 | 1.17 | 0.92× |
| oracle: best per graph | 1.02 | 1.05 | 1.02 | 1.02 | 1.01 | 1.03 | |

**All struts and cap α 2 tie overall,** and cap α 2 is 17% faster. Neither should be the default for everyone, because what they trade differs by graph:
- **Cap α 1 suits sparse communities.** On LFR, separation rises from 0.29 to 0.53 and crossings fall 27%.
- **The cap also suits the 6-ary trees:** at α 1, kNN quality rises from 0.23 to 0.34 on tree_06_04 and from 0.21 to 0.30 on tree_06_05.
- **It hurts other trees and meshes:** random tree crossings 20 → 84, Sierpinski 28 → 156, grid kNN quality 0.82 → 0.66. Cap α 2 loses less on these, but doubles the 6-ary tree's crossings, 4,232 → 7,366.
- **Round-robin is never needed.** α 2 is best on four graphs, but only by a hair, and it loses badly on communities: 0.22 against 0.53 for cap.

**A per-graph rule gains little.** The oracle's balanced regret is 1.03 against 1.11 for all struts.
- **Best rules tried:** "cap α 1 when the mean degree is above 15", and "cap α 1 when there are more than 3 distance-two pairs per edge". Both reach 1.07–1.08.
- **They pick only a few graphs.** The degree rule picks the three LFR graphs, the two bcsstk graphs and the Noack graphs. The strut-density rule also picks trees where the cap hurts.
- **Clustering coefficient doesn't separate them either.** The graphs the cap helps (LFR 0.27–0.51) and hurts (Sierpinski 0.45, crack 0.47) overlap.

What the cap actually responds to is community structure, which is what a user knows and a statistic doesn't. So the sampler stays a user choice:
- **all struts** by default;
- **`strut_sampling = "cap"`** for graphs with communities;
- **cap α 2** for speed on large, hub-heavy graphs.

## 3D (`dims.csv`)

| Setting | Stress | RNG quality | kNN quality | Community | Balanced | Time |
|---|---:|---:|---:|---:|---:|---:|
| 2D, all struts | 1.22 | 1.68 | 1.59 | 2.07 | 1.49 | 1.00× |
| 2D, cap α 1 | 1.45 | 1.73 | 1.56 | 1.40 | 1.57 | 0.76× |
| **3D, all struts** | **1.00** | **1.02** | **1.07** | 1.31 | **1.04** | 1.03× |
| 3D, cap α 1 | 1.27 | 1.24 | 1.17 | **1.00** | 1.22 | 0.92× |

**Benson's 3D result holds on the real-world graphs:**

| Graph | kNN quality, 2D | kNN quality, 3D | Stress, 2D | Stress, 3D |
|---|---:|---:|---:|---:|
| bcsstk33 | 0.19 | **0.87** | 0.046 | **0.018** |
| fe_ocean | 0.15 | **0.49** | 0.044 | 0.043 |
| bcsstk31 | 0.32 | **0.56** | 0.049 | **0.035** |
| 3elt | 0.65 | **0.89** | 0.094 | **0.074** |
| add32 | 0.43 | **0.63** | 0.300 | 0.297 |
| finan512 | 0.14 | **0.28** | 0.057 | 0.057 |
| crack | 0.92 | 0.92 | 0.011 | 0.011 |

- **Where 3D helps:** the stiffness matrices (bcsstk) and finite-element models are 3D objects, and squashing them flat is what made their 2D drawings poor. Trees gain too: binary tree kNN quality goes from 0.52 to 0.79.
- **Where it doesn't:** flat meshes (crack, the grids, the Sierpinski graphs) come out the same.
- **Communities:** 3D with cap sampling is best, at 0.83 on LFR at mixing 0.15, as in the clustering study.
- **Cost:** on small graphs 3D takes about as long as 2D. On the large ones it takes 1.3–2× as long on an idle machine: bcsstk33 6.3 s against 4.8 s, bcsstk31 18.3 s against 9.4 s.

**3D output.** `graph-draw -d 3` lays out in 3D and writes an HTML viewer by default. The page is self-contained: it needs no network and embeds the layout as JSON.
- **Controls:** drag to rotate (shift-drag to pan), scroll to zoom, double-click to reset, hover over a vertex for its label.
- **Depth:** nearer edges and vertices are drawn darker.
- **SVG:** `-o file.svg` writes the 3D layout projected onto its two widest principal axes.
- **2D:** `-f html` (or an `.html` output name) gives the same viewer for 2D layouts.
- **Metrics:** the shape metrics and stress work in 3D, and the crossing metrics are refused.

## 3D as a start for 2D (`flatten.csv`)

Can a 3D layout, untangled in more room, start a better 2D one?
- **flatten k:** lays out every level in 3D except the finest k. On reaching those it projects the layout onto its two principal axes and carries on in 2D (`layout_graph(..., dimensions=3, flatten_levels=k)`).
- **project:** lays out fully in 3D, then projects.

| Setting | Crossings | Stress | RNG quality | kNN quality | Community | Balanced |
|---|---:|---:|---:|---:|---:|---:|
| **2D throughout** | **1.10** | **1.01** | 1.07 | **1.02** | 1.05 | **1.05** |
| 3D, projected | 1.38 | 1.06 | **1.06** | 1.06 | **1.03** | 1.13 |
| flatten 1 | 1.32 | 1.05 | 1.11 | 1.08 | 1.06 | 1.14 |
| flatten 2 | 1.27 | 1.04 | 1.11 | 1.06 | 1.05 | 1.12 |
| flatten 4 | 1.14 | 1.03 | 1.08 | 1.03 | 1.05 | 1.07 |
| flatten 8 | 1.08 | 1.01 | 1.07 | 1.02 | 1.07 | 1.05 |

**It doesn't help.** The more levels stay in 3D, the worse the result. At flatten 8 most graphs are 2D at every level, so it matches 2D.
- **Why:** projecting a 3D layout overlays parts that sat apart in depth, and the remaining 2D levels can't separate them again. Trees suffer most: binary tree crossings 203 → 444 at flatten 1.
- **One exception:** plain projection gives fewer crossings on dense graphs, for example fe_ocean 2.84 M → 2.54 M, 3elt 8.1k → 7.4k and LFR −4%. It's worse elsewhere.
- **The option stays as an experiment.** `flatten_levels` remains a keyword of `layout_graph` so these runs reproduce, but it isn't exposed in the config or CLI.

## What this changes

1. **Compiled samplers.** Cap and round-robin run under Numba with identical results. Sampling is now a real speed option for large graphs.
2. **No default sampler rule.** All struts stays the default. For community graphs, use cap sampling. For speed on large hub-heavy graphs, use cap α 2.
3. **3D in the CLI:** `--dimensions 3`, with an interactive HTML viewer (`--format html`, also for 2D). For graphs that are 3D objects, or have communities, 3D is the better drawing.
4. **A 3D start doesn't improve 2D layouts.** That question closes.

## Reproducing

```bash
uv run python analysis/sampling3d.py samplers   # 504 runs, about 8 min on 24 cores
uv run python analysis/sampling3d.py dims       # 168 runs, about 4 min
uv run python analysis/sampling3d.py flatten    # 420 runs, about 6 min
uv run python analysis/sampling3d.py features   # graph statistics
uv run python analysis/sampling3d.py analyse    # the tables above, and per-graph tables
```
