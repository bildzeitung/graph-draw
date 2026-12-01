#import "/graph-draw/lib.typ": arrange
#import "@preview/fletcher:0.6.0" as fletcher: diagram, node, edge
#import "@preview/cetz:0.5.3"
#set page(width: auto, height: auto, margin: 1em)
#let labels = (a: [Alpha], b: [Beta], c: [Gamma], d: [Delta], e: [$x^2$])
#let edges = (("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e"))

// Fletcher: node positions as lengths
#context {
  let at = arrange(edges, nodes: labels, node: l => box(inset: 6pt, l))
  diagram(
    node-stroke: 0.6pt,
    ..at.pairs().map(((k, p)) => node(p, labels.at(k), name: label(k))),
    ..edges.map(((a, b)) => edge(label(a), label(b), "-|>")),
  )
}

// CeTZ: y points up, so flip it
#context {
  let at = arrange(edges, nodes: labels, node: l => box(inset: 6pt, l))
  cetz.canvas(length: 1pt, {
    import cetz.draw: *
    for (k, (x, y)) in at { content((x.pt(), -y.pt()), labels.at(k), frame: "rect", padding: 6pt, name: k) }
    for (a, b) in edges { line(a, b, mark: (end: ">")) }
  })
}
