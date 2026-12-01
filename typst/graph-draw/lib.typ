// graph-draw: automatic graph layout in Typst (research program 5.4).
//
// The layout is graph-draw's elastic multi-scale algorithm (D. M. Klein, MSc thesis, Lakehead
// University, 2009) with its diagram extensions, run by the Rust core as a Typst plugin. Each
// node is laid out as a box of its measured size, so labelled nodes don't overlap.

#let _plugin = plugin("graph_draw.wasm")

// A length in pt; lengths in em need context.
#let _pt(x) = if type(x) != length { float(x) } else if x.em == 0 { x.abs.pt() } else { x.to-absolute().pt() }

/// Lays out a graph and returns each vertex's centre, as `(x, y)` lengths.
///
/// - n (int): the number of vertices, numbered from 0.
/// - edges (array): pairs `(i, j)` of vertex numbers. No loops or repeated pairs.
/// - sizes (array, none): each vertex's box `(width, height)`, or `none` for points.
/// - gap (length): space wanted between the boxes of adjacent vertices.
/// - preset (str): `"diagram"`, `"mindmap"` (trees), `"default"` or `"thesis"`.
/// - seed (int): the same seed gives the same layout.
/// - settings (dictionary): any other graph-draw settings, e.g. `(restarts: 4)`.
///
/// Lengths in `em` need context: call it inside `context`.
#let layout(n, edges, sizes: none, gap: 0.5in, preset: "diagram", seed: 0, settings: (:)) = {
  if n == 0 { return () }
  let request = (
    n: n,
    edges: edges,
    sizes: if sizes == none { none } else { sizes.map(((w, h)) => (_pt(w), _pt(h))) },
    settings: (preset: preset, seed: seed, edge_strut_length: _pt(gap)) + settings,
  )
  let flat = json(_plugin.layout(bytes(json.encode(request, pretty: false))))
  range(n).map(i => (flat.at(2 * i) * 1pt, flat.at(2 * i + 1) * 1pt))
}

/// The default node: its label in a thin box.
#let default-node(label) = box(
  stroke: 0.6pt,
  inset: (x: 6pt, y: 4pt),
  radius: 2pt,
  fill: white,
  label,
)

// Where the line from centre c towards point p leaves the w x h box round c.
#let _clip(c, p, w, h) = {
  let dx = p.at(0) - c.at(0)
  let dy = p.at(1) - c.at(1)
  let tx = if dx == 0pt { float.inf } else { (w / 2) / calc.abs(dx) }
  let ty = if dy == 0pt { float.inf } else { (h / 2) / calc.abs(dy) }
  let t = calc.min(tx, ty, 1.0)
  (c.at(0) + dx * t, c.at(1) + dy * t)
}

#let _arrow(tip, from, size, fill) = {
  let dx = tip.at(0) - from.at(0)
  let dy = tip.at(1) - from.at(1)
  let len = calc.sqrt(calc.pow(dx.pt(), 2) + calc.pow(dy.pt(), 2))
  if len == 0 { return (none, tip) }
  let (ux, uy) = (dx.pt() / len, dy.pt() / len)
  let back = (tip.at(0) - size * ux, tip.at(1) - size * uy)
  let half = size * 0.4
  let head = polygon(
    fill: fill,
    stroke: none,
    tip,
    (back.at(0) - half * uy, back.at(1) + half * ux),
    (back.at(0) + half * uy, back.at(1) - half * ux),
  )
  (head, (tip.at(0) - 0.8 * size * ux, tip.at(1) - 0.8 * size * uy))
}

// The nodes in order, their labels and the parsed edges: those given, then those first named
// by an edge, labelled with their name.
#let _parse(edges, nodes) = {
  let names = ()
  let labels = (:)
  let given = if type(nodes) == dictionary { nodes } else { nodes.map(k => (str(k), [#k])).to-dict() }
  for (k, v) in given {
    names.push(k)
    labels.insert(k, v)
  }
  let parsed = ()
  for e in edges {
    assert(
      type(e) == array and (e.len() == 2 or e.len() == 3),
      message: "an edge is (a, b) or (a, b, label), not " + repr(e),
    )
    let (a, b) = (str(e.at(0)), str(e.at(1)))
    for k in (a, b) {
      if k not in labels {
        names.push(k)
        labels.insert(k, [#k])
      }
    }
    parsed.push((a, b, e.at(2, default: none)))
  }
  (names, labels, parsed)
}

// Lays out the drawn nodes: their sizes and centres, within the drawing's top-left bounds.
#let _arrange(names, parsed, sizes, gap, preset, seed, settings) = {
  let index = names.enumerate().map(((i, k)) => (k, i)).to-dict()
  // each pair once, whatever its direction or multiplicity; no loops
  let pairs = ()
  let seen = (:)
  for (a, b, _) in parsed {
    let (i, j) = (index.at(a), index.at(b))
    let key = str(calc.min(i, j)) + "-" + str(calc.max(i, j))
    if i != j and key not in seen {
      seen.insert(key, true)
      pairs.push((i, j))
    }
  }
  let pos = layout(names.len(), pairs, sizes: sizes, gap: gap, preset: preset, seed: seed, settings: settings)
  let x0 = calc.min(..pos.zip(sizes).map(((p, s)) => p.at(0) - s.at(0) / 2))
  let y0 = calc.min(..pos.zip(sizes).map(((p, s)) => p.at(1) - s.at(1) / 2))
  let x1 = calc.max(..pos.zip(sizes).map(((p, s)) => p.at(0) + s.at(0) / 2))
  let y1 = calc.max(..pos.zip(sizes).map(((p, s)) => p.at(1) + s.at(1) / 2))
  (pos.map(p => (p.at(0) - x0, p.at(1) - y0)), (x1 - x0, y1 - y0))
}

/// Lays out a graph of named nodes and returns each node's centre, `name: (x, y)`, measured
/// from the top left of the drawing, for drawing with CeTZ, Fletcher or by hand. Needs context.
///
/// - edges, nodes: as for `graph-draw`.
/// - node (function): the node as it will be drawn, from its label; only its size is used.
/// - gap, preset, seed, settings: as for `layout`.
#let arrange(edges, nodes: (:), node: default-node, gap: 2.5em, preset: "diagram", seed: 0, settings: (:)) = {
  let (names, labels, parsed) = _parse(edges, nodes)
  if names.len() == 0 { return (:) }
  let sizes = names.map(k => {
    let s = measure(node(labels.at(k)))
    (s.width, s.height)
  })
  let (at, _) = _arrange(names, parsed, sizes, gap, preset, seed, settings)
  names.zip(at).to-dict()
}

/// Draws a graph, laid out by graph-draw.
///
/// - edges (array): `(a, b)` or `(a, b, label)`, where `a` and `b` name nodes (strings or
///   integers). Nodes only named here are labelled with their name.
/// - nodes (dictionary, array): node names to labels, or an array of names. Sets the order
///   and labels of nodes; optional.
/// - directed (bool): draw arrowheads. Direction doesn't affect the layout.
/// - node (function): draws a node from its label.
/// - edge-stroke (stroke): the edges' stroke.
/// - arrow-size (length): the length of an arrowhead.
/// - gap, preset, seed, settings: as for `layout`.
#let graph-draw(
  edges,
  nodes: (:),
  directed: false,
  node: default-node,
  edge-stroke: 0.6pt + black,
  arrow-size: 5pt,
  gap: 2.5em,
  preset: "diagram",
  seed: 0,
  settings: (:),
) = context {
  let (names, labels, parsed) = _parse(edges, nodes)
  if names.len() == 0 { return }
  let index = names.enumerate().map(((i, k)) => (k, i)).to-dict()
  let bodies = names.map(k => node(labels.at(k)))
  let sizes = bodies.map(b => {
    let s = measure(b)
    (s.width, s.height)
  })
  let (at, (width, height)) = _arrange(names, parsed, sizes, gap, preset, seed, settings)
  let fill = if type(edge-stroke) == stroke and edge-stroke.paint != auto { edge-stroke.paint } else if type(
      edge-stroke,
    ) == color { edge-stroke } else { black }

  let loops = (:)
  let drawn = ()
  let notes = ()
  for (a, b, label) in parsed {
    let (i, j) = (index.at(a), index.at(b))
    let (c, (w, h)) = (at.at(i), sizes.at(i))
    if i == j {
      let k = loops.at(a, default: 0)
      loops.insert(a, k + 1)
      let d = 12pt * (k + 1)
      let start = (c.at(0) + w / 2, c.at(1) - h / 4)
      let end = (c.at(0) + w / 2, c.at(1) + h / 4)
      let c1 = (start.at(0) + d, start.at(1) - d)
      let c2 = (end.at(0) + d, end.at(1) + d)
      let stop = end
      if directed {
        let (head, base) = _arrow(end, c2, arrow-size, fill)
        drawn.push(place(head))
        stop = base
      }
      drawn.push(place(curve(stroke: edge-stroke, curve.move(start), curve.cubic(c1, c2, stop))))
      if label != none { notes.push(((start.at(0) + 0.75 * d, c.at(1)), label)) }
      continue
    }
    let (d, (wd, hd)) = (at.at(j), sizes.at(j))
    let p = _clip(c, d, w, h)
    let q = _clip(d, c, wd, hd)
    let stop = q
    if directed {
      let (head, base) = _arrow(q, p, arrow-size, fill)
      if head != none { drawn.push(place(head)) }
      stop = base
    }
    drawn.push(place(line(start: p, end: stop, stroke: edge-stroke)))
    if label != none { notes.push((((p.at(0) + q.at(0)) / 2, (p.at(1) + q.at(1)) / 2), label)) }
  }

  box(width: width, height: height, {
    for e in drawn { e }
    for (body, c, (w, h)) in bodies.zip(at, sizes) {
      place(top + left, dx: c.at(0) - w / 2, dy: c.at(1) - h / 2, body)
    }
    for (m, label) in notes {
      let b = box(fill: white, inset: 1.5pt, text(0.8em, label))
      let s = measure(b)
      place(top + left, dx: m.at(0) - s.width / 2, dy: m.at(1) - s.height / 2, b)
    }
    // the layout, for typst query: centres and sizes in pt, as drawn
    [#metadata((
      names: names,
      centres: at.map(p => (p.at(0).pt(), p.at(1).pt())),
      sizes: sizes.map(s => (s.at(0).pt(), s.at(1).pt())),
      edges: parsed.map(((a, b, _)) => (index.at(a), index.at(b))),
    )) <graph-draw>]
  })
}
