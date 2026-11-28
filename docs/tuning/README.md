# Parameter tuning on the real-world graphs

A Chapter 5-style parameter study, run on the six real-world graphs from §4.4 (fetched with `samples/download_real_world.py`). It answers whether `graph-draw` can match the edge-crossing results of thesis Table 4.2, and with which settings.

*Note (Nov 2026): the defaults have since changed to the centroid-free setting. "Default settings" here means the thesis defaults (strut 2, centroid 2, ω 1, Walshaw coarsening), now available as the `thesis` preset; the scripts below use it, so results reproduce.*

## Method

Each graph was swept with `graph-draw-tune` in the two scenarios §3.9 recommends, scored by the exact edge-crossing count (`crossings`). Every run used 20 smoothing iterations per level, as in Chapter 5.

| Scenario | Swept | Fixed | Settings |
|---|---|---|---|
| 1 | `strut_factor` 1–32 × `centroid_factor` 1–32 (Table 5.1) | ω = 1 | 36 |
| 2 | `strut_factor` 1–32 × `interlevel_scale` 1.0–2.0 in steps of 0.1 | centroid factor 1 | 66 |

The small graphs (crack, add32) used 5 seeds per setting, and the large ones 3. add32's optimum was at the edge of the scenario 2 grid, so it got an extended sweep: strut 16–256 × ω 1.6–3.0.

## Results

| Graph | Default settings | Best found | Best setting | Crossings / \|E\| | Table 4.2 | Thesis / \|E\| |
|---|---:|---:|---|---:|---:|---:|
| crack | 101,607 | **6** ± 3 | strut 4, ω 1.4 | 0.00 | 0 | 0.00 |
| finan512 | 36,528,322 | **4,219,900** ± 22k | strut 4, ω 1.8 | 16.2 | 5,197,854 | 19.9 |
| fe_ocean | 67,767,496 | **2,491,739** ± 9k | strut 32, ω 2.0 | 6.1 | 3,557,520 | 8.7 |
| add32 | 94,521 | **9,786** ± 1k | strut 256, ω 2.8 | 1.0 | 54,794 | 5.8 |
| bcsstk31 | 306,869,414 | **42,474,334** ± 0.6M | strut 32, ω 1.9 | 74.1 | 51,282,650 | 89.5 |
| bcsstk33 | 127,481,771 | **108,515,593** ± 1.1M | strut 2, ω 1.9 | 372 | 116,058,775 | 398 |

"Default settings" means strut 2, centroid 2, ω 1. "Best found" is the mean over seeds ± standard deviation, all with centroid factor 1 (scenario 2). Every graph matches or beats its Table 4.2 count. The best settings are saved as ready-to-use configs in [`samples/configs/tuned/`](../../samples/configs/tuned/):

```bash
uv run graph-draw samples/graphs/real_world/finan512.graphml -c samples/configs/tuned/finan512.toml
```

## Observations

- **Scenario 2 wins on every graph,** by 2× (bcsstk31) to 200× (crack) over the best of scenario 1. Scenario 1's best is always at centroid factor 32, the top of the Table 5.1 range. Strong centroid repulsion helps, but not as much as spreading the coarse levels with ω.
- **ω does most of the work.** On every graph, crossings fall steeply as ω rises from 1.0 to about 1.4, then level off above 1.6. crack shows a sharp transition: thousands to hundreds of thousands of crossings at ω ≤ 1.2, and about 10 at every strut factor once ω ≥ 1.4. Walshaw's fixed natural-length ratio, √(7/4) ≈ 1.32, sits right at that transition (§3.9).
- **The strut factor matters little once ω ≥ 1.5.** Along a row of the heatmap the counts differ by a few percent. This matches §5's remark that the interlevel factor gives "more consistent results over a larger range of values" than the strut factor.
- **Three optima are at the edge of the grid.** add32's best was ω 2.0 at strut 32 (both edges); the extended sweep moved it to a plateau around ω 2.6–3.0 at 9.8–10k crossings. fe_ocean (strut 32, ω 2.0) and bcsstk31 (strut 32) are also at edges and would probably improve further with wider ranges.
- **bcsstk33 hardly responds to tuning.** It ranges only from 109 M to 139 M across both grids. With 33 edges per vertex, most crossings are unavoidable in any straight-line drawing.

## The iteration count matters as much as these parameters

All of the above used 20 iterations per level. The Gauss-Seidel smoothing is far from converged at that point: a 30×30 grid needs about 2,000 iterations to reach the model's equilibrium. Iteration count changes results a lot. On crack, 200 iterations at the default settings reduce crossings from 102,041 to 8, and at the tuned setting 100 iterations reach 0 on one of three seeds. [`docs/iterations/`](../iterations/README.md) studies this. In short: more iterations help mesh-like graphs, especially on coarse levels, and can stand in for a larger ω. Trees and small-world graphs do best with very few.

## Caveats

- **Few seeds:** 3–5 per setting, so differences between neighbouring settings are often within one standard deviation. The broad patterns (ω vs strut, scenario 2 vs 1) are far larger than that noise.
- **Crossing definition:** crossings are counted as pairs of edges crossing, while the thesis used CGAL's distinct crossing points. For these floating-point layouts the two agree to within a handful.
- **Unknown thesis settings:** the thesis doesn't give the settings behind its Chapter 4 drawings, so Table 4.2 is a reference point, not a like-for-like comparison.
- **Code changes during the sweeps:** two layout fixes (scale-relative coincidence test; separating coincident vertices after interpolation) landed while the sweeps ran. Spot checks give identical results before and after, since they only change behaviour when vertices coincide.

## Files

For each graph and scenario (`<graph>_scenario1`, `<graph>_scenario2`, plus `add32_scenario2_extended`):
- `.csv`: every run (parameters, seed, crossings, timings)
- `.svg`: heatmap of mean crossings
- `.toml`: the best setting, as written by `graph-draw-tune --best`

Heatmaps: crack [1](crack_scenario1.svg) [2](crack_scenario2.svg) · add32 [1](add32_scenario1.svg) [2](add32_scenario2.svg) [ext](add32_scenario2_extended.svg) · finan512 [1](finan512_scenario1.svg) [2](finan512_scenario2.svg) · fe_ocean [1](fe_ocean_scenario1.svg) [2](fe_ocean_scenario2.svg) · bcsstk31 [1](bcsstk31_scenario1.svg) [2](bcsstk31_scenario2.svg) · bcsstk33 [1](bcsstk33_scenario1.svg) [2](bcsstk33_scenario2.svg)

## Reproducing

```bash
uv run python samples/download_real_world.py
G=samples/graphs/real_world/crack.graphml
uv run graph-draw-tune $G --preset thesis --seeds 5 -p strut_factor=1,2,4,8,16,32 -p centroid_factor=1,2,4,8,16,32 \
    --csv crack_scenario1.csv --best crack_scenario1.toml --heatmap crack_scenario1.svg
uv run graph-draw-tune $G --preset thesis --seeds 5 -p strut_factor=1,2,4,8,16,32 -p interlevel_scale=1.0:2.0:0.1 \
    -p centroid_factor=1 --csv crack_scenario2.csv --best crack_scenario2.toml --heatmap crack_scenario2.svg
```

For the large graphs, use `--seeds 3 -j 12`: each layout peaks at about 0.8 GB. On a 24-core machine each large graph takes about 25 minutes for both scenarios.
