"""Finest-level stress refinement on the general corpora: research program 4.3.

The small-graph side of this study is in analysis/smallgraphs.py (docs/smallgraphs/).
Here the question is whether the refinement hurts larger graphs. It only runs on graphs
of at most stress_max_vertices (3,000) vertices, so larger graphs are unchanged by
construction, and only those are laid out.

run       the study corpus (omega study graphs plus the cluster graphs) or the anvaka
          corpus, graphs of at most 3,000 vertices, at the current defaults with and
          without the refinement (<corpus>.csv).
analyse   the tables in docs/stress/README.md.

    uv run python analysis/stress.py run --corpus study
    uv run python analysis/stress.py run --corpus anvaka
    uv run python analysis/stress.py analyse
"""

from __future__ import annotations

import csv
import os
import sys
from pathlib import Path
from typing import Annotated, Any

import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sampling3d
from longrange import ANVAKA, anvaka_graphs

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "stress"
CPUS = os.cpu_count() or 1
MAX_VERTICES = 3000
SETTINGS: dict[str, dict[str, Any]] = {
    "defaults": {},
    "sgd15": {"stress_epochs": 15},
    "sgd15_eta4": {"stress_epochs": 15, "stress_eta_max": 4.0},
    "sgd15_eta1": {"stress_epochs": 15, "stress_eta_max": 1.0},
}
CORPORA = ("study", "anvaka")

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])


def small_enough(corpus: str) -> list[str]:
    """The corpus's graphs of at most MAX_VERTICES vertices."""
    if corpus == "anvaka":
        with open(ANVAKA / "manifest.csv", newline="") as fh:
            size = {f"anvaka/{r['name']}": int(r["vertices"]) for r in csv.DictReader(fh)}
        return [g for g in anvaka_graphs() if size[g] <= MAX_VERTICES]
    names = [g for g in sampling3d.graphs() if not g.startswith("real_world/")]  # all > 3,000
    return [g for g in names if sampling3d.load(g).number_of_nodes() <= MAX_VERTICES]


@app.command(help="A corpus's graphs of at most 3,000 vertices, with and without the refinement.")
def run(
    corpus: Annotated[str, typer.Option(help="study or anvaka")] = "study",
    seeds: Annotated[int, typer.Option("--seeds", min=1)] = 3,
    jobs: Annotated[int, typer.Option("-j", "--jobs", min=1)] = min(12, CPUS),
) -> None:
    if corpus not in CORPORA:
        raise typer.BadParameter(f"corpus must be one of {', '.join(CORPORA)}")
    names = small_enough(corpus)
    typer.echo(f"{len(names)} graphs of at most {MAX_VERTICES} vertices")
    runs = [sampling3d.Run(g, k, o, s) for g in names for k, o in SETTINGS.items() for s in range(seeds)]
    sampling3d.OUT = OUT  # execute() writes to sampling3d.OUT
    sampling3d.execute(runs, OUT / f"{corpus}.csv", jobs)


@app.command(help="The tables in docs/stress/README.md.")
def analyse() -> None:
    sampling3d.OUT = OUT
    for corpus in CORPORA:
        if not (OUT / f"{corpus}.csv").exists():
            continue
        m = sampling3d._means(f"{corpus}.csv")
        typer.echo(f"\n## {corpus} ({len(m)} graphs): regret against the best setting per graph\n")
        sampling3d.regret_table(m, list(SETTINGS), list(sampling3d.METRICS))
        for metric in ("crossings", "stress"):
            sampling3d.per_graph(m, list(SETTINGS), metric)


if __name__ == "__main__":
    app()
