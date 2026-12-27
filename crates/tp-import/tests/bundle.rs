//! The reader against a small hand-written bundle (`tests/data/mini`, invented
//! names) and broken copies of it.

use std::path::{Path, PathBuf};
use tp_base::*;
use tp_import::bundle::*;
use tp_import::model::*;
use tp_import::sink::*;
use tp_import::{census, report};

fn mini() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/data/mini")
}

/// A copy of the mini bundle that can be damaged; removed when dropped.
struct Copy(PathBuf);
impl Copy {
    fn new(name: &str) -> Copy {
        fn copy(from: &Path, to: &Path) {
            std::fs::create_dir_all(to).unwrap();
            for e in std::fs::read_dir(from).unwrap().map(Result::unwrap) {
                let target = to.join(e.file_name());
                match e.file_type().unwrap().is_dir() {
                    true => copy(&e.path(), &target),
                    false => drop(std::fs::copy(e.path(), target).unwrap()),
                }
            }
        }
        let to = std::env::temp_dir().join(format!("tp-import-{name}-{}", std::process::id()));
        copy(&mini(), &to);
        Copy(to)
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
                assert_eq!((p.state, p.asteroid_chunks[0].movement.y), (Some(PlatformState::WaitingAtStation), -0.02));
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
