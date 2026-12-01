-- graph-draw's layout algorithm in Lua: a port of the Rust core (rust/src/) for LuaTeX without
-- --shell-escape (research program 5.5).
--
-- The layout is the elastic-based multi-scale algorithm of D. M. Klein, Elastic-Based
-- Multi-Scale Graph Drawing (MSc thesis, Lakehead University, 2009), with graph-draw's diagram
-- extensions: pruned coarsening, leaf discs, vertex sizes, contact struts, even edges and
-- restarts. It follows the Rust core function by function, with the same random number
-- generator (xoshiro256**) and the same order of draws, so a seed gives the core's layout up
-- to the last bits of sin, cos, atan2, hypot and pow, which come from the C library here.
--
-- Vertices are numbered from 1; edge and pair lists are flat arrays {i1, j1, i2, j2, ...};
-- positions and box half-extents are parallel arrays of x and y.
--
--   local core = require "pgf.gd.graphdraw.core"
--   local pos = core.layout_json(n, {{0, 1}, ...}, {{w, h}, ...}, '{"preset": "diagram"}')
--
-- Edges and the result use 0-based vertices in tables of pairs, as the C interface does.

local core = {}

local floor, sqrt, abs, huge = math.floor, math.sqrt, math.abs, math.huge
local min, max = math.min, math.max
local cos, sin, atan = math.cos, math.sin, math.atan
local ult = math.ult
local sort = table.sort
local TAU, PI = 2 * math.pi, math.pi
local NONE = 0
local COINCIDENT = 1e-12

local function fail(kind, msg)
  error(kind .. ": " .. msg, 0)
end
local function config_error(msg) fail("invalid settings", msg) end
local function graph_error(msg) fail("unsupported graph", msg) end
local function layout_error(msg) fail("layout error", msg) end

-- Random numbers: xoshiro256** seeded by SplitMix64, as rust/src/rng.rs ------------------------

local Rng = {}
Rng.__index = Rng

local function rotl(x, k)
  return (x << k) | (x >> (64 - k))
end

function Rng.new(seed)
  local z = seed
  local s = {}
  for k = 1, 4 do
    z = z + 0x9E3779B97F4A7C15
    local r = z
    r = (r ~ (r >> 30)) * 0xBF58476D1CE4E5B9
    r = (r ~ (r >> 27)) * 0x94D049BB133111EB
    s[k] = r ~ (r >> 31)
  end
  return setmetatable({ s[1], s[2], s[3], s[4] }, Rng)
end

function Rng:next_u64()
  local s0, s1, s2, s3 = self[1], self[2], self[3], self[4]
  local out = rotl(s1 * 5, 7) * 9
  local t = s1 << 17
  s2 = s2 ~ s0
  s3 = s3 ~ s1
  s1 = s1 ~ s2
  s0 = s0 ~ s3
  s2 = s2 ~ t
  s3 = rotl(s3, 45)
  self[1], self[2], self[3], self[4] = s0, s1, s2, s3
  return out
end

local TWO53 = 1.0 / 9007199254740992.0

function Rng:uniform()
  return (self:next_u64() >> 11) * TWO53
end

function Rng:range(lo, hi)
  return lo + (hi - lo) * self:uniform()
end

-- r mod n, reading r as unsigned
local function umod(r, n)
  if r >= 0 then return r % n end
  return (((r >> 1) % n) * 2 + (r & 1)) % n
end

-- uniform in 0..n-1, without modulo bias
function Rng:below(n)
  local zone = -1 - umod(-1, n)
  while true do
    local r = self:next_u64()
    if ult(r, zone) then return umod(r, n) end
  end
end

-- 1..n in random order
function Rng:permutation(n)
  local v = {}
  for k = 1, n do v[k] = k end
  for i = n, 2, -1 do
    local j = self:below(i) + 1
    v[i], v[j] = v[j], v[i]
  end
  return v
end

function Rng:direction()
  local t = self:range(0.0, TAU)
  return cos(t), sin(t)
end

core.Rng = Rng

-- Settings: rust/src/config.rs -----------------------------------------------------------------

-- Each setting: its default and its type ("int", "num", "bool", "str", "seed").
local FIELDS = {
  iterations = { 20, "int" }, edge_strut_length = { 1.0, "num" }, strut_factor = { 32.0, "num" },
  centroid_factor = { 0.0, "num" }, interlevel_scale = { 1.5, "num" }, interlevel_mode = { "excess", "str" },
  interlevel_exponent = { 1.0, "num" }, coarsest_size = { 5, "int" }, coarsening = { "pruned", "str" },
  tolerance = { 0.0, "num" }, elastic_weight = { 1.0, "num" }, edge_strut_weight = { 1.0, "num" },
  strut_weight = { 1.0, "num" }, leaf_discs = { true, "bool" }, leaf_spacing = { 0.25, "num" },
  overlap_removal = { true, "bool" }, contact_gap = { 2.0, "num" }, contact_weight = { 1.0, "num" },
  even_edges = { 0, "int" }, even_rounds = { 1, "int" }, restarts = { 1, "int" },
  restart_max_vertices = { 100, "int" }, small_vertices = { 0, "int" }, small_strut_factor = { 4.0, "num" },
  seed = { nil, "seed" },
  -- not ported: accepted at their defaults only
  matching = { "lightest", "str" }, strut_sampling = { "all", "str" }, strut_alpha = { 1.0, "num" },
  long_range_samples = { 0, "int" }, long_range_weight = { 1.0, "num" }, long_range_mode = { "push", "str" },
  long_range_pivots = { 16, "int" }, neighbourhood_mode = { "off", "str" }, neighbourhood_weight = { 1.0, "num" },
  neighbourhood_power = { 1.0, "num" }, neighbourhood_levels = { 1, "int" }, twin_fans = { false, "bool" },
  hub_degree = { 0, "int" }, hub_struts = { 4, "int" }, stress_epochs = { 0, "int" },
  stress_eta_max = { 0.0, "num" }, stress_max_vertices = { 3000, "int" },
}

local DIAGRAM = {
  strut_factor = 8.0, elastic_weight = 0.0, edge_strut_weight = 4.0, strut_weight = 0.5,
  iterations = 50, leaf_discs = false, contact_gap = 2.0, contact_weight = 1.0,
  even_edges = 20, even_rounds = 2, restarts = 8, restart_max_vertices = 100,
  small_vertices = 30, small_strut_factor = 4.0,
}
local PRESETS = {
  default = {},
  thesis = {
    strut_factor = 2.0, centroid_factor = 2.0, interlevel_scale = 1.0, interlevel_mode = "fixed",
    coarsening = "walshaw", leaf_discs = false, leaf_spacing = 1.0,
  },
  diagram = DIAGRAM,
  mindmap = setmetatable({ leaf_discs = true, strut_factor = 3.0, small_vertices = 0 }, { __index = DIAGRAM }),
}
local PRESET_NAMES = { "default", "thesis", "diagram", "mindmap" }

local json_null = setmetatable({}, { __tostring = function() return "null" end })

-- A small JSON reader: enough for a settings object. Numbers keep whether they were written
-- as integers, as serde does.
local function json_decode(text)
  local i = 1
  local function err(msg) config_error(msg .. " at character " .. i) end
  local function ws() i = text:find("[^ \t\r\n]", i) or #text + 1 end
  local value
  local function str()
    local out = {}
    i = i + 1
    while true do
      local c = text:sub(i, i)
      if c == "" then err("unterminated string") end
      if c == '"' then i = i + 1; return table.concat(out) end
      if c == "\\" then
        local e = text:sub(i + 1, i + 1)
        local map = { ['"'] = '"', ["\\"] = "\\", ["/"] = "/", b = "\b", f = "\f", n = "\n", r = "\r", t = "\t" }
        if map[e] then out[#out + 1] = map[e]; i = i + 2
        elseif e == "u" then
          local code = tonumber(text:sub(i + 2, i + 5), 16) or err("bad escape")
          out[#out + 1] = utf8.char(code); i = i + 6
        else err("bad escape") end
      else
        out[#out + 1] = c; i = i + 1
      end
    end
  end
  function value()
    ws()
    local c = text:sub(i, i)
    if c == "{" then
      local obj, keys = {}, {}
      i = i + 1; ws()
      if text:sub(i, i) == "}" then i = i + 1; return obj, keys end
      while true do
        ws()
        if text:sub(i, i) ~= '"' then err("expected a key") end
        local k = str(); ws()
        if text:sub(i, i) ~= ":" then err("expected ':'") end
        i = i + 1
        local v = value()
        if obj[k] == nil then keys[#keys + 1] = k end
        obj[k] = v
        ws()
        local d = text:sub(i, i)
        i = i + 1
        if d == "}" then return obj, keys end
        if d ~= "," then err("expected ',' or '}'") end
      end
    elseif c == "[" then
      local arr = {}
      i = i + 1; ws()
      if text:sub(i, i) == "]" then i = i + 1; return arr end
      while true do
        arr[#arr + 1] = value(); ws()
        local d = text:sub(i, i)
        i = i + 1
        if d == "]" then return arr end
        if d ~= "," then err("expected ',' or ']'") end
      end
    elseif c == '"' then return str()
    elseif text:sub(i, i + 3) == "true" then i = i + 4; return true
    elseif text:sub(i, i + 4) == "false" then i = i + 5; return false
    elseif text:sub(i, i + 3) == "null" then i = i + 4; return json_null
    else
      local num = text:match("^-?%d+%.?%d*[eE]?[-+]?%d*", i)
      if not num or num == "" then err("unexpected input") end
      i = i + #num
      if num:find("[.eE]") then return tonumber(num) + 0.0 end
      return math.tointeger(tonumber(num)) or tonumber(num) + 0.0
    end
  end
  local v, keys = value()
  ws()
  if i <= #text then err("trailing characters") end
  return v, keys
end

local function check_type(name, v, kind)
  if kind == "num" then
    if type(v) ~= "number" then config_error("invalid type for " .. name .. ": expected a number") end
    return v + 0.0
  elseif kind == "int" then
    if math.type(v) ~= "integer" or v < 0 then
      config_error("invalid type for " .. name .. ": expected a non-negative integer")
    end
    return v
  elseif kind == "bool" then
    if type(v) ~= "boolean" then config_error("invalid type for " .. name .. ": expected a boolean") end
    return v
  elseif kind == "str" then
    if type(v) ~= "string" then config_error("invalid type for " .. name .. ": expected a string") end
    return v
  else -- seed
    if v == json_null then return nil end
    if math.type(v) ~= "integer" or v < 0 then
      config_error("invalid type for seed: expected a non-negative integer or null")
    end
    return v
  end
end

local function validate(c)
  for _, name in ipairs { "edge_strut_length", "strut_factor", "interlevel_scale", "leaf_spacing",
                          "small_strut_factor", "interlevel_exponent" } do
    local v = c[name]
    if not (v == v and v > 0 and v < huge) then config_error(name .. " must be a finite number > 0") end
  end
  for _, name in ipairs { "centroid_factor", "tolerance", "elastic_weight", "edge_strut_weight",
                          "strut_weight", "contact_gap", "contact_weight" } do
    local v = c[name]
    if not (v == v and v >= 0 and v < huge) then config_error(name .. " must be a finite number >= 0") end
  end
  if c.coarsest_size < 2 then config_error("coarsest_size must be >= 2") end
  if c.restarts < 1 or c.even_rounds < 1 then config_error("restarts and even_rounds must be >= 1") end
  if c.interlevel_mode ~= "excess" and c.interlevel_mode ~= "fixed" then
    config_error('interlevel_mode "' .. c.interlevel_mode .. '" is not ported; use "excess" or "fixed"')
  end
  if c.coarsening ~= "pruned" and c.coarsening ~= "walshaw" then
    config_error('coarsening must be "pruned" or "walshaw", got "' .. c.coarsening .. '"')
  end
  local unported = {
    { "matching", c.matching ~= "lightest" }, { "strut_sampling", c.strut_sampling ~= "all" },
    { "long_range_samples", c.long_range_samples ~= 0 }, { "neighbourhood_mode", c.neighbourhood_mode ~= "off" },
    { "twin_fans", c.twin_fans }, { "hub_degree", c.hub_degree ~= 0 }, { "stress_epochs", c.stress_epochs ~= 0 },
  }
  for _, u in ipairs(unported) do
    if u[2] then config_error(u[1] .. " is not ported; leave it at its default") end
  end
end

-- Settings from JSON: an object, optionally with "preset" naming the starting point.
function core.config(text)
  local given, keys = {}, {}
  if text and text:find("%S") then
    given, keys = json_decode(text)
    if type(given) ~= "table" or keys == nil then config_error("settings must be a JSON object") end
  end
  local name = given.preset
  if name == nil or name == json_null then name = "default" end
  if type(name) ~= "string" then config_error("preset must be a string") end
  local preset = PRESETS[name]
  if not preset then
    config_error('unknown preset "' .. name .. '"; choose from ' .. table.concat(PRESET_NAMES, ", "))
  end
  local c = {}
  for k, f in pairs(FIELDS) do c[k] = f[1] end
  for k in pairs(FIELDS) do
    local v = preset[k]
    if v ~= nil then c[k] = v end
  end
  for _, k in ipairs(keys) do
    if k ~= "preset" then
      local f = FIELDS[k]
      if not f then config_error("unknown field `" .. k .. "`") end
      c[k] = check_type(k, given[k], f[2])
    end
  end
  validate(c)
  return c
end

-- Geometry and graph helpers: rust/src/geom.rs -------------------------------------------------

local function hypot(x, y) return sqrt(x * x + y * y) end

local function unit(dx, dy, tol, rng)
  local d = sqrt(dx * dx + dy * dy)
  if d > tol then return dx / d, dy / d end
  return rng:direction()
end

local function mean(X, Y, n)
  local sx, sy = 0.0, 0.0
  for v = 1, n do sx = sx + X[v]; sy = sy + Y[v] end
  local d = max(n, 1)
  return sx / d, sy / d
end

local function centre(X, Y, n)
  local mx, my = mean(X, Y, n)
  for v = 1, n do X[v] = X[v] - mx; Y[v] = Y[v] - my end
end

local function median(values)
  local v = {}
  for k = 1, #values do v[k] = values[k] end
  sort(v)
  local k = #v
  if k == 0 then return 0 / 0 end
  if k % 2 == 1 then return v[(k + 1) // 2] end
  return 0.5 * (v[k // 2] + v[k // 2 + 1])
end

-- Edges with each pair ordered (min, max).
local function orient(edges)
  local out = {}
  for e = 1, #edges, 2 do
    local a, b = edges[e], edges[e + 1]
    if a <= b then out[e], out[e + 1] = a, b else out[e], out[e + 1] = b, a end
  end
  return out
end

-- Adjacency in compressed form, neighbours in edge order: v's are nbr[start[v] .. start[v+1]-1].
local function adjacency(n, edges)
  local deg = {}
  for v = 1, n do deg[v] = 0 end
  for e = 1, #edges do local v = edges[e]; deg[v] = deg[v] + 1 end
  local start = { 1 }
  for v = 1, n do start[v + 1] = start[v] + deg[v] end
  local fill = {}
  for v = 1, n do fill[v] = start[v] end
  local nbr = {}
  for e = 1, #edges, 2 do
    local a, b = edges[e], edges[e + 1]
    nbr[fill[a]] = b; fill[a] = fill[a] + 1
    nbr[fill[b]] = a; fill[b] = fill[b] + 1
  end
  return start, nbr
end

-- Pairs (i < j) at graph distance exactly two (thesis eq. 3.1), sorted.
local function neighbour_of_neighbour_pairs(n, edges)
  local start, nbr = adjacency(n, edges)
  local near, seen, out = {}, {}, {}
  for v = 1, n do near[v] = NONE; seen[v] = NONE end
  local ws = {}
  for v = 1, n do
    near[v] = v
    for k = start[v], start[v + 1] - 1 do near[nbr[k]] = v end
    local count = 0
    for k = start[v], start[v + 1] - 1 do
      local u = nbr[k]
      for l = start[u], start[u + 1] - 1 do
        local w = nbr[l]
        if w > v and near[w] ~= v and seen[w] ~= v then
          seen[w] = v
          count = count + 1
          ws[count] = w
        end
      end
    end
    if count > 0 then
      for k = #ws, count + 1, -1 do ws[k] = nil end
      sort(ws)
      for k = 1, count do out[#out + 1] = v; out[#out + 1] = ws[k] end
    end
  end
  return out
end

-- Pairs (i < j) of points at most r apart, sorted, from a grid of cell r.
local function pairs_within(X, Y, n, r)
  local out = {}
  if n < 2 or r ~= r or r < 0 then return out end
  local cell = r > 0 and r or 1.0
  local grid = {}
  local cx, cy = {}, {}
  for i = 1, n do
    local gx, gy = floor(X[i] / cell), floor(Y[i] / cell)
    cx[i], cy[i] = gx, gy
    local col = grid[gx]
    if not col then col = {}; grid[gx] = col end
    local b = col[gy]
    if not b then b = {}; col[gy] = b end
    b[#b + 1] = i
  end
  local r2 = r * r
  local js = {}
  for i = 1, n do
    local px, py = X[i], Y[i]
    local count = 0
    for dx = -1, 1 do
      local col = grid[cx[i] + dx]
      if col then
        for dy = -1, 1 do
          local b = col[cy[i] + dy]
          if b then
            for k = 1, #b do
              local j = b[k]
              if j > i then
                local ex, ey = X[j] - px, Y[j] - py
                if ex * ex + ey * ey <= r2 then count = count + 1; js[count] = j end
              end
            end
          end
        end
      end
    end
    if count > 0 then
      for k = #js, count + 1, -1 do js[k] = nil end
      if count > 1 then sort(js) end
      for k = 1, count do out[#out + 1] = i; out[#out + 1] = js[k] end
    end
  end
  return out
end

-- Distance from each point to its nearest other point.
local function nearest_distances(X, Y, n)
  local order = {}
  for k = 1, n do order[k] = k end
  sort(order, function(a, b) if X[a] ~= X[b] then return X[a] < X[b] end return a < b end)
  local best = {}
  for k = 1, n do best[k] = huge end
  for rank = 1, n do
    local i = order[rank]
    local px, py = X[i], Y[i]
    for q = rank + 1, n do
      local j = order[q]
      if X[j] - px >= best[i] then break end
      local d = hypot(X[j] - px, Y[j] - py)
      if d < best[i] then best[i] = d end
    end
    for q = rank - 1, 1, -1 do
      local j = order[q]
      if px - X[j] >= best[i] then break end
      local d = hypot(X[j] - px, Y[j] - py)
      if d < best[i] then best[i] = d end
    end
  end
  return best
end

-- Crossing edge pairs in a straight-line drawing, as count_crossings in rust/src/geom.rs.
local function count_crossings(X, Y, edges)
  local m = #edges // 2
  local lox, loy, hix, hiy = {}, {}, {}, {}
  for e = 1, m do
    local a, b = edges[2 * e - 1], edges[2 * e]
    lox[e], hix[e] = min(X[a], X[b]), max(X[a], X[b])
    loy[e], hiy[e] = min(Y[a], Y[b]), max(Y[a], Y[b])
  end
  local order = {}
  for e = 1, m do order[e] = e end
  sort(order, function(a, b) if lox[a] ~= lox[b] then return lox[a] < lox[b] end return a < b end)
  local total = 0
  for r = 1, m do
    local e = order[r]
    local a, b = edges[2 * e - 1], edges[2 * e]
    local px, py, qx, qy = X[a], Y[a], X[b], Y[b]
    local rx, ry = qx - px, qy - py
    for q = r + 1, m do
      local f = order[q]
      if lox[f] > hix[e] then break end
      if not (loy[f] > hiy[e] or hiy[f] < loy[e]) then
        local c, d = edges[2 * f - 1], edges[2 * f]
        if a ~= c and a ~= d and b ~= c and b ~= d then
          local s0x, s0y, s1x, s1y = X[c], Y[c], X[d], Y[d]
          local sx, sy = s1x - s0x, s1y - s0y
          local d1 = rx * (s0y - py) - ry * (s0x - px)
          local d2 = rx * (s1y - py) - ry * (s1x - px)
          local d3 = sx * (py - s0y) - sy * (px - s0x)
          local d4 = sx * (qy - s0y) - sy * (qx - s0x)
          if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)) then
            total = total + 1
          end
        end
      end
    end
  end
  return total
end
core.count_crossings = count_crossings

-- Coarsening: rust/src/coarsen.rs --------------------------------------------------------------

local STALL_RATIO = 0.75

-- Edges mapped to the coarse graph: oriented, without loops, sorted, without repeats.
local function coarse_edges(edges, coarse_of, nc)
  local keys = {}
  for e = 1, #edges, 2 do
    local a, b = coarse_of[edges[e]], coarse_of[edges[e + 1]]
    if a ~= b then
      if a > b then a, b = b, a end
      keys[#keys + 1] = a * (nc + 1) + b
    end
  end
  sort(keys)
  local out, last = {}, nil
  for k = 1, #keys do
    local key = keys[k]
    if key ~= last then
      out[#out + 1] = key // (nc + 1)
      out[#out + 1] = key % (nc + 1)
      last = key
    end
  end
  return out
end

-- Unmatched vertices paired through a common neighbour (two-hop matching).
local function two_hop_pairs(adj, coarse_of, nc, rng)
  local n = #coarse_of
  local count = {}
  for c = 1, nc do count[c] = 0 end
  for v = 1, n do local c = coarse_of[v]; count[c] = count[c] + 1 end
  local alone = {}
  for v = 1, n do alone[v] = count[coarse_of[v]] == 1 end
  local order = rng:permutation(n)
  local rank = {}
  for r = 1, n do rank[order[r]] = r end
  local via, hubs = {}, {}
  for r = 1, n do
    local v = order[r]
    if alone[v] then
      local a = adj[v]
      for k = 1, #a do
        local w = a[k]
        local list = via[w]
        if not list then list = {}; via[w] = list; hubs[#hubs + 1] = w end
        list[#list + 1] = v
      end
    end
  end
  sort(hubs, function(a, b) return rank[a] < rank[b] end)
  local free = alone
  local pairs_ = {}
  for _, w in ipairs(hubs) do
    local waiting = NONE
    for _, v in ipairs(via[w]) do
      if free[v] then
        if waiting == NONE then
          waiting = v
        else
          pairs_[#pairs_ + 1] = waiting
          pairs_[#pairs_ + 1] = v
          free[waiting] = false
          free[v] = false
          waiting = NONE
        end
      end
    end
  end
  return pairs_
end

-- Collapse a maximal matching of `level` into a coarser graph, setting level.coarse_of.
local function coarsen(level, rng, prune)
  local n = level.n
  local adj = {}
  for v = 1, n do adj[v] = {} end
  local edges = level.edges
  for e = 1, #edges, 2 do
    local i, j = edges[e], edges[e + 1]
    adj[i][#adj[i] + 1] = j
    adj[j][#adj[j] + 1] = i
  end
  local weights = level.weights
  local coarse_of, coarse_w, leaves_of, hub_of = {}, {}, {}, {}
  for v = 1, n do coarse_of[v] = NONE; leaves_of[v] = {}; hub_of[v] = NONE end
  local any_leaves = false
  if prune and n > 2 then
    for v = 1, n do
      if #adj[v] == 1 then
        local h = adj[v][1]
        hub_of[v] = h
        leaves_of[h][#leaves_of[h] + 1] = v
        any_leaves = true
      end
    end
    local copy = {}
    for v = 1, n do copy[v] = hub_of[v] end
    level.hub_of = copy
  end
  local nc = 0
  for _, vm in ipairs(rng:permutation(n)) do
    if coarse_of[vm] == NONE then
      if #leaves_of[vm] > 0 then
        nc = nc + 1
        coarse_of[vm] = nc
        local w = weights[vm]
        for _, l in ipairs(leaves_of[vm]) do coarse_of[l] = nc; w = w + weights[l] end
        coarse_w[nc] = w
      elseif not (any_leaves and hub_of[vm] ~= NONE) then
        nc = nc + 1
        coarse_of[vm] = nc
        local candidates = {}
        for _, u in ipairs(adj[vm]) do
          if coarse_of[u] == NONE and #leaves_of[u] == 0 and hub_of[u] == NONE then
            candidates[#candidates + 1] = u
          end
        end
        local w = weights[vm]
        if #candidates > 0 then
          local wmin = huge
          for _, u in ipairs(candidates) do wmin = min(wmin, weights[u]) end
          local lightest = {}
          for _, u in ipairs(candidates) do if weights[u] == wmin then lightest[#lightest + 1] = u end end
          local vn = lightest[rng:below(#lightest) + 1]
          coarse_of[vn] = nc
          w = w + weights[vn]
        end
        coarse_w[nc] = w
      end
    end
  end
  if prune and nc > STALL_RATIO * n then
    local pairs_ = two_hop_pairs(adj, coarse_of, nc, rng)
    if #pairs_ > 0 then
      for p = 1, #pairs_, 2 do coarse_of[pairs_[p + 1]] = coarse_of[pairs_[p]] end
      local used = {}
      for v = 1, n do used[coarse_of[v]] = true end
      local relabel, k = {}, 0
      for c = 1, nc do
        if used[c] then k = k + 1; relabel[c] = k end
      end
      nc = k
      for v = 1, n do coarse_of[v] = relabel[coarse_of[v]] end
      coarse_w = {}
      for c = 1, nc do coarse_w[c] = 0.0 end
      for v = 1, n do local c = coarse_of[v]; coarse_w[c] = coarse_w[c] + weights[v] end
    end
  end
  local next_edges = coarse_edges(edges, coarse_of, nc)
  level.coarse_of = coarse_of
  return { n = nc, edges = next_edges, weights = coarse_w }
end

-- Coarsen until a graph has fewer than coarsest_size vertices, finest first.
local function build_hierarchy(n, edges, coarsest_size, rng, prune)
  local w = {}
  for v = 1, n do w[v] = 1.0 end
  local levels = { { n = n, edges = orient(edges), weights = w } }
  while levels[#levels].n >= coarsest_size do
    local last = levels[#levels]
    local nxt = coarsen(last, rng, prune)
    if nxt.n >= last.n then
      last.coarse_of = nil
      break
    end
    levels[#levels + 1] = nxt
  end
  return levels
end

-- Interpolation: rust/src/interp.rs ------------------------------------------------------------

local SAME_POINT = 1e-9

-- Leaves grouped by hub, hubs in order of their first leaf: { {hub, {leaves}}, ... }.
local function leaves_by_hub(hub_of)
  local slot, out = {}, {}
  for leaf = 1, #hub_of do
    local h = hub_of[leaf]
    if h ~= NONE then
      local k = slot[h]
      if not k then out[#out + 1] = { h, {} }; k = #out; slot[h] = k end
      local list = out[k][2]
      list[#list + 1] = leaf
    end
  end
  return out
end

-- Each hub's neighbours that aren't leaves: edges a->b first, then b->a.
local function other_neighbours(n, hub_of, edges)
  local is_hub, others = {}, {}
  for v = 1, n do others[v] = {} end
  for v = 1, #hub_of do if hub_of[v] ~= NONE then is_hub[hub_of[v]] = true end end
  for e = 1, #edges, 2 do
    local a, b = edges[e], edges[e + 1]
    if is_hub[a] and hub_of[b] == NONE then others[a][#others[a] + 1] = b end
  end
  for e = 1, #edges, 2 do
    local a, b = edges[e], edges[e + 1]
    if is_hub[b] and hub_of[a] == NONE then others[b][#others[b] + 1] = a end
  end
  return others
end

-- Sorted angles of nbrs round (cx, cy), and the gap after each, wrapping round.
local function angle_gaps(X, Y, cx, cy, nbrs)
  local theta = {}
  for k, u in ipairs(nbrs) do theta[k] = atan(Y[u] - cy, X[u] - cx) end
  sort(theta)
  local k = #theta
  local gaps = {}
  for i = 1, k do
    gaps[i] = i < k and theta[i + 1] - theta[i] or theta[1] + TAU - theta[i]
  end
  return theta, gaps
end

local function place_leaves(X, Y, n, hub_of, edges, radius, rng)
  local others = other_neighbours(n, hub_of, edges)
  for _, group in ipairs(leaves_by_hub(hub_of)) do
    local hub, leaves = group[1], group[2]
    local k = #leaves
    local nbrs = others[hub]
    local angles = {}
    if #nbrs > 0 then
      local theta, gaps = angle_gaps(X, Y, X[hub], Y[hub], nbrs)
      local g = 1
      for i = 2, #gaps do if gaps[i] > gaps[g] then g = i end end
      for i = 1, k do angles[i] = theta[g] + gaps[g] * i / (k + 1) end
    else
      local t0 = rng:range(0.0, TAU)
      for i = 1, k do angles[i] = t0 + TAU * (i - 1) / k end
    end
    local cx, cy = X[hub], Y[hub]
    for i, leaf in ipairs(leaves) do
      X[leaf] = cx + radius * cos(angles[i])
      Y[leaf] = cy + radius * sin(angles[i])
    end
  end
end

local function round_half_away(x)
  if x >= 0 then return floor(x + 0.5) end
  return -floor(-x + 0.5)
end

-- Move every vertex sharing its position with another by 0.05-0.25 strut lengths.
local function separate_coincident(X, Y, n, edge_strut, rng)
  local tol = SAME_POINT * edge_strut
  local lox, loy = huge, huge
  for v = 1, n do lox = min(lox, X[v]); loy = min(loy, Y[v]) end
  local keys, count = {}, {}
  for v = 1, n do
    local key = string.format("%.17g %.17g", round_half_away((X[v] - lox) / tol), round_half_away((Y[v] - loy) / tol))
    keys[v] = key
    count[key] = (count[key] or 0) + 1
  end
  for v = 1, n do
    if count[keys[v]] > 1 then
      local dx, dy = rng:direction()
      local r = rng:range(0.05, 0.25) * edge_strut
      X[v] = X[v] + r * dx
      Y[v] = Y[v] + r * dy
    end
  end
end

-- Initial positions for `fine` from the layout of the next coarser level.
local function interpolate(fine, cX, cY, edge_strut, rng)
  local coarse_of, n = fine.coarse_of, fine.n
  local X, Y = {}, {}
  for v = 1, n do X[v] = cX[coarse_of[v]]; Y[v] = cY[coarse_of[v]] end
  local counts, group_has_leaf = {}, {}
  for v = 1, n do local c = coarse_of[v]; counts[c] = (counts[c] or 0) + 1 end
  local hub_of = fine.hub_of
  local any_leaf = false
  if hub_of then
    for v = 1, n do
      if hub_of[v] ~= NONE then group_has_leaf[coarse_of[v]] = true; any_leaf = true end
    end
  end
  local paired, any_paired = {}, false
  for v = 1, n do
    local c = coarse_of[v]
    paired[v] = counts[c] == 2 and not group_has_leaf[c]
    any_paired = any_paired or paired[v]
  end
  if any_paired then
    local start, nbr = adjacency(n, fine.edges)
    local sx, sy = {}, {}
    for v = 1, n do sx[v] = X[v]; sy[v] = Y[v] end
    for v = 1, n do
      if paired[v] then
        local d = max(start[v + 1] - start[v], 1)
        local ax, ay = 0.0, 0.0
        for k = start[v], start[v + 1] - 1 do ax = ax + sx[nbr[k]]; ay = ay + sy[nbr[k]] end
        X[v], Y[v] = ax / d, ay / d
      end
    end
  end
  if any_leaf then place_leaves(X, Y, n, hub_of, fine.edges, edge_strut, rng) end
  separate_coincident(X, Y, n, edge_strut, rng)
  return X, Y
end

-- Vertex sizes: rust/src/sizes.rs --------------------------------------------------------------

-- Half-extents on every level, finest first: a coarse box has the total area of the boxes it
-- stands for, shaped like their summed extents.
local function level_halves(levels, sizes)
  local HX, HY = {}, {}
  for v = 1, #sizes do HX[v] = 0.5 * sizes[v][1]; HY[v] = 0.5 * sizes[v][2] end
  local out = { { HX, HY } }
  for l = 1, #levels - 1 do
    local coarse_of = levels[l].coarse_of
    local m = 0
    for v = 1, #coarse_of do m = max(m, coarse_of[v]) end
    local area, shx, shy = {}, {}, {}
    for c = 1, m do area[c] = 0.0; shx[c] = 0.0; shy[c] = 0.0 end
    local hx, hy = out[#out][1], out[#out][2]
    for v = 1, #coarse_of do
      local c = coarse_of[v]
      local fx, fy = 2.0 * hx[v], 2.0 * hy[v]
      area[c] = area[c] + fx * fy
      shx[c] = shx[c] + fx
      shy[c] = shy[c] + fy
    end
    local nx, ny = {}, {}
    for c = 1, m do
      local p = shx[c] * shy[c]
      local scale = p > 0 and sqrt(area[c] / p) or 1.0
      nx[c] = 0.5 * shx[c] * scale
      ny[c] = 0.5 * shy[c] * scale
    end
    out[#out + 1] = { nx, ny }
  end
  return out
end

local function reach(hx, hy, ux, uy)
  local r = huge
  if ux ~= 0 then r = min(r, hx / max(abs(ux), 1e-300)) end
  if uy ~= 0 then r = min(r, hy / max(abs(uy), 1e-300)) end
  return r
end

local function max_radius(HX, HY, n)
  local r = 0.0
  for v = 1, n do r = max(r, hypot(HX[v], HY[v])) end
  return r
end

local function box_gap(X, Y, HX, HY, i, j)
  local vx, vy = X[j] - X[i], Y[j] - Y[i]
  local len = hypot(vx, vy)
  local ux, uy = vx / max(len, 1e-300), vy / max(len, 1e-300)
  return len - reach(HX[i], HY[i], ux, uy) - reach(HX[j], HY[j], ux, uy)
end

local function edge_gaps(X, Y, HX, HY, edges)
  local out = {}
  for e = 1, #edges, 2 do out[#out + 1] = box_gap(X, Y, HX, HY, edges[e], edges[e + 1]) end
  return out
end

-- The median gap between the boxes of the core's edges (core-numbered), at least edge_len.
local function core_gap(X, Y, core_edges, core_list, HX, HY, edge_len)
  if #core_edges == 0 then return edge_len end
  local gaps = {}
  for e = 1, #core_edges, 2 do
    gaps[#gaps + 1] = box_gap(X, Y, HX, HY, core_list[core_edges[e]], core_list[core_edges[e + 1]])
  end
  return max(edge_len, median(gaps))
end

-- Pairs (i < j) of boxes less than `gap` apart along every axis, leaving out `exclude`.
local function touching(X, Y, HX, HY, n, gap, exclude)
  if n < 2 then return {} end
  local cand = pairs_within(X, Y, n, 2.0 * max_radius(HX, HY, n) + gap)
  local out = {}
  for p = 1, #cand, 2 do
    local i, j = cand[p], cand[p + 1]
    if abs(X[i] - X[j]) < HX[i] + HX[j] + gap and abs(Y[i] - Y[j]) < HY[i] + HY[j] + gap
        and not exclude[i * (n + 1) + j] then
      out[#out + 1] = i
      out[#out + 1] = j
    end
  end
  return out
end

-- Boxes on (or within gap of) an edge not theirs, and the point beside the edge where each
-- would clear it: flat {k, x, y, ...}.
local function edge_conflicts(X, Y, HX, HY, n, edges, gap)
  local out = {}
  if #edges == 0 or n < 3 then return out end
  local rmax = max_radius(HX, HY, n)
  local reach_out = rmax + gap
  local cell = reach_out > 0 and 2.0 * reach_out or 1.0
  local grid = {}
  for k = 1, n do
    local gx, gy = floor(X[k] / cell), floor(Y[k] / cell)
    local col = grid[gx]
    if not col then col = {}; grid[gx] = col end
    local b = col[gy]
    if not b then b = {}; col[gy] = b end
    b[#b + 1] = k
  end
  local near = {}
  for e = 1, #edges, 2 do
    local i, j = edges[e], edges[e + 1]
    local ax, ay, bx, by = X[i], Y[i], X[j], Y[j]
    local sx, sy = bx - ax, by - ay
    local length = hypot(sx, sy)
    local mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
    local r = 0.5 * length + rmax + gap
    local l2 = max(length * length, 1e-300)
    local x0, y0 = floor((min(ax, bx) - reach_out) / cell), floor((min(ay, by) - reach_out) / cell)
    local x1, y1 = floor((max(ax, bx) + reach_out) / cell), floor((max(ay, by) + reach_out) / cell)
    local count = 0
    if (x1 - x0 + 1) * (y1 - y0 + 1) > n then
      for k = 1, n do near[k] = k end
      count = n
    else
      for gx = x0, x1 do
        local col = grid[gx]
        if col then
          for gy = y0, y1 do
            local b = col[gy]
            if b then
              for q = 1, #b do count = count + 1; near[count] = b[q] end
            end
          end
        end
      end
      for q = #near, count + 1, -1 do near[q] = nil end
      sort(near)
    end
    for q = 1, count do
      local k = near[q]
      if k ~= i and k ~= j then
        local px, py = X[k], Y[k]
        local dmx, dmy = px - mx, py - my
        if not (abs(dmx) > r or abs(dmy) > r or hypot(dmx, dmy) > r) then
          local t = ((px - ax) * sx + (py - ay) * sy) / l2
          if t > 0 and t < 1 then
            local fx, fy = ax + t * sx, ay + t * sy
            local ox, oy = px - fx, py - fy
            local dist = hypot(ox, oy)
            local ux, uy
            if dist > 1e-12 * max(length, 1e-300) then
              ux, uy = ox / max(dist, 1e-300), oy / max(dist, 1e-300)
            else
              local l = max(length, 1e-300)
              ux, uy = -sy / l, sx / l
            end
            local clear = reach(HX[k], HY[k], ux, uy) + gap
            if dist < clear then
              out[#out + 1] = k
              out[#out + 1] = fx + clear * ux
              out[#out + 1] = fy + clear * uy
            end
          end
        end
      end
    end
    for q = 1, count do near[q] = nil end
  end
  return out
end

-- Push overlapping boxes apart until every pair is at least gap apart along some axis.
local function separate(X, Y, HX, HY, n, gap, max_rounds)
  if n < 2 then return end
  local reach_max = 2.0 * max_radius(HX, HY, n) + gap
  local tol = 1e-9 * max(gap, 1e-12)
  for _ = 1, max_rounds do
    local moved = false
    local cand = pairs_within(X, Y, n, reach_max)
    for p = 1, #cand, 2 do
      local i, j = cand[p], cand[p + 1]
      local dx, dy = X[j] - X[i], Y[j] - Y[i]
      local ox = HX[i] + HX[j] + gap - abs(dx)
      local oy = HY[i] + HY[j] + gap - abs(dy)
      if ox > tol and oy > tol then
        if oy < ox then
          local sign = (dy > 0 or (dy == 0 and i < j)) and 1.0 or -1.0
          local shift = 0.5 * (oy + tol) * sign
          Y[i] = Y[i] - shift
          Y[j] = Y[j] + shift
        else
          local sign = (dx > 0 or (dx == 0 and i < j)) and 1.0 or -1.0
          local shift = 0.5 * (ox + tol) * sign
          X[i] = X[i] - shift
          X[j] = X[j] + shift
        end
        moved = true
      end
    end
    if not moved then break end
  end
end

-- Smoothing: rust/src/smooth.rs ----------------------------------------------------------------

-- Add each strut's two end points, weighted, to the right-hand side (eqs. 3.4, 3.5).
local function add_struts(BX, BY, X, Y, pairs_, length, weight, extra, lengths, HX, HY, rng)
  local tol = COINCIDENT * length
  for p = 1, #pairs_, 2 do
    local i, j = pairs_[p], pairs_[p + 1]
    local pix, piy, pjx, pjy = X[i], Y[i], X[j], Y[j]
    local ux, uy = unit(pix - pjx, piy - pjy, tol, rng)
    local full
    if lengths then full = lengths[(p + 1) // 2]
    elseif extra then full = length + extra[i] + extra[j]
    else full = length end
    if HX then full = full + reach(HX[i], HY[i], ux, uy) + reach(HX[j], HY[j], ux, uy) end
    local mx, my = 0.5 * (pix + pjx), 0.5 * (piy + pjy)
    local sx, sy = 0.5 * full * ux, 0.5 * full * uy
    BX[i] = BX[i] + weight * (mx + sx)
    BY[i] = BY[i] + weight * (my + sy)
    BX[j] = BX[j] + weight * (mx - sx)
    BY[j] = BY[j] + weight * (my - sy)
  end
end

-- Up to s.iterations Gauss-Seidel iterations of the elastic model; positions changed in place
-- and centred.
local function smooth(X, Y, n, edges, s, rng)
  if n <= 1 or s.iterations == 0 then return end
  local alpha, beta, gamma = s.alpha, s.beta, s.gamma
  local start, nbr = adjacency(n, edges)
  local nn = s.nn_pairs
  local nn_count = {}
  for v = 1, n do nn_count[v] = 0.0 end
  for p = 1, #nn do local v = nn[p]; nn_count[v] = nn_count[v] + 1.0 end
  local deg_h = {}
  for v = 1, n do deg_h[v] = (alpha + beta) * (start[v + 1] - start[v]) + gamma * nn_count[v] + 1.0 end
  local HX, HY = s.HX, s.HY
  local gap, w_contact = s.gap, s.contact_weight
  local contacts = HX ~= nil and w_contact > 0
  local edge_set = {}
  if contacts then
    for e = 1, #edges, 2 do
      local a, b = edges[e], edges[e + 1]
      if a > b then a, b = b, a end
      edge_set[a * (n + 1) + b] = true
    end
  end
  local edge_extra = s.edge_lengths == nil and s.extra or nil
  local BX, BY, added = {}, {}, {}
  local tol_edge = COINCIDENT * s.edge_strut
  for _ = 1, s.iterations do
    for v = 1, n do BX[v] = 0.0; BY[v] = 0.0; added[v] = 0.0 end
    if #edges > 0 and beta ~= 0 then
      add_struts(BX, BY, X, Y, edges, s.edge_strut, beta, edge_extra, s.edge_lengths, HX, HY, rng)
    end
    if #nn > 0 and gamma ~= 0 then
      add_struts(BX, BY, X, Y, nn, s.nn_strut, gamma, s.extra, nil, HX, HY, rng)
    end
    if HX and alpha ~= 0 then
      for e = 1, #edges, 2 do
        local i, j = edges[e], edges[e + 1]
        local ux, uy = unit(X[i] - X[j], Y[i] - Y[j], tol_edge, rng)
        local r = alpha * (reach(HX[i], HY[i], ux, uy) + reach(HX[j], HY[j], ux, uy))
        BX[i] = BX[i] + r * ux; BY[i] = BY[i] + r * uy
        BX[j] = BX[j] - r * ux; BY[j] = BY[j] - r * uy
      end
    end
    local cx, cy = mean(X, Y, n)
    local cl = s.centroid_len
    for v = 1, n do
      local px, py = X[v], Y[v]
      if cl ~= 0 then
        local ux, uy = unit(px - cx, py - cy, tol_edge, rng)
        px, py = px + cl * ux, py + cl * uy
      end
      BX[v] = BX[v] + px
      BY[v] = BY[v] + py
    end
    if contacts then
      local near = touching(X, Y, HX, HY, n, gap, edge_set)
      if #near > 0 then
        add_struts(BX, BY, X, Y, near, gap, w_contact, nil, nil, HX, HY, rng)
        for p = 1, #near do local v = near[p]; added[v] = added[v] + w_contact end
      end
      local conf = edge_conflicts(X, Y, HX, HY, n, edges, gap)
      for q = 1, #conf, 3 do
        local k = conf[q]
        BX[k] = BX[k] + w_contact * conf[q + 1]
        BY[k] = BY[k] + w_contact * conf[q + 2]
        added[k] = added[k] + w_contact
      end
    end
    local moved = 0.0
    for i = 1, n do
      local xx, xy = BX[i], BY[i]
      for k = start[i], start[i + 1] - 1 do
        local j = nbr[k]
        xx = xx + alpha * X[j]
        xy = xy + alpha * Y[j]
      end
      local d = deg_h[i] + added[i]
      local nx, ny = xx / d, xy / d
      moved = moved + hypot(nx - X[i], ny - Y[i])
      X[i], Y[i] = nx, ny
    end
    if s.tolerance > 0 and moved / n / s.edge_strut < s.tolerance then break end
  end
  centre(X, Y, n)
end

-- Leaf discs: rust/src/discs.rs ----------------------------------------------------------------

local function degrees(n, edges)
  local deg = {}
  for v = 1, n do deg[v] = 0 end
  for e = 1, #edges do local v = edges[e]; deg[v] = deg[v] + 1 end
  return deg
end

local function leaf_hubs(n, edges)
  local hub_of = {}
  for v = 1, n do hub_of[v] = NONE end
  if n <= 2 or #edges == 0 then return hub_of end
  local deg = degrees(n, edges)
  for e = 1, #edges, 2 do
    local a, b = edges[e], edges[e + 1]
    if deg[a] == 1 then hub_of[a] = b end
    if deg[b] == 1 then hub_of[b] = a end
  end
  return hub_of
end

local function has_leaves(n, hub_of)
  local has = {}
  for v = 1, n do has[v] = false end
  for v = 1, #hub_of do if hub_of[v] ~= NONE then has[hub_of[v]] = true end end
  return has
end

local function disc_radii(n, edges, hub_of, edge_len, spacing)
  local deg = degrees(n, edges)
  local has = has_leaves(n, hub_of)
  local s = spacing * edge_len
  local out = {}
  for v = 1, n do out[v] = has[v] and max(edge_len, s * deg[v] / TAU) or edge_len end
  return out
end

local function sized_disc_radii(n, edges, hub_of, edge_len, spacing, HX, HY)
  local r = {}
  for v = 1, n do r[v] = hypot(HX[v], HY[v]) end
  local has = has_leaves(n, hub_of)
  local r_leaf, around, ring, extra = {}, {}, {}, {}
  for v = 1, n do r_leaf[v] = 0.0; around[v] = 0.0; ring[v] = 0.0; extra[v] = 0.0 end
  for v = 1, #hub_of do
    local h = hub_of[v]
    if h ~= NONE then r_leaf[h] = max(r_leaf[h], r[v]) end
  end
  local s = spacing * edge_len
  for e = 1, #edges, 2 do
    local a, b = edges[e], edges[e + 1]
    around[a] = around[a] + 2.0 * r[b] + s
    around[b] = around[b] + 2.0 * r[a] + s
  end
  for v = 1, n do
    if has[v] then
      local tight = r[v] + edge_len + r_leaf[v]
      ring[v] = max(tight, around[v] / TAU)
      extra[v] = ring[v] - tight
    end
  end
  return ring, extra
end

local function disc_edge_lengths(n, edges, extra, edge_len)
  local ring = {}
  for v = 1, n do ring[v] = 0.0 end
  for e = 1, #edges, 2 do
    local i, j = edges[e], edges[e + 1]
    ring[i] = ring[i] + extra[j]
    ring[j] = ring[j] + extra[i]
  end
  local out = {}
  for e = 1, #edges, 2 do
    local i, j = edges[e], edges[e + 1]
    out[#out + 1] = max(max(edge_len + extra[i] + extra[j], ring[i] / PI), ring[j] / PI)
  end
  return out
end

local function room(X, Y, core_list, rho)
  local out = {}
  for v = 1, #rho do out[v] = rho[v] end
  if #core_list < 2 then return out end
  local px, py = {}, {}
  for k, v in ipairs(core_list) do px[k] = X[v]; py[k] = Y[v] end
  local d = nearest_distances(px, py, #core_list)
  for k, v in ipairs(core_list) do out[v] = min(rho[v], 0.5 * d[k]) end
  return out
end

-- k items shared out in proportion to gaps (largest remainder).
local function shares(k, gaps)
  local total = 0.0
  for _, g in ipairs(gaps) do total = total + g end
  local exact, counts, sum = {}, {}, 0
  for i, g in ipairs(gaps) do
    exact[i] = k * g / total
    counts[i] = floor(exact[i])
    sum = sum + counts[i]
  end
  local rest = max(k - sum, 0)
  if rest > 0 then
    local order = {}
    for i = 1, #gaps do order[i] = i end
    sort(order, function(a, b)
      local da, db = counts[a] - exact[a], counts[b] - exact[b]
      if da ~= db then return da < db end
      return a < b
    end)
    for q = 1, rest do counts[order[q]] = counts[order[q]] + 1 end
  end
  return counts
end

local function place_on_rings(X, Y, n, hub_of, edges, rho, rng, HX, HY, gap)
  local others = other_neighbours(n, hub_of, edges)
  for _, group in ipairs(leaves_by_hub(hub_of)) do
    local hub, leaves = group[1], group[2]
    local k = #leaves
    local nbrs = others[hub]
    local angles = {}
    if #nbrs == 0 then
      local t0 = rng:range(0.0, TAU)
      for i = 1, k do angles[i] = t0 + TAU * (i - 1) / k end
    else
      local theta, gaps = angle_gaps(X, Y, X[hub], Y[hub], nbrs)
      local counts = shares(k, gaps)
      for g = 1, #theta do
        local c = counts[g]
        for i = 1, c do angles[#angles + 1] = theta[g] + gaps[g] * i / (c + 1) end
      end
    end
    local cx, cy = X[hub], Y[hub]
    for i, leaf in ipairs(leaves) do
      local t = angles[i]
      if t == nil then break end
      local ux, uy = cos(t), sin(t)
      local d = rho[hub]
      if HX then d = max(d, reach(HX[hub], HY[hub], ux, uy) + gap + reach(HX[leaf], HY[leaf], ux, uy)) end
      X[leaf] = cx + d * ux
      Y[leaf] = cy + d * uy
    end
  end
end

-- The multi-scale driver: rust/src/multiscale.rs -----------------------------------------------

local SEPARATION_GAP = 0.1
local MAX_LOG_RANGE = 12.0

local function edge_strut_lengths(cfg, levels)
  local top = #levels
  local excess = cfg.interlevel_mode == "excess"
  local boost = {}
  for k = 1, top - 1 do
    boost[k] = excess and max(levels[k].n / levels[k + 1].n / 2.0, 1.0) ^ cfg.interlevel_exponent or 1.0
  end
  local log, lo, hi = { 0.0 }, 0.0, 0.0
  for k = 1, top - 1 do
    log[k + 1] = log[k] + math.log(cfg.interlevel_scale * boost[k], 10)
    lo, hi = min(lo, log[k + 1]), max(hi, log[k + 1])
  end
  local range = hi - lo
  if range > MAX_LOG_RANGE then
    layout_error(string.format("interlevel settings over this graph's %d coarsening levels make strut lengths "
      .. "span a factor of 1e%.0f; lower interlevel_scale or interlevel_exponent, or use coarsening = "
      .. '"pruned"', top, range))
  end
  local out, cum = {}, 1.0
  for k = 1, top do
    if k > 1 then cum = cum * boost[k - 1] end
    out[k] = cfg.edge_strut_length * cfg.interlevel_scale ^ (k - 1) * cum
  end
  return out
end

local function smooth_level(cfg, X, Y, n, edges, iterations, edge_len, rng, extra, lengths, HX, HY,
                            contact_len, nn_len, c_len)
  smooth(X, Y, n, edges, {
    iterations = iterations, edge_strut = edge_len, nn_strut = nn_len, centroid_len = c_len,
    nn_pairs = neighbour_of_neighbour_pairs(n, edges), tolerance = cfg.tolerance,
    alpha = cfg.elastic_weight, beta = cfg.edge_strut_weight, gamma = cfg.strut_weight,
    extra = extra, edge_lengths = lengths, HX = HX, HY = HY,
    gap = contact_len or cfg.contact_gap * edge_len, contact_weight = cfg.contact_weight,
  }, rng)
end

-- One layout: the coarsest graph placed at random and smoothed, then each finer graph
-- initialised by interpolation and smoothed in turn.
local function layout_once(n, edges, cfg, rng, sizes)
  local X, Y = {}, {}
  if n <= 1 then
    for v = 1, n do X[v], Y[v] = 0.0, 0.0 end
    return X, Y
  end
  local levels = build_hierarchy(n, edges, cfg.coarsest_size, rng, cfg.coarsening == "pruned")
  local lengths = edge_strut_lengths(cfg, levels)
  local halves = sizes and level_halves(levels, sizes)
  local top = #levels
  for k = top, 1, -1 do
    local level = levels[k]
    local ln, ledges = level.n, level.edges
    local edge_len = lengths[k]
    local nn_len, c_len = cfg.strut_factor * edge_len, cfg.centroid_factor * edge_len
    if k == top then
      local spread = edge_len * max(sqrt(ln), 1.0)
      X, Y = {}, {}
      for v = 1, ln do
        X[v] = rng:range(-spread, spread)
        Y[v] = rng:range(-spread, spread)
      end
    else
      X, Y = interpolate(level, X, Y, edge_len, rng)
    end
    local HX, HY
    if halves then HX, HY = halves[k][1], halves[k][2] end
    local hub_of
    if cfg.leaf_discs then hub_of = leaf_hubs(ln, ledges) else hub_of = {} for v = 1, ln do hub_of[v] = NONE end end
    local any_hub = false
    for v = 1, ln do if hub_of[v] ~= NONE then any_hub = true; break end end
    if any_hub then
      local rho, extra_all
      if HX then
        rho, extra_all = sized_disc_radii(ln, ledges, hub_of, edge_len, cfg.leaf_spacing, HX, HY)
      else
        rho = disc_radii(ln, ledges, hub_of, edge_len, cfg.leaf_spacing)
        extra_all = {}
        for v = 1, ln do extra_all[v] = rho[v] - edge_len end
      end
      local core_list, index = {}, {}
      for v = 1, ln do
        if hub_of[v] == NONE then core_list[#core_list + 1] = v; index[v] = #core_list else index[v] = NONE end
      end
      local core_edges = {}
      for e = 1, #ledges, 2 do
        local a, b = index[ledges[e]], index[ledges[e + 1]]
        if a ~= NONE and b ~= NONE then core_edges[#core_edges + 1] = a; core_edges[#core_edges + 1] = b end
      end
      local nc = #core_list
      local extra, cX, cY, cHX, cHY = {}, {}, {}, nil, nil
      for k2, v in ipairs(core_list) do extra[k2] = extra_all[v]; cX[k2] = X[v]; cY[k2] = Y[v] end
      if HX then
        cHX, cHY = {}, {}
        for k2, v in ipairs(core_list) do cHX[k2] = HX[v]; cHY[k2] = HY[v] end
      end
      local lens = disc_edge_lengths(nc, core_edges, extra, edge_len)
      smooth_level(cfg, cX, cY, nc, core_edges, cfg.iterations, edge_len, rng, extra, lens, cHX, cHY,
                   nil, nn_len, c_len)
      for k2, v in ipairs(core_list) do X[v] = cX[k2]; Y[v] = cY[k2] end
      local leaf_gap = HX and core_gap(X, Y, core_edges, core_list, HX, HY, edge_len) or edge_len
      local rings = room(X, Y, core_list, rho)
      place_on_rings(X, Y, ln, hub_of, ledges, rings, rng, HX, HY, leaf_gap)
      centre(X, Y, ln)
    else
      smooth_level(cfg, X, Y, ln, ledges, cfg.iterations, edge_len, rng, nil, nil, HX, HY, nil, nn_len, c_len)
    end
  end
  local fine_edges = levels[1].edges
  if halves and cfg.even_edges > 0 then
    local HX, HY = halves[1][1], halves[1][2]
    local base = lengths[1]
    local nn0 = cfg.strut_factor * base
    local target
    for _ = 1, cfg.even_rounds do
      local gaps = edge_gaps(X, Y, HX, HY, fine_edges)
      local med = max(base, median(gaps))
      local t = {}
      if target == nil then
        for e = 1, #gaps do t[e] = med end
      else
        for e = 1, #gaps do
          local f = med / max(gaps[e], 1e-3 * med)
          t[e] = target[e] * min(max(f, 0.5), 2.0)
        end
      end
      smooth_level(cfg, X, Y, n, fine_edges, cfg.even_edges, med, rng, nil, t, HX, HY,
                   cfg.contact_gap * base, nn0, cfg.centroid_factor * base)
      target = t
    end
  end
  if halves and cfg.overlap_removal then
    separate(X, Y, halves[1][1], halves[1][2], n, SEPARATION_GAP * cfg.edge_strut_length, 1000)
    centre(X, Y, n)
  end
  return X, Y
end

-- A connected graph; with restarts, the best of several (fewest crossings times area).
local function layout_connected(n, edges, cfg, rng, sizes)
  local c = cfg
  if n <= cfg.small_vertices then
    c = setmetatable({ strut_factor = cfg.small_strut_factor }, { __index = cfg })
  end
  if c.restarts <= 1 or n > c.restart_max_vertices or n < 3 then
    return layout_once(n, edges, c, rng, sizes)
  end
  local seeds = {}
  for k = 1, c.restarts do seeds[k] = rng:next_u64() end
  local best, bx, by
  for _, seed in ipairs(seeds) do
    local X, Y = layout_once(n, edges, c, Rng.new(seed), sizes)
    local score = (count_crossings(X, Y, edges) + 1) * 1.0
    if sizes then
      local lox, loy, hix, hiy, area = huge, huge, -huge, -huge, 0.0
      for v = 1, n do
        local w, h = sizes[v][1], sizes[v][2]
        lox = min(lox, X[v] - 0.5 * w); hix = max(hix, X[v] + 0.5 * w)
        loy = min(loy, Y[v] - 0.5 * h); hiy = max(hiy, Y[v] + 0.5 * h)
        area = area + w * h
      end
      score = score * ((hix - lox) * (hiy - loy) / max(area, 1e-300))
    end
    if best == nil or score < best then best, bx, by = score, X, Y end
  end
  return bx, by
end

-- Components: rust/src/pack.rs -----------------------------------------------------------------

local GAP = 2.0

local function components(n, edges)
  local start, nbr = adjacency(n, edges)
  local seen, out = {}, {}
  for v = 1, n do
    if not seen[v] then
      seen[v] = true
      local part, k = { v }, 1
      while k <= #part do
        local x = part[k]
        for q = start[x], start[x + 1] - 1 do
          local u = nbr[q]
          if not seen[u] then seen[u] = true; part[#part + 1] = u end
        end
        k = k + 1
      end
      sort(part)
      out[#out + 1] = part
    end
  end
  return out
end

local function layout_part(part, edges, sizes, cfg, seed)
  local index = {}
  for k, v in ipairs(part) do index[v] = k end
  local sub = {}
  for e = 1, #edges, 2 do
    local a, b = index[edges[e]], index[edges[e + 1]]
    if a and b then sub[#sub + 1] = a; sub[#sub + 1] = b end
  end
  local boxes
  if sizes then
    boxes = {}
    for k, v in ipairs(part) do boxes[k] = sizes[v] end
  end
  return layout_connected(#part, sub, cfg, Rng.new(seed), boxes)
end

local function pack(n, parts, drawings, sizes, gap)
  local lo, dims = {}, {}
  for c, part in ipairs(parts) do
    local X, Y = drawings[c][1], drawings[c][2]
    local lx, ly, hx, hy = huge, huge, -huge, -huge
    for k, v in ipairs(part) do
      local wx, wy = 0.0, 0.0
      if sizes then wx, wy = 0.5 * sizes[v][1], 0.5 * sizes[v][2] end
      lx = min(lx, X[k] - wx); hx = max(hx, X[k] + wx)
      ly = min(ly, Y[k] - wy); hy = max(hy, Y[k] + wy)
    end
    lo[c] = { lx, ly }
    dims[c] = { hx - lx, hy - ly }
  end
  local area, widest = 0.0, 0.0
  for _, d in ipairs(dims) do
    area = area + (d[1] + gap) * (d[2] + gap)
    widest = max(widest, d[1])
  end
  local width = max(widest, sqrt(area))
  local order = {}
  for c = 1, #parts do order[c] = c end
  sort(order, function(a, b)
    if dims[a][2] ~= dims[b][2] then return dims[a][2] > dims[b][2] end
    return a < b
  end)
  local corner = {}
  local x, y, row = 0.0, 0.0, 0.0
  for _, c in ipairs(order) do
    if x > 0 and x + dims[c][1] > width then
      x = 0.0
      y = y + row + gap
      row = 0.0
    end
    corner[c] = { x, y }
    x = x + dims[c][1] + gap
    row = max(row, dims[c][2])
  end
  local X, Y = {}, {}
  for c, part in ipairs(parts) do
    local dx, dy = drawings[c][1], drawings[c][2]
    for k, v in ipairs(part) do
      X[v] = dx[k] - lo[c][1] + corner[c][1]
      Y[v] = dy[k] - lo[c][2] + corner[c][2]
    end
  end
  centre(X, Y, n)
  return X, Y
end

-- The entry points: rust/src/lib.rs ------------------------------------------------------------

local function check_graph(n, edges)
  if n == 0 then graph_error("the graph has no vertices") end
  local seen = {}
  for e = 1, #edges, 2 do
    local a, b = edges[e], edges[e + 1]
    if a < 1 or b < 1 or a > n or b > n then
      graph_error(string.format("edge (%d, %d) names a vertex >= %d", a - 1, b - 1, n))
    end
    if a == b then graph_error(string.format("self-loops are not supported; e.g. on vertex %d", a - 1)) end
    local key = min(a, b) * (n + 1) + max(a, b)
    if seen[key] then
      graph_error(string.format("duplicate edges are not supported; e.g. %d -- %d", a - 1, b - 1))
    end
    seen[key] = true
  end
end

-- Lay out `n` vertices; edges {{i, j}, ...} 0-based, sizes {{w, h}, ...} or nil; cfg from
-- core.config. Returns the centres {{x, y}, ...}.
function core.layout(n, edge_pairs, sizes, cfg)
  validate(cfg)
  local edges = {}
  for k, p in ipairs(edge_pairs) do
    local a, b = math.tointeger(p[1]), math.tointeger(p[2])
    if not (a and b) then graph_error("edges must be pairs of integers") end
    edges[2 * k - 1], edges[2 * k] = a + 1, b + 1
  end
  check_graph(n, edges)
  if sizes then
    local ok = #sizes == n
    for v = 1, n do
      local b = sizes[v]
      if not (b and b[1] == b[1] and b[2] == b[2] and b[1] >= 0 and b[2] >= 0 and b[1] < huge and b[2] < huge) then
        ok = false
      end
    end
    if not ok then graph_error(string.format("sizes must be %d finite, non-negative (width, height) pairs", n)) end
  end
  local rng = Rng.new(cfg.seed or 0)
  local parts = components(n, edges)
  local X, Y
  if #parts == 1 then
    X, Y = layout_connected(n, edges, cfg, rng, sizes)
  else
    local drawings = {}
    for c, part in ipairs(parts) do
      local seed = rng:next_u64()
      local px, py = layout_part(part, edges, sizes, cfg, seed)
      drawings[c] = { px, py }
    end
    X, Y = pack(n, parts, drawings, sizes, GAP * cfg.edge_strut_length)
  end
  local out = {}
  for v = 1, n do out[v] = { X[v], Y[v] } end
  return out
end

-- core.layout with settings as JSON.
function core.layout_json(n, edge_pairs, sizes, settings)
  return core.layout(n, edge_pairs, sizes, core.config(settings))
end

return core
