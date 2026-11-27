"""A registry of layout-quality metrics.

A metric is a function that takes a :class:`Drawing` (vertex positions plus
edges) and keyword options, and returns a :class:`MetricResult`. Register one
with the decorator::

    @register_metric("edge_length_cv", "Coefficient of variation of edge lengths")
    def edge_length_cv(drawing: Drawing, **options: object) -> MetricResult:
        ...

and it becomes available by name to :func:`evaluate`, the ``--metrics`` option
of ``graph-draw`` and the ``graph-draw-tune`` objective.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np


class Drawing(Protocol):
    """Anything with vertex positions and an edge list, e.g. ``LaidOutGraph``."""

    @property
    def positions(self) -> np.ndarray:
        """``(n, 2)`` float vertex positions."""
        ...

    @property
    def edges(self) -> np.ndarray:
        """``(m, 2)`` int edges, indices into ``positions``."""
        ...


@dataclass(frozen=True)
class SimpleDrawing:
    """A minimal :class:`Drawing`, for metrics on raw arrays."""

    positions: np.ndarray
    edges: np.ndarray


@dataclass(frozen=True)
class MetricResult:
    value: float
    """The metric's value."""
    stderr: float | None = None
    """Standard error, for metrics that are estimates; ``None`` when exact."""
    details: Mapping[str, float] = field(default_factory=dict)
    """Extra named quantities, e.g. a normalised form of the value."""


MetricFn = Callable[..., MetricResult]


@dataclass(frozen=True)
class Metric:
    name: str
    description: str
    lower_is_better: bool
    fn: MetricFn

    def __call__(self, drawing: Drawing, **options: Any) -> MetricResult:
        return self.fn(drawing, **options)


_REGISTRY: dict[str, Metric] = {}


def register_metric(
    name: str, description: str, *, lower_is_better: bool = True
) -> Callable[[MetricFn], MetricFn]:
    """Decorator that registers a metric function under ``name``."""

    def decorate(fn: MetricFn) -> MetricFn:
        if name in _REGISTRY:
            raise ValueError(f"metric {name!r} is already registered")
        _REGISTRY[name] = Metric(name, description, lower_is_better, fn)
        return fn

    return decorate


def get_metric(name: str) -> Metric:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown metric {name!r}; available: {', '.join(sorted(_REGISTRY))}") from None


def available_metrics() -> list[Metric]:
    return [_REGISTRY[k] for k in sorted(_REGISTRY)]


def evaluate(
    drawing: Drawing,
    names: Iterable[str],
    options: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, MetricResult]:
    """Compute several metrics. ``options`` maps a metric name to its keyword options."""
    options = options or {}
    return {name: get_metric(name)(drawing, **options.get(name, {})) for name in names}


def format_result(name: str, result: MetricResult) -> str:
    """One-line human-readable form, e.g. ``crossings = 245  (per_edge 0.05)``."""
    value = f"{result.value:.6g}" if not float(result.value).is_integer() else f"{int(result.value)}"
    text = f"{name} = {value}"
    if result.stderr is not None:
        text += f" ± {result.stderr:.4g}"
    if result.details:
        text += "  (" + ", ".join(f"{k} {v:.4g}" for k, v in result.details.items()) + ")"
    return text
