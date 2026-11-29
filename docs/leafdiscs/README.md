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

## Twin fans: twins between hubs (Nov 28, 2026)

bench_npmMix4 is still slow with leaf discs. Leaves touch 63% of its 15.2 M struts, but many of the rest come from degree-2 vertices hanging between the same two hubs: "twins", with identical neighbourhoods. `twin_fans = true` (with leaf discs) treats them like leaves:

1. **Group the twins.** Degree-2 vertices whose two neighbours both have degree ≥ 3 are grouped by that neighbour pair. The degree bound means no twin is next to another twin.
2. **Smooth one per group.** The lowest-numbered twin stays in the core, which keeps the two hubs connected. Its struts are lengthened by half the column's length, k × s / 2 for k other twins at spacing s (`leaf_spacing`), as a disc's are by its radius. The others skip smoothing.
3. **Place the rest in a column.** The other twins go through the kept twin, across the line between the two hubs, alternating sides. Every path hub–twin–hub then lies on its own side of the bisector, so the group's edges cannot cross each other. The column is shortened where it would come within half the distance from the kept twin to the nearest other core vertex. In 3D the column runs along a random direction perpendicular to the hubs' axis.

Twins are rare outside a few graphs. They touch 40% of npmMix4's struts after leaf discs, 27% of Harvard500's and 15% of gams30a's, and under 10% everywhere else. On a triangle with 297 twins between its corners, twin fans take the drawing from 11,518 crossings to 0.

On the corpora, the current defaults with and without twin fans, 3 seeds:

| Corpus | Setting | Crossings | Stress | RNG | kNN | Community | Balanced | Time |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| anvaka | leaf discs (default) | 1.01 | 1.00 | 1.01 | 1.01 | 1.00 | 1.01 | 1.00× |
| anvaka | + twin fans | 1.01 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98× |
| study | leaf discs (default) | 1.05 | 1.00 | 1.00 | 1.00 | 1.00 | 1.01 | 1.00× |
| study | + twin fans | 1.02 | 1.00 | 1.00 | 1.00 | 1.00 | 1.01 | 1.01× |

- **Gains:**
  - gams30a: 3,968 → 2,481 crossings.
  - Sierpinski 3282: 89 → 59, recovering half of the leaf-disc regression. sierpinski_06 goes from 19 to 6.
  - cis_n4c6_b15 −13%, CSphd −9%, 1138_bus and starOfStars −5%.
  - npmMix4: stress 0.302 → 0.283, crossings −2%, and 47 s → 32 s (timed during the study, on a loaded machine).
- **Losses:**
  - barth5 +12%.
  - EVA and countries +7–8%.
  - grid50_edges_removed_30: 7 → 14 crossings.
  - add32 +3–4%.
- **npmMix4 stays slow.** About 3.4 M struts remain among the big hub's other neighbours, which have mixed degrees. Twins can't remove them; something like thinning struts only round vertices of very high degree would be needed.

The overall change is within a percent or two either way, so twin fans stay an option, off by default (`twin_fans = true` to use them).

## Thinning struts round hubs (Nov 28, 2026)

Twin fans left npmMix4 slow. About 3.4 M struts remain among the 5,334 neighbours of its biggest hub, and those neighbours are neither leaves nor twins. `hub_degree = D` (with all struts) thins struts only round vertices of degree above D:
- **Ordinary pairs keep their struts:** a pair at distance 2 through an ordinary vertex is strutted as before.
- **Hubs get a sample:** a hub's neighbours are put in a random cycle, and each is strutted to the next `hub_struts` (c, default 4) of them. That is about c × degree struts instead of degree²/2.
- **The all-pairs list is never built.** Struts are computed through ordinary vertices only, and the samples are added on top.

The current defaults against thresholds 128 and 256, 3 seeds:

| Corpus | Setting | Crossings | Stress | RNG | kNN | Balanced | Time |
|---|---|---:|---:|---:|---:|---:|---:|
| anvaka | leaf discs (default) | **1.00** | 1.00 | 1.00 | 1.00 | **1.00** | 1.00× |
| anvaka | hub_degree 128 | 1.09 | 1.01 | 1.03 | 1.03 | 1.04 | 0.94× |
| anvaka | hub_degree 256 | 1.07 | 1.00 | 1.02 | 1.02 | 1.03 | 0.95× |
| study | all three | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.96–1.03× |

- **Fast where it matters:** npmMix4 drops from 32 s to 2 s (timed during the study), with better stress (0.302 → 0.276 at 128). Erdos02 is the one quality win, with crossings down 17% and runs 40% faster.
- **Costly elsewhere:**
  - npmMix4 crossings rise 65%: with fewer struts among them, the hub's neighbours crowd together.
  - fs_541_1: 19k → 102–110k crossings.
  - megaStars: 12 → 244–328. Its coarse levels have high-degree hubs even though leaf discs empty its finest one.
  - java: +12%.
- **Mostly untouched:** 15 anvaka graphs change at threshold 128 and 7 at 256. On the study corpus only bcsstk31/33 and the Noack graphs change at 128, by under 1%, and nothing changes at 256. On dense meshes a low threshold (64) is slower, because many vertices count as hubs.
- **More struts per neighbour do not help.** c = 16 on npmMix4 was no better than c = 4 and slower.

Hub thinning is a speed option, off by default. Use `hub_degree = 256` when a graph has hubs of thousands of non-leaf neighbours and layout time matters more than crossings.

## With long-range struts (Nov 28, 2026)

The general study found cap sampling with long-range struts best on the anvaka corpus ([`docs/longrange/`](../longrange/README.md)). That run predates leaf discs. Here are the current defaults with the same long-range settings, and that study's best setting without discs, 3 seeds. Regret is against the best of these six per graph, so it is not comparable with the tables above.

| Setting | anvaka crossings | anvaka balanced | study crossings | study community | study balanced | Time |
|---|---:|---:|---:|---:|---:|---:|
| leaf discs (default) | 1.30 | 1.22 | 1.37 | 2.11 | 1.22 | 1.00× |
| + lr4 (16 samples, weight 4) | 1.12 | **1.11** | 1.32 | 1.90 | 1.20 | 1.53–1.62× |
| + s64 w16 | **1.11** | 1.12 | **1.28** | 1.42 | 1.20 | 1.65–1.76× |
| + s256 w64 | 1.21 | 1.15 | 1.31 | **1.02** | 1.23 | 2.01–2.25× |
| + cap + s64 w16 | 1.22 | 1.15 | 1.32 | 1.07 | **1.19** | 1.36–1.56× |
| cap + s64 w16, no discs (old best) | 1.45 | 1.46 | 1.55 | 1.07 | 1.35 | 1.49–1.91× |

- **Leaf discs and long-range struts combine.** Every combination beats the old best by a wide margin. lr4 on top of discs is the best balanced setting on the anvaka corpus (1.11 against 1.22 for discs alone).
- **Where lr4 helps:**
  - On anvaka, crossings fall by more than 5% on 38 graphs: lshp1882 96 → 0, olm1000 183 → 49, 1138_bus −30%, CSphd −41%.
  - On the study corpus, on 13: Sierpinski 3282 89 → 26 (undoing the leaf-disc regression), spider 11.0k → 5.6k, add32 −25%, LFR −18%.
- **Where it hurts:**
  - The same meshes as before: fe_ocean +21% crossings and 1.5× slower, crack 10 → 12, grid50_edges_removed_30 7 → 28, barth5 +12%, the 20³ cube +13%.
  - Now also the trees that leaf discs had fixed: chess openings 96 → 206, random_tree 5 → 19, ba_tree 26 → 36. The repulsion pulls branches out of the rings that discs had placed.
  - In all, 12 anvaka graphs and 6 study graphs get worse by more than 5%.
- **Communities still need the strong setting.** Only s256 w64, or cap + s64 w16, separates them (community regret 1.02–1.07 against 2.11), at the cost of mesh stress.

Long-range struts stay an option. They help most graphs, but lose on meshes and trees, which is the bar that kept them off by default in 4.5. The recipes are:
- **Hub-heavy and irregular graphs:** add `long_range_samples = 16` and `long_range_weight = 4` to the defaults.
- **Communities:** add `strut_sampling = "cap"` with 256 samples at weight 64.

## Open questions

- **Twins between hubs:** tried as twin fans (below). They are crossing-free on clean twin structure but neutral across the corpora, so they stay an option.
- **Room in crowded cores.** The half-distance cap is safe but conservative. The disc extras could instead be calibrated against the drawn edge length, so the smoothing itself makes room.
- **With long-range struts:** run (above). They combine well but still lose on meshes and trees, so they stay an option.
- **A mesh-safe repulsion.** Long-range struts help most graphs but hurt meshes and well-drawn trees. A rule for when to turn them on (2.2-style regime detection) would capture most of the gain.
- **Made the default (Nov 28, 2026).** Leaf discs win clearly on both corpora and leave graphs with no leaves on any level alone, the bar that changed earlier defaults. Coarse levels can have leaves where the graph has none, so grids and a few meshes change slightly.

## Reproducing

```bash
uv run python samples/download_anvaka.py
uv run python analysis/leafdiscs.py run --corpus anvaka -j 12   # anvaka.csv, about 20 minutes
uv run python analysis/leafdiscs.py run --corpus study -j 12    # study.csv
uv run python analysis/leafdiscs.py run --corpus anvaka --study twins -j 12   # twins_anvaka.csv
uv run python analysis/leafdiscs.py run --corpus study --study twins -j 12    # twins_study.csv
uv run python analysis/leafdiscs.py run --corpus anvaka --study hubs -j 12    # hubs_anvaka.csv
uv run python analysis/leafdiscs.py run --corpus study --study hubs -j 12     # hubs_study.csv
uv run python analysis/leafdiscs.py run --corpus anvaka --study longrange -j 12   # longrange_anvaka.csv, about 40 minutes
uv run python analysis/leafdiscs.py run --corpus study --study longrange -j 12    # longrange_study.csv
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
