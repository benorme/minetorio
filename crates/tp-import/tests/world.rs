//! The world built from the mini bundle, state by state.

use std::path::Path;
use tp_base::*;
use tp_import::load::{build, Imported};
use tp_import::verify::verify;
use tp_import::Bundle;
use tp_sim::action::role;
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
    assert_eq!((s.live_total() + s.inert_total(), s.refused.len(), s.ignored, s.spilled), (57, 0, 0, 0), "{s}");
    for class in ["Belt", "Loader", "Inserter", "Crafter", "Drill", "Lab", "Chest", "Pole", "Source"] {
        assert!(s.live.contains_key(class), "no {class}: {s}");
    }
    for (what, n) in [("rails", 2), ("rail segments", 1), ("rail crossings", 1), ("trains", 1), ("logistic points", 1)] {
        assert_eq!(s.waiting[what], n, "{what}");
    }
    assert_eq!(s.items_waiting["space-platform-hub: hub_main"], 30);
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
    assert_eq!((ground.day().length, ground.day().phase), (25_000, 1 << 22));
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
    assert_eq!((oven.progress, oven.bonus_progress, oven.fuel_energy), (32768, 2500, 1_500_250_000));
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
