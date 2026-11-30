"""A neighbourhood term (research program 4.8).

The struts aim for even edge lengths, so a dense group is spread out like a
mesh, and its vertices' 2-hop neighbourhoods overlap in the drawing with other
vertices' (docs/neighbourhoods/). tsNET keeps neighbourhoods because its
objective pulls vertices near in the graph together. This term does the same
inside graph-draw's model: an elastic, of zero rest length, between every two
vertices that share a neighbour but are not adjacent, weighted by how much of
their neighbourhoods they share.

The share is the Jaccard index of the closed neighbourhoods,
J_ij = |N[i] & N[j]| / |N[i] | N[j]|. It is high inside dense groups (about 2/3
in a 10-clique) and low on meshes (1/9 to 1/4 on a square grid), so the term
pulls groups together and leaves meshes nearly alone. It is raised to
``power`` to sharpen that difference.

* ``shared``: the elastic's weight is weight x J_ij^power.
* ``kernel``: the weight is also divided by 1 + (e_ij / L)^2, e_ij being the
  pair's drawn distance and L the neighbour-of-neighbour strut length, the
  distance the struts hold two-hop pairs at: a Student-t kernel, as in t-SNE.
  Pairs drawn close are pulled hard and pairs drawn far apart are let go, so
  groups pack tightly without dragging along vertices the struts have already
  placed elsewhere.

Like long-range struts, the term enters each Gauss-Seidel iteration as
endpoints on the right-hand side (here the partner's current position) and
weights on the diagonal.
"""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp

from .graph_ops import adjacency_matrix

NEIGHBOURHOOD_MODES = ("off", "shared", "kernel")


class Neighbourhood:
    """The neighbourhood elastics of one level: pairs two hops apart and their weights."""

    def __init__(self, n: int, edges: np.ndarray, weight: float, mode: str, power: float = 1.0) -> None:
        if mode not in NEIGHBOURHOOD_MODES or mode == "off":
            raise ValueError(f"neighbourhood mode must be one of {', '.join(NEIGHBOURHOOD_MODES[1:])}")
        self.n, self.mode = n, mode
        a = adjacency_matrix(n, edges)
        a.data[:] = 1.0
        common = sp.triu(a @ a, k=1).tocoo()
        i, j, shared = common.row, common.col, common.data
        adjacent = np.asarray(a[i, j]).ravel() > 0
        keep = ~adjacent & (shared > 0)
        i, j, shared = i[keep], j[keep], shared[keep]
        degree = np.asarray(a.sum(axis=1)).ravel()
        jaccard = shared / (degree[i] + degree[j] + 2.0 - shared)
        self.i, self.j = i.astype(np.int64), j.astype(np.int64)
        self.base = weight * jaccard**power

    def __len__(self) -> int:
        return len(self.i)

    def terms(self, pos: np.ndarray, scale: float) -> tuple[np.ndarray, np.ndarray]:
        """This iteration's elastics, as (weighted endpoint sum, total weight) per vertex.
        ``scale`` is the kernel's length (the neighbour-of-neighbour strut length)."""
        i, j, w = self.i, self.j, self.base
        if self.mode == "kernel":
            diff = pos[i] - pos[j]
            w = w / (1.0 + (diff * diff).sum(axis=1) / (scale * scale))
        n = self.n
        total = np.zeros_like(pos)
        for k in range(pos.shape[1]):
            total[:, k] = np.bincount(i, weights=w * pos[j, k], minlength=n) + np.bincount(
                j, weights=w * pos[i, k], minlength=n
            )
        count = np.bincount(i, weights=w, minlength=n) + np.bincount(j, weights=w, minlength=n)
        return total, count
