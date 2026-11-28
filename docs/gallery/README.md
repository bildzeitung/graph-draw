# Gallery

Each image shows one graph twice, with seed 0: the default settings on the left, and the best setting found in the [tuning](../tuning/README.md), [iteration](../iterations/README.md) and [coarsening](../coarsening/README.md) studies on the right. Crossing counts are exact.

*Note (Nov 2026): the defaults have since changed to the centroid-free setting. "Default settings" here means the thesis defaults (strut 2, centroid 2, ω 1, Walshaw coarsening), now available as the `thesis` preset; the scripts below use it, so results reproduce.*

## crack: 103,580 → 0 crossings

![crack with default settings and tuned settings](crack.png)

With ω 1.2, centroid 1, strut 4 and 160 iterations per level, crack draws as a clean planar mesh. That matches the 0 crossings in thesis Table 4.2. At the default settings, the constant centroid push leaves a fisheye hole and folds the rim.

## Sierpinski triangle: 3,366 → 51 crossings

![Sierpinski triangle with default settings and with ω 2.0](sierpinski.png)

The default drawing is a lumpy ring. With ω 2.0 the fractal appears: nested triangles at every scale, with the large holes drawn as round cells.

## 6-ary tree, 9,331 vertices: 141,819 → 29,963 crossings, 2.0 s → 0.2 s

![6-ary tree with Walshaw coarsening and with pruned coarsening](tree.png)

Walshaw coarsening needs 91 levels for this tree and crushes each branch into a blob on a long spoke. Pruned coarsening (`coarsening = "pruned"`) needs 5 levels and shows the six main branches and their sub-branches.

## finan512: 37.3 M → 4.2 M crossings

![finan512 with default settings and tuned settings](finan512.png)

The tuned drawing shows finan512's ring of about 30 linked blocks, with each block squeezed into a sliver. An earlier version of this page called it a caution: fewer crossings but less to see. Shape-based quality and stress, added later ([`docs/benson/`](../benson/README.md)), disagree. The tuned layout beats the default on every measure: RNG quality 0.003 → 0.074, kNN quality 0.008 → 0.145, stress 0.116 → 0.065. The default drawing is a featureless hairball that scores near zero.

## Reproducing

```bash
uv run python samples/download_real_world.py crack finan512
uv run python analysis/gallery.py              # all four, about a minute
uv run python analysis/gallery.py crack tree   # or just some
```
