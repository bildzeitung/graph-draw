"""Build the small-graph corpus: diagram-sized graphs for research program item 5 (go / no-go).

Three groups, written as GraphML to samples/graphs/small/:

* rome      The Rome graphs (Di Battista et al., 1997): 11 534 graphs of 10-110
            vertices, from 112 real software-engineering and database diagrams.
            The standard small-graph benchmark. 25 connected graphs are drawn at
            random (seed 0) from each band of 10 vertices: 10-19, 20-29, ...,
            80-89, and 90-110 (the 100s are few).
* tree      Random labelled trees, standing in for mindmaps: 10 each of 10, 20,
            40 and 80 vertices (seed 0).
* classic   Small graphs whose best drawing is known: cycles, grids, the
            platonic solids, Petersen, K_n, K_m,n, wheel, ladder, hypercube.

    uv run python samples/small_graphs.py

The Rome archive is downloaded once to samples/.cache/rome/. Output and cache are
ignored by git. manifest.csv lists group, name, |V| and |E|.
"""

from __future__ import annotations

import csv
import random
import re
import tarfile
import urllib.request
from collections import defaultdict
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache" / "rome"
OUT = HERE / "graphs" / "small"
ROME_URL = "https://graphdrawing.unipg.it/data/rome-graphml.tgz"
PER_BAND = 25
BANDS = [(lo, lo + 9) for lo in range(10, 90, 10)] + [(90, 110)]
TREE_SIZES = (10, 20, 40, 80)
TREES_PER_SIZE = 10


def classics() -> dict[str, nx.Graph]:
    return {
        "cycle_12": nx.cycle_graph(12),
        "path_10": nx.path_graph(10),
        "grid_4x4": nx.grid_2d_graph(4, 4),
        "grid_6x6": nx.grid_2d_graph(6, 6),
        "grid_3x10": nx.grid_2d_graph(3, 10),
        "ladder_10": nx.ladder_graph(10),
        "triangular_6": nx.triangular_lattice_graph(5, 8),
        "hex_3x3": nx.hexagonal_lattice_graph(3, 3),
        "tetrahedron": nx.tetrahedral_graph(),
        "cube": nx.cubical_graph(),
        "octahedron": nx.octahedral_graph(),
        "dodecahedron": nx.dodecahedral_graph(),
        "icosahedron": nx.icosahedral_graph(),
        "petersen": nx.petersen_graph(),
        "hypercube_4": nx.hypercube_graph(4),
        "k6": nx.complete_graph(6),
        "k3_3": nx.complete_bipartite_graph(3, 3),
        "wheel_10": nx.wheel_graph(10),
        "star_12": nx.star_graph(11),
        "binary_tree_31": nx.balanced_tree(2, 4),
    }


def _write(g: nx.Graph, group: str, name: str, rows: list[dict[str, object]]) -> None:
    h = nx.convert_node_labels_to_integers(nx.Graph(g))
    g = nx.Graph()  # no attributes: the lattice generators store tuples, which GraphML can't hold
    g.add_nodes_from(h)
    g.add_edges_from((u, v) for u, v in h.edges() if u != v)
    assert nx.is_connected(g), name
    (OUT / group).mkdir(parents=True, exist_ok=True)
    nx.write_graphml(g, OUT / group / f"{name}.graphml")
    rows.append({"group": group, "name": f"{group}/{name}", "vertices": len(g), "edges": g.number_of_edges()})


def rome(rows: list[dict[str, object]]) -> None:
    archive = CACHE / "rome-graphml.tgz"
    if not archive.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(ROME_URL, headers={"User-Agent": "graph-draw-sample-downloader"})
        with urllib.request.urlopen(req) as r:
            archive.write_bytes(r.read())
    with tarfile.open(archive) as tar:
        members = {m.name: m for m in tar.getmembers() if m.name.endswith(".graphml")}
        by_band: dict[int, list[str]] = defaultdict(list)
        for name in sorted(members):
            match = re.search(r"\.(\d+)\.graphml$", name)
            if match is None:
                continue
            n = int(match.group(1))
            for i, (lo, hi) in enumerate(BANDS):
                if lo <= n <= hi:
                    by_band[i].append(name)
        rnd = random.Random(0)
        for i in range(len(BANDS)):
            candidates = by_band[i][:]
            rnd.shuffle(candidates)
            taken = 0
            for name in candidates:
                fh = tar.extractfile(members[name])
                assert fh is not None
                g = nx.Graph(nx.parse_graphml(fh.read().decode()))
                if not nx.is_connected(g):
                    continue
                _write(g, "rome", Path(name).stem.replace(".", "_"), rows)
                taken += 1
                if taken == PER_BAND:
                    break


def trees(rows: list[dict[str, object]]) -> None:
    for n in TREE_SIZES:
        for k in range(TREES_PER_SIZE):
            _write(nx.random_labeled_tree(n, seed=1000 * n + k), "tree", f"tree_{n:02d}_{k}", rows)


def main() -> None:
    rows: list[dict[str, object]] = []
    rome(rows)
    trees(rows)
    for name, g in classics().items():
        _write(g, "classic", name, rows)
    with open(OUT / "manifest.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    counts: dict[str, int] = defaultdict(int)
    for r in rows:
        counts[str(r["group"])] += 1
    print(f"wrote {len(rows)} graphs to {OUT}: " + ", ".join(f"{k} {v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
