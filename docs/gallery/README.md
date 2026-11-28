# Gallery

Each image shows one graph three times, with seed 0. Crossing counts are exact.
- **Left:** the thesis defaults (strut 2, centroid 2, ω 1, Walshaw coarsening), now the `thesis` preset.
- **Middle:** the best setting found in the [tuning](../tuning/README.md), [iteration](../iterations/README.md) and [coarsening](../coarsening/README.md) studies, on top of the thesis preset.
- **Right:** the current defaults: strut factor 32, centroid 0, ω 1.5 raised on pruned levels, pruned coarsening. They come from the [follow-up](../followup/README.md), [ω](../omega/README.md) and [clustering](../clustering/README.md) studies, and need no tuning.

Two more images at the end show clusters, from the [clustering study](../clustering/README.md).

## crack: 103,580 → 0 crossings (current defaults: 8)

![crack with the thesis defaults, tuned settings and the current defaults](crack.png)

With ω 1.2, centroid 1, strut 4 and 160 iterations per level, crack draws as a clean planar mesh. That matches the 0 crossings in thesis Table 4.2. At the thesis defaults, the constant centroid push leaves a fisheye hole and folds the rim. The current defaults get close without tuning: 8 crossings in 0.6 s, against 4.0 s for the 160-iteration setting, with a denser rim.

## Sierpinski triangle: 3,366 → 51 crossings (current defaults: 72)

![Sierpinski triangle with the thesis defaults, ω 2.0 and the current defaults](sierpinski.png)

The thesis drawing is a lumpy ring. With ω 2.0 the fractal appears: nested triangles at every scale, with the large holes drawn as round cells. The current defaults (ω 1.5) also show the fractal, with more even cells but a bent outline and 72 crossings.

## 6-ary tree, 9,331 vertices: 141,819 → 29,963 crossings (current defaults: 4,369)

![6-ary tree with the thesis defaults, pruned coarsening and the current defaults](tree.png)

Walshaw coarsening needs 91 levels for this tree and crushes each branch into a blob on a long spoke. Pruned coarsening (`coarsening = "pruned"`) needs 5 levels and shows the six main branches and their sub-branches. The current defaults also raise ω on the pruned levels (`interlevel_mode = "excess"`), which spreads the branches apart: 7× fewer crossings again, and the hierarchy reads at every level.

## finan512: 37.3 M → 4.2 M crossings (current defaults: 4.4 M)

![finan512 with the thesis defaults, tuned settings and the current defaults](finan512.png)

The tuned drawing shows finan512's ring of about 30 linked blocks, with each block squeezed into a sliver. An earlier version of this page called it a caution: fewer crossings but less to see. Shape-based quality and stress, added later ([`docs/benson/`](../benson/README.md)), disagree. The tuned layout beats the default on every measure: RNG quality 0.003 → 0.074, kNN quality 0.008 → 0.145, stress 0.116 → 0.065. The thesis drawing is a featureless hairball that scores near zero. The current defaults draw the same ring with each block opened out instead of squeezed, for 5% more crossings than the tuned setting.

## Clusters: Noack's clique graph

![Noack's graph at p = 0.4 under four settings](noack.png)

Vertices only, coloured by cluster, as in thesis Fig. 6.1: eight 50-vertex cliques, with each pair of vertices in different cliques joined with probability 0.4. The caption is the share of each vertex's 10 nearest neighbours in its own cluster (chance is 0.12). The thesis defaults already beat Fruchterman–Reingold, which blurs the clusters into a disc. The current defaults separate all eight. The 3D panel scores about the same, but its fixed projection overlaps clusters that sit apart in depth.

## Clusters: LFR communities

![An LFR graph at mixing 0.15 under four settings](lfr.png)

Sparse communities are harder: here 15% of edges run between communities, and chance separation is 0.03. Neither the thesis nor the current defaults beat Fruchterman–Reingold in 2D. With cap sampling (`strut_sampling = "cap"`) in 3D, the current defaults pull most communities into their own clumps, scoring 0.84 against 0.36. The cap sampler stays opt-in, because it hurts meshes.

## Reproducing

```bash
uv run python samples/download_real_world.py crack finan512
uv run python analysis/gallery.py              # all six, about a minute
uv run python analysis/gallery.py crack tree   # or just some
```
