//! Every logistic network of a real export, if one is at hand: set `TP_BUNDLE`
//! to its folder or keep it under `local/export/` of this checkout or one
//! around it. Only roboports, logistic chests, robots and their ghosts are
//! placed. Run with `--nocapture` for the report.

#[path = "common/json.rs"]
mod json;
use json::Json;
use std::collections::BTreeMap;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tp_base::*;
use tp_logi::{Mode, State};
use tp_sim::action::role;
use tp_sim::proto::*;
use tp_sim::robots::{NO_MAX, TIMES_ONE};
use tp_sim::*;

fn bundle() -> Option<PathBuf> {
    if let Some(p) = std::env::var_os("TP_BUNDLE") {
        return Some(p.into());
    }
    let here = Path::new(env!("CARGO_MANIFEST_DIR"));
    let dirs = here.ancestors().filter_map(|a| std::fs::read_dir(a.join("local/export")).ok());
    let mut all: Vec<PathBuf> = dirs.flatten().flatten().map(|e| e.path()).filter(|p| p.join("logistics.jsonl").exists()).collect();
    all.sort();
    all.into_iter().next()
}
fn read(p: PathBuf) -> Json {
    Json::parse(&std::fs::read_to_string(p).expect("a readable file"))
}
fn lines(p: PathBuf, mut f: impl FnMut(&str)) {
    BufReader::new(std::fs::File::open(p).expect("a readable file")).lines().for_each(|l| f(&l.expect("a line")));
}

fn units(v: &Json) -> i32 {
    f2i(v.num().unwrap_or(0.0) * FX as f64) as i32
}
fn energy(v: &Json) -> u64 {
    v.str().and_then(parse_energy).unwrap_or(0)
}

fn protos(root: &Json) -> Prototypes {
    let mut items: Vec<(String, ItemProto)> = vec![];
    for (_, kind) in root.entries() {
        for (name, v) in kind.entries().iter().filter(|(_, v)| v.get("stack_size").num().is_some()) {
            items.push((name.clone(), ItemProto { stack_size: v.get("stack_size").int().max(1) as u32, ..Default::default() }));
        }
    }
    items.sort_by(|a, b| a.0.cmp(&b.0));
    items.dedup_by(|a, b| a.0 == b.0);
    let electric = EnergySource { kind: source::ELECTRIC, ..Default::default() };
    let mut entities = vec![];
    let mut trash = vec![];
    for kind in ["roboport", "logistic-container", "logistic-robot", "construction-robot"] {
        for (name, v) in root.get(kind).entries() {
            let n = |k: &str, or: f64| v.get(k).num().unwrap_or(or);
            let data = match kind {
                "roboport" => {
                    let reach = |k: &str, or: i32| if v.get(k).num().is_some() { units(v.get(k)) } else { or };
                    let logistic_radius = units(v.get("logistics_radius"));
                    EntityData::Roboport { r: RoboportProto {
                        logistic_radius,
                        connection_radius: reach("logistics_connection_distance", logistic_radius),
                        construction_radius: units(v.get("construction_radius")),
                        approach: units(v.get("charge_approach_distance")) as u32,
                        usage: energy(v.get("energy_usage")),
                        charge_rate: energy(v.get("charging_energy")),
                        pads: v.get("charging_offsets").list().iter().map(|p| Pos::new(units(p.at(0)), units(p.at(1)))).collect(),
                        robot_slots: n("robot_slots_count", 0.0) as u16,
                        material_slots: n("material_slots_count", 0.0) as u16,
                        kits: vec![],
                        source: electric,
                    } }
                }
                "logistic-container" => {
                    trash.push((name.clone(), n("trash_inventory_size", 0.0) as u16));
                    let logistic = match v.get("logistic_mode").str() {
                        Some("passive-provider") => 1,
                        Some("active-provider") => 2,
                        Some("storage") => 3,
                        Some("buffer") => 4,
                        Some("requester") => 5,
                        other => panic!("{other:?}"),
                    };
                    EntityData::Chest { slots: n("inventory_size", 0.0) as u16, logistic }
                }
                _ => EntityData::Robot { r: RobotProto {
                    construction: kind == "construction-robot",
                    speed: n("speed", 0.0),
                    max_speed: n("max_speed", 0.0),
                    max_energy: energy(v.get("max_energy")),
                    energy_per_tick: energy(v.get("energy_per_tick")),
                    energy_per_tile: energy(v.get("energy_per_move")),
                    slow: n("speed_multiplier_when_out_of_energy", 0.0),
                    min_to_charge: n("min_to_charge", 0.2),
                    max_to_charge: n("max_to_charge", 0.95),
                    payload: n("max_payload_size", 1.0) as u32,
                    max_payload: n("max_payload_size_after_bonus", 0.0) as u32,
                } },
            };
            let b = v.get("collision_box");
            let edge = |i: usize| (b.at(1).at(i).num().unwrap_or(0.5) - b.at(0).at(i).num().unwrap_or(-0.5)).ceil().max(1.0) as u8;
            let e = EntityProto { w: edge(0), h: edge(1), solid: true, mask: 0, mined: vec![], fluid_boxes: vec![], group: 0, data, kind: Default::default(), turns: Default::default() };
            entities.push((name.clone(), e));
        }
    }
    let mut p = Prototypes::default();
    p.entities = Table::new(entities).unwrap();
    for (name, item) in &mut items {
        if let Some(e) = p.entity(name) {
            item.places = e;
        }
    }
    p.items = Table::new(items).unwrap();
    p.trash_slots = trash.into_iter().map(|(n, k)| (p.entity(&n).unwrap(), k)).collect();
    let quality = |(n, v): &(String, Json)| (n.clone(), QualityProto { level: v.get("level").int() as u32, power: BP + 3000 * v.get("level").int() as i32, ..Default::default() });
    p.qualities = Table::new(root.get("quality").entries().iter().map(quality).collect()).unwrap();
    p.index();
    p
}

#[test]
fn every_network_of_the_export() {
    let Some(dir) = bundle() else {
        eprintln!("no export here: skipped");
        return;
    };
    let p = Arc::new(protos(&read(dir.join("prototypes.json"))));
    let kinds = read(dir.join("defines.json"));
    let order = |n: &str| kinds.get("robot_order_type").get(n).int();
    let (pickup, deliver, construct) = (order("pickup"), order("deliver"), order("construct"));
    let mut b = tp_sim::testing::builder(p.clone(), 1);
    lines(dir.join("forces.jsonl"), |l| {
        let f = Json::parse(l);
        if f.get("name").str() == Some("player") {
            let to = &mut b.force(tp_sim::testing::PLAYER).bonuses;
            to.robot_speed = f2i(f.get("worker_robots_speed_modifier").num().unwrap_or(0.0) * BP as f64) as i32;
            to.robot_cargo = f.get("worker_robots_storage_bonus").int() as u32;
        }
    });

    let quality = |v: &Json| p.quality(v.str().unwrap_or("normal")).expect("a known quality");
    let stack = |name: &Json, q: &Json, n: i64| {
        let item = name.str().and_then(|n| p.item(n)).unwrap_or(ItemId::NONE);
        ItemStack { item, quality: quality(q), count: n as u32 }
    };
    let row = |r: &Json| stack(r.at(1), r.at(2), r.at(3).int());
    let mut surfaces: Vec<(i64, PathBuf)> = std::fs::read_dir(dir.join("surfaces")).unwrap().flatten()
        .map(|e| (e.file_name().to_string_lossy().split('-').next().unwrap().parse().unwrap(), e.path()))
        .collect();
    surfaces.sort();
    let mut ids: BTreeMap<i64, EntityId> = BTreeMap::new();
    let (mut flying, mut ghosts, mut other) = (vec![], BTreeMap::new(), BTreeMap::<String, u32>::new());
    let (mut docked, mut unpowered) = (0, 0);
    for (_, path) in &surfaces {
        let s = b.surface("", Pos::new(0, 0), Day::default());
        // Those without power are placed before there is any, and stay out of
        // every network as they do in the game.
        let mut dark = vec![];
        lines(path.join("entities.jsonl"), |l| {
            if l.contains("\"logistic_cell\"") && l.contains("\"no_power\"") {
                dark.push(l.to_string());
            }
        });
        unpowered += dark.len();
        let mut one = |l: &str, b: &mut WorldBuilder| {
            if !["roboport", "logistic-container", "-robot\"", "entity-ghost"].iter().any(|w| l.contains(w)) {
                return;
            }
            let e = Json::parse(l);
            let pos = Pos::new(e.get("x").int() as i32, e.get("y").int() as i32);
            let info = |name: &Json| {
                let proto = p.entity(name.str()?)?;
                Some(EntityInfo { pos, proto, surface: s, dir: Dir(e.get("dir").int() as u8), quality: quality(e.get("quality")), force: tp_sim::testing::PLAYER })
            };
            let id = e.get("id").int();
            let inventory = |n: &str| e.get("inventories").list().iter().find(|i| i.get("name").str() == Some(n)).cloned().unwrap_or(Json::Null);
            match e.get("type").str().unwrap() {
                "logistic-robot" | "construction-robot" => flying.push((s, pos, e)),
                "entity-ghost" => match info(e.get("ghost_name")).map(|i| b.ghost(i)) {
                    Some(g) => drop(ghosts.insert(id, g.unwrap())),
                    None => *other.entry("ghost of something else".into()).or_default() += 1,
                },
                "roboport" => {
                    let x = b.entity(info(e.get("name")).unwrap()).unwrap();
                    ids.insert(id, x);
                    for r in inventory("roboport_robot").get("slots").list() {
                        b.docked_robots(x, row(r), None);
                        docked += row(r).count;
                    }
                    for r in inventory("roboport_material").get("slots").list() {
                        b.slot(x, role::MAIN, r.at(0).int() as u16 - 1, row(r));
                    }
                }
                "logistic-container" => {
                    let x = b.entity(info(e.get("name")).unwrap()).unwrap();
                    ids.insert(id, x);
                    for (name, r) in [("chest", role::MAIN), ("logistic_container_trash", role::TRASH)] {
                        let i = inventory(name);
                        i.get("slots").list().iter().for_each(|q| assert!(b.slot(x, r, q.at(0).int() as u16 - 1, row(q))));
                        if i.get("bar").num().is_some() {
                            b.bar(x, r, i.get("bar").int() as u16 - 1);
                        }
                    }
                    for f in e.get("filters").list() {
                        let v = f.at(1);
                        let name = if v.str().is_some() { v } else { v.get("name") };
                        let q = v.get("quality").str().map(|_| quality(v.get("quality")));
                        assert!(b.storage_filter(x, name.str().and_then(|n| p.item(n)).unwrap(), q));
                    }
                    let point = e.get("logistic_points").list().iter().find(|q| q.get("member").int() == 0).cloned().unwrap_or(Json::Null);
                    if !matches!(point.get("mode").str(), Some("requester" | "buffer")) {
                        return;
                    }
                    let filter = |f: &Json| {
                        let v = f.get("value");
                        let item = v.get("name").str().and_then(|n| p.item(n))?;
                        let max = f.get("max").num().map_or(NO_MAX, |m| m as u32);
                        Some(RequestFilter { item, quality: quality(v.get("quality")), min: f.get("min").int() as u32, max })
                    };
                    let sections = point.get("sections").list().iter().map(|s| RequestSection {
                        active: s.get("active").is(),
                        multiplier: f2i(s.get("multiplier").num().unwrap_or(1.0) * TIMES_ONE as f64 + 0.5) as u32,
                        group: s.get("group").str().unwrap_or("").into(),
                        filters: s.get("filters").list().iter().filter_map(filter).collect(),
                    });
                    let rules = RequestRules {
                        from_buffers: e.get("request_from_buffers").is(),
                        exact: point.get("exact").is(),
                        trash_unrequested: point.get("trash_not_requested").is(),
                    };
                    assert!(b.requests(x, sections.collect(), rules));
                }
                kind => *other.entry(kind.into()).or_default() += 1,
            }
        };
        dark.iter().for_each(|l| one(l, &mut b));
        b.free_power(s);
        lines(path.join("entities.jsonl"), |l| {
            if !(l.contains("\"logistic_cell\"") && l.contains("\"no_power\"")) {
                one(l, &mut b);
            }
        });
    }
    let find = |v: &Json| ids.get(&v.int()).copied().unwrap_or(EntityId::NONE);
    let mut with_task = 0;
    for (surface, pos, e) in &flying {
        let orders = e.get("robot_order_queue").list();
        let is = |i: usize, k: i64| orders.get(i).is_some_and(|o| o.get("type").num() == Some(k as f64));
        let first = |k: &str| orders.first().map_or(&Json::Null, |o| o.get(k)).clone();
        let what = first("target_item");
        let task = if is(0, pickup) && is(1, deliver) {
            let st = stack(what.get("name"), what.get("quality"), first("target_count").int());
            RobotTask::Fetch { from: find(&first("target")), to: find(orders[1].get("target")), stack: st }
        } else if is(0, deliver) {
            RobotTask::Bring { to: find(&first("target")) }
        } else if is(0, construct) && ghosts.contains_key(&first("target").int()) {
            RobotTask::Build { from: None, ghost: ghosts[&first("target").int()] }
        } else {
            RobotTask::Home
        };
        with_task += (task != RobotTask::Home) as u32;
        let cargo = e.get("inventories").list().iter().find(|i| i.get("name").str() == Some("robot_cargo"));
        let cargo = cargo.and_then(|i| i.get("slots").list().first()).map_or(ItemStack::EMPTY, row);
        b.robot(RobotSetup {
            surface: *surface,
            force: tp_sim::testing::PLAYER,
            item: e.get("name").str().and_then(|n| p.item(n)).unwrap(),
            quality: quality(e.get("quality")),
            pos: *pos,
            energy: f2i(e.get("energy").num().unwrap_or(0.0) * 1e6).max(0) as u64,
            cargo,
            task,
        });
    }
    assert_eq!(b.ignored, 0);
    let t0 = std::time::Instant::now();
    let mut w = b.finish();
    println!("finish: {} ms; left out: {other:?}", t0.elapsed().as_millis());

    // The game's networks are ours, robot for robot.
    let mut seen = vec![];
    let mut cells = 0;
    lines(dir.join("logistics.jsonl"), |l| {
        let n = Json::parse(l);
        let mut ours: Vec<_> = n.get("cells").list().iter().map(|c| w.logistic_network_of(find(c)).expect("powered")).collect();
        cells += ours.len();
        ours.sort_unstable();
        ours.dedup();
        assert_eq!(ours.len(), 1, "one network falls apart");
        let v = w.logistic_networks().find(|v| v.id == ours[0]).unwrap();
        let want = |k: &str| n.get(k).int() as u32;
        println!(
            "network {}: {} roboports, {} + {} robots, {} + {} in the export, {} items with supply or demand",
            n.get("id").int(), v.roboports, v.logistic.total, v.construction.total,
            want("all_logistic_robots"), want("all_construction_robots"), w.network_items(v.id).len()
        );
        assert_eq!((v.logistic.total, v.construction.total), (want("all_logistic_robots"), want("all_construction_robots")));
        assert_eq!(v.roboports as usize, n.get("cells").list().len());
        seen.push(ours[0]);
    });
    seen.sort_unstable();
    seen.dedup();
    assert_eq!(seen.len(), w.logistic_networks().count());

    let mut modes = [0; 5];
    for v in w.entities().iter().filter_map(|(id, _)| w.logistic_chest(id)) {
        modes[v.mode as usize] += 1;
    }
    let names = [Mode::Active, Mode::Storage, Mode::Buffer, Mode::Passive, Mode::Requester];
    println!("{} networks, {cells} roboports and {unpowered} without power, points {:?}", seen.len(), names.map(|m| (m, modes[m as usize])));
    let states = |w: &World| {
        let mut m = BTreeMap::<String, u32>::new();
        w.robots().robots().for_each(|v| *m.entry(format!("{:?}", v.state)).or_default() += 1);
        m
    };
    let s = states(&w);
    println!("{docked} docked, {} in flight of which {with_task} with a task; at the start {s:?}", flying.len());
    assert_eq!(s["Docked"], docked);

    let mut ns = vec![];
    w.set_timing(true);
    let before = w.robots().work();
    for _ in 0..1200 {
        let t = w.stage_times().ns[Stage::Robots as usize];
        w.tick();
        ns.push(w.stage_times().ns[Stage::Robots as usize] - t);
    }
    w.robots().audit();
    ns.sort_unstable();
    let done = w.robots().work();
    println!(
        "1200 ticks: robot stage {} ns median, {} ns worst; {} assignments; then {:?}",
        ns[600], ns[1199], done.assignments - before.assignments, states(&w)
    );
    assert_eq!(w.robots().robots().filter(|v| v.state == State::Dead).count(), 0);
    let copy = World::load(&w.save()).unwrap();
    assert_eq!(copy.checksum(), w.checksum());
}
