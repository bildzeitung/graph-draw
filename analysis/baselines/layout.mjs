// Baseline layouts for analysis/smallgraphs.py: Graphviz (WebAssembly build) and Cytoscape.js.
//
// Reads one job per line on stdin, {"id", "n", "edges": [[u, v], ...], "algo", "seed"}, and writes
// one result per line on stdout, {"id", "pos": [[x, y], ...], "seconds"} or {"id", "error"}.
//
//   algo   neato, fdp, sfdp        Graphviz, nodes as points, overlaps allowed, start=<seed>
//          fcose, cose-bilkent,    Cytoscape.js headless, default options (what Mermaid and
//          cose                    Cytoscape users get), Math.random replaced by a seeded PRNG
//          prism                   Graphviz overlap removal (PRISM) on the given "pos" (points)
//          gd-cytoscape,           graph-draw's Cytoscape.js extension (js/cytoscape-graph-draw/), with
//          gd-cytoscape-mindmap    the diagram or mindmap preset, 0.5 in between boxes, seed <seed>
//
// With "boxes": [[w, h], ...] (inches), vertices are boxes of that size: Graphviz removes overlaps
// with PRISM, and Cytoscape.js nodes get width and height in px at 72 px per inch (analysis/sized.py).
//
//   cd analysis/baselines && npm ci

import readline from "node:readline";
import { Graphviz } from "@hpcc-js/wasm-graphviz";
import cytoscape from "cytoscape";
import fcose from "cytoscape-fcose";
import coseBilkent from "cytoscape-cose-bilkent";
import graphDraw from "cytoscape-graph-draw";

cytoscape.use(fcose);
cytoscape.use(coseBilkent);
cytoscape.use(graphDraw);
const graphviz = await Graphviz.load();
const nativeRandom = Math.random;

// mulberry32: fcose and cose-bilkent call Math.random() whatever seed they are given.
function seeded(seed) {
  let a = (seed + 0x9e3779b9) >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function graphvizLayout(job) {
  const prism = job.algo === "prism";
  const sized = Boolean(job.boxes);
  const lines = [`graph G { graph [start=${job.seed + 1}, overlap=${sized ? "prism" : "true"}, splines=false];`];
  lines.push(sized ? 'node [shape=box, fixedsize=true, label=""];' : 'node [shape=point, width=0.05, label=""];');
  for (let i = 0; i < job.n; i++) {
    const attrs = [];
    if (sized) attrs.push(`width=${job.boxes[i][0]}`, `height=${job.boxes[i][1]}`);
    if (prism) attrs.push(`pos="${job.pos[i][0]},${job.pos[i][1]}"`);
    lines.push(attrs.length ? `${i} [${attrs.join(", ")}];` : `${i};`);
  }
  for (const [u, v] of job.edges) lines.push(`${u} -- ${v};`);
  lines.push("}");
  // nop 1 (neato -n): keep the given positions, then remove overlaps
  const out = JSON.parse(
    graphviz.layout(lines.join("\n"), "json", prism ? "neato" : job.algo, prism ? { nop: 1 } : {}),
  );
  const pos = new Array(job.n);
  for (const o of out.objects ?? []) {
    const [x, y] = o.pos.split(",").map(Number);
    pos[Number(o.name)] = [x, y];
  }
  return pos;
}

function cytoscapeLayout(job) {
  const elements = [];
  for (let i = 0; i < job.n; i++) {
    const data = { id: `n${i}` };
    if (job.boxes) [data.w, data.h] = job.boxes[i].map((x) => x * 72);
    elements.push({ data });
  }
  job.edges.forEach(([u, v], k) => elements.push({ data: { id: `e${k}`, source: `n${u}`, target: `n${v}` } }));
  Math.random = seeded(job.seed);
  try {
    const style = job.boxes ? [{ selector: "node", style: { width: "data(w)", height: "data(h)" } }] : [];
    const cy = cytoscape({ headless: true, styleEnabled: true, elements, style });
    const options = GRAPH_DRAW[job.algo]
      ? { name: "graph-draw", preset: GRAPH_DRAW[job.algo], edgeGap: 0.5 * 72, seed: job.seed, animate: false }
      : { name: job.algo, animate: false, randomize: true };
    cy.layout(options).run();
    return Array.from({ length: job.n }, (_, i) => {
      const p = cy.getElementById(`n${i}`).position();
      return [p.x, p.y];
    });
  } finally {
    Math.random = nativeRandom;
  }
}

const GRAPHVIZ = new Set(["neato", "fdp", "sfdp", "prism"]);
const GRAPH_DRAW = { "gd-cytoscape": "diagram", "gd-cytoscape-mindmap": "mindmap" };
const CYTOSCAPE = new Set(["fcose", "cose-bilkent", "cose", ...Object.keys(GRAPH_DRAW)]);

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
for await (const line of rl) {
  if (!line.trim()) continue;
  const job = JSON.parse(line);
  let result;
  try {
    const t0 = performance.now();
    let pos;
    if (GRAPHVIZ.has(job.algo)) pos = graphvizLayout(job);
    else if (CYTOSCAPE.has(job.algo)) pos = cytoscapeLayout(job);
    else throw new Error(`unknown algo ${job.algo}`);
    result = { id: job.id, pos, seconds: (performance.now() - t0) / 1000 };
  } catch (e) {
    result = { id: job.id, error: String(e) };
  }
  process.stdout.write(JSON.stringify(result) + "\n");
}
// The layouts leave timers behind, so Node would not exit by itself.
process.stdout.write("", () => process.exit(0));
