-- Bulk attribute reader. Not every attribute exists on every entity type, so
-- each read is protected, and an attribute a type does not have is dropped for
-- that type after the first refusal.
local conv = require("lib.conv")
local names_of = conv.names_of

local attrs = { problems = {} }

local cb = defines.control_behavior

-- Attributes whose number is an enum: written by name.
local enums = {
  status = names_of(defines.entity_status),
  signal_state = names_of(defines.signal_state),
  chain_signal_state = names_of(defines.chain_signal_state),
  rail_layer = names_of(defines.rail_layer),
  rocket_silo_status = names_of(defines.rocket_silo_status),
  electric_interface_mode = names_of(defines.electric_interface_mode),
  circuit_hand_read_mode = names_of(cb.inserter.hand_read_mode),
  color_mode = names_of(cb.lamp.color_mode),
  resource_read_mode = names_of(cb.mining_drill.resource_read_mode),
  mode = names_of(cb.radar.mode),
  read_items_mode = names_of(cb.roboport.read_items_mode),
  read_mode = names_of(cb.rocket_silo.read_mode),
  circuit_exclusive_mode_of_operation = names_of(cb.single_fluid_box.exclusive_mode),
  read_contents_mode = names_of(cb.transport_belt.content_read_mode),
  type = names_of(cb.type),
}

attrs.entity = {
  -- any entity
  "status", "frozen", "disabled_by_control_behavior", "disabled_by_recipe",
  "disabled_by_script", "backer_name", "entity_label", "color", "tags", "link_id",
  "storage_filter", "request_from_buffers", "temperature", "energy",
  "electric_buffer_size", "speed", "item_requests", "insert_plan", "removal_plan",
  "logistic_network", "beacons_count", "effects", "speed_bonus",
  "productivity_bonus", "consumption_bonus", "pollution_bonus", "time_to_live",
  -- crafting and research
  "crafting_speed", "crafting_progress", "bonus_progress", "products_finished",
  "result_quality", "previous_recipe", "recipe_locked",
  "rocket_parts", "rocket_silo_status", "rocket", "send_to_orbit_automatically",
  "use_transitional_requests", "transitional_request_target",
  -- mining
  "mining_target", "mining_progress", "bonus_mining_progress", "mining_area",
  "mining_drill_filter_mode",
  -- inserters
  "pickup_position", "drop_position", "pickup_target", "drop_target",
  "held_stack", "held_stack_position", "use_filters", "inserter_filter_mode",
  "inserter_stack_size_override", "inserter_target_pickup_count",
  "inserter_spoil_priority", "pickup_from_left_lane", "pickup_from_right_lane",
  -- belts
  "belt_shape", "belt_to_ground_type", "underground_belt_neighbour",
  "linked_belt_type", "linked_belt_neighbour", "splitter_filter",
  "splitter_input_priority", "splitter_output_priority", "loader_type",
  "loader_container", "loader_filter_mode", "loader_belt_stack_size_override",
  -- fluids, heat, power
  "pumped_last_tick", "valve_threshold_override", "pump_input_rail_targets",
  "pump_output_rail_targets", "heat_neighbours", "neighbour_bonus",
  "neighbour_connectable_connections", "energy_generated_last_tick",
  "power_production", "power_usage", "input_flow_limit", "output_flow_limit",
  "electric_interface_mode", "power_switch_state", "always_on",
  -- rail
  "rail_length", "rail_layer", "signal_state", "chain_signal_state",
  "connected_rail", "connected_rail_direction", "trains_limit", "trains_count",
  "train_stop_priority", "train_reservations_count", "train",
  "is_headed_to_trains_front", "copy_color_from_train_stop",
  "enable_logistics_while_moving", "allow_dispatching_robots",
  -- robots, vehicles, units
  "robot_order_queue", "torso_orientation", "autopilot_destinations",
  "follow_target", "follow_offset", "driver_is_gunner", "selected_gun_index",
  "vehicle_automatic_targeting_parameters", "crafting_queue",
  "crafting_queue_progress",
  -- combat
  "kills", "damage_dealt", "shooting_target", "priority_targets",
  "ignore_unprioritised_targets", "relative_turret_orientation",
  "artillery_auto_targeting", "armed", "timeout", "absorbed_pollution",
  "spawn_shift", "spawning_cooldown", "units", "combat_robot_owner",
  "wall_neighbours", "radar_scan_progress",
  -- Space Age
  "crane_destination_3d", "crane_end_position_3d", "owned_plants", "tick_grown",
  "cargo_bay_connection_owner", "cargo_hatches", "attached_cargo_pod",
  "cargo_pod_destination", "cargo_pod_origin", "cargo_pod_state",
  "procession_tick", "request_missing_construction_materials",
  "providing_to_other_platforms",
  -- displays, speakers, ghosts, misc
  "display_panel_text", "display_panel_icon", "display_panel_always_show",
  "display_panel_show_in_chart", "parameters", "alert_parameters",
  "combinator_description", "ghost_name", "ghost_type", "ghost_unit_number",
  "proxy_target", "proxy_target_entity", "proxy_target_inventory", "item_request_proxy",
  "stack", "cliff_orientation", "infinity_container_filters",
  "remove_unfiltered_items", "character_corpse_player_index",
  "character_corpse_tick_of_death",
}

-- True for ordinary entities: written only when false.
attrs.entity_default_true = { "destructible", "minable_flag", "operable" }

attrs.behavior = {
  "type", "input_networks", "output_networks",
  "circuit_condition", "circuit_enable_disable", "circuit_condition_enabled",
  "connect_to_logistic_network", "logistic_condition", "disabled",
  "parameters", "signals_last_tick", "enabled", "sections",
  "circuit_hand_read_mode", "circuit_read_hand_contents", "circuit_set_filters",
  "circuit_set_stack_size", "circuit_stack_control_signal",
  "circuit_read_contents", "circuit_read_ingredients",
  "circuit_read_recipe_finished", "circuit_read_working",
  "circuit_recipe_finished_signal", "circuit_set_recipe",
  "circuit_working_signal", "include_in_crafting", "read_fuel", "read_ammo",
  "read_contents", "read_content", "read_contents_mode", "read_empty_slots",
  "empty_slots_signal", "set_requests", "set_filter", "include_hands",
  "read_charge", "output_signal", "enable_harvesting_condition",
  "enable_planting_condition", "harvesting_condition", "planting_condition",
  "read_temperature", "temperature_signal", "circuit_read_resources",
  "resource_read_mode", "resource_read_targets", "circuit_read_transfers",
  "color_mode", "use_colors", "color", "red_signal", "green_signal",
  "blue_signal", "orange_signal", "rgb_signal", "close_signal", "read_signal",
  "read_items_mode", "read_logistics", "read_robot_stats",
  "available_construction_output_signal", "available_logistic_output_signal",
  "roboport_count_output_signal", "total_construction_output_signal",
  "total_logistic_output_signal", "read_launched", "launched_signal",
  "read_mode", "mode", "universe_channel", "circuit_exclusive_mode_of_operation",
  "read_research_cost", "read_technology_level", "research_conditions",
  "set_research", "technology_level_signal", "records", "circuit_parameters",
  "damage_taken_signal", "read_damage_taken", "read_moving_from",
  "read_moving_to", "read_speed", "request_from", "send_to_platform",
  "speed_signal", "input_left_condition", "input_right_condition",
  "output_left_condition", "output_right_condition", "set_input_side",
  "set_output_side", "priority_signal", "read_from_train",
  "read_stopped_train", "read_trains_count", "send_to_train", "set_priority",
  "set_trains_limit", "stopped_train_signal", "trains_count_signal",
  "trains_limit_signal", "ignore_unlisted_targets_condition",
  "set_ignore_unlisted_targets", "set_priority_list", "open_gate", "read_sensor",
}

attrs.force = {
  "index", "research_enabled", "research_progress",
  "inserter_stack_size_bonus", "bulk_inserter_capacity_bonus",
  "belt_stack_size_bonus", "mining_drill_productivity_bonus",
  "laboratory_speed_modifier", "laboratory_productivity_bonus",
  "worker_robots_speed_modifier", "worker_robots_battery_modifier",
  "worker_robots_storage_bonus", "beacon_distribution_modifier",
  "train_braking_force_bonus", "artillery_range_modifier", "mining_with_fluid",
  "cargo_landing_pad_limit", "max_cargo_bay_unloading_distance",
  "circuit_network_enabled", "cliff_deconstruction_enabled",
  "unlock_logistic_network", "unlock_travel_to_space_platforms",
  "vehicle_logistics", "rail_planner_allow_elevated_rails",
  "rail_support_on_deep_oil_ocean", "manual_crafting_speed_modifier",
  "manual_mining_speed_modifier", "character_build_distance_bonus",
  "character_health_bonus", "character_inventory_slots_bonus",
  "character_item_drop_distance_bonus", "character_item_pickup_distance_bonus",
  "character_loot_pickup_distance_bonus", "character_reach_distance_bonus",
  "character_resource_reach_distance_bonus", "character_running_speed_modifier",
  "character_trash_slot_count", "character_logistic_requests",
  "maximum_following_robot_count", "following_robots_lifetime_modifier",
  "deconstruction_time_to_live", "create_ghost_on_entity_death",
  "friendly_fire", "rockets_launched", "items_launched",
  "max_successful_attempts_per_tick_per_construction_queue",
  "max_failed_attempts_per_tick_per_construction_queue",
}

attrs.surface = {
  "index", "name", "always_day", "daytime", "daytime_parameters", "darkness",
  "freeze_daytime", "ticks_per_day", "solar_power_multiplier", "min_brightness",
  "wind_speed", "wind_orientation", "wind_orientation_change", "peaceful_mode",
  "no_enemies_mode", "pollutant_type", "has_global_electric_network",
  "global_electric_network", "global_effect", "ignore_surface_conditions",
  "generate_with_lab_tiles", "map_gen_settings", "platform",
}

local function read(obj, key) return obj[key] end

-- Zero is the ordinary value of these: written only when not zero.
local zero_default = {
  energy = true, speed_bonus = true, productivity_bonus = true,
  consumption_bonus = true, pollution_bonus = true, beacons_count = true,
  mining_progress = true, bonus_mining_progress = true, bonus_progress = true,
}

local missing = {} -- [kind][attribute] = true

local function note(kind, key, message)
  local id = kind .. "." .. key .. ": " .. tostring(message)
  attrs.problems[id] = (attrs.problems[id] or 0) + 1
end

local refusals = { "doesn't contain key", "Entity is not", "Expected ", "Callable only on" }

local function structural(message)
  for i = 1, #refusals do
    if message:find(refusals[i], 1, true) then return true end
  end
  return false
end

-- A read that fails this often on a type without ever working is given up.
-- Raising an error is slow, and there are hundreds of thousands of entities.
local GIVE_UP = 50
local failures = {} -- [kind][attribute] = count, or false once it has worked

-- Run fn(...) and return its result, or nil. `kind` + `key` identify the call
-- site so an unsupported method is tried once per entity type only.
function attrs.try(kind, key, fn, ...)
  local gone = missing[kind]
  if not gone then gone = {}; missing[kind] = gone; failures[kind] = {} end
  if gone[key] then return nil end
  local ok, a, b, c = pcall(fn, ...)
  local failed = failures[kind]
  if ok then
    failed[key] = false
    return a, b, c
  end
  local message = tostring(a)
  if structural(message) then
    gone[key] = true
  else
    note(kind, key, message)
    if failed[key] ~= false then
      failed[key] = (failed[key] or 0) + 1
      if failed[key] >= GIVE_UP then gone[key] = true end
    end
  end
  return nil
end
local try = attrs.try

-- Copy every present attribute into `into`. Absent, false and empty values are
-- left out.
function attrs.copy(kind, obj, list, into)
  for i = 1, #list do
    local key = list[i]
    local v = try(kind, key, read, obj, key)
    if v ~= nil and v ~= false and v ~= "" and not (v == 0 and zero_default[key]) then
      local map = enums[key]
      if map and type(v) == "number" then
        v = map[v] or v
      else
        v = try(kind, key .. " (value)", conv.value, v)
      end
      if v ~= nil and (type(v) ~= "table" or next(v) ~= nil) then into[key] = v end
    end
  end
  return into
end

function attrs.copy_false(kind, obj, list, into)
  for i = 1, #list do
    local key = list[i]
    if try(kind, key, read, obj, key) == false then into[key] = false end
  end
end

return attrs
