"""Elastic-based multi-scale graph drawing: GraphML in, SVG out.

The layout algorithm is from D. M. Klein, "Elastic-Based Multi-Scale Graph
Drawing", MSc thesis, Lakehead University, 2009.

Typical use::

    from graph_draw import load_config, load_graphml, layout_graph, render_svg

    cfg = load_config("config.toml")
    drawing = layout_graph(load_graphml("graph.graphml"), cfg.layout)
    svg = render_svg(drawing, cfg.render)
"""

from importlib.metadata import PackageNotFoundError, version

from .algorithm import LayoutError
from .config import PRESETS, Config, LayoutConfig, RenderConfig, layout_preset, load_config
from .graph import LaidOutGraph, UnsupportedGraphError, check_supported, layout_graph, load_graphml
from .svg import render_svg

try:
    __version__ = version("graph-draw")
except PackageNotFoundError:  # running from a source tree without installing
    __version__ = "0.0.0"

__all__ = [
    "PRESETS",
    "Config",
    "LaidOutGraph",
    "LayoutConfig",
    "LayoutError",
    "RenderConfig",
    "UnsupportedGraphError",
    "__version__",
    "check_supported",
    "layout_graph",
    "layout_preset",
    "load_config",
    "load_graphml",
    "render_svg",
]
