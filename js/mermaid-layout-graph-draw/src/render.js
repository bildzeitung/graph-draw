// The layout algorithm Mermaid calls: draw the nodes to measure them, lay them out with
// graph-draw, then draw groups and edges where the layout put them.

import { intersectBox, place } from "./graph.js";

export async function render(data, svg, helpers, renderOptions = {}) {
  const { insertCluster, insertEdge, insertEdgeLabel, insertMarkers, insertNode } = helpers;
  const element = svg.select("g");
  insertMarkers(element, data.markers, data.type, data.diagramId);
  const groupsEl = element.insert("g").attr("class", "subgraphs");
  const edgePaths = element.insert("g").attr("class", "edgePaths");
  const edgeLabels = element.insert("g").attr("class", "edgeLabels");
  const nodesEl = element.insert("g").attr("class", "nodes");

  // Draw every node and edge label once, to learn its size.
  const drawn = new Map();
  await Promise.all(
    data.nodes
      .filter((node) => !node.isGroup)
      .map(async (node) => {
        const el = await insertNode(nodesEl, node, { config: data.config, dir: data.direction || "TB" });
        const box = el.node().getBBox();
        node.width = box.width;
        node.height = box.height;
        drawn.set(node.id, el);
      }),
  );
  await Promise.all(data.edges.map((edge) => insertEdgeLabel(edgeLabels, edge)));

  const options = Object.assign({}, data.config?.graphDraw);
  if (renderOptions.algorithm && renderOptions.algorithm !== "auto") options.preset = renderOptions.algorithm;
  place(data, options);

  for (const node of data.nodes) {
    if (!node.isGroup) drawn.get(node.id).attr("transform", `translate(${node.x}, ${node.y})`);
  }
  const clusterDb = new Map();
  for (const node of data.nodes.filter((n) => n.isGroup)) {
    node.intersect = (point) => intersectBox(node, point);
    clusterDb.set(node.id, { node });
  }
  // Outer groups first, so inner ones are drawn over them.
  const depth = (n) => (n.parentId && clusterDb.has(n.parentId) ? 1 + depth(clusterDb.get(n.parentId).node) : 0);
  for (const { node } of [...clusterDb.values()].sort((a, b) => depth(a.node) - depth(b.node))) {
    await insertCluster(groupsEl, node);
  }
  const byId = new Map(data.nodes.map((n) => [n.id, n]));
  for (const edge of data.edges) {
    const start = byId.get(edge.start);
    const end = byId.get(edge.end);
    if (!start || !end || !edge.points) continue;
    const paths = insertEdge(edgePaths, edge, clusterDb, data.type, start, end, data.diagramId);
    // The label goes where the layout put it: Mermaid would shift it by however much clipping
    // the path at the node outlines moved the path's middle.
    helpers.positionEdgeLabel(edge, { originalPath: paths.originalPath ?? paths.updatedPath });
  }
}
