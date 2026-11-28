"""Study how the smoothing iteration count affects layout quality.

Two experiments, both writing CSV files for later analysis:

trace  Coarse levels get the usual iterations; the finest level runs on to a
       large count. At checkpoints (1, 2, 5, 10, 20, ...) the exact crossing count
       is recorded, and after every iteration on every level the mean vertex
       movement relative to the median edge length. One run gives the whole
       crossings-vs-iterations curve plus the convergence signal next to it.

split  Separate iteration budgets for the coarse levels and the finest level,
       to show where iterations pay off.

Graph features (size, degree, diameter, hierarchy depth) are written alongside
so results can be related to them.

    uv run python analysis/iterations.py trace samples/graphs/*.graphml --out docs/iterations
    uv run python analysis/iterations.py split samples/graphs/real_world/crack.graphml
"""

from __future__ import annotations

import csv
import os
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

import networkx as nx
import numpy as np
import typer
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from graph_draw import layout_preset, load_graphml
from graph_draw.algorithm import layout_connected
from graph_draw.algorithm.coarsening import Level, build_hierarchy
from graph_draw.metrics import count_crossings

SETTINGS: dict[str, dict[str, float]] = {
    # The defaults, i.e. thesis scenario 1 at its starting point.
    "default": {"strut_factor": 2.0, "centroid_factor": 2.0, "interlevel_scale": 1.0},
    # A representative scenario-2 setting from the real-world sweeps.
    "scenario2": {"strut_factor": 4.0, "centroid_factor": 1.0, "interlevel_scale": 1.5},
}
CPUS = os.cpu_count() or 1
CHECKPOINTS = (1, 2, 3, 5, 7, 10, 15, 20, 30, 40, 60, 80, 120, 160, 240, 320, 480, 640)


@dataclass(frozen=True)
class Task:
    graph: str
    setting: str
    seed: int
    coarse_iterations: int
    fine_iterations: int
    trace: bool


def _edges(g: nx.Graph) -> tuple[int, np.ndarray]:
    index = {v: i for i, v in enumerate(g.nodes)}
    return len(index), np.array([(index[u], index[v]) for u, v in g.edges()], dtype=np.int64).reshape(-1, 2)


def graph_features(path: str) -> dict[str, Any]:
    g = load_graphml(path)
    n, edges = _edges(g)
    levels = build_hierarchy(n, edges, 5, np.random.default_rng(0))
    # Diameter estimate: repeated double sweep from the farthest vertex (a lower bound, usually exact).
    ecc_from = max(g.nodes, key=lambda v: g.degree(v))
    diameter = 0
    for _ in range(4):
        lengths = nx.single_source_shortest_path_length(g, ecc_from)
        far, d = max(lengths.items(), key=lambda kv: kv[1])
        if d <= diameter:
            break
        diameter, ecc_from = d, far
    degrees = np.array([d for _, d in g.degree()])
    return {
        "graph": Path(path).stem,
        "vertices": n,
        "edges": len(edges),
        "mean_degree": float(degrees.mean()),
        "max_degree": int(degrees.max()),
        "diameter": diameter,
        "levels": len(levels),
    }


def run_task(path: str, task: Task) -> list[dict[str, Any]]:
    """One layout. Returns trace rows (trace=True) or a single split row."""
    try:
        import numba

        numba.set_num_threads(1)
    except ImportError:
        pass
    g = load_graphml(path)
    n, edges = _edges(g)
    setting = SETTINGS[task.setting]
    cfg = layout_preset(
        "thesis",
        seed=task.seed,
        iterations=task.coarse_iterations,
        strut_factor=setting["strut_factor"],
        centroid_factor=setting["centroid_factor"],
        interlevel_scale=setting["interlevel_scale"],
    )
    rows: list[dict[str, Any]] = []
    prev: dict[int, np.ndarray] = {}
    base = {"graph": task.graph, "setting": task.setting, "seed": task.seed}

    def observer(k: int, level: Level, i: int, pos: np.ndarray) -> None:
        if not task.trace:
            return
        lengths = np.linalg.norm(pos[level.edges[:, 0]] - pos[level.edges[:, 1]], axis=1)
        med = float(np.median(lengths)) if len(lengths) else 1.0
        moved = float(np.linalg.norm(pos - prev[k], axis=1).mean()) / med if k in prev else float("nan")
        prev[k] = pos.copy()
        row = {
            **base,
            "level": k,
            "level_vertices": level.n,
            "iteration": i,
            "rel_move": moved,
            "crossings": "",
        }
        if k == 0 and i in CHECKPOINTS:
            row["crossings"] = count_crossings(pos, level.edges)
        if k == 0 or i == 1 or i % 5 == 0:  # keep coarse-level traces compact
            rows.append(row)

    def schedule(k: int, top: int, level: Level) -> int:
        return task.fine_iterations if k == 0 else task.coarse_iterations

    t0 = time.perf_counter()
    pos = layout_connected(
        n, edges, cfg, np.random.default_rng(task.seed), schedule=schedule, observer=observer
    )
    if task.trace:
        return rows
    return [
        {
            **base,
            "coarse_iterations": task.coarse_iterations,
            "fine_iterations": task.fine_iterations,
            "crossings": count_crossings(pos, edges),
            "seconds": round(time.perf_counter() - t0, 3),
        }
    ]


def _execute(tasks: list[tuple[str, Task]], jobs: int, label: str) -> list[dict[str, Any]]:
    console = Console(stderr=True)
    rows: list[dict[str, Any]] = []
    columns = (SpinnerColumn(), TextColumn(label), BarColumn(), MofNCompleteColumn(), TimeElapsedColumn())
    with Progress(*columns, console=console, transient=True, disable=not console.is_terminal) as bar:
        t = bar.add_task(label, total=len(tasks))
        if jobs <= 1:
            for path, task in tasks:
                rows += run_task(path, task)
                bar.advance(t)
        else:
            with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context("spawn")) as pool:
                futures = [pool.submit(run_task, path, task) for path, task in tasks]
                for fut in as_completed(futures):
                    rows += fut.result()
                    bar.advance(t)
    return rows


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    Console(stderr=True).print(f"[dim]wrote {path} ({len(rows)} rows)[/]", soft_wrap=True)


def _settings(names: list[str] | None) -> list[str]:
    chosen = names or list(SETTINGS)
    unknown = [s for s in chosen if s not in SETTINGS]
    if unknown:
        raise typer.BadParameter(f"unknown setting(s) {unknown}; choose from {list(SETTINGS)}")
    return chosen


app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])

GraphsArg = Annotated[list[Path], typer.Argument(help="GraphML files.", show_default=False)]
OutOpt = Annotated[Path, typer.Option("--out", help="Output directory.")]
SeedsOpt = Annotated[int, typer.Option("--seeds", min=1, help="Seeds per graph and setting.")]
JobsOpt = Annotated[int, typer.Option("-j", "--jobs", min=1, help="Worker processes.")]
SettingOpt = Annotated[
    list[str] | None, typer.Option("--setting", help=f"Settings to run (default all): {', '.join(SETTINGS)}.")
]


@app.command(help="Trace crossings and vertex movement against finest-level iterations.")
def trace(
    graphs: GraphsArg,
    out: OutOpt = Path("docs/iterations"),
    seeds: SeedsOpt = 3,
    max_iterations: Annotated[int, typer.Option("--max-iterations", min=1)] = 320,
    coarse_iterations: Annotated[int, typer.Option("--coarse-iterations", min=0)] = 20,
    setting: SettingOpt = None,
    jobs: JobsOpt = CPUS,
) -> None:
    tasks = [
        (str(p), Task(p.stem, s, seed, coarse_iterations, max_iterations, True))
        for p in graphs
        for s in _settings(setting)
        for seed in range(seeds)
    ]
    _write(out / "features.csv", [graph_features(str(p)) for p in graphs])
    _write(out / "trace.csv", _execute(tasks, jobs, "Tracing"))


@app.command(help="Crossings for separate coarse-level and finest-level iteration budgets.")
def split(
    graphs: GraphsArg,
    out: OutOpt = Path("docs/iterations"),
    seeds: SeedsOpt = 3,
    coarse: Annotated[str, typer.Option(help="Coarse-level iteration counts.")] = "5,20,80",
    fine: Annotated[str, typer.Option(help="Finest-level iteration counts.")] = "5,20,80,320",
    setting: SettingOpt = None,
    jobs: JobsOpt = CPUS,
) -> None:
    parse: Callable[[str], list[int]] = lambda text: [int(v) for v in text.split(",") if v.strip()]  # noqa: E731
    tasks = [
        (str(p), Task(p.stem, s, seed, c, f, False))
        for p in graphs
        for s in _settings(setting)
        for seed in range(seeds)
        for c in parse(coarse)
        for f in parse(fine)
    ]
    _write(out / "split.csv", _execute(tasks, jobs, "Splitting"))


if __name__ == "__main__":
    app()
