local conv = require("lib.conv")
local attrs = require("lib.attrs")
local entity = require("lib.entity")
local out = require("lib.out")

local export = {}

export.FORMAT = 3

local u256, ref, refs, value = conv.u256, conv.ref, conv.refs, conv.value
local try = attrs.try

local function sorted_keys(t)
  local keys = {}
  for k in pairs(t) do keys[#keys + 1] = k end
  table.sort(keys)
  return keys
end

local function generated_chunks(surface)
  local list = {}
  for c in surface.get_chunks() do
    if surface.is_chunk_generated(c) then list[#list + 1] = { c.x, c.y } end
  end
  table.sort(list, function(a, b)
    if a[2] ~= b[2] then return a[2] < b[2] end
    return a[1] < b[1]
  end)
  return list
end

-- Tiles that a player can place may have something remembered underneath.
local function covering_tiles()
  local t = {}
  for name, p in pairs(prototypes.tile) do
    local items = p.items_to_place_this
    if p.is_foundation or (items and #items > 0) then t[name] = true end
  end
  return t
end

-- What things take to write down, as measured, in fortieths of a millisecond:
-- the ground of a chunk, its ore, and an entity by its type.
local CHUNK_WORK, ORE_WORK, ENTITY_WORK = 34, 4, 6
local type_work = {
  tree = 0.5, fish = 1, cliff = 1, ["transport-belt"] = 8, ["underground-belt"] = 14,
  splitter = 14, ["mining-drill"] = 14, resource = 0,
}

local function work_of(surface, chunks)
  local work = (CHUNK_WORK + ORE_WORK) * #chunks + ENTITY_WORK * surface.count_entities_filtered {}
  for ty, w in pairs(type_work) do
    work = work + (w - ENTITY_WORK) * surface.count_entities_filtered { type = ty }
  end
  return work
end

local function write_tiles(surface, chunks, path, covering, tally)
  local w = out.writer(path)
  local get_tile, concat = surface.get_tile, table.concat
  local get_hidden, get_double = surface.get_hidden_tile, surface.get_double_hidden_tile
  for _, c in ipairs(chunks) do
    local x0, y0 = c[1] * 32, c[2] * 32
    local palette, slot, idx = {}, {}, {}
    local function index_of(name)
      local i = slot[name]
      if not i then
        i = #palette
        palette[i + 1] = name
        slot[name] = i
      end
      return i
    end
    local hidden, double = {}, {}
    local n = 0
    for y = y0, y0 + 31 do
      for x = x0, x0 + 31 do
        local name = get_tile(x, y).name
        idx[n + 1] = index_of(name)
        tally[name] = (tally[name] or 0) + 1
        if covering[name] then
          local h = get_hidden { x, y }
          if h then hidden[#hidden + 1] = "[" .. n .. "," .. index_of(h) .. "]" end
          local d = get_double { x, y }
          if d then double[#double + 1] = "[" .. n .. "," .. index_of(d) .. "]" end
        end
        n = n + 1
      end
    end
    local pollution = surface.get_pollution { x0, y0 }
    w:raw(concat {
      '{"cx":', c[1], ',"cy":', c[2],
      ',"palette":', helpers.table_to_json(palette),
      ',"tiles":[', concat(idx, ","), "]",
      #hidden > 0 and ',"hidden":[' .. concat(hidden, ",") .. "]" or "",
      #double > 0 and ',"double_hidden":[' .. concat(double, ",") .. "]" or "",
      pollution > 0 and ',"pollution":' .. string.format("%.17g", pollution) or "",
      "}",
    })
    out.did(CHUNK_WORK)
  end
  w:flush()
end

local function write_resources(surface, chunks, path, tally)
  local w = out.writer(path)
  local floor = math.floor
  for _, c in ipairs(chunks) do
    local x0, y0 = c[1] * 32, c[2] * 32
    local found = surface.find_entities_filtered {
      type = "resource", area = { { x0, y0 }, { x0 + 32, y0 + 32 } },
    }
    local by_name = {}
    for _, e in pairs(found) do
      local p = e.position
      -- An ore on the border is found from both chunks; its centre decides.
      if floor(p.x / 32) == c[1] and floor(p.y / 32) == c[2] then
        local name = e.name
        local list = by_name[name]
        if not list then list = {}; by_name[name] = list end
        local initial = e.initial_amount
        list[#list + 1] = { u256(p.x), u256(p.y), e.amount, initial }
        tally[name] = (tally[name] or 0) + 1
      end
    end
    if next(by_name) then w:put { cx = c[1], cy = c[2], resources = by_name } end
    out.did(ORE_WORK)
  end
  w:flush()
end

-- Types with a home of their own: resources.jsonl, and surface.json's
-- segmented_units.
local elsewhere = { resource = true, segment = true, ["segmented-unit"] = true }

-- Entities type by type, so only one type's handles are alive at a time.
local function write_entities(surface, path, ctx, tally)
  local w = out.writer(path)
  local types = {}
  for _, p in pairs(prototypes.entity) do
    if not elsewhere[p.type] then types[p.type] = true end
  end
  for _, ty in ipairs(sorted_keys(types)) do
    local work = type_work[ty] or ENTITY_WORK
    for _, e in pairs(surface.find_entities_filtered { type = ty }) do
      if e.valid then
        w:put(entity.record(e, ctx))
        tally[e.name] = (tally[e.name] or 0) + 1
      end
      out.did(work)
    end
  end
  w:flush()
end

local function segmented_units(surface)
  local t = {}
  for _, s in pairs(surface.get_segmented_units()) do
    local segments = {}
    for _, seg in pairs(s.segments) do
      local e, p, o = seg.entity, seg.position, seg.orientation
      segments[#segments + 1] = {
        id = ref(e), name = seg.prototype.name, x = p and u256(p.x), y = p and u256(p.y),
        orientation = o and math.floor(o * 65536 + 0.5) % 65536,
      }
    end
    t[#t + 1] = {
      id = s.unit_number, name = s.prototype.name, force = s.force.name, health = s.health,
      max_health = s.max_health, speed = s.speed, target_speed = s.target_speed,
      body = value(s.get_body_nodes()), segments = segments,
    }
  end
  return #t > 0 and t or nil
end

local function territories(surface)
  local t = {}
  for _, terr in pairs(surface.get_territories()) do
    local chunks, units = {}, {}
    for _, c in pairs(terr.get_chunks()) do chunks[#chunks + 1] = { c.x, c.y } end
    for _, s in pairs(terr.get_segmented_units()) do units[#units + 1] = s.unit_number end
    t[#t + 1] = { chunks = chunks, patrol = value(terr.get_patrol_path()), units = units }
  end
  return #t > 0 and t or nil
end

local function surface_record(surface, chunks)
  local r = attrs.copy("surface", surface, attrs.surface, {})
  r.planet = surface.planet and surface.planet.name
  r.properties = {}
  for name in pairs(prototypes.surface_property) do
    r.properties[name] = surface.get_property(name)
  end
  r.chunks = chunks
  r.segmented_units = try("surface", "segmented_units", segmented_units, surface)
  r.territories = try("surface", "territories", territories, surface)
  return r
end

-- What the game itself says is there, for check_bundle.py. Every question goes
-- through the whole surface, so first only for what was written: if that is as
-- much as there is in all, there is nothing of any other name.
local function game_counts(surface, written)
  local function count(names)
    local by_name, by_type, total = {}, {}, 0
    for name in pairs(names) do
      local n = surface.count_entities_filtered { name = name }
      if n > 0 then
        by_name[name] = n
        local ty = prototypes.entity[name].type
        by_type[ty] = (by_type[ty] or 0) + n
        total = total + n
      end
    end
    return by_name, by_type, total
  end
  local by_name, by_type, total = count(written)
  if total ~= surface.count_entities_filtered {} then return count(prototypes.entity) end
  return by_name, by_type, total
end

local function keyed(collection, fn)
  local t = {}
  for name, item in pairs(collection) do
    local v = fn(name, item)
    if v ~= nil and v ~= 0 and v ~= false then t[name] = v end
  end
  return t
end

local function statistics(s)
  return { produced = s.input_counts, consumed = s.output_counts }
end

-- Tiles covered facing north, and whether they turn with the entity.
local function footprints()
  local t = {}
  for name, p in pairs(prototypes.entity) do
    if p.tile_width > 0 and p.tile_height > 0 then
      t[name] = { tiles = { p.tile_width, p.tile_height }, turns = p.supports_direction }
    end
  end
  return t
end

-- Defaults filled in by the game, which the raw data dump leaves out.
local function destructibles()
  local t = {}
  for name, p in pairs(prototypes.entity) do
    local ok, healing = pcall(function() return p.healing_per_tick end)
    local health = p.get_max_health()
    if ok and healing and health and health > 0 then
      local mask = p.collision_mask
      local layers = sorted_keys(mask.layers)
      t[name] = {
        type = p.type, max_health = health, healing_per_tick = healing,
        resistances = p.resistances, loot = p.loot, collision_box = conv.box(p.collision_box),
        collision_layers = layers, collides_with_tiles_only = mask.colliding_with_tiles_only,
        not_colliding_with_itself = mask.not_colliding_with_itself,
        military_target = p.is_military_target,
      }
    end
  end
  return t
end

local function force_record(f)
  local r = attrs.copy("force", f, attrs.force, { name = f.name })
  r.current_research = f.current_research and f.current_research.name
  r.previous_research = f.previous_research and f.previous_research.name
  r.research_queue = value(f.research_queue)
  r.technologies = {}
  for name, t in pairs(f.technologies) do
    r.technologies[name] = {
      researched = t.researched, level = t.level, enabled = t.enabled,
      saved_progress = t.saved_progress > 0 and t.saved_progress or nil,
    }
  end
  r.enabled_recipes, r.recipe_productivity = {}, {}
  for name, recipe in pairs(f.recipes) do
    if recipe.enabled then r.enabled_recipes[#r.enabled_recipes + 1] = name end
    if recipe.productivity_bonus ~= 0 then r.recipe_productivity[name] = recipe.productivity_bonus end
  end
  table.sort(r.enabled_recipes)
  r.ammo_damage_modifiers = keyed(prototypes.ammo_category, function(n) return f.get_ammo_damage_modifier(n) end)
  r.gun_speed_modifiers = keyed(prototypes.ammo_category, function(n) return f.get_gun_speed_modifier(n) end)
  r.turret_attack_modifiers = keyed(prototypes.entity, function(n, p)
    if p.type:find("turret", 1, true) then return f.get_turret_attack_modifier(n) end
  end)
  r.qualities = {}
  for name in pairs(prototypes.quality) do
    if f.is_quality_unlocked(name) then r.qualities[#r.qualities + 1] = name end
  end
  r.space_locations = {}
  for name in pairs(prototypes.space_location) do
    if f.is_space_location_unlocked(name) then r.space_locations[#r.space_locations + 1] = name end
  end
  r.relations = {}
  for _, other in pairs(game.forces) do
    if other.name ~= f.name then
      r.relations[other.name] = { friend = f.get_friend(other), cease_fire = f.get_cease_fire(other) }
    end
  end
  r.surfaces = {}
  for _, s in pairs(game.surfaces) do
    local p = f.get_spawn_position(s)
    r.surfaces[tostring(s.index)] = {
      evolution = f.get_evolution_factor(s), spawn = value(p),
      evolution_by_time = f.get_evolution_factor_by_time(s),
      evolution_by_pollution = f.get_evolution_factor_by_pollution(s),
      evolution_by_killing_spawners = f.get_evolution_factor_by_killing_spawners(s),
      items = statistics(f.get_item_production_statistics(s)),
      fluids = statistics(f.get_fluid_production_statistics(s)),
    }
  end
  r.logistic_groups = {}
  for label, ty in pairs(defines.logistic_group_type) do
    for _, name in pairs(f.get_logistic_groups(ty)) do
      local g = f.get_logistic_group(name, ty)
      r.logistic_groups[#r.logistic_groups + 1] = {
        name = name, type = label, filters = g and value(g.filters),
      }
    end
  end
  return r
end

local function schedule_record(s)
  if not s then return nil end
  return {
    current = s.current, group = s.group, records = value(s.get_records()),
    interrupts = value(s.get_interrupts()), ticks_in_station = s.ticks_in_station,
    tick_of_last_activity = s.tick_of_last_activity,
    tick_of_last_schedule_change = s.tick_of_last_schedule_change,
  }
end

local train_state = conv.names_of(defines.train_state)
local platform_state = conv.names_of(defines.space_platform_state)

local function train_record(t)
  local r = {
    id = t.id, state = train_state[t.state], manual_mode = t.manual_mode, speed = t.speed,
    weight = t.weight, group = t.group ~= "" and t.group or nil,
    max_forward_speed = t.max_forward_speed, max_backward_speed = t.max_backward_speed,
    carriages = refs(t.carriages), front_end = conv.rail_end(t.front_end),
    back_end = conv.rail_end(t.back_end), station = ref(t.station), signal = ref(t.signal),
    path_end_stop = ref(t.path_end_stop), rails = refs(t.get_rails()), schedule = schedule_record(t.get_schedule()),
    locomotives = {
      front_movers = refs(t.locomotives.front_movers), back_movers = refs(t.locomotives.back_movers),
    },
  }
  -- Input for assemble.py, which turns it into carriage_track.
  r.stock = {}
  for i, c in pairs(t.carriages) do
    local p = c.position
    r.stock[i] = {
      ref(c), c.name, u256(p.x), u256(p.y), c.orientation, c.is_headed_to_trains_front,
    }
  end
  local front = t.front_stock
  r.surface = front and front.surface_index
  r.force = front and front.force.name
  local path = t.path
  if path then
    local rails = {}
    for i = 1, path.size do rails[i] = ref(path.rails[i]) end
    r.path = {
      current = path.current, is_front = path.is_front, rails = rails,
      total_distance = path.total_distance, travelled_distance = path.travelled_distance,
    }
  end
  return r
end

-- Where a platform is on its connection and where it is going.
local function travel(p)
  local schedule = p.get_schedule()
  local target = schedule and schedule.get_record { schedule_index = schedule.current }
  local r = {
    target_record = target and schedule.current, target = target and target.station,
  }
  -- The game's own acceleration formula with no thrust: what drag alone does.
  if p.weight > 0 then
    r.acceleration_without_thrust = helpers.evaluate_expression(
      prototypes.utility_constants.space_platform_acceleration_expression,
      { thrust = 0, weight = p.weight, speed = p.speed })
  end
  local c = p.space_connection
  if c then
    local length, at, last = c.length, p.distance, p.last_visited_space_location
    r.connection_length, r.from_start = length, at * length
    -- Not stated by the API: inferred from the end it last left.
    if last and last.name == c.from.name then
      r.direction, r.next_location, r.remaining = 1, c.to.name, (1 - at) * length
    elseif last and last.name == c.to.name then
      r.direction, r.next_location, r.remaining = -1, c.from.name, at * length
    end
  end
  return r
end

local function platform_record(p)
  local connection, location, last = p.space_connection, p.space_location, p.last_visited_space_location
  return {
    index = p.index, name = p.name, force = p.force.name, surface = p.surface and p.surface.index,
    hub = ref(p.hub), state = platform_state[p.state], paused = p.paused, speed = p.speed,
    weight = p.weight, distance = p.distance, connection = connection and connection.name,
    location = location and location.name, last_location = last and last.name,
    schedule = schedule_record(p.get_schedule()), damaged_tiles = value(p.damaged_tiles),
    ejected_items = value(p.ejected_items), travel = try("platform", "travel", travel, p),
    completed_trips = p.completed_trips,
    scheduled_for_deletion = p.scheduled_for_deletion,
    asteroid_chunks = p.surface and value(p.find_asteroid_chunks_filtered {}),
  }
end

local function logistic_record(n, surface)
  local cells = {}
  for _, c in pairs(n.cells) do cells[#cells + 1] = ref(c.owner) end
  local reserved, slot = {}, {}
  for _, point in pairs(n.provider_points) do
    for _, item in pairs(point.targeted_items_pickup) do
      local key = item.name .. "/" .. item.quality
      local row = slot[key]
      if not row then
        row = { name = item.name, quality = item.quality, count = 0 }
        slot[key] = row
        reserved[#reserved + 1] = row
      end
      row.count = row.count + item.count
    end
  end
  return {
    id = n.network_id, force = n.force.name, surface = surface, name = n.custom_name,
    cells = cells, robot_limit = n.robot_limit,
    all_logistic_robots = n.all_logistic_robots, all_construction_robots = n.all_construction_robots,
    available_logistic_robots = n.available_logistic_robots,
    available_construction_robots = n.available_construction_robots,
    contents = value(n.get_contents()), reserved = reserved,
  }
end

local function write_networks(dir, ctx, totals)
  local w = out.writer(dir .. "circuits.jsonl")
  for _, id in ipairs(sorted_keys(ctx.circuits)) do w:put(ctx.circuits[id]) end
  w:flush()
  totals.circuit_networks = w.lines

  for _, s in pairs(game.surfaces) do
    local n = s.global_electric_network
    if n then ctx.electric[n.id] = ctx.electric[n.id] or { net = n, surface = s.index } end
  end
  w = out.writer(dir .. "electric.jsonl")
  for _, id in ipairs(sorted_keys(ctx.electric)) do
    local item = ctx.electric[id]
    local parent, group = item.net.parent_network, id
    for _, sub in pairs(parent.sub_networks) do
      if sub.id < group then group = sub.id end
    end
    w:put {
      id = id, surface = item.surface, group = group,
      flow = parent.flow_last_tick, accumulators = item.net.get_accumulators_energy {},
    }
  end
  w:flush()
  totals.electric_networks = w.lines

  w = out.writer(dir .. "logistics.jsonl")
  local robots = 0
  for _, f in pairs(game.forces) do
    for surface_name, list in pairs(f.logistic_networks) do
      for _, n in pairs(list) do
        w:put(logistic_record(n, game.surfaces[surface_name].index))
        robots = robots + n.all_logistic_robots + n.all_construction_robots
      end
    end
  end
  w:flush()
  totals.logistic_networks = w.lines
  totals.robots_in_networks = robots
end

local function write_players(dir)
  local w = out.writer(dir .. "players.jsonl")
  for _, p in pairs(game.players) do
    -- No player names in the bundle.
    local pos = p.position
    w:put {
      index = p.index, force = p.force.name, surface = p.surface_index,
      x = u256(pos.x), y = u256(pos.y), connected = p.connected,
      inventories = entity.inventories("player", p),
    }
  end
  w:flush()
end

function export.problems()
  local list = {}
  for text, n in pairs(attrs.problems) do list[#list + 1] = { text, n } end
  table.sort(list, function(a, b) return a[1] < b[1] end)
  return list
end

-- The settings objects cannot be iterated, so their fields are named here.
local map_setting_fields = {
  pollution = {
    "enabled", "diffusion_ratio", "min_to_diffuse", "ageing", "expected_max_per_chunk",
    "min_pollution_to_damage_trees", "pollution_with_max_forest_damage",
    "pollution_per_tree_damage", "pollution_restored_per_tree_damage",
    "enemy_attack_pollution_consumption_modifier", "min_to_show_per_chunk",
  },
  enemy_evolution = { "enabled", "time_factor", "destroy_factor", "pollution_factor" },
  enemy_expansion = {
    "enabled", "max_expansion_distance", "min_expansion_distance", "settler_group_min_size",
    "settler_group_max_size", "min_expansion_cooldown", "max_expansion_cooldown",
    "friendly_base_influence_radius", "enemy_building_influence_radius",
    "building_coefficient", "other_base_coefficient", "neighbouring_chunk_coefficient",
    "neighbouring_base_chunk_coefficient", "max_colliding_tiles_coefficient",
    "build_base_unit_dispatch_cooldown",
  },
  unit_group = {
    "min_group_gathering_time", "max_group_gathering_time", "max_wait_time_for_late_members",
    "min_group_radius", "max_group_radius", "max_member_speedup_when_behind",
    "max_member_slowdown_when_ahead", "max_group_slowdown_factor",
    "max_group_member_fallback_factor", "member_disown_distance",
    "tick_tolerance_when_member_arrives", "max_gathering_unit_groups", "max_unit_group_size",
  },
  asteroids = { "spawning_rate", "max_ray_portals_expanded_per_tick" },
}

function export.world_settings(manifest)
  manifest.map_settings = {}
  for group, fields in pairs(map_setting_fields) do
    manifest.map_settings[group] =
      attrs.copy("map_settings." .. group, game.map_settings[group], fields, {})
  end
  manifest.difficulty_settings = attrs.copy("difficulty_settings", game.difficulty_settings,
    { "technology_price_multiplier", "spoil_time_modifier" }, {})
end

-- Which chunks each force has seen, by surface.
local function write_charted(dir)
  local w = out.writer(dir .. "charted.jsonl")
  for _, s in pairs(game.surfaces) do
    local chunks = generated_chunks(s)
    for _, f in pairs(game.forces) do
      local seen = {}
      for _, c in ipairs(chunks) do
        if f.is_chunk_charted(s, c) then seen[#seen + 1] = c end
      end
      if #seen > 0 then w:put { surface = s.index, force = f.name, chunks = seen } end
    end
  end
  w:flush()
end

-- That file alone, for a bundle that was written before there was one.
function export.charted(config)
  local dir = config.out .. "/"
  local generated = {}
  for _, s in pairs(game.surfaces) do generated[tostring(s.index)] = #generated_chunks(s) end
  write_charted(dir)
  out.document(dir .. "manifest.json", { mode = "charted", tick = game.tick, generated = generated })
  out.document(dir .. "done.json", { ok = true, tick = game.tick })
end

-- When it gets dark. No prototype says so, and in a save somebody may have
-- changed it, so a surface nobody has touched is asked. Comes last: what is
-- written is the save without it.
local function daylight()
  local fine, s = pcall(game.create_surface, "throughput-daylight", { width = 1, height = 1 })
  if not fine then return nil end
  return { dusk = s.dusk, evening = s.evening, morning = s.morning, dawn = s.dawn }
end

function export.run(config)
  local dir = config.out .. "/"
  local manifest = {
    format = export.FORMAT, mode = "export", game_version = helpers.game_version,
    mods = script.active_mods, tick = game.tick, surfaces = {}, totals = {},
  }
  export.world_settings(manifest)
  local ctx = entity.context()
  -- Numeric enum values that appear in nested data can be looked up here.
  local enums = {}
  for name, item in pairs(defines) do
    if name ~= "events" and name ~= "prototypes" then enums[name] = item end
  end
  out.document(dir .. "defines.json", enums)
  out.document(dir .. "footprints.json", footprints())
  out.document(dir .. "destructibles.json", destructibles())
  local covering = covering_tiles()
  local work = 0
  for _, surface in pairs(game.surfaces) do
    work = work + work_of(surface, generated_chunks(surface))
  end
  out.expect(dir .. "progress", work)

  for _, surface in pairs(game.surfaces) do
    local folder = surface.index .. "-" .. surface.name:gsub("[^%w_-]", "_")
    local base = dir .. "surfaces/" .. folder .. "/"
    local chunks = generated_chunks(surface)
    ctx.belts = { items = 0, stacks = 0, game_items = 0 }
    ctx.fluid_segments = {}
    ctx.rail_segments = { of = {}, list = {} }
    ctx.unit_groups = {}
    local written, tiles = {}, {}

    out.document(base .. "surface.json", surface_record(surface, chunks))
    write_tiles(surface, chunks, base .. "tiles.jsonl", covering, tiles)
    write_resources(surface, chunks, base .. "resources.jsonl", written)
    write_entities(surface, base .. "entities.jsonl", ctx, written)
    local w = out.writer(base .. "fluids.jsonl")
    for _, id in ipairs(sorted_keys(ctx.fluid_segments)) do w:put(ctx.fluid_segments[id]) end
    w:flush()
    local groups = out.writer(base .. "unit_groups.jsonl")
    for _, id in ipairs(sorted_keys(ctx.unit_groups)) do groups:put(ctx.unit_groups[id]) end
    groups:flush()
    local rails = ctx.rail_segments
    local r = out.writer(base .. "rail_segments.jsonl")
    for _, id in ipairs(sorted_keys(rails.list)) do
      local seg = rails.list[id]
      local over = {}
      for i, rail in pairs(seg.overlaps or {}) do over[i] = rails.of[rail] or rail end
      table.sort(over)
      seg.overlaps = over
      r:put(seg)
    end
    r:flush()

    local by_name, by_type, total = game_counts(surface, written)
    manifest.surfaces[#manifest.surfaces + 1] = {
      index = surface.index, name = surface.name, folder = folder,
      planet = surface.planet and surface.planet.name,
      platform = surface.platform and surface.platform.name,
      chunks = #chunks, entities = total, by_name = by_name, by_type = by_type,
      written = written, tiles = tiles, belts = ctx.belts, fluid_segments = w.lines, rail_segments = r.lines,
      unit_groups = groups.lines, pollution = surface.get_total_pollution(),
    }
    log("throughput-exporter: " .. surface.name .. " done, " .. total .. " entities")
  end

  local w = out.writer(dir .. "forces.jsonl")
  for _, f in pairs(game.forces) do w:put(force_record(f)) end
  w:flush()

  w = out.writer(dir .. "trains.jsonl")
  for _, t in pairs(game.train_manager.get_trains {}) do w:put(train_record(t)) end
  w:flush()
  manifest.totals.trains = w.lines

  w = out.writer(dir .. "platforms.jsonl")
  for _, f in pairs(game.forces) do
    for _, p in pairs(f.platforms) do w:put(platform_record(p)) end
  end
  w:flush()
  manifest.totals.platforms = w.lines

  write_networks(dir, ctx, manifest.totals)
  write_players(dir)
  write_charted(dir)

  manifest.daylight = daylight()
  manifest.problems = export.problems()
  out.document(dir .. "manifest.json", manifest)
  out.document(dir .. "done.json", { ok = true, tick = game.tick })
end

return export
