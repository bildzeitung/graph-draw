-- Records every graph TikZ's graph drawing layer draws, for the tests and the study: one JSON
-- line per graph with the layout's CPU seconds, each vertex's name, position and bounding box
-- (pt, relative to the position), and each edge's ends and the points of its path (pt), if the
-- layout gave it one; for graph-draw, also the request it sent the core. Load it after \usegdlibrary:
--
--   \directlua{require("gdcapture")}
--
-- The file is GDCAPTURE, or gdcapture.jsonl.

local InterfaceCore = require "pgf.gd.interface.InterfaceCore"
local InterfaceToDisplay = require "pgf.gd.interface.InterfaceToDisplay"

local path = os.getenv("GDCAPTURE") or "gdcapture.jsonl"
local out = assert(io.open(path, "a"))

local seconds, record = 0, nil

local function timed(f)
  return function(...)
    local t0 = os.clock()
    local r = table.pack(f(...))
    seconds = seconds + os.clock() - t0
    return table.unpack(r, 1, r.n)
  end
end
InterfaceToDisplay.runGraphDrawingAlgorithm = timed(InterfaceToDisplay.runGraphDrawingAlgorithm)
InterfaceToDisplay.resumeGraphDrawingCoroutine = timed(InterfaceToDisplay.resumeGraphDrawingCoroutine)

local function num(x) return string.format("%.6f", x) end
local function str(s) return '"' .. tostring(s):gsub('[\\"]', "\\%0") .. '"' end

local binding = InterfaceCore.binding
local renderStart, renderVertex, renderEdge, renderStop =
  binding.renderStart, binding.renderVertex, binding.renderEdge, binding.renderStop

function binding:renderStart(...)
  record = { vertices = {}, edges = {} }
  return renderStart(self, ...)
end

function binding:renderVertex(v, ...)
  local x1, y1, x2, y2 = v:boundingBox()
  record.vertices[#record.vertices + 1] = string.format("[%s, %s, %s, %s, %s, %s, %s]",
    str(v.name), num(v.pos.x), num(v.pos.y), num(x1), num(y1), num(x2), num(y2))
  return renderVertex(self, v, ...)
end

function binding:renderEdge(e, ...)
  local bends = {}
  for _, c in ipairs(e.path) do
    if type(c) == "table" and c.x then bends[#bends + 1] = "[" .. num(c.x) .. ", " .. num(c.y) .. "]" end
  end
  record.edges[#record.edges + 1] = string.format("[%s, %s, [%s]]", str(e.tail.name), str(e.head.name),
    table.concat(bends, ", "))
  return renderEdge(self, e, ...)
end

function binding:renderStop(...)
  local backend = package.loaded["pgf.gd.graphdraw.backends"]
  local request = "null"
  local q = backend and backend.last_request
  if q then
    local e, s = {}, {}
    for _, p in ipairs(q.edges) do e[#e + 1] = "[" .. p[1] .. ", " .. p[2] .. "]" end
    for _, b in ipairs(q.sizes) do s[#s + 1] = "[" .. num(b[1]) .. ", " .. num(b[2]) .. "]" end
    request = string.format('{"n": %d, "edges": [%s], "sizes": [%s], "settings": %s}',
      q.n, table.concat(e, ", "), table.concat(s, ", "), str(q.settings))
  end
  out:write(string.format('{"seconds": %s, "backend": %s, "request": %s, "vertices": [%s], "edges": [%s]}\n',
    num(seconds), backend and backend.last and str(backend.last) or "null", request,
    table.concat(record.vertices, ", "), table.concat(record.edges, ", ")))
  out:flush()
  seconds, record = 0, nil
  if backend then backend.last, backend.last_request = nil, nil end
  return renderStop(self, ...)
end
