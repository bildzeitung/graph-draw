"""Command-line interface: GraphML + config -> SVG."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .config import DEFAULT_CONFIG_TOML, load_config
from .graph import UnsupportedGraphError, layout_graph, load_graphml
from .svg import render_svg


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="graph-draw",
        description="Lay out a connected, undirected GraphML graph with the elastic-based "
        "multi-scale algorithm (Klein, 2009) and write it as SVG.",
    )
    p.add_argument("input", nargs="?", type=Path, help="input GraphML file")
    p.add_argument("-c", "--config", type=Path, help="TOML config file with [layout] and [render] sections")
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output SVG file (default: input name with .svg, '-' for stdout)",
    )
    p.add_argument("--seed", type=int, help="random seed (overrides layout.seed)")
    p.add_argument("-v", "--verbose", action="store_true", help="print progress to stderr")
    p.add_argument(
        "--print-default-config",
        action="store_true",
        help="print a commented default config and exit",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.print_default_config:
        sys.stdout.write(DEFAULT_CONFIG_TOML)
        return 0
    if args.input is None:
        parser.error("the input GraphML file is required")

    try:
        cfg = load_config(args.config)
    except (OSError, ValueError) as exc:
        print(f"graph-draw: config error: {exc}", file=sys.stderr)
        return 2
    if args.seed is not None:
        cfg.layout.seed = args.seed

    def progress(msg: str) -> None:
        if args.verbose:
            print(msg, file=sys.stderr)

    try:
        g = load_graphml(args.input)
    except Exception as exc:  # networkx raises a variety of parse errors
        print(f"graph-draw: cannot read {args.input}: {exc}", file=sys.stderr)
        return 1

    t0 = time.perf_counter()
    try:
        laid_out = layout_graph(
            g,
            cfg.layout,
            label_attribute=cfg.render.label_attribute,
            progress=progress,
        )
    except UnsupportedGraphError as exc:
        print(f"graph-draw: {args.input}: {exc}", file=sys.stderr)
        return 1
    progress(f"layout took {time.perf_counter() - t0:.2f}s")

    svg = render_svg(laid_out, cfg.render)
    if args.output is not None and str(args.output) == "-":
        sys.stdout.write(svg)
    else:
        out = args.output or args.input.with_suffix(".svg")
        out.write_text(svg, encoding="utf-8")
        progress(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
