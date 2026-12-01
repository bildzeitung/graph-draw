// Mermaid diagrams rendered in headless Chrome, for analysis/mermaid.py (research program 5.3.2).
//
// Reads one job per line on stdin, {"id", "text", "layout"[, "config"]}, and writes one result per line on
// stdout: {"id", "seconds", "nodes": [[x, y, w, h], ...], "labels": [[x, y, w, h], ...],
// "edges": [[[x, y], ...], ...]} (boxes by their top-left corner, edges as sampled polylines,
// all in SVG units) or {"id", "error"}. With "png": a path, the drawing is also saved there. `layout` is any registered Mermaid layout: Mermaid's own
// (dagre, elk, cose-bilkent, ...), tidy-tree, and graph-draw's (js/mermaid-layout-graph-draw/).
//
//   cd analysis/baselines && npm ci

import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { dirname, extname, join, normalize } from "node:path";
import readline from "node:readline";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer";

const root = normalize(join(dirname(fileURLToPath(import.meta.url)), "..", ".."));
const TYPES = { ".js": "text/javascript", ".mjs": "text/javascript", ".html": "text/html" };
const modules = "/analysis/baselines/node_modules";
const PAGE = `<!doctype html><meta charset="utf-8">
<script type="importmap">{"imports": {
  "mermaid": "${modules}/mermaid/dist/mermaid.esm.min.mjs",
  "tidy-tree": "${modules}/@mermaid-js/layout-tidy-tree/dist/mermaid-layout-tidy-tree.esm.min.mjs",
  "graph-draw-wasm": "/js/graph-draw-wasm/src/index.js",
  "mermaid-layout-graph-draw": "/js/mermaid-layout-graph-draw/src/index.js"
}}</script>
<script type="module">
  import mermaid from "mermaid";
  import tidyTree from "tidy-tree";
  import graphDraw from "mermaid-layout-graph-draw";
  mermaid.registerLayoutLoaders([...tidyTree, ...graphDraw]);
  window.mermaid = mermaid;
  window.ready = true;
</script>
<body><div id="out"></div></body>`;

// Serves the page and the repository's files (Chrome won't import modules from file: URLs).
const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (path === "/") return res.writeHead(200, { "content-type": "text/html" }).end(PAGE);
  const file = normalize(join(root, path));
  if (!file.startsWith(root)) return res.writeHead(403).end();
  try {
    const body = await readFile(file);
    res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" }).end(body);
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
const browser = await puppeteer.launch();
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${server.address().port}/`);
await page.waitForFunction("window.ready === true");

// In the page: render, then read the drawing's geometry in SVG units.
async function draw(job) {
  const out = document.getElementById("out");
  out.innerHTML = "";
  window.mermaid.initialize({
    startOnLoad: false,
    layout: job.layout,
    securityLevel: "loose",
    deterministicIds: true,
    ...job.config,
  });
  const t0 = performance.now();
  const { svg } = await window.mermaid.render(`d${job.n}`, job.text);
  const seconds = (performance.now() - t0) / 1000;
  out.innerHTML = svg;
  const el = out.querySelector("svg");
  const vb = el.viewBox.baseVal;
  el.removeAttribute("style");
  el.setAttribute("width", vb.width);
  el.setAttribute("height", vb.height);
  const origin = el.getBoundingClientRect();
  const box = (e) => {
    const r = e.getBoundingClientRect();
    return [r.left - origin.left + vb.x, r.top - origin.top + vb.y, r.width, r.height];
  };
  const nodes = [...el.querySelectorAll("g.node")].filter((g) => !g.closest(".cluster")).map(box);
  const labels = [...el.querySelectorAll("g.edgeLabel")]
    .map(box)
    .filter((b) => b[2] > 0.5 && b[3] > 0.5);
  let paths = [...el.querySelectorAll('path[data-edge="true"]')];
  if (!paths.length) paths = [...el.querySelectorAll(".edgePaths path, path.edge, path.relation")];
  const edges = paths.map((p) => {
    const m = p.getScreenCTM();
    const total = p.getTotalLength();
    const steps = Math.max(2, Math.ceil(total / 4));
    const pts = [];
    for (let k = 0; k <= steps; k++) {
      const q = p.getPointAtLength((total * k) / steps);
      pts.push([m.a * q.x + m.c * q.y + m.e - origin.left + vb.x, m.b * q.x + m.d * q.y + m.f - origin.top + vb.y]);
    }
    return pts;
  });
  return { seconds, nodes, labels, edges };
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
let n = 0;
for await (const line of rl) {
  if (!line.trim()) continue;
  const job = JSON.parse(line);
  let result;
  try {
    result = { id: job.id, ...(await page.evaluate(draw, { ...job, n: n++ })) };
    if (job.png) await (await page.$("#out svg")).screenshot({ path: job.png, omitBackground: false });
  } catch (e) {
    result = { id: job.id, error: String(e).slice(0, 300) };
  }
  process.stdout.write(JSON.stringify(result) + "\n");
}
await browser.close();
server.close();
