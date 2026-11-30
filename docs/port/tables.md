
## diagrams, diagram with boxes (285 graphs)

Per-graph means over seeds. Ratio: geometric mean of port / Python over graphs (+1 for
counts), with a bootstrap 95% interval. Better/worse: share of graphs where the port is
better/worse.

| Score | Python median | Port median | Ratio | 95% interval | Better | Worse | Wilcoxon p |
|---|---:|---:|---:|---:|---:|---:|---:|
| crossings | 10.8 | 11.0 | 0.999 | 0.987-1.010 | 33% | 38% | 0.14 |
| stress | 0.102 | 0.101 | 0.995 | 0.986-1.004 | 53% | 47% | 0.56 |
| q_knn | 0.451 | 0.438 | 1.001 | 0.991-1.012 | 49% | 49% | 0.52 |
| area | 6.779 | 6.830 | 0.994 | 0.985-1.003 | 54% | 46% | 0.73 |
| edge_node | 5.0 | 5.2 | 0.997 | 0.979-1.014 | 34% | 35% | 0.88 |
| gap_cv | 0.220 | 0.221 | 1.002 | 0.983-1.021 | 51% | 49% | 0.73 |

Time per layout: Python median 3368.0 ms, port 52.51 ms; the port is 65x faster (median over graphs, range 26-555x).

## diagrams, mindmap with boxes (285 graphs)

Per-graph means over seeds. Ratio: geometric mean of port / Python over graphs (+1 for
counts), with a bootstrap 95% interval. Better/worse: share of graphs where the port is
better/worse.

| Score | Python median | Port median | Ratio | 95% interval | Better | Worse | Wilcoxon p |
|---|---:|---:|---:|---:|---:|---:|---:|
| crossings | 11.4 | 12.6 | 0.998 | 0.983-1.012 | 34% | 38% | 0.19 |
| stress | 0.114 | 0.114 | 0.993 | 0.982-1.003 | 51% | 49% | 0.64 |
| q_knn | 0.421 | 0.414 | 0.997 | 0.989-1.007 | 45% | 52% | 0.66 |
| area | 3.987 | 3.875 | 0.995 | 0.986-1.004 | 53% | 47% | 0.27 |
| edge_node | 10.0 | 9.2 | 1.001 | 0.985-1.016 | 32% | 38% | 0.3 |
| gap_cv | 0.419 | 0.426 | 1.004 | 0.982-1.025 | 47% | 53% | 0.49 |

Time per layout: Python median 4412.4 ms, port 67.98 ms; the port is 67x faster (median over graphs, range 42-629x).

## diagrams, default (285 graphs)

Per-graph means over seeds. Ratio: geometric mean of port / Python over graphs (+1 for
counts), with a bootstrap 95% interval. Better/worse: share of graphs where the port is
better/worse.

| Score | Python median | Port median | Ratio | 95% interval | Better | Worse | Wilcoxon p |
|---|---:|---:|---:|---:|---:|---:|---:|
| crossings | 11.2 | 11.8 | 0.993 | 0.969-1.016 | 37% | 38% | 0.41 |
| stress | 0.115 | 0.116 | 1.001 | 0.991-1.010 | 50% | 47% | 0.98 |
| q_knn | 0.506 | 0.503 | 0.999 | 0.993-1.005 | 42% | 47% | 0.57 |

Time per layout: Python median 74.3 ms, port 0.41 ms; the port is 178x faster (median over graphs, range 7-365x).

## tsnet, default (20 graphs)

Per-graph means over seeds. Ratio: geometric mean of port / Python over graphs (+1 for
counts), with a bootstrap 95% interval. Better/worse: share of graphs where the port is
better/worse.

| Score | Python median | Port median | Ratio | 95% interval | Better | Worse | Wilcoxon p |
|---|---:|---:|---:|---:|---:|---:|---:|
| crossings | 2105.2 | 2056.0 | 1.030 | 0.966-1.129 | 45% | 45% | 0.65 |
| stress | 0.119 | 0.111 | 1.021 | 0.971-1.090 | 50% | 50% | 0.84 |
| nu | 0.589 | 0.586 | 1.000 | 0.983-1.016 | 40% | 60% | 0.73 |
| q_knn | 0.552 | 0.538 | 1.000 | 0.983-1.016 | 60% | 35% | 0.78 |
| edge_cv | 0.502 | 0.504 | 0.999 | 0.988-1.008 | 60% | 40% | 0.87 |

Time per layout: Python median 163.7 ms, port 10.40 ms; the port is 18x faster (median over graphs, range 6-144x).

## tsnet, thesis (20 graphs)

Per-graph means over seeds. Ratio: geometric mean of port / Python over graphs (+1 for
counts), with a bootstrap 95% interval. Better/worse: share of graphs where the port is
better/worse.

| Score | Python median | Port median | Ratio | 95% interval | Better | Worse | Wilcoxon p |
|---|---:|---:|---:|---:|---:|---:|---:|
| crossings | 5349.7 | 5579.8 | 1.012 | 0.968-1.061 | 40% | 50% | 0.65 |
| stress | 0.114 | 0.113 | 0.999 | 0.964-1.036 | 55% | 45% | 0.76 |
| nu | 0.520 | 0.516 | 1.001 | 0.989-1.010 | 65% | 35% | 0.37 |
| q_knn | 0.427 | 0.431 | 0.989 | 0.972-1.004 | 55% | 45% | 0.55 |
| edge_cv | 0.423 | 0.422 | 1.002 | 0.991-1.015 | 45% | 55% | 0.9 |

Time per layout: Python median 199.7 ms, port 11.15 ms; the port is 23x faster (median over graphs, range 7-226x).
