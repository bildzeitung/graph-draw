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

It scores each drawing: 589 graphs, 4,535 drawings, 0 errors. Medians:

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
- **The measures mostly agree.** Over 1,945 drawings (the Rome DAGs and the examples), Spearman correlations are: R against backward share −0.89, against progress 0.89, against the old down share 0.77. The down share differs most because it rewards an arc for dropping 2 px across a long horizontal run.

## For the directed variant

The targets this sets for unbalanced struts:
- **Coherence:** from 0.08 towards the layered layouts' 0.55–0.75 on Rome DAGs.
- **Backward arcs:** from 40% towards the heuristic's floor.
- **Drift:** small, if the direction is set at the coarsest level.
- **The rest:** without giving up graph-draw's crossings (11 against dot's 46 on Rome DAGs), even edges and boxes kept clear.

The layered layouts' coherence is not the ceiling: their arcs slant to make room in each layer. A force-directed drawing whose arcs all point the same way could score higher, at a cost in area.

## Reproducing

```bash
uv run python analysis/flow.py run        # 4,535 drawings, about 17 minutes
uv run python analysis/flow.py analyse > docs/flow/tables.md
```

Needs the Mermaid study's Node baselines (`analysis/baselines/`, `npm install`) and Graphviz in `~/.local/opt/graphviz-16.1.2` (`--graphviz` for another prefix).
