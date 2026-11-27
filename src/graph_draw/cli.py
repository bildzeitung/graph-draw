"""graph-draw: GraphML + config -> SVG."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Annotated

import typer
from rich.markup import escape
from rich.table import Table

from ._console import fail, progress_bar, stderr_console, stdout_console
from .config import DEFAULT_CONFIG_TOML, load_config
from .graph import UnsupportedGraphError, layout_graph, load_graphml
from .metrics import MetricResult, available_metrics, evaluate, get_metric
from .svg import render_svg

PROG = "graph-draw"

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
            "-o", "--output", help="Output SVG file (default: input name with .svg; '-' for stdout)."
        ),
    ] = None,
    seed: Annotated[int | None, typer.Option("--seed", help="Random seed (overrides layout.seed).")] = None,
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
    try:
        cfg = load_config(config)
    except (OSError, ValueError) as exc:
        fail(PROG, f"config error: {exc}", 2)
    if seed is not None:
        cfg.layout.seed = seed

    err = stderr_console()

    def note(msg: str) -> None:
        if verbose:
            err.print(f"[dim]{escape(msg)}[/]", soft_wrap=True)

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
            fail(PROG, f"cannot read {input}: {exc}", 1)

        stage("Laying out")
        t0 = time.perf_counter()
        try:
            drawing = layout_graph(
                g,
                cfg.layout,
                label_attribute=cfg.render.label_attribute,
                progress=note,
                on_work=lambda done, total: bar.update(task, completed=done, total=total),
            )
        except UnsupportedGraphError as exc:
            fail(PROG, f"{input}: {exc}", 1)
        note(f"layout took {time.perf_counter() - t0:.2f}s")

        results = {}
        if metric_names:
            stage(f"Measuring {', '.join(metric_names)}")
            t0 = time.perf_counter()
            results = evaluate(drawing, metric_names)
            note(f"metrics took {time.perf_counter() - t0:.2f}s")

        stage("Writing SVG")
        svg = render_svg(drawing, cfg.render)

    if output == "-":
        sys.stdout.write(svg)
    else:
        out = Path(output) if output else input.with_suffix(".svg")
        out.write_text(svg, encoding="utf-8")
        note(f"wrote {out}")
    if results:
        err.print(metrics_table(results))


if __name__ == "__main__":
    app()
