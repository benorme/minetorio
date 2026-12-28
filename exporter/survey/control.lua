-- One map in each tick: a surface with the settings of an ordinary world, but
-- for the seed and what the job changes, is made, written down and deleted.
-- Lengths are tiles.
local jobs = require("config")
local GRID, BIN = 4, 8
local first

local function writer(job, what)
  local file, lines = "survey/" .. job.name .. "/" .. what .. ".txt", {}
  local function flush()
    helpers.write_file(file, #lines > 0 and table.concat(lines, "\n") .. "\n" or "", true)
    lines = {}
  end
  return function(line)
    lines[#lines + 1] = line
    if #lines >= 50000 then flush() end
  end, flush
end

local function survey(job)
  local set = game.surfaces.nauvis.map_gen_settings
  set.seed = job.seed
  for name, dial in pairs(job.controls or {}) do
    if not set.autoplace_controls[name] then error("no control " .. name) end
    set.autoplace_controls[name] = dial
  end
  set.autoplace_settings.decorative = {treat_missing_as_default = false, settings = {}}
  local s = game.create_surface(job.name, set)
  local cx, cy, r = job.x or 0, job.y or 0, job.radius
  s.request_to_generate_chunks({cx, cy}, math.ceil(r / 32) + 1)
  s.force_generate_chunk_requests()
  local area = {{cx - r, cy - r}, {cx + r, cy + r}}
  local floor = math.floor

  local say, done = writer(job, "ore")
  for _, e in pairs(s.find_entities_filtered{area = area, type = "resource"}) do
    say(e.name .. " " .. floor(e.position.x) .. " " .. floor(e.position.y) .. " " .. e.amount)
  end
  done()

  say, done = writer(job, "things")
  for _, e in pairs(s.find_entities_filtered{area = area, type = {"cliff", "unit-spawner", "turret", "simple-entity"}}) do
    say(e.name .. " " .. floor(e.position.x) .. " " .. floor(e.position.y))
  end
  done()

  local bins = {}
  for _, e in pairs(s.find_entities_filtered{area = area, type = "tree"}) do
    local key = floor(e.position.x / BIN) .. " " .. floor(e.position.y / BIN)
    bins[key] = (bins[key] or 0) + 1
  end
  say, done = writer(job, "trees")
  for key, n in pairs(bins) do say(key .. " " .. n) end
  done()

  -- A letter for each kind of ground, row by row, and which letter is which.
  local letters, names = {}, 0
  say, done = writer(job, "ground")
  for y = cy - r, cy + r - 1, GRID do
    local row = {}
    for x = cx - r, cx + r - 1, GRID do
      local name = s.get_tile(x, y).name
      if not letters[name] then
        letters[name] = string.char(65 + names)
        names = names + 1
      end
      row[#row + 1] = letters[name]
    end
    say(table.concat(row))
  end
  done()
  say, done = writer(job, "job")
  say("seed " .. job.seed)
  say("area " .. cx - r .. " " .. cy - r .. " " .. cx + r .. " " .. cy + r)
  say("grid " .. GRID)
  say("bin " .. BIN)
  for name, p in pairs(prototypes.get_entity_filtered{{filter = "type", type = "resource"}}) do
    if p.infinite_resource then say("usual " .. name .. " " .. p.normal_resource_amount) end
  end
  for name, letter in pairs(letters) do
    say((prototypes.tile[name].collision_mask.layers.water_tile and "water " or "land ") .. letter .. " " .. name)
  end
  done()
  game.delete_surface(s)
end

script.on_event(defines.events.on_tick, function(ev)
  first = first or ev.tick
  local job = jobs[ev.tick - first + 1]
  if job then survey(job) end
end)
