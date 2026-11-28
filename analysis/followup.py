"""Follow-up experiments from the research program's "what to do next" list.

centroid  (2.4) centroid factor 0 with interlevel scale omega > 1, on the
          real-world graphs and on leafy, community and shallow graphs.
confirm   (2.8) the headline Benson results again, with 10 seeds and 95%
          confidence intervals.
retune    (2.5) a grid over centroid factor x omega x strut factor on the
          real-world graphs, scored on crossings, shape quality and stress.

Every run is measured as in analysis/benson.py (time, crossings, shape-based
quality, stress, community separation) and written to docs/followup/.

    uv run python analysis/followup.py centroid
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, Any

import typer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benson import SETTINGS, Run, _tuned, available, execute

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "followup"

REAL_WORLD = ["add32", "bcsstk31", "bcsstk33", "crack", "fe_ocean", "finan512"]
LEAFY = [
    "ba_tree_1000", "binary_tree_1023", "random_tree_1000", "caterpillar_500", "grid30_pendants",
    "tree_06_05",
]  # fmt: skip
SHALLOW = ["star_100", "hexagon_294", "spider_a", "tree_06_04", "rnd_grid_032", "sierpinski_06"]
OTHER = ["lfr_1000", "powerlaw_1000", "sierpinski_3282", "grid50_edges_removed_30", "real_world/3elt"]

app = typer.Typer(add_completion=False, rich_markup_mode="rich", help=__doc__.split("\n\n")[0])
SeedsOpt = Annotated[int, typer.Option("--seeds", min=1)]
JobsOpt = Annotated[int, typer.Option("-j", "--jobs", min=1)]


@app.callback()
def main() -> None:
    """Keep subcommand syntax even while only one command exists."""


def _base(graph: str) -> dict[str, Any]:
    """Tuned settings for the real-world graphs, scenario 2 otherwise; pruned coarsening for leafy graphs."""
    name = graph.removeprefix("real_world/")
    base = _tuned(name) if name in REAL_WORLD else dict(SETTINGS["scenario2"])
    if graph in LEAFY or graph in SHALLOW:
        base["coarsening"] = "pruned"
    return base


def _centroid_variants(base: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    out = [("base", base), ("base_c0", {**base, "centroid_factor": 0.0})]
    for w in (1.2, 1.5, 2.0, 2.5):
        out.append((f"c0_w{w}", {**base, "centroid_factor": 0.0, "interlevel_scale": w}))
    out += [("c0_w1.5_it100", {**base, "centroid_factor": 0.0, "interlevel_scale": 1.5, "iterations": 100})]
    seen: list[dict[str, Any]] = []
    unique = []
    for label, opts in out:
        if opts not in seen:
            seen.append(opts)
            unique.append((label, opts))
    return unique


@app.command(help="2.4: centroid factor 0 with omega > 1, against each graph's base setting.")
def centroid(seeds: SeedsOpt = 3, jobs: JobsOpt = 12) -> None:
    graphs = available([f"real_world/{g}" for g in REAL_WORLD] + LEAFY + SHALLOW + OTHER)
    runs = [
        Run(g, label, opts, seed)
        for g in graphs
        for label, opts in _centroid_variants(_base(g))
        for seed in range(seeds)
    ]
    execute(runs, OUT / "centroid.csv", jobs)


TUNED_MESH = {"strut_factor": 4.0, "centroid_factor": 1.0}  # the gallery's tuned settings
C0 = {"centroid_factor": 0.0, "interlevel_scale": 1.5}  # Benson weights sweep: default strut factor 2


@app.command(help="2.8: the headline Benson results with 10 seeds.")
def confirm(seeds: SeedsOpt = 10, jobs: JobsOpt = 12) -> None:
    cases: list[tuple[str, str, dict[str, Any]]] = [
        ("real_world/crack", "gallery", {**TUNED_MESH, "interlevel_scale": 1.2, "iterations": 160}),
        ("sierpinski_3282", "gallery", {**TUNED_MESH, "interlevel_scale": 2.0}),
        ("grid50_edges_removed_30", "scenario2", dict(SETTINGS["scenario2"])),
    ]
    runs = [Run(g, label, opts, seed) for g, label, opts in cases for seed in range(seeds)]
    for g, *_ in cases:
        for it in (20, 100):
            runs += [Run(g, f"c0_w1.5_it{it}", {**C0, "iterations": it}, seed) for seed in range(seeds)]
            # Strut factor 4: the retune grid found strut factor 2 fragile at centroid 0.
            opts = {**C0, "strut_factor": 4.0, "iterations": it}
            runs += [Run(g, f"c0_s4_w1.5_it{it}", opts, seed) for seed in range(seeds)]
    for g in available(["lfr_1000", "maurice_lfr_1000"]):
        for label, opts in (("all", {}), ("cap1", {"strut_sampling": "cap", "strut_alpha": 1.0})):
            runs += [Run(g, f"scenario2/{label}", {**SETTINGS["scenario2"], **opts}, s) for s in range(seeds)]
    execute(runs, OUT / "confirm.csv", jobs)


@app.command(help="2.5: grid over centroid x omega x strut factor on the real-world graphs, all metrics.")
def retune(
    seeds: SeedsOpt = 2,
    jobs: JobsOpt = 12,
    graphs: Annotated[list[str] | None, typer.Argument(help="Real-world graphs (default: all six)")] = None,
) -> None:
    names = available([f"real_world/{g}" for g in (graphs or REAL_WORLD)])
    runs = [
        Run(g, f"c{c}/w{w}/s{st:g}", {"centroid_factor": c, "interlevel_scale": w, "strut_factor": st}, seed)
        for g in names
        for c in (0.0, 1.0)
        for w in (1.2, 1.5, 1.9, 2.4, 2.8)
        for st in (2.0, 4.0, 32.0, 256.0)
        for seed in range(seeds)
    ]
    out = OUT / ("retune.csv" if graphs is None else f"retune_{'_'.join(graphs)}.csv")
    execute(runs, out, jobs)


METRICS = ("crossings", "q_rng", "q_knn", "stress", "community", "seconds")


@app.command(help="Mean and 95% confidence half-width per graph and setting, as a Markdown table.")
def report(
    csv_name: Annotated[str, typer.Argument(help="CSV in docs/followup/, e.g. centroid.csv")],
    graph: Annotated[str | None, typer.Option(help="Only graphs containing this text")] = None,
) -> None:
    import csv
    import statistics
    from collections import defaultdict

    from scipy.stats import t

    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    with open(OUT / csv_name) as fh:
        for row in csv.DictReader(fh):
            if graph is None or graph in row["graph"]:
                groups[row["graph"], row["label"]].append(row)
    present = [m for m in METRICS if any(r.get(m) for rows in groups.values() for r in rows)]
    typer.echo("| graph | setting | n | " + " | ".join(present) + " |")
    typer.echo("|---|---|---:|" + "---:|" * len(present))
    for (g, label), rows in sorted(groups.items()):
        cells = []
        for m in present:
            xs = [float(r[m]) for r in rows if r.get(m)]
            if not xs:
                cells.append("")
                continue
            mean = statistics.fmean(xs)
            half = t.ppf(0.975, len(xs) - 1) * statistics.stdev(xs) / len(xs) ** 0.5 if len(xs) > 1 else 0.0
            fmt = (lambda v: f"{v:,.0f}") if m == "crossings" else (lambda v: f"{v:.3f}")
            cells.append(f"{fmt(mean)} ± {fmt(half)}")
        refused = sum(1 for r in rows if r.get("refused"))
        setting = f"{label} (refused {refused})" if refused else label
        typer.echo(f"| {g} | {setting} | {len(rows)} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    app()
