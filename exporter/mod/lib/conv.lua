-- Turns API values into plain JSON-ready data. Rules are in FORMAT.md
-- ("Value conversion").
local conv = {}

local floor = math.floor

local function u256(v) return floor(v * 256 + 0.5) end
conv.u256 = u256

-- Reverse lookup: numeric define -> name.
local function names_of(defs)
  local t = {}
  for name, value in pairs(defs) do t[value] = name end
  return t
end
conv.names_of = names_of

-- Entities are referred to by unit number, or by name and position when the
-- game gives them none (ore, trees).
function conv.ref(e)
  if not (e and e.valid) then return nil end
  local id = e.unit_number
  if id then return id end
  local p = e.position
  return { name = e.name, x = u256(p.x), y = u256(p.y) }
end
local ref = conv.ref

function conv.refs(list)
  if not list then return nil end
  local t = {}
  for _, e in pairs(list) do t[#t + 1] = ref(e) end
  if #t == 0 then return nil end
  return t
end

function conv.box(b)
  local lt, rb = b.left_top, b.right_bottom
  local t = { u256(lt.x), u256(lt.y), u256(rb.x), u256(rb.y) }
  if b.orientation and b.orientation ~= 0 then
    t[5] = floor(b.orientation * 65536 + 0.5) % 65536
  end
  return t
end

local value

function conv.grid(grid)
  local list = {}
  for _, q in pairs(grid.equipment) do
    local r = {
      name = q.name, quality = q.quality.name,
      slot_x = q.position.x, slot_y = q.position.y,
      energy = q.energy, shield = q.shield,
    }
    if q.burner then r.burner = conv.burner(q.burner) end
    list[#list + 1] = r
  end
  return { width = grid.width, height = grid.height, equipment = list }
end

-- Everything about a stack beyond name, quality and count; nil for the
-- ordinary case.
function conv.stack_extra(s)
  local x
  local function set(k, v) x = x or {}; x[k] = v end
  if s.health < 1 then set("health", s.health) end
  if s.is_ammo then set("ammo", s.ammo) end
  if s.is_tool or s.is_repair_tool then set("durability", s.durability) end
  local spoil = s.spoil_tick
  if spoil and spoil > 0 then
    set("spoil_tick", spoil)
    set("spoil_percent", s.spoil_percent)
  end
  if s.grid then set("grid", conv.grid(s.grid)) end
  if s.is_item_with_tags and next(s.tags) then set("tags", s.tags) end
  if s.is_item_with_label and s.label then set("label", s.label) end
  if s.is_item_with_entity_data and s.entity_color then set("entity_color", s.entity_color) end
  return x
end

-- {lead, name, quality, count [, extra]}; `lead` is a slot index or position.
function conv.stack_row(lead, s)
  local row = { lead, s.name, s.quality.name, s.count }
  row[5] = conv.stack_extra(s)
  return row
end

function conv.stack(s)
  if not (s and s.valid_for_read) then return nil end
  return { name = s.name, quality = s.quality.name, count = s.count, extra = conv.stack_extra(s) }
end

function conv.section(s)
  return {
    index = s.index, type = s.type, group = s.group ~= "" and s.group or nil,
    active = s.active, multiplier = s.multiplier, filters = value(s.filters),
  }
end

function conv.burner(b)
  local burning = b.currently_burning
  return {
    fuel = burning and value(burning) or nil,
    remaining = b.remaining_burning_fuel, heat = b.heat,
  }
end

function conv.rail_end(r)
  local loc = r.location
  return {
    rail = ref(r.rail), rail_direction = r.direction,
    x = u256(loc.position.x), y = u256(loc.position.y), dir = loc.direction,
    layer = loc.rail_layer,
  }
end

local by_class = {
  LuaEntity = ref,
  LuaItemStack = conv.stack,
  LuaLogisticSection = conv.section,
  LuaSurface = function(o) return o.index end,
  LuaPlayer = function(o) return o.index end,
  LuaTrain = function(o) return o.id end,
  LuaSpacePlatform = function(o) return o.index end,
  LuaLogisticNetwork = function(o) return o.network_id end,
  LuaElectricSubNetwork = function(o) return o.id end,
  LuaCommandable = function(o) return o.unique_id end,
  LuaCargoHatch = function(o)
    return { owner = ref(o.owner), busy = o.busy, reserved = o.reserved }
  end,
  LuaRailEnd = function(o) return conv.rail_end(o) end,
}

-- Prototypes, forces, technologies, recipes: their name.
local function by_name(o) return o.name end

local function is_vector(t)
  if type(t.x) ~= "number" or type(t.y) ~= "number" then return false end
  for k in pairs(t) do
    if k ~= "x" and k ~= "y" and k ~= "z" then return false end
  end
  return true
end

function value(v)
  local ty = type(v)
  if ty == "userdata" then
    local class = v.object_name
    if class == "LuaCustomTable" then
      local t = {}
      for k, item in pairs(v) do t[k] = value(item) end
      return t
    end
    if not v.valid then return nil end
    return (by_class[class] or by_name)(v)
  elseif ty == "table" then
    if v.left_top and v.right_bottom then return conv.box(v) end
    if is_vector(v) then
      return { x = u256(v.x), y = u256(v.y), z = v.z and u256(v.z) or nil }
    end
    local t = {}
    for k, item in pairs(v) do t[k] = value(item) end
    return t
  end
  return v
end
conv.value = value

return conv
