# graph-draw

Automatic graph layout for Typst. Give it the edges, and it places the nodes: each node is laid out as a box of its measured size, so labels don't overlap, and edges come out even in length. It runs graph-draw's elastic multi-scale layout (D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009) as a WebAssembly plugin, so it needs nothing outside Typst.

```typ
#import "@local/graph-draw:0.1.0": graph-draw

#graph-draw(
  (("a", "b"), ("b", "c"), ("c", "d"), ("d", "a"), ("a", "c", [x]), ("b", "b"), ("c", "e")),
  nodes: (a: [A rather long label], b: [B], c: [Another one]),
  directed: true,
)
```

Nodes only named in an edge are labelled with their name. An edge is `(a, b)`, or `(a, b, label)` for a labelled edge.

## `graph-draw`

| Argument | Meaning |
|---|---|
| `edges` | `(a, b)` or `(a, b, label)`; names are strings or integers |
| `nodes` | node names to labels, `(a: [Alpha], ...)`, or an array of names; sets the order and labels (optional) |
| `directed` | draw arrowheads (default `false`); direction doesn't affect the layout |
| `node` | draws a node from its label (default: a thin box, `default-node`) |
| `edge-stroke` | the edges' stroke (default `0.6pt + black`) |
| `arrow-size` | the length of an arrowhead (default `5pt`) |
| `gap` | space wanted between the boxes of adjacent nodes (default `2.5em`) |
| `preset` | `"diagram"` (default), `"mindmap"` for trees, `"default"` or `"thesis"` |
| `seed` | an integer; the same seed gives the same layout (default `0`) |
| `settings` | any other graph-draw setting, e.g. `(restarts: 1)` |

Edges are straight, clipped at the node boxes. Loops and repeated edges are drawn but don't affect the layout. Several components are laid out separately and packed in rows.

**Speed.** Typst interprets WebAssembly, so the layout runs about 25 times slower than natively. A 20-node diagram takes about a third of a second, a 40-node one about 1 s, a 100-node one about 5 s. The `diagram` preset tries 8 starts and keeps the best; `settings: (restarts: 1)` is about 8 times faster, at some cost in crossings. Typst caches the result, so `typst watch` doesn't lay a graph out again until it changes.

## With CeTZ or Fletcher

`arrange` lays out the graph and returns each node's centre, `name: (x, y)`, measured from the top left, so any drawing package can draw it. It needs context, and its `node` argument should draw the node the size it will be drawn:

```typ
#import "@local/graph-draw:0.1.0": arrange
#import "@preview/fletcher:0.6.0": diagram, node, edge

#let labels = (a: [Alpha], b: [Beta], c: [Gamma], d: [Delta])
#let edges = (("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"))
#context {
  let at = arrange(edges, nodes: labels, node: l => box(inset: 6pt, l))
  diagram(
    node-stroke: 0.6pt,
    ..at.pairs().map(((k, p)) => node(p, labels.at(k), name: label(k))),
    ..edges.map(((a, b)) => edge(label(a), label(b), "-|>")),
  )
}
```

In CeTZ, whose y axis points up, place each node at `(x.pt(), -y.pt())` on a `canvas(length: 1pt)`.

`layout(n, edges, sizes: ..., gap: ..., preset: ..., seed: ..., settings: ...)` is the lowest level: vertices numbered from 0, edges as pairs of numbers, sizes as `(width, height)` lengths, and the centres returned as `(x, y)` lengths.

## Building

The plugin is built from the repository's Rust core: `make` in `typst/` builds `graph_draw.wasm`, and `make install` installs the package as `@local/graph-draw:0.1.0`.
