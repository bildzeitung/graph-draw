// Baseline layouts for analysis/smallgraphs.py: Graphviz (WebAssembly build) and Cytoscape.js.
//
// Reads one job per line on stdin, {"id", "n", "edges": [[u, v], ...], "algo", "seed"}, and writes
// one result per line on stdout, {"id", "pos": [[x, y], ...], "seconds"} or {"id", "error"}.
//
//   algo   neato, fdp, sfdp        Graphviz, nodes as points, overlaps allowed, start=<seed>
//          fcose, cose-bilkent,    Cytoscape.js headless, default options (what Mermaid and
//          cose                    Cytoscape users get), Math.random replaced by a seeded PRNG
//
//   cd analysis/baselines && npm ci

import readline from "node:readline";
import { Graphviz } from "@hpcc-js/wasm-graphviz";
import cytoscape from "cytoscape";
import fcose from "cytoscape-fcose";
import coseBilkent from "cytoscape-cose-bilkent";

cytoscape.use(fcose);
cytoscape.use(coseBilkent);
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
  const lines = [`graph G { graph [start=${job.seed + 1}, overlap=true, splines=false];`];
  lines.push('node [shape=point, width=0.05, label=""];');
  for (let i = 0; i < job.n; i++) lines.push(`${i};`);
  for (const [u, v] of job.edges) lines.push(`${u} -- ${v};`);
  lines.push("}");
  const out = JSON.parse(graphviz.layout(lines.join("\n"), "json", job.algo));
  const pos = new Array(job.n);
  for (const o of out.objects ?? []) {
    const [x, y] = o.pos.split(",").map(Number);
    pos[Number(o.name)] = [x, y];
  }
  return pos;
}

function cytoscapeLayout(job) {
  const elements = [];
  for (let i = 0; i < job.n; i++) elements.push({ data: { id: `n${i}` } });
  job.edges.forEach(([u, v], k) => elements.push({ data: { id: `e${k}`, source: `n${u}`, target: `n${v}` } }));
  Math.random = seeded(job.seed);
  try {
    const cy = cytoscape({ headless: true, styleEnabled: true, elements });
    cy.layout({ name: job.algo, animate: false, randomize: true }).run();
    return Array.from({ length: job.n }, (_, i) => {
      const p = cy.getElementById(`n${i}`).position();
      return [p.x, p.y];
    });
  } finally {
    Math.random = nativeRandom;
  }
}

const GRAPHVIZ = new Set(["neato", "fdp", "sfdp"]);
const CYTOSCAPE = new Set(["fcose", "cose-bilkent", "cose"]);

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
