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
    "allow_productivity", "allow_quality", "allow_speed", "allowed_effects", "beacon_counter", "braking_force", "bulk",
    "burner", "burnt_result", "capacity", "categories", "category", "chain_probability", "charge_approach_distance",
    "charging_energy", "charging_offsets", "circuit_wire_max_distance", "collision_box", "collision_mask",
    "connection_distance", "construction_radius", "consumption", "crafting_categories", "crafting_speed",
    "default_pipeline_extent", "default_temperature", "distribution_effectivity",
    "distribution_effectivity_bonus_per_quality_level", "durability", "dynamic_recipe_overload_factor", "effect",
    "effect_receiver", "effectivity", "effects", "enabled", "energy_consumption", "energy_per_move",
    "energy_per_movement", "energy_per_rotation", "energy_per_sector", "energy_per_tick", "energy_required",
    "energy_source", "energy_usage", "energy_usage_per_tick", "extension_speed", "filter_count", "fixed_recipe",
    "fluid", "fluid_box", "fluid_boxes", "fluid_source_offset", "fluid_usage_per_tick", "friction_force",
    "fuel_acceleration_multiplier", "fuel_categories", "fuel_category", "fuel_fluid_box", "fuel_top_speed_multiplier",
    "fuel_value", "group", "heat_buffer", "heat_capacity", "hidden", "infinite", "infinite_depletion_amount",
    "ingredients", "input_fluid_box", "inputs", "insert_position", "inventory_size", "joint_distance", "level",
    "logistic_mode", "logistics_connection_distance", "logistics_radius", "magazine_size", "material_slots_count",
    "max_belt_stack_size", "max_distance", "max_distance_of_nearby_sector_revealed", "max_distance_of_sector_revealed",
    "max_energy", "max_level", "max_payload_size", "max_payload_size_after_bonus", "max_power", "max_power_output",
    "max_speed", "max_temperature", "max_to_charge", "maximum_productivity", "maximum_recipe_overload_multiplier",
    "maximum_temperature", "maximum_wire_distance", "min_to_charge", "minable", "minimum",
    "minimum_recipe_overload_multiplier", "mining_speed", "module_slots", "name", "neighbour_bonus", "next",
    "next_probability", "normal", "opening_speed", "order", "output_fluid_box", "oxidizer_fluid_box",
    "particle_horizontal_speed", "pickup_position", "place_result", "prerequisites", "production", "profile",
    "pumping_speed", "recharge_minimum", "researching_speed", "resource_categories", "resource_drain_rate_percent",
    "resource_searching_radius", "result_inventory_size", "results", "robot_slots_count", "rotation_speed",
    "science_pack_drain_rate_percent", "signal_to_color_mapping", "solar_power_in_space", "source_inventory_size",
    "speed", "speed_multiplier_when_out_of_energy", "spoil_result", "spoil_ticks", "stack_size", "stack_size_bonus",
    "subgroup", "supply_area_distance", "target_temperature", "tile_height", "tile_width", "timeout_to_close",
    "train_path_finding", "trash_inventory_size", "type", "unit", "vector_to_place_result", "weight",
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
