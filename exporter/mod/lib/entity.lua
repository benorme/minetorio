-- One entity -> one record. See FORMAT.md, "Entity record".
local conv = require("lib.conv")
local attrs = require("lib.attrs")

local entity = {}

local u256, ref, refs, value = conv.u256, conv.ref, conv.refs, conv.value
local try = attrs.try
local floor = math.floor

-- Scenery: common fields only. There can be a million of these.
local plain = { tree = true, ["simple-entity"] = true, fish = true, cliff = true, corpse = true }

local belts = {
  ["transport-belt"] = true, ["underground-belt"] = true, splitter = true,
  ["lane-splitter"] = true, loader = true, ["loader-1x1"] = true, ["linked-belt"] = true,
}

local rolling = {
  locomotive = true, ["cargo-wagon"] = true, ["fluid-wagon"] = true,
  ["artillery-wagon"] = true, ["infinity-cargo-wagon"] = true,
}

local function line_links(lines)
  local t = {}
  for _, l in pairs(lines) do t[#t + 1] = { l.owner.unit_number, l.index } end
  if #t == 0 then return nil end
  return t
end

local function belt_lines(e, tally)
  local list = {}
  for i = 1, e.get_max_transport_line_index() do
    local line = e.get_transport_line(i)
    local rec = {
      len = u256(line.line_length),
      seg_len = u256(line.total_segment_length),
      input_lines = line_links(line.input_lines),
      output_lines = line_links(line.output_lines),
    }
    if #line > 0 then
      local items = {}
      for _, it in pairs(line.get_detailed_contents()) do
        local row = conv.stack_row(u256(it.position), it.stack)
        items[#items + 1] = row
        tally.items = tally.items + row[4]
        tally.stacks = tally.stacks + 1
      end
      table.sort(items, function(a, b) return a[1] < b[1] end)
      rec.items = items
      tally.game_items = tally.game_items + line.get_item_count()
    end
    list[i] = rec
  end
  return list
end

local function inventory(owner, index)
  local inv = owner.get_inventory(index)
  if not inv then return nil end
  local size = #inv
  local rec = { index = index, name = inv.name or owner.get_inventory_name(index), size = size }
  if not inv.is_empty() then
    local slots = {}
    for i = 1, size do
      local s = inv[i]
      if s.valid_for_read then slots[#slots + 1] = conv.stack_row(i, s) end
    end
    rec.slots = slots
  end
  if inv.supports_bar() then
    local bar = inv.get_bar()
    if bar <= size then rec.bar = bar end
  end
  if inv.supports_filters() and inv.is_filtered() then
    local filters = {}
    for i = 1, size do
      local f = inv.get_filter(i)
      if f then filters[#filters + 1] = { i, value(f) } end
    end
    rec.filters = filters
  end
  return rec
end

-- Works for entities and players alike.
function entity.inventories(kind, owner)
  local max = try(kind, "get_max_inventory_index", owner.get_max_inventory_index)
  if not max then return nil end
  local list = {}
  for i = 1, max do
    local rec = try(kind, "inventory " .. i, inventory, owner, i)
    if rec then list[#list + 1] = rec end
  end
  if #list == 0 then return nil end
  return list
end

-- Where a fluid box opens to the outside, connected or not.
local function ports(list)
  if not list or #list == 0 then return nil end
  local t = {}
  for i, c in pairs(list) do
    local p, q = c.position, c.target_position
    t[i] = {
      kind = c.connection_type, flow = c.flow_direction,
      x = u256(p.x), y = u256(p.y), to_x = u256(q.x), to_y = u256(q.y),
      target = ref(c.target), target_index = c.target_fluidbox_index,
      target_port = c.target_pipe_connection_index,
    }
  end
  return t
end

local function fluids(e, ctx)
  local n = e.fluids_count
  if n == 0 then return nil end
  local list = {}
  for i = 1, n do
    local rec = { index = i, capacity = e.get_fluid_capacity(i) }
    local f = e.get_fluid(i)
    if f then rec.name, rec.amount, rec.temperature = f.name, f.amount, f.temperature end
    local filter = e.get_fluid_filter(i)
    if filter then rec.filter = filter.name end
    if e.has_fluid_segment(i) then
      local id = e.get_fluid_segment_id(i)
      rec.segment = id
      if not ctx.fluid_segments[id] then
        local s = e.get_fluid_segment_fluid(i)
        local sf = e.get_fluid_segment_filter(i)
        ctx.fluid_segments[id] = {
          id = id, capacity = e.get_fluid_segment_capacity(i),
          name = s and s.name, amount = s and s.amount, temperature = s and s.temperature,
          filter = sf and sf.name,
        }
      end
    end
    local near = e.get_fluid_box_neighbours(i)
    if near and #near > 0 then
      local c = {}
      for k, link in pairs(near) do c[k] = { ref(link.entity), link.index } end
      rec.connections = c
    end
    rec.ports = ports(e.get_fluid_box_pipe_connections(i))
    list[i] = rec
  end
  return list
end

local wire_origin = conv.names_of(defines.wire_origin)

-- Several connector ids share a number; which name applies depends on the
-- entity carrying it.
local id = defines.wire_connector_id
local common = {
  [id.circuit_red] = "circuit_red", [id.circuit_green] = "circuit_green",
  [id.pole_copper] = "pole_copper",
}
local combinator = {
  [id.combinator_input_red] = "combinator_input_red",
  [id.combinator_input_green] = "combinator_input_green",
  [id.combinator_output_red] = "combinator_output_red",
  [id.combinator_output_green] = "combinator_output_green",
}
local connector_names = {
  ["arithmetic-combinator"] = combinator, ["decider-combinator"] = combinator,
  ["selector-combinator"] = combinator,
  ["power-switch"] = {
    [id.power_switch_left_copper] = "power_switch_left_copper",
    [id.power_switch_right_copper] = "power_switch_right_copper",
  },
}
local function connector_name(owner, connector)
  local ty = owner.type
  if ty == "entity-ghost" then ty = owner.ghost_type end
  local special = connector_names[ty]
  return special and special[connector] or common[connector] or connector
end
local wire_type = conv.names_of(defines.wire_type)

local function wires(e, ctx)
  local list = {}
  for id, c in pairs(e.get_wire_connectors(false)) do
    local links = {}
    for _, link in pairs(c.connections) do
      local row = { ref(link.target.owner), connector_name(link.target.owner, link.target.wire_connector_id) }
      if link.origin ~= defines.wire_origin.player then row[3] = wire_origin[link.origin] end
      links[#links + 1] = row
    end
    local net = c.network_id
    if #links > 0 or net ~= 0 then
      local name = connector_name(e, id)
      list[#list + 1] = {
        connector = name, network = net ~= 0 and net or nil,
        connections = #links > 0 and links or nil,
      }
      if net ~= 0 and c.wire_type ~= defines.wire_type.copper then
        local cn = ctx.circuits[net]
        if not cn then
          local live = e.get_circuit_network(id)
          cn = {
            id = net, surface = e.surface_index, wire = wire_type[c.wire_type],
            signals = live and value(live.signals) or nil, members = {},
          }
          ctx.circuits[net] = cn
        end
        cn.members[#cn.members + 1] = { ref(e), name }
      end
    end
  end
  if #list == 0 then return nil end
  return list
end

local function electric(e, ctx)
  local nets = e.electric_networks
  if not nets then return nil end
  local ids = {}
  for _, n in pairs(nets) do
    ids[#ids + 1] = n.id
    ctx.electric[n.id] = ctx.electric[n.id] or { net = n, surface = e.surface_index }
  end
  if #ids == 0 then return nil end
  return ids
end

local logistic_mode = conv.names_of(defines.logistic_mode)

local function sections(list)
  local t = {}
  for _, s in pairs(list) do t[#t + 1] = conv.section(s) end
  if #t == 0 then return nil end
  return t
end

local function logistic_points(e)
  local points = e.get_logistic_point()
  if not points then return nil end
  if points.object_name then points = { points } end
  local t = {}
  for _, p in pairs(points) do
    local filters = p.filters
    local network = p.logistic_network
    t[#t + 1] = {
      member = p.logistic_member_index,
      mode = logistic_mode[p.mode],
      enabled = p.enabled, exact = p.exact or nil,
      trash_not_requested = p.trash_not_requested or nil,
      network = network and network.valid and network.network_id or nil,
      sections = sections(p.sections),
      filters = filters and #filters > 0 and value(filters) or nil,
      deliver = next(p.targeted_items_deliver) and value(p.targeted_items_deliver) or nil,
      pickup = next(p.targeted_items_pickup) and value(p.targeted_items_pickup) or nil,
    }
  end
  if #t == 0 then return nil end
  return t
end

local function plain_sections(e)
  local s = e.get_logistic_sections()
  return s and sections(s.sections)
end

local function cell(e)
  local c = e.logistic_cell
  if not c then return nil end
  return {
    logistic_radius = c.logistic_radius, construction_radius = c.construction_radius,
    connection_distance = c.logistics_connection_distance, mobile = c.mobile or nil,
    transmitting = c.transmitting or nil,
    logistic_robots = c.stationed_logistic_robot_count,
    construction_robots = c.stationed_construction_robot_count,
    charging = refs(c.charging_robots), to_charge = refs(c.to_charge_robots),
  }
end

local function filters(e)
  local n = e.filter_slot_count
  if n == 0 then return nil end
  local t = {}
  for i = 1, n do
    local f = e.get_filter(i)
    if f then t[#t + 1] = { i, value(f) } end
  end
  if #t == 0 then return nil end
  return t
end

local function behavior(e)
  local b = e.get_control_behavior()
  if not b then return nil end
  return attrs.copy(b.object_name, b, attrs.behavior, {})
end

local function recipe(e)
  local r, q = e.get_recipe()
  if not r then return nil end
  return { name = r.name, quality = q and q.name or "normal" }
end

local function lab_packs(e)
  local t = {}
  for _, name in pairs(e.prototype.lab_inputs) do
    local d = e.get_stored_durability(name)
    if d and d.durability > 0 then
      t[#t + 1] = { name, d.durability, value(d.quality) or "normal" }
    end
  end
  if #t == 0 then return nil end
  return t
end

local rail_dir = defines.rail_direction
local rail_turn = defines.rail_connection_direction
local rail_ends = { { "front", rail_dir.front }, { "back", rail_dir.back } }
local rail_turns = { { "straight", rail_turn.straight }, { "left", rail_turn.left }, { "right", rail_turn.right } }
local rail_dir_name = conv.names_of(rail_dir)

local function rail_links(e)
  local t = {}
  for _, d in ipairs(rail_ends) do
    for _, c in ipairs(rail_turns) do
      local other, back = e.get_connected_rail { rail_direction = d[2], rail_connection_direction = c[2] }
      if other then t[#t + 1] = { d[1], c[1], ref(other), rail_dir_name[back] } end
    end
  end
  if #t == 0 then return nil end
  return t
end

-- Ends in the order front, back.
local function rail_end_rows(e)
  local t = {}
  for i, d in ipairs(rail_ends) do
    local at = e.get_rail_end(d[2]).location
    t[i] = { u256(at.position.x), u256(at.position.y), at.direction, at.rail_layer }
  end
  return t
end

-- A segment's rails all name it by its lowest unit number. ctx.rail_segments
-- is absent in trace mode, where this would be far too much work per tick.
local function rail_segment(e, ctx)
  local done = ctx.rail_segments
  if not done then return nil end
  local id = done.of[e.unit_number]
  if id then return id end
  local rails = refs(e.get_rail_segment_rails(rail_dir.front)) or { e.unit_number }
  id = rails[1]
  for _, r in pairs(rails) do if r < id then id = r end end
  for _, r in pairs(rails) do done.of[r] = id end
  local seg = {
    id = id, length = math.ceil(e.get_rail_segment_length() * 256 - 1e-6), rails = rails,
    overlaps = refs(e.get_rail_segment_overlaps()), ends = {},
  }
  for i, d in ipairs(rail_ends) do
    local last, facing = e.get_rail_segment_end(d[2])
    seg.ends[i] = {
      rail = ref(last), rail_end = rail_dir_name[facing],
      in_signal = ref(e.get_rail_segment_signal(d[2], true)),
      out_signal = ref(e.get_rail_segment_signal(d[2], false)),
      stop = ref(e.get_rail_segment_stop(d[2])),
    }
  end
  done.list[id] = seg
  return id
end

-- Which signal position of which rail end the signal stands on.
local signal_slots = {
  { "in", "in_signal_location" }, { "out", "out_signal_location" },
  { "alternative_in", "alternative_in_signal_location" },
  { "alternative_out", "alternative_out_signal_location" },
}

local function signal_guards(e)
  local t = {}
  local p, dir, layer = e.position, e.direction, e.rail_layer
  for _, rail in pairs(e.get_connected_rails()) do
    for _, d in ipairs(rail_ends) do
      local rail_end = rail.get_rail_end(d[2])
      for _, slot in ipairs(signal_slots) do
        local at = rail_end[slot[2]]
        if at and at.position.x == p.x and at.position.y == p.y
          and at.direction == dir and at.rail_layer == layer then
          t[#t + 1] = { ref(rail), d[1], slot[1] }
        end
      end
    end
  end
  if #t == 0 then return nil end
  return t
end

-- The stop's own position projected onto its piece, measured from the front end.
local function stop_on(e)
  local rail = e.connected_rail
  if not rail then return nil end
  local a = rail.get_rail_end(rail_dir.front).location.position
  local b = rail.get_rail_end(rail_dir.back).location.position
  local p, dx, dy = e.position, b.x - a.x, b.y - a.y
  local along = ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy)
  return {
    rail = ref(rail), towards = rail_dir_name[e.connected_rail_direction],
    offset = u256(along * rail.rail_length),
  }
end

-- Ore whose centre is inside the drill's area and that it is able to mine.
local function drill_resources(e)
  local a = e.mining_area
  local lt, rb = a.left_top, a.right_bottom
  local able = e.prototype.resource_categories
  local t = {}
  for _, ore in pairs(e.surface.find_entities_filtered { type = "resource", area = a }) do
    local p = ore.position
    if p.x > lt.x and p.x < rb.x and p.y > lt.y and p.y < rb.y
      and able[ore.prototype.resource_category] then
      local list = t[ore.name]
      if not list then list = {}; t[ore.name] = list end
      list[#list + 1] = { u256(p.x), u256(p.y) }
    end
  end
  return t
end

local function mining_time(e)
  local target = e.mining_target
  return target and target.prototype.mineable_properties.mining_time
end

local moving_state = conv.names_of(defines.moving_state)
local group_state = conv.names_of(defines.group_state)
local command_type = conv.names_of(defines.command)
local distraction = conv.names_of(defines.distraction)

local function command(c)
  if not c then return nil end
  local r = value(c)
  r.type = command_type[c.type] or c.type
  if c.distraction then r.distraction = distraction[c.distraction] end
  if c.commands then
    r.commands = {}
    for i, sub in pairs(c.commands) do r.commands[i] = command(sub) end
  end
  return r
end

local function unit_group(g, ctx)
  local id = g.unique_id
  local seen = ctx.unit_groups
  if seen and not seen[id] then
    local p, parent = g.position, g.parent_group
    seen[id] = {
      id = id, force = g.force.name, state = group_state[g.state],
      moving_state = moving_state[g.moving_state], x = u256(p.x), y = u256(p.y),
      script_driven = g.is_script_driven or nil, command = command(g.command),
      distraction_command = command(g.distraction_command), members = refs(g.members),
    }
    if parent then seen[id].group = unit_group(parent, ctx) end
  end
  return id
end

local function creature(e, ctx)
  local c = e.commandable
  if not c then return nil end
  local group = c.parent_group
  return {
    nest = ref(c.spawner), group = group and unit_group(group, ctx),
    moving_state = moving_state[c.moving_state], command = command(c.command),
    distraction_command = command(c.distraction_command),
  }
end

local function movement(e)
  local v = e.get_movement()
  return { v.x or v[1], v.y or v[2] }
end

local function silo(e)
  return {
    parts_required = e.prototype.rocket_parts_required,
    launch_ready = e.rocket_silo_status == defines.rocket_silo_status.rocket_ready,
    pod = ref(e.cargo_pod),
  }
end

local function coupled(e)
  local t = {}
  for _, d in ipairs(rail_ends) do
    local other = e.get_connected_rolling_stock(d[2])
    if other then t[d[1]] = ref(other) end
  end
  return next(t) and t or nil
end

local function upgrade(e)
  if not e.to_be_upgraded() then return nil end
  local p, q = e.get_upgrade_target()
  return p and { name = p.name, quality = q and q.name }
end

local function belt_near(e)
  local n = e.belt_neighbours
  return { inputs = refs(n.inputs), outputs = refs(n.outputs) }
end

-- Methods called without extra arguments whose list-of-entities result is
-- written as refs.
local ref_methods = {
  { "beacon_receivers", "get_beacon_effect_receivers" },
  { "cargo_bays", "get_cargo_bays" },
  { "signal_rails", "get_connected_rails" },
  { "inbound_signals", "get_inbound_signals" },
  { "outbound_signals", "get_outbound_signals" },
  { "child_signals", "get_child_signals" },
}

local flag_methods = { "is_crafting", "is_opened", "is_opening", "is_closing", "to_be_deconstructed" }

local function call(e, name) return e[name]() end

-- ctx: { fluid_segments, circuits, electric, belts = {items, stacks, game_items} }
function entity.record(e, ctx)
  local ty = e.type
  local p = e.position
  local r = { id = e.unit_number, name = e.name, type = ty, x = u256(p.x), y = u256(p.y) }
  local force = e.force.name
  if force ~= "neutral" then r.force = force end
  if e.direction ~= 0 then r.dir = e.direction end
  local quality = e.quality.name
  if quality ~= "normal" then r.quality = quality end
  local health, full = e.health, nil
  if health then
    full = e.max_health
    if health < full then r.health = health end
  end

  if plain[ty] then
    if ty == "cliff" then r.cliff_orientation = e.cliff_orientation end
    if ty == "tree" then r.tree_stage, r.tree_grey = e.tree_stage_index, e.tree_gray_stage_index end
    if e.to_be_deconstructed() then r.to_be_deconstructed = true end
    return r
  end

  local orientation = floor(e.orientation * 65536 + 0.5) % 65536
  if orientation ~= e.direction * 4096 then r.orientation = orientation end
  if try(ty, "mirroring", function() return e.mirroring end) then r.mirrored = true end
  r.box = conv.box(e.bounding_box)
  r.tiles = { e.tile_width, e.tile_height }

  attrs.copy(ty, e, attrs.entity, r)
  attrs.copy_false(ty, e, attrs.entity_default_true, r)

  if belts[ty] then
    r.lines = belt_lines(e, ctx.belts)
    r.belt_neighbours = belt_near(e)
  end

  r.recipe = try(ty, "get_recipe", recipe, e)
  r.inventories = entity.inventories(ty, e)
  r.fluids = try(ty, "fluids", fluids, e, ctx)
  r.wires = try(ty, "wires", wires, e, ctx)
  r.electric_networks = try(ty, "electric", electric, e, ctx)
  r.filters = try(ty, "filters", filters, e)
  r.control_behavior = try(ty, "behavior", behavior, e)
  r.logistic_points = try(ty, "logistic_points", logistic_points, e)
  if not r.logistic_points then
    r.logistic_sections = try(ty, "logistic_sections", plain_sections, e)
  end
  r.logistic_cell = try(ty, "cell", cell, e)
  r.upgrade_to = try(ty, "upgrade", upgrade, e)
  r.burner = try(ty, "burner", function() return e.burner and conv.burner(e.burner) end)
  r.grid = try(ty, "grid", function() return e.grid and conv.grid(e.grid) end)
  for i = 1, #flag_methods do
    local name = flag_methods[i]
    if try(ty, name, call, e, name) then r[name] = true end
  end
  for i = 1, #ref_methods do
    local m = ref_methods[i]
    r[m[1]] = refs(try(ty, m[2], call, e, m[2]))
  end
  if ty == "lab" then r.lab_packs = try(ty, "lab_packs", lab_packs, e) end
  if r.rail_length then
    r.length = math.ceil(r.rail_length * 256 - 1e-6)
    r.rail_ends = try(ty, "rail_ends", rail_end_rows, e)
    r.rail_links = try(ty, "rail_links", rail_links, e)
    r.rail_segment = try(ty, "rail_segment", rail_segment, e, ctx)
  end
  if ty == "rail-signal" or ty == "rail-chain-signal" then
    r.signal_guards = try(ty, "signal_guards", signal_guards, e)
  end
  if ty == "train-stop" then r.stop_on = try(ty, "stop_on", stop_on, e) end
  if ty == "mining-drill" then
    r.mining_time = try(ty, "mining_time", mining_time, e)
    if ctx.rail_segments then r.resources = try(ty, "resources", drill_resources, e) end
  end
  if ty == "unit" or ty == "spider-unit" then
    r.creature = try(ty, "creature", creature, e, ctx)
  elseif ty == "asteroid" or ty == "combat-robot" then
    r.movement = try(ty, "movement", movement, e)
  elseif ty == "rocket-silo" then
    r.silo = try(ty, "silo", silo, e)
  end
  if rolling[ty] then r.coupled = try(ty, "coupled", coupled, e) end
  return r
end

function entity.context()
  return {
    fluid_segments = {}, circuits = {}, electric = {},
    belts = { items = 0, stacks = 0, game_items = 0 },
  }
end

return entity
