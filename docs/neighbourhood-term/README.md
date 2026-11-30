# A neighbourhood term (4.8)

On the tsNET benchmark ([`docs/tsnet/`](../tsnet/README.md)), graph-draw keeps 2-hop neighbourhoods together (ν) less well than tsNET on clustered graphs: CA-GrQc 0.15 against tsNET*'s 0.48, cage8 0.23 against 0.44, block_2000 0.24 against 0.37. 4.7 showed that neither extra dimensions nor a different hierarchy changes this, because the finest level's struts spread a dense group as evenly as a mesh. This study changes the finest level's objective instead (research program 4.8, Nov 30, 2026).

**Result: no.** Neither candidate raises ν overall, and both lose elsewhere.
- **The term trades meshes for clusters.** Every setting raises ν on the clustered graphs (CA-GrQc 0.151 → up to 0.183, block_2000 0.236 → up to 0.295, cage8 0.234 → up to 0.258) and lowers it on meshes by as much or more (grid17 0.890 → 0.83–0.87, bcsstk09 0.938 → 0.89–0.92, mesh3e1 0.987 → 0.94–0.98). The mean ν is 0.614–0.623 against 0.623 without it, crossings rise 2–10%, and stress rises 0.003–0.015. The gains close a tenth of the gap to tsNET on CA-GrQc.
- **The share of neighbourhoods is the wrong signal.** The term was meant to pull dense groups in and leave meshes alone, weighted by the Jaccard index of closed neighbourhoods. On these graphs it does the reverse: the median 2-hop pair's index is 0.25 on grid17 but 0.05 on block_2000 and 0.06 on CA-GrQc. Clustered graphs here are sparse groups with many outside ties, not cliques, so the term pulls hardest on meshes.
- **tsNET's own objective, started from graph-draw's layout** (the hybrid), ends where tsNET does. Its mean ν is 0.627 (the port of tsNET gets 0.628 from random starts), and it reaches 0.37 on CA-GrQc and 0.40 on cage8. But it loses on meshes as tsNET does, its stress is 0.275 against 0.105, and its crossings are 1.9× graph-draw's (13 graphs worse, 4 better, p = 0.05). It takes a median 14 s and up to 74 min per run, against under a second, and it diverged once on EVA. graph-draw's start doesn't speed it up or improve it: the objective, not the start, decides the result.

**Why:** ν rewards an objective that packs near vertices and lets far ones drift. On meshes that spoils the even spacing that gives graph-draw its ν of 0.9 and its low crossings. graph-draw and tsNET sit at two ends of that trade, and a weighted sum of the two objectives lands between them on each graph, not above both. A term that helped only clustered graphs would need a signal that tells them apart from meshes, and neighbourhood overlap is not one on this benchmark.

## Variants

`neighbourhood_mode` is a new layout option (default `"off"`, so existing layouts are unchanged). It adds a zero-length elastic between every two non-adjacent vertices with a common neighbour, of weight `neighbourhood_weight` × J^`neighbourhood_power`, J being the Jaccard index of their closed neighbourhoods ([`neighbourhood.py`](../../src/graph_draw/algorithm/neighbourhood.py)). It enters each Gauss-Seidel iteration like the long-range struts, on the finest `neighbourhood_levels` levels (default 1).

| Variant | Term |
|---|---|
| `lr16/off` | graph-draw with long-range struts (16 samples, weight 4), as in the tsNET study |
| `lr16/shared:w:p` | Constant elastics of weight w × J^p |
| `lr16/kernel:w:p` | The same, divided by 1 + (e / L)², e the pair's drawn distance and L the neighbour-of-neighbour strut length: a Student-t kernel, as in t-SNE, that lets go of pairs drawn far apart |
| `lr16/tsnet` | graph-draw's layout, scaled to the PivotMDS start's spread, then tsNET*'s objective and schedule (the port in [`analysis/tsnet.py`](../../analysis/tsnet.py), with tsNET*'s calibrated perplexity per graph) |

The kernel's length had to be the strut length: at the edge length, the kernel lets go of nearly every pair, because the struts hold 2-hop pairs about 32 edge lengths apart. Power 0 weights every pair alike, power 1 by its share. The term variants ran with 5 seeds, the hybrid with 2.

## Results

| Variant | Stress | ν | Crossings × off | ν better/worse (p) | Crossings better/worse (p) | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| lr16/off | **0.105** | 0.623 | 1.00 | — | — | 0.7 |
| kernel:0.3:0 | 0.108 | 0.623 | 1.02 | 8/12 (0.5) | 5/12 (0.14) | 0.8 |
| kernel:1:0 | 0.120 | 0.614 | 1.10 | 8/12 (0.5) | 5/12 (0.14) | 0.8 |
| kernel:4:1 | 0.111 | 0.620 | 1.04 | 8/12 (0.5) | 8/9 (1) | 0.8 |
| kernel:8:1 | 0.117 | 0.614 | 1.09 | 8/12 (0.5) | 6/11 (0.33) | 0.7 |
| shared:4:1 | 0.113 | 0.615 | 1.10 | 9/11 (0.82) | 5/12 (0.14) | 0.7 |
| tsnet (hybrid) | 0.275 | **0.627** | 1.91 | 10/10 (1) | 4/13 (0.049) | 919 |
| tsNET*† | 0.098 | 0.673 | — | — | — | — |

† the article's values. Means over the 20 graphs (for the hybrid on EVA, one seed: the other diverged). Per graph, see [`tables.md`](tables.md).

| ν | lr16/off | Best term | Hybrid | tsNET*† |
|---|---:|---:|---:|---:|
| CA-GrQc | 0.151 | 0.183 | 0.366 | 0.483 |
| block_2000 | 0.236 | 0.295 | 0.339 | 0.372 |
| cage8 | 0.234 | 0.258 | 0.395 | 0.437 |
| grid17 | **0.890** | 0.870 | 0.785 | 0.785 |
| bcsstk09 | **0.938** | 0.924 | 0.834 | 0.867 |
| EVA | 0.754 | 0.752 | 0.416 | **0.802** |

## What it means

4.7 and 4.8 together say that graph-draw's lower ν on clustered graphs comes from what it optimises, and that what it optimises is also why it wins on meshes and crossings. No variant tried here shifts the trade in graph-draw's favour on balance. The neighbourhood option stays in the code, off by default, for anyone who wants clustered graphs packed tighter at a small cost in crossings: `kernel:0.3:0` is the mildest (ν unchanged on average, crossings +2%).

## Reproducing

```bash
uv run python samples/download_tsnet.py
uv run python analysis/neighbourhood_term.py run                     # 600 runs, a few minutes
uv run python analysis/neighbourhood_term.py run --variants lr16/tsnet --seeds 2 -j 8 --out hybrid.csv   # about 75 min on 8 workers
uv run python analysis/neighbourhood_term.py analyse > docs/neighbourhood-term/tables.md
```
