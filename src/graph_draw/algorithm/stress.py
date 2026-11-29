"""Finest-level stress refinement (research program 4.3).

After the finest level is smoothed, a few epochs of stochastic gradient descent
on all-pairs stress (Zheng, Pawar and Goodman, "Graph Drawing by Stochastic
Gradient Descent", IEEE TVCG 2019):

    stress = sum over pairs i < j of w_ij (|p_i - p_j| - d_ij)^2,   w_ij = d_ij^-2

with d_ij the graph distance. Each epoch visits every pair once, in random
order, and moves both ends towards distance d_ij by a fraction
mu = min(w_ij eta, 1) of the error. The step eta falls exponentially from
eta_max to eta_min = 0.1 over the epochs. Zheng et al. start at
eta_max = d_max^2 (so mu = 1 for every pair at first), which lays the graph
out afresh. A smaller eta_max keeps more of the multilevel layout.

The drawing is first scaled to best fit the graph distances, and the result
is scaled back, so the refinement doesn't change the drawing's size.

All-pairs distances take n^2 memory, so graphs above ``max_vertices`` are left
as they are.

The loop is compiled with Numba when it is installed (``_stress_numba``); the
Python version below is the reference, and both take the pair order from the
caller, so they agree to rounding.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.sparse.csgraph import shortest_path

from .graph_ops import adjacency_matrix

ETA_MIN = 0.1


def schedule(epochs: int, eta_max: float, d_max: float) -> np.ndarray:
    """Step size per epoch: exponential from eta_max (0: d_max^2) down to ETA_MIN."""
    top = d_max * d_max if eta_max <= 0 else eta_max
    top = max(top, ETA_MIN)
    if epochs == 1:
        return np.array([top])
    rate = math.log(top / ETA_MIN) / (epochs - 1)
    return np.asarray(top * np.exp(-rate * np.arange(epochs)))


def epoch(pos: np.ndarray, i: np.ndarray, j: np.ndarray, d: np.ndarray, w: np.ndarray, eta: float,
          order: np.ndarray) -> None:  # fmt: skip
    """One SGD epoch over the pairs in ``order``, updating ``pos`` in place (reference version)."""
    for k in order:
        a, b = i[k], j[k]
        diff = pos[a] - pos[b]
        mag = math.sqrt(float(diff @ diff))
        if mag < 1e-12:
            continue
        mu = min(w[k] * eta, 1.0)
        r = mu * (mag - d[k]) / (2.0 * mag)
        pos[a] -= r * diff
        pos[b] += r * diff


def refine(
    pos: np.ndarray,
    n: int,
    edges: np.ndarray,
    epochs: int,
    eta_max: float,
    rng: np.random.Generator,
    max_vertices: int,
) -> np.ndarray:
    """``pos`` after ``epochs`` epochs of stress SGD, at its original scale."""
    if epochs <= 0 or n < 3 or n > max_vertices:
        return pos
    dist = shortest_path(adjacency_matrix(n, edges), unweighted=True, directed=False)
    i, j = np.triu_indices(n, k=1)
    d = dist[i, j]
    w = d**-2.0
    p = np.array(pos, dtype=np.float64)
    e = np.linalg.norm(p[i] - p[j], axis=1)
    scale = float((w * d * e).sum() / max(float((w * e * e).sum()), 1e-300))
    p *= scale
    kernels = _kernels()
    for eta in schedule(epochs, eta_max, float(d.max())):
        order = rng.permutation(len(d))
        if kernels is not None:
            kernels.epoch(p, i, j, d, w, float(eta), order)
        else:
            epoch(p, i, j, d, w, float(eta), order)
    out: np.ndarray = p / scale
    return out


def _kernels() -> Any:
    """The compiled kernel module, or None without Numba."""
    try:
        from . import _stress_numba
    except ImportError:
        return None
    return _stress_numba
