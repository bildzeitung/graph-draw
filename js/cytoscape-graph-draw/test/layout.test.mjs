import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import cytoscape from "cytoscape";
import graphDraw from "../src/index.js";

cytoscape.use(graphDraw);

// Cytoscape.js instances keep timers running; destroy them so the test process can exit.
const made = [];
afterEach(() => made.splice(0).forEach((cy) => cy.destroy()));

function graph(n, edges, extra = []) {
  const elements = [];
  for (let i = 0; i < n; i++) elements.push({ data: { id: `n${i}`, w: 60 + 10 * (i % 5), h: 30 } });
  edges.forEach(([u, v], k) => elements.push({ data: { id: `e${k}`, source: `n${u}`, target: `n${v}` } }));
  const cy = cytoscape({
    headless: true,
    styleEnabled: true,
    elements: elements.concat(extra),
    style: [{ selector: "node[w]", style: { width: "data(w)", height: "data(h)" } }],
  });
  made.push(cy);
  return cy;
}

const positions = (cy) => cy.nodes().map((n) => [n.position().x, n.position().y]);

function overlaps(cy) {
  const nodes = cy.nodes().filter((n) => !n.isParent());
  let k = 0;
  for (let i = 0; i < nodes.length; i++) {
    for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i].boundingBox();
      const b = nodes[j].boundingBox();
      if (a.x1 < b.x2 - 1e-6 && b.x1 < a.x2 - 1e-6 && a.y1 < b.y2 - 1e-6 && b.y1 < a.y2 - 1e-6) k++;
    }
  }
  return k;
}

// A ring of 12 with chords and a tail.
const ring = Array.from({ length: 12 }, (_, i) => [i, (i + 1) % 12]).concat([[0, 6], [3, 9], [11, 12], [12, 13]]);

test("lays out boxes without overlaps and fires the layout events", () => {
  const cy = graph(14, ring);
  const events = [];
  const layout = cy.layout({ name: "graph-draw", stop: () => events.push("stop") });
  layout.on("layoutstart layoutready", (e) => events.push(e.type));
  layout.run();
  assert.equal(overlaps(cy), 0);
  assert.ok(positions(cy).flat().every(Number.isFinite));
  assert.deepEqual(events, ["layoutstart", "layoutready", "stop"]);
});

test("the same seed gives the same layout", () => {
  const a = graph(14, ring);
  const b = graph(14, ring);
  const c = graph(14, ring);
  a.layout({ name: "graph-draw", seed: 3, fit: false }).run();
  b.layout({ name: "graph-draw", seed: 3, fit: false }).run();
  c.layout({ name: "graph-draw", seed: 4, fit: false }).run();
  assert.deepEqual(positions(a), positions(b));
  assert.notDeepEqual(positions(a), positions(c));
});

test("handles several components, loops, parallel edges and compound parents", () => {
  const edges = [[0, 1], [1, 2], [2, 0], [0, 1], [3, 3], [3, 4], [4, 5]];
  const parent = [{ data: { id: "group" } }];
  const cy = graph(8, edges, parent);
  cy.getElementById("n6").move({ parent: "group" });
  cy.layout({ name: "graph-draw", preset: "mindmap" }).run();
  assert.equal(overlaps(cy), 0);
  assert.ok(positions(cy).flat().every(Number.isFinite));
});

test("edgeGap sets the space between adjacent boxes", () => {
  const gaps = [20, 80].map((edgeGap) => {
    const cy = graph(2, [[0, 1]]);
    cy.layout({ name: "graph-draw", edgeGap, fit: false }).run();
    // Along the line between the centres, less how far each box reaches along it.
    const [p, q] = [cy.$("#n0").position(), cy.$("#n1").position()];
    const [dx, dy] = [q.x - p.x, q.y - p.y];
    const d = Math.hypot(dx, dy);
    const reach = (w, h) => Math.min(w / 2 / Math.abs(dx / d), h / 2 / Math.abs(dy / d));
    return d - reach(60, 30) - reach(70, 30);
  });
  assert.ok(Math.abs(gaps[0] - 20) < 2, `gap ${gaps[0]}`);
  assert.ok(Math.abs(gaps[1] - 80) < 4, `gap ${gaps[1]}`);
});

test("refuses settings it doesn't know", () => {
  const cy = graph(3, [[0, 1], [1, 2]]);
  assert.throws(() => cy.layout({ name: "graph-draw", settings: { long_range_samples: 16 } }).run(), /not ported/);
  assert.throws(() => cy.layout({ name: "graph-draw", preset: "nope" }).run(), /unknown preset/);
});

test("an empty graph is fine", () => {
  const cy = cytoscape({ headless: true });
  made.push(cy);
  cy.layout({ name: "graph-draw" }).run();
});
