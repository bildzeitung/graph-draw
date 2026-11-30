# Sub-program 5.2.x: before a port

Size-aware graph-draw ([`docs/sized/`](../sized/README.md)) led diagram layouts from 50 vertices up, but left four gaps before porting it was worth starting (research program 5.2.1–5.2.4, Nov 29, 2026). This covers all four.

**Result:** all four are closed.
- **5.2.1 Even edges.** An even-edge finishing phase gives edges more even than fcose's: median gap_cv 0.22 against 0.30.
- **5.2.2 Small diagrams.** Restarts and a small-graph strut factor take graph-draw from behind to ahead at 10–29 vertices: 1.18 against cose-bilkent's 1.35.
- **5.2.3 Mindmaps.** A `mindmap` preset beats cose-bilkent on trees: 1.09 against 1.16.
- **5.2.4 Command line.** `--label-boxes` and `--sizes` draw boxes from the command line.

With the updated `diagram` preset, graph-draw is now the best layout tested on diagram-sized graphs overall: diagram score 1.50, against 1.78 for fcose and 1.85 for cose-bilkent. It leads every Rome size band.

The cost is time. The preset lays out every graph of up to 100 vertices 8 times. That takes 2–7 s per graph in Python, against fcose's 20–100 ms in JavaScript.

![An architecture diagram drawn with graph-draw --label-boxes](architecture.svg)

```bash
uv run graph-draw docs/sized-followups/architecture.graphml --label-boxes -o architecture.svg
```

## Method

Each item was developed with a new `sweep` command (`analysis/sized.py sweep`). It lays out candidate settings on a slice of the corpus with 2–3 seeds, and ranks them against the stored runs of fcose, cose-bilkent, neato and the first `diagram` preset. The sweep logs are the `sweep_*.txt` files here. The final presets were then run on all 285 graphs with 5 seeds (`runs_followups.csv` in `docs/sized/`), with the same boxes, baselines and scores as `docs/sized/`. Regrets in this README are against the 11 layouts in `tables.md`.

## 5.2.1 Even edge lengths

**Diagnosis.** Edges were uneven because some were too short, not because some were too long. graph-draw's tenth-percentile edge gap was 0.37 of the median, against fcose's 0.60. The short edges were on chains of low-degree vertices: they sat at the bare target gap, while edges round busier vertices were stretched by the neighbour-of-neighbour struts.

**What didn't work.**
- **Strut weights** (edge struts ×2–4, neighbour-of-neighbour struts ×0.2–0.5, half-weight elastics): gap_cv stayed at 0.40–0.54.
- **A single finishing phase**, aiming every edge at the median gap: edges no more even (0.47), though it halved the edges through boxes.

**What worked: `even_edges` with feedback.** After the finest level, smooth again in rounds (`even_rounds`), each of `even_edges` iterations:
- **Round 1:** every edge strut aims at the median gap drawn.
- **Each round after:** each edge's target is scaled by median / its own gap, capped at 2× either way, so short edges get longer targets and long ones shorter.
- **Contact struts** keep their original gap, so the drawing doesn't swell.

With edge struts weighted 4 and 2 rounds of 20 iterations, on every third Rome graph:

| Setting | Balanced | Median crossings | Area | Edges through boxes | gap_cv |
|---|---:|---:|---:|---:|---:|
| fcose | 1.46 | 34.4 | 8.7 | 13.8 | 0.29 |
| first `diagram` preset | 1.50 | 27.6 | 7.8 | 10.6 | 0.44 |
| + even edges, 1 round | 1.41 | 29.0 | 7.4 | 12.0 | 0.31 |
| + even edges, 2 rounds | **1.38** | 29.5 | 7.8 | 14.5 | **0.22** |
| + even edges, 3 rounds | 1.42 | 35.0 | 8.1 | 15.5 | 0.21 |

It also helped trees (1.54 → 1.33) and classic graphs (1.66 → 1.44). It became part of the `diagram` preset. The cost is edges through boxes: once the short edges lengthen, more of them pass boxes (median 12.0 against 10.2 on the Rome graphs).

## 5.2.2 Small diagrams

With even edges, 10–29 vertices went from 1.53 to 1.28. That was level with fcose but still behind cose-bilkent, mostly on area: small drawings were too loose.

- **Compactness settings alone tie.** Strut factors 3–6, contact gap 1 and 100 iterations all scored 1.41–1.43, against fcose's 1.42 and cose-bilkent's 1.34.
- **Restarts win.** Laying a small graph out several times from different starts, and keeping the layout with the lowest (crossings + 1) × area, scored 1.17–1.26. Small layouts vary from start to start, and the internal score picks well. This is the `restarts` option.

| Setting (10–29 vertices) | Balanced | Median crossings | Area |
|---|---:|---:|---:|
| `diagram` with even edges | 1.41 | 1.0 | 7.4 |
| + 4 restarts | 1.26 | 0.0 | 6.2 |
| + 8 restarts | 1.23 | 0.0 | 6.2 |
| + 8 restarts, strut factor 4 | **1.17** | 0.3 | 4.4 |
| cose-bilkent | 1.34 | 1.0 | 5.0 |
| fcose | 1.41 | 1.1 | 5.1 |

Strut factor 4 hurt from 30 vertices up (1.43 against 1.32 with 8 restarts at strut factor 8). So the preset gets a size rule: `small_vertices = 30` with `small_strut_factor = 4`. Restarts also helped at 30–110 vertices (1.32 against 1.48), where they win back the crossings that even edges cost. The preset uses 8 restarts up to `restart_max_vertices = 100`.

Restarts are something any layout could do, and the baselines each ran once. The comparison shows what the `diagram` preset gives a user. It doesn't show that the single-run layout is better.

## 5.2.3 Mindmap preset

On the 40 trees, starting from the updated `diagram` preset (which already tied cose-bilkent at 1.22):

| Setting | Balanced |
|---|---:|
| `diagram` | 1.22 |
| + leaf discs | 1.22 |
| + leaf discs, strut factor 4 at every size | 1.17 |
| + leaf discs, strut factor 3 at every size | **1.12** |
| cose-bilkent | 1.22 |
| fcose | 1.47 |

Leaf spacing 0.5 changed nothing, and a contact gap of 1 or 1.5 traded area for edge evenness. The `mindmap` preset is the `diagram` preset with leaf discs and strut factor 3 at every size. These settings were chosen on the same 40 trees they are scored on.

## 5.2.4 Sizes from the command line

- **`--sizes W,H`** reads box sizes from two numeric GraphML node attributes.
- **`--label-boxes`** sizes each box to fit its label at `render.font_size`: about 0.6 em per character, plus an em of padding, and two ems tall.
- **`--gap`** sets the space between adjacent boxes (default: twice the font size).

Either option implies `--preset diagram` unless a preset or config file is given, and turns labels on. The SVG draws each vertex as its box, with its label centred, at the boxes' own scale, so labels always fit. Boxes use `render.box_fill` and `render.box_stroke`. Boxes are SVG and 2D only. HTML output and `--dimensions 3` are refused with a message.

## Final results (285 graphs, 5 seeds)

Diagram score (mean regret over crossings, area, edges through boxes and gap_cv, against the 11 layouts in `tables.md`):

| Layout | All (285) | Rome (225) | Trees (40) | Classic (20) | Median ms, Rome |
|---|---:|---:|---:|---:|---:|
| **`diagram` (updated)** | **1.50** | **1.59** | 1.18 | 1.33 | 3,812 |
| `mindmap` | 1.65 | 1.81 | **1.09** | 1.32 | 7,184 |
| fcose | 1.78 | 1.91 | 1.41 | 1.36 | 58 |
| cose-bilkent | 1.85 | 2.08 | 1.16 | **1.30** | 77 |
| first `diagram` preset | 1.90 | 1.97 | 1.60 | 1.77 | 349 |
| neato | 2.18 | 2.28 | 1.91 | 1.71 | 31 |
| sfdp | 2.28 | 2.33 | 2.30 | 1.72 | 29 |
| graph-draw + PRISM | 2.28 | 2.41 | 1.88 | 1.80 | 247 |

By size (Rome graphs):

| Vertices | `diagram` | fcose | cose-bilkent | neato |
|---|---:|---:|---:|---:|
| 10–29 | **1.18** | 1.43 | 1.35 | 1.74 |
| 30–49 | **1.48** | 1.86 | 1.86 | 2.15 |
| 50–69 | **1.73** | 2.09 | 2.46 | 2.35 |
| 70–89 | **1.90** | 2.18 | 2.64 | 2.70 |
| 90–110 | **1.96** | 2.27 | 2.74 | 2.94 |

Paired over the 225 Rome graphs (share of graphs better / worse):

| `diagram` against | Crossings | Area | Edges through boxes | gap_cv | Stress |
|---|---|---|---|---|---|
| fcose | **80% / 12%**, p 10⁻²⁶ | **68% / 32%** | 40% / 48% | **91% / 9%** | **83% / 17%** |
| cose-bilkent | **85% / 8%** | **80% / 20%** | 20% / 67% | **89% / 11%** | **96% / 4%** |
| neato | **72% / 22%** | **77% / 23%** | 36% / 59% | **100% / 0%** | **89% / 11%** |
| first `diagram` preset | **63% / 32%**, p 0.05 | **67% / 33%** | 20% / 68% | **100% / 0%** | **59% / 41%** |

Median values on the Rome graphs: 23.2 crossings (fcose 30.4, neato 26.8), area 7.0 box areas (fcose 8.3), gap_cv 0.22 (fcose 0.30), 12.0 edges through boxes (fcose 13.4, cose-bilkent 9.8).

**Where it still loses:**
- **Edges through boxes:** worse than cose-bilkent on 67% of graphs, and than the first preset on 68%. That is the price of even edges.
- **Q_knn:** worse than the first preset on 95% of graphs.
- **Classic graphs:** cose-bilkent stays slightly ahead (1.30 against 1.33).
- **Speed.** The preset costs 3.8 s per Rome graph in Python, and the `mindmap` preset up to 25 s on trees of 90–110 vertices. Most of that is restarts and Python. A compiled port running restarts in parallel, or with fewer of them (4 restarts score 1.26 against 1.23 for 8 on small graphs), would bring it near fcose's range.

## What it means for pillar 5

The question behind the sub-program was whether to attempt a port (5.1). On these results, yes:
- **graph-draw is now the best diagram layout tested**, with a preset per kind of diagram: `diagram` for general diagrams and `mindmap` for trees. It beats fcose, cose-bilkent, neato and sfdp, the layouts Mermaid, Cytoscape.js and Graphviz ship, in every Rome size band.
- **The remaining weaknesses are speed and edges through boxes.** A port addresses the first. The second is a question for edge routing (real diagram tools bend edges round boxes), not for the layout.

## Caveats

- **Tuned and scored on the same corpus.** The settings were chosen on parts of the same corpus they are scored on. The tree settings were chosen on all 40 trees, and the rest on slices of the Rome graphs (every third graph, the 10–29 band). A fresh corpus, such as the one in 4.7, would test whether they carry over.
- **The baselines ran at their defaults, once each.**
- **The other caveats of `docs/sized/` still apply:** made-up labels, axis-aligned boxes, and straight edges.

## Reproducing

```bash
uv run python analysis/sized.py run --algos gd_diagram,gd_mindmap --out runs_followups.csv   # ~15 min
uv run python analysis/sized.py analyse > docs/sized/tables.md
uv run python analysis/sized.py analyse > docs/sized-followups/tables.md --layouts \
    gd_diagram,gd_mindmap,gdsized_diagram,fcose,cose-bilkent,neato,sfdp,sgd+prism,graphdraw+prism,graphdraw,kk
# a sweep, e.g. 5.2.2:
uv run python analysis/sized.py sweep --group rome --vertices 10-29 --seeds 3 \
    --settings '{"r8": {"preset": "diagram", "restarts": 8}}'
```
