# Leaf discs

An idea of the author's (Nov 28, 2026). Expanding a hub with many leaves through the full layout algorithm is heavy: it seems reasonable to distribute the leaves round the hub directly. The hub, its edges and its leaves then make a bounding circle, and the circles can be force-directed apart.

`leaf_discs = true` does this, and it is the default since Nov 28, 2026 (`leaf_discs = false`, or the `thesis` preset, turns it off). On the 75 graphs of the anvaka corpus it is the best setting tried on almost every graph that has leaves. Graphs with no leaves on any coarsening level, such as the large meshes, are unchanged.

![Leaf discs against the default and cap sampling](discs.png)

## Why

A hub with k leaves gets about k²/2 neighbour-of-neighbour struts among them. Smoothing spends them only on spreading the leaves round the hub. Across the anvaka corpus, more than half of all struts touch a leaf on 19 of the 77 graphs:

| Graph | Vertices | Leaves | Struts | Struts touching a leaf |
|---|---:|---:|---:|---:|
| bench_starOfStars | 4,795 | 99% | 545k | 100% |
| bench_megaStars | 7,237 | 91% | 6.1 M | 99% |
| bench_EVA | 4,475 | 87% | 264k | 99% |
| wordnet_nouns | 74,101 | 76% | 1.4 M | 91% |
| bench_npmMix4 | 7,000 | 45% | 15.2 M | 63% |

## The scheme

On every level of the hierarchy (`src/graph_draw/algorithm/leafdiscs.py`):

1. **Leave the leaves out.** Smoothing runs on the core: the level without its degree-1 vertices.
2. **Make each hub a disc.** A vertex with leaves gets a ring of radius ρ = max(L, s · deg / 2π), so its neighbours sit `leaf_spacing` (s) edge lengths apart. In 3D it is a sphere, with ρ = max(L, s · √(deg / 4π)).
3. **Push discs apart.** Every neighbour-of-neighbour strut at a disc is lengthened by e = ρ − L, and one between two discs by both. With long-range struts on, they get the same extra, so discs far apart in the graph repel too.
4. **Give a vertex surrounded by discs long enough edges.** An edge strut gets length max(L + eᵢ + eⱼ, Rᵢ, Rⱼ). Here R_v = Σ eⱼ / π over v's neighbours is the ring on which v's neighbouring discs fit side by side. Without this, a star of stars kept short edges and its discs overlapped.
5. **Place the leaves.**
   - Each hub's leaves go on its ring. They are shared among the angular gaps between the hub's other neighbours, in proportion to gap width, so a hub's edges never cross its own leaves.
   - The ring is shrunk where needed to half the distance to the nearest other core vertex.
   - This cap matters. Smoothing draws distances that differ from its strut lengths: elastics shorten edges, and long neighbour-of-neighbour struts stretch them. Rings at the full ρ overlapped their neighbours, and scaling them by the drawn edge scale ruined trees.

The next level then interpolates from all the vertices as usual.

## Results

Each graph was laid out at the current defaults with 3 seeds, in 2D. The settings were: all struts (the default), cap sampling (α 1), leaf discs at spacing 0.25 and 1, and leaf discs with cap sampling. The table gives regret: the geometric mean, over graphs, of how many times worse each setting is than the best setting on that graph (1 = best everywhere). "Balanced" is the mean over the five metrics.

**anvaka corpus** (75 graphs):

| Setting | Crossings | Stress | RNG quality | kNN quality | Community | Balanced | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| all struts (default) | 1.60 | 1.03 | 2.06 | 1.38 | 1.05 | 1.46 | 1.00× |
| cap sampling | 1.61 | 1.13 | 2.42 | 1.41 | 1.05 | 1.56 | 0.70× |
| **leaf discs, spacing 0.25** | **1.04** | 1.05 | **1.03** | **1.05** | 1.03 | **1.04** | 0.94× |
| leaf discs, spacing 1 | 1.11 | 1.05 | 1.04 | 1.05 | 1.03 | 1.06 | 0.93× |
| leaf discs + cap sampling | 1.32 | 1.16 | 1.12 | 1.10 | 1.03 | 1.17 | 0.71× |

**Study corpus** (the ω study's 23 graphs and 5 community graphs):

| Setting | Crossings | Stress | RNG quality | kNN quality | Community | Balanced | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| all struts (default) | 1.71 | 1.02 | 1.41 | 1.16 | 1.47 | 1.31 | 1.00× |
| cap sampling | 1.87 | 1.21 | 1.45 | 1.14 | 1.00 | 1.39 | 0.81× |
| **leaf discs, spacing 0.25** | **1.11** | 1.02 | **1.06** | 1.11 | 1.47 | **1.08** | 0.95× |
| leaf discs, spacing 1 | 1.12 | 1.02 | 1.06 | 1.11 | 1.47 | 1.08 | 0.96× |
| leaf discs + cap sampling | 1.42 | 1.19 | 1.08 | 1.08 | 1.00 | 1.18 | 0.78× |

Largest gains, all struts → leaf discs, mean of 3 seeds:

| Graph | Crossings | Stress | kNN quality | Seconds |
|---|---|---|---|---|
| bench_megaStars | 18,704 → **12** | 0.323 → 0.281 | 0.32 → 0.48 | 16.8 → 0.4 |
| bench_starOfStars | 21,206 → 473 | 0.195 → 0.177 | 0.28 → 0.46 | 1.3 → 0.2 |
| wordnet_nouns | 246,692 → 38,518 | 0.180 → 0.188 | 0.21 → 0.51 | 5.9 → 3.9 |
| ba_tree_1000 | 184 → 26 | 0.250 → 0.238 | 0.44 → 0.59 | 0.2 → 0.2 |
| tree_06_04 | 505 → 78 | 0.177 → 0.171 | 0.23 → 0.44 | 0.1 → 0.1 |
| chess_openings | 516 → 96 | 0.162 → 0.165 | 0.55 → 0.62 | 0.4 → 0.4 |
| bench_EVA | 7,548 → 1,831 | 0.148 → 0.166 | 0.28 → 0.45 | 0.8 → 0.3 |
| ss_Erdos02 | 1.12 M → 0.35 M | 0.177 → 0.201 | 0.01 → 0.25 | 2.2 → 2.1 |

- **Better almost everywhere there are leaves.** 18 anvaka graphs and 12 study graphs come out identical: they have no leaves on any level. Among the rest, crossings fall on nearly every graph, often 4–8×, and kNN quality rises on most.
- **The losses are small:**
  - sierpinski_3282: 28 → 89 crossings. Its coarse levels have leaves.
  - countries: 50 → 57 crossings.
  - add32: 12.4k → 14.0k crossings.
  - 3elt: crossings +3%, but stress improves.
  - Stress is a little worse on EVA and Erdos02.
- **Spacing 0.25 beats 1** on the anvaka corpus (crossings regret 1.04 against 1.11) and ties on the study corpus, so it is the default for `leaf_spacing`.
- **Cap sampling is unnecessary with discs.** Discs remove the struts that cap sampling was thinning, and adding the cap on top costs quality. It still raises community separation on the LFR graphs, as it does without discs.
- **Time:**
  - Leaf discs are much faster on hub-heavy graphs: megaStars 16.8 s → 0.4 s.
  - At the time of these runs, finding the leaves cost 15–20% on the big meshes without leaves (fe_ocean 23 → 28 s), so the time column includes that.
  - The code has since been vectorised. fe_ocean now takes 10.8 s against 10.3 s (fastest of 2, on a quieter machine).
- **What the pictures show:**
  - On stars of stars the discs are exactly the intended drawing, where all struts shrink each star to a dot.
  - In crowded cores (EVA, the 6-ary tree) the half-distance cap keeps discs small. Crossings fall, but stars no longer read as balls of leaves. A larger `leaf_spacing` does not help there: the cap, not ρ, sets the size.

## Open questions

- **Twins between hubs.** bench_npmMix4 still takes 30 s with leaf discs: 63% of its 15.2 M struts touch leaves, but the rest come from 555 degree-2 vertices hanging between two hubs. Those are "twins" (the same two neighbours). A fan between the two hubs, like a disc round one, would treat them the same way.
- **Room in crowded cores.** The half-distance cap is safe but conservative. The disc extras could instead be calibrated against the drawn edge length, so the smoothing itself makes room.
- **With long-range struts.** The general study found cap sampling plus long-range struts best on the anvaka corpus ([`docs/longrange/`](../longrange/README.md)). Leaf discs and long-range struts have not been run together on the corpus. On ten leafy graphs at seed 0, long-range struts added little.
- **Made the default (Nov 28, 2026).** Leaf discs win clearly on both corpora and leave graphs with no leaves on any level alone, the bar that changed earlier defaults. Coarse levels can have leaves where the graph has none, so grids and a few meshes change slightly.

## Reproducing

```bash
uv run python samples/download_anvaka.py
uv run python analysis/leafdiscs.py run --corpus anvaka -j 12   # anvaka.csv, about 20 minutes
uv run python analysis/leafdiscs.py run --corpus study -j 12    # study.csv
uv run python analysis/leafdiscs.py analyse
uv run python analysis/leafdiscs.py pictures                    # discs.png
```

To draw without leaf discs, turn them off in a config file:

```toml
[layout]
leaf_discs = false
```

```bash
uv run graph-draw samples/graphs/anvaka/bench_starOfStars.graphml -c no_discs.toml -o stars.svg
```
