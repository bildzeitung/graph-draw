import assert from "node:assert/strict";
import { test } from "node:test";
import loaders from "../src/index.js";
import { intersectBox, levelGraph, orient, place } from "../src/graph.js";

// A flowchart as Mermaid hands it to a layout, after the nodes and edge labels are measured.
function flowchart() {
  return {
    type: "flowchart-v2",
    direction: "TB",
    config: {},
    nodes: [
      { id: "A", width: 80, height: 40 },
      { id: "B", width: 120, height: 40 },
      { id: "C", width: 60, height: 60 },
      { id: "D", width: 90, height: 40, parentId: "S" },
      { id: "E", width: 90, height: 40, parentId: "S" },
      { id: "S", isGroup: true, label: "Shops" },
    ],
    edges: [
      { id: "e1", start: "A", end: "B", label: "go", width: 30, height: 18 },
      { id: "e2", start: "B", end: "C" },
      { id: "e3", start: "B", end: "C" }, // a repeated pair
      { id: "e4", start: "C", end: "C" }, // a loop
      { id: "e5", start: "D", end: "E" },
      { id: "e6", start: "C", end: "S" }, // to a group
    ],
  };
}

const boxOf = (n) => [n.x - n.width / 2, n.y - n.height / 2, n.x + n.width / 2, n.y + n.height / 2];
const overlap = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

test("three loaders, by name", () => {
  assert.deepEqual(
    loaders.map((l) => l.name),
    ["graph-draw", "graph-draw.diagram", "graph-draw.mindmap"],
  );
});

test("each level: its members and labels; loops and repeated pairs are left out", () => {
  const data = flowchart();
  const sizeOf = (n) => (n.isGroup ? [200, 80] : [n.width, n.height]);
  const top = levelGraph(data, null, sizeOf);
  // A B C S, the label of e1
  assert.deepEqual([...top.index.keys()], ["A", "B", "C", "S", "edge-label:e1"]);
  assert.deepEqual(top.sizes.slice(6, 10), [200, 80, 30, 18]);
  const pairs = [];
  for (let k = 0; k < top.edges.length; k += 2) pairs.push([top.edges[k], top.edges[k + 1]].sort().join("-"));
  // A-label, label-B, B-C, C-S
  assert.deepEqual(pairs, ["0-4", "1-4", "1-2", "2-3"]);
  const inner = levelGraph(data, "S", sizeOf);
  assert.deepEqual([...inner.index.keys()], ["D", "E"]);
  assert.deepEqual([...inner.edges], [0, 1]);
});

test("nodes and labels are kept apart, groups wrap their members", () => {
  const data = place(flowchart());
  const nodes = data.nodes.filter((n) => !n.isGroup);
  for (let i = 0; i < nodes.length; i++)
    for (let j = i + 1; j < nodes.length; j++) assert.ok(!overlap(boxOf(nodes[i]), boxOf(nodes[j])), `${i} ${j}`);
  const label = { x: data.edges[0].x, y: data.edges[0].y, width: 30, height: 18 };
  nodes.forEach((n) => assert.ok(!overlap(boxOf(label), boxOf(n))));
  const s = boxOf(data.nodes.find((n) => n.id === "S"));
  for (const id of ["D", "E"]) {
    const b = boxOf(data.nodes.find((n) => n.id === id));
    assert.ok(s[0] < b[0] && s[1] < b[1] && s[2] > b[2] && s[3] > b[3]);
  }
  // Nothing outside the group lies in it.
  for (const id of ["A", "B", "C"]) assert.ok(!overlap(s, boxOf(data.nodes.find((n) => n.id === id))), id);
  assert.ok(!overlap(s, boxOf(label)));
  for (const e of data.edges) assert.ok(e.points.length >= 3 && e.points.every((p) => Number.isFinite(p.x)));
  // The labelled edge runs through its label.
  assert.deepEqual(data.edges[0].points[1], { x: label.x, y: label.y });
});

test("the same diagram gives the same drawing; the seed changes it", () => {
  const xy = (d) => d.nodes.map((n) => [n.x, n.y]);
  assert.deepEqual(xy(place(flowchart())), xy(place(flowchart())));
  assert.notDeepEqual(xy(place(flowchart(), { seed: 1 })), xy(place(flowchart())));
});

test("a mirror image that follows the diagram's direction", () => {
  for (const [direction, axis, sign] of [["TB", 1, 1], ["BT", 1, -1], ["LR", 0, 1], ["RL", 0, -1]]) {
    const data = { type: "flowchart-v2", direction, edges: [{ start: "a", end: "b" }] };
    const at = (id) => ({ a: 0, b: 1 })[id];
    for (const pos of [[0, 0, 3, 4], [0, 0, -3, -4]]) {
      const out = orient(Float64Array.from(pos), data, at);
      assert.ok(sign * (out[2 + axis] - out[axis]) > 0, `${direction} ${pos}`);
    }
  }
  const mindmap = { type: "mindmap", direction: "TB", edges: [{ start: "a", end: "b" }] };
  const pos = Float64Array.from([0, 0, 0, -1]);
  assert.equal(orient(pos, mindmap, (id) => ({ a: 0, b: 1 })[id]), pos);
});

test("mindmaps get the mindmap preset, other diagrams the diagram preset", () => {
  const tree = {
    type: "mindmap",
    config: {},
    nodes: Array.from({ length: 6 }, (_, i) => ({ id: `n${i}`, width: 70, height: 30 })),
    edges: [1, 2, 3, 4, 5].map((i) => ({ id: `e${i}`, start: `n${Math.floor((i - 1) / 2)}`, end: `n${i}` })),
  };
  const xy = (d) => d.nodes.map((n) => [n.x, n.y]);
  assert.deepEqual(xy(place(structuredClone(tree))), xy(place(structuredClone(tree), { preset: "mindmap" })));
  assert.notDeepEqual(xy(place(structuredClone(tree))), xy(place(structuredClone(tree), { preset: "diagram" })));
});

test("unknown settings are refused", () => {
  assert.throws(() => place(flowchart(), { settings: { no_such_setting: 1 } }));
});

test("a group's outline is met where the edge leaves it", () => {
  const box = { x: 0, y: 0, width: 100, height: 50 };
  assert.deepEqual(intersectBox(box, { x: 200, y: 0 }), { x: 50, y: 0 });
  assert.deepEqual(intersectBox(box, { x: 0, y: -100 }), { x: 0, y: -25 });
});

test("groups inside groups, and a group of one", () => {
  const data = {
    type: "flowchart-v2",
    direction: "LR",
    config: {},
    nodes: [
      { id: "O", isGroup: true, label: "Outer" },
      { id: "I", isGroup: true, label: "Inner", parentId: "O" },
      { id: "L", isGroup: true, label: "Lone" },
      { id: "a", width: 50, height: 30, parentId: "I" },
      { id: "b", width: 50, height: 30, parentId: "I" },
      { id: "c", width: 50, height: 30, parentId: "O" },
      { id: "d", width: 50, height: 30, parentId: "L" },
      { id: "e", width: 50, height: 30 },
    ],
    edges: [
      { id: "1", start: "a", end: "b" },
      { id: "2", start: "b", end: "c" },
      { id: "3", start: "c", end: "e" },
      { id: "4", start: "e", end: "d" },
    ],
  };
  place(data);
  const at = (id) => boxOf(data.nodes.find((n) => n.id === id));
  const within = (inner, outer) => inner[0] > outer[0] && inner[1] > outer[1] && inner[2] < outer[2] && inner[3] < outer[3];
  for (const [inner, outer] of [["a", "I"], ["b", "I"], ["I", "O"], ["c", "O"], ["d", "L"]]) assert.ok(within(at(inner), at(outer)), `${inner} in ${outer}`);
  for (const [p, q] of [["O", "L"], ["O", "e"], ["L", "e"], ["I", "c"]]) assert.ok(!overlap(at(p), at(q)), `${p} ${q}`);
});
