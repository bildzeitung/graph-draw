"""Configuration loading (TOML) for the layout algorithm and the SVG renderer."""

from __future__ import annotations

import json
import math
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

COARSENING_SCHEMES = ("walshaw", "pruned")
MATCHINGS = ("lightest", "shared", "jaccard", "lightest_shared", "lightest_jaccard")
INTERLEVEL_MODES = ("fixed", "vertices", "diameter", "excess")
SAMPLING_SCHEMES = ("all", "cap", "round_robin")
LONG_RANGE_MODES = ("push", "spring")
NEIGHBOURHOOD_MODES = ("off", "shared", "kernel")


@dataclass
class LayoutConfig:
    """Parameters of the elastic multi-scale algorithm (Klein 2009, ch. 3 and 5).

    The defaults are the centroid-free setting from docs/followup/ (centroid 0,
    omega 1.5, pruned coarsening), with omega raised on pruned levels (interlevel_mode
    "excess", docs/omega/), strut factor 32 (docs/clustering/) and leaf discs
    (docs/leafdiscs/). ``layout_preset("thesis")`` gives the thesis defaults.
    """

    # Number of smoothing (Gauss-Seidel) iterations applied to every level (§3.6).
    iterations: int = 20
    # Length L_beta of the struts bracing each edge on the finest graph (§3.1, §3.3).
    edge_strut_length: float = 1.0
    # Length of neighbour-of-neighbour struts, as a multiple of the edge strut length (§3.1, §5.1).
    strut_factor: float = 32.0
    # Centroid repulsion distance L_c, as a multiple of the edge strut length (§3.2, §5.1).
    # 0 turns repulsion off; c_i then sits on the vertex and still counts in deg_H, acting as damping.
    # The default is 0: with omega >= 1.5 the repulsion isn't needed (docs/followup/).
    centroid_factor: float = 0.0
    # Interlevel scale factor omega: strut length on level k is omega**k * L_beta (§3.9).
    interlevel_scale: float = 1.5
    # How omega is chosen per level. "excess" (default): interlevel_scale, raised by
    # (ratio / 2) ** interlevel_exponent where a level shrinks more than matching can, i.e.
    # where pruning collapsed leaves; identical to "fixed" elsewhere (docs/omega/).
    # "fixed": interlevel_scale everywhere (thesis). "vertices" / "diameter": the ratio of
    # vertex counts or graph diameters between levels (§6.1, Hu), raised to
    # interlevel_exponent, ignoring interlevel_scale.
    interlevel_mode: str = "excess"
    interlevel_exponent: float = 1.0
    # Stop coarsening once a graph has fewer than this many vertices (§3.7).
    coarsest_size: int = 5
    # "walshaw" (§3.7) or "pruned": collapse leaves into their neighbours before matching.
    # Pruned is the default: it is identical on graphs without leaves, and keeps trees and
    # stars to a few levels, where omega**levels would otherwise overflow.
    coarsening: str = "pruned"
    # Partner choice in the matching: "lightest" (Walshaw, thesis), or "shared" / "jaccard":
    # the neighbour sharing the most neighbours, then the lightest (4.7.4, docs/neighbourhoods/).
    matching: str = "lightest"
    # Neighbour-of-neighbour struts: "all" (thesis), or Benson's sparsifiers "cap" / "round_robin".
    strut_sampling: str = "all"
    # Sparsifiers keep about max(1, strut_alpha * degree) struts per vertex.
    strut_alpha: float = 1.0
    # Stop a level's Gauss-Seidel iterations once the mean movement per iteration falls
    # below this many edge-strut lengths; 0 runs all `iterations` (thesis §6.1).
    tolerance: float = 0.0
    # Weights of the edge elastics, edge struts and neighbour-of-neighbour struts (Benson, 2020).
    # Thesis: 1, 1, 1. Local Kamada-Kawai: 0, 2, 0.5 with strut_factor 2.
    elastic_weight: float = 1.0
    edge_strut_weight: float = 1.0
    strut_weight: float = 1.0
    # Sampled long-range struts (docs/longrange/): each iteration every vertex draws this many
    # random partners; one at graph distance d >= 3 gets a strut of d / 2 x the
    # neighbour-of-neighbour strut length. 0 turns them off.
    long_range_samples: int = 0
    long_range_weight: float = 1.0
    # "push": the strut only pushes (a repulsion); "spring": it also pulls (sampled stress).
    long_range_mode: str = "push"
    # Pivots for estimating graph distances on levels above 2000 vertices.
    long_range_pivots: int = 16
    # Neighbourhood term (research program 4.8, docs/neighbourhood-term/): elastics between vertices
    # two hops apart, weighted by neighbourhood_weight x (Jaccard of their closed neighbourhoods) **
    # neighbourhood_power. "shared": constant weights; "kernel": divided by 1 + (drawn distance /
    # neighbour-of-neighbour strut length)^2. "off" (default) turns it off. Applied on the finest
    # neighbourhood_levels levels (0: all).
    neighbourhood_mode: str = "off"
    neighbourhood_weight: float = 1.0
    neighbourhood_power: float = 1.0
    neighbourhood_levels: int = 1
    # Leaf discs (docs/leafdiscs/): smooth each level without its leaves, with every hub a disc whose
    # neighbours sit leaf_spacing edge lengths apart on a ring around it; then put the leaves on the rings.
    leaf_discs: bool = True
    leaf_spacing: float = 0.25
    # Twin fans (with leaf discs): degree-2 vertices between the same two hubs are smoothed as one
    # and drawn as a column across the line between the hubs.
    twin_fans: bool = False
    # Thin struts only round hubs (with strut_sampling "all"): a vertex of degree above hub_degree
    # gets a random cycle of hub_struts struts per neighbour instead of all pairs. 0 turns it off.
    hub_degree: int = 0
    hub_struts: int = 4
    # Finest-level stress refinement (research program 4.3, docs/stress/): after the finest level,
    # this many epochs of SGD on all-pairs stress (Zheng, Pawar and Goodman 2019). 0 turns it off.
    stress_epochs: int = 0
    # Initial SGD step. 0: Zheng et al.'s d_max^2, which lays the graph out afresh from the
    # multilevel start; smaller keeps more of the multilevel layout. It falls to 0.1.
    stress_eta_max: float = 0.0
    # Graphs above this many vertices are not refined (all-pairs distances need n^2 memory).
    stress_max_vertices: int = 3000
    # With vertex sizes (layout_graph(..., sizes=...), docs/sized/): push apart any boxes still
    # overlapping after the layout. Without sizes it does nothing.
    overlap_removal: bool = True
    # With vertex sizes: contact struts. Each iteration, boxes closer than contact_gap edge strut
    # lengths that are not joined by an edge get a strut holding them that far apart, with weight
    # contact_weight (0 turns them off).
    contact_gap: float = 2.0
    contact_weight: float = 1.0
    # With vertex sizes: after the finest level, this many more iterations with every edge strut set
    # to the median edge gap drawn, which lengthens short edges to match the rest (5.2.1). 0: off.
    even_edges: int = 0
    # Rounds of that finishing phase: after the first, each edge's target is scaled by median / its gap.
    even_rounds: int = 1
    # Lay out graphs of at most restart_max_vertices vertices this many times from different random
    # starts, keeping the one with the lowest (crossings + 1) x area (5.2.2). 1: once.
    restarts: int = 1
    restart_max_vertices: int = 100
    # Graphs of at most small_vertices vertices use small_strut_factor as their strut factor (5.2.2).
    # 0 turns this off.
    small_vertices: int = 0
    small_strut_factor: float = 4.0
    # Random seed (coarsening order, initial layout). None means nondeterministic.
    seed: int | None = None

    def validate(self) -> None:
        _check_finite(self, "layout")
        if self.iterations < 0:
            raise ValueError("layout.iterations must be >= 0")
        for name in ("edge_strut_length", "strut_factor", "interlevel_scale", "leaf_spacing"):
            if getattr(self, name) <= 0:
                raise ValueError(f"layout.{name} must be > 0")
        if self.centroid_factor < 0:
            raise ValueError("layout.centroid_factor must be >= 0")
        if self.coarsest_size < 2:
            raise ValueError("layout.coarsest_size must be >= 2")
        if self.seed is not None and self.seed < 0:
            raise ValueError("layout.seed must be >= 0")
        if self.strut_sampling not in SAMPLING_SCHEMES:
            raise ValueError(f"layout.strut_sampling must be one of {', '.join(SAMPLING_SCHEMES)}")
        if self.hub_degree < 0:
            raise ValueError("layout.hub_degree must be >= 0")
        if self.hub_struts < 1:
            raise ValueError("layout.hub_struts must be >= 1")
        if self.long_range_samples < 0:
            raise ValueError("layout.long_range_samples must be >= 0")
        if self.even_edges < 0:
            raise ValueError("layout.even_edges must be >= 0")
        if self.small_vertices < 0:
            raise ValueError("layout.small_vertices must be >= 0")
        if self.small_strut_factor <= 0:
            raise ValueError("layout.small_strut_factor must be > 0")
        if self.restarts < 1:
            raise ValueError("layout.restarts must be >= 1")
        if self.restart_max_vertices < 0:
            raise ValueError("layout.restart_max_vertices must be >= 0")
        if self.even_rounds < 1:
            raise ValueError("layout.even_rounds must be >= 1")
        if self.stress_epochs < 0:
            raise ValueError("layout.stress_epochs must be >= 0")
        if self.stress_eta_max < 0:
            raise ValueError("layout.stress_eta_max must be >= 0")
        if self.stress_max_vertices < 0:
            raise ValueError("layout.stress_max_vertices must be >= 0")
        if self.long_range_pivots < 1:
            raise ValueError("layout.long_range_pivots must be >= 1")
        if self.long_range_mode not in LONG_RANGE_MODES:
            raise ValueError(f"layout.long_range_mode must be one of {', '.join(LONG_RANGE_MODES)}")
        if self.neighbourhood_mode not in NEIGHBOURHOOD_MODES:
            raise ValueError(f"layout.neighbourhood_mode must be one of {', '.join(NEIGHBOURHOOD_MODES)}")
        if self.neighbourhood_levels < 0:
            raise ValueError("layout.neighbourhood_levels must be >= 0")
        for name in (
            "strut_alpha",
            "tolerance",
            "elastic_weight",
            "edge_strut_weight",
            "strut_weight",
            "long_range_weight",
            "neighbourhood_weight",
            "neighbourhood_power",
            "contact_gap",
            "contact_weight",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"layout.{name} must be >= 0")
        if self.interlevel_mode not in INTERLEVEL_MODES:
            raise ValueError(f"layout.interlevel_mode must be one of {', '.join(INTERLEVEL_MODES)}")
        if self.interlevel_exponent <= 0:
            raise ValueError("layout.interlevel_exponent must be > 0")
        if self.coarsening not in COARSENING_SCHEMES:
            raise ValueError(f"layout.coarsening must be one of {', '.join(COARSENING_SCHEMES)}")
        if self.matching not in MATCHINGS:
            raise ValueError(f"layout.matching must be one of {', '.join(MATCHINGS)}")


PRESETS: dict[str, dict[str, Any]] = {
    # The current defaults.
    "default": {},
    # The thesis algorithm and its defaults (Klein 2009), as used before Nov 2026;
    # every layout setting is listed so the preset stays fixed if defaults change.
    "thesis": {
        "iterations": 20,
        "edge_strut_length": 1.0,
        "strut_factor": 2.0,
        "centroid_factor": 2.0,
        "interlevel_scale": 1.0,
        "interlevel_mode": "fixed",
        "interlevel_exponent": 1.0,
        "coarsest_size": 5,
        "coarsening": "walshaw",
        "matching": "lightest",
        "strut_sampling": "all",
        "strut_alpha": 1.0,
        "tolerance": 0.0,
        "elastic_weight": 1.0,
        "edge_strut_weight": 1.0,
        "strut_weight": 1.0,
        "long_range_samples": 0,
        "long_range_weight": 1.0,
        "long_range_mode": "push",
        "long_range_pivots": 16,
        "neighbourhood_mode": "off",
        "neighbourhood_weight": 1.0,
        "neighbourhood_power": 1.0,
        "neighbourhood_levels": 1,
        "leaf_discs": False,
        "leaf_spacing": 1.0,
        "twin_fans": False,
        "hub_degree": 0,
        "hub_struts": 4,
        "stress_epochs": 0,
        "stress_eta_max": 0.0,
        "stress_max_vertices": 3000,
        "overlap_removal": True,
        "contact_gap": 2.0,
        "contact_weight": 1.0,
        "even_edges": 0,
        "even_rounds": 1,
        "restarts": 1,
        "restart_max_vertices": 100,
        "small_vertices": 0,
        "small_strut_factor": 4.0,
    },
    # Diagrams with vertex sizes (docs/sized/, docs/sized-followups/): pass sizes in units of the gap
    # wanted between adjacent boxes (or set edge_strut_length to that gap). Short neighbour-of-neighbour
    # struts keep the drawing compact around its boxes, strong edge struts without elastics and two
    # even-edge rounds keep edge gaps even, and contact struts keep boxes off each other and off
    # edges. Leaf discs off: they help trees (mindmaps) but cost crossings on general diagrams.
    # Graphs of up to 100 vertices are laid out 8 times, keeping the best; up to 30 vertices use
    # strut factor 4, which keeps small drawings compact.
    "diagram": {
        "strut_factor": 8.0,
        "elastic_weight": 0.0,
        "edge_strut_weight": 4.0,
        "strut_weight": 0.5,
        "iterations": 50,
        "leaf_discs": False,
        "contact_gap": 2.0,
        "contact_weight": 1.0,
        "even_edges": 20,
        "even_rounds": 2,
        "restarts": 8,
        "restart_max_vertices": 100,
        "small_vertices": 30,
        "small_strut_factor": 4.0,
    },
}


# Trees with vertex sizes, e.g. mindmaps (docs/sized-followups/): the diagram preset with leaf discs,
# which even out leaf edges, and short neighbour-of-neighbour struts at every size, which keep the
# branches close.
PRESETS["mindmap"] = {**PRESETS["diagram"], "leaf_discs": True, "strut_factor": 3.0, "small_vertices": 0}


def layout_preset(name: str, **overrides: Any) -> LayoutConfig:
    """A LayoutConfig from a named preset (default, thesis, diagram, mindmap), with overrides."""
    if name not in PRESETS:
        raise ValueError(f"unknown preset {name!r}; choose from {', '.join(PRESETS)}")
    cfg = LayoutConfig(**{**PRESETS[name], **overrides})
    cfg.validate()
    return cfg


@dataclass
class RenderConfig:
    """SVG output settings."""

    width: float = 800.0
    height: float = 800.0
    margin: float = 20.0
    background: str = "#ffffff"
    node_radius: float = 3.0
    node_fill: str = "#1f77b4"
    node_stroke: str = "#ffffff"
    node_stroke_width: float = 0.5
    edge_stroke: str = "#888888"
    edge_width: float = 1.0
    edge_opacity: float = 0.8
    labels: bool = False
    # GraphML node attribute used as label text; falls back to the node id.
    label_attribute: str = "label"
    font_size: float = 10.0
    font_family: str = "sans-serif"
    label_color: str = "#222222"
    # Vertices with sizes (graph-draw --sizes or --label-boxes) are drawn as boxes in these colours.
    box_fill: str = "#eef3fb"
    box_stroke: str = "#1f77b4"

    def validate(self) -> None:
        _check_finite(self, "render")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("render.width and render.height must be > 0")
        if self.margin < 0 or 2 * self.margin >= min(self.width, self.height):
            raise ValueError("render.margin must be >= 0 and smaller than half the canvas")
        for name in ("node_radius", "node_stroke_width", "edge_width"):
            if getattr(self, name) < 0:
                raise ValueError(f"render.{name} must be >= 0")
        if not 0 <= self.edge_opacity <= 1:
            raise ValueError("render.edge_opacity must be between 0 and 1")
        if self.font_size <= 0:
            raise ValueError("render.font_size must be > 0")


def _check_finite(section: LayoutConfig | RenderConfig, name: str) -> None:
    """Reject nan and inf, which TOML allows but no setting can use."""
    for f in fields(section):
        value = getattr(section, f.name)
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{name}.{f.name} must be a finite number, got {value}")


@dataclass
class Config:
    layout: LayoutConfig = field(default_factory=LayoutConfig)
    render: RenderConfig = field(default_factory=RenderConfig)


def _apply(section_obj: Any, section_name: str, values: dict[str, Any]) -> None:
    known = {f.name: f for f in fields(section_obj)}
    shown = sorted([*known, "preset"]) if section_name == "layout" else sorted(known)
    for key, value in values.items():
        if key not in known:
            raise ValueError(f"unknown key '{key}' in [{section_name}]; valid keys: {', '.join(shown)}")
        current = getattr(section_obj, key)
        # Coerce ints to floats where a float is expected; reject other type mismatches.
        if isinstance(current, bool) or isinstance(value, bool):
            if not isinstance(current, bool):
                expected = "an integer" if current is None else f"of type {type(current).__name__}"
                raise ValueError(f"[{section_name}] {key} must be {expected}, got {value!r}")
            if not isinstance(value, bool):
                raise ValueError(f"[{section_name}] {key} must be true or false")
        elif isinstance(current, float) and isinstance(value, int):
            value = float(value)
        elif current is not None and not isinstance(value, type(current)):
            raise ValueError(
                f"[{section_name}] {key} must be of type {type(current).__name__}, got {value!r}"
            )
        elif current is None and key == "seed" and not isinstance(value, int):
            raise ValueError(f"[{section_name}] seed must be an integer")
        setattr(section_obj, key, value)


def load_config(path: str | Path | None, preset: str | None = None) -> Config:
    """Read a TOML config. Layout settings start from a preset, then the file's [layout] keys apply.

    The preset is ``preset`` if given, else the file's ``[layout] preset`` key, else "default".
    """
    data: dict[str, Any] = {}
    if path is not None:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    for section, values in data.items():
        if not isinstance(values, dict):
            raise ValueError(f"[{section}] must be a table of settings")
    layout_values = dict(data.get("layout", {}))
    file_preset = layout_values.pop("preset", None)
    if file_preset is not None and not isinstance(file_preset, str):
        raise ValueError(f"[layout] preset must be a string, got {file_preset!r}")
    name = preset or file_preset or "default"
    if name not in PRESETS:
        raise ValueError(f"unknown preset {name!r}; choose from {', '.join(PRESETS)}")
    cfg = Config(layout=LayoutConfig(**PRESETS[name]))
    for section, values in data.items():
        if section == "layout":
            _apply(cfg.layout, "layout", layout_values)
        elif section == "render":
            _apply(cfg.render, "render", values)
        else:
            raise ValueError(f"unknown config section [{section}]; expected [layout] or [render]")
    cfg.layout.validate()
    cfg.render.validate()
    return cfg


def _toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        # JSON string escapes (\n, \", \\, \uXXXX, ...) are valid TOML basic-string escapes.
        return json.dumps(value)
    return repr(value)


def config_to_toml(cfg: Config, header: str = "") -> str:
    """Serialise a config so that ``load_config`` reads it back unchanged.

    ``header`` is emitted as ``#`` comment lines at the top. A ``seed`` of
    ``None`` is left out (TOML has no null).
    """
    lines = [f"# {line}".rstrip() for line in header.splitlines()]
    for name, section in (("layout", cfg.layout), ("render", cfg.render)):
        if lines:
            lines.append("")
        lines.append(f"[{name}]")
        for f in fields(section):
            value = getattr(section, f.name)
            if value is not None:
                lines.append(f"{f.name} = {_toml_value(value)}")
    return "\n".join(lines) + "\n"


DEFAULT_CONFIG_TOML = """\
# graph-draw configuration. Every key is optional; defaults are shown.

[layout]
# preset = "thesis"        # start from the thesis defaults (strut 2, centroid 2, omega 1, walshaw)
iterations = 20            # smoothing iterations per level
edge_strut_length = 1.0    # L_beta: strut length along each edge (finest level)
strut_factor = 32.0        # neighbour-of-neighbour strut length, x edge strut length
centroid_factor = 0.0      # centroid repulsion distance L_c, x edge strut length (0: off)
interlevel_scale = 1.5     # omega: strut length on level k is omega^k * L_beta
interlevel_mode = "excess" # raise omega on levels where pruning collapsed leaves; or "fixed" (thesis),
                           # "vertices" / "diameter": omega per level from the level-to-level ratio
interlevel_exponent = 1.0  # excess: omega * (ratio/2)^exponent; vertices, diameter: ratio^exponent
coarsest_size = 5          # stop coarsening below this many vertices
coarsening = "pruned"      # collapse leaves into their neighbours first; or "walshaw" (thesis)
matching = "lightest"      # partner: lightest neighbour (thesis); or "shared" / "jaccard"
strut_sampling = "all"     # or "cap" / "round_robin": keep about strut_alpha x degree struts per vertex
strut_alpha = 1.0
tolerance = 0.0            # > 0: stop a level early once mean movement < tolerance x strut length
elastic_weight = 1.0       # weights of edge elastics, edge struts and neighbour-of-neighbour struts
edge_strut_weight = 1.0
strut_weight = 1.0
long_range_samples = 0     # > 0: random long-range struts per vertex per iteration (repulsion)
long_range_weight = 1.0
long_range_mode = "push"   # or "spring": also pull pairs drawn too far apart
long_range_pivots = 16     # pivots for estimating graph distances on large levels
neighbourhood_mode = "off" # "shared" / "kernel": pull vertices two hops apart together, by shared neighbours
neighbourhood_weight = 1.0
neighbourhood_power = 1.0  # weights are neighbourhood_weight x Jaccard ** power
neighbourhood_levels = 1   # on the finest this many levels (0: all)
leaf_discs = true          # lay hubs and their leaves out as discs (leaves skip smoothing); false: thesis
leaf_spacing = 0.25        # leaf discs: neighbours this many edge lengths apart on a hub's ring
twin_fans = false          # with leaf discs: draw degree-2 vertices between the same two hubs as a column
hub_degree = 0             # > 0: thin struts round vertices of higher degree (all-struts sampling only)
hub_struts = 4             # hub thinning: struts per hub neighbour, in a random cycle
# seed = 42                # set for reproducible layouts

[render]
width = 800
height = 800
margin = 20
background = "#ffffff"
node_radius = 3.0          # 0 hides nodes (useful for very large graphs)
node_fill = "#1f77b4"
node_stroke = "#ffffff"
node_stroke_width = 0.5
edge_stroke = "#888888"
edge_width = 1.0
edge_opacity = 0.8
labels = false
label_attribute = "label"  # GraphML node attribute for labels (falls back to node id)
font_size = 10.0
font_family = "sans-serif"
label_color = "#222222"
box_fill = "#eef3fb"       # vertices with sizes (--sizes, --label-boxes) are drawn as boxes
box_stroke = "#1f77b4"
"""
