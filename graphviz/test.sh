#!/bin/sh
# Checks the installed graphdraw engine through Graphviz's own commands: make test.
set -u
DOT=${DOT:-dot}
NEATO=$(dirname "$(command -v "$DOT")")/neato
fail=0
report() { if [ "$2" -eq 0 ]; then echo "ok   $1"; else echo "FAIL $1"; fail=1; fi; }

# The nodes drawn in -Tjson on stdin: exactly $1 of them, and no two boxes overlapping.
NO_OVERLAP='
import json, sys
g = json.load(sys.stdin)
boxes = []
for o in g.get("objects", []):
    if "pos" in o:
        x, y = map(float, o["pos"].split(","))
        w, h = 72 * float(o["width"]), 72 * float(o["height"])
        boxes.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
assert len(boxes) == int(sys.argv[1]), len(boxes)
for i, a in enumerate(boxes):
    for b in boxes[i + 1:]:
        assert not (a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5), (a, b)
'
# drawn N graph [options...]: lay out the graph, and check its N boxes
drawn() {
  n=$1
  graph=$2
  shift 2
  echo "$graph" | "$DOT" -Kgraphdraw -Tjson "$@" 2>/dev/null | python3 -c "$NO_OVERLAP" "$n" 2>/dev/null
}
plain() {
  graph=$1
  shift
  echo "$graph" | "$DOT" -Kgraphdraw -Tplain "$@" 2>&1
}

G='graph { node [shape=box]; a [label="A rather long label"]; b [label="B"]; c [label="Another label"];
  d [label="D"]; e [label="E e e e e"]; a -- b -- c -- d -- e -- a; a -- c; b -- d; c -- e }'

"$DOT" -Kgraphdraw -Tdot </dev/null 2>&1 | grep -q "not recognized"
[ $? -ne 0 ]; report "the engine is registered" $?
drawn 5 "$G"; report "boxes don't overlap" $?
echo "$G" | "$NEATO" -Kgraphdraw -Tjson 2>/dev/null | python3 -c "$NO_OVERLAP" 5 2>/dev/null
report "neato -Kgraphdraw too" $?
[ "$(plain "$G")" = "$(plain "$G")" ]; report "the same drawing every time" $?
[ "$(plain "$G" -Gstart=3)" != "$(plain "$G")" ]; report "start sets the seed" $?
drawn 5 "$G" -Ggd_preset=mindmap; report "gd_preset=mindmap" $?
a=$(plain "$G" | head -1 | cut -d' ' -f3)
b=$(plain "$G" -Ggd_gap=2 | head -1 | cut -d' ' -f3)
python3 -c 'import sys; assert float(sys.argv[2]) > 1.5 * float(sys.argv[1])' "$a" "$b"
report "gd_gap spreads the drawing" $?
plain "$G" -Ggd_settings='{"restarts": 1}' | grep -q "^graph"; report "gd_settings are passed on" $?
plain "$G" -Ggd_settings='{"no_such": 1}' | grep -q "graphdraw: invalid settings"; report "unknown settings are refused" $?
drawn 5 "$G" -Gsplines=true; report "splines=true" $?
# Edges are routed by default, with room for the router; a given esep is kept.
GRID='graph { node [shape=box]; a [label="a long label"]; c [label="another long label"]; a -- b -- c -- d -- a; a -- c; b -- e -- f -- c; e -- d }'
! echo "$GRID" | "$DOT" -Kgraphdraw -Tsvg 2>&1 >/dev/null | grep -q "falling back"; report "edges are routed by default" $?
echo "$GRID" | "$DOT" -Kgraphdraw -Gesep=+200 -Tsvg 2>&1 >/dev/null | grep -q "falling back"; report "esep is kept" $?
# Above the size limit, straight lines unless splines is set: a path of 400 nodes, with esep
# so large the router would fall back (and say so) if it ran.
BIG="graph { $(i=0; while [ $i -lt 400 ]; do printf 'n%d -- n%d; ' $i $((i + 1)); i=$((i + 1)); done) }"
! echo "$BIG" | "$DOT" -Kgraphdraw -Gesep=+200 -Tsvg 2>&1 >/dev/null | grep -q "falling back"; report "large graphs keep straight lines" $?
echo "$BIG" | "$DOT" -Kgraphdraw -Gesep=+200 -Gsplines=true -Tsvg 2>&1 >/dev/null | grep -q "falling back"; report "splines=true routes them anyway" $?
drawn 3 'digraph { a -> b -> c -> a; a -> a; a -> b; b -> a }'; report "a digraph, loops, repeated edges" $?
drawn 5 'graph { a -- b; c -- d; e }'; report "several components" $?
echo 'graph { a }' | "$DOT" -Kgraphdraw -Tsvg >/dev/null && echo 'graph { }' | "$DOT" -Kgraphdraw -Tsvg >/dev/null
report "one node, and none" $?
exit $fail
