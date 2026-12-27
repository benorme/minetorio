//! `prototypes.json` (the player's own data dump) to [`Prototypes`].
//!
//! Only numbers the sim uses are read. All floats are rounded to integers here,
//! once, so every peer that reads the same file gets the same tables.

use serde_json::Value;
use std::collections::BTreeMap;
use tp_base::*;
use tp_sim::proto::*;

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
fn index(names: &[&str], v: &Value) -> Option<usize> {
    names.binary_search(&v.as_str()?).ok()
}

struct Ctx<'a> {
    items: Vec<&'a str>,
    fluids: Vec<&'a str>,
    recipes: Vec<&'a str>,
    fuels: Bits,
    crafts: Bits,
    ores: Bits,
    layers: Bits,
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
        Ok(EnergySource {
            kind,
            drain,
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
                stack_bonus: uint(v, "stack_size_bonus", 0),
                belt_stack: uint(v, "max_belt_stack_size", 1),
                move_energy: energy(v, "energy_per_movement")?,
                turn_energy: energy(v, "energy_per_rotation")?,
                source: self.source(&v["energy_source"], 0)?,
            },
            "mining-drill" => {
                let (usage, source, module_slots, allowed, base) = self.machine(v)?;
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
            _ => EntityData::Inert {},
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
            ports: list(&v["pipe_connections"])
                .iter()
                .map(|c| {
                    let underground = c["connection_type"].as_str() == Some("underground");
                    PipePort {
                        pos: point(&c["position"]),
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
        let mined = match (list(&mine["results"]), mine["result"].is_string()) {
            ([], true) => vec![(self.item(&mine["result"]), uint(mine, "count", 1))],
            (many, _) => many.iter().map(|r| (self.item(&r["name"]), uint(r, "amount", 1))).collect(),
        };
        let boxes = ["fluid_box", "input_fluid_box", "output_fluid_box"].iter().map(|k| &v[*k]).filter(|b| b.is_object());
        Ok(EntityProto {
            w: side("tile_width", 0),
            h: side("tile_height", 1),
            solid,
            mask,
            mined: mined.into_iter().filter(|m| m.0.is_some()).collect(),
            fluid_boxes: boxes.chain(list(&v["fluid_boxes"])).map(|b| self.fluid_box(b)).collect(),
            data: self.data(kind, v)?,
        })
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
                    no_bonus: fluid_units(num(p, "ignored_by_productivity", 0.0)),
                });
            } else {
                let min = uint(p, "amount_min", uint(p, "amount", 1));
                let shared = &p["shared_probability"];
                r.products.push(Product {
                    item: self.item(&p["name"]),
                    min,
                    max: uint(p, "amount_max", min).max(min),
                    extra: chance(num(p, "extra_count_fraction", 0.0)),
                    chance: chance(num(p, "independent_probability", num(p, "probability", 1.0))),
                    shared_lo: chance(num(shared, "min", 0.0)),
                    shared_hi: chance(num(shared, "max", 1.0)),
                    no_bonus: uint(p, "ignored_by_productivity", 0),
                    no_stats: uint(p, "ignored_by_stats", 0),
                });
            }
        }
        r
    }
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

    let c = Ctx {
        items: sorted_names(item_rows.iter().map(|i| i.0)),
        fluids: sorted_names(category(root, "fluid").map(|f| f.0)),
        recipes: sorted_names(recipes.iter().map(|r| r.0)),
        fuels: Bits::new("fuel categories", category(root, "fuel-category").map(|f| f.0.as_str()))?,
        crafts: Bits::new("crafting categories", craft_names)?,
        ores: Bits::new("resource categories", category(root, "resource-category").map(|f| f.0.as_str()))?,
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
        (name.clone(), TileProto { mask, ground: 0 })
    });
    let entities = entity_rows.iter().map(|(kind, solid, name, v)| {
        let row = c.entity(kind, *solid, v).map_err(|e| format!("{name}: {e}"))?;
        Ok((name.to_string(), row))
    });

    let mut p = Prototypes::default();
    p.items = Table::new(items.collect::<Res<_>>()?)?;
    p.fluids = Table::new(fluids.collect::<Res<_>>()?)?;
    p.recipes = Table::new(recipes.iter().map(|(n, v)| (n.to_string(), c.recipe(v))).collect())?;
    p.qualities = Table::new(qualities.collect())?;
    p.tiles = Table::new(tiles.collect())?;
    p.entities = Table::new(entities.collect::<Res<_>>()?)?;
    let u = &root["utility-constants"]["default"];
    let d = Tuning::default();
    p.tuning = Tuning {
        overload_factor: num(u, "dynamic_recipe_overload_factor", d.overload_factor),
        overload_min: uint(u, "minimum_recipe_overload_multiplier", d.overload_min),
        overload_max: uint(u, "maximum_recipe_overload_multiplier", d.overload_max),
    };
    // A plain dump always has a quality; make sure of one for hand-made sets.
    if p.qualities.is_empty() {
        p.qualities = Table::new(vec![("plain".into(), QualityProto { power: BP, ..Default::default() })])?;
    }
    p.index();
    Ok(p)
}
