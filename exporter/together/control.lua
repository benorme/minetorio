-- Which two things may stand together: one is put down on an empty map, and for every other the game is asked
-- whether a player could build it here and there around it. Nothing is built but the first, so that no answer
-- depends on the one before. Lengths are tiles.
--
-- tracks.txt   first second dir1 dir2 : +dx,dy -dx,dy ...   where the second may stand (+) and where not (-), of all
--              places it could stand alone
-- stands.txt   name type dir x y box: where each comes to stand when it is put down at 0, 0
-- things.txt   the same for everything that is not track, at the places where two footprints begin to touch
local config = require("config")
local REACH = 10
local jobs, at, lines, surface

local function flush(file)
  helpers.write_file("together/" .. file, #lines > 0 and table.concat(lines, "\n") .. "\n" or "", true)
  lines = {}
end

local function is_track(p)
  return p.type == "straight-rail" or p.type == "half-diagonal-rail" or p.type == "curved-rail-a" or p.type == "curved-rail-b"
    or p.type == "elevated-straight-rail" or p.type == "elevated-half-diagonal-rail" or p.type == "elevated-curved-rail-a"
    or p.type == "elevated-curved-rail-b" or p.type == "rail-ramp"
end

local function ask(name, x, y, dir)
  return surface.can_place_entity{name = name, position = {x, y}, direction = dir, force = "player",
    build_check_type = defines.build_check_type.manual}
end

local function put(name, x, y, dir)
  return surface.create_entity{name = name, position = {x, y}, direction = dir, force = "player", raise_built = false}
end

local function clear()
  for _, e in pairs(surface.find_entities_filtered{force = "player"}) do e.destroy() end
end

-- The directions in which a thing looks different to whoever puts something beside it, and where it comes to stand
-- in each when it is put down at 0, 0: the game moves it onto its grid.
local function ways(p)
  local out = {}
  for dir = 0, 15 do
    local e = put(p.name, 0, 0, dir)
    if e then
      local x, y, d = e.position.x, e.position.y, e.direction
      local key = d
      if not out[key] then out[key] = {dir = d, x = x, y = y} end
      e.destroy()
    end
    clear()
  end
  local list = {}
  for _, w in pairs(out) do list[#list + 1] = w end
  table.sort(list, function(a, b) return a.dir < b.dir end)
  return list
end

local function plan()
  jobs, at, lines = {}, 0, {}
  local tracks, things = {}, {}
  local names, stands = {}, {}
  for name, p in pairs(prototypes.entity) do
    if p.items_to_place_this and #p.items_to_place_this > 0 or is_track(p) then names[#names + 1] = name end
  end
  table.sort(names)
  for _, name in ipairs(names) do
    local p = prototypes.entity[name]
    local w = ways(p)
    for _, v in ipairs(w) do
      local b = p.collision_box
      stands[#stands + 1] = string.format("%s %s %d %g %g %g %g %g %g", name, p.type, v.dir, v.x, v.y, b.left_top.x, b.left_top.y, b.right_bottom.x, b.right_bottom.y)
    end
    if #w == 0 then
      lines[#lines + 1] = name .. " " .. p.type
    elseif is_track(p) then
      for _, v in ipairs(w) do tracks[#tracks + 1] = {name = name, w = v} end
    else
      for i, v in ipairs(w) do
        -- A footprint is the same the other way round.
        if v.dir < 8 then things[#things + 1] = {name = name, w = v, box = p.collision_box} end
      end
    end
  end
  flush("not-alone.txt")
  helpers.write_file("together/stands.txt", table.concat(stands, "\n") .. "\n", false)
  for _, a in ipairs(tracks) do jobs[#jobs + 1] = {a = a, others = tracks, all = true, file = "tracks.txt"} end
  for _, a in ipairs(tracks) do jobs[#jobs + 1] = {a = a, others = things, all = true, file = "track-and-things.txt"} end
  for _, a in ipairs(things) do jobs[#jobs + 1] = {a = a, others = things, all = false, file = "things.txt"} end
  helpers.write_file("together/jobs.txt", #jobs .. "\n", false)
end

-- Half the tiles a thing takes, across and down.
local function half(t)
  local w = math.ceil(t.box.right_bottom.x - t.box.left_top.x - 0.001)
  local h = math.ceil(t.box.right_bottom.y - t.box.left_top.y - 0.001)
  if t.w.dir % 8 == 4 then w, h = h, w end
  return w / 2, h / 2
end

local function places(job, b)
  local a, out = job.a, {}
  if job.all then
    -- Everywhere it can come to stand within reach.
    local step = is_track(prototypes.entity[b.name]) and 2 or 1
    for y = -REACH, REACH, step do
      for x = -REACH, REACH, step do out[#out + 1] = {b.w.x + x, b.w.y + y} end
    end
  else
    -- In the middle of it, and at each side and corner once a tile into it and once just beside it.
    local aw, ah = half(a)
    local bw, bh = half(b)
    for _, sx in ipairs{-1, 0, 1} do
      for _, sy in ipairs{-1, 0, 1} do
        for into = 0, 1 do
          local x = a.w.x + sx * (aw + bw - into)
          local y = a.w.y + sy * (ah + bh - into)
          -- Onto its own grid.
          x = math.floor(x - b.w.x + 0.5) + b.w.x
          y = math.floor(y - b.w.y + 0.5) + b.w.y
          out[#out + 1] = {x, y}
        end
      end
    end
  end
  return out
end

local function run(job)
  local a = job.a
  clear()
  local alone = {}
  for i, b in ipairs(job.others) do
    local free = {}
    for _, p in ipairs(places(job, b)) do
      if ask(b.name, p[1], p[2], b.w.dir) then free[#free + 1] = p end
    end
    alone[i] = free
  end
  if not put(a.name, a.w.x, a.w.y, a.w.dir) then error("cannot stand any more: " .. a.name) end
  for i, b in ipairs(job.others) do
    local not_here, seen = {}, {}
    for _, p in ipairs(alone[i]) do
      local key = (p[1] - a.w.x) .. "," .. (p[2] - a.w.y)
      if not seen[key] then
        seen[key] = true
        not_here[#not_here + 1] = (ask(b.name, p[1], p[2], b.w.dir) and "+" or "-") .. key
      end
    end
    lines[#lines + 1] = a.name .. " " .. b.name .. " " .. a.w.dir .. " " .. b.w.dir .. " : " .. table.concat(not_here, " ")
  end
  clear()
  flush(job.file)
end

script.on_event(defines.events.on_tick, function()
  if not jobs then
    surface = game.create_surface("together", {width = 200, height = 200, default_enable_all_autoplace_controls = false,
      autoplace_settings = {entity = {treat_missing_as_default = false}, decorative = {treat_missing_as_default = false}}, property_expression_names = {elevation = "1000"}})
    surface.request_to_generate_chunks({0, 0}, 3)
    surface.force_generate_chunk_requests()
    for _, e in pairs(surface.find_entities()) do e.destroy() end
    game.forces.player.chart(surface, {{-90, -90}, {90, 90}})
    plan()
    return
  end
  for _ = 1, config.each do
    at = at + 1
    if at > #jobs then
      if at == #jobs + 1 then helpers.write_file("together/done.txt", #jobs .. "\n", false) end
      return
    end
    run(jobs[at])
  end
end)
