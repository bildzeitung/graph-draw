# Small graphs with sized vertices

The small-graph test ([`docs/smallgraphs/`](../smallgraphs/README.md)) and the stress pass ([`docs/stress/`](../stress/README.md)) drew vertices as points. Diagram tools draw them as labelled boxes, which are often wider than an edge is long and differ in width several times over. This study (Nov 29, 2026) redoes the small-graph test with a box for every vertex. Every layout that can take box sizes gets the same boxes, and the drawings are scored on what boxes make matter.

**Result:**
- **graph-draw as it is fails by a wider margin.** For its boxes not to overlap, its drawings need 60 times the area of fcose's (median 513 box areas, against 8.3). Leaves sit almost on their hubs, and the whole drawing must be scaled up until those pairs part.
- **Graphviz's overlap removal brings it level with Graphviz.** After PRISM, graph-draw scores 2.22 on the Rome graphs, against 2.10 for neato and 2.15 for sfdp, which run the same overlap removal. Without PRISM it scores 4.67.
- **The best layouts are size-aware inside the layout:** fcose (1.76) and cose-bilkent (1.92, and 1.10 on trees). They keep drawings as compact as the PRISM layouts and edge gaps much more even (gap_cv regret about 1.2, against 2.3–2.5). No point layout followed by PRISM gets both.
- **graph-draw's crossing advantage partly survives PRISM.** With long-range struts and PRISM it draws fewer crossings than neato on 60% of Rome graphs (36% worse, p = 10⁻⁸). From 70 vertices up it has the fewest crossings of any layout given boxes. But it loses on edges through boxes and on even edges.

So sizes don't rescue the point verdict, but they change what the fix should be. Overlap removal after the layout gets graph-draw to Graphviz's level, not beyond it. To match fcose, node sizes have to go into the layout itself.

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

## Results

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

## What it means for pillar 5

1. **The point-vertex verdict stands, and is now sharper.** Node sizes didn't hide a strength. The separation score (regret 7.78) was pointing at a real failure, which now reads as diagrams 60 times too large.
2. **Overlap removal after the layout gives parity with Graphviz, not a win.** A Graphviz plugin (5.6) run with `overlap=prism` would sit beside neato and sfdp: crossings and Q_knn slightly better, edges through boxes and edge gaps worse. That alone doesn't justify porting.
3. **The fix is to make the layout size-aware, which is also what the three small-graph causes need:**
   - **Edge and strut rest lengths measured between boundaries:** L + rᵢ + rⱼ instead of L between centres. This also targets uneven edge gaps.
   - **Leaf rings with a floor at the hub's half-size plus the leaf's,** not at L, so leaves stop collapsing onto their hub.
   - **Repulsion between boxes that are close but not adjacent,** acting beyond two hops where nothing does today.
   - **Coarse vertices that carry the total box area of the vertices they stand for,** so coarse levels leave the right amount of room.

   fcose and cose-bilkent show what size awareness in the forces buys: compact drawings with even gaps. graph-draw's long-range struts show what it might keep: the fewest crossings from about 70 vertices up.
4. **Node sizes belong in the core (5.2), not in each integration.** Every target in the pillar 5 table draws boxes.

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
uv run python analysis/sized.py analyse > docs/sized/tables.md
uv run python analysis/sized.py pictures
```

The `+prism` runs were redone into `runs_prism.csv` after the collinear-input fix, and their rows were dropped from `runs.csv`. A fresh `run` gives both in one file. `analyse` reads every `runs*.csv` in `docs/sized/`.
