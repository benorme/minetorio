//! Space travel: platforms and what stands on them, asteroids, places, routes.

use super::*;
use tp_sim::space_proto::*;
use tp_space::{Kind, LocationId, LocationSpec, Piece, RouteSpec, Spawn, SpawnPoint};

const Q16: f64 = 65_536.0;
const Q24: f64 = 16_777_216.0;
const Q32: f64 = 4_294_967_296.0;
/// The space crate knows a kind of asteroid by a bit.
const MOST_KINDS: usize = 64;
/// Trash slots of a hub, which its prototype does not state.
const HUB_TRASH: u16 = 10;

fn q(v: &Value, key: &str, one: f64) -> i64 {
    scaled(num(v, key, 0.0), one)
}
fn q_u32(v: &Value, key: &str, one: f64) -> u32 {
    q(v, key, one).clamp(0, u32::MAX as i64) as u32
}

/// Data of an entity that only space travel has.
pub(super) fn data(c: &Ctx<'_>, kind: &str, v: &Value) -> Res<Option<EntityData>> {
    let slots = small(v, "inventory_size", 0);
    Ok(Some(match kind {
        "space-platform-hub" => EntityData::Chest { slots, logistic: 0 },
        "cargo-landing-pad" => EntityData::Chest { slots, logistic: 1 },
        "cargo-bay" => {
            EntityData::CargoBay { slots: small(v, "inventory_size_bonus", 0), unloads: flag(v, "allow_unloading", false) }
        }
        "thruster" => {
            let point = |k: &str| ThrustPoint {
                level: q_u32(&v[k], "fluid_volume", Q16),
                usage: fluid_units(num(&v[k], "fluid_usage", 0.0)),
                effectivity: q_u32(&v[k], "effectivity", BP as f64),
            };
            EntityData::Thruster { low: point("min_performance"), high: point("max_performance") }
        }
        "asteroid-collector" => EntityData::Collector {
            c: CollectorProto {
                centre: Pos::new(0, -units(num(v, "collection_box_offset", 0.0))),
                reach: units(num(v, "collection_radius", 0.0)).max(0) as u32,
                arms: uint(v, "arm_count_base", 1),
                arm_speed: q_u32(v, "arm_speed_base", Q24),
                slots,
                arms_per_level: uint(v, "arm_count_quality_scaling", 0),
                arm_speed_per_level: q_u32(v, "arm_speed_quality_scaling", Q24),
                slots_per_level: small(v, "inventory_size_quality_increase", 0),
                usage: energy(v, "passive_energy_usage")?,
                arm_usage: energy(v, "arm_energy_usage")?,
                // Its stated usage is all it draws.
                source: c.source(&v["energy_source"], 0)?,
            },
        },
        _ => return Ok(None),
    }))
}

pub(super) fn fill(p: &mut Prototypes, root: &Value) -> Res<()> {
    let u = &root["utility-constants"]["default"];
    let mut s = SpaceProtos::default();
    s.rocket_lift = int(u, "default_rocket_lift_weight", s.rocket_lift as i64).max(0) as u64;
    s.impact_at_rest = u["asteroid_min_damage_modifier"].as_f64().map_or(s.impact_at_rest, |v| scaled(v, Q16).clamp(0, 65_536) as u32);
    s.impact_full_speed = q(u, "asteroid_spawning_with_random_orientation_max_speed", Q32).max(0) as u64;
    tuning(&mut s.tuning, root, u);
    let tiles = category(root, "tile").filter_map(|(n, v)| Some((p.tile(n)?, uint(v, "weight", 0))));
    s.foundation = tiles.filter(|t| t.1 > 0).collect();
    entities(p, &mut s, root);
    let known = asteroids(p, &mut s, root)?;
    if !s.asteroids.is_empty() || !p.routes.is_empty() {
        map(p, &mut s, root, &known);
    }
    starter(p, &mut s, root);
    p.space = s;
    Ok(())
}

// --- motion -------------------------------------------------------------------

/// The numbers of the game's formula for the acceleration of a platform, if it
/// is of the form that `tp_space` computes: thrust loss, drag, its mass unit and
/// exponent, constant drag, inertia.
pub(crate) fn motion(text: &str) -> Option<[f64; 6]> {
    let form = "(thrust/(1+weight/#)-((#*speed*speed)*((weight/#)^#)+#)*sign(speed))/weight/#";
    let text: String = text.chars().filter(|c| !c.is_whitespace()).collect();
    let (mut out, mut rest) = ([0.0; 6], text.as_str());
    let mut parts = form.split('#');
    rest = rest.strip_prefix(parts.next()?)?;
    for (n, part) in out.iter_mut().zip(parts) {
        let len = rest.find(|c: char| !c.is_ascii_digit() && c != '.').unwrap_or(rest.len());
        *n = rest[..len].parse().ok()?;
        rest = rest[len..].strip_prefix(part)?;
    }
    rest.is_empty().then_some(out)
}

fn tuning(t: &mut tp_space::Tuning, root: &Value, u: &Value) {
    // `verify` tells when it is of another form.
    if let Some([half, drag, unit, power, base, inertia]) = u["space_platform_acceleration_expression"].as_str().and_then(motion) {
        t.thrust_half_mass = scaled(half, 1.0).max(1) as u64;
        t.drag_quadratic_q16 = scaled(drag, Q16) as u64;
        t.drag_mass_unit = scaled(unit, 1.0).clamp(1, u32::MAX as i64) as u32;
        t.drag_mass_exponent_q16 = scaled(power, Q16).clamp(0, u32::MAX as i64) as u32;
        t.drag_base = scaled(base, 1.0) as u64;
        t.inertia = scaled(inertia, 1.0).clamp(1, u32::MAX as i64) as u32;
    }
    let set = |to: &mut u32, key: &str, one: f64| {
        if u[key].is_number() {
            *to = q_u32(u, key, one);
        }
    };
    set(&mut t.scroll_q16, "space_platform_relative_speed_factor", Q16);
    set(&mut t.split_push_q16, "asteroid_position_offset_to_speed_coefficient", Q16);
    set(&mut t.cull, "asteroid_fading_range", 1.0);
    // Platforms fly north.
    let around = &u["asteroid_spawning_offset"];
    let side = |corner: usize, axis: usize| around[corner][axis].as_f64().map(|v| scaled(v.abs(), 1.0) as u32);
    if let (Some(left), Some(ahead), Some(right), Some(behind)) = (side(0, 0), side(0, 1), side(1, 0), side(1, 1)) {
        (t.field_ahead, t.field_side, t.field_behind) = (ahead, left.max(right), behind);
    }

    // A pod's way is a departure, something between, and an arrival of one style.
    // VERIFY: that each is shown once.
    let of = |list: &Value| -> Vec<(i64, u32)> {
        let rows = list.as_array().into_iter().flatten().filter_map(Value::as_str).map(|n| &root["procession"][n]);
        rows.map(|v| (int(v, "procession_style", 0), uint(&v["timeline"], "duration", 0))).collect()
    };
    let between = |style: i64| {
        let mut all = category(root, "procession").map(|p| p.1).filter(|v| v["usage"].as_str() == Some("intermezzo"));
        all.find(|v| int(v, "procession_style", 0) == style).map_or(0, |v| uint(&v["timeline"], "duration", 0))
    };
    let way = |from: &Value, to: &Value| {
        let (from, to) = (of(&from["departure"]), of(&to["arrival"]));
        let mut pairs = from.iter().filter_map(|a| Some((a, to.iter().find(|b| b.0 == a.0)?)));
        pairs.next().map(|(a, b)| a.1 + between(a.0) + b.1).filter(|n| *n > 0)
    };
    for (_, v) in category(root, "planet") {
        let (ground, above) = (&v["planet_procession_set"], &v["platform_procession_set"]);
        if let (Some(up), Some(down), Some(across)) = (way(ground, above), way(above, ground), way(above, above)) {
            // `way(above, above)` finds the pair of one style by itself.
            (t.pod_up, t.pod_down, t.pod_across) = (up, down, across);
            break;
        }
    }
}

// --- entities -----------------------------------------------------------------

fn entities(p: &Prototypes, s: &mut SpaceProtos, root: &Value) {
    for (kind, hub) in [("space-platform-hub", true), ("cargo-landing-pad", false)] {
        for (name, v) in category(root, kind) {
            let trash_slots = small(v, "trash_inventory_size", if hub { HUB_TRASH } else { 0 });
            if let Some(id) = p.entity(name) {
                s.docks.insert(id, DockProto { hub, trash_slots, weight: uint(v, "weight", 0) });
            }
        }
    }
    for (name, v) in category(root, "rocket-silo") {
        let rocket = &root["rocket-silo-rocket"][v["rocket_entity"].as_str().unwrap_or("rocket-silo-rocket")];
        if let Some(pod) = root["cargo-pod"][rocket["cargo_pod_entity"].as_str().unwrap_or("cargo-pod")].as_object() {
            s.pod_slots = pod.get("inventory_size").and_then(Value::as_u64).map_or(s.pod_slots, |n| n.min(u16::MAX as u64) as u16);
        }
        // Lights, doors, rocket, one after the other. VERIFY.
        let ticks = |v: &Value, key: &str| v[key].as_f64().filter(|x| *x > 0.0).map(|x| 1.0 / x);
        let blink = ticks(v, "light_blinking_speed").map(|t| t * num(v, "times_to_blink", 0.0));
        let raise = blink.zip(ticks(v, "door_opening_speed")).zip(ticks(rocket, "rising_speed")).map(|((a, b), c)| a + b + c);
        if let Some(id) = p.entity(name) {
            s.silos.insert(id, SiloProto {
                parts: uint(v, "rocket_parts_required", 100).max(1),
                slots: small(rocket, "inventory_size", 0),
                raise_ticks: raise.map_or(1200, |t| scaled(t, 1.0).clamp(1, 1 << 20) as u32),
                logistic: flag(v, "launch_to_space_platforms", false),
            });
        }
    }
    for kind in entity_kinds() {
        for (name, v) in category(root, kind) {
            let rules = list(&v["tile_buildability_rules"]).iter().filter_map(|r| {
                let layers = &r["required_tiles"]["layers"];
                let solid = layers["ground_tile"].as_bool() == Some(true);
                // Others are about water, lava and the like.
                let known = solid || layers["empty_space"].as_bool() == Some(true);
                known.then(|| GroundRule { lo: point(&r["area"][0]), hi: point(&r["area"][1]), solid })
            });
            let rules: Vec<_> = rules.collect();
            if let (Some(id), false) = (p.entity(name), rules.is_empty()) {
                s.ground.insert(id, rules);
            }
        }
    }
}

// --- asteroids ----------------------------------------------------------------

/// Kinds by whether they are chunks, and name.
type Known<'a> = BTreeMap<(bool, &'a str), tp_space::KindId>;

fn asteroids<'a>(p: &Prototypes, s: &mut SpaceProtos, root: &'a Value) -> Res<Known<'a>> {
    let chunks = category(root, "asteroid-chunk").map(|(n, v)| (0, n, v));
    let whole = category(root, "asteroid").map(|(n, v)| (uint(v, "max_health", 1).max(1), n, v));
    // Chunks first, then by health, so that pieces come before what they are of.
    let mut kinds: Vec<_> = chunks.chain(whole).collect();
    kinds.sort_by_key(|k| (k.0, k.1));
    if kinds.len() > MOST_KINDS {
        // Those that can be neither collected nor, being hidden, met.
        kinds.retain(|(health, _, v)| *health > 0 || v["minable"].is_object());
    }
    if kinds.len() > MOST_KINDS {
        return Err(format!("more than {MOST_KINDS} kinds of asteroid"));
    }
    // Damage types count by name, as for the combat tables. The dump names none
    // here; this is the one that hubs and silos resist.
    let types = sorted_names(category(root, "damage-type").map(|t| t.0));
    let impact = types.binary_search(&"impact").unwrap_or(0).min(u8::MAX as usize) as u8;
    let mut known = Known::new();
    for (health, name, v) in kinds {
        let effects = &v["dying_trigger_effect"];
        let one = std::slice::from_ref(effects);
        let mut pieces = vec![];
        for e in if effects.is_object() { one } else { list(effects) } {
            let what = match e["type"].as_str() {
                Some("create-asteroid-chunk") => e["asteroid_name"].as_str().map(|n| (true, n)),
                Some("create-entity") => e["entity_name"].as_str().map(|n| (false, n)),
                _ => None,
            };
            let Some(&kind) = what.and_then(|w| known.get(&w)) else { continue };
            let spread = units(e["offset_deviation"][1][0].as_f64().unwrap_or(0.0)).unsigned_abs();
            match list(&e["offsets"]) {
                [] => pieces.push(Piece { kind, offset: Pos::default(), spread }),
                all => pieces.extend(all.iter().map(|o| Piece { kind, offset: point(o), spread })),
            }
        }
        known.insert((health == 0, name), tp_space::KindId(s.asteroids.len() as u16));
        let chunk = p.asteroid_chunks.find(name).filter(|_| health == 0);
        let mine = &v["minable"];
        let item = mine["result"].as_str().or(mine["results"][0]["name"].as_str());
        s.asteroids.push(AsteroidProto {
            chunk: chunk.map_or(AsteroidChunkId::NONE, |i| AsteroidChunkId(i as u16)),
            item: item.and_then(|n| p.item(n)).unwrap_or(ItemId::NONE),
            entity: p.entity(name).filter(|_| health > 0).unwrap_or(EntityProtoId::NONE),
            damage: impact,
            damage_per_health: scaled(num(v, "damage_per_hp", 1.0), Q16).clamp(0, u32::MAX as i64) as u32,
            kind: Kind { health, half: units(v["collision_box"][1][0].as_f64().unwrap_or(0.0)).max(0) as u32, pieces },
        });
    }
    Ok(known)
}

// --- places -------------------------------------------------------------------

fn map(p: &Prototypes, s: &mut SpaceProtos, root: &Value, known: &Known<'_>) {
    let point = |v: &Value, at: f64| SpawnPoint {
        at: scaled(at, Q32).max(0) as u64,
        rate: q(v, "probability", Q32).max(0) as u64,
        speed: q_u32(v, "speed", Q24),
        arc: scaled(num(v, "angle_when_stopped", 1.0), Q16).clamp(0, 65_536) as u32,
    };
    let spawns = |v: &Value| -> Vec<Spawn> {
        let rows = list(&v["asteroid_spawn_definitions"]).iter();
        rows.filter_map(|d| {
            let kind = *known.get(&(d["type"].as_str() == Some("asteroid-chunk"), d["asteroid"].as_str()?))?;
            let points = match list(&d["spawn_points"]) {
                [] => vec![point(d, 0.0)],
                all => all.iter().map(|x| point(x, num(x, "distance", 0.0))).collect(),
            };
            Some(Spawn { kind, points })
        })
        .collect()
    };
    let none = Value::Null;
    let row = |kinds: &[&str], name: &str| kinds.iter().map(|k| &root[*k][name]).find(|v| v.is_object()).unwrap_or(&none);
    let shown: Vec<_> = category(root, "surface-property").collect();
    for (name, _) in p.locations.iter() {
        let v = row(&["planet", "space-location"], name);
        // In percent of the strength on the ground of a plain planet.
        let mut properties = vec![scaled(num(v, "solar_power_in_space", 100.0), 655.36)];
        let own = &v["surface_properties"];
        properties.extend(shown.iter().map(|(n, d)| scaled(num(own, n, num(d, "default_value", 0.0)), 1000.0)));
        s.locations.push(LocationSpec {
            pull: q(v, "gravity_pull", Q32 / 60.0),
            properties,
            trickle: spawns(v),
            fly: flag(v, "fly_condition", false),
        });
    }
    let place = |v: &Value| v.as_str().and_then(|n| p.locations.find(n)).map_or(LocationId::NONE, |i| LocationId(i as u16));
    for (name, _) in p.routes.iter() {
        let v = row(&["space-connection"], name);
        // The dump leaves out the usual length.
        let length = uint(v, "length", 600).max(1);
        s.routes.push(RouteSpec { from: place(&v["from"]), to: place(&v["to"]), length, spawns: spawns(v) });
    }
}

fn starter(p: &Prototypes, s: &mut SpaceProtos, root: &Value) {
    let Some((name, v)) = category(root, "space-platform-starter-pack").next() else { return };
    let hub = triggered(&v["trigger"]).and_then(|n| p.entity(n)).filter(|id| s.docks.get(id).is_some_and(|d| d.hub));
    let (Some(item), Some(hub)) = (p.item(name), hub) else { return };
    let corner = |v: &Value| (scaled(v[0].as_f64().unwrap_or(0.0), 1.0) as i32, scaled(v[1].as_f64().unwrap_or(0.0), 1.0) as i32);
    let tiles = list(&v["tiles"]).iter().filter_map(|t| Some((corner(&t["position"]), p.tile(t["tile"].as_str()?)?)));
    let items = list(&v["initial_items"]).iter().filter_map(|i| Some((p.item(i["name"].as_str()?)?, uint(i, "amount", 1))));
    s.starter = Starter { item, hub, tiles: tiles.collect(), items: items.collect() };
}

/// The entity that an effect makes, however deep it is.
fn triggered(v: &Value) -> Option<&str> {
    if v["type"].as_str() == Some("create-entity") {
        return v["entity_name"].as_str();
    }
    match v {
        Value::Array(all) => all.iter().find_map(triggered),
        Value::Object(all) => all.values().find_map(triggered),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn the_formula_of_motion() {
        let own = "(thrust / (1 + weight / 500) - ((7 * speed * speed) * ((weight / 20) ^ 0.5) + 30) * sign(speed)) / weight / 4";
        assert_eq!(super::motion(own), Some([500.0, 7.0, 20.0, 0.5, 30.0, 4.0]));
        assert_eq!(super::motion("thrust / weight"), None);
        assert_eq!(super::motion(&own.replace('+', "-")), None);
    }
}
