"""Flow: how well a drawing's arcs share a direction, whichever way that is.

A directed graph's edges are read as arcs, tail to head (``edges[k] = (tail, head)``).
The measures don't depend on the drawing's rotation: "down" is a host's convention,
not a property of the drawing.

* **Coherence** R is the length of the mean of the arcs' unit vectors, tail to head,
  from vertex centre to vertex centre:

      R = |(1/m) sum u_k| = (1/m) sum cos(theta_k - theta_bar)

  the mean progress per arc along the drawing's predominant direction theta_bar. R is 1
  when every arc is parallel and points the same way, and 0 when they share no direction.
  A fan of children spread evenly over +-45 degrees under their parent scores about 0.9.
  R rewards steep arcs as well as agreeing ones: in a layered drawing whose arcs all point down,
  slanted arcs still lower it.
* **Backward arcs** measure agreement alone: the share of arcs that don't point forward along
  the drawing's best axis, the direction along which the most arcs point forward (found exactly
  by a sweep over the arcs' angles). Projecting the vertices onto any axis orders them, so the
  backward share is never below a minimum feedback arc set's share. In a DAG it can be 0; with
  cycles some arcs must point back, and the minimum is NP-hard to find. :func:`feedback_arc_set`
  gives Eades, Lin and Smyth's linear-time heuristic (1993) as a reference: the ``backward_arcs``
  metric is the backward share less the heuristic's, zero or negative when a drawing does as
  well as the heuristic.
* **Progress** along a given direction (:func:`progress`) is the same mean cosine against a
  host's direction instead of theta_bar, and **drift** the angle between the two.

Arcs of zero length (loops, coincident vertices) have no direction and are left out.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

import numpy as np

from .registry import Drawing, MetricResult, register_metric


def arc_units(positions: np.ndarray, arcs: np.ndarray) -> np.ndarray:
    """Unit vectors tail to head, ``(k, 2)``, leaving out arcs of zero length."""
    arcs = np.asarray(arcs, dtype=np.int64).reshape(-1, 2)
    pos = np.asarray(positions, dtype=float)
    if pos.ndim != 2 or pos.shape[1] < 2:
        raise ValueError("positions must be (n, 2)")
    d = pos[arcs[:, 1], :2] - pos[arcs[:, 0], :2]
    length = np.hypot(d[:, 0], d[:, 1])
    keep = length > 1e-12 * max(1.0, float(np.abs(pos[:, :2]).max(initial=0.0)))
    return d[keep] / length[keep, None]


@dataclass(frozen=True)
class Flow:
    coherence: float
    """R, the length of the arcs' mean unit vector: 0-1, higher is better."""
    direction: float
    """theta_bar, the predominant direction in radians (atan2 of the mean vector); nan if R = 0."""
    backward: float
    """Share of arcs not pointing forward along the best axis."""
    axis: float
    """The best axis, in radians: the direction along which the most arcs point forward."""
    arcs: int
    """Arcs counted (those of non-zero length)."""


def best_axis(units: np.ndarray, tol: float = 1e-9) -> tuple[int, float]:
    """The most unit vectors that point forward along one axis, and that axis (radians).

    Vectors forward along an axis lie in the open half-circle round it, so this is the largest
    number of angles in an arc shorter than pi: a two-pointer sweep over the sorted angles,
    O(k log k). The axis is the middle of the chosen angles' span.
    """
    k = len(units)
    if not k:
        return 0, math.nan
    phi = np.sort(np.arctan2(units[:, 1], units[:, 0]))
    ext = np.concatenate([phi, phi + math.tau])
    # for each start i, how many angles lie in [phi_i, phi_i + pi)
    ends = np.searchsorted(ext, phi + math.pi - tol, side="left")
    counts = ends - np.arange(k)
    i = int(np.argmax(counts))
    last = ext[ends[i] - 1]
    return int(counts[i]), float(math.remainder((phi[i] + last) / 2, math.tau))


def flow(positions: np.ndarray, arcs: np.ndarray) -> Flow:
    """Coherence, predominant direction, best axis and backward share of the drawn arcs."""
    u = arc_units(positions, arcs)
    if not len(u):
        return Flow(0.0, math.nan, 0.0, math.nan, 0)
    forward, axis = best_axis(u)
    backward = 1.0 - forward / len(u)
    mean = u.mean(axis=0)
    r = float(math.hypot(mean[0], mean[1]))
    if r < 1e-12:
        return Flow(0.0, math.nan, backward, axis, len(u))
    return Flow(r, float(math.atan2(mean[1], mean[0])), backward, axis, len(u))


def progress(positions: np.ndarray, arcs: np.ndarray, direction: float | tuple[float, float]) -> float:
    """Mean cosine between the arcs and a given direction (an angle in radians, or a vector)."""
    if isinstance(direction, tuple):
        dx, dy = direction
        norm = math.hypot(dx, dy)
        d = np.array([dx / norm, dy / norm])
    else:
        d = np.array([math.cos(direction), math.sin(direction)])
    u = arc_units(positions, arcs)
    return float((u @ d).mean()) if len(u) else 0.0


def drift(theta: float, direction: float) -> float:
    """Unsigned angle in radians, 0-pi, between theta_bar and a wanted direction."""
    return float(abs(math.remainder(theta - direction, math.tau)))


def feedback_arc_set(n: int, arcs: np.ndarray) -> np.ndarray:
    """Eades-Lin-Smyth: a vertex order whose backward arcs are a small feedback arc set.

    Returns each vertex's rank (0..n-1). Arcs ``(a, b)`` with ``rank[a] > rank[b]`` are the
    feedback set; removing them leaves a DAG. Sinks go to the end and sources to the front as
    they appear; otherwise the vertex with the largest out-degree less in-degree goes to the
    front. Loops are ignored and repeated arcs count each time. O(m log n).
    """
    arcs = np.asarray(arcs, dtype=np.int64).reshape(-1, 2)
    arcs = arcs[arcs[:, 0] != arcs[:, 1]]
    out_adj: list[list[int]] = [[] for _ in range(n)]
    in_adj: list[list[int]] = [[] for _ in range(n)]
    for a, b in arcs.tolist():
        out_adj[a].append(b)
        in_adj[b].append(a)
    outdeg = [len(x) for x in out_adj]
    indeg = [len(x) for x in in_adj]
    alive = [True] * n
    sinks = [v for v in range(n) if outdeg[v] == 0]
    sources = [v for v in range(n) if outdeg[v] > 0 and indeg[v] == 0]
    heap = [(-(outdeg[v] - indeg[v]), v) for v in range(n)]
    heapq.heapify(heap)
    front: list[int] = []
    back: list[int] = []

    def remove(v: int) -> None:
        alive[v] = False
        for w in out_adj[v]:
            if alive[w]:
                indeg[w] -= 1
                if indeg[w] == 0 and outdeg[w] > 0:
                    sources.append(w)
                heapq.heappush(heap, (-(outdeg[w] - indeg[w]), w))
        for w in in_adj[v]:
            if alive[w]:
                outdeg[w] -= 1
                if outdeg[w] == 0:
                    sinks.append(w)
                heapq.heappush(heap, (-(outdeg[w] - indeg[w]), w))

    left = n
    while left:
        if sinks:
            v = sinks.pop()
            if not alive[v]:
                continue
            back.append(v)
        elif sources:
            v = sources.pop()
            if not alive[v] or outdeg[v] == 0:  # became a sink: handled there
                continue
            front.append(v)
        else:
            key, v = heapq.heappop(heap)
            if not alive[v] or -key != outdeg[v] - indeg[v]:  # stale entry
                continue
            front.append(v)
        remove(v)
        left -= 1
    order = front + back[::-1]
    rank = np.empty(n, dtype=np.int64)
    rank[np.array(order, dtype=np.int64)] = np.arange(n)
    return rank


def feedback_share(n: int, arcs: np.ndarray) -> float:
    """Share of the (non-loop) arcs in :func:`feedback_arc_set`'s feedback set."""
    arcs = np.asarray(arcs, dtype=np.int64).reshape(-1, 2)
    arcs = arcs[arcs[:, 0] != arcs[:, 1]]
    if not len(arcs):
        return 0.0
    rank = feedback_arc_set(n, arcs)
    return float((rank[arcs[:, 0]] > rank[arcs[:, 1]]).mean())


# --------------------------------------------------------------------------- registered metrics


@register_metric(
    "flow",
    "Flow coherence: length of the arcs' mean unit vector, tail to head (0-1, higher is better)",
    lower_is_better=False,
)
def flow_metric(drawing: Drawing) -> MetricResult:
    f = flow(drawing.positions, drawing.edges)
    return MetricResult(
        value=f.coherence,
        details={"direction_deg": math.degrees(f.direction), "backward": f.backward},
    )


@register_metric(
    "backward_arcs",
    "Share of arcs not forward along the best axis, less a feedback-arc-set heuristic's share",
)
def backward_metric(drawing: Drawing) -> MetricResult:
    f = flow(drawing.positions, drawing.edges)
    fas = feedback_share(len(drawing.positions), drawing.edges)
    return MetricResult(value=f.backward - fas, details={"backward": f.backward, "heuristic": fas})
