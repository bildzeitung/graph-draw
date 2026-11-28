"""Download the graphs of anvaka's graph-drawing-libraries comparison and convert them to GraphML.

https://github.com/anvaka/graph-drawing-libraries draws the same graphs with
twenty-odd JavaScript libraries. Its picker (src/app/graphs.js) lists about 70
graphs of a fixed size, from four places, and this script rebuilds each one the
way its loader (src/app/loadGraph.js) does:

* benchmark  the layout benchmark set of ngraph.forcelayout: {n, edges} files
             from the deployed demo.
* data       real graphs with named nodes (countries, London Underground,
             WordNet, ...) from the same demo. The field the demo colours by
             becomes an integer "community" attribute when it is a category.
* matrix     SuiteSparse matrices from the mirror the demo uses: one vertex per
             row or column index, one edge per off-diagonal nonzero.
* generated  ngraph.generators graphs and the loader's own seeded generators.
             Barabasi-Albert, the planted groups and the pieces are exact ports
             (same random sequence); Watts-Strogatz uses networkx, so it is the
             same kind of graph but not the same graph.

The picker's "choose the size" generators are left out: they are parametric.

Edges are made undirected, self-loops and repeats dropped, and only the largest
connected component kept, since graph-draw lays out connected graphs only.
Several graphs (the "many pieces" group in particular) lose vertices this way;
the summary and the manifest say how many.

    uv run python samples/download_anvaka.py                  # every graph
    uv run python samples/download_anvaka.py bench_EVA ss_add32
    uv run python samples/download_anvaka.py --list

Downloads are cached in samples/.cache/anvaka/. The GraphML files and
manifest.csv (group, source, sizes, what was dropped) go to
samples/graphs/anvaka/. Both are ignored by git.
"""

from __future__ import annotations

import csv
import gzip
import json
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any
from xml.sax.saxutils import escape as xml_escape
from xml.sax.saxutils import quoteattr

import networkx as nx
import typer
from rich.console import Console
from rich.markup import escape
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn
from rich.table import Table

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache" / "anvaka"
OUT = HERE / "graphs" / "anvaka"
DEMO = "https://anvaka.github.io/ngraph.forcelayout/graphs/"
MIRROR = "https://s3.amazonaws.com/yasiv_uf/out/"
USER_AGENT = "graph-draw-sample-downloader"

SUITESPARSE_CREDIT = "SuiteSparse Matrix Collection, CC BY 4.0"
BENCHMARK_CREDIT = "ngraph.forcelayout layout benchmark set"


@dataclass(frozen=True)
class Entry:
    name: str  # file stem
    title: str  # name in the anvaka picker
    group: str  # picker group
    kind: str  # benchmark | data | matrix | generated
    ref: str  # file id, matrix path, or generator key


# ---------------------------------------------------------------- generators


def _lcg(seed: int) -> Callable[[], float]:
    """loadGraph.js seededRandom: the same sequence as the browser."""
    state = seed

    def random() -> float:
        nonlocal state
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        return state / 4294967296

    return random


def barabasi_albert(n: int, m: int) -> nx.Graph:
    random = _lcg(42)
    g = nx.Graph()
    endpoints: list[int] = []
    for i in range(m + 1):
        for j in range(i):
            g.add_edge(i, j)
            endpoints += [i, j]
    for i in range(m + 1, n):
        targets: dict[int, None] = {}  # insertion-ordered set, like the JS Set
        while len(targets) < m:
            targets[endpoints[int(random() * len(endpoints))]] = None
        for t in targets:
            g.add_edge(i, t)
            endpoints += [i, t]
    return g


def planted_groups(groups: int, size: int) -> nx.Graph:
    random = _lcg(7)
    g = nx.Graph()
    total = groups * size
    for u in range(total):
        g.add_node(u, community=u // size)
    for u in range(total):
        group = u // size
        for _ in range(3):
            v = group * size + int(random() * size)
            if v != u:
                g.add_edge(u, v)
        if random() < 0.12:
            g.add_edge(u, int(random() * total))
    return g


def many_pieces(count: int) -> nx.Graph:
    random = _lcg(42)

    def pick(n: int) -> int:
        return int(random() * n)

    g = nx.Graph()
    nxt = 0
    for _ in range(count):
        size = 2 + 400 // (1 + pick(60))
        base = nxt
        nxt += size
        for i in range(1, size):
            g.add_edge(base + i, base + pick(i))
        k = 0
        while k < size / 10:
            a, b = base + pick(size), base + pick(size)
            if a != b:
                g.add_edge(a, b)
            k += 1
    return g


def _miserables() -> nx.Graph:
    g = nx.les_miserables_graph()
    nx.set_node_attributes(g, {v: v for v in g}, "label")
    return g


GENERATORS: dict[str, Callable[[], nx.Graph]] = {
    "miserables": _miserables,
    "binary": lambda: nx.balanced_tree(2, 10),
    "grid100": lambda: nx.grid_2d_graph(100, 100),
    "bintree8k": lambda: nx.balanced_tree(2, 12),
    "ws10k": lambda: nx.watts_strogatz_graph(10_000, 6, 0.05, seed=0),
    "ba20k": lambda: barabasi_albert(20_000, 2),
    "ba100k": lambda: barabasi_albert(100_000, 2),
    "satree10k": lambda: barabasi_albert(10_000, 1),
    "cube20": lambda: nx.grid_graph([20, 20, 20]),
    "groups8x250": lambda: planted_groups(8, 250),
    "pieces300": lambda: many_pieces(300),
}
GENERATED_CREDIT = {
    "miserables": "D. E. Knuth, The Stanford GraphBase (networkx copy)",
    "ws10k": "networkx watts_strogatz_graph, seed 0 (not the browser's graph)",
}

# ---------------------------------------------------------------- catalogue

REAL = "real graphs, with names"
GENERATED = "generated"


def _matrices(group: str, paths: list[str]) -> list[Entry]:
    return [Entry("ss_" + p.split("/")[1].replace("-", "_"), p, group, "matrix", p) for p in paths]


BENCHMARKS = (
    "starOfStars", "megaStars", "hubLeaves5k", "EVA", "paTree3k", "yeast", "sciMet", "erdos992",
    "CSphd", "protein", "caterpillars", "forest5k", "gridIsolates", "npmMix4", "communities",
    "sbm8x50", "grid20", "binTree8", "cliqueCircle", "ba500", "er1000", "rgg1500", "powerGrid", "java",
)  # fmt: skip
CATALOGUE: list[Entry] = [
    Entry("wordnet_mammals", "Mammals (WordNet)", REAL, "data", "wordnet-mammals"),
    Entry("london_underground", "London Underground", REAL, "data", "london-underground"),
    Entry("countries", "Countries", REAL, "data", "countries"),
    Entry("miserables", "Miserables", REAL, "generated", "miserables"),
    Entry("chess_openings", "Chess openings", REAL, "data", "chess-openings"),
    Entry("us_counties", "US counties", REAL, "data", "us-counties"),
    Entry("languages", "Languages of the world", REAL, "data", "languages"),
    Entry("world_metros", "Metros of the world", REAL, "data", "world-metros"),
    Entry("wordnet_nouns", "English nouns (WordNet)", "large", "data", "wordnet-nouns"),
    Entry("gen_binary", "Binary", GENERATED, "generated", "binary"),
    Entry("gen_grid100", "Grid 100x100 (10k)", GENERATED, "generated", "grid100"),
    Entry("gen_bintree8k", "Binary tree (8k)", GENERATED, "generated", "bintree8k"),
    Entry("gen_satree10k", "Scale-free tree (10k)", GENERATED, "generated", "satree10k"),
    Entry("gen_ws10k", "Watts-Strogatz (10k)", GENERATED, "generated", "ws10k"),
    Entry("gen_ba20k", "Barabasi-Albert (20k)", GENERATED, "generated", "ba20k"),
    Entry("gen_ba100k", "Barabasi-Albert (100k)", GENERATED, "generated", "ba100k"),
    Entry("gen_cube20", "Cube 20x20x20 (8k)", GENERATED, "generated", "cube20"),
    Entry("gen_groups8x250", "Groups 8x250 (2k)", GENERATED, "generated", "groups8x250"),
    Entry("gen_pieces300", "Many pieces (300)", GENERATED, "generated", "pieces300"),
    *_matrices(
        "grids and meshes",
        ["HB/blckhole", "HB/lshp1882", "Bai/dw256A", "HB/dwt_419", "HB/plat1919", "Nasa/barth5"],
    ),
    *_matrices("rings, tubes and solids", ["Gset/G11", "Pothen/sphere3"]),
    *_matrices("chains", ["GHS_indef/laser", "Bai/olm1000"]),
    *_matrices("trees", ["HB/1138_bus", "Bai/qh882", "Hamm/add32"]),
    *_matrices(
        "hubs and stars",
        ["HB/fs_541_1", "Meszaros/gams30a", "JGD_Homology/cis-n4c6-b15", "Rajat/rajat14"],
    ),
    *_matrices("groups", ["HB/west0497", "LPnetlib/lp_share2b", "LPnetlib/lp_ship12s", "Pajek/SmallW"]),
    *_matrices(
        "many pieces",
        ["Pajek/CSphd", "Bai/tols2000", "Barabasi/NotreDame_yeast", "JGD_SPG/08blocks", "HB/dwt_512"],
    ),
    *_matrices(
        "real networks",
        [
            "Pajek/USpowerGrid",
            "Pajek/USAir97",
            "Pajek/Erdos02",
            "MathWorks/Harvard500",
            "Sandia/oscil_dcop_01",
            "Pajek/dictionary28",
        ],
    ),
    *_matrices("blobs", ["Gset/G43", "HB/bcsstk02"]),
    *[Entry(f"bench_{b}", f"Benchmark: {b}", "layout benchmark", "benchmark", b) for b in BENCHMARKS],
]
BY_NAME = {e.name: e for e in CATALOGUE}

# ---------------------------------------------------------------- loading


def _get(url: str, cache: Path, force: bool) -> bytes:
    if cache.exists() and not force:
        return cache.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    if data[:2] == b"\x1f\x8b":  # the S3 mirror stores gzip without saying so
        data = gzip.decompress(data)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    return data


def _json(url: str, cache: Path, force: bool) -> Any:
    return json.loads(_get(url, cache, force))


def from_benchmark(file: dict[str, Any]) -> nx.Graph:
    g = nx.Graph()
    g.add_nodes_from(range(file["n"]))  # some benchmark graphs have isolated nodes
    e = file["edges"]
    g.add_edges_from(zip(e[0::2], e[1::2], strict=True))
    return g


def from_data(file: dict[str, Any]) -> nx.Graph:
    """{fields, nodes: [[...fields]], links: [from, to, ...], colorBy}: links refer to rows."""
    fields: list[str] = file["fields"]
    label_at = fields.index("label") if "label" in fields else None
    colour = file.get("colorBy")
    colour_at = fields.index(colour) if colour in fields and not colour.startswith("_") else None
    rows = file["nodes"]
    values = [r[colour_at] for r in rows] if colour_at is not None else []
    categorical = bool(values) and all(isinstance(v, str) or v is None for v in values)
    codes = {v: k for k, v in enumerate(sorted({v for v in values if v is not None}))} if categorical else {}
    g = nx.Graph()
    for k, row in enumerate(rows):
        attrs: dict[str, Any] = {}
        if label_at is not None and row[label_at] is not None:
            attrs["label"] = str(row[label_at])
        if categorical and row[colour_at] is not None:
            attrs["community"] = codes[row[colour_at]]
        g.add_node(k, **attrs)
    e = file["links"]
    g.add_edges_from(zip(e[0::2], e[1::2], strict=True))
    return g


def from_matrix(file: dict[str, Any]) -> nx.Graph:
    step, e = file["recordsPerEdge"], file["links"]
    g = nx.Graph()
    g.add_edges_from(zip(e[0::step], e[1::step], strict=True))  # 1-based Matrix Market indices
    return g


def build(e: Entry, force: bool) -> tuple[nx.Graph, str, str | None]:
    """The raw graph, where it came from, and its community attribute's meaning (if any)."""
    if e.kind == "benchmark":
        file = _json(f"{DEMO}{e.ref}.json", CACHE / "benchmark" / f"{e.ref}.json", force)
        return from_benchmark(file), BENCHMARK_CREDIT, None
    if e.kind == "data":
        file = _json(f"{DEMO}data/{e.ref}.json", CACHE / "data" / f"{e.ref}.json", force)
        if str(file.get("license", "")).startswith("WordNet"):
            OUT.mkdir(parents=True, exist_ok=True)
            notice = _get(f"{DEMO}data/WORDNET-LICENSE.txt", CACHE / "data" / "WORDNET-LICENSE.txt", force)
            (OUT / "WORDNET-LICENSE.txt").write_bytes(notice)
        g = from_data(file)
        has = any("community" in d for _, d in g.nodes(data=True))
        return (
            g,
            f"{file.get('source', '')} ({file.get('license', 'no license given')})",
            (file.get("colorBy") if has else None),
        )
    if e.kind == "matrix":
        cache = CACHE / "matrix" / f"{e.ref.replace('/', '__')}.json"
        file = _json(f"{MIRROR}{e.ref}/index.js", cache, force)
        return from_matrix(file), f"{SUITESPARSE_CREDIT}: {e.ref}", None
    g = GENERATORS[e.ref]()
    source = GENERATED_CREDIT.get(e.ref, "seeded generator (exact port of loadGraph.js / ngraph.generators)")
    return g, source, "group" if e.ref == "groups8x250" else None


def largest_component(g: nx.Graph) -> tuple[nx.Graph, int, int]:
    """Simple graph of the largest component, nodes renumbered 0..n-1; vertices dropped; components."""
    g = nx.Graph(g)
    g.remove_edges_from(list(nx.selfloop_edges(g)))
    parts = list(nx.connected_components(g))
    keep = max(parts, key=len)
    index = {v: k for k, v in enumerate(sorted(keep))}  # source order: vertex k stays near row k
    h = nx.Graph()
    h.add_nodes_from((index[v], g.nodes[v]) for v in sorted(keep))
    h.add_edges_from((index[a], index[b]) for a, b in g.subgraph(keep).edges())
    return h, g.number_of_nodes() - len(keep), len(parts)


def write_graphml(path: Path, g: nx.Graph, comment: str) -> None:
    """Stream GraphML with optional "label" (string) and "community" (long) node attributes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = g.number_of_nodes()
    labels = nx.get_node_attributes(g, "label")
    comm = nx.get_node_attributes(g, "community")
    if comm and len(comm) < n:  # unlabelled vertices get their own group, so the attribute is total
        spare = max(comm.values()) + 1
        comm = {v: comm.get(v, spare) for v in range(n)}
    tmp = path.with_suffix(".part")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        fh.write(f"<!-- {xml_escape(comment).replace('--', '- -')} -->\n")
        fh.write('<graphml xmlns="http://graphml.graphdrawing.org/xmlns">\n')
        if labels:
            fh.write('<key id="label" for="node" attr.name="label" attr.type="string"/>\n')
        if comm:
            fh.write('<key id="community" for="node" attr.name="community" attr.type="long"/>\n')
        fh.write(f'<graph id={quoteattr(path.stem)} edgedefault="undirected">\n')
        for v in range(n):
            data = ""
            if v in labels:
                data += f'<data key="label">{xml_escape(labels[v])}</data>'
            if v in comm:
                data += f'<data key="community">{comm[v]}</data>'
            fh.write(f'<node id="n{v}">{data}</node>\n' if data else f'<node id="n{v}"/>\n')
        fh.writelines(f'<edge source="n{a}" target="n{b}"/>\n' for a, b in g.edges())
        fh.write("</graph>\n</graphml>\n")
    tmp.replace(path)


MANIFEST_FIELDS = [
    "name",
    "title",
    "group",
    "vertices",
    "edges",
    "dropped",
    "components",
    "community",
    "source",
]


def fetch(e: Entry, force: bool) -> dict[str, Any]:
    raw, source, community = build(e, force)
    g, dropped, parts = largest_component(raw)
    comment = f"{e.title} from anvaka/graph-drawing-libraries; {source}. Converted by {Path(__file__).name}"
    write_graphml(OUT / f"{e.name}.graphml", g, comment)
    return {
        "name": e.name,
        "title": e.title,
        "group": e.group,
        "vertices": g.number_of_nodes(),
        "edges": g.number_of_edges(),
        "dropped": dropped,
        "components": parts,
        "community": community or "",
        "source": source,
    }


def _update_manifest(rows: list[dict[str, Any]]) -> None:
    path = OUT / "manifest.csv"
    old: dict[str, dict[str, Any]] = {}
    if path.exists():
        with open(path, newline="") as fh:
            old = {r["name"]: r for r in csv.DictReader(fh)}
    old.update({r["name"]: r for r in rows})
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(old[e.name] for e in CATALOGUE if e.name in old)


# ---------------------------------------------------------------- CLI

app = typer.Typer(add_completion=False, rich_markup_mode="rich")


@app.command(help="Download the graphs of anvaka/graph-drawing-libraries and convert them to GraphML.")
def main(
    names: Annotated[
        list[str] | None, typer.Argument(help="Graphs to fetch (default: all).", show_default=False)
    ] = None,
    force: Annotated[bool, typer.Option("--force", help="Download again even if cached.")] = False,
    list_graphs: Annotated[bool, typer.Option("--list", help="List the graphs and exit.")] = False,
) -> None:
    console = Console(stderr=True, highlight=False)
    if list_graphs:
        table = Table(header_style="bold")
        for col in ("name", "picker title", "group", "kind"):
            table.add_column(col, no_wrap=True)
        for e in CATALOGUE:
            table.add_row(e.name, e.title, e.group, e.kind)
        Console().print(table)
        return
    names = names or []
    unknown = [n for n in names if n not in BY_NAME]
    if unknown:
        console.print(f"[bold red]error:[/] unknown graph(s): {escape(', '.join(unknown))} (see --list)")
        raise typer.Exit(2)

    entries = [BY_NAME[n] for n in names] if names else CATALOGUE
    rows: list[dict[str, Any]] = []
    failed: list[tuple[str, str]] = []
    progress = Progress(
        TextColumn("{task.description}"), BarColumn(), MofNCompleteColumn(),
        console=console, transient=True, disable=not console.is_terminal,
    )  # fmt: skip
    with progress:
        task = progress.add_task("fetching", total=len(entries))
        for e in entries:
            progress.update(task, description=e.name)
            try:
                rows.append(fetch(e, force))
            except (OSError, ValueError, KeyError) as exc:
                failed.append((e.name, str(exc)))
            progress.advance(task)
    if rows:
        _update_manifest(rows)

    title = f"Graphs written to {OUT.relative_to(HERE.parent)}/"
    table = Table(title=title, title_justify="left", header_style="bold")
    for col, justify in (
        ("graph", "left"), ("group", "left"), ("|V|", "right"), ("|E|", "right"),
        ("dropped", "right"), ("pieces", "right"), ("community", "left"),
    ):  # fmt: skip
        table.add_column(col, justify=justify, no_wrap=True)
    for r in rows:
        table.add_row(
            r["name"], r["group"], f"{r['vertices']:,}", f"{r['edges']:,}",
            f"{r['dropped']:,}" if r["dropped"] else "", str(r["components"]) if r["components"] > 1 else "",
            r["community"],
        )  # fmt: skip
    if rows:
        console.print(table)
    for name, message in failed:
        console.print(f"[bold red]failed:[/] {escape(name)}: {escape(message)}", soft_wrap=True)
    if failed:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
