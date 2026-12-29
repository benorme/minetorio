-- What the robots of every network do: one record for each network and sample.
-- A robot counts as having delivered when what it carried at one sample is gone at the next, so samples
-- should lie closer together than a robot needs from one load to the next: 30 ticks do.
local robots = {}

-- By unit number of a robot in the air: item, and how many it carried when last looked at.
local carried = {}
local ORDERS = {}
for name, number in pairs(defines.robot_order_type) do ORDERS[number] = name end

local function look(list, seen)
  local row = { air = #list, loaded = 0, empty_battery = 0, orders = {} }
  for _, r in pairs(list) do
    local id = r.unit_number
    local stack = r.get_inventory(defines.inventory.robot_cargo)[1]
    local item, count = nil, 0
    if stack.valid_for_read then
      item, count = stack.name, stack.count
      row.loaded = row.loaded + 1
    end
    if r.energy <= 0 then row.empty_battery = row.empty_battery + 1 end
    local order = r.robot_order_queue[1]
    local what = order and ORDERS[order.type] or "none"
    row.orders[what] = (row.orders[what] or 0) + 1
    seen[id] = { item, count }
  end
  return row
end

-- What a robot of the last sample has put down since, whether it still flies or is home.
local function unload(before, seen)
  local trips, items, by = {}, {}, {}
  for id, was in pairs(before) do
    if was[1] then
      local now = seen[id]
      if not now or now[1] ~= was[1] or now[2] < was[2] then
        local net = was.net
        trips[net] = (trips[net] or 0) + 1
        local n = was[2] - (now and now[1] == was[1] and now[2] or 0)
        items[net] = (items[net] or 0) + n
        by[net] = by[net] or {}
        local of = by[net][was[1]] or {0, 0}
        by[net][was[1]] = {of[1] + 1, of[2] + n}
      end
    end
  end
  return trips, items, by
end

function robots.sample(put)
  local seen, rows = {}, {}
  for _, force in pairs(game.forces) do
    for surface, networks in pairs(force.logistic_networks) do
      for _, n in pairs(networks) do
        local row = { tick = game.tick, force = force.name, surface = surface, net = n.network_id, cells = #n.cells }
        for kind, list in pairs({ logistic = n.logistic_robots, construction = n.construction_robots }) do
          local here = {}
          row[kind] = look(list, here)
          for id, r in pairs(here) do
            r.net = n.network_id
            seen[id] = r
          end
        end
        row.logistic.all, row.logistic.available = n.all_logistic_robots, n.available_logistic_robots
        row.construction.all, row.construction.available = n.all_construction_robots, n.available_construction_robots
        row.charging, row.to_charge = 0, 0
        for _, c in pairs(n.cells) do
          row.charging = row.charging + c.charging_robot_count
          row.to_charge = row.to_charge + c.to_charge_robot_count
        end
        rows[#rows + 1] = row
      end
    end
  end
  local trips, items, by = unload(carried, seen)
  for _, row in ipairs(rows) do
    -- `by`: the same for each kind of item, trips and pieces.
    row.trips, row.items, row.by = trips[row.net] or 0, items[row.net] or 0, by[row.net]
    put(row)
  end
  carried = seen
  return #rows
end

return robots
