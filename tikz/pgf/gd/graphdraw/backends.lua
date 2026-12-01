-- The two ways graph-draw's TikZ library runs the layout: the compiled Rust core through
-- LuaTeX's ffi (only with --shell-escape), or the Lua port.

local backends = {}

local SEP = package.config:sub(1, 1)

-- The JSON settings for the core: the preset, seed and gap, then the user's own settings.
local function settings_json(s)
  local preset = tostring(s.preset or "diagram")
  assert(not preset:find('["\\]'), "graph-draw: invalid preset " .. preset)
  local extra = s.extra and s.extra:match("^%s*{?(.-)}?%s*$") or ""
  return string.format('{"preset": "%s", "seed": %d, "edge_strut_length": %.17g%s%s}',
    preset, s.seed or 0, s.edge_strut_length, extra ~= "" and ", " or "", extra)
end
backends.settings_json = settings_json

-- The core's shared library: GRAPHDRAW_CORE, else next to this file.
local function library_path()
  local env = os.getenv("GRAPHDRAW_CORE")
  if env and env ~= "" then return env end
  local here = kpse and kpse.find_file("pgf/gd/graphdraw/backends", "lua")
  if not here then return nil end
  local dir = here:match("^(.*)[/\\]") or "."
  local ffi = require "ffi"
  local name = ffi.os == "Windows" and "graph_draw_core.dll"
    or ffi.os == "OSX" and "libgraph_draw_core.dylib"
    or "libgraph_draw_core.so"
  return dir .. SEP .. name
end

local core, core_error -- the loaded library, or why it couldn't be loaded

local function load_core()
  if core or core_error then return core, core_error end
  local ok, ffi = pcall(require, "ffi")
  if not ok or type(ffi) ~= "table" then
    core_error = "LuaTeX's ffi is only available with --shell-escape"
    return nil, core_error
  end
  local path = library_path()
  if not path then
    core_error = "can't find the graph-draw core library"
    return nil, core_error
  end
  pcall(ffi.cdef, [[
    int32_t gd_layout(size_t n, const uint32_t *edges, size_t m, const double *sizes,
                      const char *settings_json, double *out, char *error, size_t error_len);
  ]])
  local loaded, lib = pcall(ffi.load, path)
  if not loaded then
    core_error = "can't load " .. path .. ": " .. tostring(lib)
    return nil, core_error
  end
  core = { ffi = ffi, lib = lib }
  return core
end

-- The compiled core: centres as { {x, y}, ... }.
function backends.ffi(n, edges, sizes, settings)
  local c, err = load_core()
  if not c then error("graph-draw: " .. err, 0) end
  local ffi = c.ffi
  local m = #edges
  local e = ffi.new("uint32_t[?]", 2 * m + 1)
  for k, p in ipairs(edges) do
    e[2 * k - 2], e[2 * k - 1] = p[1], p[2]
  end
  local s = ffi.new("double[?]", 2 * n)
  for i, b in ipairs(sizes) do
    s[2 * i - 2], s[2 * i - 1] = b[1], b[2]
  end
  local out = ffi.new("double[?]", 2 * n)
  local msg = ffi.new("char[?]", 512)
  local rc = c.lib.gd_layout(n, e, m, s, settings_json(settings), out, msg, 512)
  if rc ~= 0 then error("graph-draw: " .. ffi.string(msg), 0) end
  local pos = {}
  for i = 1, n do pos[i] = { tonumber(out[2 * i - 2]), tonumber(out[2 * i - 1]) } end
  return pos
end

-- The Lua port.
function backends.lua(n, edges, sizes, settings)
  local ok, port = pcall(require, "pgf.gd.graphdraw.core")
  if not ok then error("graph-draw: the Lua port isn't available: " .. tostring(port), 0) end
  local done, pos = pcall(port.layout_json, n, edges, sizes, settings_json(settings))
  if not done then error("graph-draw: " .. tostring(pos), 0) end
  return pos
end

-- Which backend ran last, and with what, for reports and tests.
backends.last = nil
backends.last_request = nil

function backends.layout(which, n, edges, sizes, settings)
  which = which or "auto"
  if which == "auto" then
    which = load_core() and "ffi" or "lua"
  end
  local run = backends[which]
  if type(run) ~= "function" or which == "layout" or which == "settings_json" then
    error("graph-draw: unknown backend " .. tostring(which) .. " (auto, ffi or lua)", 0)
  end
  backends.last = which
  backends.last_request = { n = n, edges = edges, sizes = sizes, settings = settings_json(settings) }
  return run(n, edges, sizes, settings)
end

return backends
