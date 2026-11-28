"""Elastic-based multi-scale graph layout.

Implements the algorithm from D. M. Klein, "Elastic-Based Multi-Scale Graph
Drawing", MSc thesis, Lakehead University, 2009 (chapter 3). One module per
part of the algorithm:

* :mod:`.smoothing`: zero-length elastics, fixed-length struts along edges and
  between neighbours-of-neighbours, centroid repulsion vertices, and the
  Gauss-Seidel smoothing iteration (§3.1-3.6)
* :mod:`.coarsening`: Walshaw / Hendrickson-Leland matching (§3.7)
* :mod:`.interpolation`: averaging interpolation between levels (§3.8)
* :mod:`.multiscale`: the multi-scale driver and interlevel scale factor (§3.8-3.9)

Everything here operates on one simple, connected graph whose vertices are
numbered 0..n-1 and whose edges are given as an ``(m, 2)`` integer array, each
undirected edge listed once with no self-loops. :func:`graph_draw.graph.check_supported`
guarantees this for input graphs; coarsening preserves it for coarse graphs.
"""

from .multiscale import (
    IterationObserver,
    IterationSchedule,
    LayoutError,
    ProgressFn,
    WorkFn,
    layout_connected,
)

__all__ = [
    "IterationObserver",
    "IterationSchedule",
    "LayoutError",
    "ProgressFn",
    "WorkFn",
    "layout_connected",
]
