import assert from "node:assert/strict";
import { test } from "node:test";
import { layout } from "../src/index.js";

test("a cycle of boxes, the same for the same seed", () => {
  const edges = [0, 1, 1, 2, 2, 3, 3, 4, 4, 0];
  const sizes = new Array(10).fill(40);
  const a = layout(5, edges, sizes, { preset: "diagram", seed: 3 });
  assert.equal(a.length, 10);
  assert.ok(a.every(Number.isFinite));
  assert.deepEqual(layout(5, Uint32Array.from(edges), Float64Array.from(sizes), { preset: "diagram", seed: 3 }), a);
});

test("points, and no vertices", () => {
  assert.equal(layout(3, [0, 1, 1, 2]).length, 6);
  assert.equal(layout(0, []).length, 0);
});

test("bad input is refused", () => {
  assert.throws(() => layout(2, [0, 0]), /loop/i);
  assert.throws(() => layout(2, [0, 1], null, { no_such_setting: 1 }));
});
