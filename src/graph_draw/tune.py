"""graph-draw-tune: grid search over layout parameters, scored by a layout metric.

Reproduces the parameter study of thesis chapter 5: every combination of the
swept ``[layout]`` parameters is laid out with several seeds, scored with a
registered metric (edge crossings by default), and summarised by its mean
over the seeds.

    graph-draw-tune samples/graphs/sierpinski_3282.graphml \\
        -p strut_factor=1,2,4,8,16,32 -p centroid_factor=1,2,4,8,16,32 \\
        --seeds 5 --csv runs.csv --best best.toml --heatmap heatmap.svg

Without ``-p`` options the sweep is strut factor x centroid factor over
1, 2, 4, 8, 16, 32 with 20 iterations, the grid behind Figs. 5.1-5.4.
"""

from __future__ import annotations

import csv
import itertools
import math
import os
import statistics
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import nullcontext
from dataclasses import asdict, dataclass, fields, replace
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any
from xml.sax.saxutils import escape as xml_escape

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from ._console import fail, progress_bar, stderr_console, stdout_console
from .algorithm import LayoutError
from .config import Config, LayoutConfig, config_to_toml, load_config
from .graph import UnsupportedGraphError, check_supported, layout_graph, load_graphml
from .metrics import get_metric

DEFAULT_GRID: dict[str, list[float]] = {
    "strut_factor": [1.0, 2.0, 4.0, 8.0, 16.0, 32.0],
    "centroid_factor": [1.0, 2.0, 4.0, 8.0, 16.0, 32.0],
}
SWEEPABLE: dict[str, type] = {
    f.name: type(getattr(LayoutConfig(), f.name)) for f in fields(LayoutConfig) if f.name != "seed"
}

Params = tuple[tuple[str, float | int | str], ...]


@dataclass(frozen=True)
class Run:
    params: Params
    seed: int
    value: float
    stderr: float | None
    layout_seconds: float
    metric_seconds: float


@dataclass(frozen=True)
class Summary:
    params: Params
    mean: float
    std: float
    min: float
    max: float
    n: int


# --------------------------------------------------------------------------- parsing


def _parse_number(text: str, kind: type) -> float | int | str:
    if kind is str:
        return text
    value = float(text)
    if kind is int:
        if not value.is_integer():
            raise ValueError(f"expected an integer, got {text!r}")
        return int(value)
    return value


def parse_param(spec: str) -> tuple[str, list[float | int | str]]:
    """Parse ``name=v1,v2,...`` or ``name=start:stop:step`` (inclusive)."""
    name, sep, values = spec.partition("=")
    name = name.strip()
    if not sep or not values.strip():
        raise ValueError(f"expected NAME=VALUES, got {spec!r}")
    if name not in SWEEPABLE:
        raise ValueError(f"cannot sweep {name!r}; choose from {', '.join(SWEEPABLE)}")
    kind = SWEEPABLE[name]
    if ":" in values and kind is not str:
        parts = values.split(":")
        if len(parts) != 3:
            raise ValueError(f"range must be start:stop:step, got {values!r}")
        start, stop, step = (float(p) for p in parts)
        if step <= 0 or stop < start:
            raise ValueError(f"bad range {values!r}")
        count = math.floor((stop - start) / step + 1e-9) + 1
        out = [_parse_number(repr(round(start + i * step, 10)), kind) for i in range(count)]
    else:
        out = [_parse_number(v.strip(), kind) for v in values.split(",") if v.strip()]
    if len(set(out)) != len(out):
        raise ValueError(f"duplicate values for {name}")
    return name, out


def _parse_option(spec: str) -> tuple[str, Any]:
    key, sep, raw = spec.partition("=")
    if not sep:
        raise ValueError(f"expected KEY=VALUE, got {spec!r}")
    for convert in (int, float):
        try:
            return key.strip(), convert(raw)
        except ValueError:
            pass
    return key.strip(), raw


# --------------------------------------------------------------------------- running


_STATE: dict[str, Any] = {}


def _init_worker(
    graph_path: str,
    base: dict[str, Any],
    metric: str,
    options: dict[str, Any],
    single_threaded: bool,
) -> None:
    if single_threaded:  # avoid oversubscribing cores when several workers run in parallel
        try:
            import numba

            numba.set_num_threads(1)
        except ImportError:
            pass
    _STATE.update(graph=load_graphml(graph_path), base=LayoutConfig(**base), metric=metric, options=options)


def _run_one(params: Params, seed: int) -> Run:
    cfg = replace(_STATE["base"], **dict(params), seed=seed)
    cfg.validate()
    t0 = time.perf_counter()
    drawing = layout_graph(_STATE["graph"], cfg)
    t1 = time.perf_counter()
    result = get_metric(_STATE["metric"])(drawing, **_STATE["options"])
    t2 = time.perf_counter()
    return Run(params, seed, result.value, result.stderr, t1 - t0, t2 - t1)


def run_grid(
    graph_path: Path,
    base: LayoutConfig,
    grid: Mapping[str, Sequence[float | int | str]],
    seeds: Sequence[int],
    metric: str,
    options: dict[str, Any] | None = None,
    jobs: int = 1,
    progress: Callable[[int, int, Run], None] | None = None,
) -> list[Run]:
    """Lay out and score every (parameter combination, seed). Returns runs in grid order.

    ``progress`` is called after each run with (runs done, total runs, the run).
    """
    options = options or {}
    names = list(grid)
    combos: list[Params] = [
        tuple(zip(names, values, strict=True)) for values in itertools.product(*grid.values())
    ]
    tasks = [(c, s) for c in combos for s in seeds]
    init_args = (str(graph_path), asdict(base), metric, options, jobs > 1)
    results: dict[tuple[Params, int], Run] = {}

    if jobs <= 1:
        _init_worker(*init_args[:4], single_threaded=False)
        for k, (c, s) in enumerate(tasks, 1):
            results[c, s] = run = _run_one(c, s)
            if progress:
                progress(k, len(tasks), run)
    else:
        with ProcessPoolExecutor(
            max_workers=jobs, mp_context=get_context("spawn"), initializer=_init_worker, initargs=init_args
        ) as pool:
            futures = {pool.submit(_run_one, c, s): (c, s) for c, s in tasks}
            for k, fut in enumerate(as_completed(futures), 1):
                results[futures[fut]] = run = fut.result()
                if progress:
                    progress(k, len(tasks), run)
    return [results[t] for t in tasks]


def summarise(runs: Iterable[Run], lower_is_better: bool = True) -> list[Summary]:
    """Group runs by parameters; best first."""
    groups: dict[Params, list[float]] = {}
    for r in runs:
        groups.setdefault(r.params, []).append(r.value)
    out = [
        Summary(
            params=p,
            mean=statistics.fmean(v),
            std=statistics.stdev(v) if len(v) > 1 else 0.0,
            min=min(v),
            max=max(v),
            n=len(v),
        )
        for p, v in groups.items()
    ]
    out.sort(key=lambda s: s.mean, reverse=not lower_is_better)
    return out


# --------------------------------------------------------------------------- output


def _fmt(v: float) -> str:
    if v == 0:
        return "0"
    a = abs(v)
    for scale, suffix in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if a >= scale:
            return f"{v / scale:.3g}{suffix}"
    return f"{v:.3g}"


def _fmt_param(v: float | int | str) -> str:
    if isinstance(v, str):
        return v
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def results_table(summaries: Sequence[Summary], metric: str, limit: int | None = None) -> Table:
    """Ranked summary table, best first; the best row is bold."""
    names = [n for n, _ in summaries[0].params] if summaries else []
    table = Table(title=f"Mean {metric} by setting, best first", title_justify="left", header_style="bold")
    table.add_column("#", justify="right", style="dim")
    for name in names:
        table.add_column(name, justify="right")
    for col in ("mean", "std", "min", "max", "n"):
        table.add_column(col, justify="right")
    for rank, s in enumerate(summaries[:limit], 1):
        table.add_row(
            str(rank),
            *(_fmt_param(v) for _, v in s.params),
            f"{s.mean:,.6g}",
            f"{s.std:,.4g}",
            f"{s.min:,.6g}",
            f"{s.max:,.6g}",
            str(s.n),
            style="bold" if rank == 1 else None,
        )
    return table


def write_csv(path: Path, runs: Sequence[Run]) -> None:
    names = [n for n, _ in runs[0].params] if runs else []
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([*names, "seed", "value", "stderr", "layout_seconds", "metric_seconds"])
        for r in runs:
            w.writerow(
                [*(v for _, v in r.params), r.seed, r.value, "" if r.stderr is None else r.stderr,
                 f"{r.layout_seconds:.4f}", f"{r.metric_seconds:.4f}"]
            )  # fmt: skip


# Sequential blue ramp, light to dark (steps 100-700 of the reference palette).
_RAMP = [
    "#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5",
    "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281", "#0d366b",
]  # fmt: skip


def render_heatmap(
    summaries: Sequence[Summary], x_param: str, y_param: str, metric: str, title: str, best: Summary
) -> str:
    """SVG heatmap of mean metric value over two swept parameters (cf. Figs. 5.1(a)-5.4(a))."""
    xs = sorted({dict(s.params)[x_param] for s in summaries})
    ys = sorted({dict(s.params)[y_param] for s in summaries})
    cell_of = {(dict(s.params)[x_param], dict(s.params)[y_param]): s for s in summaries}
    means = [s.mean for s in summaries]
    lo, hi = min(means), max(means)
    use_log = lo >= 0 and hi > 20 * max(lo, 1.0)

    def scale(v: float) -> float:
        if hi == lo:
            return 0.0
        if use_log:
            return (math.log1p(v) - math.log1p(lo)) / (math.log1p(hi) - math.log1p(lo))
        return (v - lo) / (hi - lo)

    cs, left, top = 64, 120, 70
    width = left + cs * len(xs) + 40
    legend_y = top + cs * len(ys) + 56
    height = legend_y + 56
    n_steps = len(_RAMP)

    css_light = "".join(f".c{i}{{fill:{c}}}" for i, c in enumerate(_RAMP))
    css_dark = "".join(f".c{i}{{fill:{c}}}" for i, c in enumerate(reversed(_RAMP)))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="system-ui, sans-serif">',
        "<style>"
        ".bg{fill:#fcfcfb}.ink{fill:#1a1a19}.muted{fill:#6b6a66}.on-dark{fill:#ffffff}"
        ".best{fill:none;stroke:#1a1a19;stroke-width:3}"
        f"{css_light}"
        "@media (prefers-color-scheme: dark){"
        ".bg{fill:#1a1a19}.ink{fill:#ecebe8}.muted{fill:#a3a29e}.on-dark{fill:#1a1a19}"
        f".best{{stroke:#ecebe8}}{css_dark}}}"
        "</style>",
        f'<rect class="bg" width="{width}" height="{height}"/>',
        f'<text class="ink" x="{left}" y="28" font-size="16" font-weight="600">{xml_escape(title)}</text>',
        f'<text class="muted" x="{left}" y="50" font-size="12">best: '
        + xml_escape(", ".join(f"{n} {_fmt_param(v)}" for n, v in best.params))
        + f" → {xml_escape(_fmt(best.mean))}</text>",
    ]
    for row, yv in enumerate(reversed(ys)):
        y = top + row * cs
        out.append(
            f'<text class="muted" x="{left - 10}" y="{y + cs / 2 + 4}" font-size="12" '
            f'text-anchor="end">{_fmt_param(yv)}</text>'
        )
        for col, xv in enumerate(xs):
            x = left + col * cs
            s = cell_of.get((xv, yv))
            if s is None:
                continue
            step = min(n_steps - 1, round(scale(s.mean) * (n_steps - 1)))
            ink = "on-dark" if step >= 7 else "ink"
            tip = (
                f"{x_param} {_fmt_param(xv)}, {y_param} {_fmt_param(yv)}: "
                f"mean {s.mean:.6g} ± {s.std:.3g} (n={s.n})"
            )
            out.append(
                f"<g><title>{xml_escape(tip)}</title>"
                f'<rect class="c{step}" x="{x + 1}" y="{y + 1}" width="{cs - 2}" height="{cs - 2}" rx="4"/>'
                f'<text class="{ink}" x="{x + cs / 2}" y="{y + cs / 2 + 4}" font-size="12" '
                f'text-anchor="middle">{xml_escape(_fmt(s.mean))}</text></g>'
            )
            if s is best:
                out.append(
                    f'<rect class="best" x="{x + 2.5}" y="{y + 2.5}" '
                    f'width="{cs - 5}" height="{cs - 5}" rx="4"/>'
                )
    for col, xv in enumerate(xs):
        out.append(
            f'<text class="muted" x="{left + col * cs + cs / 2}" y="{top + cs * len(ys) + 18}" '
            f'font-size="12" text-anchor="middle">{_fmt_param(xv)}</text>'
        )
    out.append(
        f'<text class="ink" x="{left + cs * len(xs) / 2}" y="{top + cs * len(ys) + 38}" font-size="13" '
        f'text-anchor="middle">{xml_escape(x_param)}</text>'
    )
    out.append(
        f'<text class="ink" transform="translate(28 {top + cs * len(ys) / 2}) rotate(-90)" font-size="13" '
        f'text-anchor="middle">{xml_escape(y_param)}</text>'
    )
    # Legend: the colour scale, low to high.
    sw = 18
    out.append(
        f'<text class="muted" x="{left}" y="{legend_y - 6}" font-size="11">mean {xml_escape(metric)}'
        + (" (log scale)" if use_log else "")
        + "</text>"
    )
    for i in range(n_steps):
        out.append(
            f'<rect class="c{i}" x="{left + i * sw}" y="{legend_y}" width="{sw - 2}" height="12" rx="2"/>'
        )
    out.append(
        f'<text class="muted" x="{left}" y="{legend_y + 28}" font-size="11">{xml_escape(_fmt(lo))}</text>'
    )
    out.append(
        f'<text class="muted" x="{left + n_steps * sw - 2}" y="{legend_y + 28}" font-size="11" '
        f'text-anchor="end">{xml_escape(_fmt(hi))}</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _sweep(
    input: Path,
    cfg: Config,
    grid: Mapping[str, Sequence[float | int | str]],
    seeds: list[int],
    metric_name: str,
    lower_is_better: bool,
    options: dict[str, Any],
    workers: int,
    quiet: bool,
    err: Console,
) -> list[Run]:
    """run_grid under a progress bar showing the best single run so far."""
    best_run: list[float | None] = [None]
    with progress_bar(err, enabled=not quiet) as bar:
        task = bar.add_task("Tuning", total=math.prod(len(v) for v in grid.values()) * len(seeds))

        def on_run(done: int, n: int, run: Run) -> None:
            current = best_run[0]
            if current is None or (run.value < current if lower_is_better else run.value > current):
                best_run[0] = run.value
            bar.update(task, completed=done, description=f"Tuning · best run {_fmt(best_run[0] or 0)}")

        return run_grid(
            input, cfg.layout, grid, seeds, metric_name, options, workers, None if quiet else on_run
        )


# --------------------------------------------------------------------------- CLI

PROG = "graph-draw-tune"

app = typer.Typer(add_completion=False, rich_markup_mode="rich")


@app.command(
    help="Grid-search layout parameters for a graph, scoring each setting with a layout metric.",
    epilog="Without -p, sweeps strut_factor and centroid_factor over 1, 2, 4, 8, 16, 32 (thesis Table 5.1).",
)
def main(
    input: Annotated[Path, typer.Argument(help="Input GraphML file.", show_default=False)],
    config: Annotated[
        Path | None, typer.Option("-c", "--config", help="Base TOML config; swept parameters override it.")
    ] = None,
    param: Annotated[
        list[str] | None,
        typer.Option(
            "-p",
            "--param",
            metavar="NAME=VALUES",
            help="Parameter to sweep: comma-separated values or start:stop:step. Repeatable.",
        ),
    ] = None,
    preset: Annotated[
        str | None,
        typer.Option(
            "--preset",
            help="Start [layout] from a preset: 'default' or 'thesis' (the thesis defaults). "
            "Overrides the config file's preset key.",
        ),
    ] = None,
    seeds: Annotated[int, typer.Option("--seeds", min=1, help="Seeds per combination.")] = 5,
    seed_start: Annotated[int, typer.Option("--seed-start", min=0, help="First seed.")] = 0,
    metric_name: Annotated[str, typer.Option("--metric", help="Metric to optimise.")] = "crossings",
    metric_option: Annotated[
        list[str] | None,
        typer.Option("--metric-option", metavar="KEY=VALUE", help="Option passed to the metric. Repeatable."),
    ] = None,
    jobs: Annotated[
        int, typer.Option("-j", "--jobs", min=1, help="Parallel worker processes.", show_default="all cores")
    ] = os.cpu_count() or 1,
    csv_path: Annotated[Path | None, typer.Option("--csv", help="Write every run to this CSV file.")] = None,
    best_path: Annotated[
        Path | None,
        typer.Option("--best", help="Write the base config with the best parameters to this TOML file."),
    ] = None,
    heatmap_path: Annotated[
        Path | None,
        typer.Option("--heatmap", help="Write an SVG heatmap (needs exactly two swept parameters)."),
    ] = None,
    top: Annotated[
        int, typer.Option("--top", min=0, help="Rows of the ranked table to print (0 for all).")
    ] = 10,
    quiet: Annotated[bool, typer.Option("-q", "--quiet", help="No progress output.")] = False,
) -> None:
    try:
        cfg = load_config(config, preset)
        pairs = [parse_param(s) for s in param] if param else list(DEFAULT_GRID.items())
        repeated = sorted({n for n, _ in pairs if [m for m, _ in pairs].count(n) > 1})
        if repeated:
            raise ValueError(
                f"parameter given more than once: {', '.join(repeated)}; list all its values in one -p"
            )
        grid = dict(pairs)
        options = dict(_parse_option(s) for s in metric_option or [])
        metric = get_metric(metric_name)
    except KeyError as exc:
        fail(PROG, f"{exc.args[0]}; see graph-draw --list-metrics", 2)
    except (OSError, ValueError) as exc:
        fail(PROG, str(exc), 2)
    swept = [n for n, v in grid.items() if len(v) > 1]
    if heatmap_path and len(swept) != 2:
        fail(PROG, f"--heatmap needs exactly two parameters with several values each; got {len(swept)}", 2)
    for name, values in grid.items():
        for value in values:
            try:
                replace(cfg.layout, **{name: value}).validate()
            except ValueError as exc:
                fail(PROG, f"{name}={value}: {exc}", 2)

    err = stderr_console()
    try:
        with (
            err.status(f"Reading {input.name}", spinner="dots")
            if err.is_terminal and not quiet
            else nullcontext()
        ):
            g = load_graphml(input)
        check_supported(g)
    except UnsupportedGraphError as exc:
        fail(PROG, f"{input}: {exc}", 1)
    except Exception as exc:  # networkx raises a variety of parse errors
        fail(PROG, f"cannot read {input}: {exc}", 1)

    seed_list = list(range(seed_start, seed_start + seeds))
    total = math.prod(len(v) for v in grid.values()) * len(seed_list)
    workers = min(jobs, total)
    if not quiet:
        err.print(
            f"[bold]{escape(input.name)}[/]: {g.number_of_nodes():,} vertices, "
            f"{g.number_of_edges():,} edges · {total // len(seed_list)} settings × {len(seed_list)} seeds "
            f"= {total} runs on {workers} workers",
            soft_wrap=True,
        )

    t0 = time.perf_counter()
    try:
        runs = _sweep(
            input, cfg, grid, seed_list, metric_name, metric.lower_is_better, options, workers, quiet, err
        )
    except LayoutError as exc:
        # Reported after the progress display has closed.
        fail(PROG, f"{input}: {exc}", 1)
    summaries = summarise(runs, metric.lower_is_better)
    best = summaries[0]

    stdout_console().print(results_table(summaries, metric_name, top or None))
    written = []
    if csv_path:
        write_csv(csv_path, runs)
        written.append(str(csv_path))
    if best_path:
        best_cfg = replace(cfg, layout=replace(cfg.layout, **dict(best.params)))
        header = (
            f"Best of {len(summaries)} settings for {input.name} by mean {metric_name} "
            f"over seeds {seed_list[0]}-{seed_list[-1]}: {best.mean:.6g} ± {best.std:.4g}\n"
            "Generated by graph-draw-tune."
        )
        best_path.write_text(config_to_toml(best_cfg, header), encoding="utf-8")
        written.append(str(best_path))
    if heatmap_path:
        title = f"{input.stem}: mean {metric_name} over {len(seed_list)} seeds"
        heatmap_path.write_text(
            render_heatmap(summaries, swept[0], swept[1], metric_name, title, best), encoding="utf-8"
        )
        written.append(str(heatmap_path))
    if not quiet:
        best_text = ", ".join(f"{n} {_fmt_param(v)}" for n, v in best.params)
        err.print(
            f"[bold]Best:[/] {escape(best_text)} → mean {best.mean:,.6g} ± {best.std:,.4g} "
            f"[dim]({time.perf_counter() - t0:.1f}s)[/]",
            soft_wrap=True,
        )
        for path in written:
            err.print(f"[dim]wrote {escape(path)}[/]", soft_wrap=True)


if __name__ == "__main__":
    app()
