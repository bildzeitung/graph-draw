# Clustering

Research program item 1.5 (thesis §6.4): does the layout show clusters?

**Result:** yes on dense clusters, and on sparse communities with two changes: a longer strut factor and Dr. Benson's cap sampler.
- **Noack's clique graphs:** our layout separates the clusters far better than Fruchterman–Reingold at every level of noise. This reproduces thesis Fig. 6.1.
- **Sparse LFR communities:** the defaults do poorly, but strut factor 32 with cap sampling doubles separation in 2D, and 3D raises it further.
- **The best setting** (strut factor 32, cap sampling, 3D) beats Fruchterman–Reingold everywhere except on almost disjoint communities, where they tie.
- **A strut factor of 32 also helps other graphs slightly,** so it's now the default.

The harness is [`analysis/clustering.py`](../../analysis/clustering.py), and every run is in the CSVs here. "Defaults" in the tables and pictures means the defaults during this study, with strut factor 4. The harness pins that, so the results reproduce now that the default is 32. The [gallery](../gallery/README.md) shows both cluster graphs at the current defaults. All graphs are generated in memory from fixed seeds.

## Graphs and measures

- **Noack's G(8, 50, 1.0, p)**, as in thesis Fig. 6.1 and Noack (2003): eight 50-vertex cliques, with each pair of vertices in different cliques joined with probability p. Even at p = 0.1 each vertex has about 35 edges leaving its clique against 49 inside, a mixing of 0.42.
- **LFR benchmarks**, 1,000 vertices, about 34 communities of 20–50, mean degree 15. Communities are sparse inside, unlike cliques. Mixing, the share of edges between communities, runs from 0.03 to 0.57. The tables give the measured mixing, which is higher than the generator's nominal μ.
- **Community separation:** the share of each vertex's 10 nearest drawn neighbours that are in its own community. Chance is about 0.12 for Noack and 0.03 for LFR.
- **Silhouette:** how much closer vertices sit to their own community than to the nearest other one, from −1 to 1. It's in `results.csv`. Wherever two methods' separation differs by more than 0.02, silhouette ranks them the same way: 303 of 303 pairs.
- **Runs:** 5 seeds each, reported as mean ± 95% half-width.

## Noack's graphs (thesis Fig. 6.1)

![Noack's graphs at four values of p, laid out four ways](noack.png)

| p (mixing) | Thesis preset | Defaults | Defaults, 3D | Strut 32 + cap | Strut 32 + cap, 3D | Fruchterman–Reingold |
|---|---:|---:|---:|---:|---:|---:|
| 0.1 (0.42) | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.80 ± 0.02 |
| 0.2 (0.59) | 0.99 | 0.99 | 1.00 | 1.00 | 1.00 | 0.65 ± 0.03 |
| 0.3 (0.68) | 0.88 ± 0.10 | 0.95 ± 0.03 | 0.99 | 1.00 | 1.00 | 0.56 ± 0.01 |
| 0.4 (0.74) | 0.61 ± 0.08 | 0.79 ± 0.04 | 0.92 ± 0.09 | 0.97 ± 0.02 | **0.98 ± 0.03** | 0.44 ± 0.03 |
| 0.5 (0.78) | 0.41 ± 0.04 | 0.58 ± 0.05 | 0.68 ± 0.12 | 0.72 ± 0.08 | **0.89 ± 0.09** | 0.30 ± 0.05 |
| 0.6 (0.81) | 0.22 ± 0.02 | 0.31 ± 0.05 | 0.42 ± 0.10 | 0.48 ± 0.09 | **0.61 ± 0.07** | 0.18 ± 0.03 |

- **The thesis's claim holds.** Its Fig. 6.1 shows clean clusters at p = 0.1 and 0.2, merging at 0.4 and mixed at 0.6, and the reproduction above matches. Fruchterman–Reingold, a standard spring embedder, blurs the clusters into a disc from p = 0.1. That supports Noack's point that classic force-directed layouts hide clusters, and the thesis's point that this algorithm doesn't.
- **Each change since the thesis helps.** The current defaults beat the thesis preset from p = 0.3. Strut factor 32 keeps clusters apart at p = 0.4 and 0.5, and 3D helps again.
- **Cap sampling matters little here.** Cliques have no distance-two pairs inside, and at p ≥ 0.5 the cap keeps every strut.

## LFR communities

![LFR graphs at three mixing levels, laid out four ways](lfr.png)

The 3D row is shown in a fixed oblique projection, which hides some of the separation the 3D scores measure. With 34 communities, some colours repeat.

| Mixing | Thesis preset | Defaults | Defaults + cap | Defaults, 3D | Strut 32 + cap | Strut 32 + cap, 3D | Fruchterman–Reingold |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.03 | 0.36 | 0.38 | 0.51 | 0.68 | 0.61 | 0.87 ± 0.03 | **0.89 ± 0.01** |
| 0.10 | 0.21 | 0.26 | 0.40 | 0.50 | 0.56 | **0.85 ± 0.04** | 0.48 ± 0.04 |
| 0.15 | 0.19 | 0.24 | 0.37 | 0.47 | 0.53 | **0.83 ± 0.01** | 0.37 ± 0.02 |
| 0.23 | 0.17 | 0.21 | 0.30 | 0.41 | 0.45 | **0.74 ± 0.03** | 0.26 ± 0.02 |
| 0.31 | 0.16 | 0.19 | 0.22 | 0.36 | 0.36 | **0.62 ± 0.03** | 0.20 ± 0.01 |
| 0.44 | 0.13 | 0.15 | 0.16 | 0.28 | 0.23 | **0.44 ± 0.01** | 0.13 ± 0.01 |
| 0.57 | 0.09 | 0.10 | 0.10 | 0.17 | 0.14 | **0.24 ± 0.02** | 0.08 ± 0.01 |

**Why sparse communities are harder.** The only repulsion in the model is the neighbour-of-neighbour struts, which act two hops apart. Fruchterman–Reingold repels every pair of vertices.
- **A first guess was wrong.** It was that the struts inflate each community by pushing its distance-two pairs apart, so shorter struts should help. They don't: strut factor 2 is worse than 4, and 32 is best (`struts.csv`).
- **Longer struts push neighbouring communities further apart.** That helps more than inflating each community hurts. The effect levels off at 16–32.
- **The cap sampler adds to that.** It drops struts where both ends have many, which is inside dense communities, so communities stay compact while the struts between them remain.
- **3D gives communities more room** to sit apart, as in the [Benson study](../benson/README.md).

| Strut factor (2D, mixing 0.15) | All struts | Cap α 0.5 | Cap α 1 |
|---|---:|---:|---:|
| 2 | 0.20 | 0.21 | 0.24 |
| 4 (old default) | 0.24 | 0.36 | 0.37 |
| 8 | 0.26 | 0.45 | 0.45 |
| 16 | 0.29 | 0.55 | 0.51 |
| 32 | 0.29 | 0.58 | 0.53 |

Strut factor 32 with cap and 3D wins from mixing 0.10 upward, by up to 3.5×: 0.44 against 0.13 at mixing 0.44. Fruchterman–Reingold is still slightly ahead on nearly disjoint communities (mixing 0.03), where global repulsion is all it takes.

## A longer strut factor in general (`general.csv`)

The clustering result suggests a longer strut factor as the default. On the 23 graphs of the [ω study](../omega/README.md), at the defaults of the time (3 seeds):

| Strut factor | Crossings | Stress | RNG quality | kNN quality | Balanced |
|---|---:|---:|---:|---:|---:|
| 4 (old default) | 1.23 | 1.06 | 1.08 | 1.06 | 1.10 |
| 8 | 1.10 | 1.01 | 1.04 | 1.03 | 1.04 |
| 16 | 1.06 | 1.01 | 1.02 | 1.01 | 1.03 |
| **32** | **1.02** | **1.01** | **1.01** | **1.01** | **1.01** |

Each value is a regret against the best of the four for each graph, as in the ω study: 1.00 means always best.

**Strut factor 32 is best or tied on almost every graph:**
- The damaged grid improves from 233 crossings to 12, because strut factor 4 drew it poorly under pruned coarsening.
- The BA tree goes from 274 crossings to 184, and add32 from 13.5k to 12.4k.
- LFR has 10% fewer crossings, and fe_ocean and finan512 have higher shape quality.

There are two small losses. Sierpinski goes from 22 to 28 crossings, which is within its seed noise. The spider has 20% more crossings (9.2k → 11.0k), with the same shape quality. Layout time is unchanged (mean 4.7 s against 4.9 s), since the strut factor only changes lengths.

## What this changes

1. **Strut factor 32 is now the default** (it was 4). It's better on clusters and slightly better or equal almost everywhere else. The `thesis` preset keeps 2.
2. **For community graphs, recommend `strut_sampling = "cap"` and 3D.** The cap sampler stays opt-in, because at α = 1 it hurts meshes ([Benson study](../benson/README.md)).
3. **Since closed:** a global repulsion term for nearly disjoint communities, where Fruchterman–Reingold remained slightly ahead. The sampled long-range struts of 4.5 add it, and with them the layout beats Fruchterman–Reingold on every community graph ([`docs/longrange/`](../longrange/README.md)).

## Reproducing

```bash
uv run python analysis/clustering.py run        # 520 runs, about 1 min on 24 cores
uv run python analysis/clustering.py struts     # strut factor x sampling, about 1 min
uv run python analysis/clustering.py general    # strut factor on the omega-study graphs, about 4 min
uv run python analysis/clustering.py report     # separation table; --metric silhouette, --csv-name struts.csv
uv run python analysis/clustering.py pictures   # noack.png, lfr.png
```
