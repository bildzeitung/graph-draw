# The tsNET benchmark (4.7.1–4.7.2)

Dr. Maurice Benson suggested Kruiger, Rauber, Martins, Kerren, Kobourov and Telea, *Graph Layouts by t-SNE* (Computer Graphics Forum 36(3), 2017). It lays graphs out with tsNET, a t-SNE variant on shortest-path distances that aims to keep each vertex's neighbourhood rather than its distances, and tsNET*, the same started from PivotMDS. Its Tables 2 and 3 score nine layouts on 20 graphs (72–4,941 vertices: meshes, collaboration networks, trees, clusters). This study puts graph-draw on that benchmark (research program 4.7.1–4.7.2, Nov 30, 2026).

**Result:**
- **The article's metrics reproduce exactly.** On the article's own PivotMDS layouts, stress matches its Table 2 to three decimals on all 20 graphs, and neighbourhood preservation matches Table 3 to within 0.002.
- **Neighbourhoods: tsNET leads, graph-draw is next.** With long-range struts, graph-draw has mean ν 0.623, ahead of all seven of the article's other layouts (the best, SFDP, has 0.582) and of neato and sfdp run here. tsNET and tsNET* stay ahead (0.669 and 0.673): tsNET* is better on 15 of 20 graphs (p = 0.04).
- **The gap is on clustered graphs.** graph-draw keeps neighbourhoods better than tsNET on meshes (grid17 0.89 against 0.79, bcsstk09 0.94 against 0.87), but much worse on cage8 (0.23 against 0.44), block_2000 (0.24 against 0.37) and CA-GrQc (0.15 against 0.48). That is the target for neighbourhood-preserving coarsening (4.7.4).
- **Crossings: graph-draw draws the fewest.** With long-range struts it has the best mean rank (2.4 of 9), with fewer crossings than tsNET on 13 of 20 graphs (p = 0.01) and than neato on 17 (p = 0.0003). It is level with sfdp (12 better, 7 worse, p = 0.6). tsNET tears a few edges long to keep neighbourhoods, which costs crossings on large sparse graphs (us_powergrid: 116k against 2.9k).
- **Stress: graph-draw with the stress pass ties neato.** Its mean rank is 3.3 of 17, against 2.5 for neato (Graphviz 12, which beats the article's neato). It is best or tied on all 16 graphs the pass covers (up to 3,000 vertices).
- **Speed.** graph-draw takes about 1 s per graph. tsNET is O(n²) per iteration: 40 s median here, and over an hour on the largest graphs.

| Layout | Stress rank | ν rank | Crossings rank | Mean ν | Mean stress |
|---|---:|---:|---:|---:|---:|
| tsNET*† | 10.2 | **3.9** | — | **0.673** | 0.098 |
| tsNET† | 10.2 | 4.1 | — | 0.669 | 0.108 |
| **graph-draw + long-range struts** | 8.5 | 6.2 | **2.4** | 0.623 | 0.105 |
| tsNET (port) | 13.2 | 6.5 | 5.8 | 0.628 | 0.201 |
| graph-draw + stress pass | 3.3 | 7.0 | 5.2 | 0.606 | 0.075 |
| sfdp | 9.0 | 8.8 | 4.0 | 0.591 | 0.090 |
| graph-draw | 9.9 | 9.2 | 3.5 | 0.587 | 0.106 |
| neato | **2.5** | 9.2 | 6.3 | 0.568 | **0.066** |
| NEATO† | 3.9 | 10.5 | — | 0.554 | 0.072 |
| GRIP† | 6.0 | 11.4 | — | 0.541 | 0.082 |
| PivotMDS | 10.8 | 12.7 | 5.8 | 0.521 | 0.111 |
| graph-draw (thesis preset) | 10.5 | 14.4 | 6.2 | 0.490 | 0.113 |

† values quoted from the article. Ranks are means over the 20 graphs: stress and ν among all 17 columns, crossings among the 9 layouts run here. Full tables are in [`tables.md`](tables.md). IDMAP, LSP, SFDP† and LinLog† are in `tables.md` too. Mean ν: IDMAP 0.560, LSP 0.566, SFDP 0.582, LinLog 0.520.

## Corpus

[`samples/download_tsnet.py`](../../samples/download_tsnet.py) fetches the 20 graphs and the article's PivotMDS layouts from the authors' repository ([HanKruiger/tsNET](https://github.com/HanKruiger/tsNET), MIT licence). Every graph matches the article's Table 1 in vertices and edges, and all are connected.

## Metrics

- **Normalised stress** (Table 2): the mean over vertex pairs of ((s·|y_i − y_j| − d_ij) / d_ij)², with d the shortest-path distance and s the uniform scale that minimises it.
- **Neighbourhood preservation ν** (Table 3): per vertex, the Jaccard index of the vertices within 2 hops and the same number of nearest vertices in the drawing, averaged. The article doesn't say whether a vertex counts in its own neighbourhood. Its values are reproduced only if it does: not counting it gives 0.481 instead of 0.732 on dwt_72.
- **Crossings and kNN shape quality**, as elsewhere in this repository. The article doesn't report them.

`analysis/tsnet.py check` scores the article's PivotMDS layouts: stress matches its PMDS column exactly on all 20 graphs, and ν to within 0.002 (ties among nearest neighbours).

## Layouts

Run here, 5 seeds each:
- **graph-draw** at its defaults, with the `thesis` preset, with long-range struts (16 samples, weight 4), and with the 30-epoch stress pass (4.3, which applies up to 3,000 vertices, so on the 4 largest graphs it equals the default).
- **neato and sfdp** (Graphviz 12, WebAssembly build). The article used Graphviz 2.38. Our neato has lower stress than its (0.066 against 0.072), and sfdp is close (0.090 against 0.089).
- **PivotMDS:** the article's own starting layouts, run once.
- **tsNET and tsNET*:** a numpy port of the authors' Theano code (`analysis/tsnet.py`, same cost, gradient-checked, same two-phase schedule and stopping rule). tsNET* is run once (it starts from PivotMDS), tsNET with 3 seeds.

Quoted from the article: tsNET, tsNET*, IDMAP, LSP, SFDP, LinLog, GRIP and NEATO.

### The tsNET port

tsNET's one parameter is perplexity. The article tuned it per graph (average 80, and 600 for EVA) but didn't publish the values. The repository's default is 40. The port was run twice:
- **Perplexity 40** (the repository default): 5 graphs diverged. On graphs with hubs, a vertex with more neighbours at distance 1 than the perplexity can't reach it, and its probabilities underflow. The original stops there with "perplexity is probably too low".
- **Perplexity 80, raised 1.5× while probabilities underflow:** this reproduces the authors' manual choice on EVA (607.5 against their 600). But it is worse than 40 on small graphs: on lesmis ν drops to 0.32, against the article's 0.715.

For each graph, the port uses whichever run set comes closer to the article's stress and ν for that method. It never chooses on crossings. The per-graph choice is at the end of `tables.md`. Calibrated this way, the port's mean ν (0.628 and 0.637) is close to the article's (0.669 and 0.673). Its stress is higher on some large structural graphs (bcsstk09, block_2000, sierpinski3d): there the port leaves a few vertices far out, and stress is sensitive to them. On EVA only one run converged, and it is poor. **So for tsNET's stress and ν, the article's own values are the reference.** The port only supplies crossings, which are themselves uncertain on EVA and the large graphs.

## Findings

**1. graph-draw keeps neighbourhoods better than every non-t-SNE layout, but long-range struts are needed.** Default graph-draw has mean ν 0.587. That is already above the article's seven other layouts, but it is worse than with long-range struts on 17 of 20 graphs (p = 0.005). Paired against the article's values, graph-draw with long-range struts beats IDMAP on 16 of 20 graphs (p < 0.001), NEATO on 14 (p = 0.008) and SFDP on 15 (p = 0.02). The thesis preset is last (0.490): the improvements since the thesis, centroid 0, ω 1.5 and pruned coarsening, matter for neighbourhoods.

**2. tsNET's lead is on clustered and collaboration graphs.**

| Graph | Kind | graph-draw + long-range | tsNET*† | Gap |
|---|---|---:|---:|---:|
| CA-GrQc | collaboration | 0.151 | 0.483 | −0.33 |
| cage8 | miscellaneous | 0.234 | 0.437 | −0.20 |
| block_2000 | clusters | 0.236 | 0.372 | −0.14 |
| 3elt | mesh | 0.623 | 0.715 | −0.09 |
| visbrazil | collaboration | 0.482 | 0.584 | −0.10 |
| grid17 | mesh | 0.890 | 0.785 | +0.11 |
| bcsstk09 | mesh | 0.938 | 0.867 | +0.07 |
| mesh3e1 | mesh | 0.987 | 0.904 | +0.08 |

On regular meshes (not 3elt, an irregular one), graph-draw (like neato) gets neighbourhoods nearly exactly right, and tsNET's heavy-tailed kernel bends them. On graphs with dense groups, graph-draw spreads each group as evenly as a mesh, so 2-hop neighbourhoods overlap in the drawing. tsNET packs each group tightly and pulls groups apart, at the cost of long edges and many crossings. Neighbourhood-preserving coarsening (4.7.4) targets exactly this: if a coarse vertex stood for a dense group, the group would be laid out together.

**3. graph-draw draws the fewest crossings.** With long-range struts, it has strictly the fewest on 6 graphs (and ties on 3 more) and the best mean rank. sfdp is the only layout close: it is better on 7 graphs, including 3elt, block_2000 and dwt_1005. tsNET's crossings are reasonable on small graphs, but tens of times graph-draw's on the large sparse ones (EVA, us_powergrid).

**4. The stress pass puts graph-draw level with the best stress layouts.** It is best or tied on all 16 graphs up to 3,000 vertices, and level with Graphviz 12's neato (12 better, 6 worse, p = 0.5). Its ν (0.606) is close to the long-range setting's, but it has more crossings (mean rank 5.2 against 2.4). Stress and crossings still pull against each other.

## What it means for 4.7

- **More comparisons (4.7.1–4.7.2): done.** On a second published benchmark, graph-draw is the strongest layout tested apart from tsNET on neighbourhoods, and the strongest of all on crossings.
- **Neighbourhoods (4.7.4) have a clear target:** clustered and collaboration graphs (CA-GrQc, cage8, block_2000), where ν is 0.15–0.24 against tsNET's 0.37–0.48. Success would be raising ν there without losing graph-draw's crossings.
- **Extra dimensions (4.7.3):** tsNET's input is the full n-dimensional distance matrix, and 2.10 found a hard projection from 3D loses what the extra dimension gained. The benchmark above is the yardstick for any gentler collapse.

## Caveats

- **tsNET is a port, calibrated against the article.** See above. The article's values are the reference for its stress and ν.
- **Quoted columns are single published numbers.** They have no seeds, and Graphviz versions differ.
- **tsNET timings are rough.** Its runs shared the machine with other jobs.
- **20 graphs** give limited power. Several differences above are suggestive (p 0.03–0.06), not settled.

## Reproducing

```bash
uv run python samples/download_tsnet.py
uv run python analysis/tsnet.py check
uv run python analysis/tsnet.py run --algos graphdraw,graphdraw_thesis,graphdraw_lr16,graphdraw_sgd30,neato,sfdp,pivotmds  # ~15 min
uv run python analysis/tsnet.py run --algos tsnet,tsnet_star --out runs_tsnet_p80.csv -j 8                                # ~2 h
uv run python analysis/tsnet.py analyse > docs/tsnet/tables.md
```

`runs_tsnet_p40.csv` came from the first version of the port, which used the repository's perplexity of 40 without raising it. To regenerate it, run the port with `tsnet(..., perplexity=40.0)` and the raise disabled.
