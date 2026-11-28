"""Layout-quality metrics.

Metrics are registered by name (see :mod:`.registry`). Each module in this
package registers its metrics on import; to add one, write a function
decorated with :func:`register_metric` in a new module and import that module
here.

Currently available:

* ``crossings``: exact edge-crossing count (:mod:`.crossings`)
* ``crossing_points``: distinct crossing points, the thesis's CGAL measure
* ``crossings_estimate``: fast edge-sampled estimate with a standard error
* ``shape_gabriel``, ``shape_rng``, ``shape_emst``, ``shape_knn``: shape-based
  quality (Eades et al. 2017), higher is better (:mod:`.shape`)
* ``stress``: normalised Kamada-Kawai stress
"""

from . import crossings, shape
from .crossings import (
    brute_force_crossings,
    count_crossings,
    crossings_per_segment,
    estimate_crossings,
    numba_available,
)
from .registry import (
    Drawing,
    Metric,
    MetricResult,
    SimpleDrawing,
    available_metrics,
    evaluate,
    format_result,
    get_metric,
    register_metric,
)
from .shape import community_separation, shape_quality, stress

__all__ = [
    "Drawing",
    "Metric",
    "MetricResult",
    "SimpleDrawing",
    "available_metrics",
    "brute_force_crossings",
    "community_separation",
    "count_crossings",
    "crossings",
    "crossings_per_segment",
    "estimate_crossings",
    "evaluate",
    "format_result",
    "get_metric",
    "numba_available",
    "register_metric",
    "shape",
    "shape_quality",
    "stress",
]
