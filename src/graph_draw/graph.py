"""GraphML loading and whole-graph layout.

Only simple (no self-loops, no duplicate edges), undirected, connected graphs
are supported (thesis §1.1). They are rejected here so that the layout code
never has to handle them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np

from .algorithm import ProgressFn, WorkFn, layout_connected
from .config import LayoutConfig


class UnsupportedGraphError(ValueError):
    """The input graph is not a connected, undirected graph."""


@dataclass
class LaidOutGraph:
    node_ids: list[str]
    labels: list[str]
    edges: np.ndarray  # (m, 2) indices into node_ids
    positions: np.ndarray  # (n, 2), or (n, dimensions)
    sizes: np.ndarray | None = None  # (n, dimensions) box extents in layout units, if laid out with sizes


def load_graphml(path: str | Path) -> nx.Graph:
    return nx.read_graphml(path)


def check_supported(g: nx.Graph) -> None:
    if g.is_directed():
        raise UnsupportedGraphError(
            'directed graphs are not supported; set edgedefault="undirected" in the GraphML file'
        )
    if g.number_of_nodes() == 0:
        raise UnsupportedGraphError("the graph has no vertices")
    loops = list(nx.selfloop_edges(g))
    if loops:
        raise UnsupportedGraphError(
            f"self-loops are not supported; found {len(loops)}, e.g. on vertex {loops[0][0]!r}"
        )
    if g.is_multigraph():
        parallel = [(u, v) for u, v in g.edges() if g.number_of_edges(u, v) > 1]
        if parallel:
            u, v = parallel[0]
            raise UnsupportedGraphError(
                f"duplicate edges are not supported; e.g. {u!r} -- {v!r} appears "
                f"{g.number_of_edges(u, v)} times"
            )
    if not nx.is_connected(g):
        k = nx.number_connected_components(g)
        raise UnsupportedGraphError(f"the graph must be connected; it has {k} components")


def layout_graph(
    g: nx.Graph,
    cfg: LayoutConfig,
    label_attribute: str = "label",
    progress: ProgressFn | None = None,
    on_work: WorkFn | None = None,
    dimensions: int = 2,
    flatten_levels: int = 0,
    sizes: np.ndarray | Mapping[Any, Sequence[float]] | None = None,
) -> LaidOutGraph:
    """Lay out ``g``. ``sizes`` gives each vertex's box (extent along each axis), as an array in
    node order or a dict keyed by node, and makes the layout size-aware (docs/sized/)."""
    check_supported(g)
    rng = np.random.default_rng(cfg.seed)
    node_ids = [str(v) for v in g.nodes]
    index = {v: i for i, v in enumerate(g.nodes)}
    labels = [str(g.nodes[v].get(label_attribute, v)) for v in g.nodes]

    edges = np.array([(index[u], index[v]) for u, v in g.edges()], dtype=np.int64).reshape(-1, 2)
    if progress:
        progress(f"{len(node_ids)} vertices, {len(edges)} edges")

    if isinstance(sizes, Mapping):
        sizes = np.array([sizes[v] for v in g.nodes], dtype=np.float64)
    positions = layout_connected(
        len(node_ids),
        edges,
        cfg,
        rng,
        progress,
        on_work,
        dimensions=dimensions,
        flatten_levels=flatten_levels,
        sizes=sizes,
    )
    return LaidOutGraph(node_ids=node_ids, labels=labels, edges=edges, positions=positions, sizes=sizes)
