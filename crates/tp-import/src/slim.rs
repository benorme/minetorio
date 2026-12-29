//! Reads the prototype dump keeping only the prototype keys `protos` looks at.
//! Most of the dump is graphics and sound descriptions; skipping them while
//! parsing keeps the peak memory near the size of what is used.

use serde::de::{DeserializeSeed, Deserializer, IgnoredAny, MapAccess, SeqAccess, Visitor};
use serde_json::{Map, Value};
use std::fmt;

/// Every key `protos` reads directly on a prototype. Nested values are kept
/// whole. `tests/real.rs` proves the list complete against a full parse.
const KEYS: &[&str] = &[
    "absorptions_per_second", "active_energy_usage", "air_resistance", "allow_consumption", "allow_pollution",
    "allow_productivity", "allow_quality", "allow_speed", "allow_unloading", "allowed_effects", "arm_count_base",
    "arm_count_quality_scaling", "arm_energy_usage", "arm_speed_base", "arm_speed_quality_scaling",
    "asteroid_fading_range", "asteroid_min_damage_modifier", "asteroid_position_offset_to_speed_coefficient",
    "asteroid_spawn_definitions", "asteroid_spawning_offset", "asteroid_spawning_with_random_orientation_max_speed",
    "beacon_counter", "braking_force", "bulk", "burner", "burnt_result", "capacity", "cargo_pod_entity", "categories",
    "category", "chain_probability", "charge_approach_distance", "charging_energy", "charging_offsets",
    "circuit_wire_max_distance", "collection_box_offset", "collection_radius", "collision_box", "collision_mask", "colors",
    "connection_distance", "construction_radius", "consumption", "crafting_categories", "crafting_speed",
    "damage_per_hp", "default_pipeline_extent", "default_rocket_lift_weight", "default_temperature", "default_value",
    "destroys_dropped_items", "distribution_effectivity", "distribution_effectivity_bonus_per_quality_level", "door_opening_speed", "durability",
    "dying_trigger_effect", "dynamic_recipe_overload_factor", "effect", "effect_receiver", "effectivity", "effects",
    "enabled", "energy_consumption", "energy_per_move", "energy_per_movement", "energy_per_rotation",
    "energy_per_sector", "energy_per_tick", "energy_required", "energy_source", "energy_usage",
    "energy_usage_per_tick", "extension_speed", "fast_replaceable_group", "filter_count", "fixed_recipe", "flags", "fluid", "fluid_box", "fluid_boxes",
    "fluid_source_offset", "fluid_usage_per_tick", "fly_condition", "friction_force", "from",
    "fuel_acceleration_multiplier", "fuel_categories", "fuel_category", "fuel_fluid_box", "fuel_top_speed_multiplier",
    "fuel_value", "gravity_pull", "group", "heat_buffer", "heat_capacity", "hidden", "infinite",
    "infinite_depletion_amount", "ingredients", "initial_fuel", "initial_fuel_percent", "initial_items", "input_fluid_box", "inputs", "insert_position",
    "inventory_size", "inventory_size_bonus", "inventory_size_quality_increase", "is_foundation", "joint_distance",
    "launch_to_space_platforms", "length", "level", "light_blinking_speed", "logistic_mode",
    "logistics_connection_distance", "logistics_radius", "magazine_size", "main_product", "material_slots_count",
    "max_belt_stack_size", "max_distance", "max_distance_of_nearby_sector_revealed", "max_distance_of_sector_revealed",
    "max_energy", "max_health", "max_level", "max_payload_size", "max_payload_size_after_bonus", "max_performance",
    "max_power", "max_power_output", "max_speed", "max_temperature", "max_to_charge", "maximum_productivity",
    "maximum_recipe_overload_multiplier", "maximum_temperature", "maximum_wire_distance", "min_performance",
    "min_to_charge", "minable", "minimum", "minimum_recipe_overload_multiplier", "mining_speed", "module_slots",
    "name", "neighbour_bonus", "next", "next_direction", "next_probability", "normal", "opening_speed", "order", "output_fluid_box",
    "oxidizer_fluid_box", "particle_horizontal_speed", "passive_energy_usage", "pickup_position", "place_as_tile", "place_result",
    "planet_procession_set", "platform_procession_set", "prerequisites", "procession_style", "production", "profile",
    "pumping_speed", "recharge_minimum", "requester_paste_multiplier", "research_trigger", "researching_speed", "resource_categories", "resource_drain_rate_percent",
    "resource_searching_radius", "result_inventory_size", "results", "rising_speed", "robot_slots_count",
    "rocket_entity", "rocket_parts_required", "rotation_speed", "science_pack_drain_rate_percent",
    "signal_to_color_mapping", "solar_power_in_space", "source_inventory_size",
    "space_platform_acceleration_expression", "space_platform_relative_speed_factor", "speed",
    "speed_multiplier_when_out_of_energy", "spoil_result", "spoil_ticks", "stack_size", "stack_size_bonus", "subgroup",
    "supply_area_distance", "surface_properties", "target_temperature", "tile_buildability_rules", "tile_height",
    "tile_width", "tiles", "timeline", "timeout_to_close", "times_to_blink", "to", "train_path_finding",
    "trash_inventory_size", "trigger", "type", "unit", "usage", "vector_to_place_result", "wait_for_full_hand", "weight",
    "wire_max_distance",
];

/// Levels above the prototype's own keys: the root, then the category.
const PROTOTYPE_DEPTH: u8 = 2;

struct Level(u8);

impl<'de> DeserializeSeed<'de> for Level {
    type Value = Value;
    fn deserialize<D: Deserializer<'de>>(self, d: D) -> Result<Value, D::Error> {
        d.deserialize_any(self)
    }
}

impl<'de> Visitor<'de> for Level {
    type Value = Value;
    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("a prototype dump")
    }
    fn visit_map<A: MapAccess<'de>>(self, mut m: A) -> Result<Value, A::Error> {
        let mut out = Map::new();
        while let Some(key) = m.next_key::<String>()? {
            if self.0 < PROTOTYPE_DEPTH {
                let v = m.next_value_seed(Level(self.0 + 1))?;
                out.insert(key, v);
            } else if KEYS.binary_search(&key.as_str()).is_ok() {
                out.insert(key, m.next_value()?);
            } else {
                m.next_value::<IgnoredAny>()?;
            }
        }
        Ok(Value::Object(out))
    }
    // Anything that is not an object at these levels carries nothing we read.
    fn visit_seq<A: SeqAccess<'de>>(self, mut s: A) -> Result<Value, A::Error> {
        while s.next_element::<IgnoredAny>()?.is_some() {}
        Ok(Value::Array(Vec::new()))
    }
    fn visit_str<E>(self, _: &str) -> Result<Value, E> {
        Ok(Value::Null)
    }
    fn visit_bool<E>(self, v: bool) -> Result<Value, E> {
        Ok(v.into())
    }
    fn visit_i64<E>(self, v: i64) -> Result<Value, E> {
        Ok(v.into())
    }
    fn visit_u64<E>(self, v: u64) -> Result<Value, E> {
        Ok(v.into())
    }
    fn visit_f64<E>(self, v: f64) -> Result<Value, E> {
        Ok(v.into())
    }
    fn visit_unit<E>(self) -> Result<Value, E> {
        Ok(Value::Null)
    }
}

pub fn parse(json: &str) -> serde_json::Result<Value> {
    let mut d = serde_json::Deserializer::from_str(json);
    let v = Level(0).deserialize(&mut d)?;
    d.end()?;
    Ok(v)
}

#[cfg(test)]
mod tests {
    #[test]
    fn keys_are_sorted() {
        assert!(super::KEYS.windows(2).all(|w| w[0] < w[1]));
    }
}
