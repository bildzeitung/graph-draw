# Sampled long-range struts

Research program item 4.5: can sampled long-range terms give the model the global repulsion it lacks, and can they replace neighbour-of-neighbour struts around hubs?

**Results:**
- **Communities separate.** With cap sampling and strong long-range struts, LFR community separation reaches 1.00 at mixing 0.03 and 0.95 at mixing 0.15 in 2D, against 0.61 and 0.53 before. In 3D it reaches 0.99 at mixing 0.15. Fruchterman–Reingold scores 0.89 and 0.37. The gap 1.5 left open is closed, by a wide margin.
- **Pushing beats pulling.** Struts that only push score far better than struts that also pull far pairs together (0.95 against 0.61 at mixing 0.15).
- **More samples beat more weight,** at the same total weight. The best setting tried, 256 samples at weight 64, was still improving.
- **Not a default.** Strong long-range struts hurt meshes, above all fe_ocean, whose crossings rise from 2.8 M to 7.5 M, and they make large layouts up to 2.4× slower. A light setting (16 samples, weight 4) costs little and helps trees and hub-heavy graphs, but not enough to change the default.
- **Around hubs, partly.** Cap sampling drops most struts around hubs, and long-range struts repair the damage that does to trees and meshes. Together they beat all struts on the hub-heavy graphs, and run faster: add32 crossings fall from 12.4k to 9.3k, and the spider's halve. The large meshes still lose.

The harness is [`analysis/longrange.py`](../../analysis/longrange.py); every run is in the CSVs here.

## The model

The thesis model's only push is the neighbour-of-neighbour strut, between vertices two hops apart. Vertices further apart never interact, so two communities joined by a few edges can lie on top of each other. Fruchterman–Reingold repels every pair, which is why it was ahead on nearly disjoint communities ([clustering study](../clustering/README.md)).

[`longrange.py`](../../src/graph_draw/algorithm/longrange.py) extends the strut to every graph distance, sampled:
- **Partners:** in each smoothing iteration, every vertex draws `long_range_samples` random partners, fresh each time.
- **Length:** a partner at graph distance d ≥ 3 gets a strut of length (d / 2) × the neighbour-of-neighbour strut length. That is the neighbour-of-neighbour strut's own rule at d = 2, so the struts form one family. Nearer pairs are skipped: they already have an edge or a strut.
- **Push or spring:** with `long_range_mode = "push"`, the default, a strut acts only while the pair is drawn closer than its length, so it's a repulsion. With `"spring"` it also pulls pairs drawn too far apart, like a sampled stress term.
- **One-sided:** the strut moves only the vertex that drew it, with weight `long_range_weight`, so each vertex has exactly its own samples. Its partner is affected only through its own samples.
- **Gauss-Seidel:** the struts join the right-hand side and their weight joins deg_H, as every strut does. Inactive push struts are left out rather than kept as anchors, so they don't damp the vertex.
- **Graph distances:**
  - exact on levels of up to 2,000 vertices;
  - on larger levels, estimated from breadth-first distances to 16 pivots chosen in farthest-point order. The estimate is the landmark lower bound max_p |d(i, p) − d(j, p)|.
- **Cost:** 16 BFS runs per level, then O(|V| × samples) per iteration. The per-iteration step is compiled with Numba (`_longrange_numba.py`). It matches the NumPy reference, which a test checks, and is 10× faster: 18 ms per iteration on finan512 at 16 samples.

Off by default (`long_range_samples = 0`); layouts at the defaults are unchanged.

## Setup

- **Community graphs:** the 13 graphs of the clustering study, 5 seeds:
  - Noack's clique graphs, p 0.1–0.6;
  - LFR, 1,000 vertices, 34 communities, measured mixing 0.03–0.57.
- **General graphs:** the 23 graphs of the [ω study](../omega/README.md) and five community graphs, 3 seeds, scored on crossings, stress, RNG and kNN shape quality, and community separation, with regret as in the [sampling and 3D study](../sampling3d/README.md).
- **Settings:** the current defaults, plus the options named. "lr4" is 16 samples at weight 4; "s256 w64" is 256 samples at weight 64. "Cap" is `strut_sampling = "cap"`, α 1.
- **Timing:** the CSV times are with 24 runs in parallel; the timings quoted are the fastest of three runs, settings interleaved (`timing.txt`).

## Communities (`clusters.csv`)

![LFR graphs at three mixing levels, with and without long-range struts](lfr.png)

| Mixing | Defaults | lr4 | s256 w64 | Cap | Cap + lr4 | Cap + s256 w64 | Cap + s256 w64, spring | Cap, 3D | Cap + lr4, 3D | Cap + s256 w64, 3D | Fruchterman–Reingold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.03 | 0.43 | 0.77 | 0.99 | 0.61 | 0.90 | **1.00** | 0.81 | 0.87 | 0.99 | **1.00** | 0.89 |
| 0.10 | 0.31 | 0.39 | 0.94 | 0.56 | 0.69 | 0.98 | 0.68 | 0.84 | 0.95 | **1.00** | 0.48 |
| 0.15 | 0.28 | 0.34 | 0.89 | 0.53 | 0.65 | 0.95 | 0.61 | 0.83 | 0.92 | **0.99** | 0.37 |
| 0.23 | 0.24 | 0.28 | 0.79 | 0.45 | 0.53 | 0.87 | 0.54 | 0.74 | 0.85 | **0.96** | 0.26 |
| 0.31 | 0.22 | 0.24 | 0.64 | 0.36 | 0.41 | 0.74 | 0.44 | 0.62 | 0.72 | **0.89** | 0.20 |
| 0.44 | 0.17 | 0.18 | 0.39 | 0.23 | 0.23 | 0.48 | 0.33 | 0.44 | 0.47 | **0.69** | 0.13 |
| 0.57 | 0.11 | 0.11 | 0.16 | 0.14 | 0.12 | 0.19 | 0.16 | 0.24 | 0.23 | **0.33** | 0.08 |

Community separation, mean of 5 seeds; on these graphs the 95% half-widths are at most 0.06 (see the analysis output). Silhouette ranks the settings the same way wherever their separation differs clearly.

- **The strong setting separates communities in 2D** better than any setting did in 3D before: 0.95 against 0.83 at mixing 0.15.
- **Cap sampling still adds.** It keeps communities compact while the long-range struts push them apart, so the two combine: 0.89 → 0.95 at mixing 0.15.
- **3D adds again,** and is best at every mixing level. At mixing 0.44 it scores 0.69 against 0.13 for Fruchterman–Reingold.
- **Push, not spring.** At the strong setting, a spring scores 0.61 at mixing 0.15 against 0.95 for push. A spring pulls far communities back in as hard as it pushes near ones out.
- **Noack's graphs are unchanged.** Their diameter is 2, so no pair is at distance 3 and there are no long-range struts. The small differences are seed noise from the extra random draws.

### Strength (`strength.csv`)

Separation with cap sampling, 2D, 3 seeds:

| Samples × weight | Mixing 0.03 | Mixing 0.15 | Mixing 0.23 | Mixing 0.44 |
|---|---:|---:|---:|---:|
| 16 × 4 | 0.89 | 0.65 | 0.53 | 0.23 |
| 4 × 16 | 0.86 | 0.54 | 0.42 | 0.18 |
| 64 × 1 | 0.91 | 0.70 | 0.55 | 0.25 |
| 64 × 16 | 0.98 | 0.86 | 0.72 | 0.30 |
| 256 × 4 | 0.98 | 0.87 | 0.75 | 0.35 |
| 256 × 64 | **1.00** | **0.95** | **0.88** | **0.48** |

- **Samples matter more than weight.** At the same total (64 per vertex), 64 × 1 beats 16 × 4, which beats 4 × 16: fresh partners average the push out, while a few heavy struts jolt each vertex.
- **With few samples, more weight hurts:** 4 × 64 is worse than 4 × 1 everywhere except on the nearly disjoint graph, for example 0.42 against 0.59 at mixing 0.15.
- **It hadn't levelled off** at 256 × 64. On 1,000-vertex graphs the strength costs almost nothing: every setting took 1.1–1.4 s.

## Other graphs (`general.csv`)

| Setting | Crossings | Stress | RNG quality | kNN quality | Community | Balanced | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| all struts (default) | 1.39 | **1.08** | 1.25 | 1.30 | 2.20 | 1.27 | 1.00× |
| cap | 1.88 | 1.29 | 1.29 | 1.28 | 1.49 | 1.42 | 0.87× |
| lr4 | 1.42 | **1.05** | 1.26 | 1.33 | 1.98 | 1.27 | 1.55× |
| cap + lr4 | 1.38 | 1.10 | **1.21** | 1.21 | 1.36 | 1.23 | 1.44× |
| s64 w16 | 1.35 | 1.15 | 1.25 | 1.28 | 1.48 | 1.26 | 1.79× |
| cap + s64 w16 | **1.27** | 1.22 | **1.21** | 1.17 | 1.12 | **1.22** | 1.67× |
| s256 w64 | 1.38 | 1.43 | **1.21** | 1.18 | 1.06 | 1.30 | 2.30× |
| cap + s256 w64 | 1.29 | 1.52 | 1.22 | **1.15** | **1.01** | 1.29 | 2.19× |

No setting is better everywhere, so the option stays off by default.
- **Where long-range struts help:**
  - **Communities:** see above.
  - **Trees:** binary tree crossings fall from 203 to 85 at s256 w64, and Sierpinski 3282's from 28 to 5.
  - **Hub-heavy graphs, with cap sampling:** add32 crossings fall from 12.4k to 9.3k, tree_06_05 from 4,232 to 2,688, and the spider from 11.0k to 5.4k, with cap + lr4.
- **Where they hurt:**
  - **Large meshes:** fe_ocean crossings rise from 2.8 M to 4.0 M at cap + lr4 and to 7.5 M at s256 w64, and crack goes from 10 to 24–37.
  - **Grids lose shape:** grid kNN quality falls from 0.82 to 0.66.
  - **Stress on meshes, at strong settings:** hexagon stress rises from 0.009 to 0.05. A strong push inflates a flat mesh.
- **Light settings tie the default.** lr4 alone has the same balanced regret as all struts (1.27), and cap + lr4 is slightly better (1.23), gaining on communities and trees and losing on meshes.

### Around hubs

Cap sampling is the existing answer to hubs: it drops most of a hub's struts, but it costs quality on trees and meshes (balanced regret 1.42). Long-range struts restore that: cap + lr4 has regret 1.23 against 1.27 for all struts, and Sierpinski 3282 crossings fall from 156 under cap alone to 35. So yes, sampled terms can stand in for the struts the cap drops around hubs. Cap + lr4 keeps most of the cap's time saving, so it is faster than all struts on every large graph. Only the strong setting costs more, up to 2.4× on fe_ocean:

| Graph | All struts | Cap | Cap + lr4 | Cap + s64 w16 | Cap + s256 w64 |
|---|---:|---:|---:|---:|---:|
| bcsstk33 | 5.1 | 3.0 | 3.5 | 3.7 | 4.4 |
| bcsstk31 | 9.6 | 6.5 | 7.5 | 7.9 | 11.2 |
| finan512 | 8.7 | 4.4 | 6.1 | 7.6 | 14.2 |
| fe_ocean | 11.7 | 8.5 | 10.9 | 13.3 | 27.7 |

Seconds, seed 0, fastest of three with the settings interleaved (`timing`). The machine was busy with other work, so the absolute times are slow, but every setting saw the same load.

### On the anvaka corpus (`general_anvaka.csv`, Nov 28, 2026)

The same eight settings on the 75 distinct graphs of [anvaka's library comparison](../../samples/README.md), 3 seeds each:

| Setting | Crossings | Stress | RNG quality | kNN quality | Community | Balanced | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| all struts (default) | 1.69 | 1.15 | 1.41 | 1.43 | 1.14 | 1.40 | 1.00× |
| cap | 1.70 | 1.27 | 1.65 | 1.46 | 1.14 | 1.50 | 0.69× |
| lr4 | 1.41 | **1.06** | 1.27 | 1.30 | 1.02 | 1.25 | 1.55× |
| cap + lr4 | 1.24 | 1.13 | 1.30 | 1.18 | 1.01 | 1.21 | 1.18× |
| s64 w16 | 1.39 | 1.14 | 1.26 | 1.23 | 1.01 | 1.25 | 1.70× |
| cap + s64 w16 | **1.22** | 1.23 | 1.24 | 1.12 | **1.00** | **1.20** | 1.34× |
| s256 w64 | 1.52 | 1.28 | 1.21 | 1.19 | **1.00** | 1.29 | 2.13× |
| cap + s256 w64 | 1.23 | 1.34 | **1.19** | **1.11** | **1.00** | 1.21 | 1.80× |

The gap to the default is wider here than on the study graphs. The corpus has many hub-heavy and leafy graphs and only a few large meshes.
- **Gains:** with cap + s64 w16, crossings fall on 45 of the 75 graphs by more than 5%:
  - starOfStars: 21k → 322
  - megaStars: 18.7k → 2.6k, and 25 s → 3.4 s
  - wordnet_nouns: 247k → 82k
  - EVA: 7.5k → 3.0k
  - Erdos02: 1.1 M → 0.44 M
- **Losses:** crossings rise on 15 graphs, among them fs_541_1 (19k → 36k), rajat14 and the small chains and rings (olm1000, G11, qh882).

[Leaf discs](../leafdiscs/README.md), a later option, do better still on this corpus (balanced regret 1.04 against 1.46 for all struts, in a separate run). They do it by removing the leaf struts instead of sampling them. Long-range struts on top of leaf discs help further on most graphs (balanced regret 1.11 against 1.22 for discs alone) but still hurt meshes; see [`docs/leafdiscs/`](../leafdiscs/README.md).

## What this changes

1. **New option:** `long_range_samples`, `long_range_weight`, `long_range_mode` and `long_range_pivots`. Off by default, so default layouts are unchanged.
2. **For community graphs,** use cap sampling with strong long-range struts, and 3D if possible:

   ```toml
   [layout]
   strut_sampling = "cap"
   long_range_samples = 256
   long_range_weight = 64
   ```

   With `--dimensions 3`, this separates LFR communities almost perfectly up to mixing 0.3.
3. **For hub-heavy graphs that aren't meshes,** cap + lr4 (16 samples, weight 4) is a modest improvement over all struts, and faster.
4. **The clustering gap is closed.** The model now beats Fruchterman–Reingold on every community graph tested, including nearly disjoint ones.

## Reproducing

```bash
uv run python analysis/longrange.py clusters    # 780 runs, about 2 min on 24 cores
uv run python analysis/longrange.py strength    # 240 runs, about 1 min
uv run python analysis/longrange.py general     # 672 runs, about 15 min
uv run python analysis/longrange.py general --corpus anvaka -j 12   # 1,800 runs, about 30 min
uv run python analysis/longrange.py analyse     # the tables above, and per-graph tables
uv run python analysis/longrange.py timing      # timing.txt, about 10 min
uv run python analysis/longrange.py pictures    # lfr.png
```
