# Flow: a direction-free measure for directed drawings (5.2, directed input)

Before giving graph-draw a directed variant, it needs a measure of what direction buys. The Mermaid study's `flow` was the share of arrows pointing down by more than 1 px. It treats "down" as the goal, but down is only a host's convention, and every layout can be rotated to it. What a directed drawing should have is a *shared* direction, whichever way that is. [`graph_draw.metrics.flow`](../../src/graph_draw/metrics/flow.py) measures that, without reference to rotation (or reflection), on vertex centres, with each edge read tail to head (Dec 2, 2026).

## The measures

- **Coherence** R, the length of the mean of the arcs' unit vectors:

  R = |(1/m) Σ û_k| = (1/m) Σ cos(θ_k − θ̄)

  - **Reading:** the mean progress per arc along the drawing's own predominant direction θ̄. 1 means every arc is parallel and points the same way; 0 means no shared direction.
  - **Steepness counts:** it rewards steep arcs as well as agreeing ones, so in a layered drawing with every arc pointing down, arcs slanting left and right still lower it. A fan spread evenly over ±45° scores 0.90.
  - **Noise floor:** m arcs pointing at random give R ≈ √(π/4m), about 0.10 for a median Rome graph.
- **Backward arcs:** the share of arcs that don't point forward along the drawing's *best axis*, the direction along which the most arcs point forward. A sweep over the arcs' angles finds it exactly.
  - **Agreement only:** steepness doesn't count here.
  - **A floor:** projecting the vertices onto an axis orders them, so the share is never below a minimum feedback arc set's. That's 0 for a DAG, but NP-hard to find once there are cycles.
  - **Excess:** the share less what Eades, Lin and Smyth's linear-time heuristic (1993) leaves. Zero or below means the drawing does as well as the heuristic.
- **Progress, down share and drift,** to relate to a host:
  - **Progress:** the mean cosine of the arcs with the declared direction.
  - **Down share:** the share pointing that way by more than 1 unit (the old measure).
  - **Drift:** the angle between θ̄ and the declared direction. A direction set at the coarsest level would aim to keep drift small.

Both are registered metrics, `flow` (R; details θ̄ and backward share) and `backward_arcs` (the excess), so `graph-draw --metrics` and `graph-draw-tune` can use them.

## What it says about today's layouts

[`analysis/flow.py`](../../analysis/flow.py) draws directed graphs with:
- **Through Mermaid (headless Chrome):** dagre, ELK, layered and elk.stress, plus graph-draw's Mermaid loader.
- **Through native Graphviz 16.1.2:** dot, plus neato and sfdp with `overlap=prism`.

It scores each drawing: 589 graphs, 4,535 drawings, 0 errors (Dec 2; the rerun with graph-draw's directed settings, below, adds 2,238 more). Medians:

| | dot | ELK | layered | dagre | graph-draw | neato | sfdp | elk.stress |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Rome DAGs (225):** coherence | 0.60 | **0.61** | 0.54 | 0.36 | 0.08 | 0.08 | 0.08 | 0.08 |
| backward arcs | 0% | 0% | 0% | 0% | 40% | 40% | 40% | 40% |
| crossings | 46 | 98 | 87 | 134 | 11 | 8 | 5 | 0 |
| **Rome, random arcs (225):** coherence | **0.67** | 0.59 | 0.57 | 0.47 | 0.10 | 0.10 | 0.09 | 0.10 |
| backward arcs (heuristic 2%) | 2% | 2% | 2% | 2% | 39% | 39% | 40% | 39% |
| **trees, from the centre (40):** coherence | **0.83** | 0.73 | 0.72 | 0.72 | 0.13 | 0.06 | 0.09 | 0.08 |
| **Mermaid's directed examples (29):** coherence | — | **0.75** | 0.72 | 0.70 | 0.41 | — | — | 0.65 |
| backward arcs | — | 0% | 0% | 0% | 17% | — | — | 0% |

Full tables, with excess, progress, drift and the diagram scores: [`tables.md`](tables.md).

- **The layered layouts reach the floor.** On every Rome DAG, dot, ELK, layered and dagre leave no arc pointing back. With random arcs they do as well as the heuristic or better on 72–73% of graphs, and the median excess is 0.
- **R separates them where the backward share can't.** dot and ELK score about 0.6 on Rome DAGs, layered 0.54 and dagre 0.36. dagre's drawings are wide, with long slanting arcs (and a median 51 edges through boxes). R ranks the four the way their pictures read.
- **The undirected layouts sit at the noise floor.** graph-draw, neato, sfdp and elk.stress all score R ≈ 0.08 on Rome DAGs, which is what arcs pointing at random give (√(π/4m) ≈ 0.10). About 40% of arcs point back. On these graphs undirected layouts carry no direction at all, so a directed variant starts from zero.
- **Small diagrams flatter undirected layouts.** On Mermaid's examples (a median 5 arcs), elk.stress scores 0.65 with no arc pointing back. The flow is there, but at 75° to the declared direction (progress 0.20), and the measure is meant to credit it anyway. graph-draw scores 0.41, with 17% pointing back, and does worse than dagre on 28 of 29 examples. Its mirror-image choice gives it a better down share (75%) than its coherence suggests.
- **The measures mostly agree.** Over 1,945 drawings (the Rome DAGs and the examples), Spearman correlations are: R against backward share −0.89, against progress 0.89, against the old down share 0.77. With the directed drawings added (2,903), they are −0.77, 0.96 and 0.71: those drawings' arcs agree as well as dot's, but are steeper. The down share differs most because it rewards an arc for dropping 2 px across a long horizontal run.

## For the directed variant

The targets this sets for unbalanced struts:
- **Coherence:** from 0.08 towards the layered layouts' 0.55–0.75 on Rome DAGs.
- **Backward arcs:** from 40% towards the heuristic's floor.
- **Drift:** small, if the direction is set at the coarsest level.
- **The rest:** without giving up graph-draw's crossings (11 against dot's 46 on Rome DAGs), even edges and boxes kept clear.

The layered layouts' coherence is not the ceiling: their arcs slant to make room in each layer. A force-directed drawing whose arcs all point the same way could score higher, at a cost in area.

## A prototype in the core

The Rust core now takes directed input (Dec 7, 2026). These are prototype settings: they're in the core only, they're off by default, and default layouts are unchanged. Each given edge (a, b) is read as the arc a → b. Coarsening keeps each coarse edge's net share s of its fine arcs. Once the coarsest graph is drawn, its arcs' mean direction d is fixed, turned to `flow_angle` if that's set. Every finer level then uses three settings:

- **`flow_tilt` t:** each edge strut lies along unit(u − t·s·d) instead of the edge's direction u, so it leans towards the flow.
  - **What it fixes:** it asks for a position, with the head straight below the tail.
  - **What it costs:** it crowds siblings, and only box heights count.
- **`flow_gap`:** a one-sided bound along d. Each arc's head must be at least one edge length plus the two boxes' half-extents along d ahead of its tail. Where it isn't, both boxes are pushed apart along d, with this weight times s.
  - **What it is:** a penalty version of DiG-CoLa's separation constraints.
  - **On its own:** no arc points back and crossings are about dot's, but the drawings come out wide, and trees turn into arches.
- **`box_repulsion`:** each box has a core, the ellipse through its corners, scaled by `box_repulsion_scale`.
  - **How it pushes:** while the cores of two boxes that aren't joined by an edge overlap, they are pushed apart by one edge length. Beyond that, the push falls off to 0 at `box_repulsion_reach` edge lengths.
  - **What it does:** it opens room side by side and cuts crossings, at some cost in flow.

**Tried and removed:** a rank-weighted line pull (vertices pulled along d towards their longest-path layer), a stretch, local pressure, a cone tilt and a dead zone. None helped on top of the settings above.

**How it was scored:** medians over the 225 Rome DAGs, with the diagram preset, labels sized as in the Mermaid study, `flow_angle` 90° and one seed. The new [spacing measure](../../src/graph_draw/metrics/spacing.py) gives the gaps, in line heights. Crossings are counted on straight lines between box centres, with dot's positions scored the same way, so dot's 48 here differs from the 46 above.

| | coherence | backward | crossings (mean) | area | edge-length variation | gap side by side |
|---|---:|---:|---:|---:|---:|---:|
| *dot* | *0.60* | *0%* | *48 (73)* | *5.5* | *0.87* | *1.19* |
| tilt 2, repulsion 1 | 0.61 | 6.5% | 19 (29) | 5.8 | 0.36 | 0.57 |
| gap 16, repulsion 1 | 0.75 | 0% | 55 (78) | 8.7 | 0.29 | 1.62 |
| tilt 1, gap 4, repulsion 1 at 1.25× | 0.68 | 1.1% | 33 (44) | 7.1 | 0.34 | 1.13 |
| **tilt 2, gap 16, repulsion 1 at 1.25×** | **0.80** | **0%** | 48 (68) | 7.4 | 0.35 | 1.09 |

- **The full combination against dot:**
  - **Even:** no arc points back, median crossings are the same, and the gap side by side is close.
  - **Better:** coherence is 0.80 against 0.60, and edge lengths are far more even.
  - **Worse:** area.
  - **By size:** crossings per size band (10–110 vertices) are 2 / 21 / 66 / 118 / 151 against dot's 2 / 22 / 72 / 120 / 191.
- **With random arcs (cycles):** coherence is 0.69, with 4.1% pointing back and 33 crossings, against dot's 0.67, 2.1% and 30.
- **Trees:** the tilt brings back the top-down shape that the gap alone loses. Coherence is 0.855, against 0.77 with the gap alone.
- **Tilt 1, gap 4:** a middle setting. It has about two-thirds of dot's crossings, and about 1% of arcs point back.

![Rome DAGs and trees drawn with the tilt, the flow gap and box repulsion](combined-cases.png)

### Through Mermaid and Graphviz

The full study runs both settings through the hosts' own pipelines (Dec 8, 2026):
- **Mermaid:** the graph-draw loader, with the settings in `graphDraw.settings` and `flow_angle` from the diagram's direction. Edges are straight.
- **Graphviz:** the engine, `-Kgraphdraw` with `gd_settings`. It passes each edge tail to head, which doesn't change undirected layouts. Edges are routed round the boxes by neato's router, which the engine now does by default ([`docs/graphviz/`](../graphviz/README.md)).

That's 589 graphs and 6,773 drawings, with 0 errors. "Directed" is tilt 2, gap 16 and repulsion 1 at 1.25×. "Light" is tilt 1 and gap 4. Medians, with full tables in [`tables.md`](tables.md):

| | Rome DAGs: coherence | crossings | edges through boxes | Rome, random arcs: coherence | backward | trees: coherence |
|---|---:|---:|---:|---:|---:|---:|
| Graphviz engine, directed | **0.81** | 45 | **0** | **0.69** | 4% | **0.87** |
| Graphviz engine, light | 0.70 | 30 | **0** | 0.60 | 8% | 0.83 |
| Mermaid loader, directed | 0.77 | 27 | 57 | 0.65 | 5% | 0.83 |
| Mermaid loader, light | 0.66 | **17** | 38 | 0.56 | 8% | 0.79 |
| dot | 0.60 | 46 | **0** | 0.67 | **2%** | 0.83 |
| ELK | 0.61 | 98 | **0** | 0.59 | **2%** | 0.73 |
| graph-draw, undirected (Mermaid) | 0.08 | 11 | 14 | 0.10 | 39% | 0.13 |

- **Flow:** in both hosts, the directed setting beats every layered layout on coherence for Rome DAGs, classic DAGs, trees and Mermaid's examples. It leaves no arc pointing back on any DAG, and drift is 1–3°.
  - **With cycles:** it's level with dot on coherence (0.69 against 0.67), but 4% of arcs point back against dot's 2%.
  - **Classic graphs with random arcs:** it trails, at 0.57 against 0.68, with 9% pointing back.
- **Edges through boxes:** none in the Graphviz engine, as for dot and ELK.
  - **With straight edges** (Mermaid), the directed setting has a median 57 and the light one 38, against 14 undirected. The flow packs layers side by side, so a straight line passes over a neighbour: 92% of the boxes hit sit mid-arc, and even arcs between adjacent layers hit one 41% of the time.
  - **In the engine before routing,** the medians were 34 and 22.
- **Crossings:** routing round boxes costs crossings.
  - **Rome DAGs:** the engine's directed setting draws 45, level with dot's 46, and the light setting 30. Means are 72 and 46, against dot's 72 and ELK's 143.
  - **With cycles:** 33 and 27, against dot's 26.
  - **With straight edges** (Mermaid), crossings are fewer (27 and 17), but the edges run through boxes.
- **Ranking** (balanced diagram score, regret against the best layout per graph):
  - **Rome graphs:** the engine's light and directed settings rank 1st and 2nd of 12. On DAGs they score 2.34 and 2.49, against 2.56 for undirected graph-draw in Mermaid, 2.95 for dot and 3.62 for ELK. With random arcs they score 2.27 and 2.39, against dot's 2.86.
  - **With coherence added to the score:** they rank 1st and 2nd again. On DAGs they score 2.08 and 2.15, against dot's 2.57.
  - **Classic graphs and trees:** they rank 2nd and 3rd behind undirected graph-draw, and 1st and 2nd on trees once coherence counts.
- **Mermaid's examples:** coherence is 0.78, above ELK's 0.75, with none pointing back. Undirected graph-draw scored 0.41 with 17% pointing back.
- **Time:** a median 0.28 s per Rome graph in the engine, routing included, and 0.50 s in Mermaid, against 0.32 s undirected.

**Still to do:**
- Route edges round boxes in the core, so Mermaid, Typst and TikZ get what Graphviz's router gives.
- Add a `directed` preset to carry these settings.
- Write Rust tests for the settings.
- Port to the Lua core and the Python reference, if the study bears the settings out.

## Reproducing

```bash
uv run python analysis/flow.py run        # 6,773 drawings, about 23 minutes
uv run python analysis/flow.py analyse > docs/flow/tables.md
```

Needs the Mermaid study's Node baselines (`analysis/baselines/`, `npm install`) and Graphviz in `~/.local/opt/graphviz-16.1.2` (`--graphviz` for another prefix).
