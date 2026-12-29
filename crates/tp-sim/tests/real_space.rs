//! The platforms, silos and landing pads of a real export, if one is at hand:
//! set `TP_BUNDLE` to its folder or keep it under `local/export/` of this
//! checkout or one around it. Only they are placed, on their own tiles. Run with
//! `--nocapture` for the report. The importer can go by `protos` below.

#[path = "common/json.rs"]
mod json;
use json::Json;
use std::collections::{BTreeMap, BTreeSet};
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::entity::EntityInfo;
use tp_sim::proto::*;
use tp_sim::space::{PlatformSchedule, SpaceSection, TIMES_ONE};
use tp_sim::space_build::{PlatformSetup, SiloSetup};
use tp_sim::space_proto::*;
use tp_sim::{Day, WorldBuilder};
use tp_space::{self as sp, Cond, Key, Piece, Spawn, SpawnPoint, State};

const Q: QualityId = QualityId(0);
const F: ForceId = tp_sim::testing::PLAYER;

fn bundle() -> Option<PathBuf> {
    if let Some(p) = std::env::var_os("TP_BUNDLE") {
        return Some(p.into());
    }
    let here = Path::new(env!("CARGO_MANIFEST_DIR"));
    let dirs = here.ancestors().filter_map(|a| std::fs::read_dir(a.join("local/export")).ok());
    let mut all: Vec<PathBuf> = dirs.flatten().flatten().map(|e| e.path()).filter(|p| p.join("platforms.jsonl").exists()).collect();
    all.sort();
    all.into_iter().next()
}
fn read(p: PathBuf) -> Json {
    Json::parse(&std::fs::read_to_string(p).expect("a readable file"))
}
fn lines(p: PathBuf, mut f: impl FnMut(Json)) {
    let file = BufReader::new(std::fs::File::open(p).expect("a readable file"));
    file.lines().for_each(|l| f(Json::parse(&l.expect("a line"))));
}

/// A number in fixed point, to the nearest step.
fn fx(j: &Json, one: f64) -> i64 {
    let v = j.num().unwrap_or(0.0) * one;
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 })
}
const Q32: f64 = 4_294_967_296.0;
const Q24: f64 = 16_777_216.0;

// --- prototypes ---------------------------------------------------------------------------

fn named(root: &Json, kinds: &[&str]) -> Table<Named> {
    Table::new(kinds.iter().flat_map(|k| root.get(k).entries()).map(|e| (e.0.clone(), Named)).collect()).unwrap()
}
fn sizes(v: &Json) -> (u8, u8) {
    let b = v.get("collision_box");
    let span = |k: usize, name: &str| match v.get(name).num() {
        Some(n) => n as u8,
        None => (b.at(1).at(k).num().unwrap_or(0.0) - b.at(0).at(k).num().unwrap_or(0.0)).ceil() as u8,
    };
    (span(0, "tile_width"), span(1, "tile_height"))
}
fn at(v: &Json) -> Pos {
    Pos::new(fx(v.at(0), FX as f64) as i32, fx(v.at(1), FX as f64) as i32)
}
fn electric(v: &Json) -> EnergySource {
    let kind = if v.get("energy_source").get("type").str() == Some("electric") { source::ELECTRIC } else { source::VOID };
    EnergySource { kind, effectivity: BP as u32, ..Default::default() }
}
fn joules(v: &Json) -> u64 {
    v.str().and_then(parse_energy).unwrap_or(0)
}
fn tank(v: &Json, fluids: &Table<FluidProto>) -> FluidBox {
    let ports = v.get("pipe_connections").list().iter().map(|c| PipePort { pos: at(c.get("position")), dir: Dir(c.get("direction").int() as u8), underground: 0 });
    let filter = v.get("filter").str().and_then(|n| fluids.find(n)).map_or(FluidId::NONE, |i| FluidId(i as u16));
    FluidBox { volume: v.get("volume").int() as u64 * FLUID_ONE, role: 1, filter, through: false, ports: ports.collect() }
}

fn protos(root: &Json) -> Prototypes {
    let mut p = Prototypes::default();
    let mut items: BTreeMap<String, ItemProto> = BTreeMap::new();
    for (name, v) in root.entries().iter().flat_map(|k| k.1.entries()).filter(|(_, v)| v.get("stack_size").num().is_some()) {
        let row = ItemProto { stack_size: v.get("stack_size").int().max(1) as u32, weight: v.get("weight").num().unwrap_or(0.0), ..Default::default() };
        items.insert(name.clone(), row);
    }
    p.items = Table::new(items.into_iter().collect()).unwrap();
    p.fluids = Table::new(root.get("fluid").entries().iter().map(|f| (f.0.clone(), FluidProto::default())).collect()).unwrap();
    p.qualities = Table::new(vec![("normal".into(), QualityProto { power: BP, next: QualityId::NONE, ..Default::default() })]).unwrap();
    p.locations = named(root, &["planet", "space-location"]);
    p.routes = named(root, &["space-connection"]);
    p.asteroid_chunks = named(root, &["asteroid-chunk"]);
    let tiles = [("empty-space", 1), ("space-platform-foundation", 0)].map(|(n, mask)| (n.to_string(), TileProto { mask, ground: 7, swallows: mask == 1, holds: mask == 0 }));
    p.tiles = Table::new(tiles.into()).unwrap();
    let part = p.item("rocket-part").unwrap();
    let recipe = RecipeProto { categories: 1, energy: 3.0, products: vec![Product::plain(part, 1)], allowed: allow::ALL, ..Default::default() };
    p.recipes = Table::new(vec![("rocket-part".into(), recipe)]).unwrap();

    let mut s = SpaceProtos::default();
    let foundation = root.get("tile").get("space-platform-foundation");
    s.foundation.insert(p.tile("space-platform-foundation").unwrap(), foundation.get("weight").int() as u32);
    s.rocket_lift = root.get("utility-constants").get("default").get("default_rocket_lift_weight").int() as u64;
    s.pod_slots = root.get("cargo-pod").get("cargo-pod").get("inventory_size").int() as u16;

    // --- entities ---
    let mut entities: Vec<(String, EntityProto)> = vec![];
    let (mut docks, mut silos, mut ground) = (vec![], vec![], vec![]);
    for kind in ["space-platform-hub", "cargo-landing-pad", "cargo-bay", "thruster", "asteroid-collector", "rocket-silo", "asteroid"] {
        for (name, v) in root.get(kind).entries() {
            let n = |k: &str| v.get(k).num().unwrap_or(0.0);
            let slots = n("inventory_size") as u16;
            let mut fluid_boxes = vec![];
            let data = match kind {
                "space-platform-hub" | "cargo-landing-pad" => {
                    let hub = kind == "space-platform-hub";
                    docks.push((name.clone(), DockProto { hub, trash_slots: 20, weight: n("weight") as u32 }));
                    EntityData::Chest { slots, logistic: !hub as u8 }
                }
                "cargo-bay" => EntityData::CargoBay { slots: n("inventory_size_bonus") as u16, unloads: v.get("allow_unloading").is() },
                "thruster" => {
                    fluid_boxes = ["fuel_fluid_box", "oxidizer_fluid_box"].map(|b| tank(v.get(b), &p.fluids)).into();
                    let point = |k: &str| {
                        let v = v.get(k);
                        ThrustPoint {
                            level: fx(v.get("fluid_volume"), 65536.0) as u32,
                            usage: fx(v.get("fluid_usage"), FLUID_ONE as f64) as u64,
                            effectivity: fx(v.get("effectivity"), BP as f64) as u32,
                        }
                    };
                    EntityData::Thruster { low: point("min_performance"), high: point("max_performance") }
                }
                "asteroid-collector" => {
                    let c = CollectorProto {
                        centre: Pos::new(0, -(n("collection_box_offset") * FX as f64) as i32),
                        reach: (n("collection_radius") * FX as f64) as u32,
                        arms: n("arm_count_base") as u32,
                        arm_speed: fx(v.get("arm_speed_base"), Q24) as u32,
                        slots,
                        arms_per_level: n("arm_count_quality_scaling") as u32,
                        arm_speed_per_level: fx(v.get("arm_speed_quality_scaling"), Q24) as u32,
                        slots_per_level: n("inventory_size_quality_increase") as u16,
                        usage: joules(v.get("passive_energy_usage")),
                        arm_usage: joules(v.get("arm_energy_usage")),
                        source: electric(v),
                    };
                    EntityData::Collector { c }
                }
                "rocket-silo" => {
                    silos.push((name.clone(), SiloProto {
                        parts: n("rocket_parts_required") as u32,
                        slots: root.get("rocket-silo-rocket").get("rocket-silo-rocket").get("inventory_size").int() as u16,
                        raise_ticks: 1200,
                        logistic: true,
                    }));
                    EntityData::Crafter { c: CrafterProto { categories: 1, speed: 1.0, fixed_recipe: RecipeId(0), module_slots: 4, source: electric(v), ..Default::default() } }
                }
                _ => EntityData::Inert {},
            };
            let rules = v.get("tile_buildability_rules").list().iter().map(|r| {
                let solid = r.get("required_tiles").get("layers").get("ground_tile").is();
                GroundRule { lo: at(r.get("area").at(0)), hi: at(r.get("area").at(1)), solid }
            });
            ground.push((name.clone(), rules.collect::<Vec<_>>()));
            let (w, h) = sizes(v);
            entities.push((name.clone(), EntityProto { w, h, kind: Default::default(), turns: true, solid: true, mask: 0, mined: vec![], fluid_boxes, group: 0, data }));
        }
    }
    p.entities = Table::new(entities).unwrap();
    let id = |n: &str| EntityProtoId(p.entities.find(n).unwrap() as u16);
    s.docks = docks.iter().map(|(n, d)| (id(n), *d)).collect();
    s.silos = silos.iter().map(|(n, d)| (id(n), *d)).collect();
    s.ground = ground.into_iter().filter(|g| !g.1.is_empty()).map(|(n, r)| (id(&n), r)).collect();

    // --- asteroids: chunks first, then by health, so that pieces are known ---
    let mut kinds: Vec<(i64, &String, &Json)> = root.get("asteroid-chunk").entries().iter().map(|(n, k)| (0, n, k)).collect();
    kinds.extend(root.get("asteroid").entries().iter().map(|(n, k)| (k.get("max_health").int(), n, k)));
    kinds.sort_by_key(|k| (k.0, k.1.clone()));
    let mut known: BTreeMap<&str, sp::KindId> = BTreeMap::new();
    for (health, name, k) in kinds {
        let mut pieces = vec![];
        for e in k.get("dying_trigger_effect").list() {
            let Some(&kind) = e.get("entity_name").str().or(e.get("asteroid_name").str()).and_then(|n| known.get(n)) else { continue };
            let spread = fx(e.get("offset_deviation").at(1).at(0), FX as f64) as u32;
            pieces.extend(e.get("offsets").list().iter().map(|o| Piece { kind, offset: at(o), spread }));
        }
        let half = fx(k.get("collision_box").at(1).at(0), FX as f64) as u32;
        known.insert(name, sp::KindId(s.asteroids.len() as u16));
        let (chunk, entity) = (p.asteroid_chunks.find(name), p.entity(name).filter(|_| health > 0));
        s.asteroids.push(AsteroidProto {
            chunk: chunk.map_or(AsteroidChunkId::NONE, |i| AsteroidChunkId(i as u16)),
            item: k.get("minable").get("result").str().and_then(|n| p.item(n)).unwrap_or_default(),
            entity: entity.unwrap_or_default(),
            damage: 0,
            damage_per_health: fx(k.get("damage_per_hp"), 65536.0) as u32,
            kind: sp::Kind { health: health as u32, half, pieces },
        });
    }

    // --- places and routes ---
    let point = |j: &Json| SpawnPoint {
        at: fx(j.get("distance"), Q32) as u64,
        rate: fx(j.get("probability"), Q32) as u64,
        speed: fx(j.get("speed"), Q24) as u32,
        arc: j.get("angle_when_stopped").num().map_or(65_536, |_| fx(j.get("angle_when_stopped"), 65_536.0) as u32),
    };
    let row = |kinds: &[&str], n: &str| kinds.iter().map(|k| root.get(k).get(n)).find(|j| !matches!(j, Json::Null)).unwrap().clone();
    let props = root.get("surface-property").entries();
    for (name, _) in p.locations.iter() {
        let v = row(&["planet", "space-location"], name);
        let trickle = v.get("asteroid_spawn_definitions").list().iter().map(|d| Spawn { kind: known[d.get("asteroid").str().unwrap()], points: vec![SpawnPoint { at: 0, ..point(d) }] });
        // In percent of the strength on the first planet's ground.
        let mut properties = vec![v.get("solar_power_in_space").num().map_or(1 << 16, |_| fx(v.get("solar_power_in_space"), 655.36))];
        properties.extend(props.iter().map(|(n, d)| match v.get("surface_properties").get(n).num() {
            Some(_) => fx(v.get("surface_properties").get(n), 1000.0),
            None => fx(d.get("default_value"), 1000.0),
        }));
        s.locations.push(sp::LocationSpec { pull: fx(v.get("gravity_pull"), Q32 / 60.0), properties, trickle: trickle.collect(), fly: v.get("fly_condition").is() });
    }
    let place = |n: &Json| sp::LocationId(p.locations.find(n.str().unwrap()).unwrap() as u16);
    for (name, _) in p.routes.iter() {
        let v = row(&["space-connection"], name);
        let spawns = v.get("asteroid_spawn_definitions").list().iter();
        let spawns = spawns.map(|d| Spawn { kind: known[d.get("asteroid").str().unwrap()], points: d.get("spawn_points").list().iter().map(point).collect() });
        s.routes.push(sp::RouteSpec { from: place(v.get("from")), to: place(v.get("to")), length: v.get("length").int() as u32, spawns: spawns.collect() });
    }
    p.space = s;
    p.index();
    p
}

// --- state ----------------------------------------------------------------------------------

struct Load {
    b: WorldBuilder,
    p: Arc<Prototypes>,
    lost: BTreeSet<String>,
}
impl Load {
    fn place(&self, j: &Json) -> sp::LocationId {
        j.str().map_or(sp::LocationId::NONE, |n| sp::LocationId(self.p.locations.find(n).unwrap() as u16))
    }
    fn key(&self, j: &Json) -> Key {
        assert!(matches!(j.get("quality").str(), None | Some("normal")), "only one quality in this test");
        Key::new(self.p.item(j.get("name").str().unwrap()).unwrap(), Q)
    }
    fn cond(&mut self, w: &Json) -> Option<Cond> {
        let ticks = w.get("ticks").int() as u32;
        let c = w.get("condition");
        let cmp = match c.get("comparator").str() {
            Some("<") | None => sp::Cmp::Lt,
            Some("≤") => sp::Cmp::Le,
            Some("=") => sp::Cmp::Eq,
            Some("≥") => sp::Cmp::Ge,
            Some(">") => sp::Cmp::Gt,
            Some(_) => sp::Cmp::Ne,
        };
        Some(match w.get("type").str().unwrap() {
            "time" => Cond::Time(ticks),
            "inactivity" => Cond::Inactivity(ticks),
            "all_requests_satisfied" => Cond::AllRequests,
            "passenger_present" => Cond::Passenger,
            "passenger_not_present" => Cond::NoPassenger,
            "item_count" => Cond::Items { key: self.key(c.get("first_signal")), cmp, count: c.get("constant").int() as i32 },
            other => {
                self.lost.insert(format!("condition {other}"));
                return None;
            }
        })
    }
    fn platform(&mut self, d: &Json, surface: SurfaceId, now: i64) -> sp::PlatformId {
        let sched = d.get("schedule");
        let mut records = vec![];
        for r in sched.get("records").list() {
            let mut wait = vec![];
            for w in r.get("wait_conditions").list() {
                wait.extend(self.cond(w).map(|cond| sp::Wait { or: w.get("compare_type").str() == Some("or"), cond }));
            }
            let base = sp::Record::new(self.place(r.get("station")), &wait);
            records.push(sp::Record { temporary: r.get("temporary").is(), by_interrupt: r.get("created_by_interrupt").is(), unload: r.get("allows_unloading").is(), ..base });
        }
        assert!(sched.get("interrupts").list().is_empty());
        let setup = PlatformSetup {
            surface,
            force: F,
            name: d.get("name").str().unwrap().into(),
            stage: sp::Stage::Built,
            place: sp::Place::At(self.place(d.get("location"))),
            paused: d.get("paused").is(),
            current: if records.is_empty() { 0 } else { sched.get("current").int() as u32 - 1 },
            schedule: PlatformSchedule { schedule: sp::Schedule { records, interrupts: vec![] }, ..Default::default() },
            history: sp::History {
                last: self.place(d.get("last_location")),
                trips: d.get("completed_trips").int() as u32,
                waited: sched.get("ticks_in_station").int() as u64,
                quiet: (now - sched.get("tick_of_last_activity").int()) as u64,
                damage: 0,
                leaving: d.get("state").str() == Some("waiting_for_departure"),
            },
        };
        let p = self.b.platform(&setup).unwrap();
        for a in d.get("asteroid_chunks").list() {
            let v = |i: usize| fx(a.get("movement").at(i), Q24) as i32;
            let chunk = AsteroidChunkId(self.p.asteroid_chunks.find(a.get("name").str().unwrap()).unwrap() as u16);
            let pos = Pos::new(a.get("position").get("x").int() as i32, a.get("position").get("y").int() as i32);
            assert!(self.b.asteroid(p, self.p.space.chunk_kind(chunk).unwrap(), pos, (v(0), v(1)), None).is_some());
        }
        if !d.get("ejected_items").list().is_empty() {
            self.lost.insert("ejected items".into());
        }
        p
    }

    fn surface(&mut self, dir: &Path, s: SurfaceId, up: Option<sp::PlatformId>) -> BTreeMap<String, u32> {
        let mut counts: BTreeMap<String, u32> = BTreeMap::new();
        let mut all = vec![];
        lines(dir.join("entities.jsonl"), |e| {
            let kinds = ["space-platform-hub", "cargo-landing-pad", "cargo-bay", "thruster", "asteroid-collector", "rocket-silo", "asteroid", "cargo-pod", "rocket-silo-rocket"];
            if kinds.contains(&e.get("type").str().unwrap()) {
                all.push(e);
            }
        });
        let mut placed: Vec<(EntityId, Json)> = vec![];
        for e in all {
            let kind = e.get("type").str().unwrap().to_string();
            *counts.entry(kind.clone()).or_default() += 1;
            let pos = Pos::new(e.get("x").int() as i32, e.get("y").int() as i32);
            let name = e.get("name").str().unwrap();
            if kind == "asteroid" {
                let k = self.p.space.asteroid_kind(self.p.entity(name).unwrap()).unwrap();
                // From format 3 on.
                let v = |i: usize| fx(e.get("movement").at(i), Q24) as i32;
                let health = e.get("health").num().map(|h| h as u32);
                assert!(self.b.asteroid(up.unwrap(), k, pos, (v(0), v(1)), health).is_some());
                if e.get("movement").list().is_empty() {
                    self.lost.insert("movement of larger asteroids (not in format 2)".into());
                }
                continue;
            }
            if matches!(&kind[..], "cargo-pod" | "rocket-silo-rocket") {
                // One on every rocket that stands ready; none is in flight.
                assert!(kind != "cargo-pod" || e.get("cargo_pod_state").str() == Some("awaiting_launch"));
                continue;
            }
            let info = EntityInfo { pos, proto: self.p.entity(name).unwrap(), surface: s, dir: Dir(e.get("dir").int() as u8), quality: Q, force: F };
            placed.push((self.b.entity(info).unwrap_or_else(|w| panic!("{kind} at {pos:?}: {w:?}")), e));
        }
        for (id, e) in &placed {
            for i in e.get("inventories").list() {
                let role = match i.get("name").str().unwrap() {
                    "hub_main" | "cargo_landing_pad_main" | "asteroid_collector_output" => role::MAIN,
                    "hub_trash" | "cargo_landing_pad_trash" | "rocket_silo_trash" => role::TRASH,
                    "rocket_silo_rocket" => role::CARGO,
                    _ => continue,
                };
                for slot in i.get("slots").list() {
                    let st = ItemStack { item: self.p.item(slot.at(1).str().unwrap()).unwrap(), quality: Q, count: slot.at(3).int() as u32 };
                    assert!(self.b.slot(*id, role, slot.at(0).int() as u16 - 1, st), "{} {role} {st:?}", e.get("name").str().unwrap());
                }
            }
            match e.get("type").str().unwrap() {
                "space-platform-hub" | "cargo-landing-pad" => {
                    let mut sections = vec![];
                    let points = e.get("logistic_points").list().iter().filter(|p| p.get("mode").str() == Some("requester"));
                    for sec in points.flat_map(|p| p.get("sections").list()) {
                        let requests = sec.get("filters").list().iter().filter(|f| f.get("min").int() > 0).map(|f| {
                            let min = f.get("minimum_delivery_count").int() as u32;
                            sp::Request { min, ..sp::Request::from_planet(self.key(f.get("value")), f.get("min").int() as u32, self.place(f.get("import_from"))) }
                        });
                        let multiplier = fx(sec.get("multiplier"), TIMES_ONE as f64) as u32;
                        sections.push(SpaceSection { active: sec.get("active").is(), multiplier, group: sec.get("group").str().unwrap_or("").into(), requests: requests.collect() });
                    }
                    assert!(self.b.space_requests(*id, sections));
                }
                "thruster" => {
                    for (b, f) in e.get("fluids").list().iter().enumerate() {
                        let fluid = FluidId(self.p.fluids.find(f.get("name").str().unwrap()).unwrap() as u16);
                        self.b.box_contents(*id, b, fluid, fx(f.get("amount"), FLUID_ONE as f64) as u64, 2500);
                    }
                }
                "rocket-silo" => {
                    let rocket = e.get("rocket_silo_status").str() == Some("rocket_ready");
                    self.b.silo(*id, SiloSetup { parts: e.get("rocket_parts").int() as u32, rocket, automatic: e.get("use_transitional_requests").is() });
                }
                _ => {}
            }
        }
        counts
    }
}

#[test]
fn the_exported_platforms_live() {
    let Some(path) = bundle() else { return eprintln!("skipped: no bundle") };
    let p = Arc::new(protos(&read(path.join("prototypes.json"))));
    assert_eq!((p.space.locations.len(), p.space.routes.len()), (p.locations.len(), p.routes.len()));
    let manifest = read(path.join("manifest.json"));
    let now = manifest.get("tick").int();
    let mut b = tp_sim::testing::builder(p.clone(), 1);
    let mut platforms = vec![];
    lines(path.join("platforms.jsonl"), |d| platforms.push(d));
    assert_eq!(platforms.len(), 7);
    let mut load = Load { p: p.clone(), lost: Default::default(), b: { b.auto_wires(false); b } };
    let folder = |s: &Json| path.join("surfaces").join(s.get("folder").str().unwrap());
    let mut ids = vec![];
    for s in manifest.get("surfaces").list() {
        let surface = load.b.surface(s.get("name").str().unwrap(), Pos::new(0, 0), Day::default());
        let up = platforms.iter().find(|d| d.get("surface").int() == s.get("index").int());
        let id = match up {
            Some(d) => {
                lines(folder(s).join("tiles.jsonl"), |t| {
                    let palette: Vec<TileId> = t.get("palette").list().iter().map(|n| p.tile(n.str().unwrap()).unwrap()).collect();
                    let tiles: Vec<TileId> = t.get("tiles").list().iter().map(|i| palette[i.int() as usize]).collect();
                    load.b.tiles(surface, t.get("cx").int() as i32, t.get("cy").int() as i32, &tiles);
                });
                let id = load.platform(d, surface, now);
                ids.push((id, d));
                Some(id)
            }
            None => {
                load.b.free_power(surface);
                assert!(load.b.planet(surface, load.place(s.get("planet"))));
                None
            }
        };
        let counts = load.surface(&folder(s), surface, id);
        eprintln!("{:<12} {counts:?}", s.get("name").str().unwrap());
    }
    let Load { b, lost, .. } = load;
    let (mut w, ignored) = b.finish_counted();
    assert_eq!(ignored, 0);
    w.tick();
    for (id, d) in &ids {
        let i = w.platform(*id).unwrap();
        let wanted = match d.get("state").str().unwrap() {
            "paused" => State::Paused,
            "waiting_at_station" => State::Waiting,
            // There are only traces of fuel in its tanks.
            "waiting_for_departure" => State::NoThrust,
            s => panic!("{s}"),
        };
        eprintln!(
            "{:<26} {:?} at {:?}, {} trips, mass {}, thrust {}, {} asteroids, {} stacks",
            i.name, i.view.state, i.view.place, i.view.trips, i.view.mass, i.thrust, w.space().asteroids(*id).count(),
            w.slots(i.hub, role::MAIN).unwrap().iter().filter(|s| s.count > 0).count()
        );
        assert_eq!(i.view.state, wanted, "{}", i.name);
        // Tiles and hub make up all of its weight.
        assert_eq!(i.view.mass as i64, d.get("weight").int(), "{}", i.name);
        assert_eq!(i.view.trips as i64, d.get("completed_trips").int());
    }
    let tasks: Vec<_> = w.entities().iter().filter_map(|(e, _)| w.silo_view(e)).collect();
    assert!(tasks.iter().all(|s| s.rocket == tp_sim::rocket::READY && s.parts == s.need));
    eprintln!("{} silos ready, {} told to bring something, {} demands", tasks.len(), tasks.iter().filter(|s| s.task.is_some()).count(), w.space().demands().count());
    eprintln!("no place here for: {lost:?}");

    let before = (w.stage_times().space_ticks, w.space().work());
    let mut events: BTreeMap<String, u32> = BTreeMap::new();
    for _ in 0..36_000 {
        w.tick();
        let mut ev = vec![];
        w.drain_events(&mut ev);
        for e in ev {
            *events.entry(format!("{e:?}").split(' ').next().unwrap().into()).or_default() += 1;
        }
    }
    eprintln!("in 36000 ticks: {events:?}, space stage at work in {}", w.stage_times().space_ticks - before.0);
    for i in w.platforms() {
        eprintln!("{:<26} {:?} at {:?}, {} of 4294967296 there, damage {}", i.name, i.view.state, i.view.place, i.progress, i.view.damage);
    }
    let copy = tp_sim::World::load(&w.save()).unwrap();
    assert_eq!(copy.checksum(), w.checksum());
}
