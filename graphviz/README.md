# graphdraw: a Graphviz layout engine

graph-draw's elastic multi-scale layout (D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009) as a Graphviz layout plugin, beside neato and sfdp. It runs the Rust core ([`rust/`](../rust/README.md)), linked in statically, and lays out each node as a box of its Graphviz size, so labelled nodes don't overlap.

```bash
dot -Kgraphdraw -Tsvg diagram.gv > diagram.svg
neato -Kgraphdraw -Tpng diagram.gv > diagram.png    # any Graphviz command, any output format
```

On 285 graphs of labelled boxes its drawings score better than neato's, sfdp's, fdp's and dot's, mostly through much more even edges. neato and sfdp with `overlap=prism` draw fewer crossings, though, and on large graphs sfdp is faster and better ([`docs/graphviz/`](../docs/graphviz/README.md)).

## Attributes

| Graph attribute | Meaning |
|---|---|
| `gd_preset` | `diagram` (default), `mindmap` (trees), `default` or `thesis` |
| `gd_gap` | space wanted between the boxes of adjacent nodes, in inches (default 0.5) |
| `gd_settings` | any other graph-draw setting, as a JSON object: `gd_settings="{\"restarts\": 4}"` |
| `start` | the seed, an integer (default 0); the same seed gives the same layout everywhere |
| `splines` | edges are routed as neato routes them: `true` (round the boxes), `line`, `polyline`, `ortho`, `curved`. Unset: `true` for graphs of at most 600 nodes and edges together, `line` above that, since routing takes minutes at a thousand nodes |
| `esep` | the room neato's router keeps round each box: `+1` point by default (neato's own `+3.2` would make it give up and draw straight lines) |

Node sizes come from Graphviz (`label`, `shape`, `width`, `height`, `fixedsize`, fonts). Several components are laid out separately and packed in rows. Edge direction is passed to the core tail to head, but only its directed settings (`flow_tilt`, `flow_gap` in `gd_settings`) use it; loops and repeated edges don't affect the layout (they are still drawn). Clusters, pinned positions (`pos`, `pin`) and edge lengths (`len`) are not used.

## Building and installing

Needs a C compiler, cargo, and Graphviz with its development files (`libgraphviz-dev` on Debian and Ubuntu); `pkg-config libgvc` must find it.

```bash
make            # builds the core with cargo, then libgvplugin_graphdraw.so.8
make install    # copies it into Graphviz's plugin directory and runs `dot -c` (may need sudo)
make test       # checks it through dot and neato
```

For a Graphviz installed under a prefix of your own: `make install GRAPHVIZ=/path/to/prefix`.

## How it fits into Graphviz

Graphviz loads layout engines as plugins (`gvplugin_graphdraw_LTX_library`). The engine starts as neato does: it binds Graphviz's node and edge records and sizes each node. It then hands the nodes' boxes and the edges to `gd_layout` and stores the positions. Edges are routed by neato's own router (`spline_edges`, which the neato plugin exports), so `splines` works as it does in neato. If that router can't be found, edges are drawn straight and loops round the node's right side.

Graphviz doesn't install the headers for its layout helpers (`common_init_node`, `gv_nodesize`, `gv_postprocess`, ...), so the plugin declares them as libgvc exports them. It was built and tested against Graphviz 16.1.2. The plugin exports only its library record, and the Rust core's symbols stay inside.
