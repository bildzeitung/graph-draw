/* graph-draw as a Graphviz layout engine (research program 5.6).
 *
 *   dot -Kgraphdraw -Tsvg in.gv > out.svg      (or: neato -Kgraphdraw ...)
 *
 * The layout is graph-draw's elastic multi-scale algorithm (D. M. Klein, MSc thesis, Lakehead
 * University, 2009) with its diagram extensions, run by the Rust core (rust/, gd_layout in
 * graph_draw.h). Each node is a box of its Graphviz size, so labelled nodes don't overlap.
 *
 * Graph attributes:
 *   gd_preset    "diagram" (default), "mindmap", "default" or "thesis"
 *   gd_gap       space wanted between the boxes of adjacent nodes, inches (default 0.5)
 *   gd_settings  any other graph-draw settings, a JSON object: gd_settings="{\"restarts\": 4}"
 *   start        the seed (an integer; default 0): the same seed gives the same layout
 *   splines      edges are routed as neato routes them, by neato's own router: true, round the
 *                boxes, or line, polyline, ortho, curved. Unset: true for graphs of at most
 *                ROUTE_LIMIT nodes and edges together, line above that, since neato's router
 *                takes about 2 s at that size and minutes at a thousand nodes
 *   esep         the room the router keeps round each box, as in neato (default +1 point:
 *                neato's own +3.2 would make it give up and draw straight lines, since the
 *                layout puts boxes closer than that)
 *
 * Loops and repeated edges don't affect the layout. Each pair is passed tail to head (its first
 * edge's), which only the core's directed settings in gd_settings use. Clusters,
 * pinned positions (pos, pin) and edge lengths (len) are not used.
 *
 * Graphviz doesn't install the headers declaring its layout helpers, so they are declared
 * here, as libgvc 16 exports them. Only types.h and the plugin API headers are public.
 */

#define _GNU_SOURCE
#include <dlfcn.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <graphviz/gvplugin.h>
#include <graphviz/gvplugin_layout.h>
#include <graphviz/types.h>

#include "graph_draw.h"

/* libgvc's layout helpers (lib/common/render.h, utils.h, globals.h, const.h) */
extern void common_init_node(node_t *n);
extern void common_init_edge(edge_t *e);
extern void gv_nodesize(node_t *n, bool flip);
extern void setEdgeType(graph_t *g, int defaultValue);
extern void compute_bb(graph_t *g);
extern void gv_postprocess(graph_t *g, int allowTranslation);
extern void gv_cleanup_node(node_t *n);
extern void gv_cleanup_edge(edge_t *e);
extern void makeStraightEdge(graph_t *g, edge_t *e, int edgetype, splineInfo *info);
extern void clip_and_install(edge_t *fe, node_t *hn, pointf *ps, size_t pn, splineInfo *info);
extern unsigned short Ndim;
extern int State;
#define GVSPLINES 1
#define EDGETYPE_LINE (1 << 1)
#define EDGETYPE_SPLINE (5 << 1)
#define DEFAULT_ESEP "+1"
#define ROUTE_LIMIT 600 /* nodes + edges */

#define DEFAULT_GAP 0.5 /* inches */

/* neato's edge router: spline_edges(g) routes every edge as the splines attribute asks, after
 * translating the drawing to the origin. It is exported by the neato plugin, not libgvc, so it
 * is looked up next to this plugin. Without it edges are straight lines, and loops go round
 * their node's right side. */
typedef void (*spline_edges_fn)(graph_t *g);

static spline_edges_fn neato_router(void) {
  static bool looked = false;
  static spline_edges_fn fn = NULL;
  if (looked)
    return fn;
  looked = true;
  Dl_info self;
  if (!dladdr((void *)neato_router, &self) || !self.dli_fname)
    return NULL;
  char path[PATH_MAX];
  const char *slash = strrchr(self.dli_fname, '/');
  int dir = slash ? (int)(slash - self.dli_fname) : 0;
  snprintf(path, sizeof path, "%.*s%slibgvplugin_neato_layout.so.8", dir, self.dli_fname,
           slash ? "/" : "");
  void *lib = dlopen(path, RTLD_NOW | RTLD_GLOBAL);
  if (lib)
    fn = (spline_edges_fn)dlsym(lib, "spline_edges");
  return fn;
}

static bool no_swap(edge_t *e) {
  (void)e;
  return false;
}
static bool no_merge(node_t *n) {
  (void)n;
  return false;
}
static splineInfo straight_info = {.swapEnds = no_swap, .splineMerge = no_merge};

/* A loop out of a node's right side and back, each one at the node a little wider. */
static void loop_edge(edge_t *e, int k) {
  node_t *n = agtail(e);
  pointf c = ND_coord(n);
  double w = ND_rw(n), h = ND_ht(n) / 2, d = 18.0 * (k + 1);
  pointf ps[4] = {{c.x + w, c.y + h / 3},
                  {c.x + w + d, c.y + h / 3 + d},
                  {c.x + w + d, c.y - h / 3 - d},
                  {c.x + w, c.y - h / 3}};
  clip_and_install(e, n, ps, 4, &straight_info);
}

static void straight_edges(graph_t *g) {
  for (node_t *n = agfstnode(g); n; n = agnxtnode(g, n)) {
    ND_coord(n).x = POINTS_PER_INCH * ND_pos(n)[0];
    ND_coord(n).y = POINTS_PER_INCH * ND_pos(n)[1];
  }
  for (node_t *n = agfstnode(g); n; n = agnxtnode(g, n)) {
    int loops = 0;
    for (edge_t *e = agfstout(g, n); e; e = agnxtout(g, e)) {
      if (aghead(e) == agtail(e))
        loop_edge(e, loops++);
      else
        makeStraightEdge(g, e, EDGETYPE_LINE, &straight_info);
    }
  }
  compute_bb(g);
  State = GVSPLINES;
}

static const char *attr(graph_t *g, char *name) {
  const char *s = agget(g, name);
  return s && *s ? s : NULL;
}

/* The settings for gd_layout: the preset, seed and gap from their attributes, then gd_settings. */
static char *settings_json(graph_t *g) {
  const char *preset = attr(g, "gd_preset");
  const char *gap_s = attr(g, "gd_gap");
  const char *start = attr(g, "start");
  const char *extra = attr(g, "gd_settings");
  double gap = gap_s ? atof(gap_s) : DEFAULT_GAP;
  if (!(gap > 0))
    gap = DEFAULT_GAP;
  long seed = 0;
  if (start) {
    while (*start && (*start < '0' || *start > '9'))
      start++; /* neato style: start=random5 */
    seed = strtol(start, NULL, 10);
  }
  for (const char *p = preset; p && *p; p++)
    if (*p == '"' || *p == '\\') {
      agerrorf("graphdraw: invalid gd_preset \"%s\"\n", preset);
      preset = NULL;
      break;
    }
  /* the inside of the user's object, appended after ours */
  const char *inner = NULL;
  size_t inner_len = 0;
  if (extra) {
    const char *open = strchr(extra, '{');
    const char *close = strrchr(extra, '}');
    if (open && close && close > open) {
      inner = open + 1;
      inner_len = (size_t)(close - inner);
      while (inner_len && (*inner == ' ' || *inner == '\t' || *inner == '\n')) {
        inner++;
        inner_len--;
      }
      if (!inner_len)
        inner = NULL;
    } else {
      agerrorf("graphdraw: gd_settings must be a JSON object\n");
    }
  }
  size_t size = 128 + (preset ? strlen(preset) : 0) + inner_len;
  char *json = malloc(size);
  if (!json)
    return NULL;
  snprintf(json, size, "{\"preset\": \"%s\", \"seed\": %ld, \"edge_strut_length\": %.17g%s%.*s}",
           preset ? preset : "diagram", seed, gap * POINTS_PER_INCH, inner ? ", " : "",
           (int)inner_len, inner ? inner : "");
  return json;
}

/* Lay out g's nodes with the core: ND_pos in inches. Returns false on failure (reported). */
static bool place(graph_t *g) {
  size_t n = (size_t)agnnodes(g);
  if (n == 0)
    return true;
  node_t **nodes = malloc(n * sizeof *nodes);
  double *sizes = malloc(2 * n * sizeof *sizes);
  double *out = malloc(2 * n * sizeof *out);
  size_t cap = 2 * (size_t)agnedges(g) + 2;
  uint32_t *edges = malloc(cap * sizeof *edges);
  char *settings = settings_json(g);
  bool ok = nodes && sizes && out && edges && settings;
  if (ok) {
    size_t i = 0;
    for (node_t *v = agfstnode(g); v; v = agnxtnode(g, v), i++) {
      nodes[i] = v;
      ND_id(v) = (int)i;
      sizes[2 * i] = POINTS_PER_INCH * ND_width(v);
      sizes[2 * i + 1] = POINTS_PER_INCH * ND_height(v);
    }
    /* each pair once, whatever its direction or multiplicity; no loops */
    size_t m = 0;
    for (node_t *v = agfstnode(g); v; v = agnxtnode(g, v))
      for (edge_t *e = agfstedge(g, v); e; e = agnxtedge(g, e, v)) {
        node_t *w = aghead(e) == v ? agtail(e) : aghead(e);
        if (w == v || ND_id(w) < ND_id(v))
          continue;
        bool seen = false;
        for (edge_t *f = agfstedge(g, v); f != e; f = agnxtedge(g, f, v)) {
          node_t *u = aghead(f) == v ? agtail(f) : aghead(f);
          if (u == w) {
            seen = true;
            break;
          }
        }
        if (seen)
          continue;
        /* tail first, so the core's directed settings (flow_tilt, flow_gap) see the arc */
        node_t *t = agtail(e) == v ? v : w;
        edges[2 * m] = (uint32_t)ND_id(t);
        edges[2 * m + 1] = (uint32_t)ND_id(t == v ? w : v);
        m++;
      }
    char error[512] = "";
    int32_t rc = gd_layout(n, edges, m, sizes, settings, out, error, sizeof error);
    if (rc != 0) {
      agerrorf("graphdraw: %s\n", error[0] ? error : "layout failed");
      ok = false;
    } else {
      for (i = 0; i < n; i++) {
        ND_pos(nodes[i])[0] = out[2 * i] / POINTS_PER_INCH;
        ND_pos(nodes[i])[1] = out[2 * i + 1] / POINTS_PER_INCH;
      }
    }
  } else {
    agerrorf("graphdraw: out of memory\n");
  }
  free(nodes);
  free(sizes);
  free(out);
  free(edges);
  free(settings);
  return ok;
}

static void graphdraw_layout(graph_t *g) {
  setEdgeType(g, agnnodes(g) + agnedges(g) <= ROUTE_LIMIT ? EDGETYPE_SPLINE : EDGETYPE_LINE);
  const char *esep = agget(g, "esep");
  if (!esep || !*esep)
    agsafeset(g, "esep", DEFAULT_ESEP, "");
  Ndim = GD_ndim(agroot(g)) = 2;
  GD_odim(agroot(g)) = 2;
  for (node_t *n = agfstnode(g); n; n = agnxtnode(g, n)) {
    agbindrec(n, "Agnodeinfo_t", sizeof(Agnodeinfo_t), true);
    common_init_node(n);
    ND_pos(n) = calloc(2, sizeof(double));
    gv_nodesize(n, GD_flip(g));
  }
  for (node_t *n = agfstnode(g); n; n = agnxtnode(g, n))
    for (edge_t *e = agfstout(g, n); e; e = agnxtout(g, e)) {
      agbindrec(e, "Agedgeinfo_t", sizeof(Agedgeinfo_t), true);
      common_init_edge(e);
    }
  place(g);
  spline_edges_fn route = neato_router();
  if (route)
    route(g);
  else
    straight_edges(g);
  gv_postprocess(g, 1);
}

static void graphdraw_cleanup(graph_t *g) {
  for (node_t *n = agfstnode(g); n; n = agnxtnode(g, n)) {
    for (edge_t *e = agfstout(g, n); e; e = agnxtout(g, e))
      gv_cleanup_edge(e);
    gv_cleanup_node(n);
  }
}

static gvlayout_engine_t graphdraw_engine = {graphdraw_layout, graphdraw_cleanup};
static gvlayout_features_t graphdraw_features = {0};

static gvplugin_installed_t graphdraw_types[] = {
    {0, "graphdraw", 0, &graphdraw_engine, &graphdraw_features},
    {0, NULL, 0, NULL, NULL},
};

static gvplugin_api_t apis[] = {
    {API_layout, graphdraw_types},
    {(api_t)0, 0},
};

__attribute__((visibility("default"))) gvplugin_library_t gvplugin_graphdraw_LTX_library = {
    "graphdraw", apis};
