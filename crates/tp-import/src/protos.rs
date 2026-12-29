//! `prototypes.json` (the player's own data dump) to [`Prototypes`].
//!
//! Only numbers the sim uses are read. All floats are rounded to integers here,
//! once, so every peer that reads the same file gets the same tables.

// --- circuits ---
mod circuits;
// --- fluids ---
mod fluids;
// --- world fixes ---
mod extras;
mod floors;
// --- space ---
pub(crate) mod space;
// --- combat ---
pub(crate) mod combat;

use serde_json::Value;
use std::collections::BTreeMap;
use tp_base::*;
use tp_sim::proto::*;
use tp_sim::rail_geom::track;

type Res<T> = Result<T, String>;

/// Entity categories that claim their tiles. Everything else that can be placed
/// (rails, vehicles, trees, ore, robots) may overlap.
const SOLID: &[&str] = &[
    "accumulator", "agricultural-tower", "ammo-turret", "arithmetic-combinator", "artillery-turret",
    "assembling-machine", "asteroid-collector", "beacon", "boiler", "burner-generator", "cargo-bay",
    "cargo-landing-pad", "constant-combinator", "container", "decider-combinator", "display-panel",
    "electric-energy-interface", "electric-pole", "electric-turret", "fluid-turret", "furnace",
    "fusion-generator", "fusion-reactor", "gate", "generator", "heat-interface", "heat-pipe",
    "infinity-container", "infinity-pipe", "inserter", "lab", "lamp", "lane-splitter",
    "lightning-attractor", "linked-belt", "linked-container", "loader", "loader-1x1",
    "logistic-container", "market", "mining-drill", "offshore-pump", "pipe", "pipe-to-ground",
    "power-switch", "programmable-speaker", "proxy-container", "pump", "radar", "rail-chain-signal",
    "rail-signal", "rail-support", "reactor", "roboport", "rocket-silo", "selector-combinator",
    "simple-entity-with-force", "simple-entity-with-owner", "solar-panel", "space-platform-hub",
    "splitter", "storage-tank", "temporary-container", "thruster", "train-stop", "transport-belt",
    "turret", "underground-belt", "unit-spawner", "valve", "wall",
];
const LOOSE: &[&str] = &[
    "artillery-wagon", "asteroid", "car", "cargo-pod", "cargo-wagon", "cliff", "combat-robot",
    "construction-robot", "curved-rail-a", "curved-rail-b", "elevated-curved-rail-a",
    "elevated-curved-rail-b", "elevated-half-diagonal-rail", "elevated-straight-rail", "fish",
    "fluid-wagon", "half-diagonal-rail", "infinity-cargo-wagon", "land-mine", "legacy-curved-rail",
    "legacy-straight-rail", "locomotive", "logistic-robot", "plant", "rail-ramp", "resource",
    "simple-entity", "spider-vehicle", "straight-rail", "tree", "unit",
];
/// Things a layout can contain that the sim gives no behaviour of its own:
/// markers, remains, loose items, passing effects. They get rows (always inert)
/// so that every entity in a bundle has a prototype id.
const PASSIVE: &[&str] = &[
    "arrow", "artillery-flare", "artillery-projectile", "beam", "capture-robot", "character", "character-corpse",
    "corpse", "deconstructible-tile-proxy", "entity-ghost", "explosion", "fire", "highlight-box", "item-entity",
    "item-request-proxy", "lightning", "particle-source", "projectile", "rail-remnants", "rocket-silo-rocket",
    "rocket-silo-rocket-shadow", "segment", "segmented-unit", "smoke-with-trigger", "speech-bubble", "spider-leg",
    "spider-unit", "sticker", "stream", "tile-ghost",
];
/// Layers a building collides with when its prototype names none.
const DEFAULT_LAYERS: &[&str] = &["is_lower_object", "is_object", "item", "object", "player", "water_tile"];

// --- reading helpers ------------------------------------------------------------

/// List elements. The dump writes an empty list as `{}`.
fn list(v: &Value) -> &[Value] {
    v.as_array().map_or(&[], Vec::as_slice)
}
fn num(v: &Value, key: &str, default: f64) -> f64 {
    v[key].as_f64().unwrap_or(default)
}
fn int(v: &Value, key: &str, default: i64) -> i64 {
    v[key].as_f64().map_or(default, f2i)
}
fn uint(v: &Value, key: &str, default: u32) -> u32 {
    int(v, key, default as i64).clamp(0, u32::MAX as i64) as u32
}
fn small(v: &Value, key: &str, default: u16) -> u16 {
    int(v, key, default as i64).clamp(0, u16::MAX as i64) as u16
}
fn flag(v: &Value, key: &str, default: bool) -> bool {
    v[key].as_bool().unwrap_or(default)
}
/// Nearest integer of a value times a scale.
fn scaled(v: f64, by: f64) -> i64 {
    let x = v * by;
    f2i(if x < 0.0 { x - 0.5 } else { x + 0.5 })
}
fn fluid_units(v: f64) -> u64 {
    scaled(v, FLUID_ONE as f64).max(0) as u64
}
fn chance(v: f64) -> u64 {
    scaled(v, CERTAIN as f64).clamp(0, CERTAIN as i64) as u64
}
fn units(v: f64) -> i32 {
    scaled(v, FX as f64) as i32
}
fn point(v: &Value) -> Pos {
    Pos::new(units(v[0].as_f64().unwrap_or(0.0)), units(v[1].as_f64().unwrap_or(0.0)))
}
fn energy(v: &Value, key: &str) -> Res<u64> {
    match v[key].as_str() {
        None => Ok(0),
        Some(s) => parse_energy(s).ok_or_else(|| format!("bad energy value {s:?} for {key}")),
    }
}

/// Names of one kind mapped to bits, in sorted order.
struct Bits(BTreeMap<String, u8>);
impl Bits {
    fn new<'a>(what: &str, names: impl Iterator<Item = &'a str>) -> Res<Bits> {
        let mut m: BTreeMap<String, u8> = names.map(|n| (n.to_string(), 0)).collect();
        if m.len() > 64 {
            return Err(format!("more than 64 {what}"));
        }
        m.values_mut().enumerate().for_each(|(i, b)| *b = i as u8);
        Ok(Bits(m))
    }
    fn of<'a>(&self, names: impl Iterator<Item = &'a str>) -> u64 {
        names.filter_map(|n| self.0.get(n)).fold(0, |a, b| a | 1 << b)
    }
    fn list(&self, v: &Value) -> u64 {
        self.of(list(v).iter().filter_map(Value::as_str))
    }
}

/// A category of the dump, as `(name, prototype)`.
fn category<'a>(root: &'a Value, name: &str) -> impl Iterator<Item = (&'a String, &'a Value)> {
    root[name].as_object().into_iter().flatten()
}
fn sorted_names<'a>(it: impl Iterator<Item = &'a String>) -> Vec<&'a str> {
    let mut v: Vec<_> = it.map(String::as_str).collect();
    v.sort_unstable();
    v
}
/// The number of each type of damage, for fights and for what falls from the sky.
fn damage_types(root: &Value) -> std::collections::BTreeMap<&str, u8> {
    let names = sorted_names(category(root, "damage-type").map(|t| t.0));
    names.into_iter().zip(0..=u8::MAX).collect()
}
fn index(names: &[&str], v: &Value) -> Option<usize> {
    names.binary_search(&v.as_str()?).ok()
}

struct Ctx<'a> {
    items: Vec<&'a str>,
    fluids: Vec<&'a str>,
    recipes: Vec<&'a str>,
    resources: Vec<&'a str>,
    /// Categories a player can craft with their hands.
    hands: u64,
    fuels: Bits,
    /// What burns, by name.
    burn: BTreeMap<&'a str, &'a Value>,
    crafts: Bits,
    ores: Bits,
    layers: Bits,
    kinds: Vec<&'a str>,
    /// Of things that may be built straight over each other.
    groups: Vec<&'a str>,
    /// Items a roboport stocks for repairs.
    kits: Vec<ItemId>,
    // --- combat ---
    ammo: Vec<&'a str>,
    entities: Vec<&'a str>,
}

/// Which things it may be built straight over: those of the same group. One that names none is
/// alone in its own, so that a better one of the same still takes its place.
fn group_of<'a>(kind: &str, v: &'a Value) -> Option<&'a str> {
    let any = |of: &[&str]| of.iter().any(|w| kind.contains(w));
    // The two signals share a group and yet did not take each other's place. VERIFY: beside a
    // track, it was asked in the open. Of what runs on rails, flies, grows or belongs to a
    // platform nothing is replaced like this.
    let never = any(&["signal", "wagon", "locomotive", "robot", "vehicle", "cargo", "platform", "tree", "plant", "simple-entity"]);
    if never || kind == "car" || (kind.contains("rail") && kind != "rail-support") {
        return None;
    }
    v["fast_replaceable_group"].as_str().filter(|g| !g.is_empty()).or(v["name"].as_str())
}

impl Ctx<'_> {
    fn item(&self, v: &Value) -> ItemId {
        index(&self.items, v).map_or(ItemId::NONE, |i| ItemId(i as u16))
    }
    fn fluid(&self, v: &Value) -> FluidId {
        index(&self.fluids, v).map_or(FluidId::NONE, |i| FluidId(i as u16))
    }

    fn source(&self, v: &Value, usage: u64) -> Res<EnergySource> {
        let kind = match v["type"].as_str() {
            Some("electric") => source::ELECTRIC,
            Some("burner") => source::BURNER,
            Some("heat") => source::HEAT,
            Some("fluid") => source::FLUID,
            _ => source::VOID,
        };
        // An electric machine idles at a thirtieth of its working draw unless
        // its prototype says otherwise.
        let drain = match (kind, v["drain"].is_string()) {
            (source::ELECTRIC, true) => energy(v, "drain")?,
            (source::ELECTRIC, false) => usage / 30,
            _ => 0,
        };
        let burner = kind == source::BURNER;
        let fuel_mask = match (burner, v["fuel_categories"].is_array()) {
            (false, _) => 0,
            (true, true) => self.fuels.list(&v["fuel_categories"]),
            (true, false) => self.fuels.of(["chemical"].into_iter()),
        };
        // A new one comes with part of a piece of fuel already lit.
        let start = match v["initial_fuel"].as_str().and_then(|n| self.burn.get(n)) {
            Some(fuel) if burner => (energy(fuel, "fuel_value")? as u128 * scaled(num(v, "initial_fuel_percent", 0.25), 1e6).max(0) as u128 / 1_000_000) as u64,
            _ => 0,
        };
        Ok(EnergySource {
            kind,
            drain,
            start,
            effectivity: scaled(num(v, "effectivity", 1.0), BP as f64).max(0) as u32,
            fuel_mask,
            fuel_slots: small(v, "fuel_inventory_size", burner as u16),
            burnt_slots: small(v, "burnt_inventory_size", 0),
        })
    }

    /// Working draw, energy source, module slots, allowed effects, built-in effects.
    fn machine(&self, v: &Value) -> Res<(u64, EnergySource, u16, u8, Effects)> {
        let usage = energy(v, "energy_usage")?;
        let receiver = &v["effect_receiver"];
        let slots = if flag(receiver, "uses_module_effects", true) { small(v, "module_slots", 0) } else { 0 };
        let base = effects(&receiver["base_effect"]);
        Ok((usage, self.source(&v["energy_source"], usage)?, slots, allowed(&v["allowed_effects"]), base))
    }

    fn crafter(&self, v: &Value, auto: bool) -> Res<EntityData> {
        let (usage, source, module_slots, allowed, base) = self.machine(v)?;
        let fixed = index(&self.recipes, &v["fixed_recipe"]);
        Ok(EntityData::Crafter {
            c: CrafterProto {
                categories: self.crafts.list(&v["crafting_categories"]),
                speed: num(v, "crafting_speed", 1.0),
                usage,
                source,
                module_slots,
                allowed,
                base,
                auto_recipe: auto,
                fixed_recipe: fixed.map_or(RecipeId::NONE, |i| RecipeId(i as u16)),
                input_slots: if auto { small(v, "source_inventory_size", 1) } else { 0 },
                output_slots: if auto { small(v, "result_inventory_size", 1) } else { 0 },
                outlet: if v["vector_to_place_result"].is_null() { Pos::new(0, 0) } else { point(&v["vector_to_place_result"]) },
            },
        })
    }

    fn data(&self, kind: &str, v: &Value) -> Res<EntityData> {
        let belt = |k: u8, reach: u32| EntityData::Belt {
            kind: k,
            speed: units(num(v, "speed", 0.0)).max(0) as u32,
            max_distance: reach.min(255) as u8,
        };
        let flow = |x: f64| scaled(x, 1.0).max(0) as u64;
        Ok(match kind {
            "container" | "infinity-container" | "linked-container" => {
                EntityData::Chest { slots: small(v, "inventory_size", 0), logistic: 0 }
            }
            "logistic-container" => EntityData::Chest {
                slots: small(v, "inventory_size", 0),
                logistic: match v["logistic_mode"].as_str() {
                    Some("passive-provider") => 1,
                    Some("active-provider") => 2,
                    Some("storage") => 3,
                    Some("buffer") => 4,
                    Some("requester") => 5,
                    _ => 0,
                },
            },
            "assembling-machine" | "rocket-silo" => self.crafter(v, false)?,
            "furnace" => self.crafter(v, true)?,
            "transport-belt" => belt(0, 0),
            "underground-belt" => belt(1, uint(v, "max_distance", 0)),
            "splitter" => belt(2, 0),
            "loader" | "loader-1x1" => belt(3, 0),
            "linked-belt" => belt(4, 0),
            "lane-splitter" => belt(5, 0),
            "inserter" => EntityData::Inserter {
                rotation: num(v, "rotation_speed", 0.0),
                extension: num(v, "extension_speed", 0.0),
                pickup: point(&v["pickup_position"]),
                drop: point(&v["insert_position"]),
                filter_slots: small(v, "filter_count", 0),
                bulk: flag(v, "bulk", false),
                waits_full: flag(v, "wait_for_full_hand", false),
                stack_bonus: uint(v, "stack_size_bonus", 0),
                belt_stack: uint(v, "max_belt_stack_size", 1),
                move_energy: energy(v, "energy_per_movement")?,
                turn_energy: energy(v, "energy_per_rotation")?,
                source: self.source(&v["energy_source"], 0)?,
            },
            "mining-drill" => {
                let (usage, mut source, module_slots, allowed, base) = self.machine(v)?;
                // Unlike a machine that crafts it draws nothing at rest.
                if !v["energy_source"]["drain"].is_string() {
                    source.drain = 0;
                }
                EntityData::Drill {
                    speed: num(v, "mining_speed", 1.0),
                    radius: units(num(v, "resource_searching_radius", 0.0)),
                    categories: self.ores.list(&v["resource_categories"]),
                    usage,
                    source,
                    module_slots,
                    // Drills accept every effect when none are listed.
                    allowed: if v["allowed_effects"].is_null() { allow::ALL } else { allowed },
                    base,
                    drop: point(&v["vector_to_place_result"]),
                    drain_percent: uint(v, "resource_drain_rate_percent", 100),
                }
            }
            "electric-pole" => EntityData::Pole {
                wire_reach: units(num(v, "maximum_wire_distance", 0.0)),
                supply: units(num(v, "supply_area_distance", 0.0)),
            },
            "solar-panel" => EntityData::Solar { output: energy(v, "production")? },
            "accumulator" => {
                let s = &v["energy_source"];
                EntityData::Accumulator {
                    capacity: energy(s, "buffer_capacity")?,
                    input: energy(s, "input_flow_limit")?,
                    output: energy(s, "output_flow_limit")?,
                }
            }
            "generator" => EntityData::Generator {
                fluid_per_tick: fluid_units(num(v, "fluid_usage_per_tick", 0.0)),
                max_temp: num(v, "maximum_temperature", 0.0),
                effectivity: num(v, "effectivity", 1.0),
                max_output: energy(v, "max_power_output")?,
                source: EnergySource::default(),
            },
            "burner-generator" => EntityData::Generator {
                fluid_per_tick: 0,
                max_temp: 0.0,
                effectivity: 1.0,
                max_output: energy(v, "max_power_output")?,
                source: self.source(&with_type(&v["burner"], "burner"), 0)?,
            },
            "boiler" => EntityData::Boiler {
                usage: energy(v, "energy_consumption")?,
                target_temp: num(v, "target_temperature", 0.0),
                source: self.source(&v["energy_source"], 0)?,
            },
            "reactor" => EntityData::Reactor {
                usage: energy(v, "consumption")?,
                neighbour_bonus: num(v, "neighbour_bonus", 0.0),
                source: self.source(&v["energy_source"], 0)?,
            },
            "lab" => {
                let (usage, source, module_slots, allowed, base) = self.machine(v)?;
                EntityData::Lab {
                    speed: num(v, "researching_speed", 1.0),
                    inputs: list(&v["inputs"]).iter().map(|i| self.item(i)).collect(),
                    usage,
                    source,
                    module_slots,
                    allowed: if v["allowed_effects"].is_null() { allow::ALL } else { allowed },
                    base,
                    drain_percent: uint(v, "science_pack_drain_rate_percent", 100),
                }
            }
            "beacon" => {
                let (usage, mut source, module_slots, allowed, _) = self.machine(v)?;
                // A beacon always draws its full power, so nothing is extra.
                source.drain = 0;
                EntityData::Beacon {
                    supply: units(num(v, "supply_area_distance", 0.0)),
                    effectivity: num(v, "distribution_effectivity", 1.0),
                    quality_bonus: num(v, "distribution_effectivity_bonus_per_quality_level", 0.0),
                    profile: list(&v["profile"]).iter().filter_map(Value::as_f64).collect(),
                    usage,
                    source,
                    module_slots,
                    allowed,
                }
            }
            "pump" | "offshore-pump" => {
                let (usage, source, ..) = self.machine(v)?;
                EntityData::Pump { rate: flow(num(v, "pumping_speed", 0.0) * FLUID_ONE as f64), usage, source }
            }
            // --- rail ---
            "straight-rail" | "elevated-straight-rail" | "half-diagonal-rail" | "elevated-half-diagonal-rail"
            | "curved-rail-a" | "elevated-curved-rail-a" | "curved-rail-b" | "elevated-curved-rail-b" | "rail-ramp"
            | "legacy-straight-rail" | "legacy-curved-rail" => {
                let ground = kind.strip_prefix("elevated-");
                let shape = match ground.unwrap_or(kind) {
                    "straight-rail" => track::STRAIGHT,
                    "half-diagonal-rail" => track::HALF_DIAGONAL,
                    "curved-rail-a" => track::CURVE_A,
                    "curved-rail-b" => track::CURVE_B,
                    "rail-ramp" => track::RAMP,
                    _ => track::OTHER,
                };
                EntityData::Track { kind: shape, elevated: ground.is_some() }
            }
            "rail-signal" => EntityData::RailSignal { chain: false },
            "rail-chain-signal" => EntityData::RailSignal { chain: true },
            "train-stop" => EntityData::TrainStop {},
            "locomotive" | "cargo-wagon" | "fluid-wagon" | "artillery-wagon" => {
                let q16 = |key: &str| scaled(num(v, key, 0.0), 65536.0).clamp(0, u32::MAX as i64) as u32;
                let length = |key: &str| units(num(v, key, 0.0)).max(0) as u32;
                let engine = kind == "locomotive";
                EntityData::Stock {
                    s: StockProto {
                        kind: match kind {
                            "locomotive" => stock::ENGINE,
                            "cargo-wagon" => stock::CARGO,
                            "fluid-wagon" => stock::FLUID,
                            _ => stock::ARTILLERY,
                        },
                        weight: scaled(num(v, "weight", 1.0), 1.0).clamp(1, u32::MAX as i64) as u32,
                        max_speed: scaled(num(v, "max_speed", 0.0), (1u32 << 24) as f64).clamp(0, u32::MAX as i64) as u32,
                        braking_q16: q16("braking_force"),
                        friction_q16: q16("friction_force"),
                        air_q16: q16("air_resistance"),
                        joint_distance: length("joint_distance"),
                        connection_distance: length("connection_distance"),
                        usage: energy(v, "max_power")?,
                        source: if engine { self.source(&v["energy_source"], 0)? } else { EnergySource::default() },
                        slots: small(v, "inventory_size", 0),
                        capacity: if kind == "fluid-wagon" { fluid_units(num(v, "capacity", 0.0)) } else { 0 },
                    },
                }
            }
            // --- robots ---
            "roboport" => {
                let logistic = units(num(v, "logistics_radius", 0.0));
                let usage = energy(v, "energy_usage")?;
                EntityData::Roboport {
                    r: RoboportProto {
                        logistic_radius: logistic,
                        connection_radius: v["logistics_connection_distance"].as_f64().map_or(logistic, units),
                        construction_radius: units(num(v, "construction_radius", 0.0)),
                        approach: units(num(v, "charge_approach_distance", 0.0)).max(0) as u32,
                        usage,
                        charge_rate: energy(v, "charging_energy")?,
                        pads: list(&v["charging_offsets"]).iter().map(point).collect(),
                        robot_slots: small(v, "robot_slots_count", 0),
                        material_slots: small(v, "material_slots_count", 0),
                        kits: self.kits.clone(),
                        source: self.source(&v["energy_source"], 0)?,
                    },
                }
            }
            "logistic-robot" | "construction-robot" => EntityData::Robot {
                r: RobotProto {
                    construction: kind == "construction-robot",
                    speed: num(v, "speed", 0.0),
                    max_speed: num(v, "max_speed", 0.0),
                    max_energy: energy(v, "max_energy")?,
                    energy_per_tick: energy(v, "energy_per_tick")?,
                    energy_per_tile: energy(v, "energy_per_move")?,
                    slow: num(v, "speed_multiplier_when_out_of_energy", 0.0),
                    min_to_charge: num(v, "min_to_charge", 0.2),
                    max_to_charge: num(v, "max_to_charge", 0.95),
                    payload: uint(v, "max_payload_size", 1),
                    max_payload: uint(v, "max_payload_size_after_bonus", 0),
                },
            },
            _ => {
                // --- circuits, space ---
                let own = circuits::device(self, kind, v)?;
                own.map_or_else(|| space::data(self, kind, v), |d| Ok(Some(d)))?.unwrap_or(EntityData::Inert {})
            }
        })
    }

    fn fluid_box(&self, v: &Value) -> FluidBox {
        FluidBox {
            volume: fluid_units(num(v, "volume", 0.0)),
            role: match v["production_type"].as_str() {
                Some("input") => 1,
                Some("output") => 2,
                Some("input-output") => 3,
                _ => 0,
            },
            filter: self.fluid(&v["filter"]),
            through: list(&v["pipe_connections"]).iter().any(|c| matches!(c["flow_direction"].as_str(), None | Some("input-output"))),
            ports: list(&v["pipe_connections"])
                .iter()
                .map(|c| {
                    let underground = c["connection_type"].as_str() == Some("underground");
                    PipePort {
                        // Stated once, or for each way the entity can face.
                        pos: point(if c["position"].is_array() { &c["position"] } else { &c["positions"][0] }),
                        dir: Dir((int(c, "direction", 0) & 15) as u8),
                        underground: if underground { uint(c, "max_underground_distance", 0).min(255) as u8 } else { 0 },
                    }
                })
                .collect(),
        }
    }

    fn entity(&self, kind: &str, solid: bool, v: &Value) -> Res<EntityProto> {
        // Footprint: stated outright, or the collision box rounded up to tiles.
        let b = &v["collision_box"];
        let side = |key: &str, axis: usize| {
            let at = |corner: usize| units(b[corner][axis].as_f64().unwrap_or(0.0)) as i64;
            int(v, key, (at(1) - at(0)).max(0).div_ceil_to(FX as i64)).clamp(1, 255) as u8
        };
        let layers = &v["collision_mask"]["layers"];
        let mask = match layers.as_object() {
            Some(m) => self.layers.of(m.keys().map(String::as_str)),
            None => self.layers.of(DEFAULT_LAYERS.iter().copied()),
        };
        let mine = &v["minable"];
        let single = ["fluid_box", "input_fluid_box", "output_fluid_box", "fuel_fluid_box", "oxidizer_fluid_box"];
        let boxes = single.iter().map(|k| &v[*k]).filter(|b| b.is_object());
        Ok(EntityProto {
            kind: KindId(self.kinds.binary_search(&kind).map_or(u16::MAX, |i| i as u16)),
            // A bundle's `footprints.json` knows better; see `Names::new`.
            turns: true,
            w: side("tile_width", 0),
            h: side("tile_height", 1),
            solid,
            mask,
            mined: self.mined_products(mine).into_iter().filter(|m| m.item.is_some()).collect(),
            fluid_boxes: boxes.chain(list(&v["fluid_boxes"])).map(|b| self.fluid_box(b)).collect(),
            group: group_of(kind, v).and_then(|g| self.groups.binary_search(&g).ok()).map_or(0, |i| i as u16 + 1),
            data: self.data(kind, v)?,
        })
    }

    /// An item product of a recipe or of mining.
    fn product(&self, p: &Value) -> Product {
        let min = uint(p, "amount_min", uint(p, "amount", 1));
        let shared = &p["shared_probability"];
        Product {
            item: self.item(&p["name"]),
            min,
            max: uint(p, "amount_max", min).max(min),
            extra: chance(num(p, "extra_count_fraction", 0.0)),
            chance: chance(num(p, "independent_probability", num(p, "probability", 1.0))),
            shared_lo: chance(num(shared, "min", 0.0)),
            shared_hi: chance(num(shared, "max", 1.0)),
            // A recipe that hands part of an ingredient back does so once, not in bonus cycles.
            no_bonus: uint(p, "ignored_by_productivity", uint(p, "ignored_by_stats", 0)),
            no_stats: uint(p, "ignored_by_stats", 0),
        }
    }

    fn recipe(&self, v: &Value) -> RecipeProto {
        let cats = &v["categories"];
        let categories = match (cats.is_array(), v["category"].as_str()) {
            (true, _) => self.crafts.list(cats),
            (false, one) => self.crafts.of([one.unwrap_or("crafting")].into_iter()),
        };
        let mut r = RecipeProto {
            categories,
            energy: num(v, "energy_required", 0.5),
            max_productivity: scaled(num(v, "maximum_productivity", 3.0), BP as f64) as i32,
            enabled: flag(v, "enabled", true),
            hidden: flag(v, "hidden", false),
            ..Default::default()
        };
        for (key, bit, default) in [
            ("allow_speed", allow::SPEED, true),
            ("allow_consumption", allow::CONSUMPTION, true),
            ("allow_productivity", allow::PRODUCTIVITY, false),
            ("allow_quality", allow::QUALITY, true),
            ("allow_pollution", allow::POLLUTION, true),
        ] {
            if flag(v, key, default) {
                r.allowed |= bit;
            }
        }
        for i in list(&v["ingredients"]) {
            if i["type"].as_str() == Some("fluid") {
                r.fluids_in.push(FluidIn {
                    fluid: self.fluid(&i["name"]),
                    amount: fluid_units(num(i, "amount", 0.0)),
                    min_temp: num(i, "minimum_temperature", num(i, "temperature", -1e9)),
                    max_temp: num(i, "maximum_temperature", num(i, "temperature", 1e9)),
                    no_stats: fluid_units(num(i, "ignored_by_stats", 0.0)),
                });
            } else {
                let no_stats = uint(i, "ignored_by_stats", 0);
                r.ingredients.push(Ingredient { item: self.item(&i["name"]), count: uint(i, "amount", 1), no_stats });
            }
        }
        for p in list(&v["results"]) {
            if p["type"].as_str() == Some("fluid") {
                r.fluids_out.push(FluidOut {
                    fluid: self.fluid(&p["name"]),
                    amount: fluid_units(num(p, "amount", 0.0)),
                    temp: num(p, "temperature", f64::MIN),
                    no_bonus: fluid_units(num(p, "ignored_by_productivity", num(p, "ignored_by_stats", 0.0))),
                    no_stats: fluid_units(num(p, "ignored_by_stats", 0.0)),
                });
            } else {
                r.products.push(self.product(p));
            }
        }
        // By hand the same comes out every time.
        let sure = !r.products.is_empty() && r.products.iter().all(|p| p.min == p.max && p.extra == 0 && p.chance == CERTAIN && (p.shared_lo, p.shared_hi) == (0, CERTAIN));
        r.by_hand = categories & self.hands != 0 && r.fluids_in.is_empty() && r.fluids_out.is_empty() && sure;
        r.order_seconds = uint(v, "requester_paste_multiplier", 0);
        r
    }
}

/// Levels of an endless technology that get their own price; later ones cost
/// what the last of these does.
const PRICED_LEVELS: u64 = 200;

impl Ctx<'_> {
    /// Items that mining it once gives: a cycle on ore, or an entity taken away.
    fn mined_products(&self, mine: &Value) -> Vec<Product> {
        if mine["result"].is_string() {
            return vec![Product::plain(self.item(&mine["result"]), uint(mine, "count", 1))];
        }
        let items = list(&mine["results"]).iter().filter(|r| r["type"].as_str() != Some("fluid"));
        items.map(|r| self.product(r)).collect()
    }

    /// What a technology is given for, if it is not for labs. An entity or ore may be named alone or in a list.
    fn trigger(&self, v: &Value, unit: &Value) -> Trigger {
        let names = |one: &str, all: &str| list(&v[all]).iter().chain([&v[one]]).filter(|n| !n.is_null()).cloned().collect::<Vec<_>>();
        let things = |names: &[Value]| names.iter().filter_map(|n| index(&self.entities, n)).map(|i| EntityProtoId(i as u16)).collect::<Vec<_>>();
        match v["type"].as_str() {
            None if unit.is_null() => Trigger::Other {},
            None => Trigger::Lab {},
            Some("craft-item") => match index(&self.items, name(&v["item"])) {
                Some(i) => Trigger::Make { item: ItemId(i as u16), count: uint(v, "count", 1).max(1) },
                None => Trigger::Other {},
            },
            Some("mine-entity") => {
                let names = names("entity", "entities");
                let ores = names.iter().filter_map(|n| index(&self.resources, n)).map(|i| ResourceId(i as u8)).collect();
                Trigger::Mine { ores, things: things(&names) }
            }
            Some("build-entity") => match things(&[name(&v["entity"]).clone()])[..] {
                [entity] => Trigger::Build { entity },
                _ => Trigger::Other {},
            },
            Some("create-space-platform") => Trigger::Platform {},
            Some(_) => Trigger::Other {},
        }
    }

    fn tech(&self, name: &str, v: &Value, all: &[&str]) -> Res<TechProto> {
        let unit = &v["unit"];
        // An upgrade line's level is the number its name ends in.
        let named = name.rsplit('-').next().and_then(|n| n.parse().ok()).unwrap_or(1);
        let first = v["level"].as_u64().unwrap_or(named).max(1);
        let levels = match (&v["max_level"], v["max_level"].as_u64()) {
            (_, Some(last)) => last.saturating_sub(first) + 1,
            (Value::String(_), _) => u32::MAX as u64,
            _ => 1,
        };
        let units = match (unit["count_formula"].as_str(), unit["count"].as_f64()) {
            (Some(f), _) => {
                let price = |k| formula(f, (first + k) as f64).map(|n| scaled(n, 1.0).max(1) as u64);
                let all = (0..levels.min(PRICED_LEVELS)).map(price).collect::<Option<Vec<_>>>();
                all.ok_or_else(|| format!("cannot read the price {f:?}"))?
            }
            (None, Some(n)) => vec![scaled(n, 1.0).max(1) as u64],
            // Unlocked by doing something, never by labs.
            (None, None) => vec![uint(&v["research_trigger"], "count", 1).max(1) as u64],
        };
        let bp = |e: &Value, key: &str| scaled(num(e, key, 0.0), BP as f64) as i32;
        let effect = |e: &Value| {
            let (add, share) = (uint(e, "modifier", 0), bp(e, "modifier"));
            Some(match e["type"].as_str()? {
                "inserter-stack-size-bonus" => TechEffect::HandSize { add },
                "bulk-inserter-capacity-bonus" => TechEffect::BulkHandSize { add },
                "belt-stack-size-bonus" => TechEffect::BeltStack { add },
                "mining-drill-productivity-bonus" => TechEffect::MiningProductivity { bp: share },
                "laboratory-speed" => TechEffect::LabSpeed { bp: share },
                "laboratory-productivity" => TechEffect::LabProductivity { bp: share },
                // --- robots ---
                "worker-robot-speed" => TechEffect::RobotSpeed { bp: share },
                "worker-robot-storage" => TechEffect::RobotCargo { add },
                // --- combat ---
                "ammo-damage" | "gun-speed" => {
                    let category = self.ammo.binary_search(&e["ammo_category"].as_str()?).ok()? as u8;
                    match e["type"].as_str()? {
                        "ammo-damage" => TechEffect::AmmoDamage { category, bp: share },
                        _ => TechEffect::ShootingSpeed { category, bp: share },
                    }
                }
                "turret-attack" => TechEffect::TurretDamage { turret: EntityProtoId(index(&self.entities, &e["turret_id"])? as u16), bp: share },
                "artillery-range" => TechEffect::ArtilleryRange { bp: share },
                "create-ghost-on-entity-death" => TechEffect::RebuildLosses {},
                "unlock-recipe" => TechEffect::UnlockRecipe { recipe: RecipeId(index(&self.recipes, &e["recipe"])? as u16) },
                "change-recipe-productivity" => {
                    let recipe = RecipeId(index(&self.recipes, &e["recipe"])? as u16);
                    TechEffect::RecipeProductivity { recipe, bp: bp(e, "change") }
                }
                // A planet, a quality, or a tool that is there or not. What is left are
                // bonuses the core knows nothing of.
                k if k.starts_with("unlock-") || e["modifier"].is_boolean() => TechEffect::Other {},
                _ => return None,
            })
        };
        let pack = |i: &Value| match i.as_array() {
            Some(pair) => (self.item(&pair[0]), pair.get(1).and_then(Value::as_f64).map_or(1, f2i) as u32),
            None => (self.item(&i["name"]), uint(i, "amount", 1)),
        };
        Ok(TechProto {
            trigger: self.trigger(&v["research_trigger"], unit),
            packs: list(&unit["ingredients"]).iter().map(pack).collect(),
            time: num(unit, "time", 1.0),
            units,
            first_level: first.min(u32::MAX as u64) as u32,
            max_level: levels.min(u32::MAX as u64) as u32,
            needs: list(&v["prerequisites"]).iter().filter_map(|n| index(all, n)).map(|i| TechId(i as u16)).collect(),
            effects: match list(&v["effects"]) {
                // Only a step on the way to others, which it opens.
                [] => vec![TechEffect::Other {}],
                all => all.iter().filter_map(effect).collect(),
            },
        })
    }
}

/// A thing may be named with its quality, as `{ name, quality }`.
fn name(v: &Value) -> &Value {
    if v.is_object() { &v["name"] } else { v }
}

/// Values of `TileProto::ground` for a tile, from what it collides with and
/// what its name says it is.
fn ground(name: &str, v: &Value) -> u8 {
    let has = |words: &[&str]| words.iter().any(|w| name.contains(w));
    let blocks = |layer: &str| v["collision_mask"]["layers"][layer].as_bool() == Some(true);
    if blocks("empty_space") || blocks("out_of_map") {
        9
    } else if blocks("lava_tile") {
        8
    } else if blocks("water_tile") {
        6
    } else if has(&["concrete"]) {
        5
    } else if has(&["stone-path"]) {
        4
    } else if has(&["grass"]) {
        2
    } else if has(&["sand", "desert", "dune"]) {
        3
    } else if v["minable"].is_object() && !has(&["fill", "soil", "ice"]) || has(&["paving"]) {
        7
    } else {
        1
    }
}

/// Whether what is dropped on a tile is gone. Lava says so itself. Empty space
/// does not, but arms were recorded throwing over the edge of a platform.
fn swallows(v: &Value) -> bool {
    v["destroys_dropped_items"].as_bool() == Some(true) || v["collision_mask"]["layers"]["empty_space"].as_bool() == Some(true)
}

/// Value of a price formula: numbers, `L` for the level, `+ - * / ^` and
/// parentheses. Powers take whole exponents, by repeated multiplication.
fn formula(text: &str, level: f64) -> Option<f64> {
    struct P<'a>(std::iter::Peekable<std::str::Chars<'a>>, f64);
    impl P<'_> {
        fn next_is(&mut self, any: &str) -> Option<char> {
            while self.0.peek() == Some(&' ') {
                self.0.next();
            }
            self.0.next_if(|c| any.contains(*c))
        }
        fn sum(&mut self) -> Option<f64> {
            let mut v = self.product()?;
            while let Some(op) = self.next_is("+-") {
                let r = self.product()?;
                v = if op == '+' { v + r } else { v - r };
            }
            Some(v)
        }
        fn product(&mut self) -> Option<f64> {
            let mut v = self.power()?;
            while let Some(op) = self.next_is("*/") {
                let r = self.power()?;
                v = if op == '*' { v * r } else { v / r };
            }
            Some(v)
        }
        fn power(&mut self) -> Option<f64> {
            let base = self.atom()?;
            if self.next_is("^").is_none() {
                return Some(base);
            }
            let e = self.power()?;
            let n = f2i(e);
            let whole = n as f64 == e && (0..10_000).contains(&n);
            whole.then(|| (0..n).fold(1.0, |v, _| v * base))
        }
        fn atom(&mut self) -> Option<f64> {
            if self.next_is("(").is_some() {
                let v = self.sum()?;
                return self.next_is(")").map(|_| v);
            }
            if self.next_is("lL").is_some() {
                return Some(self.1);
            }
            let mut n = String::new();
            while let Some(c) = self.0.next_if(|c| c.is_ascii_digit() || *c == '.') {
                n.push(c);
            }
            n.parse().ok()
        }
    }
    let mut p = P(text.chars().peekable(), level);
    let v = p.sum()?;
    (p.next_is("").is_none() && p.0.next().is_none() && v.is_finite()).then_some(v)
}

trait DivCeilTo {
    fn div_ceil_to(self, d: i64) -> i64;
}
impl DivCeilTo for i64 {
    fn div_ceil_to(self, d: i64) -> i64 {
        (self + d - 1).div_euclid(d)
    }
}

fn with_type(v: &Value, kind: &str) -> Value {
    let mut v = v.clone();
    if let Some(m) = v.as_object_mut() {
        m.insert("type".into(), kind.into());
    }
    v
}

fn effects(v: &Value) -> Effects {
    let bp = |k: &str| scaled(num(v, k, 0.0), BP as f64) as i32;
    Effects {
        speed: bp("speed"),
        consumption: bp("consumption"),
        productivity: bp("productivity"),
        quality: bp("quality"),
        pollution: bp("pollution"),
    }
}

fn allowed(v: &Value) -> u8 {
    let bit = |n: &Value| match n.as_str() {
        Some("speed") => allow::SPEED,
        Some("consumption") => allow::CONSUMPTION,
        Some("productivity") => allow::PRODUCTIVITY,
        Some("quality") => allow::QUALITY,
        Some("pollution") => allow::POLLUTION,
        _ => 0,
    };
    list(v).iter().fold(0, |a, n| a | bit(n))
}

/// Categories whose prototypes are entities, in no particular order.
pub(crate) fn entity_kinds() -> impl Iterator<Item = &'static str> {
    [SOLID, LOOSE, PASSIVE].into_iter().flatten().copied()
}

/// Parse the text of a dump.
pub fn parse(json: &str) -> Res<Prototypes> {
    from_value(&crate::slim::parse(json).map_err(|e| e.to_string())?)
}

pub fn from_value(root: &Value) -> Res<Prototypes> {
    let all = root.as_object().ok_or("the dump is not an object")?;
    // Anything that stacks is an item, whatever category it sits in.
    let item_rows: Vec<(&String, &Value)> = all
        .values()
        .filter_map(Value::as_object)
        .flatten()
        .filter(|(_, p)| !p["stack_size"].is_null())
        .collect();
    let entity_rows: Vec<(&str, bool, &String, &Value)> = [(SOLID, true), (LOOSE, false), (PASSIVE, false)]
        .into_iter()
        .flat_map(|(kinds, solid)| kinds.iter().map(move |k| (*k, solid)))
        .flat_map(|(k, solid)| category(root, k).map(move |(n, p)| (k, solid, n, p)))
        .collect();
    let recipes: Vec<_> = category(root, "recipe").collect();
    let entity_names = sorted_names(entity_rows.iter().map(|e| e.2));
    let craft_names = recipes
        .iter()
        .flat_map(|(_, r)| list(&r["categories"]).iter().chain([&r["category"]]))
        .filter_map(Value::as_str)
        .chain(category(root, "recipe-category").map(|c| c.0.as_str()))
        .chain(["crafting"]);

    let item_names = sorted_names(item_rows.iter().map(|i| i.0));
    let kits = category(root, "repair-tool").filter_map(|(n, _)| item_names.binary_search(&n.as_str()).ok());
    let crafts = Bits::new("crafting categories", craft_names)?;
    let c = Ctx {
        hands: category(root, "character").map(|(_, v)| crafts.list(&v["crafting_categories"])).fold(0, |a, b| a | b),
        ammo: sorted_names(category(root, "ammo-category").map(|a| a.0)), // combat
        entities: entity_names.clone(),                                 // combat
        kits: kits.map(|i| ItemId(i as u16)).collect(),
        items: item_names,
        fluids: sorted_names(category(root, "fluid").map(|f| f.0)),
        resources: sorted_names(category(root, "resource").map(|r| r.0)),
        recipes: sorted_names(recipes.iter().map(|r| r.0)),
        burn: item_rows.iter().filter(|i| !i.1["fuel_value"].is_null()).map(|(n, v)| (n.as_str(), *v)).collect(),
        fuels: Bits::new("fuel categories", category(root, "fuel-category").map(|f| f.0.as_str()))?,
        crafts,
        ores: Bits::new("resource categories", category(root, "resource-category").map(|f| f.0.as_str()))?,
        kinds: {
            let mut kinds: Vec<_> = entity_kinds().collect();
            kinds.sort_unstable();
            kinds
        },
        groups: {
            let mut groups: Vec<_> = entity_rows.iter().filter_map(|e| group_of(e.0, e.3)).collect();
            groups.sort_unstable();
            groups.dedup();
            groups
        },
        layers: Bits::new("collision layers", category(root, "collision-layer").map(|f| f.0.as_str()))?,
    };
    for (what, n) in [("items", c.items.len()), ("recipes", c.recipes.len()), ("entities", entity_names.len())] {
        if n >= u16::MAX as usize {
            return Err(format!("too many {what}"));
        }
    }

    let items = item_rows.iter().map(|(name, v)| {
        let places = index(&entity_names, &v["place_result"]);
        let fuel_categories = &v["fuel_categories"];
        let row = ItemProto {
            stack_size: uint(v, "stack_size", 1).max(1),
            fuel_value: energy(v, "fuel_value")?,
            fuel_mask: match fuel_categories.is_array() {
                true => c.fuels.list(fuel_categories),
                false => c.fuels.of(v["fuel_category"].as_str().into_iter()),
            },
            burnt_result: c.item(&v["burnt_result"]),
            weight: num(v, "weight", 0.0),
            spoil_ticks: uint(v, "spoil_ticks", 0),
            spoil_result: c.item(&v["spoil_result"]),
            places: places.map_or(EntityProtoId::NONE, |i| EntityProtoId(i as u16)),
            is_module: v["type"].as_str() == Some("module"),
            module: effects(&v["effect"]),
            magazine_size: uint(v, "magazine_size", 0),
            durability: num(v, "durability", 0.0),
        };
        Ok((name.to_string(), row))
    });
    let fluids = category(root, "fluid").map(|(name, v)| {
        let default_temp = num(v, "default_temperature", 0.0);
        // A thousandth of a megajoule per degree unless stated.
        let heat = if v["heat_capacity"].is_string() { energy(v, "heat_capacity")? } else { 1_000_000_000 };
        let row = FluidProto {
            default_temp,
            max_temp: num(v, "max_temperature", default_temp),
            heat_capacity: heat,
            fuel_value: energy(v, "fuel_value")?,
        };
        Ok((name.clone(), row))
    });
    let quality_names = sorted_names(category(root, "quality").map(|q| q.0));
    if quality_names.len() >= u8::MAX as usize {
        return Err("too many qualities".into());
    }
    let qualities = category(root, "quality").map(|(name, v)| {
        let level = uint(v, "level", 0);
        let row = QualityProto {
            level,
            // Each level adds 30 %.
            power: BP + 3000 * level.min(1000) as i32,
            next: index(&quality_names, &v["next"]).map_or(QualityId::NONE, |i| QualityId(i as u8)),
            next_chance: chance(num(v, "next_probability", 0.0)),
            chain_chance: chance(num(v, "chain_probability", 0.0)),
        };
        (name.clone(), row)
    });
    let tiles = category(root, "tile").map(|(name, v)| {
        let layers = v["collision_mask"]["layers"].as_object();
        let mask = layers.map_or(0, |m| c.layers.of(m.keys().map(String::as_str)));
        (name.clone(), TileProto { mask, ground: ground(name, v), swallows: swallows(v), holds: !layers.is_some_and(|m| m.contains_key("item")) })
    });
    let entities = entity_rows.iter().map(|(kind, solid, name, v)| {
        let row = c.entity(kind, *solid, v).map_err(|e| format!("{name}: {e}"))?;
        Ok((name.to_string(), row))
    });

    let resources = category(root, "resource").map(|(name, v)| {
        let mine = &v["minable"];
        let (minimum, depletion) = (uint(v, "minimum", 0), uint(v, "infinite_depletion_amount", 1));
        let row = ResourceProto {
            categories: c.ores.of([v["category"].as_str().unwrap_or("basic-solid")].into_iter()),
            mining_time: num(mine, "mining_time", 1.0),
            products: c.mined_products(mine),
            needs_fluid: mine["required_fluid"].is_string(),
            infinite: flag(v, "infinite", false),
            minimum,
            depletion,
            // --- fluids ---
            fluid: c.fluid(&mine["required_fluid"]),
            fluid_amount: fluid_units(num(mine, "fluid_amount", 0.0)),
            fluids_out: c.mined_fluids(mine),
            normal: uint(v, "normal", 0),
        };
        (name.clone(), row)
    });
    let techs: Vec<_> = category(root, "technology").collect();
    let tech_names = sorted_names(techs.iter().map(|t| t.0));
    let techs = techs.iter().map(|(name, v)| {
        let row = c.tech(name, v, &tech_names).map_err(|e| format!("{name}: {e}"))?;
        Ok((name.to_string(), row))
    });
    let named = |kinds: &[&str]| {
        let names: std::collections::BTreeSet<_> = kinds.iter().flat_map(|k| category(root, k)).map(|e| e.0).collect();
        Table::new(names.into_iter().map(|n| (n.clone(), Named)).collect())
    };
    let gear: Vec<&str> = all.keys().map(String::as_str).filter(|k| k.ends_with("equipment")).collect();

    let mut p = Prototypes::default();
    p.resources = Table::new(resources.collect())?;
    if p.resources.len() >= u8::MAX as usize {
        return Err("too many kinds of ore".into());
    }
    p.techs = Table::new(techs.collect::<Res<_>>()?)?;
    p.kinds = Table::new(c.kinds.iter().map(|k| (k.to_string(), Named)).collect())?;
    p.virtual_signals = named(&["virtual-signal"])?;
    p.equipment = named(&gear)?;
    p.asteroid_chunks = named(&["asteroid-chunk"])?;
    p.locations = named(&["planet", "space-location"])?;
    p.routes = named(&["space-connection"])?;
    p.ammo_categories = named(&["ammo-category"])?;
    p.items = Table::new(items.collect::<Res<_>>()?)?;
    p.fluids = Table::new(fluids.collect::<Res<_>>()?)?;
    p.recipes = Table::new(recipes.iter().map(|(n, v)| (n.to_string(), c.recipe(v))).collect())?;
    p.qualities = Table::new(qualities.collect())?;
    p.tiles = Table::new(tiles.collect())?;
    p.entities = Table::new(entities.collect::<Res<_>>()?)?;
    // --- robots ---
    p.trash_slots = category(root, "logistic-container")
        .filter_map(|(n, v)| Some((p.entity(n)?, small(v, "trash_inventory_size", 0))))
        .filter(|t| t.1 > 0)
        .collect();
    let u = &root["utility-constants"]["default"];
    let d = Tuning::default();
    p.tuning = Tuning {
        overload_factor: num(u, "dynamic_recipe_overload_factor", d.overload_factor),
        overload_min: uint(u, "minimum_recipe_overload_multiplier", d.overload_min),
        overload_max: uint(u, "maximum_recipe_overload_multiplier", d.overload_max),
    };
    // --- rail ---
    let (way, d) = (&u["train_path_finding"], RailProto::default());
    p.rail = RailProto {
        pass_stop: uint(way, "train_stop_penalty", d.pass_stop),
        circuit_signal: uint(way, "signal_reserved_by_circuit_network_penalty", d.circuit_signal),
        // Nobody rides trains here.
        train_manual: uint(way, "stopped_manually_controlled_train_without_passenger_penalty", d.train_manual),
        train_at_stop: uint(way, "train_in_station_penalty", d.train_at_stop),
        train_arriving_stop: uint(way, "train_arriving_to_station_penalty", d.train_arriving_stop),
        train_arriving_signal: uint(way, "train_arriving_to_signal_penalty", d.train_arriving_signal),
        train_at_signal: uint(way, "train_waiting_at_signal_penalty", d.train_at_signal),
        train_at_signal_per_tick_q16: way["train_waiting_at_signal_tick_multiplier_penalty"]
            .as_f64()
            .map_or(d.train_at_signal_per_tick_q16, |v| scaled(v, 65536.0).clamp(0, u32::MAX as i64) as u32),
        train_no_path: uint(way, "train_with_no_path_penalty", d.train_no_path),
        train_no_schedule: uint(way, "train_auto_without_schedule_penalty", d.train_no_schedule),
        fuels: vec![],
    };
    for (name, v) in &item_rows {
        let times = |key: &str| scaled(num(v, key, 1.0), 65536.0).clamp(0, u32::MAX as i64) as u32;
        let (pull, top) = (times("fuel_acceleration_multiplier"), times("fuel_top_speed_multiplier"));
        if let Some(item) = p.item(name).filter(|_| (pull, top) != (65536, 65536)) {
            p.rail.fuels.push((item, (pull, top)));
        }
    }
    p.rail.fuels.sort_unstable();
    // A plain dump always has a quality; make sure of one for hand-made sets.
    if p.qualities.is_empty() {
        p.qualities = Table::new(vec![("plain".into(), QualityProto { power: BP, ..Default::default() })])?;
    }
    // --- circuits ---
    circuits::fill(&mut p, root)?;
    // --- fluids ---
    fluids::fill(&mut p, &c, root)?;
    // --- world fixes ---
    extras::fill(&mut p, root)?;
    p.index();
    floors::fill(&mut p, &c, root);
    // --- space ---
    space::fill(&mut p, root)?;
    p.index();
    Ok(p)
}

#[cfg(test)]
mod tests {
    #[test]
    fn price_formulas() {
        let f = |t| super::formula(t, 5.0);
        assert_eq!([f("2^(L-3)*100"), f("100*(L - 2)"), f("1.5^2*L"), f("7")], [Some(400.0), Some(300.0), Some(11.25), Some(7.0)]);
        assert_eq!([f("2^"), f("(L"), f("L L"), f("x"), f("2^0.5")], [None; 5]);
    }
}
