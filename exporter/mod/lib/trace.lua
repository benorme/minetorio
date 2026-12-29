-- Follow a small set of entities through time.
-- config: ticks, every, and either robots = true, units = {unit numbers} or
-- box = {x0, y0, x1, y1} in tiles with surface = name or index.
local entity = require("lib.entity")
local export = require("lib.export")
local out = require("lib.out")
local robots = require("lib.robots")

local trace = {}

local writer, watched, samples, rows, finished

function trace.start(config)
  watched, samples, rows, finished = {}, 0, 0, false
  if config.robots then
    -- Not single things: every network as a whole.
  elseif config.units then
    for _, id in ipairs(config.units) do
      local e = game.get_entity_by_unit_number(id)
      if not e then error("trace: no entity with unit number " .. id) end
      watched[#watched + 1] = e
    end
  else
    local surface = game.get_surface(config.surface)
    if not surface then error("trace: no surface " .. tostring(config.surface)) end
    local b = config.box
    for _, e in pairs(surface.find_entities_filtered { area = { { b[1], b[2] }, { b[3], b[4] } } }) do
      if e.unit_number then watched[#watched + 1] = e end
    end
    table.sort(watched, function(a, c) return a.unit_number < c.unit_number end)
  end
  writer = out.writer(config.out .. "/trace.jsonl")
end

local function finish(config, elapsed)
  finished = true
  writer:flush()
  local manifest = {
    format = export.FORMAT, mode = "trace", game_version = helpers.game_version,
    mods = script.active_mods, first_tick = game.tick - elapsed, last_tick = game.tick,
    every = config.every, samples = samples, rows = rows, entities = #watched,
    box = config.box, surface = config.surface, units = config.units,
  }
  export.world_settings(manifest)
  manifest.problems = export.problems()
  out.document(config.out .. "/manifest.json", manifest)
  out.document(config.out .. "/done.json", { ok = true, tick = game.tick })
end

function trace.sample(config, elapsed)
  if finished then return end
  if elapsed % config.every == 0 then
    samples = samples + 1
    if config.robots then rows = rows + robots.sample(function(r) writer:put(r) end) end
    for _, e in ipairs(watched) do
      if e.valid then
        local r = entity.record(e, entity.context())
        r.tick = game.tick
        writer:put(r)
        rows = rows + 1
      end
    end
  end
  if elapsed >= config.ticks then finish(config, elapsed) end
end

return trace
