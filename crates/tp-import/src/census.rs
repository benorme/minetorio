//! Re-derives `census.json` from the records and compares the two.

use crate::bundle::*;
use crate::model::*;
use crate::names::*;
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;

#[derive(Default)]
struct Tally {
    platform: Value,
    chunks: u64,
    types: Vec<u64>,
    names: Vec<u64>,
    tiles: Vec<u64>,
    belt_items: u64,
    belt_stacks: u64,
    fluid_segments: u64,
}

fn by_count(counts: &[u64], names: &NameTable) -> Value {
    let rows = counts.iter().enumerate().filter(|e| *e.1 > 0);
    Value::Object(rows.map(|(i, n)| (names.name(i as u16).to_string(), json!(n))).collect())
}
fn number(v: f64) -> Value {
    json!(v)
}

/// Visitor that counts what the census lists.
struct Counter<'b> {
    names: &'b Names,
    surfaces: Vec<Tally>,
    forces: Map<String, Value>,
    totals: BTreeMap<&'static str, u64>,
    platform_names: BTreeMap<u32, String>,
}

impl Counter<'_> {
    fn total(&mut self, what: &'static str, n: u64) {
        *self.totals.entry(what).or_default() += n;
    }

    fn force(&mut self, f: &Force<'_>) {
        let mut bonuses = Map::new();
        let mut bonus = |name: &str, v: f64| {
            if v != 0.0 {
                bonuses.insert(name.into(), number(v));
            }
        };
        macro_rules! bonuses { ($($b:ident),* $(,)?) => { $(bonus(stringify!($b), f.$b);)* }; }
        bonuses!(
            inserter_stack_size_bonus, bulk_inserter_capacity_bonus, belt_stack_size_bonus,
            mining_drill_productivity_bonus, laboratory_speed_modifier, laboratory_productivity_bonus,
            worker_robots_speed_modifier, worker_robots_battery_modifier, worker_robots_storage_bonus,
            beacon_distribution_modifier, train_braking_force_bonus, artillery_range_modifier,
            manual_crafting_speed_modifier, manual_mining_speed_modifier, character_build_distance_bonus,
            character_health_bonus, character_inventory_slots_bonus, character_item_drop_distance_bonus,
            character_item_pickup_distance_bonus, character_loot_pickup_distance_bonus,
            character_reach_distance_bonus, character_resource_reach_distance_bonus,
            character_running_speed_modifier, following_robots_lifetime_modifier,
        );
        let names = self.names;
        let recipes = f.recipe_productivity.iter().map(|(r, v)| (names.recipes.name(r.0).to_string(), number(*v)));
        let current = f.current_research;
        let row = json!({
            "technologies_researched": f.technologies.iter().filter(|t| t.1.researched).count(),
            "technologies_total": f.technologies.len(),
            "current_research": current.is_some().then(|| names.technologies.name(current.0)),
            "research_progress": f.research_progress,
            "bonuses": bonuses,
            "recipe_productivity": Value::Object(recipes.collect()),
        });
        self.forces.insert(names.forces.name(f.name.0 as u16).into(), row);
    }

    fn entity(&mut self, e: &Entity<'_>) {
        let kind = self.names.types.name(e.kind.0);
        match kind {
            "logistic-robot" | "construction-robot" => self.total("robots_in_flight", 1),
            "locomotive" | "cargo-wagon" | "fluid-wagon" | "artillery-wagon" => self.total("rolling_stock", 1),
            _ => {}
        }
        let Some(t) = self.surfaces.last_mut() else { return };
        if let Some(n) = t.types.get_mut(e.kind.idx()) {
            *n += 1;
        }
        if let Some(n) = t.names.get_mut(e.proto.idx()) {
            *n += 1;
        }
        if let Class::Belt(b) = &e.class {
            for row in b.lines.iter().flat_map(|l| &l.items) {
                t.belt_items += row.count as u64;
                t.belt_stacks += 1;
            }
        }
    }
}

impl Visitor for Counter<'_> {
    fn record(&mut self, _: &At<'_>, record: &Record<'_>) -> Result<(), String> {
        match record {
            Record::Surface(s) => {
                self.surfaces.push(Tally {
                platform: json!(s.platform),
                types: vec![0; self.names.types.len()],
                names: vec![0; self.names.entities.len()],
                tiles: vec![0; self.names.tiles.len()],
                ..Default::default()
                });
                // Awake parts are entities to the game, wherever we keep them.
                let t = self.surfaces.last_mut().expect("just added");
                for part in s.segmented_units.iter().flat_map(|u| &u.segments).filter(|p| p.id.is_some() && p.name.is_some()) {
                    t.names[part.name.idx()] += 1;
                    t.types[self.names.type_of(part.name).idx()] += 1;
                }
            }
            Record::Tiles(c) => {
                if let Some(t) = self.surfaces.last_mut() {
                    t.chunks += 1;
                    for tile in c.tiles.iter().filter(|t| t.is_some()) {
                        t.tiles[tile.idx()] += 1;
                    }
                }
            }
            Record::Ore(o) => {
                if let Some(t) = self.surfaces.last_mut() {
                    for (proto, rows) in o.resources.iter().filter(|r| r.0.is_some()) {
                        t.names[proto.idx()] += rows.len() as u64;
                        t.types[self.names.type_of(*proto).idx()] += rows.len() as u64;
                    }
                }
            }
            Record::Entity(e) => self.entity(e),
            Record::FluidSegment(_) => {
                if let Some(t) = self.surfaces.last_mut() {
                    t.fluid_segments += 1;
                }
            }
            Record::Force(f) => self.force(f),
            Record::Train(_) => self.total("trains", 1),
            Record::LogisticNetwork(n) => {
                self.total("logistic_networks", 1);
                self.total("robots_in_networks", n.all_logistic_robots + n.all_construction_robots);
            }
            Record::CircuitNetwork(_) => self.total("circuit_networks", 1),
            Record::ElectricNetwork(_) => self.total("electric_networks", 1),
            Record::Platform(p) => {
                self.total("platforms", 1);
                self.platform_names.insert(p.index, p.name.to_string());
            }
            // Not in the census.
            Record::RailSegment(_) | Record::RailCrossing(_) | Record::Player(_) | Record::Charted(_) | Record::UnitGroup(_)
            | Record::Pod(_) | Record::Requests(_) | Record::Combat(_) | Record::Space(_) | Record::Rules(_) => {}
        }
        Ok(())
    }
}

/// The census as this reader sees the bundle, in the shape of `census.json`.
pub fn derive(bundle: &Bundle) -> Result<Value, ImportError> {
    let names = &bundle.names;
    let mut c = Counter {
        names,
        surfaces: Vec::new(),
        forces: Map::new(),
        totals: BTreeMap::new(),
        platform_names: BTreeMap::new(),
    };
    let kinds = ["trains", "platforms", "circuit_networks", "electric_networks", "logistic_networks"];
    for what in kinds.into_iter().chain(["robots_in_networks", "robots_in_flight", "rolling_stock"]) {
        c.total(what, 0);
    }
    bundle.read(OnBadLine::Stop, &mut c)?;
    let mut surfaces = Map::new();
    let (mut entities, mut items) = (0, 0);
    for (entry, t) in bundle.surfaces.iter().zip(&c.surfaces) {
        let count: u64 = t.types.iter().sum();
        entities += count;
        items += t.belt_items;
        let platform = t.platform.as_u64().and_then(|i| c.platform_names.get(&(i as u32)));
        let row = json!({
            "platform": platform, "chunks": t.chunks, "entities": count,
            "entities_by_type": by_count(&t.types, &names.types),
            "entities_by_name": by_count(&t.names, &names.entities),
            "tiles_by_name": by_count(&t.tiles, &names.tiles),
            "belt_items": t.belt_items, "belt_stacks": t.belt_stacks, "fluid_segments": t.fluid_segments,
        });
        surfaces.insert(entry.name.clone(), row);
    }
    let mut totals: Map<String, Value> = c.totals.iter().map(|(k, v)| (k.to_string(), json!(v))).collect();
    totals.insert("entities".into(), json!(entities));
    totals.insert("belt_items".into(), json!(items));
    Ok(json!({ "tick": bundle.tick, "totals": totals, "surfaces": surfaces, "forces": c.forces }))
}

/// Leaves of a document as `path` to value. Whole numbers and floats of the
/// same value are the same.
fn flatten(path: String, v: &Value, out: &mut BTreeMap<String, String>) {
    match v {
        Value::Object(m) => {
            for (k, v) in m {
                flatten(if path.is_empty() { k.clone() } else { format!("{path} / {k}") }, v, out);
            }
        }
        Value::Number(n) => drop(out.insert(path, n.as_f64().map_or_else(|| n.to_string(), |f| f.to_string()))),
        other => drop(out.insert(path, other.to_string())),
    }
}

#[derive(Debug)]
pub struct Comparison {
    /// Values compared.
    pub lines: usize,
    /// `path: expected x, read y`, in path order.
    pub differences: Vec<String>,
}

/// Compare what the bundle's `census.json` says with what is really there.
pub fn compare(bundle: &Bundle) -> Result<Comparison, ImportError> {
    let file = bundle.root.join("census.json");
    let text = std::fs::read_to_string(&file).map_err(|error| ImportError::Io { file: file.clone(), error })?;
    let expected: Value = serde_json::from_str(&text)
        .map_err(|e| ImportError::Bad { file, line: e.line() as u64, message: e.to_string() })?;
    let (mut want, mut have) = (BTreeMap::new(), BTreeMap::new());
    flatten(String::new(), &expected, &mut want);
    flatten(String::new(), &derive(bundle)?, &mut have);
    let mut differences = Vec::new();
    for (path, w) in &want {
        match have.get(path) {
            Some(h) if h == w => {}
            Some(h) => differences.push(format!("{path}: expected {w}, read {h}")),
            None => differences.push(format!("{path}: expected {w}, read nothing")),
        }
    }
    for (path, h) in have.iter().filter(|e| !want.contains_key(e.0)) {
        differences.push(format!("{path}: expected nothing, read {h}"));
    }
    differences.sort();
    Ok(Comparison { lines: want.len(), differences })
}
