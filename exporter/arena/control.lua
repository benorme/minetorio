-- A wall from edge to edge of an empty surface, turrets without power behind
-- it, and ten groups that march on them, each in a lane of its own:
-- twelve of each kind, then twice the raid of the owner's save, the second
-- time against more walls. Positions are written in 1/256 tiles.
local config = require("config")
local W, H, LANE = 600, 704, 64
local KINDS = {"small-biter", "medium-biter", "big-biter", "behemoth-biter", "small-spitter", "medium-spitter", "big-spitter", "behemoth-spitter"}
local MIXED = {{"behemoth-biter", 5}, {"behemoth-spitter", 11}, {"big-biter", 23}, {"big-spitter", 19}, {"medium-biter", 6}, {"medium-spitter", 3}}
local units, index, out, first = {}, {}, {}, nil

local function p(x) return math.floor(x * 256 + 0.5) end
local function say(name, ...)
  out[name] = out[name] or {}
  table.insert(out[name], table.concat({...}, " "))
end
local function flush()
  for name, lines in pairs(out) do
    if #lines > 0 then helpers.write_file("arena/" .. name .. ".txt", table.concat(lines, "\n") .. "\n", true) end
    out[name] = {}
  end
end

local function set_up()
  local none = {treat_missing_as_default = false}
  local s = game.create_surface("arena", {width = W, height = H, default_enable_all_autoplace_controls = false, no_enemies_mode = true,
    property_expression_names = {cliffiness = "0"},
    autoplace_settings = {entity = none, decorative = none, tile = {treat_missing_as_default = false, settings = {["grass-1"] = {}}}}})
  s.request_to_generate_chunks({0, 0}, 11)
  s.force_generate_chunk_requests()
  local t = {}
  for x = -W / 2, W / 2 - 1 do for y = -H / 2, H / 2 - 1 do t[#t + 1] = {name = "grass-1", position = {x, y}} end end
  s.set_tiles(t, false)
  for _, e in pairs(s.find_entities()) do e.destroy() end
  local function put(name, x, y)
    s.create_entity{name = name, position = {x, y}, force = "player"}
    say("things", name, p(x), p(y))
  end
  for y = -H / 2, H / 2 - 1 do put("stone-wall", 0.5, y + 0.5) end
  for lane = 0, 9 do
    local y0 = -H / 2 + LANE / 2 + LANE * lane
    if lane == 9 then
      for y = y0 - 30, y0 + 30 do for _, x in pairs{5.5, 17.5, 18.5} do put("stone-wall", x, y + 0.5) end end
    end
    for k = -5, 5 do put("laser-turret", config.turret_x, y0 + 2 * k) end
    local g = s.create_unit_group{position = {-150, y0}, force = "enemy"}
    local list = {}
    for _, m in ipairs(lane < 8 and {{KINDS[lane + 1], 12}} or MIXED) do for _ = 1, m[2] do list[#list + 1] = m[1] end end
    local side = math.ceil(math.sqrt(#list))
    for i, n in ipairs(list) do
      local x, y = -150 + 2 * ((i - 1) % side) - side, y0 + 2 * math.floor((i - 1) / side) - side
      local e = s.create_entity{name = n, position = {x, y}, force = "enemy"}
      units[#units + 1] = e
      index[e.unit_number] = #units
      say("units", #units, lane, n, p(x), p(y))
      g.add_member(e)
    end
    g.set_command{type = defines.command.attack_area, destination = {20, y0}, radius = 16, distraction = defines.distraction.by_enemy}
    g.start_moving()
  end
end

script.on_event(defines.events.on_tick, function(ev)
  if not first then first = ev.tick; set_up() end
  local t = ev.tick - first
  for i, e in ipairs(units) do
    if e.valid then say("moves", t, i, p(e.position.x), p(e.position.y)) end
  end
  if t % 100 == 99 then flush() end
end)
-- tick, who (0: nobody known), what was hit and where, damage, health left
script.on_event(defines.events.on_entity_damaged, function(ev)
  if not first then return end
  local e, c = ev.entity, ev.cause
  say("hits", ev.tick - first, c and c.valid and index[c.unit_number] or 0, e.name, p(e.position.x), p(e.position.y),
    string.format("%.3f %.3f", ev.final_damage_amount, ev.final_health))
end)
