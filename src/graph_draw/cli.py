"""graph-draw: GraphML + config -> SVG, or an interactive HTML viewer (2D or 3D)."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from ._console import fail, progress_bar, stderr_console, stdout_console
from .algorithm import LayoutError
from .algorithm.multiscale import principal_projection
from .config import DEFAULT_CONFIG_TOML, Config, load_config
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
            help="Start [layout] from a preset: 'default' or 'thesis' (the thesis defaults). "
            "Overrides the config file's preset key.",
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
        results, text = _run(input, cfg, metric_names, err, note, dimensions, fmt)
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
        try:
            drawing = layout_graph(
                g,
                cfg.layout,
                label_attribute=cfg.render.label_attribute,
                progress=note,
                on_work=lambda done, total: bar.update(task, completed=done, total=total),
                dimensions=dimensions,
            )
        except (UnsupportedGraphError, LayoutError) as exc:
            raise _Failure(f"{input}: {exc}", 1) from exc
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
