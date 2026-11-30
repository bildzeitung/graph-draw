"""Download the benchmark graphs of Kruiger et al., Graph Layouts by t-SNE (2017), as GraphML.

The article's 20 graphs (its Table 1) and the PivotMDS layouts it starts tsNET*
from are in the authors' repository, https://github.com/HanKruiger/tsNET (MIT
licence), as .vna files. This script converts each graph to GraphML, keeping
the file's vertex order, dropping self-loops and repeated edges. Graphs that
are not connected keep only their largest component (graph-draw lays out
connected graphs only); the summary says which.

The PivotMDS layouts go to samples/graphs/tsnet/pivotmds/<name>.npy, in the
same vertex order (restricted to the kept component).

    uv run python samples/download_tsnet.py              # all 20 graphs
    uv run python samples/download_tsnet.py dwt_72 jazz  # just these
    uv run python samples/download_tsnet.py --list

Downloads are cached in samples/.cache/tsnet/; output goes to samples/graphs/tsnet/
(both ignored by git).
"""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Annotated

import networkx as nx
import numpy as np
import typer
from rich.console import Console
from rich.table import Table

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache" / "tsnet"
OUT = HERE / "graphs" / "tsnet"
BASE_URL = "https://raw.githubusercontent.com/HanKruiger/tsNET/master"
USER_AGENT = "graph-draw-sample-downloader"

# Name, then |V| and |E| as in the article's Table 1.
GRAPHS: dict[str, tuple[int, int]] = {
    "dwt_72": (72, 75),
    "lesmis": (77, 254),
    "can_96": (96, 336),
    "rajat11": (135, 377),
    "jazz": (198, 2742),
    "visbrazil": (222, 336),
    "grid17": (289, 544),
    "mesh3e1": (289, 800),
    "netscience": (379, 914),
    "dwt_419": (419, 1572),
    "price_1000": (1000, 999),
    "dwt_1005": (1005, 3808),
    "cage8": (1015, 4994),
    "bcsstk09": (1083, 8677),
    "block_2000": (2000, 9912),
    "sierpinski3d": (2050, 6144),
    "CA-GrQc": (4158, 13422),
    "EVA": (4475, 4652),
    "3elt": (4720, 13722),
    "us_powergrid": (4941, 6594),
}

app = typer.Typer(add_completion=False)
console = Console()


def fetch(path: str) -> str:
    local = CACHE / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(f"{BASE_URL}/{path}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            local.write_bytes(resp.read())
    return local.read_text()


def parse_vna(text: str) -> tuple[list[str], list[tuple[str, str]], dict[str, tuple[float, float]]]:
    """Vertex ids in file order, edges, and x/y node properties if present (as tsNET's reader)."""
    ids: list[str] = []
    edges: list[tuple[str, str]] = []
    xy: dict[str, tuple[float, float]] = {}
    section, header = "", [""]
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("*"):
            section, header = line.lower(), []
            continue
        if not header:
            header = [w.lower() for w in line.split()]
            continue
        fields = line.split()
        if section == "*node data":
            ids.append(fields[0])
        elif section == "*node properties":
            props = dict(zip(header, fields, strict=False))
            xy[props["id"]] = (float(props["x"]), float(props["y"]))
        elif section == "*tie data":
            edges.append((fields[0], fields[1]))
    return ids, edges, xy


def convert(name: str) -> dict[str, object]:
    ids, edges, _ = parse_vna(fetch(f"graphs/{name}.vna"))
    g = nx.Graph()
    g.add_nodes_from(ids)
    g.add_edges_from((u, v) for u, v in edges if u != v)
    components = nx.number_connected_components(g)
    keep: set[str] = set(max(nx.connected_components(g), key=len))
    order = [v for v in ids if v in keep]
    h = nx.Graph()
    h.add_nodes_from(order)
    h.add_edges_from(g.subgraph(keep).edges())
    OUT.mkdir(parents=True, exist_ok=True)
    nx.write_graphml(h, OUT / f"{name}.graphml")

    _, _, xy = parse_vna(fetch(f"pivotmds_layouts/{name}.vna"))
    if xy:
        (OUT / "pivotmds").mkdir(exist_ok=True)
        np.save(OUT / "pivotmds" / f"{name}.npy", np.array([xy[v] for v in order]))
    return {
        "vertices": h.number_of_nodes(),
        "edges": h.number_of_edges(),
        "components": components,
        "dropped": g.number_of_nodes() - h.number_of_nodes(),
        "pivotmds": bool(xy),
    }


@app.command()
def main(
    names: Annotated[list[str] | None, typer.Argument(help="Graphs to fetch (default: all).")] = None,
    list_: Annotated[bool, typer.Option("--list", help="List the graphs and exit.")] = False,
) -> None:
    if list_:
        for name, (v, e) in GRAPHS.items():
            console.print(f"{name:14} {v:6} vertices {e:7} edges")
        return
    chosen = names or list(GRAPHS)
    unknown = [n for n in chosen if n not in GRAPHS]
    if unknown:
        raise typer.BadParameter(f"unknown graphs: {', '.join(unknown)}")
    table = Table("Graph", "|V| (article)", "|V|", "|E| (article)", "|E|", "Components", "Dropped")
    for name in chosen:
        info = convert(name)
        v, e = GRAPHS[name]
        table.add_row(
            name,
            str(v),
            str(info["vertices"]),
            str(e),
            str(info["edges"]),
            str(info["components"]),
            str(info["dropped"]),
        )
    console.print(table)


if __name__ == "__main__":
    app()
