-- Builds every scene of scenes.lua on a surface of its own, lets it run, and
-- writes down what was made, used and moved, one JSON object a line. What the
-- fields mean is in bench/README.md; crates/tp-cli/src/scenes.rs does the same
-- with the core.
--
-- Built at tick 0, set up at SET, filled at GO; ticks are counted from GO.
local scenes = helpers.json_to_table(require("scenes"))
local SET, GO, ARRIVALS = 30, 60, 60
local first, out = nil, {}

local function say(t) out[#out + 1] = helpers.table_to_json(t) end
local function flush()
  if #out > 0 then helpers.write_file("bench/out.jsonl", table.concat(out, "\n") .. "\n", true) end
  out = {}
end
local function fault(s, text)
  if not s.fault then
    s.fault = text
    say{scene = s.name, error = text}
  end
end
local function guarded(s, f)
  if s.fault then return end
  local ok, err = pcall(f, s)
  if not ok then fault(s, tostring(err)) end
end

local function key(name, quality) return quality == "normal" and name or name .. "|" .. quality end
local function add(sum, list)
  for _, c in pairs(list) do
    local k = key(c.name, c.quality or "normal")
    sum[k] = (sum[k] or 0) + c.count
  end
end
-- Everything inside an entity but its modules.
local function inventories(e)
  local list, modules = {}, e.get_module_inventory()
  for i = 1, e.get_max_inventory_index() do
    local inv = e.get_inventory(i)
    if inv and not (modules and inv == modules) then list[#list + 1] = inv end
  end
  return list
end
local function held(e)
  local sum = {}
  for _, inv in pairs(inventories(e)) do add(sum, inv.get_contents()) end
  return sum
end

-- Scenes with the same bonuses share a force.
local forces = {}
local function force(b)
  local id = helpers.table_to_json(b)
  if forces[id] then return forces[id] end
  local f = game.create_force("bench-" .. table_size(forces))
  forces[id] = f
  f.disable_research()
  f.inserter_stack_size_bonus = b.hand or 0
  f.bulk_inserter_capacity_bonus = b.bulk_hand or 0
  f.belt_stack_size_bonus = b.belt_stack or 0
  f.mining_drill_productivity_bonus = b.mining or 0
  f.laboratory_speed_modifier = b.lab_speed or 0
  f.laboratory_productivity_bonus = b.lab_productivity or 0
  f.worker_robots_speed_modifier = b.robot_speed or 0
  f.worker_robots_storage_bonus = b.robot_cargo or 0
  f.train_braking_force_bonus = b.braking or 0
  for name, v in pairs(b.recipes or {}) do f.recipes[name].productivity_bonus = v end
  -- A new force has only the plain quality, and its modules then do nothing.
  for name in pairs(prototypes.quality) do f.unlock_quality(name) end
  return f
end

local function place(s, i, t)
  local p = prototypes.entity[t.is] or error("no entity " .. t.is)
  local tw, th, dir = p.tile_width, p.tile_height, t.dir or 0
  if dir % 8 == 4 then tw, th = th, tw end
  local x, y = t.at[1] + tw / 2, t.at[2] + th / 2
  if t.mid then x, y = t.mid[1], t.mid[2] end
  local e = s.at.create_entity{name = t.is, position = {x, y}, direction = dir, force = s.force, quality = t.q, type = t.type}
  if not e then error(t.is .. " at " .. t.at[1] .. "," .. t.at[2] .. " was not built") end
  if e.position.x ~= x or e.position.y ~= y then error(t.is .. " went to " .. e.position.x .. "," .. e.position.y) end
  if e.supports_direction and not t.mid and e.direction ~= dir then error(t.is .. " faces " .. e.direction .. ", not " .. dir) end
  s.entities[i] = e
end

local function build(s)
  local none = {treat_missing_as_default = false}
  local at = game.create_surface("bench-" .. s.index, {default_enable_all_autoplace_controls = false, no_enemies_mode = true,
    property_expression_names = {cliffiness = "0"},
    autoplace_settings = {entity = none, decorative = none, tile = {treat_missing_as_default = false, settings = {["grass-1"] = {}}}}})
  s.at, s.force = at, force(s.bonus or {})
  at.ignore_surface_conditions = true
  at.always_day = true
  at.solar_power_multiplier = s.sun
  local w, h = s.size[1], s.size[2]
  for cx = -1, math.floor(w / 32) + 1 do for cy = -1, math.floor(h / 32) + 1 do
    at.request_to_generate_chunks({cx * 32 + 16, cy * 32 + 16}, 0)
  end end
  at.force_generate_chunk_requests()
  for _, e in pairs(at.find_entities()) do e.destroy() end
  local tiles = {}
  for x = -32, (math.floor(w / 32) + 2) * 32 - 1 do for y = -32, (math.floor(h / 32) + 2) * 32 - 1 do
    if at.get_tile(x, y).name ~= "grass-1" then tiles[#tiles + 1] = {name = "grass-1", position = {x, y}} end
  end end
  at.set_tiles(tiles, false)
  for _, g in pairs(s.ground or {}) do
    tiles = {}
    for x = g.at[1], g.at[1] + g.size[1] - 1 do for y = g.at[2], g.at[2] + g.size[2] - 1 do
      tiles[#tiles + 1] = {name = g.is, position = {x, y}}
    end end
    at.set_tiles(tiles, false)
  end
  for _, r in pairs(s.recipes or {}) do s.force.recipes[r].enabled = true end
  s.entities = {}
  for i, t in ipairs(s.things) do
    if not t.later then place(s, i, t) end
  end
end

local function put(inv, name, count, quality, what)
  local n = inv.insert{name = name, count = count, quality = quality}
  if n ~= count then error((count - n) .. " " .. name .. " did not fit into " .. what) end
end

local function set(s)
  for i, t in ipairs(s.things) do
    local e = s.entities[i]
    if t.recipe then
      e.set_recipe(t.recipe, t.recipe_q)
      local r = e.get_recipe()
      if not r or r.name ~= t.recipe then error(t.is .. " did not take " .. t.recipe) end
    end
    for _, m in pairs(t.modules or {}) do put(e.get_module_inventory(), m[1], m[2], m[3], t.is) end
    if t.filter then
      e.use_filters = true
      for slot, item in ipairs(t.filter) do e.set_filter(slot, item) end
    end
    if t.station then e.backer_name = t.station end
    if t.places then e.trains_limit = t.places end
    if t.limit then e.inserter_stack_size_override = t.limit end
    if t.splitter then
      if t.splitter["in"] then e.splitter_input_priority = t.splitter["in"] end
      if t.splitter.out then e.splitter_output_priority = t.splitter.out end
      if t.splitter.filter then e.splitter_filter = t.splitter.filter end
    end
    if t.bar then e.get_inventory(defines.inventory.chest).set_bar(t.bar + 1) end
    for slot, r in ipairs(t.requests or {}) do e.get_logistic_sections().get_section(1).set_slot(slot, {value = {name = r[1], quality = "normal"}, min = r[2]}) end
    if t.from_buffers then e.request_from_buffers = true end
    if t.stores then e.storage_filter = t.stores end
  end
end

local function networks(s)
  local list, seen = {}, {}
  for _, p in pairs(s.at.find_entities_filtered{type = "electric-pole"}) do
    local id = p.electric_network_id
    if id and not seen[id] then
      seen[id] = true
      list[#list + 1] = p.electric_network_statistics
    end
  end
  return list
end
local function energy(s)
  local by = {}
  for _, n in pairs(networks(s)) do
    for name, j in pairs(n.input_counts) do by[name] = (by[name] or 0) + j end
  end
  return by
end

-- A stack, or nothing, as text: "3 iron-plate".
local function told(stack)
  return stack.count .. " " .. key(stack.name, stack.quality.name)
end
-- What lies on a belt's tile, the left lane and the right one, the foremost first.
local function on_belt(e)
  local n, lanes = 0, {}
  for l = 1, 2 do
    local list, text = e.get_transport_line(l).get_detailed_contents(), {}
    table.sort(list, function(a, b) return a.position > b.position end)
    for i, d in ipairs(list) do
      n = n + d.stack.count
      text[i] = told(d.stack)
    end
    lanes[l] = table.concat(text, ", ")
  end
  return n, n > 0 and lanes[1] .. " / " .. lanes[2] or ""
end
-- Every piece that comes onto a tile, with its lane and place (1/256 tile from the tile's corner): only the game's side can tell them apart.
local function spots(e, w, ran)
  w.known, w.spots = w.known or {}, w.spots or {}
  for l = 1, 2 do
    local line = e.get_transport_line(l)
    for _, d in pairs(line.get_detailed_contents()) do
      if not w.known[d.unique_id] and #w.spots < 60 then
        w.known[d.unique_id] = true
        local at = line.get_line_item_position(d.position)
        w.spots[#w.spots + 1] = {ran, l == 1 and "left" or "right", math.floor((at.x - e.position.x + 0.5) * 256 + 0.5),
          math.floor((at.y - e.position.y + 0.5) * 256 + 0.5), told(d.stack)}
      end
    end
  end
end

-- Robots in the air, tick by tick: how many, and what each takes and brings. They are told apart by their numbers.
local function flights(s, ran)
  local r, now = s.flown, {}
  for _, n in pairs(s.force.logistic_networks[s.at.name] or {}) do
    for _, robot in pairs(n.logistic_robots) do
      local c = robot.get_inventory(defines.inventory.robot_cargo)[1]
      now[robot.unit_number] = c.valid_for_read and {c.name, c.count} or {"", 0}
      r.air = r.air + 1
    end
  end
  local function told(what, n, item) if #r.log < 200 then r.log[#r.log + 1] = {ran, what, n, item} end end
  for id, c in pairs(now) do
    local was = r.before[id] or {"", 0}
    if c[2] > was[2] then told("takes", c[2] - was[2], c[1]) end
  end
  for id, was in pairs(r.before) do
    local left = now[id] and now[id][2] or 0
    if left < was[2] then
      r.trips, r.items = r.trips + 1, r.items + was[2] - left
      told("brings", was[2] - left, was[1])
    end
  end
  r.before = now
end

-- What an arm holds, a machine has made and not given away, a chest or a belt's tile holds, a tank contains (thousandths)
-- or an engine has burnt (joules): written down when it changes.
local function seen(e, w)
  if e.type == "transport-belt" then return on_belt(e) end
  if e.type == "furnace" or e.type == "assembling-machine" or e.type == "container" then
    local inv = e.type == "container" and e.get_inventory(defines.inventory.chest) or e.get_output_inventory()
    local n, text = 0, {}
    for i = 1, #inv do
      if inv[i].valid_for_read then
        n = n + inv[i].count
        text[#text + 1] = told(inv[i])
      end
    end
    return n, table.concat(text, ", ")
  end
  if e.type == "locomotive" then
    local b = e.burner
    local left = b.heat + b.remaining_burning_fuel
    for _, c in pairs(b.inventory.get_contents()) do left = left + c.count * prototypes.item[c.name].fuel_value end
    w.full = w.full or left
    return math.floor(w.full - left + 0.5), ""
  end
  if e.type == "inserter" then
    local h = e.held_stack
    if h.valid_for_read then return h.count, key(h.name, h.quality.name) end
    return 0, ""
  end
  local sum = 0
  for _, n in pairs(e.get_fluid_contents()) do sum = sum + n end
  return math.floor(sum * 1000 + 0.5), ""
end

local function fill(s)
  for i, t in ipairs(s.things) do
    local e = s.entities[i]
    for _, h in pairs(t.holds or {}) do put(e, h[1], h[2], h[3], t.is) end
    if t.fluid then
      local n = e.insert_fluid{name = t.fluid[1], amount = t.fluid[2]}
      if math.abs(n - t.fluid[2]) > 0.001 then error("only " .. n .. " " .. t.fluid[1] .. " went into " .. t.is) end
    end
    for _, h in pairs(t.fuel or {}) do put(e.get_fuel_inventory(), h[1], h[2], h[3], t.is) end
  end
  s.traced, s.looks = {}, {}
  if s.robots then s.flown = {air = 0, trips = 0, items = 0, before = {}, log = {}} end
  for i, t in ipairs(s.things) do
    local e = s.entities[i]
    if t.orders then
      local records = {}
      -- A station, and how many ticks it stays there; without a number for good.
      for _, o in ipairs(t.orders) do
        local name, stay = o, 2 ^ 30
        if type(o) == "table" then name, stay = o[1], o[2] end
        records[#records + 1] = {station = name, wait_conditions = {{type = "time", compare_type = "and", ticks = stay}}}
      end
      e.train.schedule = {current = 1, records = records}
      e.train.manual_mode = false
    end
    -- Where a carriage is, 1/256 tile along x, before the first tick and after each.
    if t.look and e.type == "locomotive" then seen(e, t) end
    if t.trace then s.traced[t.name or "#" .. (i - 1)] = {of = e, path = {math.floor(e.position.x * 256 + 0.5)}, speed = {0}} end
  end
  for _, o in pairs(s.ore or {}) do
    for x = o.at[1], o.at[1] + o.size[1] - 1 do for y = o.at[2], o.at[2] + o.size[2] - 1 do
      if not s.at.create_entity{name = o.is, position = {x + 0.5, y + 0.5}, amount = o.amount} then error("no " .. o.is .. " here") end
    end end
  end
  -- A drill does not notice ore that a script puts under it.
  for i in ipairs(s.things) do
    if s.entities[i] and s.entities[i].type == "mining-drill" then s.entities[i].update_connections() end
  end
  s.energy = energy(s)
  s.watched = {}
  for i, t in ipairs(s.things) do
    if t.watch then
      s.watched[#s.watched + 1] = {name = t.name or "#" .. (i - 1), of = inventories(s.entities[i]), last = 0, log = {}}
    end
  end
end

local function watch(s, ran)
  if s.robots then flights(s, ran) end
  for i, t in ipairs(s.things) do
    if t.look and ran <= t.look and s.entities[i] then
      local log = s.looks[t.name] or {}
      s.looks[t.name] = log
      local n, what = seen(s.entities[i], t)
      if s.entities[i].type == "transport-belt" then spots(s.entities[i], t, ran) end
      local last = log[#log] or {0, 0, ""}
      if n ~= last[2] or what ~= last[3] then log[#log + 1] = {ran, n, what} end
    end
  end
  for _, c in pairs(s.traced) do
    c.path[#c.path + 1] = math.floor(c.of.position.x * 256 + 0.5)
    c.speed[#c.speed + 1] = math.floor(math.abs(c.of.train.speed) * 1e6 + 0.5)
  end
  for _, w in ipairs(s.watched) do
    if #w.log < ARRIVALS then
      local n = 0
      for _, inv in ipairs(w.of) do n = n + inv.get_item_count() end
      if n ~= w.last then
        w.last = n
        w.log[#w.log + 1] = {ran, n}
      end
    end
  end
end

local function flat(by)
  local sum = {}
  for quality, list in pairs(by) do for name, n in pairs(list) do sum[name] = (sum[name] or 0) + n end end
  return sum
end
local function report(s, ran)
  local f = s.force
  local items, fluids = f.get_item_production_statistics(s.at), f.get_fluid_production_statistics(s.at)
  local r = {scene = s.name, tick = ran, at = {}, belts = {}, hands = {}, lying = {}, status = {}, energy_by = energy(s), energy = 0,
    made = flat(items.input_quality_counts), used = flat(items.output_quality_counts),
    made_q = items.input_quality_counts, fluid_made = fluids.input_counts, fluid_used = fluids.output_counts}
  if s.robots then r.robots = {["in the air"] = s.flown.air / ran, trips = s.flown.trips, items = s.flown.items} end
  for name, j in pairs(r.energy_by) do
    r.energy_by[name] = j - (s.energy[name] or 0)
    r.energy = r.energy + r.energy_by[name]
  end
  for _, g in pairs(s.at.find_entities_filtered{type = "item-entity"}) do
    add(r.lying, {{name = g.stack.name, quality = g.stack.quality.name, count = g.stack.count}})
  end
  for i, t in ipairs(s.things) do
    local e = s.entities[i]
    if t.name then
      r.at[t.name] = held(e)
      if e.type == "storage-tank" then
        for name, n in pairs(e.get_fluid_contents()) do r.at[t.name][name] = n end
      end
      for name, code in pairs(defines.entity_status) do if e.status == code then r.status[t.name] = name end end
    end
    if e.type == "inserter" and e.held_stack.valid_for_read then
      add(r.hands, {{name = e.held_stack.name, quality = e.held_stack.quality.name, count = e.held_stack.count}})
    end
    if prototypes.entity[t.is].belt_speed then
      for l = 1, e.get_max_transport_line_index() do add(r.belts, e.get_transport_line(l).get_contents()) end
    end
  end
  say(r)
end

script.on_event(defines.events.on_tick, function(ev)
  if not first then
    first = ev.tick
    for i, s in ipairs(scenes) do s.index = i end
    for _, s in ipairs(scenes) do guarded(s, build) end
  end
  local t = ev.tick - first
  if t == SET then for _, s in ipairs(scenes) do guarded(s, set) end end
  if t == GO then for _, s in ipairs(scenes) do guarded(s, fill) end end
  local ran = t - GO
  if ran > 0 then
    for _, s in ipairs(scenes) do
      if not s.fault then
        watch(s, ran)
        for i, t in ipairs(s.things) do
          if t.later == ran then guarded(s, function() place(s, i, t) end) end
        end
        for k, mark in ipairs(s.ticks) do
          if ran == mark then
            guarded(s, function() report(s, ran) end)
            if k == #s.ticks then
              local log = {}
              for _, w in ipairs(s.watched) do log[w.name] = w.log end
              local paths = {}
              local speeds = {}
              for name, c in pairs(s.traced) do paths[name], speeds[name] = c.path, c.speed end
              local came = {}
              for _, t in ipairs(s.things) do if t.spots then came[t.name] = t.spots end end
              say{scene = s.name, flights = s.flown and s.flown.log, arrivals = log, paths = paths, speeds = speeds, looks = s.looks, spots = came}
            end
          end
        end
      end
    end
  end
  flush()
end)
