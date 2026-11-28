# Dr. Maurice Benson's ideas, 2019–2020

Four emails from Dr. Maurice Benson (professor emeritus, Lakehead University, and the thesis supervisor) describe extensions to the thesis algorithm. Each idea is now implemented as an option (defaults unchanged, so existing layouts are bit-identical) and tested along the axes the emails name. The experiments are in [`analysis/benson.py`](../../analysis/benson.py), and every run is in the CSVs here. Each result is a mean over 3 seeds.

*Note (Nov 2026): the defaults have since changed to the centroid-free setting. "Default settings" here means the thesis defaults (strut 2, centroid 2, ω 1, Walshaw coarsening), now available as the `thesis` preset; the scripts below use it, so results reproduce.*

| Email | Idea | Option | Verdict |
|---|---|---|---|
| 00, Mar 2019 | Drop most repulsion struts: cap each vertex at max(1, α·degree) | `strut_sampling = "cap"`, `strut_alpha` | **Keep for clustered graphs.** Community separation nearly doubles with 20% of the struts; meshes need α ≥ 2 |
| 00 | Stop Gauss-Seidel at a tolerance | `tolerance` | **Drop.** 15–40× slower and worse everywhere |
| 01, Feb 2019 | Shape-based quality metrics (Eades et al., JGAA 2017) | metrics `shape_gabriel`, `shape_rng`, `shape_emst`, `shape_knn` (+ `stress`) | **Keep.** They agree with the pictures where crossings didn't |
| 02, Jun 2019 | Round-robin strut builder up to a per-vertex threshold | `strut_sampling = "round_robin"` | **Keep for meshes.** Better than cap there, but doesn't separate communities |
| 02 | 3D layouts | `layout_graph(..., dimensions=3)` | **Keep.** Better shape quality and stress on most graphs, at no extra cost |
| 03, Apr 2020 | Weighted energy; local Kamada–Kawai as a special case | `elastic_weight`, `edge_strut_weight`, `strut_weight` | **Thesis weights win.** But the sweep found that centroid 0 with ω 1.5 beats everything on meshes |

## Test graphs

- **`maurice_lfr_1000`:** the LFR community benchmark he used. It's rebuilt exactly from his plot files (1,000 vertices, 7,692 edges, 28 communities, mixing 0.10). It's kept in the ignored `emails/derived/` folder, because it comes from the emails' attachments.
- **`lfr_1000`:** a comparable LFR graph of our own in `samples/` (9,008 edges, 34 communities, mixing 0.099), so results reproduce without the emails.
- **`3elt`:** his 2D-vs-3D showcase, added to `samples/download_real_world.py`.
- **Others:** crack, add32, the power-law graph, Sierpinski, a grid with 30% of its edges removed, and a binary tree.

Settings: **default** is strut 2, centroid 2, ω 1; **scenario 2** is strut 4, centroid 1, ω 1.5.

## Email 00: sparser repulsion struts (`sampling.csv`)

His sampler visits the neighbour-of-neighbour struts in random order. It drops one whenever both endpoints would still keep more than max(1, α·degree).

| Graph (scenario 2) | All struts | Cap α 1 keeps | Community separation, all → cap 1 | Crossings, all → cap 1 |
|---|---:|---:|---|---|
| maurice_lfr_1000 | 40,446 | 20% | 0.21 → **0.40** | 758k → **499k** |
| lfr_1000 | 38,654 | 25% | 0.26 → **0.40** | 868k → **667k** |
| powerlaw_1000 | 17,661 | 12% | – | 89k → 91k |
| add32 | 39,269 | 26% | – | 20.5k → **15.4k** |
| crack | 77,628 | 41% | – | 10 → 18 (α 2: 9) |
| 3elt | 26,847 | 53% | – | RNG quality 0.42 → 0.35 (α 2: 0.40) |

- **Clustered graphs: his core claim holds.** Most repulsion struts can go, and on clustered graphs dropping them is better: clusters, no longer held apart internally, pull together. The two-panel picture below shows the communities appearing.
- **Meshes** lose a little at α = 1. At α = 2 the sampler keeps 77–98% of struts and matches the full set.
- **Speed:** layout gets 10–30% faster at these sizes. Larger savings need hub-heavy graphs, where the number of struts grows with the square of degree.

![His LFR graph with all struts and with the cap sampler](sampling.png)

**Stopping tolerance.** Running each level until the mean movement falls below 10⁻³ or 10⁻⁴ strut lengths (maximum 1,000 iterations) made things worse everywhere:
- **Cost:** 15–40× more time.
- **Quality:** lower on every graph, e.g. Sierpinski RNG quality 0.50 → 0.40, and his LFR graph's community separation 0.40 → 0.34.
- **Convergence:** on the meshes, neither tolerance was reached within 1,000 iterations.

This agrees with the [iteration study](../iterations/README.md): with ω > 1, converging the fine levels undoes the useful spreading from the coarse levels.

## Email 01: shape-based quality (`quality.csv`)

Shape-based quality scores how well a drawing's geometry matches the graph:
1. Build a proximity graph on the drawn points, ignoring the edges.
2. Measure the mean Jaccard overlap between each vertex's graph neighbours and its proximity-graph neighbours.

The paper found human preference tracks the Gabriel and RNG versions more closely than crossings or stress. Both are checked against brute force in the tests.

| Layout | RNG quality | kNN quality | Stress |
|---|---|---|---|
| crack, default → tuned | 0.14 → **0.68** | 0.25 → **0.94** | 0.038 → **0.012** |
| fe_ocean, default → tuned | 0.001 → **0.22** | 0.001 → **0.16** | 0.23 → **0.16** |
| finan512, default → tuned | 0.003 → **0.074** | 0.008 → **0.145** | 0.116 → **0.065** |
| binary tree, Walshaw → pruned | 0.21 → **0.53** | 0.26 → **0.61** | 0.35 → **0.22** |
| random tree, Walshaw → pruned | 0.45 → **0.67** | 0.48 → **0.74** | 0.24 → **0.12** |

- **Tuned beats default on every real-world graph** by these measures. The only exception is add32's stress.
- **This corrects the [gallery](../gallery/README.md),** which had presented finan512's tuned layout as a cautionary case: the metrics rank it clearly better than the default hairball.
- **Pruned trees score much higher** even where crossing counts were close.
- **One exception, the 6-ary tree.** Pruning gives much better stress (0.16 vs 0.43) but near-zero RNG quality, because its tight leaf fans put siblings closer to each other than to their parent. As Dr. Benson warned, proximity-based measures can misjudge some structures, so stress is worth keeping alongside them.

## Email 02: round-robin struts and 3D (`threshold.csv`, `dims.csv`)

**Round-robin vs cap.** Vertices take turns adding one strut each, found by walking through their neighbours in random order, until they reach about α·degree. That avoids listing every candidate pair.

| Graph (scenario 2) | Cap α 0.5 / 1 | Round-robin α 0.5 / 1 |
|---|---|---|
| crack, crossings | 81 / 18 | **48** / 33 |
| Sierpinski, crossings | 328 / 224 | **223 / 132** |
| 3elt, RNG quality | 0.318 / 0.348 | **0.349 / 0.385** |
| maurice_lfr_1000, community separation | **0.43 / 0.40** | 0.23 / 0.21 |

- **Meshes:** round-robin is better at the same α.
- **Community graphs:** round-robin doesn't separate communities. The two samplers keep different struts. Cap drops struts only where both ends have many, which is inside dense clusters. Round-robin walks out through each vertex's neighbours, who are mostly in its own community, so within-cluster repulsion survives.
- **Speed:** both samplers are pure-Python loops here (0.1–1 s per level). Computing all struts is a single sparse matrix product (0.01–0.02 s). The enumeration saving would need compiled code and hub-heavy graphs to show.

![The two samplers on his LFR graph](samplers.png)

**2D vs 3D.** He predicted the model would cost the same in 3D, because it only ever uses vector lengths, and it does.

| Graph | RNG quality 2D → 3D | kNN quality 2D → 3D | Stress 2D → 3D |
|---|---|---|---|
| 3elt (default) | 0.19 → **0.53** | 0.34 → **0.88** | 0.084 → **0.055** |
| 3elt (scenario 2) | 0.42 → **0.55** | 0.64 → **0.80** | 0.093 → **0.076** |
| maurice_lfr_1000 (scenario 2) | 0.016 → 0.044 | 0.09 → 0.17 | 0.19 → **0.12**; communities 0.21 → **0.41** |
| Sierpinski (default) | 0.28 → **0.48** | 0.48 → **0.84** | about the same |
| crack (scenario 2) | same | same | same |

- **3D is better on most graphs.** His observation that 3elt is better in 3D holds, and it generalises.
- **Planar meshes gain nothing.** crack lies in 3D as a smooth curved sheet with the same neighbourhoods.
- **The flat pictures undersell 3D.** The 3D drawings below are fixed oblique views, which don't show folded shapes like 3elt well; an interactive view would.

![3elt in 2D and 3D](dims_3elt.png)

![His LFR graph in 2D and 3D](dims_lfr.png)

## Email 03: weighted energy and local Kamada–Kawai (`weights.csv`)

His notes write the model as

  Σ_edges α‖p_i − p_j‖² + β(‖p_i − e_ji‖² + ‖p_j − e_ij‖²) + Σ_struts γ(‖p_i − e_ji‖² + ‖p_j − e_ij‖²),

where the e are strut end points. With α = 0, β = 2, γ = ½, and strut lengths 1 and 2, this is exactly Kamada–Kawai stress over graph distance ≤ 2 with weight 1/d². In his words, the struts generalise a local Kamada–Kawai smoother inside a multiscale scheme. A test confirms these weights straighten a three-vertex path to unit edges.

The sweep: thesis weights (1, 1, 1) vs Kamada–Kawai weights (0, 2, ½), × centroid factor {0, 1, 2} × ω {1, 1.5} × iterations {20, 100}, on 8 graphs.

**The thesis weights win almost everywhere,** so the zero-length edge elastics that Kamada–Kawai drops are doing useful work:
- crack (centroid 0, ω 1.5, 100 iterations): 0 crossings vs 9,788.
- Sierpinski: 26–31 crossings vs 375–600.
- LFR graphs: community separation about halves under Kamada–Kawai weights (0.20 → 0.10).
- The only near-ties are on stress, for the power-law graph and the binary tree.

**The sweep's real finding is that, with ω > 1, the centroid repulsion is unnecessary.** Thesis weights with centroid factor 0 and ω 1.5 gave the best results seen on any mesh so far:

| Graph | Previous best | Centroid 0, ω 1.5 |
|---|---|---|
| crack | 0–10 crossings, stress 0.012 (ω 1.2, 160 iterations) | **0 crossings, stress 0.009** (100 iterations) |
| Sierpinski | 51 crossings | **26 crossings**, stress 0.032 |
| grid50_edges_removed_30 | RNG quality 0.61 | **0.83**, 39 crossings |

Without ω > 1, centroid 0 collapses (crack: 1.16 M crossings). So ω's coarse-level spreading does the centroid repulsion's job, without the constant push that empties the middle of the drawing (research program 2.4). The fisheye disappears:

![Sierpinski with thesis weights at centroid 1 and 0, and with local Kamada-Kawai weights](weights.png)

## What to take forward

1. **Centroid 0 with ω around 1.5** should be tested on the real-world graphs and the large ones; it may replace the tuned settings in `samples/configs/tuned/`.
2. **Cap sampling for clustered and dense graphs, round-robin for meshes.** A fast compiled sampler would make strut sparsification a real speed win on hub-heavy graphs.
3. **3D is nearly free and usually better.** Exposing it in the CLI needs a 3D output format, since SVG is flat.
4. **Judge drawings with shape quality and stress alongside crossings.** The pair caught both the finan512 misreading and the 6-ary tree exception.

## Reproducing

```bash
uv run python samples/generate.py                 # includes lfr_1000
uv run python samples/download_real_world.py      # includes 3elt
uv run python analysis/benson.py sampling         # email 00, about 40 min on 24 cores
uv run python analysis/benson.py quality          # email 01
uv run python analysis/benson.py threshold        # email 02
uv run python analysis/benson.py dims             # email 02
uv run python analysis/benson.py weights          # email 03
uv run python analysis/benson.py pictures
```

`maurice_lfr_1000` is used only if `emails/derived/maurice_lfr_1000.graphml` exists. Without it, the experiments skip it and the pictures use `lfr_1000`.
