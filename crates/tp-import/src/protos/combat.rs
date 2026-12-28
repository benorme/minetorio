//! `combat.json` and the map rules to `Prototypes::combat`, and the entity data
//! of turrets, nests, creatures, walls, gates, radars and trees.
//!
//! An attack is a tree of triggers. Of it this keeps what the combat crate can
//! do: damage to a target, around it or along a line, burning ground, and fire
//! that sticks. What only shows, slows or concerns players is dropped.
//!
//! Rules of our own, all VERIFY:
//! - A turret with a `starting_attack_speed` goes through that motion, its
//!   cooldown and its `ending_attack_speed` for every shot.
//! - Projectiles that speed up fly at the mean speed of a 20-tile flight.
//! - Fire hurts within a tile of its centre, for its first lifetime.
//! - Creatures and hostile turrets go for military targets and, unless they
//!   are turrets, for structures; artillery for nests and hostile turrets.
//! - A nest breeds up to the lesser of what it may own and of the friends it
//!   bears around it. The game counts those of other nests as well.
//! - The data does not say from which evolution on settlers build stronger
//!   turrets: see [`SETTLED_FROM`].

use super::*;
use std::collections::BTreeMap;
use tp_sim::combat_protos::{self as cp, class, look, CombatProtos, EVOLUTION_ONE, HP, ONE, PERIOD, POLLUTION};
use tp_sim::combat_protos::{AmmoSpec, AmmoSpecId, Attack, BodySpec, BodySpecId, Choice, CreatureSpec, Hit, Kit};
use tp_sim::combat_protos::{NestSpec, PatchSpec, PatchSpecId, RangeMode, Remains, Resist, ShotSpec, ShotSpecId, Supply};
use tp_sim::combat_protos::{TurretSpec, TurretSpecId};
use tp_sim::job::CLOCK_ONE;

/// Evolution at which settlers begin to build each hostile turret, weakest first.
const SETTLED_FROM: [f64; 4] = [0.0, 0.3, 0.5, 0.9];
/// Ticks between two hurts of burning ground, and how far it reaches.
const FIRE_INTERVAL: u32 = 10;
const FIRE_RADIUS: u32 = FX as u32;
/// How long a turret stays unfolded after its last shot. VERIFY.
const STAYS: u32 = 120;
/// Stages of the leaves of a living tree in an export: 1 to this.
const TREE_STAGES: u8 = 4;

fn amount(v: f64, one: u64) -> u64 {
    f2i(v.max(0.0) * one as f64 + 0.5).max(0) as u64
}
fn q16(v: f64) -> u32 {
    amount(v, ONE as u64).min(u32::MAX as u64) as u32
}
fn length(v: f64) -> u32 {
    amount(v, FX as u64).min(1 << 24) as u32
}
fn ticks(v: f64) -> u32 {
    amount(v, 1).min(u32::MAX as u64) as u32
}
/// Ticks a motion takes at so much of it per tick.
fn motion(v: &Value, key: &str) -> u32 {
    v[key].as_f64().filter(|s| *s > 0.0).map_or(0, |s| ticks(1.0 / s))
}
/// One value, or each of a list.
fn each(v: &Value) -> impl Iterator<Item = &Value> {
    let many = v.as_array().map_or(&[][..], Vec::as_slice);
    many.iter().chain((v.is_object()).then_some(v))
}

struct Reader<'a> {
    root: &'a Value,
    effects: &'a Value,
    damage: BTreeMap<&'a str, u8>,
    out: CombatProtos,
}

/// Where the damage below some point of a trigger tree lands.
#[derive(Clone, Copy)]
struct Reach {
    radius: u32,
    reckless: bool,
    times: f64,
}

impl Reader<'_> {
    fn hit(&self, d: &Value, r: Reach) -> Option<Hit> {
        let kind = *self.damage.get(d["type"].as_str()?)?;
        let amount = amount(num(d, "amount", 0.0) * r.times, HP);
        (amount > 0).then_some(Hit { kind, amount, radius: r.radius, reckless: r.reckless })
    }
    fn patch(&mut self, p: PatchSpec) -> PatchSpecId {
        self.out.patches.push(p);
        PatchSpecId(self.out.patches.len() as u16 - 1)
    }

    fn trigger(&mut self, v: &Value, s: &mut ShotSpec, r: Reach) {
        for t in each(v) {
            let r = Reach { times: r.times * num(t, "repeat_count", 1.0), ..r };
            let r = match t["type"].as_str() {
                Some("area") => Reach { radius: length(num(t, "radius", 0.0)), reckless: t["force"].as_str() != Some("enemy"), ..r },
                Some("line") => {
                    (s.line, s.width) = (length(num(t, "range", 0.0)), length(num(t, "width", 0.0) / 2.0));
                    r
                }
                _ => r,
            };
            for d in each(&t["action_delivery"]) {
                self.delivery(d, s, r);
            }
        }
    }
    fn delivery(&mut self, d: &Value, s: &mut ShotSpec, r: Reach) {
        let effects = self.effects;
        let of = |key: &str| d[key].as_str().map_or(&Value::Null, |n| &effects[n]);
        match d["type"].as_str() {
            Some("instant") => {
                for e in each(&d["target_effects"]) {
                    self.effect(e, s, r);
                }
            }
            Some("projectile" | "artillery") => {
                let p = of("projectile");
                s.speed = speed(num(d, "starting_speed", 1.0), num(p, "acceleration", 0.0));
                s.homing = p["turn_speed"].as_f64().is_some_and(|t| t > 0.0);
                self.trigger(&p["action"], s, r);
                self.trigger(&p["final_action"], s, r);
            }
            Some("stream") => {
                let raw = &self.root["stream"][d["stream"].as_str().unwrap_or("")];
                s.speed = speed(num(raw, "particle_horizontal_speed", 0.25), 0.0);
                let p = of("stream");
                self.trigger(&p["initial_action"], s, r);
                self.trigger(&p["action"], s, r);
            }
            Some("beam") => {
                let b = of("beam");
                let hits = num(d, "duration", 1.0) / num(b, "damage_interval", 1.0).max(1.0);
                self.trigger(&b["action"], s, Reach { times: r.times * hits.max(1.0), ..r });
            }
            Some("chain") => self.trigger(&of("chain")["action"], s, r),
            _ => {}
        }
    }
    fn effect(&mut self, e: &Value, s: &mut ShotSpec, r: Reach) {
        match e["type"].as_str() {
            Some("damage") => s.hits.extend(self.hit(&e["damage"], r)),
            Some("nested-result") => self.trigger(&e["action"], s, r),
            Some("create-fire") => {
                let f = &self.effects[e["entity_name"].as_str().unwrap_or("")];
                let around = Reach { radius: FIRE_RADIUS, reckless: true, times: FIRE_INTERVAL as f64 };
                if let Some(hit) = self.hit(&f["damage_per_tick"], around) {
                    let pulses = ticks(num(f, "initial_lifetime", 0.0)) / FIRE_INTERVAL;
                    s.patch = self.patch(PatchSpec { hit, interval: FIRE_INTERVAL, pulses: pulses.max(1) });
                }
            }
            Some("create-sticker") => {
                let f = &self.effects[e["sticker"].as_str().unwrap_or("")];
                // Stated per tick, dealt once per interval.
                let interval = ticks(num(f, "damage_interval", 1.0)).max(1);
                if let Some(hit) = self.hit(&f["damage_per_tick"], Reach { radius: 0, reckless: true, times: 1.0 }) {
                    let pulses = ticks(num(f, "duration_in_ticks", 0.0)) / interval;
                    s.sticker = self.patch(PatchSpec { hit, interval, pulses: pulses.max(1) });
                }
            }
            _ => {}
        }
    }
    /// The shot that an `ammo_type` stands for.
    fn shot(&mut self, ammo: &Value, category: &str, lead: bool) -> ShotSpecId {
        let mut s = ShotSpec { lead, ..Default::default() };
        if let Some(a) = each(ammo).next() {
            s.look = looks(&a["action"], category);
            self.trigger(&a["action"], &mut s, Reach { radius: 0, reckless: false, times: 1.0 });
        }
        s.lead &= s.speed > 0;
        self.out.shots.push(s);
        ShotSpecId(self.out.shots.len() as u16 - 1)
    }

    fn attack(&mut self, a: &Value, categories: &Table<Named>, mask: u8) -> Attack {
        let category = a["ammo_category"].as_str().and_then(|n| categories.find(n)).unwrap_or(0) as u8;
        let penalty = |key: &str| scaled(num(a, key, 0.0), FX as f64) as i32;
        let lead = a["lead_target_for_projectile_speed"].as_f64().is_some_and(|v| v > 0.0);
        Attack {
            category,
            range: length(num(a, "range", 0.0)),
            min_range: length(num(a, "min_range", 0.0)),
            approach: length(num(a, "min_attack_distance", 0.0)),
            mode: match a["range_mode"].as_str() {
                Some("center-to-bounding-box") => RangeMode::CentreToBox,
                Some("bounding-box-to-bounding-box") => RangeMode::BoxToBox,
                _ => RangeMode::Centres,
            } as u8,
            mask,
            cooldown: amount(num(a, "cooldown", 1.0), CLOCK_ONE).max(1),
            deviation: q16(num(a, "cooldown_deviation", 0.0)).min(ONE),
            warmup: ticks(num(a, "warmup", 0.0)),
            power: q16(num(a, "damage_modifier", 1.0)),
            arc: q16(num(a, "turn_range", 1.0)),
            health_penalty: penalty("health_penalty"),
            turn_penalty: penalty("rotate_penalty"),
            fire_penalty: penalty("fire_penalty"),
            shot: if a["ammo_type"].is_null() { ShotSpecId::NONE } else { self.shot(&a["ammo_type"], a["ammo_category"].as_str().unwrap_or(""), lead) },
        }
    }
}

/// What a shot is to look like: by the way it gets there, and by its kind of ammunition.
fn looks(action: &Value, category: &str) -> u8 {
    let way = each(action).flat_map(|t| each(&t["action_delivery"])).find_map(|d| d["type"].as_str()).unwrap_or("");
    match (way, category) {
        (_, "melee") => look::NONE,
        (_, "tesla") => look::LIGHTNING,
        ("beam", _) => look::RAY,
        ("instant", _) => look::BULLET,
        (_, "biological") => look::SPIT,
        ("stream", _) => look::FLAME,
        (_, "rocket") => look::ROCKET,
        ("projectile" | "artillery", _) => look::SHELL,
        _ => look::NONE,
    }
}

/// Speed in the crate's units of something that starts at `v` tiles per tick.
fn speed(v: f64, gain: f64) -> u32 {
    const FAR: f64 = 20.0;
    let mean = if gain > 0.0 { FAR * gain / ((v * v + 2.0 * gain * FAR).sqrt() - v) } else { v };
    amount(mean, FX as u64 * 256).clamp(1, u32::MAX as u64) as u32
}

fn settings(rules: &Value) -> cp::Settings {
    let on = |key: &str| Some(&rules[key]).filter(|r| flag(r, "enabled", false));
    let mut s = cp::Settings::default();
    if let Some(r) = on("pollution") {
        let p = |key: &str| amount(num(r, key, 0.0), POLLUTION);
        // Stated for each of the four neighbours.
        s.diffusion = q16((num(r, "diffusion_ratio", 0.0) * 4.0).min(1.0));
        s.min_to_diffuse = p("min_to_diffuse");
        // Two more settings, for faster harm in thicker air, show nowhere in
        // what the game does: see `tp_combat::tree_suffers`.
        (s.tree_min, s.tree_restores) = (p("min_pollution_to_damage_trees"), p("pollution_restored_per_tree_damage"));
    }
    if let Some(r) = on("enemy_evolution") {
        s.evolve_time = amount(num(r, "time_factor", 0.0) / TICKS_PER_SECOND as f64, EVOLUTION_ONE);
        s.evolve_pollution = amount(num(r, "pollution_factor", 0.0), EVOLUTION_ONE);
        s.evolve_nest = amount(num(r, "destroy_factor", 0.0), EVOLUTION_ONE);
    }
    let g = &rules["unit_group"];
    s.gather = [ticks(num(g, "min_group_gathering_time", 3600.0)), ticks(num(g, "max_group_gathering_time", 36000.0))];
    s.group_max = ticks(num(g, "max_unit_group_size", 200.0));
    s.gathering_max = ticks(num(g, "max_gathering_unit_groups", 30.0));
    if let Some(r) = on("enemy_expansion") {
        let n = |key: &str| ticks(num(r, key, 0.0));
        s.expand = [n("min_expansion_cooldown"), n("max_expansion_cooldown")];
        s.settlers = [n("settler_group_min_size"), n("settler_group_max_size")];
        s.expand_dist = [n("min_expansion_distance") as i32, n("max_expansion_distance") as i32];
        s.influence = [n("enemy_building_influence_radius") as i32, n("friendly_base_influence_radius") as i32];
        let tenths = |key: &str| ticks(num(r, key, 0.0) * 10.0);
        s.influence_weight = [tenths("building_coefficient"), tenths("other_base_coefficient")];
    }
    s
}

/// `combat` is `combat.json`, `rules` the `map_settings` of the manifest.
pub(crate) fn fill(p: &mut Prototypes, root: &Value, combat: &Value, rules: &Value) -> Res<()> {
    let names = |v: &Value| -> Vec<String> { v.as_object().into_iter().flatten().map(|e| e.0.clone()).collect() };
    let mut r = Reader { root, effects: &combat["effects"], damage: damage_types(root), out: CombatProtos::default() };
    r.out.settings = settings(rules);
    r.out.remains.push(Remains::default());
    if p.ammo_categories.len() > 64 {
        return Err("more than 64 kinds of ammunition".into());
    }

    // Numbers first, for they refer to each other.
    let all = &combat["entities"];
    let known: Vec<(String, EntityProtoId)> = names(all).into_iter().filter_map(|n| Some((p.entity(&n)?, n))).map(|(i, n)| (n, i)).collect();
    let kind = |n: &str| all[n]["type"].as_str().unwrap_or("");
    let of_kind = |k: &str| -> Vec<&str> { known.iter().map(|e| e.0.as_str()).filter(|n| kind(n) == k).collect() };
    let (units, spawners, worms) = (of_kind("unit"), of_kind("unit-spawner"), of_kind("turret"));
    let mut data: Vec<(&str, EntityData)> = vec![];

    for (name, id) in &known {
        let e = &all[name.as_str()];
        let side = |k: usize| scaled((e["collision_box"][k + 2].as_f64().unwrap_or(0.0) - e["collision_box"][k].as_f64().unwrap_or(0.0)) / 2.0, 1.0);
        let resists = e["resistances"].as_object().into_iter().flatten().filter_map(|(k, v)| {
            let pass = ONE - q16(num(v, "percent", 0.0)).min(ONE);
            Some(Resist { kind: *r.damage.get(k.as_str())?, flat: amount(num(v, "decrease", 0.0), HP), pass })
        });
        let loot = list(&e["loot"]).iter().filter_map(|l| {
            let n = uint(l, "amount", uint(l, "amount_min", 1));
            Some((p.item(l["name"].as_str()?)?, n))
        });
        let (resists, loot): (Vec<_>, Vec<_>) = (resists.collect(), loot.collect());
        let gate = kind(name) == "gate";
        let raw = &root["gate"][name.as_str()];
        let index = r.out.bodies.len() as u16;
        r.out.bodies.push(BodySpec {
            health: amount(num(e, "max_health", 1.0), HP).max(1),
            heal: amount(num(e, "healing_per_tick", 0.0), HP),
            half: Pos::new(side(0) as i32, side(1) as i32),
            class: match kind(name) {
                "unit" => class::CREATURE,
                "unit-spawner" => class::NEST,
                k if k.ends_with("turret") => class::MILITARY,
                _ if flag(e, "military_target", false) => class::MILITARY,
                _ => class::STRUCTURE,
            },
            blocks: flag(e, "blocks_creatures", false) && kind(name) != "unit",
            // One each, so that a turret can be told to prefer any of them.
            group: index + 1,
            leaves: if loot.is_empty() { 0 } else { r.out.remains.len() as u32 },
            gate_ticks: if gate { motion(raw, "opening_speed").max(1) } else { 0 },
            gate_hold: if gate { uint(raw, "timeout_to_close", 5).max(5) } else { 0 },
            resists,
        });
        if !loot.is_empty() {
            r.out.remains.push(Remains { loot, contents: false });
        }
        r.out.body_of.insert(*id, BodySpecId(index));
        let air = num(&e["emissions_per_second"], "pollution", 0.0);
        if air < 0.0 && kind(name) == "tree" {
            r.out.tree_absorbs.insert(*id, amount(-air / TICKS_PER_SECOND as f64, POLLUTION));
        }
        match kind(name) {
            "wall" => data.push((name, EntityData::Wall {})),
            "gate" => data.push((name, EntityData::Gate {})),
            // Dead ones have no leaves to colour, and nothing to lose.
            "tree" => {
                let stages = if list(&root["tree"][name.as_str()]["colors"]).is_empty() { 1 } else { TREE_STAGES };
                data.push((name, EntityData::Tree { stages }))
            }
            _ => {}
        }
    }
    let body = |out: &CombatProtos, n: &str| out.body_of[&p.entity(n).expect("known")];

    // Turrets.
    let mut specs: BTreeMap<&str, u16> = BTreeMap::new();
    for (name, _) in &known {
        let (e, k) = (&all[name.as_str()], kind(name));
        if !matches!(k, "ammo-turret" | "electric-turret" | "fluid-turret" | "artillery-turret" | "turret") {
            continue;
        }
        let gun = e["gun"].as_str().map_or(&Value::Null, |g| &combat["items"][g]);
        let a = if k == "artillery-turret" { &gun["attack_parameters"] } else { &e["attack_parameters"] };
        let mask = match k {
            "turret" => class::MILITARY | class::CREATURE,
            "artillery-turret" => class::MILITARY | class::NEST,
            _ => class::ALL,
        };
        let mut attack = r.attack(a, &p.ammo_categories, mask);
        if e["starting_attack_speed"].is_number() {
            let more = motion(e, "starting_attack_speed") + motion(e, "ending_attack_speed");
            attack.cooldown += more as u64 * CLOCK_ONE;
        }
        let supply = match k {
            "turret" => Supply::Free,
            "electric-turret" => Supply::Power,
            _ => Supply::Rounds,
        };
        if supply != Supply::Rounds && attack.shot.is_none() {
            return Err(format!("{name}: a turret without a shot"));
        }
        let turn = e["rotation_speed"].as_f64().or(e["turret_rotation_speed"].as_f64()).unwrap_or(0.0);
        let spec = r.out.turrets.len() as u16;
        r.out.turrets.push(TurretSpec {
            body: body(&r.out, name),
            attack,
            supply: supply as u8,
            low: 0,
            energy: energy(&a["ammo_type"], "energy_consumption")?,
            prepare: motion(e, "preparing_speed"),
            stay: STAYS,
            turn: if turn >= 1.0 { 0 } else { q16(turn) },
        });
        if k == "artillery-turret" {
            r.out.artillery.push(TurretSpecId(spec));
        }
        if k == "fluid-turret" {
            for f in list(&a["fluids"]) {
                let Some(fluid) = f["type"].as_str().and_then(|n| p.fluid(n)) else { continue };
                let id = AmmoSpecId(r.out.ammo.len() as u16);
                let power = q16(num(f, "damage_modifier", 1.0));
                r.out.ammo.push(AmmoSpec { category: attack.category, shot: attack.shot, power, cooldown: ONE });
                r.out.fluid_ammo.insert(fluid, id);
            }
        }
        let electric = k == "electric-turret";
        let kinds = list(&a["ammo_categories"]).iter().chain([&a["ammo_category"]]).filter_map(|c| p.ammo_categories.find(c.as_str()?));
        specs.insert(name, spec);
        data.push((name, EntityData::Turret {
            spec,
            slots: if supply == Supply::Rounds && k != "fluid-turret" { small(e, "inventory_size", 1).max(1) } else { 0 },
            ammo: kinds.fold(0, |m, c| m | 1 << c),
            stock: uint(e, "automated_ammo_count", 0),
            fluid_per_shot: if k == "fluid-turret" { fluid_units(num(a, "fluid_consumption", 0.0)).max(1) } else { 0 },
            source: match electric {
                true => EnergySource { kind: source::ELECTRIC, drain: energy(&e["energy_source"], "drain")?, effectivity: BP as u32, ..Default::default() },
                false => EnergySource::default(),
            },
        }));
    }
    for name in names(&combat["items"]) {
        let v = &combat["items"][&name];
        let (Some(item), Some(category)) = (p.item(&name), v["ammo_category"].as_str().and_then(|n| p.ammo_categories.find(n))) else { continue };
        if v["type"].as_str() != Some("ammo") {
            continue;
        }
        let shot = r.shot(&v["ammo_type"], v["ammo_category"].as_str().unwrap_or(""), false);
        r.out.ammo_of.insert(item, AmmoSpecId(r.out.ammo.len() as u16));
        let cooldown = q16(each(&v["ammo_type"]).next().map_or(1.0, |a| num(a, "cooldown_modifier", 1.0)));
        r.out.ammo.push(AmmoSpec { category: category as u8, shot, power: ONE, cooldown });
    }

    // Creatures, and what settlers build of what is on this map.
    let used = |list: &[&str]| -> Vec<String> {
        let some = list.iter().any(|n| flag(&all[*n], "in_use", false));
        list.iter().filter(|n| !some || flag(&all[**n], "in_use", false)).map(|n| n.to_string()).collect()
    };
    let mut hostile = used(&worms);
    hostile.sort_by_key(|n| (ticks(num(&all[n.as_str()], "max_health", 0.0)), n.clone()));
    let at = |e: f64, w: u32| [q16(e), w];
    let mut builds: Vec<Choice> = vec![];
    for n in used(&spawners) {
        let spec = spawners.iter().position(|s| **s == n).expect("one of them") as u16;
        builds.push(Choice { turret: false, spec, weights: vec![at(0.0, 100)] });
    }
    for (n, from) in hostile.iter().zip(SETTLED_FROM.iter().chain(std::iter::repeat(&SETTLED_FROM[3]))) {
        builds.push(Choice { turret: true, spec: specs[n.as_str()], weights: vec![at(*from, 50)] });
    }
    let dearer = num(&rules["pollution"], "enemy_attack_pollution_consumption_modifier", 1.0);
    for (i, name) in units.iter().enumerate() {
        let e = &all[*name];
        let attack = r.attack(&e["attack_parameters"], &p.ammo_categories, class::MILITARY | class::STRUCTURE);
        if attack.shot.is_none() {
            return Err(format!("{name}: a creature without an attack"));
        }
        r.out.creatures.push(CreatureSpec {
            body: body(&r.out, name),
            attack,
            speed: speed(num(e, "movement_speed", 0.0), 0.0),
            vision: length(num(e, "vision_distance", 0.0)),
            cost: amount(num(&e["absorptions_to_join_attack"], "pollution", 0.0) * dearer, POLLUTION),
            pursue_ticks: ticks(num(e, "min_pursue_time", 600.0)),
            pursue_dist: length(num(e, "max_pursue_distance", 50.0)),
            builds: builds.clone(),
        });
        data.push((name, EntityData::Creature { spec: i as u16 }));
    }
    for (i, name) in spawners.iter().enumerate() {
        let e = &all[*name];
        let air = &e["absorptions_per_second"]["pollution"];
        let visit = PERIOD as f64 / TICKS_PER_SECOND as f64;
        let hatch = |row: &Value| {
            let spec = units.iter().position(|u| row[0].as_str() == Some(u))? as u16;
            let weights = list(&row[1]).iter().map(|w| at(w[0].as_f64().unwrap_or(0.0), ticks(w[1].as_f64().unwrap_or(0.0) * 1000.0)));
            Some(Choice { turret: false, spec, weights: weights.collect() })
        };
        r.out.nests.push(NestSpec {
            body: body(&r.out, name),
            absorb: amount(num(air, "absolute", 0.0) * visit, POLLUTION),
            absorb_share: q16(num(air, "proportional", 0.0) * visit),
            capacity: uint(e, "max_count_of_owned_units", 0).min(uint(e, "max_friends_around_to_spawn", u32::MAX)),
            cooldown: [0, 1].map(|k| ticks(e["spawning_cooldown"][k].as_f64().unwrap_or(360.0)).max(1)),
            radius: length(num(e, "spawning_radius", 1.0)),
            units: list(&e["result_units"]).iter().filter_map(hatch).collect(),
        });
        data.push((name, EntityData::Nest { spec: i as u16 }));
    }

    // The rest is in the prototype dump.
    for (name, v) in category(root, "radar") {
        data.push((name, EntityData::Radar {
            usage: energy(v, "energy_usage")?,
            source: EnergySource { kind: source::ELECTRIC, drain: energy(&v["energy_source"], "drain")?, effectivity: BP as u32, ..Default::default() },
            sector: energy(v, "energy_per_sector")?,
            near: small(v, "max_distance_of_nearby_sector_revealed", 0).min(255) as u8,
            far: small(v, "max_distance_of_sector_revealed", 0).min(255) as u8,
        }));
    }
    for (name, v) in entity_kinds().flat_map(|k| category(root, k)) {
        let rate = num(&v["energy_source"]["emissions_per_minute"], "pollution", 0.0);
        if let Some(id) = p.entity(name).filter(|_| rate > 0.0) {
            r.out.emission.insert(id, amount(rate / (60.0 * TICKS_PER_SECOND as f64), POLLUTION));
        }
    }
    let ageing = num(&rules["pollution"], "ageing", 1.0);
    for (name, v) in category(root, "tile") {
        let rate = num(&v["absorptions_per_second"], "pollution", 0.0) * ageing;
        if let Some(id) = p.tile(name).filter(|_| rate > 0.0) {
            r.out.tile_absorbs.insert(id, amount(rate / TICKS_PER_SECOND as f64, POLLUTION));
        }
    }
    for (name, v) in category(root, "repair-tool") {
        if let Some(item) = p.item(name) {
            let per_tick = amount(num(v, "speed", 1.0), HP).max(1);
            r.out.kits.push(Kit { item, health: amount(num(v, "durability", 1.0) * num(v, "speed", 1.0), HP), per_tick });
        }
    }
    let shared = |list: Vec<String>| list.iter().filter_map(|n| p.entity(n)).map(|i| p.entities[i.idx()].mask).reduce(|a, b| a & b).unwrap_or(0);
    r.out.walk_mask = shared(used(&units));
    r.out.nest_mask = shared(used(&spawners));
    let out = r.out;
    for (name, d) in data {
        p.entities.edit(name, |e| e.data = d);
    }
    p.combat = out;
    p.index();
    Ok(())
}
