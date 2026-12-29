//! Building straight over what stands there: who may take whose place, and what the new one has
//! of the old one's. The original's own answers for every pair are held against ours in
//! `tp-import/tests/together.rs`.

use std::collections::BTreeMap;
use tp_base::*;
use tp_sim::action::*;
use tp_sim::crafter::CrafterState;
use tp_sim::proto::{ItemProto, Table};
use tp_sim::surface::TileRect;
use tp_sim::testing::{self, Driver};
use tp_sim::World;

const S: SurfaceId = SurfaceId(0);

type Pile = BTreeMap<(ItemId, QualityId), i64>;

/// Everything there is, wherever it lies.
fn census(w: &World) -> Pile {
    let mut m = Pile::new();
    let mut add = |s: ItemStack| {
        if s.count > 0 {
            *m.entry((s.item, s.quality)).or_default() += s.count as i64;
        }
    };
    for (id, i) in w.entities().iter() {
        for p in &w.protos().entities[i.proto.idx()].mined {
            add(ItemStack { item: p.item, quality: i.quality, count: p.min });
        }
        for r in [role::MAIN, role::INPUT, role::OUTPUT, role::FUEL, role::MODULES, role::BURNT, role::TRASH] {
            w.slots(id, r).unwrap_or(&[]).iter().for_each(|s| add(s.stack()));
        }
        if let Some(a) = w.arm(id) {
            add(a.held);
        }
        // What the craft under way has used comes back if the machine is taken down.
        if let Some(v) = w.crafter_view(id).filter(|v| matches!(v.state, CrafterState::Crafting | CrafterState::OutputFull)) {
            for g in &w.protos().recipes[v.recipe.idx()].ingredients {
                add(ItemStack { item: g.item, quality: v.quality, count: g.count });
            }
        }
    }
    let all = TileRect { x0: -32, y0: -32, w: 64, h: 64 };
    w.visit_belt_items(S, all, |i| add(ItemStack { item: i.payload.item(), quality: i.payload.quality(), count: i.payload.count() as u32 }));
    w.loose_items().for_each(|l| add(l.stack));
    w.lying().for_each(|l| add(l.2));
    m
}

fn given(d: &mut Driver) -> Pile {
    let mut m = Pile::new();
    for e in d.events() {
        match e {
            Event::GiveItems { stack, .. } => *m.entry((stack.item, stack.quality)).or_default() += stack.count as i64,
            Event::ActionRejected { reason, .. } => panic!("{reason:?}"),
            Event::ItemSpilled { .. } => panic!("{e:?}"),
            _ => {}
        }
    }
    m
}

fn driver() -> Driver {
    let mut d = Driver::powered(testing::grouped(testing::protos()));
    d.run(1);
    d
}
fn free() -> Driver {
    let mut d = driver();
    testing::free_power(&mut d.world, S);
    d
}

/// A bit of everything into whatever takes it, and things on every belt.
fn fill(d: &mut Driver, e: EntityId, n: u32) {
    let name = d.world.protos().entities.name(d.world.entities().info(e).unwrap().proto.idx()).to_string();
    if name.starts_with("bench") {
        d.recipe(e, "press-ratchet");
        d.run(1);
        d.put(e, role::INPUT, "plate-blank", 5);
        d.put(e, role::MODULES, "tuner-swift", 1 + n % 4);
    } else if name.starts_with("slat") {
        // An item on every lane, at places that change with `n`.
        let ash = d.world.protos().item("ash").unwrap();
        testing::strew(&mut d.world, e, ash, n);
    } else if name.starts_with("claw") {
        let one = d.stack("glow-bead", 1);
        testing::hold(&mut d.world, e, one);
    } else {
        d.put(e, role::MAIN, "ash", 130 + 77 * n);
        d.put(e, role::INPUT, "murk-lump", 3);
        d.put(e, role::FUEL, "murk-lump", 2);
    }
}

/// Whoever builds over something gets back what does not go over, and not one item more or less.
#[test]
fn nothing_is_lost_and_nothing_made() {
    let names = [
        "crate", "bin", "bench-slow", "bench-mid", "bench-quick", "kiln", "slatway", "slatway-swift", "slat-dive", "slat-fork", "claw",
        "claw-slow", "claw-bulk", "claw-coal", "claw-long",
    ];
    let protos = testing::grouped(testing::protos());
    let (mut asked, mut done) = (0, 0);
    let mut turned = BTreeMap::<&str, u32>::new();
    for old in names {
        for new in names {
            for (n, dir, was) in [(0, 0, 0), (1, 4, 0), (2, 8, 0), (3, 0, 4), (4, 4, 4), (5, 12, 4)] {
                let mut d = Driver::powered(protos.clone());
                d.run(1);
                d.build_dir(old, 0, 0, Dir(was));
                d.run(1);
                let e = d.at(0, 0);
                fill(&mut d, e, n);
                d.run(3);
                d.events();
                let before = census(&d.world);
                let proto = d.world.protos().entity(new).unwrap();
                let (w, h) = d.world.protos().entities[proto.idx()].size(Dir(dir));
                let info = tp_sim::entity::EntityInfo {
                    pos: Pos::new(w * FX / 2, h * FX / 2), proto, surface: S, dir: Dir(dir), quality: d.world.protos().plain(), force: testing::PLAYER,
                };
                asked += 1;
                if !d.world.gives_way(&info).is_empty() {
                    if old == new {
                        *turned.entry(new).or_default() += 1;
                    } else {
                        done += 1;
                    }
                    d.build_dir(new, 0, 0, Dir(dir));
                    d.run(1);
                    let mut now = census(&d.world);
                    for (k, n) in given(&mut d) {
                        *now.entry(k).or_default() += n;
                    }
                    // One was brought along to build with.
                    let mut then = before.clone();
                    for p in &d.world.protos().entities[proto.idx()].mined {
                        *then.entry((p.item, info.quality)).or_default() += p.min as i64;
                    }
                    assert_eq!(now, then, "{new} {dir} over {old} {was}");
                    let there = d.world.entities().info(d.at(0, 0)).unwrap();
                    assert_eq!((there.proto, there.dir), (proto, d.world.protos().entities[proto.idx()].stands(Dir(dir))), "{new} {dir} over {old} {was}");
                }
                // And all of it can be taken down again.
                let held = census(&d.world);
                for (x, y) in [(0, 0), (1, 0), (0, 1)] {
                    if let Some(e) = d.world.entity_at(S, x, y) {
                        d.act(ActionKind::Mine { entity: e });
                        d.run(1);
                    }
                }
                let mut now = census(&d.world);
                for (k, n) in given(&mut d) {
                    *now.entry(k).or_default() += n;
                }
                assert_eq!(now, held, "{new} {dir} over {old} {was}, taken down");
            }
        }
    }
    // Chests 12, machines 36, arms 72, belts 12, undergrounds 16, splitters 12.
    assert_eq!((asked, done), (1350, 160));
    // The same again only turns it. No machine, chest or underground is, and a splitter only by half.
    let belts = [("slat-fork", 2), ("slatway", 4), ("slatway-swift", 4)];
    let arms = ["claw", "claw-bulk", "claw-coal", "claw-long", "claw-slow"].map(|n| (n, 4));
    assert_eq!(turned, arms.into_iter().chain(belts).collect());
}

/// A machine goes on where the old one was, at its own speed, with what was in it.
#[test]
fn a_craft_goes_on_in_the_better_machine() {
    let mut d = free();
    d.build("bench-slow", 0, 0);
    d.run(1);
    let slow = d.at(0, 0);
    d.recipe(slow, "press-ratchet");
    d.run(1);
    d.put(slow, role::INPUT, "plate-blank", 4);
    // A second for each: half a second of work at half speed.
    d.run(31);
    let v = d.world.crafter_view(slow).unwrap();
    assert!((29_000..36_000).contains(&v.progress), "{}", v.progress);
    d.build("bench-quick", 0, 0);
    d.run(1);
    let quick = d.at(0, 0);
    assert!(quick != slow && d.world.entities().info(slow).is_none());
    let n = d.world.crafter_view(quick).unwrap();
    // One tick on at 1.25 is a twenty-fourth.
    let more = n.progress as i64 - v.progress as i64;
    assert!((0..65536 / 12).contains(&more), "{more}");
    assert_eq!((n.recipe, d.count(quick, role::INPUT, "plate-blank"), d.count(quick, role::OUTPUT, "ratchet")), (v.recipe, 2, 0));
    d.run(12);
    assert_eq!(d.count(quick, role::OUTPUT, "ratchet"), 1);
    d.run(24);
    assert_eq!(d.count(quick, role::OUTPUT, "ratchet"), 2);
}

#[test]
fn a_chest_keeps_its_places_and_gives_what_no_longer_fits() {
    let mut d = driver();
    d.build("bin", 0, 0);
    d.run(1);
    let bin = d.at(0, 0);
    let stack = d.world.protos().items[d.world.protos().item("ash").unwrap().idx()].stack_size;
    for slot in [0u16, 2, 3, 9] {
        let st = d.stack("ash", stack);
        d.act(ActionKind::PutStack { entity: bin, role: role::MAIN, slot, stack: st });
    }
    d.run(1);
    d.events();
    d.build("crate", 0, 0);
    d.run(1);
    let small = d.at(0, 0);
    let full: Vec<u32> = d.world.slots(small, role::MAIN).unwrap().iter().map(|s| s.count).collect();
    // The last of them found the place that was free.
    assert_eq!(full, [stack; 4]);
    assert_eq!(given(&mut d).values().sum::<i64>(), 1);
    d.build("bin", 0, 0);
    d.run(1);
    let bin = d.at(0, 0);
    assert_eq!(d.count(bin, role::MAIN, "ash"), 4 * stack);
    d.act(ActionKind::SetBar { entity: bin, role: role::MAIN, bar: 2 });
    d.run(1);
    d.build("crate", 0, 0);
    d.run(1);
    assert_eq!(d.world.inventory_settings(d.at(0, 0), role::MAIN).unwrap().0, 2);
}

/// A robot builds over things too. What they held stays in the new ones, and the rest goes to storage: the old things, and what lay
/// on the half of a splitter that is left free. An arm of the same kind is only turned.
#[test]
fn a_robot_builds_the_better_one_over_the_lesser() {
    let mut p = testing::grouped(tp_sim::robot_testing::protos());
    // At the end of the alphabet, so that no other item gets a new number.
    let mut items: Vec<(String, ItemProto)> = p.items.iter().map(|(n, i)| (n.into(), i.clone())).collect();
    for name in ["bin", "bench-quick", "slatway-swift", "claw", "slat-fork", "slat-dive"] {
        items.push((format!("zzz-{name}"), ItemProto { stack_size: 50, places: p.entity(name).unwrap(), ..Default::default() }));
    }
    p.items = Table::new(items).unwrap();
    p.index();
    let mut d = Driver::new(p);
    d.build("zz-nest", 6, 6);
    d.build("zz-bin-keep", 0, 6);
    d.build("crate", 0, 0);
    d.build("bench-slow", 4, 0);
    d.build("slat-fork", 10, 0);
    d.build("claw", 14, 0);
    d.build("slatway", 18, 0);
    d.build("slatway", 22, 0);
    d.run(1);
    let (nest, keep, bench, fork, arm) = (d.at(6, 6), d.at(0, 6), d.at(4, 0), d.at(10, 0), d.at(14, 0));
    d.put(nest, role::ROBOTS, "zz-mason", 5);
    d.put(d.at(0, 0), role::MAIN, "ash", 130);
    d.recipe(bench, "press-ratchet");
    d.run(1);
    // Too little to begin with.
    d.put(bench, role::INPUT, "plate-blank", 1);
    d.put(bench, role::MODULES, "tuner-swift", 2);
    let bead = d.world.protos().item("glow-bead").unwrap();
    testing::strew(&mut d.world, fork, bead, 1);
    // Two belts as full as they get.
    for n in 0..4 {
        for x in [18, 22] {
            let belt = d.at(x, 0);
            testing::strew(&mut d.world, belt, bead, 0);
        }
        d.run(60 + n);
    }
    d.events();
    let q = d.world.protos().plain();
    let mut then = census(&d.world);
    let riding = |d: &Driver, x0: i32| {
        let mut n = 0;
        d.world.visit_belt_items(S, TileRect { x0, y0: 0, w: 2, h: 1 }, |_| n += 1);
        n
    };
    assert_eq!([10, 18, 22].map(|x| riding(&d, x)), [4, 8, 8]);
    // The arm is planned the way it does not stand yet.
    for (name, x, y, dir) in [("bin", 0, 0, 0), ("bench-quick", 4, 0, 0), ("slatway-swift", 11, 0, 0), ("claw", 14, 0, 4), ("slat-fork", 18, 0, 0), ("slat-dive", 22, 0, 0)] {
        d.put(keep, role::MAIN, &format!("zzz-{name}"), 1);
        let proto = d.world.protos().entity(name).unwrap();
        let (w, h) = d.world.protos().entities[proto.idx()].size(Dir(dir));
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        d.act(ActionKind::PlaceGhost { surface: S, proto, pos, dir: Dir(dir), quality: q, force: testing::PLAYER });
        // Building uses it up and brings back what stood there, or for the arm what was brought.
        *then.entry((d.world.protos().item("ash").unwrap(), q)).or_default() += 1;
    }
    d.run(1);
    let all = TileRect { x0: -32, y0: -32, w: 64, h: 64 };
    assert_eq!(d.world.ghosts_in(S, all).len(), 6);
    d.run(3000);
    let built = d.events().into_iter().filter(|e| match e {
        Event::ActionRejected { .. } | Event::ItemSpilled { .. } | Event::GiveItems { .. } => panic!("{e:?}"),
        Event::GhostRemoved { built, .. } => built.is_some(),
        _ => false,
    });
    assert_eq!((built.count(), d.world.ghosts_in(S, all).len(), d.world.loose_items().count()), (6, 0, 0));
    let name = |x, y| d.world.protos().entities.name(d.world.entities().info(d.at(x, y)).unwrap().proto.idx()).to_string();
    assert_eq!([name(0, 0), name(4, 0), name(11, 0), name(14, 0)], ["bin", "bench-quick", "slatway-swift", "claw"]);
    assert_eq!(d.count(d.at(0, 0), role::MAIN, "ash"), 130);
    let quick = d.at(4, 0);
    assert_eq!((d.count(quick, role::INPUT, "plate-blank"), d.count(quick, role::MODULES, "tuner-swift")), (1, 2));
    assert_eq!(d.world.crafter_view(quick).unwrap().recipe, d.world.protos().recipe("press-ratchet").unwrap());
    assert!(d.world.entity_at(S, 10, 0).is_none());
    // Half of a splitter is gone, and most of a belt that dives lies under the ground.
    assert_eq!(([10, 18, 22].map(|x| riding(&d, x)), d.count(keep, role::MAIN, "glow-bead")), ([2, 8, 2], 8));
    assert_eq!((d.at(14, 0), d.world.entities().info(arm).unwrap().dir), (arm, Dir(4)));
    assert_eq!(census(&d.world), then);
    d.world.robots().audit();
}

/// The same thing again is only turned, and nobody loses the one in their hand.
#[test]
fn the_same_again_is_turned() {
    let mut d = driver();
    for name in ["slatway", "claw"] {
        d.build_dir(name, 0, 0, Dir(0));
        d.run(1);
        let e = d.at(0, 0);
        d.events();
        d.build_dir(name, 0, 0, Dir(4));
        d.run(1);
        assert_eq!((d.at(0, 0), d.world.entities().info(e).unwrap().dir), (e, Dir(4)));
        assert_eq!(given(&mut d).values().sum::<i64>(), 1, "{name} comes back");
        // The same way round there is nothing to do.
        d.build_dir(name, 0, 0, Dir(4));
        d.run(1);
        assert!(d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
        d.act(ActionKind::Mine { entity: e });
        d.run(1);
    }
}

/// Things that may not take each other's place are in each other's way as ever.
#[test]
fn others_stay_in_the_way() {
    let mut d = driver();
    for (old, was, new, dir) in [
        ("claw", 0, "claw-long", 0), ("slatway", 0, "slat-dive", 4), ("slatway", 4, "slat-fork", 0), ("slat-dive", 0, "slat-dive", 8),
        ("crate", 0, "claw", 0), ("bench-slow", 0, "auger", 0),
    ] {
        d.build_dir(old, 0, 0, Dir(was));
        d.run(1);
        let e = d.at(0, 0);
        d.events();
        d.build_dir(new, 0, 0, Dir(dir));
        d.run(1);
        assert!(d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{new} over {old}");
        assert_eq!(d.at(0, 0), e);
        d.act(ActionKind::Mine { entity: e });
        d.run(1);
    }
    // Nor does one that stands on two things of which only one gives way.
    d.build("slatway", 0, 0);
    d.build("crate", 1, 0);
    d.run(1);
    d.events();
    d.build("slat-fork", 0, 0);
    d.run(1);
    assert!(d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
}

/// Two belts beside each other make room for one splitter, and what lay on them stays on its side.
#[test]
fn a_splitter_over_two_belts() {
    let mut d = driver();
    d.build("slatway", 0, 0);
    d.build("slatway", 1, 0);
    d.run(1);
    let (left, right) = (d.at(0, 0), d.at(1, 0));
    let (ash, bead) = (d.world.protos().item("ash").unwrap(), d.world.protos().item("glow-bead").unwrap());
    testing::strew(&mut d.world, left, ash, 1);
    testing::strew(&mut d.world, right, bead, 1);
    d.run(1);
    d.events();
    d.build("slat-fork", 0, 0);
    d.run(1);
    assert_eq!(d.at(0, 0), d.at(1, 0));
    assert_eq!(given(&mut d).values().sum::<i64>(), 2, "both belts come back");
    let mut on = vec![];
    d.world.visit_belt_items(S, TileRect { x0: 0, y0: 0, w: 2, h: 1 }, |i| on.push((i.payload.item(), i.pos.x >= FX)));
    on.sort_unstable();
    assert_eq!(on.len(), 4);
    assert!(on.iter().all(|&(i, east)| (i == bead) == east), "{on:?}");
    // And one belt over one half leaves the other half free.
    d.build("slatway-swift", 1, 0);
    d.run(1);
    assert!(d.world.entity_at(S, 0, 0).is_none() && d.world.entity_at(S, 1, 0).is_some());
    let back = given(&mut d);
    assert_eq!(back.get(&(ash, d.world.protos().plain())), Some(&3), "the splitter, and what lay on its other half");
}

/// Filters and hand size, a wire and its condition, but not what it holds.
#[test]
fn an_arm_keeps_its_settings() {
    let mut d = driver();
    d.build("claw", 0, 0);
    d.build("bin", 4, 0);
    d.run(1);
    let (arm, bin) = (d.at(0, 0), d.at(4, 0));
    let ash = d.world.protos().item("ash").unwrap();
    d.act(ActionKind::SetFilter { entity: arm, role: role::MAIN, slot: 1, item: ash });
    d.act(ActionKind::WireSignal { a: (arm, 0), b: (bin, 0), green: false, on: true });
    d.run(1);
    let one = d.stack("ash", 1);
    testing::hold(&mut d.world, arm, one);
    d.events();
    d.build("claw-slow", 0, 0);
    d.run(1);
    let new = d.at(0, 0);
    assert_eq!(d.world.arm(new).unwrap().held.count, 0, "the new one begins anew");
    assert_eq!(d.world.filter(new, role::MAIN, 1), ash);
    let wires: Vec<_> = d.world.wire_ends(new).map(|w| w.b.0).collect();
    assert_eq!(wires, [bin]);
    assert_eq!(given(&mut d).values().sum::<i64>(), 2, "the old arm, and what it held");
}

/// The new pole has the old one's wires as far as it reaches, then on as any new one; the others are not left tied together.
#[test]
fn a_pole_keeps_its_wires() {
    let mut d = Driver::powered(testing::grouped(testing::protos()));
    d.run(1);
    for (x, y) in [(0, 0), (8, 0), (-8, 0), (0, 8)] {
        d.build("mast", x, y);
        d.run(1);
    }
    let round = [d.at(8, 0), d.at(-8, 0), d.at(0, 8)];
    let ends = |d: &Driver, e: EntityId| {
        let mut v: Vec<_> = d.world.copper_ends(e).map(|w| w.b.0).collect();
        v.sort_unstable();
        v
    };
    let old = d.at(0, 0);
    assert_eq!(ends(&d, old), round);
    // One was cut by hand; the new one is a new pole, and wires it again.
    d.act(ActionKind::Wire { a: old, b: round[2], on: false });
    d.build("mast-long", 0, 0);
    d.run(1);
    let new = d.at(0, 0);
    assert!(new != old && d.world.entities().info(old).is_none());
    assert_eq!(ends(&d, new), round);
    for e in round {
        assert_eq!(ends(&d, e), [new], "nothing is left between the others");
    }
    // Back to the lesser: no wire is longer than it reaches.
    d.build("mast-long", 20, 0);
    d.run(1);
    d.build("mast", 0, 0);
    d.run(1);
    assert_eq!(ends(&d, d.at(0, 0)), round);
}
