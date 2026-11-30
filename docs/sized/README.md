# Small graphs with sized vertices

The small-graph test ([`docs/smallgraphs/`](../smallgraphs/README.md)) and the stress pass ([`docs/stress/`](../stress/README.md)) drew vertices as points. Diagram tools draw them as labelled boxes, which are often wider than an edge is long and differ in width several times over. This study (Nov 29, 2026) redoes the small-graph test with a box for every vertex, then makes graph-draw itself size-aware. Every layout that can take box sizes gets the same boxes, and the drawings are scored on what boxes make matter.

**Result, in two parts:**

1. **Point graph-draw fails, and overlap removal afterwards only reaches Graphviz's level.** For its boxes not to overlap, graph-draw's own drawings need 60 times fcose's area. After Graphviz's overlap removal (PRISM) it scores 2.22 on the Rome graphs, about the same as neato (2.10) and sfdp (2.15). fcose (1.76) and cose-bilkent (1.92) lead, because their forces use the box sizes.
2. **Size-aware graph-draw, with a `diagram` preset, comes second overall and is best from 50 vertices up** (part 2 below). Given the boxes, graph-draw measures every strut and elastic between box borders and pushes apart boxes that touch each other or an edge. With the `diagram` preset it scores **1.66** on the Rome graphs, against 1.61 for fcose, 1.75 for cose-bilkent and 1.92 for neato.
   - Against fcose it draws fewer crossings on 75% of graphs (p = 10⁻²¹) at the same area, but with less even edges.
   - It beats neato and sfdp on every score.
   - It is the best layout tested in every size band from 50 vertices up, and third on trees (1.47 with leaf discs, behind cose-bilkent's 1.10 and fcose's 1.33).

**Follow-up (5.2.x):** even edges, restarts, a `mindmap` preset and command-line boxes make graph-draw the best diagram layout tested overall (1.50 against fcose's 1.78). See [`docs/sized-followups/`](../sized-followups/README.md).

![Drawings with boxes at the smallest overlap-free scale](drawings.png)

Each drawing above is shown at the smallest scale at which no boxes overlap. That is why graph-draw's own boxes (top row) are specks: one leaf on its hub sets the scale for the whole drawing.

## Setup

**Corpus:** the 285 graphs of the small-graph test (225 Rome graphs, 40 trees, 20 classic graphs).

**Boxes:** 0.5 in tall and 0.4 + 0.1 c in wide, for a label of c characters, with c drawn uniformly from 3 to 16 per vertex. The widths run from 0.7 to 2.0 in, so boxes are 1.4–4× as wide as they are tall. They are fixed per graph, the same for every layout and seed.

**Layouts** (5 seeds each):

| Kind | Layouts | How sizes are used |
|---|---|---|
| Size-aware | `neato`, `fdp`, `sfdp` | Graphviz 12, fixed-size boxes, `overlap=prism` |
| | `fcose`, `cose-bilkent`, `cose` | Cytoscape.js, node width and height (72 px per inch) |
| Point layouts | `graphdraw`, `graphdraw_nodiscs`, `graphdraw_lr16`, `graphdraw_sgd30`, `sgd`, `kk`, `fr` | none |
| | `neato_points`, `fcose_points` | none: the point runs of the earlier test |
| Point layout + PRISM | `graphdraw`, `graphdraw_nodiscs`, `graphdraw_lr16`, `sgd`, `kk`, each `+prism` | Graphviz's overlap removal (`neato -n`, `overlap=prism`), after scaling to a mean edge length of 1 in (neato's default) |

A point layout's orientation is arbitrary, and wide boxes favour wide drawings, so point layouts are turned to put their long axis horizontal before scoring and before PRISM.

**Scores.** None depends on the drawing's scale, since a point layout has none:
- **crossings, stress, Q_knn:** as in the small-graph test.
- **area:** the drawing is scaled to the smallest size at which no two boxes overlap, with a 0.1 in gap. Area is then its bounding box over the total area of the boxes. 1 would be boxes packed with no gaps.
- **edge_node:** at that scale, how many edges pass through a box other than their own two.
- **gap_cv:** at that scale, the coefficient of variation of edge lengths measured between box boundaries.

Stress and Q_knn compare distances between box centres with graph distances. With boxes of differing widths, a good diagram moves those centres on purpose, so the main tables use the **diagram score**: the mean regret over crossings, area, edge_node and gap_cv. `tables.md` also has the six-score balance.

## Part 1: graph-draw as it is, and overlap removal

These tables compare the 20 layouts above (`part1_tables.md`).

### Diagram score (regret against the best layout per graph, 1.00 = always the best)

| Layout | Rome (225) | Trees (40) | Classic (20) | Median area, Rome |
|---|---:|---:|---:|---:|
| **fcose** | **1.76** | 1.34 | 1.36 | 8.3 |
| cose-bilkent | 1.92 | **1.10** | **1.30** | 12.7 |
| kk | 1.99 | 1.73 | 1.67 | 24.2 |
| kk+prism | 2.01 | 1.78 | 1.74 | 8.7 |
| sgd+prism | 2.04 | 1.79 | 1.66 | 10.6 |
| neato | 2.10 | 1.81 | 1.71 | 10.2 |
| sgd | 2.10 | 1.75 | 1.62 | 38.1 |
| graphdraw_nodiscs+prism | 2.14 | 1.70 | 1.86 | 11.2 |
| sfdp | 2.15 | 2.19 | 1.72 | 10.4 |
| graphdraw_lr16+prism | 2.21 | 2.03 | 1.79 | 11.3 |
| graphdraw+prism | 2.22 | 1.79 | 1.81 | 10.8 |
| graphdraw_nodiscs | 3.76 | 2.80 | 2.29 | 298 |
| **graphdraw** (defaults) | 4.67 | 4.58 | 2.42 | 513 |
| graphdraw_lr16 | 5.31 | 6.56 | 2.72 | 1,764 |

The per-score regrets on the Rome graphs:

| Layout | Crossings | Area | Edges through boxes | gap_cv |
|---|---:|---:|---:|---:|
| fcose | 1.51 | **1.20** | 4.33 | **1.22** |
| cose-bilkent | 1.48 | 2.20 | 3.41 | **1.22** |
| neato | 1.35 | 1.50 | 4.06 | 2.38 |
| sgd+prism | 1.28 | 1.46 | 4.00 | 2.31 |
| graphdraw_lr16+prism | 1.31 | 1.55 | 4.63 | 2.54 |
| graphdraw+prism | 1.40 | 1.51 | 4.80 | 2.39 |
| graphdraw | 1.21 | 108 | 1.49 | 2.43 |
| graphdraw_lr16 | **1.07** | 241 | **1.10** | 2.80 |

Edges through boxes should only be compared between layouts of similar area. A drawing scaled up 50-fold has specks for boxes that edges rarely hit, which is why graph-draw's own drawings score best there.

### What the boxes changed

- **Sizes help the size-aware layouts, as expected.** Given boxes, fcose's area regret falls from 1.93 to 1.20, and neato's from 4.29 to 1.50. With points, Kamada–Kawai and neato led the earlier test. With boxes, fcose and cose-bilkent lead.
- **PRISM evens out area and roughens edge gaps.** Every layout run through PRISM, Graphviz's own included, ends with an area regret of 1.35–1.55 and a gap_cv regret of 2.3–2.5. Overlap removal moves boxes apart locally, so edges that had to stretch end up much longer than their neighbours. fcose and cose-bilkent keep box sizes in their forces from the start, so their gaps stay even (gap_cv about 0.30, against 0.53–0.59).
- **Leaf discs still hurt after PRISM.** graph-draw without leaf discs, followed by PRISM, beats the defaults followed by PRISM on gap_cv (73% of Rome graphs) and edges through boxes (64%). The defaults draw fewer crossings (54% against 39%).

### graph-draw against the others, all with boxes (Rome graphs, paired over 225 graphs)

| Comparison | Crossings | Q_knn | Area | Edges through boxes | gap_cv |
|---|---|---|---|---|---|
| graphdraw_lr16+prism vs neato | **60% / 36%**, p 10⁻⁸ | **68% / 32%** | 47% / 53%, p 0.15 | 27% / 68% | 20% / 80% |
| graphdraw_lr16+prism vs sgd+prism | **48% / 42%**, p 0.003 | **70% / 30%** | 42% / 58% | 28% / 67% | 20% / 80% |
| graphdraw+prism vs sgd+prism | 28% / 65% | 60% / 40% | 43% / 57%, p 0.11 | 16% / 80% | 38% / 62% |
| graphdraw+prism vs fcose | **60% / 37%** | 28% / 72% | 24% / 76% | 30% / 65% | 0% / 100% |

Each cell gives the share of graphs where the first layout is better / worse. Bold marks where graph-draw wins.

By size (`tables.md`), graph-draw with long-range struts and PRISM has a crossings regret of 1.23 at 70–110 vertices. That is the best of the layouts given boxes: fcose scores 1.44–1.47, and neato and sfdp 1.32–1.36. Kamada–Kawai without boxes ties it at 1.22.

## Part 2: size-aware graph-draw

`layout_graph(g, cfg, sizes=...)` (or `layout_connected(..., sizes=...)`) takes each vertex's box and changes the layout as follows (`src/graph_draw/algorithm/sizes.py`):

- **Struts measured between borders.** Every strut is lengthened by how far each end's box reaches along it: for half-extents h and direction u, min_k h_k / |u_k|. This covers edge struts, neighbour-of-neighbour struts, and leaf-disc lengths.
- **Elastics measured between borders.** An edge elastic pulls a vertex towards the border of its neighbour's box, not its centre. Without this, an edge settles at about half its strut length, (L + rᵢ + rⱼ) / 2, which is less than rᵢ + rⱼ whenever boxes are larger than the gap. Every neighbour would overlap.
- **Coarse boxes.** A coarse vertex gets a box with the total area of the boxes it stands for, shaped like their summed extents.
- **Leaf rings.** A ring clears the hub's box, the gap and its largest leaf, and fits all the neighbours' boxes around it. Each leaf goes out along its direction until the boxes clear, at the median gap of the core's edges. At a fixed gap of L, leaf edges came out at 0.39× the core's.
- **Contact struts.** Each iteration, two kinds of pair get a temporary strut that holds them `contact_gap` edge lengths apart. That is boundary repulsion like fcose's, but local:
  - boxes closer than `contact_gap` that are not joined by an edge
  - boxes lying that close to an edge that is not theirs
- **Overlap removal.** A final pass separates any boxes still overlapping, pair by pair, along the axis of least overlap. In these runs it seldom has anything to do.

Without `sizes` nothing changes, bit for bit (all earlier tests pass unchanged).

**The `diagram` preset.** With real box sizes the drawing's scale is no longer free, and the large-graph defaults are wrong for it:
- Neighbour-of-neighbour struts 32 edge lengths long hold vertices two hops apart far away while adjacent boxes sit close. That gives a median area of 53 box areas, against fcose's 8.3.
- Zero-length elastics make edge lengths depend on how crowded a vertex is.

The preset sets:

| Setting | `diagram` | Default |
|---|---|---|
| `strut_factor` | 8 | 32 |
| `elastic_weight`, `edge_strut_weight`, `strut_weight` | 0, 2, 0.5 | 1, 1, 1 |
| `iterations` | 50 | 20 |
| `leaf_discs` | off (on for trees) | on |
| `contact_gap`, `contact_weight` | 2, 1 | 2, 1 (only act with sizes) |

These were chosen on 41 graphs (every seventh of the corpus, seed 0) from sweeps over strut factor (1–32), gap, weights, long-range struts, contact settings and iterations. They were then confirmed on all 285 graphs with 5 seeds. Box sizes are given in units of the gap wanted between adjacent boxes; here the gap is 0.5 in (`edge_strut_length = 0.5`).

### Results (diagram score, regret against the best of the layouts in `graphdraw_tables.md`)

| Layout | Rome (225) | Trees (40) | Classic (20) | Median area, Rome | Median ms, Rome |
|---|---:|---:|---:|---:|---:|
| fcose | **1.61** | 1.33 | 1.30 | 8.3 | 58 |
| **graph-draw, `diagram`** | 1.66 | 1.51 | 1.70 | **7.8** | 349 |
| cose-bilkent | 1.75 | **1.10** | **1.25** | 12.7 | 77 |
| graph-draw, `diagram` + leaf discs | 1.79 | 1.47 | 1.78 | 8.0 | 351 |
| Kamada–Kawai (points) | 1.81 | 1.72 | 1.60 | 24.2 | 843 |
| SGD + PRISM | 1.86 | 1.78 | 1.59 | 10.6 | 15 |
| neato | 1.92 | 1.81 | 1.64 | 10.2 | 31 |
| sfdp | 1.96 | 2.18 | 1.65 | 10.4 | 29 |
| graph-draw + PRISM | 2.03 | 1.78 | 1.73 | 10.8 | 247 |
| graph-draw, sizes, other settings default | 2.38 | 1.93 | 1.85 | 53.3 | 143 |
| graph-draw (points) | 4.26 | 4.56 | 2.32 | 513 | 222 |

The per-score regrets on the Rome graphs:

| Layout | Crossings | Area | Edges through boxes | gap_cv |
|---|---:|---:|---:|---:|
| fcose | 1.40 | 1.36 | 3.07 | **1.14** |
| graph-draw, `diagram` | **1.23** | **1.27** | 2.76 | 1.76 |
| cose-bilkent | 1.37 | 2.49 | **2.42** | **1.14** |
| neato | 1.25 | 1.70 | 2.88 | 2.22 |

**By size** (Rome graphs, diagram score):

| Vertices | graph-draw, `diagram` | fcose | cose-bilkent | neato |
|---|---:|---:|---:|---:|
| 10–29 | 1.56 | 1.31 | **1.24** | 1.60 |
| 30–49 | 1.57 | **1.54** | 1.55 | 1.79 |
| 50–69 | **1.66** | 1.68 | 1.98 | 1.89 |
| 70–89 | **1.77** | 1.79 | 2.17 | 2.22 |
| 90–110 | **1.83** | 1.89 | 2.28 | 2.45 |

**Paired over the 225 Rome graphs** (share of graphs better / worse):

| `diagram` against | Crossings | Area | Edges through boxes | gap_cv | Stress |
|---|---|---|---|---|---|
| fcose | **75% / 21%**, p 10⁻²¹ | 50% / 50% | 51% / 41%, p 0.64 | 2% / 98% | **72% / 28%** |
| cose-bilkent | **71% / 23%** | **65% / 35%** | 29% / 60% | 0% / 100% | **94% / 6%** |
| neato | **56% / 39%**, p 0.0006 | **61% / 39%** | 49% / 43% | **98% / 2%** | **84% / 16%** |
| sfdp | **55% / 40%** | **61% / 39%** | 56% / 40%, p 0.32 | **96% / 4%** | **92% / 8%** |
| graph-draw + PRISM | **65% / 32%** | **63% / 37%** | **68% / 29%** | **98% / 2%** | **100% / 0%** |

- **What it does well:** the fewest crossings of the size-aware layouts, the most compact drawings, and the best stress and Q_knn by a wide margin. These are graph-draw's strengths from the point studies, now kept with boxes. It improves with size, and leads from 50 vertices up.
- **What it does badly:**
  - **Uneven edges:** gap_cv regret 1.76 against 1.14 (median gap_cv 0.44 against fcose's 0.30). The neighbour-of-neighbour struts still stretch edges round crowded vertices.
  - **Small graphs:** 1.56 at 10–29 vertices, against 1.24–1.31 for fcose and cose-bilkent.
  - **The classic graphs** (grids, polyhedra), where it leaves crossings that fcose doesn't.
  - **Speed:** about 350 ms per graph in Python against fcose's 58 ms in JavaScript. A compiled port would close much of that.
- **Leaf discs:** they even out edges (gap_cv better on 94% of graphs) and win on trees (1.47 against 1.51), but cost crossings on the Rome graphs (worse on 86%). They suit a mindmap preset, not a general one.
- **Settings that lost:** long-range struts give the fewest crossings of all (regret 1.22) but double the area. Strut factors of 1–4 are compact but cross and run through boxes more. A contact weight of 4 or more unevens the edges.

The tables are in `graphdraw_tables.md`, a fixed set of 13 layouts, and `tables.md`, every layout.

## What it means for pillar 5

1. **Sizes belong in the core (5.2), and are now there.** Point graph-draw was the worst layout tested with boxes. Size-aware graph-draw with the `diagram` preset is second overall and best from 50 vertices up. Overlap removal afterwards, Graphviz's route, only reached neato's level.
2. **Per platform:**
   - **Graphviz (5.6):** the `diagram` preset beats neato and sfdp on every score on the Rome graphs, and on trees. It trails them on the classic graphs and under 30 vertices. A Graphviz plugin running it would be a real alternative to neato and sfdp for diagrams of 30 vertices and up.
   - **Cytoscape.js and Mermaid's architecture diagrams (5.3):** against fcose, it draws fewer crossings, with better stress, at the same area, but with less even edges, and it loses below 50 vertices. Mindmaps (cose-bilkent on trees) stay out of reach. So it adds a choice there, not a replacement.
   - **Typst and TikZ (5.4, 5.5):** these have no force-directed layout of their own beyond Graphviz bindings or TikZ's spring layouts, so the Graphviz comparison is the relevant one.
3. **Is a port worth attempting?** On these results, yes for networks of tens to hundreds of boxes, where it now leads. No for the smallest diagrams or for mindmaps, unless edge evenness and small-graph quality improve first. The remaining open items:
   - even out edge lengths, for example with edge struts weighted more heavily at the finest level
   - a mindmap preset (leaf discs on, and maybe more)
   - reading sizes from GraphML in the command line

## Caveats

- **Made-up labels.** Box widths are drawn at random. Real diagrams have correlated sizes (hubs with long names, leaves with short ones), and some, such as Cytoscape networks, use circles.
- **Axis-aligned boxes; edges drawn straight, centre to centre.** Graphviz and Cytoscape.js clip edges at box borders, and so do our gap lengths. Real routers bend edges around boxes, which edges through boxes doesn't credit.
- **Default options.** Cytoscape.js uses its default ideal edge length (50 px, against boxes 36 px tall), and Graphviz its default `sep`. PRISM inputs are scaled to neato's default edge length of 1 in. Other scales would give other areas.
- **The smallest overlap-free scale is set by one pair.** That is honest for a layout without overlap removal, which has to be scaled up for its worst pair, and is why the `+prism` rows exist.
- **A Graphviz bug.** PRISM returns `nan` for nearly collinear input, though exactly collinear input works. A path drawn almost straight failed, so before PRISM a drawing's short axis is widened to at least 10% of its long axis. That only affects nearly straight drawings.

## Reproducing

```bash
(cd analysis/baselines && npm ci)
uv run python samples/small_graphs.py
uv run python analysis/sized.py run                       # runs.csv, ~20 min
uv run python analysis/sized.py run --out runs_prism.csv \
    --algos graphdraw+prism,graphdraw_nodiscs+prism,graphdraw_lr16+prism,sgd+prism,kk+prism
uv run python analysis/sized.py run --out runs_gdsized.csv \
    --algos gdsized,gdsized_sf8,gdsized_sf8_c1,gdsized_sf8_nodiscs,gdsized_sf8_nodiscs_c1,gdsized_sf8_lr16,gdsized_diagram,gdsized_diagram_discs
uv run python analysis/sized.py analyse > docs/sized/tables.md
uv run python analysis/sized.py analyse > docs/sized/part1_tables.md --layouts neato,fdp,sfdp,fcose,cose-bilkent,cose,neato_points,fcose_points,graphdraw,graphdraw_nodiscs,graphdraw_lr16,graphdraw_sgd30,sgd,kk,fr,graphdraw+prism,graphdraw_nodiscs+prism,graphdraw_lr16+prism,sgd+prism,kk+prism
uv run python analysis/sized.py analyse > docs/sized/graphdraw_tables.md --layouts \
    gdsized,gdsized_diagram,gdsized_diagram_discs,gdsized_sf8_nodiscs_c1,gdsized_sf8_lr16,fcose,cose-bilkent,neato,sfdp,sgd+prism,graphdraw+prism,graphdraw,kk
uv run python analysis/sized.py pictures
```

The `+prism` runs were redone into `runs_prism.csv` after the collinear-input fix, and their rows were dropped from `runs.csv`. A fresh `run` gives both in one file. `analyse` reads every `runs*.csv` in `docs/sized/`.
