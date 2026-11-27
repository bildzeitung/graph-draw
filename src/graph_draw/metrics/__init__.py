"""Layout-quality metrics.

Metrics are registered by name (see :mod:`.registry`). Each module in this
package registers its metrics on import; to add one, write a function
decorated with :func:`register_metric` in a new module and import that module
here.

Currently available:

* ``crossings``: exact edge-crossing count (:mod:`.crossings`)
* ``crossing_points``: distinct crossing points, the thesis's CGAL measure
* ``crossings_estimate``: fast edge-sampled estimate with a standard error
"""

from . import crossings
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

__all__ = [
    "Drawing",
    "Metric",
    "MetricResult",
    "SimpleDrawing",
    "available_metrics",
    "brute_force_crossings",
    "count_crossings",
    "crossings",
    "crossings_per_segment",
    "estimate_crossings",
    "evaluate",
    "format_result",
    "get_metric",
    "numba_available",
    "register_metric",
]
