//! Facts kept beside the entity prototypes: who is served first, energy stores,
//! how beacons count each other, and what joins what.

use super::*;
use tp_sim::extras::{priority, StoreProto};

/// Kinds that visibly join each other, by number.
const JOINS: &[(&str, u8)] = &[("wall", 1), ("gate", 1)];
/// The planet whose day a land made up here has.
const HOME: &str = "nauvis";

pub(super) fn fill(p: &mut Prototypes, root: &Value) -> Res<()> {
    for kind in entity_kinds() {
        for (name, v) in category(root, kind) {
            let Some(id) = p.entity(name) else { continue };
            let source = &v["energy_source"];
            // Accumulators name one too, but they are no consumers.
            let first = match source["usage_priority"].as_str() {
                Some("primary-input") => Some(priority::PRIMARY),
                Some("tertiary") if kind != "accumulator" => Some(priority::TERTIARY),
                _ => None,
            };
            if let Some(first) = first.filter(|_| source["type"].as_str() == Some("electric")) {
                p.extra.priority.insert(id, first);
            }
            if kind == "roboport" && source["buffer_capacity"].is_string() {
                let store = StoreProto {
                    capacity: energy(source, "buffer_capacity")?,
                    input: energy(source, "input_flow_limit")?,
                    restart: energy(v, "recharge_minimum")?,
                };
                p.extra.stores.insert(id, store);
            }
            if v["beacon_counter"].as_str() == Some("same_type") {
                p.extra.own_kind_beacons.push(id);
            }
            if let Some(j) = JOINS.iter().find(|j| j.0 == kind) {
                p.extra.joins.insert(id, j.1);
            }
        }
    }
    p.extra.own_kind_beacons.sort_unstable();
    p.extra.day.length = uint(&root["planet"][HOME]["surface_properties"], "day-night-cycle", 0);
    Ok(())
}
