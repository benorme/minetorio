//! The world built from the mini bundle, state by state.

use std::path::Path;
use tp_base::*;
use tp_import::load::{build, Imported};
use tp_import::verify::verify;
use tp_import::Bundle;
use tp_sim::action::role;
use tp_sim::rail_sched::{TrainRecord, WaitCond, WaitFor};
use tp_sim::proto::{EntityData, TechEffect};
use tp_sim::{Class, CrafterState, World};

fn open() -> Bundle {
    Bundle::open(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/data/mini")).unwrap()
}
fn slots(i: &Imported, unit: u64, r: u8) -> Vec<(ItemId, u32)> {
    i.world.slots(i.entity(unit).unwrap(), r).unwrap().iter().map(|s| (s.item, s.count)).collect()
}

#[test]
fn everything_is_placed_and_agrees_with_the_bundle() {
    let b = open();
    let i = build(&b).unwrap();
    let s = &i.summary;
    assert_eq!((s.live_total() + s.inert_total(), s.refused.len(), s.ignored, s.spilled), (67, 0, 0, 0), "{s}");
    for class in ["Belt", "Loader", "Inserter", "Crafter", "Drill", "Lab", "Chest", "Pole", "Source", "Roboport", "Ghost", "Robot in flight", "Collector", "Track", "RailSignal", "TrainStop", "Stock"] {
        assert!(s.live.contains_key(class), "no {class}: {s}");
    }
    let v = verify(&b, &i).unwrap();
    assert!(v.different.0.is_empty(), "{v}");
}

#[test]
fn ground_ore_day_and_forces() {
    let b = open();
    let i = build(&b).unwrap();
    let (w, p) = (&i.world, &b.names.protos);
    let ground = w.surface(SurfaceId(0)).unwrap();
    assert_eq!((ground.tile(0, 0), ground.tile(1, 1)), (p.tile("loam").unwrap(), p.tile("pond").unwrap()));
    assert_eq!(ground.ore(11, 4), Some((p.resource("soft-ore").unwrap(), 500)));
    // What a well began with says how far it can fall.
    assert_eq!((ground.ore(20, 20).unwrap().1, ground.well(20, 20), ground.well(11, 4)), (3000, Some(9000), None));
    assert_eq!((ground.day().length, ground.day().phase), (21_000, 1 << 22));
    // Its own times, and beside them those of a surface nobody has touched.
    let (own, new) = (ground.day(), p.extra.day);
    assert_eq!([new.dusk, new.evening, new.morning, new.dawn], [1 << 21, 1 << 22, 3 << 22, 7 << 21]);
    assert!(own.dusk > new.dusk && own.dawn < new.dawn);
    assert_eq!(w.surface_info(SurfaceId(0)), Some(("meadow", Pos::new(256, 0))));
    // The platform's sun stands still.
    assert_eq!(w.surface(SurfaceId(1)).unwrap().day().length, 0);

    let f = w.force(ForceId(0)).unwrap();
    let (line, plain) = (p.tech("wider-pegs-2").unwrap(), p.tech("better-pegs").unwrap());
    assert_eq!((f.name.as_str(), f.bonuses.hand, f.current), ("crew", 2, line));
    // Level 3 is next and level 2 the first of its line: one is done. The next
    // costs 100 * (3 - 1) units and is three quarters through.
    assert_eq!((f.levels[plain.idx()], f.levels[line.idx()], f.done[line.idx()]), (1, 1, 150 * 10_000));
    assert_eq!(f.bonuses.recipe(p.recipe("melt").unwrap()), 1000);
    assert!(f.queue.is_empty());
    // One brings something that is there or not, the other only more of the same.
    assert!(p.techs[plain.idx()].opens() && !p.techs[line.idx()].opens());
    let new = w.fresh(true);
    let g = new.force(ForceId(0)).unwrap();
    assert_eq!((g.levels[plain.idx()], g.levels[line.idx()], g.done[line.idx()], g.bonuses.hand), (1, 0, 0, 1));
}

#[test]
fn machines_resume_where_they_were() {
    let b = open();
    let i = build(&b).unwrap();
    let (w, p) = (&i.world, &b.names.protos);
    let item = |n: &str| p.item(n).unwrap();
    let view = |unit| w.crafter_view(i.entity(unit).unwrap()).unwrap();
    let oven = view(8);
    assert_eq!((oven.state, oven.recipe, oven.cycles), (CrafterState::Crafting, p.recipe("melt").unwrap(), 12));
    // To within the rounding of a tick's work.
    assert!(oven.progress.abs_diff(32768) <= 1 && oven.bonus_progress.abs_diff(2500) <= 1);
    assert_eq!(oven.fuel_energy, 1_500_250_000);
    assert_eq!(slots(&i, 8, role::FUEL), [(item("ember-rod"), 4)]);
    // The bundle lists the bench's stock in another order than its recipe.
    assert_eq!(slots(&i, 9, role::INPUT), [(item("zinc-peg"), 7), (item("wax-log"), 3)]);
    assert_eq!(slots(&i, 9, role::OUTPUT), [(item("tin-shot"), 2)]);
    assert!(view(9).progress.abs_diff(16384) <= 1);
    assert_eq!(slots(&i, 14, role::INPUT), [(item("red-vial"), 6)]);
    let hopper = i.entity(11).unwrap();
    assert_eq!((w.bar(hopper, role::MAIN), w.filter(hopper, role::MAIN, 1)), (Some(8), item("tin-shot")));
    assert_eq!(slots(&i, 11, role::MAIN)[0], (item("tin-shot"), 20));
    let digger = w.drill_view(i.entity(13).unwrap()).unwrap();
    assert_eq!((digger.progress, digger.bonus_progress), (49152, 2500));
    assert_eq!(w.accumulator_charge(i.entity(18).unwrap()), Some(5_000_000_000_000));
    let mast = i.entity(15).unwrap();
    // The other mast, and the breaker.
    assert_eq!(w.wires(mast).collect::<Vec<_>>(), [16, 40].map(|u| i.entity(u).unwrap()));
}

#[test]
fn arms_and_belts_keep_their_loads() {
    let b = open();
    let i = build(&b).unwrap();
    let (w, p) = (&i.world, &b.names.protos);
    let arm = i.entity(7).unwrap();
    let pose = w.arm(arm).unwrap();
    assert_eq!((pose.held.item, pose.held.count), (p.item("zinc-peg").unwrap(), 3));
    assert_eq!(w.arm_targets(arm), Some([i.entity(1).unwrap(), i.entity(8).unwrap()]));
    assert_eq!((w.filter(arm, 0, 0), w.filter(arm, 0, 2)), (p.item("zinc-peg").unwrap(), p.item("wax-log").unwrap()));
    let net = w.belt_net(SurfaceId(0)).unwrap();
    let line = |unit: u64, k: u8| net.line_of(i.entity(unit).unwrap(), k).unwrap();
    // Belt, belt, tunnel, buried run, exit, and into the fork.
    let hops = [(1, 0), (2, 0), (3, 0), (3, 2), (4, 0), (5, 0)];
    for h in hops.windows(2) {
        assert_eq!(net.line_target(line(h[0].0, h[0].1)).map(|t| t.0), Some(line(h[1].0, h[1].1)), "{h:?}");
    }
    assert_eq!(net.line_desc(line(3, 2)).len, 512);
    assert!(w.is_exit(i.entity(4).unwrap()) && !w.is_exit(i.entity(3).unwrap()));
    assert_eq!(net.stats().items, 4);
}

#[test]
fn it_runs_and_survives_saving() {
    let b = open();
    let mut one = build(&b).unwrap().world;
    let mut two = World::load(&one.save()).unwrap();
    for _ in 0..600 {
        one.tick();
        two.tick();
    }
    assert_eq!(one.checksum(), two.checksum());
    assert!(one.stats().made(b.names.protos.item("wax-log").unwrap()) > 0);
    let of = |c: Class| one.entities().iter().filter(|e| one.entities().locate(e.0).is_some_and(|l| l.0 == c)).count();
    assert_eq!((of(Class::Belt), of(Class::Pole)), (5, 2));
}

#[test]
fn robots_chests_and_ghosts() {
    let b = open();
    let i = build(&b).unwrap();
    let (w, p) = (&i.world, &b.names.protos);
    let item = |n: &str| p.item(n).unwrap();
    let id = |unit| i.entity(unit).unwrap();
    let port = w.roboport_view(id(27)).unwrap();
    assert_eq!((port.docked, port.logistic_radius, port.construction_radius), ([3, 2], 25 * 256, 55 * 256));
    assert_eq!(slots(&i, 27, role::MAIN)[1], (item("darning-kit"), 6));
    let EntityData::Roboport { r } = &p.entities[p.entity("perch").unwrap().idx()].data else { panic!() };
    assert_eq!((&r.kits[..], r.pads.len(), r.connection_radius), (&[item("darning-kit")][..], 2, 50 * 256));

    // One network, with the two in the air.
    let nets: Vec<_> = w.logistic_networks().collect();
    assert_eq!((nets.len(), nets[0].logistic.total, nets[0].construction.total), (1, 4, 3));
    let asker = w.logistic_chest(id(12)).unwrap();
    assert_eq!((asker.network, asker.rules.from_buffers, asker.sections.len()), (nets[0].id, true, 1));
    let s = &asker.sections[0];
    let f = s.filters[0];
    assert_eq!((s.group.as_str(), s.multiplier, f.item, f.min, f.max), ("pegs", 3 << 15, item("zinc-peg"), 40, 60));
    assert_eq!(slots(&i, 12, role::TRASH)[1], (item("tin-shot"), 5));
    assert_eq!(w.logistic_chest(id(55)).unwrap().filter, (item("tin-shot"), p.quality("normal").unwrap()));
    assert_eq!(w.robots_due(id(12), item("zinc-peg"), p.quality("normal").unwrap()), (0, 4));
    let ghost = w.ghost(i.ghosts[0].1).unwrap();
    assert_eq!((i.ghosts[0].0, ghost.item, ghost.info.proto), (53, item("hopper"), p.entity("hopper").unwrap()));
    let t = &p.techs[p.tech("better-pegs").unwrap().idx()].effects;
    assert!(t.contains(&TechEffect::RobotSpeed { bp: 5000 }) && t.contains(&TechEffect::RobotCargo { add: 1 }));

    let mut w = i.world;
    let hoppers = |w: &World| w.entities().iter().filter(|e| e.1.proto == p.entity("hopper").unwrap()).count();
    assert_eq!(hoppers(&w), 1);
    (0..3000).for_each(|_| w.tick());
    w.robots().audit();
    // Built what was planned; brought what was asked for and there; cleared
    // the trash into the chest that keeps it.
    let held = |unit: u64, r| w.slots(i.units[i.units.binary_search_by_key(&unit, |u| u.0).unwrap()].1, r).unwrap().iter().map(|s| s.count).sum::<u32>();
    assert_eq!((hoppers(&w), w.ghosts_in(SurfaceId(0), tp_sim::surface::TileRect { x0: 0, y0: 0, w: 64, h: 64 }).len()), (2, 0));
    assert_eq!((held(12, role::MAIN), held(56, role::MAIN)), (44, 0));
    assert_eq!((held(12, role::TRASH), held(55, role::MAIN)), (0, 5));
}

#[test]
fn a_train_at_its_stop() {
    let b = open();
    let i = build(&b).unwrap();
    let (w, p) = (&i.world, &b.names.protos);
    let id = |unit| i.entity(unit).unwrap();
    let normal = p.quality("normal").unwrap();
    let r = w.rail_stats(SurfaceId(0));
    assert_eq!((r.pieces, r.signals, r.stops, r.trains), (10, 2, 1, 1));
    let stop = w.stop_view(id(37)).unwrap();
    assert_eq!((stop.name, stop.limit, stop.priority, stop.rail, stop.trains), ("Peg yard", 2, 50, Some((id(33), 0)), 1));
    let t = w.train_view(id(39)).unwrap();
    assert_eq!((t.cars, t.stop, t.current, t.manual), (&[id(38), id(39)][..], id(37), 0, false));
    assert_eq!((w.carriage(id(38)).unwrap().pos, w.carriage(id(39)).unwrap().pos), (Pos::new(256, 5632), Pos::new(256, 7424)));
    let s = w.train_schedule(id(38)).unwrap();
    assert_eq!(s.records[0], TrainRecord::stop("Peg yard", vec![WaitFor::and(WaitCond::Full {}), WaitFor::or(WaitCond::Inactivity { ticks: 300 })]));
    let few = WaitCond::Items { item: p.item("ember-rod").unwrap(), quality: normal, cmp: 0, count: 2 };
    assert_eq!((s.interrupts[0].name.as_str(), &s.interrupts[0].when[..]), ("low fuel", &[WaitFor::and(few)][..]));
    assert_eq!(slots(&i, 39, role::MAIN)[1], (p.item("zinc-peg").unwrap(), 30));
    assert_eq!((w.bar(id(39), role::MAIN), slots(&i, 38, role::FUEL)[0].1), (Some(20), 3));
    assert_eq!(w.engine_fuel(id(38)), Some((p.item("ember-rod").unwrap(), 1_500_000_000_000)));
    assert_eq!((p.rail.pass_stop, p.rail.train_at_signal_per_tick_q16), (1234, 1 << 14));
    assert_eq!(p.rail.fuels, [(p.item("ember-rod").unwrap(), (81920, 73728))]);
}
