-- graph-draw for TikZ's graph drawing library (research program 5.5).
--
--   \usetikzlibrary{graphs, graphdrawing}
--   \usegdlibrary{graphdraw}
--   \tikz \graph [graph-draw layout, nodes={draw}] { a -- b -- c -- a };
--
-- The layout is graph-draw's elastic multi-scale algorithm (D. M. Klein, MSc thesis, Lakehead
-- University, 2009) with its diagram extensions. Each node is laid out as a box of its size, so
-- labelled nodes don't overlap. It runs the Rust core through LuaTeX's ffi when lualatex runs
-- with --shell-escape, and a Lua port of the same algorithm otherwise.
--
-- @library

local declare = require("pgf.gd.interface.InterfaceToAlgorithms").declare

local backends = require "pgf.gd.graphdraw.backends"

---

declare {
  key = "graph-draw layout",
  algorithm = {
    run = function (self)
      local g = self.ugraph
      local options = self.digraph.options
      local vertices = g.vertices
      local n = #vertices
      if n == 0 then return end
      local index = {}
      for i, v in ipairs(vertices) do index[v] = i end
      -- each node's box, and where its centre lies from its anchor
      local sizes, offsets = {}, {}
      for i, v in ipairs(vertices) do
        local x1, y1, x2, y2 = v:boundingBox()
        sizes[i] = { x2 - x1, y2 - y1 }
        offsets[i] = { (x1 + x2) / 2, (y1 + y2) / 2 }
      end
      -- each pair once, whatever its direction or multiplicity; no loops
      local edges, seen = {}, {}
      for _, a in ipairs(g.arcs) do
        local i, j = index[a.tail], index[a.head]
        if i and j and i ~= j then
          local lo, hi = math.min(i, j), math.max(i, j)
          local key = lo * (n + 1) + hi
          if not seen[key] then
            seen[key] = true
            edges[#edges + 1] = { lo - 1, hi - 1 }
          end
        end
      end
      local settings = {
        preset = options["graph-draw preset"],
        seed = math.floor(options["random seed"] or 0),
        edge_strut_length = options["node distance"],
        extra = options["graph-draw settings"],
      }
      local pos = backends.layout(options["graph-draw backend"], n, edges, sizes, settings)
      for i, v in ipairs(vertices) do
        v.pos.x = pos[i][1] - offsets[i][1]
        v.pos.y = pos[i][2] - offsets[i][2]
      end
    end
  },
  preconditions = {
    connected = true,
    loop_free = true,
  },
  -- the layout depends on the boxes being upright, so pgf mustn't rotate it
  postconditions = {
    fixed = true,
  },
  summary = [["
    graph-draw's elastic multi-scale layout: each node is laid out as a box of its size, so
    labelled nodes don't overlap, and edges come out even in length.
  "]],
  documentation = [["
    The layout of D. M. Klein, \emph{Elastic-Based Multi-Scale Graph Drawing}, MSc thesis,
    Lakehead University, 2009, with its diagram extensions. The |node distance| is the space
    wanted between the boxes of adjacent nodes. Edge direction is ignored, and loops and
    repeated edges don't affect the layout. The same |random seed| gives the same layout.
    The drawing isn't rotated afterwards, since the boxes must stay upright, so the
    |grow| and |orient| keys have no effect.
  "]],
}

---

declare {
  key = "graph-draw preset",
  type = "string",
  initial = "diagram",
  summary = [["
    The settings to start from: |diagram| (the default), |mindmap| for trees, |default|, or
    |thesis| (the thesis's settings).
  "]],
}

---

declare {
  key = "graph-draw settings",
  type = "string",
  initial = "",
  summary = [["
    Any other graph-draw settings, as the inside of a JSON object, such as
    |graph-draw settings={"restarts": 1}|.
  "]],
}

---

declare {
  key = "graph-draw backend",
  type = "string",
  initial = "auto",
  summary = [["
    How the layout is run: |ffi| (the compiled core, through LuaTeX's ffi; needs
    |--shell-escape|), |lua| (the Lua port), or |auto| (the default: |ffi| when it can be
    loaded, else |lua|).
  "]],
}
