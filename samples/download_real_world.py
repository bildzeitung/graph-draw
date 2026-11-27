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

import argparse
import sys
import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import quoteattr

import numpy as np
import scipy.io
import scipy.sparse as sp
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
    category: str  # thesis category (§4.4)
    thesis_vertices: int  # |V| in Table 4.1
    thesis_edges: int  # |E| in Table 4.1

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
]
BY_NAME = {g.name: g for g in GRAPHS}


def download(g: RealWorldGraph, force: bool) -> Path:
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"{g.matrix}.tar.gz"
    if path.exists() and not force:
        return path
    print(f"  downloading {g.url}")
    req = urllib.request.Request(g.url, headers={"User-Agent": USER_AGENT})
    tmp = path.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as fh:
        while chunk := resp.read(1 << 20):
            fh.write(chunk)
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


def fetch(g: RealWorldGraph, force: bool) -> bool:
    """Download and convert one graph. Returns True when its size matches Table 4.1."""
    print(f"{g.name}  ({g.group}/{g.matrix})")
    archive = download(g, force)
    n, edges, dropped = matrix_to_graph(read_matrix(archive, g.matrix))
    write_graphml(OUT / f"{g.name}.graphml", n, edges, f"SuiteSparse {g.group}/{g.matrix}")

    matches = n == g.thesis_vertices and len(edges) == g.thesis_edges
    note = "" if matches else "   (differs from Table 4.1)"
    print(
        f"  |V|={n:>7} |E|={len(edges):>7}   thesis: |V|={g.thesis_vertices:>7} |E|={g.thesis_edges:>7}{note}"
    )
    if dropped:
        print(f"  dropped {dropped} vertices outside the largest connected component")
    print(f"  wrote {(OUT / f'{g.name}.graphml').relative_to(HERE.parent)}")
    return matches


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", metavar="NAME", help="graphs to fetch (default: all)")
    ap.add_argument("--force", action="store_true", help="download again even if cached")
    ap.add_argument("--list", action="store_true", help="list the available graphs and exit")
    args = ap.parse_args(argv)

    if args.list:
        for g in GRAPHS:
            print(f"{g.name:10s} {g.category:12s} {g.thesis_vertices:>7} vertices  {g.url}")
        return 0

    unknown = [name for name in args.names if name not in BY_NAME]
    if unknown:
        ap.error(f"unknown graph(s): {', '.join(unknown)}; choose from {', '.join(BY_NAME)}")

    failed = []
    for g in [BY_NAME[name] for name in args.names] if args.names else GRAPHS:
        try:
            fetch(g, args.force)
        except (OSError, ValueError) as exc:
            print(f"  failed: {exc}", file=sys.stderr)
            failed.append(g.name)
    if failed:
        print(f"failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
