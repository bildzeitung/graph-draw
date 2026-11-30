"""graph-draw: GraphML + config -> SVG, or an interactive HTML viewer (2D or 3D)."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import networkx as nx
import numpy as np
import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from ._console import fail, progress_bar, stderr_console, stdout_console
from .algorithm import LayoutError
from .algorithm.multiscale import principal_projection
from .config import DEFAULT_CONFIG_TOML, Config, RenderConfig, load_config
from .graph import LaidOutGraph, UnsupportedGraphError, layout_graph, load_graphml
from .html import render_html
from .metrics import MetricResult, available_metrics, evaluate, get_metric
from .svg import render_svg

PROG = "graph-draw"
FORMATS = ("svg", "html")
PLANAR_METRICS = ("crossings", "crossing_points", "crossings_estimate")  # need a 2D drawing

app = typer.Typer(add_completion=False, rich_markup_mode="rich")


def metrics_table(results: dict[str, MetricResult]) -> Table:
    table = Table(title="Layout metrics", title_justify="left", header_style="bold")
    table.add_column("metric")
    table.add_column("value", justify="right")
    table.add_column("± stderr", justify="right")
    table.add_column("details")
    for name, r in results.items():
        value = f"{int(r.value):,}" if float(r.value).is_integer() else f"{r.value:,.6g}"
        err = "" if r.stderr is None else f"{r.stderr:,.4g}"
        details = ", ".join(f"{k} {v:.4g}" for k, v in r.details.items())
        table.add_row(name, value, err, details)
    return table


def list_metrics_table() -> Table:
    table = Table(header_style="bold")
    table.add_column("metric")
    table.add_column("better", justify="center")
    table.add_column("description")
    for m in available_metrics():
        table.add_row(m.name, "lower" if m.lower_is_better else "higher", m.description)
    return table


@app.command(
    help="Lay out a connected, undirected GraphML graph with the elastic-based multi-scale "
    "algorithm (Klein, 2009) and write it as SVG.",
    epilog="Exit codes: 0 success, 1 unreadable or unsupported graph, 2 bad config or arguments.",
)
def main(
    input: Annotated[Path | None, typer.Argument(help="Input GraphML file.", show_default=False)] = None,
    config: Annotated[
        Path | None,
        typer.Option("-c", "--config", help="TOML config file with [layout] and [render] sections."),
    ] = None,
    output: Annotated[
        str | None,
        typer.Option(
            "-o",
            "--output",
            help="Output file, .svg or .html (default: input name with the format's suffix; '-' for stdout).",
        ),
    ] = None,
    output_format: Annotated[
        str | None,
        typer.Option(
            "-f",
            "--format",
            help="svg, or html: an interactive viewer (drag, zoom; rotate in 3D). "
            "Default: from the output suffix, else svg for 2D and html for 3D.",
        ),
    ] = None,
    dimensions: Annotated[
        int,
        typer.Option(
            "-d",
            "--dimensions",
            min=2,
            max=3,
            help="Lay out in 2 or 3 dimensions. An SVG of a 3D layout shows its two principal axes.",
        ),
    ] = 2,
    preset: Annotated[
        str | None,
        typer.Option(
            "--preset",
            help="Start [layout] from a preset: 'default', 'thesis' (the thesis defaults), "
            "'diagram' or 'mindmap' (for boxes). Overrides the config file's preset key.",
        ),
    ] = None,
    sizes: Annotated[
        str | None,
        typer.Option(
            "--sizes",
            metavar="W,H",
            help="Draw vertices as boxes, sized by these two numeric GraphML node attributes "
            "(e.g. width,height), in the same units as --gap. Implies --preset diagram "
            "unless a preset or config file is given.",
        ),
    ] = None,
    label_boxes: Annotated[
        bool,
        typer.Option(
            "--label-boxes",
            help="Draw vertices as boxes sized to fit their labels at render.font_size (points). "
            "Implies --preset diagram unless a preset or config file is given.",
        ),
    ] = False,
    gap: Annotated[
        float | None,
        typer.Option(
            "--gap",
            min=0.0,
            help="With boxes: the space between adjacent boxes, in box units "
            "(default: 2 x render.font_size).",
        ),
    ] = None,
    seed: Annotated[
        int | None, typer.Option("--seed", min=0, help="Random seed (overrides layout.seed).")
    ] = None,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Print progress details to stderr.")
    ] = False,
    metrics: Annotated[
        str | None,
        typer.Option(
            "-m",
            "--metrics",
            metavar="NAMES",
            help="Comma-separated layout metrics to compute, e.g. crossings.",
        ),
    ] = None,
    list_metrics: Annotated[
        bool, typer.Option("--list-metrics", help="List the available metrics and exit.")
    ] = False,
    print_default_config: Annotated[
        bool, typer.Option("--print-default-config", help="Print a commented default config and exit.")
    ] = False,
) -> None:
    if print_default_config:
        sys.stdout.write(DEFAULT_CONFIG_TOML)
        return
    if list_metrics:
        stdout_console().print(list_metrics_table())
        return
    if input is None:
        fail(PROG, "the input GraphML file is required (see --help)", 2)

    metric_names = [n.strip() for n in metrics.split(",") if n.strip()] if metrics else []
    for name in metric_names:
        try:
            get_metric(name)
        except KeyError as exc:
            fail(PROG, exc.args[0], 2)
        if dimensions == 3 and name in PLANAR_METRICS:
            fail(PROG, f"metric {name!r} needs a 2D layout; drop it or use --dimensions 2", 2)
    fmt = output_format
    if fmt is None and output not in (None, "-"):
        suffix = Path(output).suffix.lower().lstrip(".")
        fmt = suffix if suffix in FORMATS else None
    if fmt is None:
        fmt = "html" if dimensions == 3 else "svg"
    if fmt not in FORMATS:
        fail(PROG, f"--format must be one of {', '.join(FORMATS)}, not {fmt!r}", 2)
    boxed = sizes is not None or label_boxes
    if sizes is not None and label_boxes:
        fail(PROG, "use --sizes or --label-boxes, not both", 2)
    if boxed and dimensions != 2:
        fail(PROG, "boxes (--sizes, --label-boxes) need a 2D layout", 2)
    if boxed and fmt != "svg":
        fail(PROG, "boxes (--sizes, --label-boxes) are drawn in SVG only", 2)
    size_attrs: tuple[str, str] | None = None
    if sizes is not None:
        parts = [a.strip() for a in sizes.split(",")]
        if len(parts) != 2 or not all(parts):
            fail(PROG, f"--sizes takes two attribute names, e.g. width,height, not {sizes!r}", 2)
        size_attrs = (parts[0], parts[1])
    if boxed and preset is None and config is None:
        preset = "diagram"
    try:
        cfg = load_config(config, preset)
    except (OSError, ValueError) as exc:
        fail(PROG, f"config error: {exc}", 2)
    if seed is not None:
        cfg.layout.seed = seed
        try:
            cfg.layout.validate()
        except ValueError as exc:
            fail(PROG, f"--seed: {exc}", 2)

    err = stderr_console()

    def note(msg: str) -> None:
        if verbose:
            err.print(f"[dim]{escape(msg)}[/]", soft_wrap=True)

    try:
        if boxed:
            cfg.render.labels = True  # boxes are drawn for their labels
        boxes = Boxes(size_attrs, label_boxes, gap) if boxed else None
        results, text = _run(input, cfg, metric_names, err, note, dimensions, fmt, boxes)
    except _Failure as f:
        # Reported only after the transient progress display has closed, so it can't erase the message.
        fail(PROG, f.message, f.code)

    if output == "-":
        sys.stdout.write(text)
    else:
        out = Path(output) if output else input.with_suffix(f".{fmt}")
        out.write_text(text, encoding="utf-8")
        note(f"wrote {out}")
    if results:
        err.print(metrics_table(results))


@dataclass
class Boxes:
    """How to size vertex boxes: from two GraphML attributes, or from the labels."""

    attributes: tuple[str, str] | None
    from_labels: bool
    gap: float | None

    def sizes(self, g: nx.Graph, render: RenderConfig) -> np.ndarray:
        """Box width and height per vertex, in node order, in box units (points for labels)."""
        if self.attributes is not None:
            out = []
            for v in g.nodes:
                try:
                    out.append([float(g.nodes[v][a]) for a in self.attributes])
                except KeyError as exc:
                    raise _Failure(f"vertex {v!r} has no attribute {exc.args[0]!r} (--sizes)", 1) from exc
                except (TypeError, ValueError) as exc:
                    raise _Failure(f"vertex {v!r}: --sizes attributes must be numbers", 1) from exc
            box = np.array(out, dtype=np.float64)
            if (box < 0).any() or not np.isfinite(box).all():
                raise _Failure("--sizes attributes must be finite and non-negative", 1)
            return box
        f = render.font_size
        labels = [str(g.nodes[v].get(render.label_attribute, v)) for v in g.nodes]
        # About 0.6 em per character in a sans-serif font, with an em of padding.
        return np.array([[0.6 * f * len(t) + f, 2.0 * f] for t in labels], dtype=np.float64)

    def spacing(self, render: RenderConfig) -> float:
        return self.gap if self.gap is not None and self.gap > 0 else 2.0 * render.font_size


class _Failure(Exception):
    def __init__(self, message: str, code: int) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def _run(
    input: Path,
    cfg: Config,
    metric_names: list[str],
    err: Console,
    note: Callable[[str], None],
    dimensions: int = 2,
    fmt: str = "svg",
    boxes: Boxes | None = None,
) -> tuple[dict[str, MetricResult], str]:
    """Read, lay out, measure and render under a progress display. Raises _Failure on bad input."""
    with progress_bar(err, counts=False) as bar:
        task = bar.add_task(f"Reading {input.name}", total=None)

        def stage(description: str) -> None:
            # A fresh task per stage: Rich's update(total=None) keeps the old total.
            nonlocal task
            bar.remove_task(task)
            task = bar.add_task(description, total=None)

        try:
            g = load_graphml(input)
        except Exception as exc:  # networkx raises a variety of parse errors
            raise _Failure(f"cannot read {input}: {exc}", 1) from exc

        stage("Laying out")
        t0 = time.perf_counter()
        # Boxes are laid out in units of the gap between them (edge_strut_length), then scaled back.
        unit = boxes.spacing(cfg.render) if boxes is not None else 1.0
        box = boxes.sizes(g, cfg.render) / unit if boxes is not None else None
        try:
            drawing = layout_graph(
                g,
                cfg.layout,
                label_attribute=cfg.render.label_attribute,
                progress=note,
                on_work=lambda done, total: bar.update(task, completed=done, total=total),
                dimensions=dimensions,
                sizes=box,
            )
        except (UnsupportedGraphError, LayoutError) as exc:
            raise _Failure(f"{input}: {exc}", 1) from exc
        if box is not None:
            drawing.positions = drawing.positions * unit
            drawing.sizes = box * unit
        note(f"layout took {time.perf_counter() - t0:.2f}s")

        results: dict[str, MetricResult] = {}
        if metric_names:
            stage(f"Measuring {', '.join(metric_names)}")
            t0 = time.perf_counter()
            results = evaluate(drawing, metric_names)
            note(f"metrics took {time.perf_counter() - t0:.2f}s")

        stage(f"Writing {fmt.upper()}")
        if fmt == "html":
            text = render_html(drawing, cfg.render, title=input.stem)
        else:
            if drawing.positions.shape[1] > 2:
                flat = principal_projection(drawing.positions, 2)
                drawing = LaidOutGraph(drawing.node_ids, drawing.labels, drawing.edges, flat)
            text = render_svg(drawing, cfg.render)
    return results, text


if __name__ == "__main__":
    app()
