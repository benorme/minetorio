//! The reader against a small hand-written bundle (`tests/data/mini`, invented
//! names) and broken copies of it.

use std::path::{Path, PathBuf};
use tp_base::*;
use tp_import::bundle::*;
use tp_import::model::*;
use tp_import::names::LocationId;
use tp_import::sink::*;
use tp_import::{census, report};
use tp_sim::World;
use tp_space as sky;

fn mini() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/data/mini")
}

/// A copy of the mini bundle that can be damaged; removed when dropped.
struct Copy(PathBuf);
fn copy_tree(from: &Path, to: &Path) {
    std::fs::create_dir_all(to).unwrap();
    for e in std::fs::read_dir(from).unwrap().map(Result::unwrap) {
        let target = to.join(e.file_name());
        match e.file_type().unwrap().is_dir() {
            true => copy_tree(&e.path(), &target),
            false => drop(std::fs::copy(e.path(), target).unwrap()),
        }
    }
}
impl Copy {
    fn new(name: &str) -> Copy {
        let to = std::env::temp_dir().join(format!("tp-import-{name}-{}", std::process::id()));
        copy_tree(&mini(), &to);
        Copy(to)
    }
    /// The mini bundle as format 3 would write it: the files of
    /// `tests/data/mini-3` and the new fields.
    fn third(name: &str) -> Copy {
        let c = Copy::new(name);
        copy_tree(&mini().with_file_name("mini-3"), &c.0);
        c.edit("manifest.json", r#""format": 2"#, r#""format": 3, "map_settings": {
            "pollution": {"enabled": true, "min_to_show_per_chunk": 5}, "enemy_evolution": {"time_factor": 0.5},
            "enemy_expansion": {"building_coefficient": 0.1}, "unit_group": {"max_unit_group_size": 9}}"#);
        c.edit("manifest.json", r#""folder": "1-meadow""#, r#""folder": "1-meadow", "unit_groups": 1"#);
        c.edit("prototypes.json", "{", r#"{"asteroid": {"boulder": {"max_health": 20, "damage_per_hp": 3, "collision_box": [[-1, -1], [1, 1]]}}, "cargo-pod": {"seed": {"inventory_size": 6}}, "unit-spawner": {"mound": {}},"#);
        c.edit(ENTITIES, r#""type":"unit","#, r#""type":"unit","creature":{"group":500,"moving_state":"moving","command":{"type":"group","group":500,"use_group_distraction":true}},"#);
        c.edit(ENTITIES, r#""rocket_parts":3,"#, r#""rocket_parts":3,"silo":{"parts_required":8,"launch_ready":false,"pod":163},"#);
        c.edit("forces.jsonl", r#""evolution":0.5,"#, r#""evolution":0.5,"evolution_by_time":0.25,"evolution_by_pollution":0.75,"evolution_by_killing_spawners":0,"#);
        // Between two places.
        c.edit("platforms.jsonl", r#""state":"paused","paused":true,"speed":0,"#, r#""state":"on_the_path","paused":false,"speed":0.25,"connection":"meadow-shoal","distance":0.3333333333333333,"#);
        c.edit("platforms.jsonl", r#""location":"meadow","last_location":"far-shoal","#, r#""last_location":"meadow","#);
        c.edit("platforms.jsonl", r#"{"station":"far-shoal"}]"#, concat!(r#"{"station":"far-shoal","wait_conditions":[{"type":"all_requests_satisfied"},{"type":"circuit","compare_type":"or","#,
            r#""condition":{"first_signal":{"type":"virtual","name":"mark-a"},"comparator":">","constant":4}}]}],"interrupts":[{"name":"short of pegs","conditions":[{"type":"item_count","#,
            r#""condition":{"first_signal":{"name":"zinc-peg"},"comparator":"<","constant":9}}],"targets":[{"station":"meadow","temporary":true}]}]"#));
        c.edit("platforms.jsonl", r#""completed_trips""#, r#""travel":{"target_record":1,"target":"far-shoal","acceleration_without_thrust":-0.001,"connection_length":900,"from_start":300,"direction":1,"next_location":"far-shoal","remaining":600},"completed_trips""#);
        // Before the ones without a number.
        c.edit(ENTITIES, "\n{\"name\"", concat!("\n", r#"{"id":163,"name":"seed","type":"cargo-pod","x":2560,"y":2560,"force":"crew"}"#, "\n{\"name\""));
        c.edit(BARGE, r#""cargo_hatches":[{"owner":60"#, concat!(r#""logistic_points":[{"member":0,"mode":"requester","enabled":true,"sections":[{"index":1,"type":0,"active":true,"multiplier":1,"#,
            r#""filters":[{"value":{"name":"zinc-peg","type":"item","quality":"normal","comparator":"="},"min":40,"max":80,"minimum_delivery_count":20,"import_from":"meadow"}]}]}],"cargo_hatches":[{"owner":60"#));
        let barge = c.0.join(BARGE);
        let more = r#"{"id":162,"name":"boulder","type":"asteroid","x":5000,"y":-7000,"movement":[0.01,0.125]}"#.to_string() + "\n";
        std::fs::write(&barge, std::fs::read_to_string(&barge).unwrap() + &more).unwrap();
        c
    }
    /// Replace the first `from` in a file.
    fn edit(&self, file: &str, from: &str, to: &str) {
        let path = self.0.join(file);
        let text = std::fs::read_to_string(&path).unwrap();
        assert!(text.contains(from), "{from:?} is not in {file}");
        std::fs::write(path, text.replacen(from, to, 1)).unwrap();
    }
    fn check(&self) -> report::Report {
        report::check(&Bundle::open(&self.0).unwrap(), OnBadLine::Continue).unwrap()
    }
}
impl Drop for Copy {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}
const BARGE: &str = "surfaces/3-barge/entities.jsonl";
const ENTITIES: &str = "surfaces/1-meadow/entities.jsonl";

/// Runs `f` on the entity with a unit number (or the n-th without, from 1000).
fn with_entity(bundle: &Bundle, id: u64, mut f: impl FnMut(&Entity<'_>)) {
    let (mut found, mut unnumbered) = (0, 999);
    bundle
        .read(OnBadLine::Stop, &mut |_: &At<'_>, r: &Record<'_>| {
            if let Record::Entity(e) = r {
                unnumbered += e.id.is_none() as u64;
                if e.id.unwrap_or(unnumbered) == id {
                    found += 1;
                    f(e);
                }
            }
            Ok(())
        })
        .unwrap();
    assert_eq!(found, 1, "entity {id}");
}

#[test]
fn mini_bundle_is_clean_and_matches_its_census() {
    let b = Bundle::open(mini()).unwrap();
    let r = report::check(&b, OnBadLine::Stop).unwrap();
    assert!(r.is_clean(), "{r}");
    assert!(r.references > 40);
    assert_eq!((r.records["entity: tree"], r.records["tile chunk"], r.records["fluid pool"]), (2, 6, 2));
    let c = census::compare(&b).unwrap();
    assert!(c.differences.is_empty() && c.lines > 100, "{c:?}");
}

#[test]
fn records_arrive_in_the_promised_order() {
    let b = Bundle::open(mini()).unwrap();
    let mut order: Vec<(u32, u8)> = Vec::new();
    b.read(OnBadLine::Stop, &mut |at: &At<'_>, r: &Record<'_>| {
        let kind = match r {
            Record::Surface(_) => 0,
            Record::Tiles(_) => 1,
            Record::Ore(_) => 2,
            Record::Entity(_) => 3,
            Record::FluidSegment(_) => 4,
            Record::RailSegment(_) => 5,
            Record::RailCrossing(_) => 6,
            Record::Force(_) => 7,
            Record::Train(_) => 8,
            Record::LogisticNetwork(_) => 9,
            Record::CircuitNetwork(_) => 10,
            Record::ElectricNetwork(_) => 11,
            Record::Platform(_) => 12,
            Record::Player(_) => 13,
            _ => panic!("not in a format 2 bundle"),
        };
        order.push((at.surface.map_or(u32::MAX, |s| s.index), kind));
        Ok(())
    })
    .unwrap();
    assert!(order.is_sorted());
    order.dedup();
    assert_eq!(order.len(), 7 + 3 + 7);
}

#[test]
fn belts_inserters_and_machines() {
    let b = Bundle::open(mini()).unwrap();
    let n = &b.names;
    let item = |s: &str| n.protos.item(s).unwrap();
    let (normal, fine) = (n.protos.quality("normal").unwrap(), n.protos.quality("fine").unwrap());
    with_entity(&b, 1, |e| {
        assert_eq!((e.pos, e.dir, e.quality), (Pos::new(128, 128), Dir::E, normal));
        assert_eq!(n.forces.name(e.force.0 as u16), "crew");
        let Class::Belt(c) = &e.class else { panic!() };
        // Absent lists are empty.
        assert!(c.lines[1].items.is_empty() && c.lines[0].input_lines.is_empty());
        let rows: Vec<_> = c.lines[0].items.iter().map(|r| (r.lead, r.item, r.quality, r.count)).collect();
        assert_eq!(rows[..2], [(10, item("zinc-peg"), normal, 1), (74, item("zinc-peg"), fine, 2)]);
        assert_eq!(c.lines[0].items[2].extra.as_ref().unwrap().ammo, Some(7));
        assert_eq!((c.lines[0].output_lines[0].unit, c.lines[0].output_lines[0].line), (5, 5));
    });
    with_entity(&b, 7, |e| {
        let Class::Inserter(c) = &e.class else { panic!() };
        assert_eq!((c.pickup_target, c.held_stack.as_ref().unwrap().count), (Some(Ref::Unit(1)), 3));
        // One filter written as an object, one as a plain name.
        let items: Vec<_> = e.filters.iter().map(|f| (f.slot, matches!(f.what, FilterTarget::Item(_)))).collect();
        assert_eq!(items, [(1, true), (3, true)]);
        assert_eq!(e.filters[1].comparator, None);
        let cb = e.body.as_ref().unwrap().control_behavior.as_ref().unwrap();
        let c = cb.circuit_condition.as_ref().unwrap();
        assert_eq!((c.comparator, c.constant, c.fulfilled), (Some(Comparator::Ge), Some(5), false));
        assert!(matches!(c.first_signal.unwrap().id, SignalId::Virtual(_)));
        let nets = cb.input_networks.as_ref().unwrap();
        assert!(nets.red && !nets.green && cb.circuit_enable_disable);
    });
    with_entity(&b, 8, |e| {
        let Class::Crafter(c) = &e.class else { panic!() };
        // A whole number is fine where fractions are expected.
        assert_eq!((c.crafting_speed, c.crafting_progress), (Some(2.0), Some(0.5)));
        let body = e.body.as_ref().unwrap();
        // An empty inventory still appears, with its size.
        assert_eq!((body.inventories[1].size, body.inventories[1].slots.len()), (1, 0));
    });
    with_entity(&b, 13, |e| {
        let Class::Drill(c) = &e.class else { panic!() };
        let ore = n.protos.entity("soft-ore").unwrap();
        assert_eq!(c.mining_target, Some(Ref::At { proto: ore, pos: Pos::new(2944, 1152) }));
        assert!(matches!(e.filters[0].what, FilterTarget::Ore(o) if o == ore));
    });
    with_entity(&b, 41, |e| {
        let Class::Turret(c) = &e.class else { panic!() };
        assert_eq!((c.damage_dealt, e.health), (Some(1.25e20), Some(12.5)));
    });
}

#[test]
fn rows_with_extras_empty_slots_and_escapes() {
    let b = Bundle::open(mini()).unwrap();
    with_entity(&b, 11, |e| {
        let inv = &e.body.as_ref().unwrap().inventories[0];
        assert_eq!((inv.bar, inv.filters[0].slot), (Some(9), 2));
        let x = inv.slots[1].extra.as_ref().unwrap();
        assert_eq!(x.label.as_deref(), Some("spare \"kit\""));
        assert_eq!(x.tags.unwrap().0.get(), r#"{"any":[1,{"x":2}]}"#);
        assert_eq!(x.grid.as_ref().unwrap().equipment[0].energy, 50.5);
    });
    with_entity(&b, 12, |e| {
        let point = &e.body.as_ref().unwrap().logistic_points[0];
        let slots = &point.sections[0].filters;
        // `{}` holds the place of an empty slot.
        assert_eq!((slots.len(), slots[0].value.is_none(), slots[1].min), (2, true, Some(40)));
        assert_eq!((point.sections[0].kind, point.sections[0].multiplier), (Some(SectionKind::Manual), 1.5));
        assert_eq!(point.filters[0].max_count, Some(90));
    });
    with_entity(&b, 30, |e| {
        let Class::Combinator { params: Some(p), .. } = &e.class else { panic!() };
        assert_eq!((p.conditions.len(), p.conditions[1].compare_type), (2, Some(Join::Or)));
        assert_eq!(p.conditions[1].comparator, Some(Comparator::Le));
        assert!(p.outputs[0].copy_count_from_input);
    });
}

#[test]
fn rails_markers_and_things_without_a_number() {
    let b = Bundle::open(mini()).unwrap();
    let n = &b.names;
    with_entity(&b, 33, |e| {
        let Class::Rail(r) = &e.class else { panic!() };
        let l = &r.rail_links[0];
        assert_eq!((l.end, l.turn, l.to, l.to_end), (RailEnd::Front, Turn::Straight, Ref::Unit(34), RailEnd::Back));
        let end = &r.rail_ends[1];
        assert_eq!((r.length, end.y, end.dir, end.layer, r.rail_segment), (Some(512), 5120, 8, RailLayer::Ground, Some(33)));
    });
    with_entity(&b, 37, |e| {
        let Class::TrainStop(s) = &e.class else { panic!() };
        // A bare number, named through defines.json.
        assert_eq!((s.connected_rail_direction, s.trains_limit), (Some(RailEnd::Front), Some(2)));
        assert_eq!(e.body.as_ref().unwrap().backer_name.as_deref(), Some("Peg yard"));
        let on = s.stop_on.as_ref().unwrap();
        assert_eq!((on.rail, on.towards, on.offset), (Some(Ref::Unit(33)), Some(RailEnd::Front), 256));
    });
    with_entity(&b, 28, |e| {
        let Class::Robot(r) = &e.class else { panic!() };
        assert_eq!(r.robot_order_queue[0].kind, Some(RobotOrderKind::Deliver));
        assert_eq!(e.body.as_ref().unwrap().orientation, Some(12345));
    });
    with_entity(&b, 53, |e| {
        let Class::Ghost(g) = &e.class else { panic!() };
        assert!(matches!(g.of, Some(GhostOf::Entity(p)) if p == n.protos.entity("hopper").unwrap()));
    });
    with_entity(&b, 52, |e| assert!(matches!(e.class, Class::Other) && e.body.is_some()));
    with_entity(&b, 1000, |e| {
        let Class::Ghost(g) = &e.class else { panic!() };
        assert!(matches!(g.of, Some(GhostOf::Tile(t)) if t == n.protos.tile("slab").unwrap()));
    });
    with_entity(&b, 1002, |e| {
        assert!(matches!(e.class, Class::Scenery { tree_stage: Some(1), .. }) && e.to_be_deconstructed);
        // No force written means the neutral one.
        assert_eq!((n.forces.name(e.force.0 as u16), e.body.is_none()), ("neutral", true));
    });
    with_entity(&b, 61, |e| assert!(matches!(e.filters[0].what, FilterTarget::AsteroidChunk(_))));
}

#[test]
fn ground_ore_and_global_files() {
    let b = Bundle::open(mini()).unwrap();
    let n = &b.names;
    let mut seen = 0;
    b.read(OnBadLine::Stop, &mut |_: &At<'_>, r: &Record<'_>| {
        match r {
            Record::Tiles(t) if t.pollution > 0.0 => {
                let tile = |s: &str| n.protos.tile(s).unwrap();
                assert_eq!((t.tiles.len(), t.tiles[0], t.tiles[33]), (1024, tile("loam"), tile("pond")));
                assert_eq!((&t.hidden[..], &t.double_hidden[..]), (&[(40, tile("loam"))][..], &[(40, tile("pond"))][..]));
            }
            Record::Ore(o) => {
                let all: Vec<_> = o.resources.iter().flat_map(|r| &r.1).map(|o| (o.amount, o.initial)).collect();
                assert_eq!(all, [(3000, Some(9000)), (500, None), (20, None)]);
            }
            Record::Force(f) if f.index == 1 => {
                assert_eq!(n.technologies.name(f.current_research.0), "wider-pegs-2");
                assert_eq!((f.technologies.len(), f.technologies[1].1.saved_progress), (2, 0.5));
                // Sorted by index, whatever the order on disk.
                assert_eq!(f.surfaces.iter().map(|s| s.0).collect::<Vec<_>>(), [1, 3]);
            }
            Record::Train(t) => {
                let s = t.schedule.as_ref().unwrap();
                assert_eq!((s.records[0].wait_conditions[1].ticks, s.interrupts.len()), (Some(300), 1));
                assert_eq!((t.state, t.front_end.as_ref().unwrap().layer), (Some(TrainState::WaitStation), Some(RailLayer::Ground)));
            }
            Record::LogisticNetwork(l) => assert_eq!((l.contents[1].count, l.reserved[0].count), (-2, 2)),
            Record::Platform(p) => {
                assert_eq!((p.state, p.asteroid_chunks[0].movement.y), (Some(PlatformState::Paused), -0.02));
            }
            _ => return Ok(()),
        }
        seen += 1;
        Ok(())
    })
    .unwrap();
    assert_eq!(seen, 6);
}

#[test]
fn a_broken_line_names_its_file_and_number() {
    let c = Copy::new("broken");
    c.edit(ENTITIES, r#""id":3,"#, r#""id":,"#);
    let b = Bundle::open(&c.0).unwrap();
    let e = b.read(OnBadLine::Stop, &mut Mapper(&mut Discard::default())).unwrap_err().to_string();
    assert!(e.contains("entities.jsonl:3: ") && e.contains("column"), "{e}");
    // Asked to go on, it reads the rest and lists the line.
    let r = c.check();
    assert_eq!((r.log.bad_line_count, r.log.bad_lines[0].1), (1, 3));
    assert_eq!((r.records["entity: tree"], r.records["entity: underground-belt"]), (2, 1));
    assert_eq!(r.anomalies.count("belt_neighbours points at a missing entity"), 1);
}

#[test]
fn drift_is_counted_never_fatal() {
    let c = Copy::new("drift");
    c.edit(ENTITIES, r#""tree_stage":3"#, r#""tree_stage":3,"moss":{"deep":[1]}"#);
    c.edit(ENTITIES, r#""belt_shape":"straight""#, r#""belt_shape":"spiral""#);
    c.edit(ENTITIES, r#""status":"working""#, r#""status":"dreaming""#);
    c.edit(ENTITIES, r#""name":"wax-log""#, r#""name":"wax-dog""#);
    c.edit(ENTITIES, r#""lab_packs""#, r#""kills":2,"lab_packs""#);
    let r = c.check();
    let d = &r.log.drift;
    let one = |m: &tp_import::de::Counts, k: (&'static str, &str)| m.get(&(k.0, k.1.to_string())) == Some(&1);
    assert!(one(&d.unknown_fields, ("RawEntity", "moss")), "{r}");
    assert!(one(&d.unknown_values, ("BeltShape", "spiral")) && one(&d.unknown_values, ("entity status", "dreaming")));
    assert!(one(&d.unresolved, ("item", "wax-dog")) && one(&d.uncarried, ("kills", "lab")), "{r}");
    assert_eq!(r.log.bad_line_count, 0);
}

#[test]
fn contradictions_are_found() {
    let c = Copy::new("contradictions");
    c.edit(ENTITIES, r#"[140,"tin-shot""#, r#"[300,"tin-shot""#);
    c.edit(ENTITIES, r#""output_lines":[[5,5]"#, r#""output_lines":[[5,9]"#);
    c.edit(ENTITIES, r#""outputs":[3]"#, r#""outputs":[3333]"#);
    c.edit(ENTITIES, r#""segment":90"#, r#""segment":95"#);
    c.edit(ENTITIES, r#""x":2688,"y":384"#, r#""x":2432,"y":384"#);
    c.edit("trains.jsonl", "[38,39]", "[38]");
    let a = c.check().anomalies;
    for what in [
        "item beyond the end of its line",
        "belt line points at a missing line",
        "belt_neighbours points at a missing entity",
        "fluid pool does not exist",
        "electric-pole on the same tile as logistic-container",
        "train and its carriages disagree",
    ] {
        assert_eq!(a.count(what), 1, "{what}: {a:?}");
    }
}

#[test]
fn a_changed_count_shows_in_the_census() {
    let c = Copy::new("census");
    c.edit("census.json", r#""hopper": 1"#, r#""hopper": 2"#);
    let d = census::compare(&Bundle::open(&c.0).unwrap()).unwrap().differences;
    assert_eq!(d, ["surfaces / meadow / entities_by_name / hopper: expected 2, read 1"]);
}

#[test]
fn bad_documents_are_errors() {
    let c = Copy::new("documents");
    c.edit("manifest.json", r#""format": 2"#, r#""format": 1"#);
    assert!(Bundle::open(&c.0).err().unwrap().to_string().contains("format 1"));
    let c = Copy::new("tiles");
    c.edit("surfaces/1-meadow/tiles.jsonl", r#""tiles":[0,"#, r#""tiles":["#);
    let r = c.check();
    assert!(r.log.bad_lines[0].2.contains("1023 tiles"), "{r}");
    assert!(matches!(Bundle::open("/nowhere"), Err(ImportError::Io { .. })));
}

#[test]
fn everything_reaches_the_sink() {
    let b = Bundle::open(mini()).unwrap();
    let mut sink = Discard { trace: Some(Vec::new()), ..Default::default() };
    b.read(OnBadLine::Stop, &mut Mapper(&mut sink)).unwrap();
    let calls = sink.trace.unwrap();
    let count = |start: &str| calls.iter().filter(|c| c.starts_with(start)).count();
    assert_eq!((sink.placed, count("ground "), count("ore "), count("fluid_pool ")), (67, 6, 3, 2));
    // The exit piece of a tunnel has two lines of its own, the entry all four.
    assert_eq!((count("belt_line 3 "), count("belt_line 4 "), count("belt_line 5 ")), (4, 2, 8));
    assert_eq!((count("belt_item 1 "), count("belt_item 3 3 0 ")), (3, 1));
    // Both ends of a wire report it.
    assert_eq!((count("wire "), count("combinator "), count("train_stop 37 \"Peg yard\"")), (8, 2, 1));
    // Pool members say which pool; only loose storages carry an amount.
    assert_eq!((count("fluid_member 23 1 90"), count("fluid 23 "), count("fluid 9 1 ")), (1, 0, 1));
    let has = |start: &str, part: &str| calls.iter().any(|c| c.starts_with(start) && c.contains(part));
    assert!(has("fluid 9 1 ", &format!("amount: {}", 12 * 65536 + 32768)));
    assert!(has("energy 7 ", "1000500000") && has("burning 8 ", " 1500250000"));
    assert!(has("crafter 8 ", &format!("progress: {}", 1u64 << 31)));
    // Out of the two seconds this ore takes.
    assert!(calls.iter().any(|c| c.starts_with("drill 13 ") && c.ends_with(&format!("{} {}", 3u64 << 30, 1u64 << 30))));
    assert_eq!((count("rail_segment "), count("rail_crossing ")), (2, 1));
}

#[test]
fn format_3_is_clean_and_its_contradictions_are_found() {
    let c = Copy::third("third");
    let r = c.check();
    assert!(r.is_clean(), "{r}");
    for kind in ["unit group", "cargo pod", "requests by location", "combat data", "space data", "map rules"] {
        assert_eq!(r.records[kind], 1, "{kind}");
    }
    c.edit("surfaces/1-meadow/unit_groups.jsonl", r#""members":[45]"#, r#""members":[41]"#);
    c.edit("forces.jsonl", r#""evolution_by_time":0.25"#, r#""evolution_by_time":2.25"#);
    c.edit("combat.json", r#""percent":0.25"#, r#""percent":25"#);
    c.edit("manifest.json", r#""unit_groups": 1"#, r#""unit_groups": 2"#);
    c.edit("manifest.json", r#""folder": "3-barge""#, r#""folder": "3-barge", "pollution": 8"#);
    c.edit("pods.jsonl", r#""origin":10"#, r#""origin":1010"#);
    c.edit("space.json", r#""length":900"#, r#""length":0"#);
    let a = c.check().anomalies;
    for what in [
        "creatures and their group disagree",
        "evolution does not follow from its parts",
        "resistance above 1",
        "unit groups differ from the manifest's count",
        "pollution differs from the manifest's total",
        "cargo pod origin points at a missing entity",
        "space connection without two ends or length",
    ] {
        assert_eq!(a.count(what), 1, "{what}: {a:?}");
    }
    // They are part of the format, so a missing one is an error.
    std::fs::remove_file(c.0.join("space.json")).unwrap();
    let e = Bundle::open(&c.0).unwrap().read(OnBadLine::Stop, &mut Mapper(&mut Discard::default())).unwrap_err();
    assert!(matches!(e, ImportError::Io { .. }));
}

#[test]
fn format_3_records() {
    let c = Copy::third("records");
    let b = Bundle::open(&c.0).unwrap();
    let n = &b.names;
    let (beetle, shot) = (n.protos.entity("beetle").unwrap(), n.protos.item("tin-shot").unwrap());
    let mut seen = 0;
    b.read(OnBadLine::Stop, &mut |_: &At<'_>, r: &Record<'_>| {
        match r {
            Record::UnitGroup(g) => {
                assert_eq!((g.state, &g.members[..]), (Some(GroupState::Gathering), &[Ref::Unit(45)][..]));
                let all = g.command.as_ref().unwrap();
                // Its kind of combination is a bare number.
                assert_eq!(all.structure_type, Some(CompoundKind::Or));
                assert_eq!((all.kind, all.commands.len()), (Some(CommandKind::Compound), 2));
                assert_eq!((all.commands[0].target, all.commands[0].distraction), (Some(Ref::Unit(42)), Some(Distraction::ByDamage)));
                assert_eq!((all.commands[1].destination, all.commands[1].radius), (Some(Pos::new(100, -200)), Some(3.0)));
            }
            Record::Pod(p) => {
                let to = p.destination.as_ref().unwrap();
                assert_eq!((p.in_flight, p.origin, to.kind, to.space_platform), (true, Some(Ref::Unit(10)), Some(CargoGoal::Platform), Some(1)));
                assert_eq!((p.contents[0].count, p.procession_tick), (25, 40));
            }
            Record::Requests(r) => {
                let meadow = Origin::Location(LocationId(n.locations.find("meadow").unwrap()));
                assert_eq!(r.from.iter().map(|f| f.0).collect::<Vec<_>>(), [Origin::Any, meadow]);
                assert_eq!((r.from[1].1[0].max, r.from[0].1[0].min), (Some(80.0), Some(0.0)));
            }
            Record::Combat(c) => {
                let e = &c.entities.iter().find(|e| e.0 == beetle).unwrap().1;
                assert_eq!((e.max_health, e.resistances[0].1.percent, e.attack.as_ref().unwrap().cooldown), (40.0, 0.25, 30.0));
                assert_eq!((e.damage[0].amount, e.damage[0].per), (6.0, Some(DamagePer::Hit)));
                let nest = &c.entities.iter().find(|e| !e.1.result_units.is_empty()).unwrap().1;
                let row = &nest.result_units[0];
                assert_eq!((row.unit, row.weights[1].weight, nest.spawning_cooldown.as_ref().unwrap().evolved), (beetle, 0.25, 120.0));
                assert_eq!(nest.absorptions_per_second[0].1.absolute, 3.0);
                assert_eq!((c.items[0].0, c.items[0].1.magazine_size), (shot, Some(10.0)));
                let spark = &c.effects[0].1;
                assert_eq!((spark.kind.as_str(), spark.number("initial_lifetime"), spark.number("speed")), ("fire", Some(45.0), None));
            }
            Record::Space(m) => {
                let route = &m.connections[0].1;
                assert!(matches!(route.asteroids[0].what, Drifting::Chunk(c) if c.is_some()));
                assert_eq!((route.length, route.asteroids[0].points[1].distance), (900.0, 0.9));
                let far = m.locations.iter().find(|l| n.locations.name(l.0 .0) == "far-shoal").unwrap();
                assert_eq!(far.1.asteroids[0].what, Drifting::Asteroid(n.protos.entity("boulder").unwrap()));
                assert_eq!((far.1.kind, far.1.asteroids[0].points.len()), (Some(LocationKind::Plain), 1));
            }
            Record::Rules(r) => {
                assert_eq!(r.pollution.as_ref().unwrap().min_to_show_per_chunk, 5.0);
                assert_eq!(r.unit_group.as_ref().unwrap().max_unit_group_size, 9.0);
            }
            _ => return Ok(()),
        }
        seen += 1;
        Ok(())
    })
    .unwrap();
    assert_eq!(seen, 6);
}

#[test]
fn format_3_reaches_the_sink_and_the_summary() {
    let c = Copy::third("sink");
    let b = Bundle::open(&c.0).unwrap();
    let mut sink = Discard { trace: Some(Vec::new()), ..Default::default() };
    b.read(OnBadLine::Stop, &mut Mapper(&mut sink)).unwrap();
    let calls = sink.trace.unwrap();
    let at = |start: &str| {
        let found: Vec<usize> = (0..calls.len()).filter(|i| calls[*i].starts_with(start)).collect();
        assert_eq!(found.len(), 1, "{start}");
        found[0]
    };
    assert!(at("creature 45 ") < at("special 45 ") && at("movement 162 ") < at("special 162 "));
    assert!(at("crafter 10 ") < at("silo 10 ") && at("special 45 ") < at("unit_group "));
    assert!(calls[at("movement 162 ")].contains("0.125") && at("platform ") < at("travel 1 "));
    for call in ["pod ", "location_requests ", "combat ", "space ", "rules "] {
        at(call);
    }
    let i = tp_import::load::build(&b).unwrap();
    // The fighting (see `combat.rs`) and the space travel are in the world.
    for what in [
        "creatures in a group", "creature groups", "combat numbers: entities", "surfaces with evolution, per force", "silos not ready to launch",
        "cargo pods in flight", "velocities of combat robots", "platforms between two places", "requests by location", "space map: connections",
    ] {
        assert_eq!(i.summary.waiting.get(what), None, "{what}: {}", i.summary);
    }
    let v = tp_import::verify::verify(&b, &i).unwrap();
    assert!(v.different.0.is_empty(), "{v}");
}

#[test]
fn a_platform_under_way_a_pod_and_an_asteroid_carry_on() {
    let c = Copy::third("space");
    let b = Bundle::open(&c.0).unwrap();
    let n = &b.names;
    let mut i = tp_import::load::build(&b).unwrap();
    let (hub, silo) = (i.entity(60).unwrap(), i.entity(10).unwrap());
    let normal = n.protos.quality("normal").unwrap();
    let pegs = sky::Key::new(n.protos.item("zinc-peg").unwrap(), normal);
    let place = |name: &str| sky::LocationId(n.locations.find(name).unwrap() as u16);

    let w = &i.world;
    let p = w.platforms().next().unwrap();
    let id = p.view.id;
    assert_eq!((p.name, p.hub, p.view.mass, p.view.trips, p.view.last), ("Barge", hub, 41_000, 2, place("meadow")));
    let sky::Place::On { pos, speed, forward, .. } = p.view.place else { panic!("{:?}", p.view) };
    assert_eq!((pos >> 32, speed, forward, p.ahead), (300, 1 << 30, true, place("far-shoal")));
    let s = w.platform_schedule(id).unwrap();
    let wait = &s.schedule.records[0].wait;
    assert!(matches!((wait[0].cond, wait[1].cond, wait[1].or), (sky::Cond::AllRequests, sky::Cond::Circuit(0), true)), "{wait:?}");
    let few = &s.schedule.interrupts[0];
    assert_eq!((&s.names[few.tag as usize][..], few.targets[0].to, few.targets[0].temporary), ("short of pegs", place("meadow"), true));
    assert_eq!(few.when[0].cond, sky::Cond::Items { key: pegs, cmp: sky::Cmp::Lt, count: 9 });
    let asks = &w.dock_view(hub).unwrap().sections[0].requests[0];
    assert_eq!((asks.key, asks.count, asks.min, asks.from), (pegs, 40, 20, place("meadow")));
    let boulder = w.space().asteroids(id).find(|a| a.health > 0).unwrap();
    assert_eq!((boulder.pos, boulder.velocity, boulder.health), (Pos::new(5000, -7000), (167_772, 2_097_152), 20));
    let v = w.silo_view(silo).unwrap();
    assert_eq!((v.parts, v.need, v.rocket, v.location), (3, 8, tp_sim::rocket::NONE, place("meadow")));
    let (pod, ends) = w.pods().next().unwrap();
    assert_eq!((ends, w.pod_cargo(pod.id)), ([silo, hub], &[(pegs, 25)][..]));

    // The formula is that of the bundle, so without thrust it slows down.
    let held = |w: &World| w.slots(hub, 0).unwrap().iter().filter(|s| s.item == pegs.item()).map(|s| s.count).sum::<u32>();
    assert_eq!(held(&i.world), 30);
    let mut again = World::load(&i.world.save()).unwrap();
    for _ in 0..n.protos.space.tuning.pod_up {
        i.world.tick();
        again.tick();
    }
    assert_eq!(i.world.checksum(), again.checksum());
    let p = i.world.platforms().next().unwrap();
    let sky::Place::On { pos: now, speed: slower, .. } = p.view.place else { panic!("{:?}", p.view) };
    assert!(now > pos && slower < speed, "{:?}", p.view);
    assert_eq!((held(&i.world), i.world.pods().count()), (55, 0));
}

#[test]
fn trees_and_cliffs_stand_as_they_stood() {
    let c = Copy::new("cliff");
    let b = Bundle::open(&c.0).unwrap();
    let mut i = tp_import::load::build(&b).unwrap();
    let ways: Vec<_> = i.world.cliffs().map(|(id, way)| (i.world.entities().info(id).unwrap().pos, tp_sim::view::shape::CLIFF[way as usize - 1])).collect();
    assert_eq!(ways, [(Pos::new(7680, 1536), "west-to-east")]);
    let subjects = ["cliffs, the way they run", "trees, rocks and cliffs, each in its place"];
    let v = tp_import::verify::verify(&b, &i).unwrap();
    for s in subjects {
        assert_eq!((v.different.count(s), v.same.contains_key(s)), (0, true), "{v}");
    }
    // One that is gone is noticed.
    let id = i.world.cliffs().next().unwrap().0;
    let kind = tp_sim::action::ActionKind::Mine { entity: id };
    i.world.push_action(tp_sim::action::Action { tick: i.world.now(), player: PlayerId(0), seq: 1 << 20, kind }).unwrap();
    i.world.tick();
    let v = tp_import::verify::verify(&b, &i).unwrap();
    assert_eq!(subjects.map(|s| v.different.count(s)), [1, 1], "{v}");
    // A way that nobody knows is reported and not guessed at.
    c.edit(ENTITIES, "west-to-east", "west-to-west");
    let i = tp_import::load::build(&Bundle::open(&c.0).unwrap()).unwrap();
    assert_eq!((i.world.cliffs().count(), i.summary.waiting["cliffs that run a way unknown here"]), (0, 1));
}
