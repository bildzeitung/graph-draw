# Gallery

Each image shows one graph three times, with seed 0. Crossing counts are exact.
- **Left:** the thesis defaults (strut 2, centroid 2, ω 1, Walshaw coarsening), now the `thesis` preset.
- **Middle:** the best setting found in the [tuning](../tuning/README.md), [iteration](../iterations/README.md) and [coarsening](../coarsening/README.md) studies, on top of the thesis preset. For starOfStars it is the current defaults without leaf discs instead.
- **Right:** the current defaults: strut factor 32, centroid 0, ω 1.5 raised on pruned levels, pruned coarsening, and leaf discs. They come from the [follow-up](../followup/README.md), [ω](../omega/README.md), [clustering](../clustering/README.md) and [leaf disc](../leafdiscs/README.md) studies, and need no tuning.

A star of stars from [anvaka's library comparison](../../samples/README.md) shows leaf discs at work. Two more images at the end show clusters, from the [clustering](../clustering/README.md) and [long-range](../longrange/README.md) studies. The last image shows labelled boxes with directed edges, drawn through the Graphviz engine, from the [flow study](../flow/README.md).

## crack: 103,580 → 0 crossings (current defaults: 8)

![crack with the thesis defaults, tuned settings and the current defaults](crack.png)

With ω 1.2, centroid 1, strut 4 and 160 iterations per level, crack draws as a clean planar mesh. That matches the 0 crossings in thesis Table 4.2. At the thesis defaults, the constant centroid push leaves a fisheye hole and folds the rim. The current defaults get close without tuning: 8 crossings in 0.9 s, against 4.9 s for the 160-iteration setting, with a denser rim.

## Sierpinski triangle: 3,366 → 51 crossings (current defaults: 102)

![Sierpinski triangle with the thesis defaults, ω 2.0 and the current defaults](sierpinski.png)

The thesis drawing is a lumpy ring. With ω 2.0 the fractal appears: nested triangles at every scale, with the large holes drawn as round cells. The current defaults (ω 1.5) also show the fractal, with rounder cells but a bent outline and 102 crossings. That is up from 72 before leaf discs became the default, one of their few regressions: the graph has no leaves, but its coarse levels do, and placing them on rings suits this mesh less well than smoothing them.

## 6-ary tree, 9,331 vertices: 141,819 → 29,963 crossings (current defaults: 1,358)

![6-ary tree with the thesis defaults, pruned coarsening and the current defaults](tree.png)

Walshaw coarsening needs 91 levels for this tree and crushes each branch into a blob on a long spoke. Pruned coarsening (`coarsening = "pruned"`) needs 5 levels and shows the six main branches and their sub-branches. The current defaults also raise ω on the pruned levels (`interlevel_mode = "excess"`), which spreads the branches apart: 7× fewer crossings again (4,369), and the hierarchy reads at every level. Leaf discs take another factor of 3 (1,358): the leaves skip smoothing and go on a ring round their parent, so each sub-branch draws as a ring of rings.

## finan512: 37.3 M → 4.2 M crossings (current defaults: 4.4 M)

![finan512 with the thesis defaults, tuned settings and the current defaults](finan512.png)

The tuned drawing shows finan512's ring of about 30 linked blocks, with each block squeezed into a sliver. An earlier version of this page called it a caution: fewer crossings but less to see. Shape-based quality and stress, added later ([`docs/benson/`](../benson/README.md)), disagree. The tuned layout beats the default on every measure: RNG quality 0.003 → 0.074, kNN quality 0.008 → 0.145, stress 0.116 → 0.065. The thesis drawing is a featureless hairball that scores near zero. The current defaults draw the same ring with each block opened out instead of squeezed, for 5% more crossings than the tuned setting.

## starOfStars: 95,202 → 367 crossings, 84 s → 0.1 s

![starOfStars with the thesis defaults, the current defaults without leaf discs, and the current defaults](stars.png)

A centre joined to 25 hubs, each with 39 to 299 leaves, from the ngraph.forcelayout benchmark set. Every hub's leaves get struts among themselves, about k²/2 of them, so the thesis defaults take 84 s and pile the stars on top of each other. The current settings without leaf discs pull each star into a dot at the end of a long spoke. With [leaf discs](../leafdiscs/README.md) the leaves skip smoothing: each hub becomes a disc, the discs push each other apart round the centre, and the leaves go on a ring round their hub. The drawing has 367 crossings and takes 0.1 s. The same change takes bench_megaStars from 18,704 crossings to 12.

## Clusters: Noack's clique graph

![Noack's graph at p = 0.4 under four settings](noack.png)

Vertices only, coloured by cluster, as in thesis Fig. 6.1: eight 50-vertex cliques, with each pair of vertices in different cliques joined with probability 0.4. The caption is the share of each vertex's 10 nearest neighbours in its own cluster (chance is 0.12). The thesis defaults already beat Fruchterman–Reingold, which blurs the clusters into a disc. The current defaults separate all eight. The 3D panel scores about the same, but its fixed projection overlaps clusters that sit apart in depth.

## Clusters: LFR communities

![An LFR graph at mixing 0.15 under four settings](lfr.png)

Sparse communities are harder: here 15% of edges run between communities, and chance separation is 0.03. Neither the thesis nor the current defaults beat Fruchterman–Reingold (0.36) on their own, because the model has no repulsion beyond two hops. Cap sampling with strong [long-range struts](../longrange/README.md) supplies it, and every community draws as its own clump, scoring 0.95 in 2D. Both stay opt-in, because they hurt large meshes:

```toml
[layout]
strut_sampling = "cap"
long_range_samples = 256
long_range_weight = 64
```

## Diagrams: a directed Rome graph through Graphviz

![A Rome graph as a DAG, drawn by dot, by graph-draw's directed setting with straight edges, and by the same layout with routed edges](directed.png)

Labelled boxes, with arcs oriented as a DAG, all drawn at one scale. Unlike the images above, this one shows a setting that is off by default, `DIRECTED` in [`analysis/flow.py`](../../analysis/flow.py): tilt 2, flow gap 16 and box repulsion. dot's drawing is the widest, with long edges routed round its layers. graph-draw's directed setting makes a more compact drawing that flows down, with 27 crossings against dot's 47. With straight edges, though, 28 of them run through a box: the flow packs each layer's boxes side by side. The Graphviz engine now routes edges by default, with neato's router and a 1 pt margin, as described in the [Graphviz study](../graphviz/README.md). Routing takes every edge off the boxes, and the node positions don't change. Bundled edges and a few wide detours add 9 crossings, to 36, still fewer than dot's. On Rome DAGs as a whole the routed directed setting draws a median 45 crossings, against dot's 46.

## Reproducing

```bash
uv run python samples/download_real_world.py crack finan512
uv run python samples/download_anvaka.py bench_starOfStars
uv run python analysis/gallery.py              # all eight, about two minutes
uv run python analysis/gallery.py crack tree   # or just some
```

The `directed` image needs Graphviz with the graphdraw plugin installed (see [graphviz/README.md](../../graphviz/README.md)), at `~/.local/opt/graphviz-16.1.2` by default.
