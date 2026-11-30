# Extra dimensions, then collapse (4.7.3)

Does laying a graph out in more than three dimensions and then bringing it down to 2D give better 2D layouts? Degrees of freedom in extra dimensions might let parts of the graph move past each other that are stuck in the plane. 2.10 found that a hard projection from 3D doesn't help: it lays parts that sat apart in depth on top of each other. This study tries up to 8 dimensions and a gradual collapse (research program 4.7.3, Nov 30, 2026).

**Result: no.** Extra dimensions, however they are collapsed, give 2D layouts no better than laying out in 2D from the start.
- **A hard projection hurts**, as in 2.10, and more dimensions don't change that. With long-range struts, projecting from 3–8 dimensions lowers ν on 15–17 of 20 graphs and raises crossings by 17–19% (geometric mean).
- **A gradual collapse only gets back to 2D.** Pressing the extra dimensions flat over every level (`squeezeall`) ties 2D on ν (0.625 against 0.623) and crossings (×0.98), at 1.0–1.2× the time. The faster the collapse, the worse the result, down to the hard projection.
- **The number of dimensions doesn't matter.** 3, 4 and 8 dimensions give the same results to within noise.
- **One exception: EVA**, a near-tree, where a gradual collapse cuts crossings by 12–31%, and every seed is better. 3elt gains 20% with long-range struts, but mostly because one bad 2D seed goes away.
- **It doesn't touch the gap to tsNET.** On the clustered graphs where tsNET leads (CA-GrQc, cage8, block_2000), ν moves by at most 0.02 in either direction, against a gap of 0.14–0.33.

The extra dimensions aren't idle. Laid out freely, the third principal component is about half the second (the residual column for `project`). But the multilevel scheme already gives parts of the graph room to move past each other, at the coarse levels, and the extra room adds nothing the plane lacks. tsNET's advantage on clustered graphs comes from its objective (a heavy-tailed kernel on graph distances), not from its dimensions.

## Variants

All on the tsNET benchmark (20 graphs, [`docs/tsnet/`](../tsnet/README.md)), with 5 seeds, at graph-draw's defaults and with long-range struts (16 samples, weight 4):
- **2d:** the baseline.
- **d*D*_project:** laid out in *D* = 3, 4, 6 or 8 dimensions, then projected onto the two principal axes.
- **d4_flatten1:** the coarse levels in 4D, the finest level in 2D after a projection (2.10's `flatten_levels`).
- **d*D*_squeeze*k*:** laid out in *D* = 3, 4 or 8 dimensions. Over the finest *k* levels (1, 3 or all), the spread of the minor principal components (beyond the second) is capped after every smoothing iteration, and the cap falls linearly to 0 at the last iteration. The struts keep working in every dimension while the room in the extra ones closes. A first version shrank the minor components by a constant factor per iteration instead. It didn't flatten the layout: the struts restored the spread within an iteration, leaving 12–35% of it at the end.

The squeeze runs from the study script, through the smoother's per-iteration observer, so `src/` is unchanged.

## Results

| Variant | Stress | ν | Crossings × 2D | ν better/worse than 2D (p) | Crossings better/worse (p) | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| default, 2d | 0.106 | 0.587 | 1.00 | — | — | 0.53 |
| default, d4_project | 0.114 | 0.588 | 1.05 | 13/7 (0.26) | 8/10 (0.81) | 0.60 |
| default, d4_squeezeall | 0.106 | 0.587 | 0.97 | 10/9 (1) | 11/6 (0.33) | 0.65 |
| default, d8_squeezeall | 0.106 | 0.589 | 0.95 | 11/8 (0.65) | 10/7 (0.63) | 0.99 |
| long-range, 2d | 0.105 | 0.623 | 1.00 | — | — | 0.97 |
| long-range, d3_project | 0.112 | 0.606 | 1.17 | 3/17 (0.003) | 4/14 (0.03) | 0.83 |
| long-range, d8_project | 0.120 | 0.605 | 1.19 | 4/16 (0.01) | 4/13 (0.05) | 1.01 |
| long-range, d4_flatten1 | 0.102 | 0.615 | 1.12 | 7/13 (0.26) | 2/15 (0.002) | 0.81 |
| long-range, d4_squeeze1 | 0.106 | 0.607 | 1.22 | 5/15 (0.04) | 2/16 (0.001) | 0.84 |
| long-range, d4_squeeze3 | 0.104 | 0.616 | 1.08 | 8/12 (0.5) | 6/11 (0.33) | 0.81 |
| long-range, d4_squeezeall | 0.105 | **0.625** | 0.98 | 12/8 (0.5) | 10/7 (0.63) | 0.83 |
| long-range, d8_squeezeall | 0.105 | 0.623 | 0.99 | 11/9 (0.82) | 9/8 (1) | 1.13 |

Every variant is in [`tables.md`](tables.md), with ν and crossings per graph.

At the defaults, a hard projection does slightly raise ν on some clustered graphs: block_2000 goes from 0.121 to 0.152 and CA-GrQc from 0.138 to 0.162 in 8 dimensions. Both stay below the long-range setting in 2D, and crossings rise.

## Reproducing

```bash
uv run python samples/download_tsnet.py
uv run python analysis/dimensions.py run                 # 3,000 runs, about 5 min
uv run python analysis/dimensions.py analyse > docs/dimensions/tables.md
```
