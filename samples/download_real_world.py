"""Download the real-world test graphs from thesis §4.4 and convert them to GraphML.

The thesis took these graphs from Chris Walshaw's graph partitioning archive.
That archive no longer offers direct downloads, so this script fetches the
same matrices from the SuiteSparse Matrix Collection (https://sparse.tamu.edu)
and turns each one into a graph: one vertex per row, one edge per nonzero
off-diagonal entry (the pattern is symmetrised). Only the largest connected
component is kept, since graph-draw lays out connected graphs only.

    uv run python samples/download_real_world.py                 # all six graphs
    uv run python samples/download_real_world.py crack add32     # just these
    uv run python samples/download_real_world.py --list          # show what is available

Archives are cached in samples/.cache/ and the GraphML files are written to
samples/graphs/real_world/. Both are ignored by git: the larger graphs produce
GraphML files of 20-50 MB.
"""

from __future__ import annotations

import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated
from xml.sax.saxutils import quoteattr

import numpy as np
import scipy.io
import scipy.sparse as sp
import typer
from rich.console import Console
from rich.markup import escape
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from rich.table import Table
from scipy.sparse.csgraph import connected_components

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
OUT = HERE / "graphs" / "real_world"
BASE_URL = "https://sparse.tamu.edu/MM"
USER_AGENT = "graph-draw-sample-downloader"


@dataclass(frozen=True)
class RealWorldGraph:
    name: str
    group: str  # SuiteSparse group
    matrix: str  # SuiteSparse matrix name
    category: str  # thesis category (§4.4), or where else the graph comes from
    thesis_vertices: int | None  # |V| in Table 4.1 (None: not in the thesis)
    thesis_edges: int | None  # |E| in Table 4.1

    @property
    def url(self) -> str:
        return f"{BASE_URL}/{self.group}/{self.matrix}.tar.gz"


GRAPHS = [
    RealWorldGraph("crack", "AG-Monien", "crack", "kind", 10_240, 30_380),
    RealWorldGraph("finan512", "Mulvey", "finan512", "kind", 74_753, 261_120),
    RealWorldGraph("fe_ocean", "DIMACS10", "fe_ocean", "kind", 143_438, 409_593),
    RealWorldGraph("add32", "Hamm", "add32", "challenging", 4_960, 9_462),
    RealWorldGraph("bcsstk31", "HB", "bcsstk31", "challenging", 35_586, 572_914),
    RealWorldGraph("bcsstk33", "HB", "bcsstk33", "challenging", 8_738, 291_583),
    # Not in the thesis: the mesh Dr. Benson used for his 2019 2D vs 3D experiments.
    RealWorldGraph("3elt", "AG-Monien", "3elt", "benson-2019", None, None),
]
BY_NAME = {g.name: g for g in GRAPHS}


def download(
    g: RealWorldGraph, force: bool, progress: Progress | None = None, task: TaskID | None = None
) -> Path:
    """Fetch the archive into the cache (unless already there) and return its path."""
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"{g.matrix}.tar.gz"
    if path.exists() and not force:
        return path
    req = urllib.request.Request(g.url, headers={"User-Agent": USER_AGENT})
    tmp = path.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as fh:
        size = resp.headers.get("Content-Length")
        if progress is not None and task is not None:
            progress.update(task, total=int(size) if size else None, completed=0)
        while chunk := resp.read(1 << 16):
            fh.write(chunk)
            if progress is not None and task is not None:
                progress.advance(task, len(chunk))
    tmp.replace(path)
    return path


def read_matrix(archive: Path, matrix: str) -> sp.coo_array:
    """Read <matrix>/<matrix>.mtx from the archive without extracting anything to disk."""
    member = f"{matrix}/{matrix}.mtx"
    with tarfile.open(archive, "r:gz") as tar:
        fh = tar.extractfile(member)
        if fh is None:
            raise ValueError(f"{archive.name} has no file {member}")
        try:
            m = scipy.io.mmread(fh, spmatrix=False)
        except TypeError:  # SciPy before 1.15 has no spmatrix argument
            m = scipy.io.mmread(fh)
        return sp.coo_array(m)


def matrix_to_graph(m: sp.coo_array) -> tuple[int, np.ndarray, int]:
    """Simple undirected graph of the matrix pattern, restricted to its largest component.

    Returns (vertex count, (m, 2) edge array with i < j, number of vertices dropped).
    """
    n = m.shape[0]
    off = m.row != m.col
    i, j = m.row[off], m.col[off]
    edges = np.unique(np.sort(np.column_stack([i, j]), axis=1), axis=0)

    adj = sp.coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(n, n))
    _, labels = connected_components(adj, directed=False)
    largest = int(np.argmax(np.bincount(labels)))
    keep = labels == largest
    new_index = np.full(n, -1, dtype=np.int64)
    new_index[keep] = np.arange(int(keep.sum()))
    edges = new_index[edges[keep[edges[:, 0]]]]
    return int(keep.sum()), edges, n - int(keep.sum())


def write_graphml(path: Path, n: int, edges: np.ndarray, source: str) -> None:
    """Stream a minimal GraphML file (networkx is slow for graphs this size)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        fh.write(f"<!-- Converted from {source} by samples/download_real_world.py -->\n")
        fh.write('<graphml xmlns="http://graphml.graphdrawing.org/xmlns">\n')
        fh.write(f'<graph id={quoteattr(path.stem)} edgedefault="undirected">\n')
        fh.writelines(f'<node id="n{v}"/>\n' for v in range(n))
        fh.writelines(f'<edge source="n{a}" target="n{b}"/>\n' for a, b in edges.tolist())
        fh.write("</graph>\n</graphml>\n")
    tmp.replace(path)


@dataclass(frozen=True)
class Fetched:
    graph: RealWorldGraph
    vertices: int
    edges: int
    dropped: int
    cached: bool

    @property
    def matches(self) -> bool:
        return self.vertices == self.graph.thesis_vertices and self.edges == self.graph.thesis_edges


def fetch(
    g: RealWorldGraph, force: bool, progress: Progress | None = None, task: TaskID | None = None
) -> Fetched:
    """Download (or reuse) one archive, convert it and write its GraphML file."""
    cached = (CACHE / f"{g.matrix}.tar.gz").exists() and not force
    archive = download(g, force, progress, task)
    if progress is not None and task is not None:
        progress.update(task, description=f"{g.name}: converting", total=None)
    n, edges, dropped = matrix_to_graph(read_matrix(archive, g.matrix))
    write_graphml(OUT / f"{g.name}.graphml", n, edges, f"SuiteSparse {g.group}/{g.matrix}")
    return Fetched(g, n, len(edges), dropped, cached)


def _difference(f: Fetched) -> str:
    if f.graph.thesis_vertices is None or f.graph.thesis_edges is None:
        return "not in thesis"
    if f.matches:
        return "matches"
    parts = []
    for label, ours, theirs in (
        ("|V|", f.vertices, f.graph.thesis_vertices),
        ("|E|", f.edges, f.graph.thesis_edges),
    ):
        if ours != theirs:
            parts.append(f"{label} {ours - theirs:+,}")
    return "differs: " + ", ".join(parts)


app = typer.Typer(add_completion=False, rich_markup_mode="rich")


@app.command(
    help="Download the thesis's real-world test graphs from SuiteSparse and convert them to GraphML."
)
def main(
    names: Annotated[
        list[str] | None, typer.Argument(help="Graphs to fetch (default: all).", show_default=False)
    ] = None,
    force: Annotated[bool, typer.Option("--force", help="Download again even if cached.")] = False,
    list_graphs: Annotated[bool, typer.Option("--list", help="List the available graphs and exit.")] = False,
) -> None:
    console = Console(stderr=True, highlight=False)
    if list_graphs:
        table = Table(header_style="bold")
        for col in ("graph", "category", "|V| (Table 4.1)"):
            table.add_column(col, no_wrap=True)
        table.add_column("source", overflow="fold")
        for g in GRAPHS:
            size = "" if g.thesis_vertices is None else f"{g.thesis_vertices:,}"
            table.add_row(g.name, g.category, size, g.url)
        Console().print(table)
        return

    names = names or []
    unknown = [name for name in names if name not in BY_NAME]
    if unknown:
        console.print(
            f"[bold red]error:[/] unknown graph(s): {escape(', '.join(unknown))}; "
            f"choose from {', '.join(BY_NAME)}",
            soft_wrap=True,
        )
        raise typer.Exit(2)

    progress = Progress(
        SpinnerColumn(),
        TextColumn("{task.description}"),
        BarColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        console=console,
        transient=True,
        disable=not console.is_terminal,
    )
    fetched: list[Fetched] = []
    failed: list[tuple[str, str]] = []
    with progress:
        for g in [BY_NAME[name] for name in names] if names else GRAPHS:
            task = progress.add_task(f"{g.name}: downloading", total=None)
            try:
                fetched.append(fetch(g, force, progress, task))
            except (OSError, ValueError, KeyError) as exc:
                failed.append((g.name, str(exc)))
            progress.remove_task(task)

    table = Table(
        title=f"Real-world graphs written to {OUT.relative_to(HERE.parent)}/",
        title_justify="left",
        header_style="bold",
    )
    for col, justify in (
        ("graph", "left"), ("from", "left"), ("|V|", "right"), ("|E|", "right"), ("vs Table 4.1", "left"),
        ("dropped", "right"),
    ):  # fmt: skip
        table.add_column(col, justify=justify, no_wrap=True)
    for f in fetched:
        table.add_row(
            f.graph.name,
            "[dim]cache[/]" if f.cached else "download",
            f"{f.vertices:,}",
            f"{f.edges:,}",
            _difference(f),
            f"{f.dropped:,}" if f.dropped else "",
        )
    if fetched:
        console.print(table)
    for name, message in failed:
        console.print(f"[bold red]failed:[/] {escape(name)}: {escape(message)}", soft_wrap=True)
    if failed:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
