/* graph-draw's layout, from C (research program 5.1).
 *
 * Link with libgraph_draw_core.a (static) or libgraph_draw_core.so (shared), built by
 * `cargo build --release` in rust/. The static library also needs -lm -lpthread -ldl.
 */
#ifndef GRAPH_DRAW_H
#define GRAPH_DRAW_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Lay out a simple, undirected graph of n vertices. Several components are laid out
 * separately and packed in rows.
 *
 *   edges     2 * m vertex indices: i0, j0, i1, j1, ...
 *   sizes     NULL, or 2 * n box extents (width, height) in units of edge_strut_length;
 *             with boxes the layout keeps them apart and measures edges between borders
 *   settings  NULL or a JSON object of settings, named as in graph_draw.config.LayoutConfig,
 *             optionally starting from a preset: {"preset": "diagram", "seed": 3}
 *   out       room for 2 * n doubles: x0, y0, x1, y1, ... (box centres)
 *   error     NULL, or error_len bytes for a NUL-terminated message on failure
 *
 * Returns 0 on success; 1 for invalid or unported settings, 2 for an unsupported graph
 * (empty, out-of-range or duplicate edges, self-loops), 3 for settings that
 * can't be applied to this graph, 4 for null arguments. The same settings and seed give the
 * same layout on every platform.
 */
int32_t gd_layout(size_t n, const uint32_t *edges, size_t m, const double *sizes,
                  const char *settings, double *out, char *error, size_t error_len);

#ifdef __cplusplus
}
#endif

#endif /* GRAPH_DRAW_H */
