Columns: coherence R (0-1, higher better); backward, the share of arcs not forward along the
drawing's best axis; excess, that share less the feedback-arc-set heuristic's; progress, the
mean cosine of the arcs with top to bottom; down_share, the share pointing down by more than 1
unit (the Mermaid study's flow); drift, the angle between the predominant direction and top to
bottom; then the diagram scores (crossings, edges through boxes, overlapping box pairs).

## Rome graphs as DAGs

225 graphs; medians; the heuristic's backward share 0%

| layout | coherence | backward | excess | progress | down_share | drift_deg | crossings | edge_node | overlaps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| graphdraw.directed | 0.81 | 0% | +0% | 0.80 | 100% | 2° | 29 | 34 | 0 |
| graph-draw.directed | 0.77 | 0% | +0% | 0.77 | 100% | 2° | 27 | 57 | 0 |
| graphdraw.directed-light | 0.70 | 1% | +1% | 0.70 | 98% | 2° | 21 | 22 | 0 |
| graph-draw.directed-light | 0.66 | 1% | +1% | 0.66 | 98% | 2° | 17 | 38 | 0 |
| elk | 0.61 | 0% | +0% | 0.60 | 100% | 3° | 98 | 0 | 0 |
| dot | 0.60 | 0% | +0% | 0.60 | 100% | 4° | 46 | 0 | 0 |
| layered | 0.54 | 0% | +0% | 0.54 | 100% | 4° | 87 | 0 | 0 |
| dagre | 0.36 | 0% | +0% | 0.35 | 100% | 7° | 134 | 51 | 0 |
| elk.stress | 0.08 | 40% | +40% | -0.01 | 50% | 97° | 0 | 32 | 46 |
| neato-prism | 0.08 | 40% | +40% | -0.00 | 49% | 93° | 8 | 9 | 0 |
| graph-draw | 0.08 | 40% | +40% | 0.04 | 53% | 46° | 11 | 14 | 0 |
| sfdp-prism | 0.08 | 40% | +40% | 0.00 | 49% | 89° | 5 | 8 | 0 |

## Rome graphs with random arcs (cycles)

225 graphs; medians; the heuristic's backward share 2%

| layout | coherence | backward | excess | progress | down_share | drift_deg | crossings | edge_node | overlaps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| graphdraw.directed | 0.69 | 4% | +2% | 0.69 | 94% | 3° | 17 | 24 | 0 |
| dot | 0.67 | 2% | +0% | 0.67 | 98% | 3° | 26 | 0 | 0 |
| graph-draw.directed | 0.65 | 5% | +3% | 0.65 | 93% | 3° | 15 | 41 | 0 |
| graphdraw.directed-light | 0.60 | 8% | +5% | 0.60 | 90% | 4° | 15 | 17 | 0 |
| elk | 0.59 | 2% | +0% | 0.59 | 98% | 3° | 39 | 0 | 0 |
| layered | 0.57 | 2% | +0% | 0.57 | 98% | 4° | 45 | 0 | 0 |
| graph-draw.directed-light | 0.56 | 8% | +6% | 0.56 | 89% | 3° | 11 | 29 | 0 |
| dagre | 0.47 | 2% | +0% | 0.46 | 98% | 6° | 55 | 14 | 0 |
| graph-draw | 0.10 | 39% | +37% | 0.05 | 53% | 47° | 11 | 14 | 0 |
| neato-prism | 0.10 | 39% | +37% | -0.00 | 49% | 94° | 8 | 9 | 0 |
| elk.stress | 0.10 | 39% | +37% | -0.01 | 49% | 102° | 0 | 32 | 44 |
| sfdp-prism | 0.09 | 40% | +38% | 0.01 | 49% | 85° | 5 | 8 | 0 |

## classic graphs as DAGs

20 graphs; medians; the heuristic's backward share 0%

| layout | coherence | backward | excess | progress | down_share | drift_deg | crossings | edge_node | overlaps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| graphdraw.directed | 0.80 | 0% | +0% | 0.80 | 100% | 2° | 2 | 4 | 0 |
| graph-draw.directed | 0.78 | 0% | +0% | 0.78 | 100% | 2° | 2 | 6 | 0 |
| dot | 0.73 | 0% | +0% | 0.73 | 100% | 2° | 4 | 0 | 0 |
| graphdraw.directed-light | 0.71 | 0% | +0% | 0.71 | 100% | 3° | 2 | 2 | 0 |
| elk | 0.71 | 0% | +0% | 0.70 | 100% | 3° | 6 | 0 | 0 |
| layered | 0.68 | 0% | +0% | 0.68 | 100% | 1° | 6 | 0 | 0 |
| graph-draw.directed-light | 0.66 | 0% | +0% | 0.66 | 98% | 3° | 1 | 5 | 0 |
| dagre | 0.57 | 0% | +0% | 0.57 | 100% | 3° | 11 | 1 | 0 |
| sfdp-prism | 0.14 | 33% | +33% | 0.03 | 50% | 80° | 0 | 0 | 0 |
| neato-prism | 0.14 | 33% | +33% | -0.01 | 47% | 103° | 0 | 0 | 0 |
| elk.stress | 0.14 | 33% | +33% | 0.01 | 46% | 79° | 0 | 6 | 6 |
| graph-draw | 0.14 | 33% | +33% | 0.07 | 55% | 41° | 0 | 0 | 0 |

## classic graphs with random arcs

20 graphs; medians; the heuristic's backward share 3%

| layout | coherence | backward | excess | progress | down_share | drift_deg | crossings | edge_node | overlaps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dot | 0.68 | 3% | +0% | 0.67 | 97% | 3° | 2 | 0 | 0 |
| elk | 0.61 | 3% | +0% | 0.61 | 97% | 4° | 2 | 0 | 0 |
| layered | 0.59 | 3% | +0% | 0.59 | 97% | 7° | 3 | 0 | 0 |
| graphdraw.directed | 0.57 | 9% | -0% | 0.57 | 85% | 3° | 0 | 2 | 0 |
| graph-draw.directed | 0.56 | 10% | +0% | 0.55 | 83% | 6° | 0 | 5 | 0 |
| dagre | 0.52 | 3% | -0% | 0.51 | 97% | 9° | 4 | 0 | 0 |
| graphdraw.directed-light | 0.51 | 12% | +0% | 0.51 | 83% | 3° | 0 | 1 | 0 |
| graph-draw.directed-light | 0.50 | 12% | +0% | 0.50 | 85% | 6° | 0 | 4 | 0 |
| sfdp-prism | 0.24 | 28% | +21% | 0.08 | 58% | 64° | 0 | 0 | 0 |
| elk.stress | 0.24 | 29% | +22% | -0.03 | 51% | 100° | 0 | 6 | 6 |
| graph-draw | 0.23 | 32% | +25% | 0.11 | 57% | 57° | 0 | 0 | 0 |
| neato-prism | 0.21 | 32% | +22% | 0.00 | 48% | 87° | 0 | 0 | 0 |

## trees, arcs from the centre

40 graphs; medians; the heuristic's backward share 0%

| layout | coherence | backward | excess | progress | down_share | drift_deg | crossings | edge_node | overlaps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| graphdraw.directed | 0.87 | 0% | +0% | 0.87 | 100% | 2° | 0 | 0 | 0 |
| graph-draw.directed | 0.83 | 0% | +0% | 0.83 | 100% | 2° | 0 | 0 | 0 |
| graphdraw.directed-light | 0.83 | 0% | +0% | 0.82 | 100% | 2° | 0 | 0 | 0 |
| dot | 0.83 | 0% | +0% | 0.83 | 100% | 2° | 0 | 0 | 0 |
| graph-draw.directed-light | 0.79 | 0% | +0% | 0.79 | 100% | 2° | 0 | 0 | 0 |
| elk | 0.73 | 0% | +0% | 0.73 | 100% | 0° | 0 | 0 | 0 |
| dagre | 0.72 | 0% | +0% | 0.72 | 100% | 1° | 0 | 0 | 0 |
| layered | 0.72 | 0% | +0% | 0.72 | 100% | 0° | 0 | 0 | 0 |
| graph-draw | 0.13 | 36% | +36% | 0.05 | 56% | 58° | 0 | 0 | 0 |
| sfdp-prism | 0.09 | 37% | +37% | 0.02 | 50% | 78° | 0 | 0 | 0 |
| elk.stress | 0.08 | 38% | +38% | 0.01 | 53% | 81° | 0 | 4 | 8 |
| neato-prism | 0.06 | 38% | +38% | -0.01 | 48% | 109° | 0 | 0 | 0 |

## Mermaid's directed examples

29 graphs; medians; the heuristic's backward share 0%

| layout | coherence | backward | excess | progress | down_share | drift_deg | crossings | edge_node | overlaps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| graph-draw.directed | 0.78 | 0% | -0% | 0.78 | 100% | 1° | 0 | 0 | 0 |
| graph-draw.directed-light | 0.77 | 0% | +0% | 0.77 | 100% | 2° | 0 | 0 | 0 |
| elk | 0.75 | 0% | -0% | 0.75 | 100% | 1° | 0 | 0 | 0 |
| layered | 0.72 | 0% | -0% | 0.71 | 100% | 3° | 0 | 0 | 0 |
| dagre | 0.70 | 0% | -0% | 0.65 | 83% | 4° | 0 | 0 | 0 |
| elk.stress | 0.65 | 0% | +0% | 0.20 | 60% | 75° | 0 | 2 | 2 |
| graph-draw | 0.41 | 17% | +0% | 0.28 | 75% | 42° | 0 | 0 | 0 |

## Agreement between the measures

Spearman correlation over every drawing of the Rome DAGs and Mermaid's examples:

| | coherence | backward | progress | down_share |
|---|---:|---:|---:|---:|
| coherence | 1.00 | -0.77 | 0.96 | 0.71 |
| backward | -0.77 | 1.00 | -0.74 | -0.92 |
| progress | 0.96 | -0.74 | 1.00 | 0.75 |
| down_share | 0.71 | -0.92 | 0.75 | 1.00 |

{"drawings": 2903}
