// The DOM-free part of the Mermaid layout: Mermaid's LayoutData to graph-draw's input, and the
// positions back to nodes, groups and edges.

import { layout as coreLayout } from "graph-draw-wasm";

// The flow each direction asks for, in SVG coordinates (y grows downward).
const FLOW = { TB: [0, 1], TD: [0, 1], BT: [0, -1], LR: [1, 0], RL: [-1, 0] };
// Space round a group's members, and above them for its title.
export const GROUP_PAD = 12;
export const GROUP_TITLE = 24;

const hasLabel = (edge) => typeof edge.label === "string" && edge.label.replace(/<[^>]*>/g, "").trim() !== "";

/** The diagram's groups as a tree: each node's group, and the chain of groups above it. */
function hierarchy(data) {
  const groups = new Map(data.nodes.filter((n) => n.isGroup).map((g) => [g.id, g]));
  const parent = (id) => {
    const n = data.nodes.find((m) => m.id === id);
    return n && n.parentId && groups.has(n.parentId) ? n.parentId : null;
  };
  const parentOf = new Map(data.nodes.map((n) => [n.id, parent(n.id)]));
  // The chain from a node up to the top: [itself, its group, that group's group, ...].
  const chain = (id) => {
    const out = [id];
    const seen = new Set(out);
    for (let p = parentOf.get(id); p && !seen.has(p); p = parentOf.get(p)) {
      out.push(p);
      seen.add(p);
    }
    return out;
  };
  return { groups, parentOf, chain };
}

/**
 * graph-draw's input for one level of the diagram: the members of `group` (`null` for the top),
 * each a box (`sizes`: nodes as measured, groups as large as their drawn interiors), and a vertex
 * per edge label whose edge belongs to this level, so labels get room of their own and a labelled
 * edge runs through its label. An edge belongs to the level of the innermost group holding both
 * its ends, and joins the members that hold them there. Loops and repeated pairs are left out:
 * the core refuses them.
 */
export function levelGraph(data, group, sizeOf, h = hierarchy(data)) {
  const members = data.nodes.filter((n) => h.parentOf.get(n.id) === group);
  const index = new Map();
  const sizes = [];
  const vertex = (id, [w, ht]) => {
    index.set(id, sizes.length / 2);
    sizes.push(Math.max(0, w || 0), Math.max(0, ht || 0));
  };
  for (const m of members) vertex(m.id, sizeOf(m));
  // The member of this level holding a node, if any.
  const at = (id) => {
    const c = h.chain(id);
    const k = c.indexOf(group);
    const m = group === null ? c[c.length - 1] : k > 0 ? c[k - 1] : undefined;
    return m === undefined ? undefined : index.get(m);
  };
  const edges = [];
  for (const e of data.edges) {
    if (e.isLayoutOnly || e.start === e.end) continue;
    const a = at(e.start);
    const b = at(e.end);
    if (a === undefined || b === undefined || a === b) continue;
    edges.push(e);
    if (hasLabel(e)) vertex(`edge-label:${e.id}`, [e.width, e.height]);
  }
  const pairs = [];
  const seen = new Set();
  const tie = (a, b) => {
    const key = a < b ? `${a} ${b}` : `${b} ${a}`;
    if (a === b || seen.has(key)) return;
    seen.add(key);
    pairs.push(a, b);
  };
  for (const e of edges) {
    const a = at(e.start);
    const b = at(e.end);
    const l = index.get(`edge-label:${e.id}`);
    if (l === undefined) tie(a, b);
    else {
      tie(a, l);
      tie(l, b);
    }
  }
  return { n: sizes.length / 2, edges: pairs, sizes, index, at, members, levelEdges: edges };
}

/**
 * Of the drawing and its three mirror images, the one whose edges best follow the diagram's
 * direction (flowchart TB, LR, ...): mirroring keeps every box where the core put it relative to
 * the others, so no overlaps appear. Diagrams without a direction (mindmaps) are left alone.
 */
export function orient(pos, data, at, edges = data.edges) {
  const flow = FLOW[(data.direction || "").toUpperCase()];
  if (!flow || data.type === "mindmap") return pos;
  let sx = 0;
  let sy = 0;
  for (const e of edges) {
    const a = at(e.start);
    const b = at(e.end);
    if (a === undefined || b === undefined || a === b) continue;
    const dx = pos[2 * b] - pos[2 * a];
    const dy = pos[2 * b + 1] - pos[2 * a + 1];
    const len = Math.hypot(dx, dy) || 1;
    sx += dx / len;
    sy += dy / len;
  }
  const fx = flow[0] * sx < 0 ? -1 : 1;
  const fy = flow[1] * sy < 0 ? -1 : 1;
  if (fx === 1 && fy === 1) return pos;
  const out = Float64Array.from(pos);
  for (let i = 0; i < out.length; i += 2) {
    out[i] *= fx;
    out[i + 1] *= fy;
  }
  return out;
}

/**
 * Lay out a measured diagram. Sets `x` and `y` on every node and group (centres), `width` and
 * `height` on groups, and on edges `points` (start, label or middle, end; Mermaid clips them to
 * the node outlines) and, for labelled edges, the label's centre `x`, `y`.
 *
 * Groups are laid out from the inside out: a group's members first, then the group as one box of
 * that drawing's size among its own group's members, so nothing outside a group lies inside it.
 */
export function place(data, options = {}) {
  const settings = Object.assign(
    { preset: options.preset ?? (data.type === "mindmap" ? "mindmap" : "diagram"), seed: options.seed ?? 0 },
    options.edgeGap !== undefined ? { edge_strut_length: options.edgeGap } : {},
    options.settings,
  );
  if (settings.edge_strut_length === undefined) settings.edge_strut_length = 40;
  const h = hierarchy(data);
  // Positions relative to the centre of their level's drawing, and each group's box size.
  const local = new Map();
  const labelAt = new Map();
  const box = new Map();
  const sizeOf = (n) => (n.isGroup ? box.get(n.id) : [n.width, n.height]);

  const layoutLevel = (group) => {
    // Inner groups first.
    for (const n of data.nodes) if (n.isGroup && h.parentOf.get(n.id) === group) layoutLevel(n.id);
    const g = levelGraph(data, group, sizeOf, h);
    let pos = g.n ? coreLayout(g.n, g.edges, g.sizes, settings) : new Float64Array(0);
    pos = orient(pos, data, g.at, g.levelEdges);
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    for (let i = 0; i < g.n; i++) {
      const [w, ht] = [g.sizes[2 * i], g.sizes[2 * i + 1]];
      x0 = Math.min(x0, pos[2 * i] - w / 2);
      x1 = Math.max(x1, pos[2 * i] + w / 2);
      y0 = Math.min(y0, pos[2 * i + 1] - ht / 2);
      y1 = Math.max(y1, pos[2 * i + 1] + ht / 2);
    }
    if (!g.n) [x0, y0, x1, y1] = [0, 0, 0, 0];
    const [cx, cy] = [(x0 + x1) / 2, (y0 + y1) / 2];
    for (const [id, i] of g.index) {
      const p = [pos[2 * i] - cx, pos[2 * i + 1] - cy];
      if (id.startsWith("edge-label:")) labelAt.set(id.slice(11), { group, p });
      else local.set(id, p);
    }
    if (group !== null) {
      const title = hasLabel(h.groups.get(group)) ? GROUP_TITLE : 0;
      box.set(group, [x1 - x0 + 2 * GROUP_PAD, y1 - y0 + 2 * GROUP_PAD + title]);
    }
  };
  layoutLevel(null);

  // Absolute centres, top down: a group's interior is centred under its title.
  const centre = new Map();
  const interior = (group) => {
    if (group === null) return [0, 0];
    const c = centre.get(group);
    const title = hasLabel(h.groups.get(group)) ? GROUP_TITLE : 0;
    return [c[0], c[1] + title / 2];
  };
  const resolve = (id) => {
    if (centre.has(id)) return centre.get(id);
    const o = interior(h.parentOf.get(id) ?? null);
    const p = local.get(id) ?? [0, 0];
    const c = [o[0] + p[0], o[1] + p[1]];
    centre.set(id, c);
    return c;
  };
  for (const n of data.nodes) {
    for (const id of h.chain(n.id).reverse()) resolve(id);
    [n.x, n.y] = centre.get(n.id);
    if (n.isGroup) [n.width, n.height] = box.get(n.id);
  }

  const byId = new Map(data.nodes.map((m) => [m.id, m]));
  for (const e of data.edges) {
    const a = byId.get(e.start);
    const b = byId.get(e.end);
    if (!a || !b) continue;
    if (e.start === e.end) {
      // A loop round the top right corner: out of the right side, back in at the top.
      const w = (a.width || 0) / 2;
      const ht = (a.height || 0) / 2;
      const r = Math.max(10, 0.4 * Math.min(w, ht));
      e.points = [
        { x: a.x + w, y: a.y - ht / 2 },
        { x: a.x + w + r, y: a.y - ht - r },
        { x: a.x + w / 2, y: a.y - ht },
      ];
      continue;
    }
    const l = labelAt.get(e.id);
    let mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    if (l) {
      const o = interior(l.group);
      mid = { x: o[0] + l.p[0], y: o[1] + l.p[1] };
      [e.x, e.y] = [mid.x, mid.y];
    }
    e.points = [{ x: a.x, y: a.y }, mid, { x: b.x, y: b.y }];
  }
  return data;
}

/** Where the segment from a box's centre towards `point` leaves the box. */
export function intersectBox(node, point) {
  const dx = point.x - node.x;
  const dy = point.y - node.y;
  const w = node.width / 2;
  const h = node.height / 2;
  if (dx === 0 && dy === 0) return { x: node.x, y: node.y };
  const t = Math.min(dx === 0 ? Infinity : w / Math.abs(dx), dy === 0 ? Infinity : h / Math.abs(dy));
  return { x: node.x + t * dx, y: node.y + t * dy };
}
