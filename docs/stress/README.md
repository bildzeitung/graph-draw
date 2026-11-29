# Finest-level stress refinement

Research program item 4.3 (Nov 28, 2026), run as the follow-up to the small-graph test in [`docs/smallgraphs/`](../smallgraphs/README.md). That test found graph-draw's small drawings losing on stress, edge-length spread and vertex separation, with all three causes at the finest level. The question here is whether a stress pass after the finest level fixes them.

**Result:**
- **Diagram-sized graphs (≤ 110 vertices):** the pass turns graph-draw from the worst layout into one of the best. But SGD alone, from a random start, does just as well in a fraction of the time, so the credit belongs to SGD, not to graph-draw.
- **Graphs of 500–3,000 vertices:** the pass lowers stress but doubles the balanced regret, multiplying crossings on trees and leafy graphs by up to 200×.

It stays an option, off by default.

![Small graphs with the stress pass](small.png)

## The pass

`stress_epochs > 0` runs stochastic gradient descent on all-pairs stress after the finest level (Zheng, Pawar and Goodman, IEEE TVCG 2019; `src/graph_draw/algorithm/stress.py`):

- **Stress:** Σ w_ij (|p_i − p_j| − d_ij)², with d_ij the graph distance and w_ij = d_ij⁻².
- **Each epoch:** every pair once, in random order. Both ends move towards distance d_ij by a fraction μ = min(w_ij η, 1) of the error.
- **Step size:** η falls exponentially from `stress_eta_max` to 0.1. The default, 0, means Zheng et al.'s d_max², under which every pair is fully corrected at first, so the graph is laid out afresh. A smaller value keeps more of the multilevel layout.
- **Scale:** the drawing is scaled to best fit the graph distances first, and scaled back after, so its size doesn't change.
- **Size limit:** all-pairs distances need n² memory, so graphs above `stress_max_vertices` (3,000) are left alone.
- **Speed:** the loop is compiled with Numba when it is installed. The pure-Python version is the reference, and the two agree to rounding (`tests/test_stress.py`).

## Small graphs (285 graphs, 5 seeds)

The small-graph corpus and measures are those of `docs/smallgraphs/`. `sgd` is the control: 30 epochs of the same SGD from a random start, which is Zheng et al.'s method on its own.

The table gives regret against the best of the 13 layouts shown in `small_tables.md`, averaged over the six scores (crossings, stress, Q_rng, Q_knn, edge_cv, separation):

| Layout | Rome (225) | Trees (40) | Classic (20) | Median ms (Rome) |
|---|---:|---:|---:|---:|
| graphdraw (defaults) | 2.28 | 3.64 | 1.94 | 317 |
| graphdraw, 15 epochs | 1.35 | 1.37 | 1.32 | 134 |
| graphdraw, 30 epochs | 1.31 | 1.29 | **1.27** | 133 |
| graphdraw, 15 epochs, η_max 4 | 1.39 | 1.37 | 1.42 | 134 |
| graphdraw, 15 epochs, η_max 1 | 1.46 | 1.57 | 1.45 | 134 |
| graphdraw, long-range + 15 epochs, η_max 4 | 1.35 | 1.43 | 1.34 | 156 |
| **sgd** (random start, 30 epochs) | 1.31 | **1.26** | 1.29 | **3.4** |
| kk | **1.29** | **1.20** | 1.35 | 1,480 |
| fcose | 1.37 | 1.79 | 1.36 | 19 |
| neato | 1.40 | 1.49 | 1.34 | 14 |
| cose-bilkent | 1.48 | 1.27 | 1.41 | 44 |

**The pass closes the gap.** At 30 epochs graph-draw goes from last to second on the Rome graphs (1.31, behind only Kamada–Kawai at 1.29, and ahead of fcose at 1.37 and neato at 1.40), and from 3.64 to 1.29 on trees. Crossings improve too: on the Rome graphs it draws fewer crossings than fcose on 79% of graphs and than neato on 66%.

**But graph-draw's start adds nothing.** Paired over the 225 Rome graphs (Wilcoxon signed-rank on the means over seeds), graph-draw + 30 epochs against SGD alone:

| Score | graph-draw + SGD better | SGD alone better | p |
|---|---:|---:|---:|
| Crossings | 40% | 39% | 0.99 |
| Stress | 52% | 44% | 0.12 |
| Separation | 47% | 53% | 0.13 |

Results are the same in every size band, on trees and on classic graphs. With 15 epochs, graph-draw + SGD is significantly *worse* than SGD alone with 30: crossings p = 10⁻⁹, stress p = 10⁻²⁰. The gentler starts (η_max 4 or 1), which keep more of the multilevel layout, score worse still. So the multilevel layout is a start that SGD's large early steps overwrite, and SGD needs no help to find a good one. The drawing above shows the effect: on the tree, graph-draw + SGD keeps the arrangement of the multilevel start, yet scores the same as SGD from random.

**graph-draw keeps one advantage.** From about 50 vertices up, graph-draw with long-range struts and no stress pass draws the fewest crossings with the best Q_knn. At 90–110 vertices its crossings regret is 1.00, against 1.25 for SGD and 1.28 for neato, at the price of stress (1.51 against 1.01). The pass trades that advantage away: with long-range struts plus the pass, crossings regret rises to 1.42 on the Rome graphs.

## Larger graphs (500–3,000 vertices, 3 seeds)

These are the study and anvaka corpora's graphs of at most 3,000 vertices: 19 and 53 graphs (`analysis/stress.py`; `tables.md` has every graph). The scores are those of the other studies, so community separation replaces edge_cv and separation.

| Setting | Study: balanced | Study: time | anvaka: balanced | anvaka: time |
|---|---:|---:|---:|---:|
| defaults | **1.17** | 1.00× | **1.18** | 1.00× |
| 15 epochs | 2.01 | 4.4× | 1.91 | 2.8× |
| 15 epochs, η_max 4 | 1.98 | 4.6× | 1.95 | 2.8× |
| 15 epochs, η_max 1 | 2.14 | 4.4× | 1.97 | 2.7× |

**Stress falls on almost every graph**, often by half. **Crossings and shape quality fall apart on trees and leafy graphs:**

| Graph | Crossings, defaults | Crossings, 15 epochs |
|---|---:|---:|
| tree_06_04 | 78 | 15,640 |
| bench_paTree3k | 334 | 18,720 |
| ba_tree_1000 | 26 | 1,817 |
| wordnet_mammals | 42 | 1,744 |
| languages | 107 | 3,619 |

Q_rng regret goes from about 1.0 to 3–4. A few graphs gain crossings: spider_a 11,010 → 4,908, lshp1882 96 → 0, olm1000 183 → 76.

This matches what the literature reports: stress-optimal drawings of trees and hub-heavy graphs crowd their periphery. graph-draw's struts and leaf discs are what keep those graphs readable.

## What it means

1. **4.3 is answered.** As a refinement, a stress pass undoes what the multilevel layout is good at on graphs of hundreds of vertices and up, and on small graphs it replaces the layout rather than refining it. It stays an option (`stress_epochs`), off by default.
2. **Pillar 5 has a framing problem.** At diagram size the best layout tested is stress SGD on its own: about 3 ms for 50 vertices, and simple to port. graph-draw contributes nothing there. Its strengths, few crossings and good shape on trees, hubs and larger graphs, show from about 50 vertices up and are clear at thousands. That suggests:
   - **Small diagrams (Mermaid, Typst, TikZ):** a hybrid that hands graphs below a size threshold to SGD would serve these targets. The question is then whether graph-draw's part is worth integrating at all.
   - **Large networks (Cytoscape.js, Graphviz beside sfdp):** these are where graph-draw's own strengths apply.

   Which way to take pillar 5 is a decision for the author.
3. **The small-graph causes are still open.** Shrinking leaf rings, nothing beyond two hops, and uneven edge lengths all remain in the multilevel layout itself. Fixing them there might recover graph-draw's small-graph crossings without SGD overwriting them. That is a different experiment from 4.3.

## Reproducing

```bash
uv run python analysis/smallgraphs.py run --out runs_stress.csv \
    --algos graphdraw_sgd15,graphdraw_sgd30,graphdraw_sgd15_eta4,graphdraw_sgd15_eta1,graphdraw_lr16_sgd15_eta4,sgd
uv run python analysis/smallgraphs.py analyse --me graphdraw_sgd30 \
    --layouts graphdraw,graphdraw_lr16,graphdraw_sgd15,graphdraw_sgd30,graphdraw_sgd15_eta4,graphdraw_sgd15_eta1,graphdraw_lr16_sgd15_eta4,sgd,neato,sfdp,fcose,cose-bilkent,kk \
    > docs/stress/small_tables.md
uv run python analysis/smallgraphs.py pictures --folder stress --out small.png \
    --algos graphdraw,graphdraw_sgd30,sgd,neato,fcose,cose-bilkent --title "Small graphs with the stress pass (seed 0)"
uv run python analysis/stress.py run --corpus study
uv run python analysis/stress.py run --corpus anvaka
uv run python analysis/stress.py analyse > docs/stress/tables.md
```
