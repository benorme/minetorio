//! Pollution, creatures, turrets, walls, gates, radars and repair in the world.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::combat_protos::*;
use tp_sim::control::{read, Control};
use tp_sim::entity::EntityInfo;
use tp_sim::surface::TileRect;
use tp_sim::testing::{self as t, Driver};
use tp_sim::testing_combat::{self as c, HIVE, MAGAZINE, US, WILD};
use tp_sim::*;
use tp_sim::testing::PLAIN;

const S: SurfaceId = SurfaceId(0);

fn protos() -> Prototypes {
    c::add(tp_sim::robot_testing::protos())
}
/// Free power, open ground around the origin, and a hive.
fn site() -> Driver {
    site_with(0)
}
fn site_with(evolution: u32) -> Driver {
    let mut d = Driver::new(protos());
    ground(&mut d);
    d.act(ActionKind::DebugHive { force: HIVE, evolution });
    d.run(1);
    d.events();
    d
}
fn ground(d: &mut Driver) {
    let turf = d.world.protos().tile("turf").unwrap();
    for cy in -3..=3 {
        for cx in -3..=5 {
            d.act(ActionKind::SetTiles { surface: S, cx, cy, tiles: vec![turf; 1024] });
        }
    }
}
fn conjure(d: &mut Driver, name: &str, x: i32, y: i32, force: ForceId) {
    let proto = d.world.protos().entity(name).unwrap();
    let w = d.world.protos().entities[proto.idx()].w as i32;
    let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
    d.act(ActionKind::DebugBuild { surface: S, proto, pos, dir: Dir::N, quality: PLAIN, force });
}
fn creatures(d: &mut Driver, name: &str, x: i32, y: i32, count: u32, raid: bool) {
    let proto = d.world.protos().entity(name).unwrap();
    d.act(ActionKind::DebugCreatures { surface: S, proto, pos: Pos::from_tile(x, y), count, force: HIVE, raid });
}
/// A turret with magazines, from the turret's corner.
fn popper(d: &mut Driver, x: i32, y: i32, magazines: u32) -> EntityId {
    d.build("zzz-popper", x, y);
    d.run(1);
    let e = d.at(x, y);
    if magazines > 0 {
        d.put(e, role::AMMO, "zzz-pellets", magazines);
    }
    e
}
fn hash_after(w: &World, ticks: u64) -> Vec<u64> {
    let mut w = World::load(&w.save()).unwrap();
    (0..ticks).map(|_| { w.tick(); w.checksum() }).collect()
}
fn no_rejects(events: &[Event]) {
    assert!(!events.iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{events:?}");
}

/// A factory at the origin, a wall to the east with armed turrets behind it,
/// arms that feed them from chests, a roboport with masons, and a nest.
fn defended_base() -> Driver {
    let mut d = site_with(45_000);
    for i in 0..12 {
        let (x, y) = (i % 4 * 4, i / 4 * 4);
        d.build("bench-mid", x, y);
        d.run(1);
        let e = d.at(x, y);
        d.recipe(e, "press-ratchet");
        d.build("bin", x + 3, y);
        d.build("claw", x + 3, y + 1);
        d.run(1);
    }
    for k in 0..12 {
        let e = EntityId((0..d.world.entities().next_id().0).filter(|&i| d.world.crafter_view(EntityId(i)).is_some()).nth(k).unwrap());
        d.put(e, role::INPUT, "plate-blank", 100);
    }
    for y in -12..12 {
        d.build("zzz-wall", 40, y);
    }
    for k in 0..4 {
        let y = -9 + k * 5;
        popper(&mut d, 36, y, 1);
        d.build("crate", 34, y);
        d.build_dir("claw", 35, y, Dir::W);
        d.run(1);
        let bin = d.at(34, y);
        d.put(bin, role::MAIN, "zzz-pellets", 60);
    }
    d.build("zz-nest", 26, 0);
    d.run(1);
    let port = d.at(26, 0);
    d.put(port, role::ROBOTS, "zz-mason", 8);
    d.act(ActionKind::SetRebuild { force: US, on: true });
    d.build("zz-bin-offer", 26, 6);
    d.run(1);
    let bin = d.at(26, 6);
    d.put(bin, role::MAIN, "zzz-wall", 40);
    d.put(bin, role::MAIN, "zzz-putty", 80);
    d.put(bin, role::MAIN, "zzz-popper", 10);
    conjure(&mut d, "zzz-burrow", 84, -4, HIVE);
    conjure(&mut d, "zzz-burrow", 84, 6, HIVE);
    d.run(2);
    no_rejects(&d.events());
    d
}

#[test]
fn a_polluting_factory_is_raided_defended_and_mended() {
    let mut d = defended_base();
    let crafters: Vec<EntityId> =
        (0..d.world.entities().next_id().0).map(EntityId).filter(|e| d.world.crafter_view(*e).is_some()).collect();
    let start: u32 = (0..4).filter_map(|k| d.world.entity_at(S, 34, -9 + k * 5)).map(|e| d.count(e, role::MAIN, "zzz-pellets")).sum();
    let (mut hurt, mut mended, mut died, mut lost, mut rebuilt) = (0, 0, 0, 0, 0);
    let walls = |d: &Driver| (-12..12).filter(|y| d.world.entity_at(S, 40, *y).is_some()).count();
    for round in 0..160 {
        for e in &crafters {
            d.put(*e, role::INPUT, "plate-blank", 60);
        }
        // The air reaches the nests sooner in a small test.
        if round == 20 {
            d.act(ActionKind::DebugPollution { surface: S, cx: 2, cy: 0, amount: 500 });
        }
        // More than the guns can stop at once, but not so many that they lose them all:
        // whoever is through the wall goes for the guns first.
        if round == 60 {
            creatures(&mut d, "zzz-gnasher", 75, 0, 20, true);
        }
        d.run(100);
        for e in d.events() {
            match e {
                Event::EntityHurt { .. } => hurt += 1,
                Event::EntityMended { .. } => mended += 1,
                Event::CreatureDied { by, .. } => died += (by == US) as u32,
                Event::EntityDestroyed { by, .. } => lost += (by == HIVE) as u32,
                Event::GhostRemoved { built, .. } => rebuilt += built.is_some() as u32,
                _ => {}
            }
        }
    }
    let left: u32 = (0..4).filter_map(|k| d.world.entity_at(S, 34, -9 + k * 5)).map(|e| d.count(e, role::MAIN, "zzz-pellets")).sum();
    println!("hurt {hurt} mended {mended} died {died} lost {lost} rebuilt {rebuilt} magazines {start} -> {left} walls {}", walls(&d));
    assert!(d.world.pollution_at(S, 0, 0) > 0 && d.world.evolution(HIVE) > 0.0);
    assert!(died > 50 && hurt > 5 && mended > 0 && lost > 0 && rebuilt > 0);
    // Arms refilled the turrets from the chests.
    assert!(left < start - 4);
    // A breach by hand: robots close it.
    let gap = d.at(40, 0);
    d.act(ActionKind::DebugDamage { entity: gap, kind: 0, amount: 1000 });
    d.run(1);
    assert_eq!(d.world.entity_at(S, 40, 0), None);
    let events = d.events();
    let destroyed = events.iter().position(|e| matches!(e, Event::EntityDestroyed { entity, .. } if *entity == gap)).unwrap();
    assert!(events[..destroyed].iter().any(|e| matches!(e, Event::EntityRemoved { entity, .. } if *entity == gap)));
    assert!(!events.iter().any(|e| matches!(e, Event::GiveItems { .. } | Event::ItemSpilled { .. })));
    d.run(1500);
    assert!(d.world.entity_at(S, 40, 0).is_some_and(|e| e != gap));
}

#[test]
fn worlds_replay_and_reload_in_the_middle_of_a_fight() {
    let run = || {
        let mut d = defended_base();
        creatures(&mut d, "zzz-nipper", 70, 0, 25, true);
        creatures(&mut d, "zzz-gnasher", 75, 0, 24, true);
        d.run(250);
        d
    };
    let (a, b) = (run(), run());
    assert_eq!(a.world.checksum(), b.world.checksum());
    let mut w = a.world;
    let busy = w.combat().counts();
    assert!(busy.groups > 0 && busy.damaged > 0, "{busy:?}");
    for _ in 0..4 {
        let copy = hash_after(&w, 150);
        let own: Vec<u64> = (0..150).map(|_| { w.tick(); w.checksum() }).collect();
        assert_eq!(copy, own);
    }
}

#[test]
fn creatures_find_a_factory_that_was_never_registered() {
    let mut d = site();
    d.build("bench-mid", 0, 0);
    d.build("bin", 5, 0);
    d.run(1);
    let (bench, bin) = (d.at(0, 0), d.at(5, 0));
    d.put(bin, role::MAIN, "murk-lump", 30);
    d.run(10);
    // Nobody can hurt anything yet, so nothing is kept about it.
    assert_eq!(d.world.combat().counts().bodies, 0);
    creatures(&mut d, "zzz-gnasher", 30, 0, 8, true);
    d.run(1);
    assert_eq!(d.world.combat().counts().structures(), 2);
    // What is built where they roam is noticed as well.
    d.build("bin", 10, 10);
    d.run(1500);
    assert!([bench, bin].iter().all(|e| d.world.entities().info(*e).is_none()));
    assert_eq!(d.world.entity_at(S, 10, 10), None);
    let events = d.events();
    assert_eq!(events.iter().filter(|e| matches!(e, Event::EntityDestroyed { .. })).count(), 3);
    // No loot: a machine takes its contents with it.
    assert!(!events.iter().any(|e| matches!(e, Event::GiveItems { .. } | Event::ItemSpilled { .. })));
    assert_eq!(d.world.combat().counts().structures(), 0);
}

trait Structures {
    fn structures(&self) -> usize;
}
impl Structures for Counts {
    fn structures(&self) -> usize {
        self.bodies - self.creatures - self.nests - self.turrets
    }
}

#[test]
fn gun_turrets_eat_magazines_and_stop_on_a_signal() {
    let mut d = site();
    let e = popper(&mut d, 0, 0, 2);
    d.build("mast", 5, 5);
    d.run(2);
    // One magazine went into the chamber.
    assert_eq!((d.count(e, role::AMMO, "zzz-pellets"), d.world.turret_view(e).unwrap().rounds), (1, MAGAZINE));
    assert_eq!(t::wants(&d.world, e, d.stack("zzz-pellets", 1).item), 9);
    assert_eq!(t::wants(&d.world, e, d.stack("ash", 1).item), 0);
    // A false condition: it holds its fire.
    let mast = d.at(5, 5);
    d.act(ActionKind::WireSignal { a: (e, 0), b: (mast, 0), green: false, on: true });
    let never = tp_circuit_condition(&d);
    d.act(ActionKind::SetControl { entity: e, control: Control { gated: true, when: never, ..Default::default() } });
    d.run(3);
    creatures(&mut d, "zzz-gnasher", 12, 1, 3, false);
    d.run(200);
    assert_eq!(d.world.turret_view(e).unwrap().rounds, MAGAZINE);
    d.act(ActionKind::WireSignal { a: (e, 0), b: (mast, 0), green: false, on: false });
    d.run(400);
    let v = d.world.turret_view(e).unwrap();
    assert!(d.count(e, role::AMMO, "zzz-pellets") == 0 && (v.rounds < MAGAZINE || v.empty));
    no_rejects(&d.events());
    // Its magazines come back when it is taken away.
    d.put(e, role::AMMO, "zzz-pellets", 5);
    d.act(ActionKind::Mine { entity: e });
    d.run(1);
    let back: u32 = d.events().iter().filter_map(|e| if let Event::GiveItems { stack, .. } = e { Some(stack.count) } else { None }).sum();
    assert!(back >= 5);
}

/// "Ratchets > 0", which nobody ever sends.
fn tp_circuit_condition(d: &Driver) -> tp_circuit::Condition {
    let s = d.world.protos().signals.item(d.stack("ratchet", 1).item, PLAIN);
    tp_circuit::Condition::new(s, tp_circuit::Cmp::Gt, tp_circuit::Operand::constant(0))
}

#[test]
fn priorities_name_prototypes() {
    let mut d = site();
    let e = popper(&mut d, 0, 0, 5);
    let p = |d: &Driver, n: &str| d.world.protos().entity(n).unwrap();
    let targets = vec![p(&d, "zzz-gnasher")];
    d.act(ActionKind::SetPriority { entity: e, targets: targets.clone(), only: true });
    d.run(1);
    assert_eq!(d.world.turret_priority(e), Some((&targets[..], true)));
    creatures(&mut d, "zzz-nipper", 8, 1, 1, false);
    d.run(200);
    assert_eq!(d.world.turret_view(e).unwrap().rounds, MAGAZINE);
    creatures(&mut d, "zzz-gnasher", 14, 1, 1, false);
    d.run(100);
    assert!(d.world.turret_view(e).unwrap().rounds < MAGAZINE);
    let targets = vec![p(&d, "zz-porter")];
    d.act(ActionKind::SetPriority { entity: e, targets, only: true });
    d.run(1);
    assert!(d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
}

#[test]
fn electric_turrets_slow_down_with_their_grid() {
    let shots = |share: u64| {
        let mut d = Driver::powered(protos());
        ground(&mut d);
        d.act(ActionKind::DebugHive { force: HIVE, evolution: 0 });
        d.build("mast", 3, 0);
        d.build("dynamo", 4, 3);
        d.build("zzz-lamp", 0, 0);
        d.run(1);
        let (e, dynamo) = (d.at(0, 0), d.at(4, 3));
        t::set_generator_output(&mut d.world, dynamo, 1 << 50);
        d.run(5);
        let idle = d.world.turret_view(e).unwrap().draw;
        assert_eq!((idle, t::demand(&d.world, d.at(3, 0))), (1_000_000, 1_000_000));
        // A target it cannot kill soon: a nest.
        conjure(&mut d, "zzz-burrow", 12, 0, HIVE);
        d.run(20);
        let v = d.world.turret_view(e).unwrap();
        assert!(v.target.is_some() && v.draw > idle);
        assert_eq!(t::demand(&d.world, d.at(3, 0)), v.draw);
        t::set_generator_output(&mut d.world, dynamo, v.draw * share / 100);
        let mut beams = 0;
        for _ in 0..600 {
            d.run(1);
            d.world.visit_beams(S, TileRect { x0: -5, y0: -5, w: 30, h: 30 }, |b| beams += (b.shot == ShotSpecId(1)) as u32);
        }
        // Reloaded in the middle of it.
        let copy = hash_after(&d.world, 100);
        let own: Vec<u64> = (0..100).map(|_| { d.run(1); d.world.checksum() }).collect();
        assert_eq!(copy, own);
        beams
    };
    let (full, half, none) = (shots(100), shots(50), shots(0));
    assert!((19..=21).contains(&full) && (9..=11).contains(&half) && none <= 1, "{full} {half} {none}");
}

#[test]
fn a_turret_without_a_grid_holds_its_fire() {
    let mut d = Driver::powered(protos());
    ground(&mut d);
    d.act(ActionKind::DebugHive { force: HIVE, evolution: 0 });
    d.build("zzz-lamp", 0, 0);
    creatures(&mut d, "zzz-nipper", 6, 0, 1, false);
    d.run(300);
    assert_eq!(d.world.combat().counts().creatures, 1);
    d.build("mast", 3, 0);
    d.build("dynamo", 4, 3);
    d.run(1);
    let dynamo = d.at(4, 3);
    t::set_generator_output(&mut d.world, dynamo, 1 << 50);
    d.run(300);
    assert_eq!(d.world.combat().counts().creatures, 0);
}

#[test]
fn fluid_turrets_drink_from_the_pipes() {
    let mut p = tp_sim::testing_fluids::protos();
    p.signals = Default::default();
    p.index();
    let mut b = tp_sim::testing::builder(std::sync::Arc::new(c::add(p)), 1);
    b.surface("s", Pos::default(), Day::default());
    b.hive(HIVE, 0.0);
    let info = |b: &WorldBuilder, n: &str, x: i32, y: i32, w: i32, force| EntityInfo {
        pos: Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2),
        proto: b.protos().entity(n).unwrap(),
        surface: S,
        dir: Dir::N,
        quality: PLAIN,
        force,
    };
    let spray = b.entity(info(&b, "zzz-spray", 0, 0, 2, US)).unwrap();
    let duct = b.entity(info(&b, "duct", -1, 1, 1, US)).unwrap();
    b.segment(duct, 0, FluidId(0), 3 * proto::FLUID_ONE, 1500);
    let nipper = b.protos().entity("zzz-gnasher").unwrap();
    assert!(b.creature(nipper, S, HIVE, Pos::from_tile(10, 0), None).is_some());
    let (mut w, ignored) = b.finish_counted();
    assert_eq!((ignored, w.open_joints()), (0, 0));
    let have = |w: &World| w.fluid_view(duct, 0).unwrap().total;
    let mut flights = 0;
    for _ in 0..400 {
        w.tick();
        w.visit_shots(S, TileRect { x0: -5, y0: -5, w: 30, h: 30 }, |f| flights += (f.progress <= 65536) as u32);
    }
    assert!(flights > 0 && have(&w) < 3 * proto::FLUID_ONE);
    assert!(w.turret_view(spray).unwrap().rounds > 0);
}

#[test]
fn pollution_is_conserved_while_machines_start_and_stop() {
    let mut d = site();
    for i in 0..10 {
        d.build(["bench-mid", "bench-quick"][i as usize % 2], i % 5 * 9, i / 5 * 40);
        d.run(1);
        let e = d.at(i % 5 * 9, i / 5 * 40);
        d.recipe(e, "press-ratchet");
        if i == 3 {
            // Quicker, and twice the energy: half as much again to give off.
            d.put(e, role::MODULES, "tuner-swift", 1);
        }
    }
    let e = |d: &Driver, i: i32| d.at(i % 5 * 9, i / 5 * 40);
    let mut rng = Rng::new(4);
    let mut sum = 0u128;
    let mut stood = 0;
    let mut before = [false; 10];
    for _ in 0..3000 {
        if rng.below(20) == 0 {
            // The last three are not emptied, and stop with a craft in them.
            let i = rng.below(10) as i32;
            let m = e(&d, i);
            d.put(m, role::INPUT, "plate-blank", 2 + rng.below(9) + (i > 6) as u32 * 30);
            if i <= 6 {
                d.take(m, role::OUTPUT, 100);
            }
        }
        d.run(1);
        for i in 0..10 {
            let m = e(&d, i);
            let state = d.world.crafter_view(m).unwrap().state;
            stood += (state == CrafterState::OutputFull) as u32;
            let on = state == CrafterState::Crafting;
            let full = if i == 3 { c::FUMES * 3 / 2 } else { c::FUMES };
            // The tick in which a craft ends counts in full.
            let ended = std::mem::replace(&mut before[i as usize], on);
            assert_eq!(d.world.emission(m), if on || ended { full } else { 0 });
            sum += d.world.emission(m) as u128;
        }
    }
    // A rate set in a tick counts from that tick on; the last has not passed.
    let t = d.world.combat().pollution_totals();
    assert_eq!(t.emitted, t.stored + t.absorbed);
    let now: u64 = (0..10).map(|i| d.world.emission(e(&d, i))).sum();
    assert!(sum > 0 && (t.emitted as u128).abs_diff(sum) <= now as u128, "{} {sum}", t.emitted);
    assert!(t.absorbed > 0, "the ground takes some");
    assert!(stood > 100, "none was held up at full output: {stood}");
    // Mining a machine at work stops it.
    let m = e(&d, 0);
    d.put(m, role::INPUT, "plate-blank", 50);
    d.run(2);
    assert!(d.world.emission(m) > 0);
    (0..10).for_each(|i| d.act(ActionKind::Mine { entity: e(&d, i) }));
    d.run(200);
    let a = d.world.combat().pollution_totals();
    d.run(200);
    assert_eq!(d.world.combat().pollution_totals().emitted, a.emitted);
}

/// A machine at work under a sky that nothing dirties, and one under another.
#[test]
fn only_some_places_can_be_polluted() {
    let mut b = tp_sim::testing::builder(std::sync::Arc::new(protos()), 5);
    let proto = b.protos().entity("bench-mid").unwrap();
    let recipe = b.protos().recipe("press-ratchet").unwrap();
    let item = b.protos().item("plate-blank").unwrap();
    let mut made = vec![];
    for clean in [false, true] {
        let s = b.surface("", Pos::default(), Day::default());
        b.free_power(s);
        if clean {
            b.no_pollution(s);
        }
        let id = b.entity(EntityInfo { pos: Pos::from_tile(1, 1), proto, surface: s, dir: Dir::N, quality: PLAIN, force: US }).unwrap();
        b.recipe(id, recipe, PLAIN);
        b.slot(id, role::INPUT, 0, ItemStack { item, quality: PLAIN, count: 40 });
        made.push((s, id));
    }
    let mut w = b.finish();
    (0..300).for_each(|_| w.tick());
    let busy: Vec<_> = made.iter().map(|m| w.crafter_view(m.1).unwrap().state).collect();
    assert_eq!(busy, [CrafterState::Crafting; 2]);
    assert!(w.pollution_at(made[0].0, 0, 0) > 0 && w.emission(made[0].1) > 0);
    assert_eq!((w.pollution_at(made[1].0, 0, 0), w.emission(made[1].1)), (0, 0));
}

#[test]
fn trees_wither_in_dirty_air() {
    let mut d = site();
    for i in 0..20 {
        for y in 0..8 {
            conjure(&mut d, "zzz-fir", i, 3 + y, WILD);
        }
    }
    d.run(1);
    let tree = d.at(4, 3);
    assert_eq!((d.world.tree_stage(tree), d.world.tree_grey(tree)), (Some(0), Some(0)));
    d.act(ActionKind::DebugPollution { surface: S, cx: 0, cy: 0, amount: 200_000 });
    d.run(64 * 100);
    let events = d.events();
    let changed = events.iter().filter(|e| matches!(e, Event::EntityChanged { .. })).count();
    assert!(changed > 0 && !events.iter().any(|e| matches!(e, Event::EntityRemoved { .. })), "{changed}");
    // 160 trees on 1024 tiles: about 16 suffer in a hundred visits, one in five
    // of them in its leaves.
    let steps: u32 = (0..160).map(|i| d.at(i % 20, 3 + i / 20)).map(|t| d.world.tree_grey(t).unwrap() as u32 + d.world.tree_stage(t).unwrap() as u32).sum();
    assert!((8..=26).contains(&steps), "{steps}");
    let t = d.world.combat().pollution_totals();
    assert_eq!(t.emitted, t.stored + t.absorbed);
}

#[test]
fn radars_show_what_is_near_and_then_sector_by_sector() {
    let mut d = site();
    d.build("zzz-radar", 0, 0);
    d.run(2);
    assert_eq!(d.world.seen().count(US, S), 9);
    d.run(200 * 45);
    let seen: Vec<(i32, i32, u8)> =
        d.events().iter().filter_map(|e| if let Event::ChunksSeen { cx, cy, reach, .. } = e { Some((*cx, *cy, *reach)) } else { None }).collect();
    assert_eq!(seen[0], (0, 0, 1));
    // The ring of chunks beyond the near ones, all of them once in 40 sectors.
    let mut ring: Vec<_> = seen[1..41].iter().map(|s| (s.0, s.1)).collect();
    ring.sort_unstable();
    ring.dedup();
    assert_eq!(ring.len(), 40);
    assert!(ring.iter().all(|p| (2..=3).contains(&p.0.abs().max(p.1.abs()))));
    // And that is what its side knows.
    assert_eq!((d.world.seen().count(US, S), d.world.seen().has(US, S, 3, -3), d.world.seen().has(US, S, 4, 0)), (49, true, false));
    assert_eq!(seen.len(), 46);
}

#[test]
fn a_gate_obeys_a_wire() {
    let mut d = site();
    d.build("zzz-gate", 0, 0);
    d.build("bin", 3, 0);
    d.build("mast", 5, 5);
    d.run(2);
    let (gate, bin, mast) = (d.at(0, 0), d.at(3, 0), d.at(5, 5));
    assert!(!d.world.gate_is_open(gate));
    d.act(ActionKind::WireSignal { a: (gate, 0), b: (mast, 0), green: false, on: true });
    d.act(ActionKind::WireSignal { a: (bin, 0), b: (mast, 0), green: false, on: true });
    d.act(ActionKind::SetControl { entity: bin, control: Control { reads: read::CONTENTS, ..Default::default() } });
    let when = tp_circuit_condition(&d);
    d.act(ActionKind::SetControl { entity: gate, control: Control { gated: true, when, ..Default::default() } });
    d.run(100);
    assert!(!d.world.gate_is_open(gate));
    d.put(bin, role::MAIN, "ratchet", 1);
    d.run(30);
    assert!(d.world.gate_is_open(gate));
    d.run(500);
    assert!(d.world.gate_is_open(gate));
    d.take(bin, role::MAIN, 1);
    d.run(80);
    assert!(!d.world.gate_is_open(gate));
    let moves: Vec<bool> = d.events().iter().filter_map(|e| if let Event::GateMoved { open, .. } = e { Some(*open) } else { None }).collect();
    assert_eq!(moves, [true, false]);
}

/// Who belongs where in the two worlds below.
fn plan() -> Vec<(&'static str, i32, i32, ForceId)> {
    let mut v = vec![("zzz-burrow", 40, 0, HIVE), ("bench-mid", 0, 0, US), ("zzz-stalk", 30, 10, HIVE), ("crate", 25, 12, US)];
    v.extend((0..6).map(|i| ("zzz-wall", 15, i, US)));
    v.extend([("zzz-gate", 15, 6, US), ("zzz-popper", 10, 0, US), ("zzz-lamp", 10, 4, US), ("zzz-radar", 0, 10, US)]);
    v.extend((0..5).map(|i| ("zzz-fir", 5, 20 + i, WILD)));
    v
}

#[test]
fn built_and_played_worlds_are_the_same() {
    let mut d = Driver::powered(protos());
    ground(&mut d);
    d.act(ActionKind::DebugHive { force: HIVE, evolution: 1 << 14 });
    plan().iter().for_each(|&(n, x, y, f)| conjure(&mut d, n, x, y, f));
    d.act(ActionKind::DebugPollution { surface: S, cx: 1, cy: 0, amount: 90 });
    let nipper = d.world.protos().entity("zzz-nipper").unwrap();
    d.act(ActionKind::DebugCreatures { surface: S, proto: nipper, pos: Pos::from_tile(60, 0), count: 1, force: HIVE, raid: false });

    let protos = d.world.protos().clone();
    let mut b = tp_sim::testing::builder(protos.clone(), 77);
    b.surface("", Pos::default(), Day::default());
    let turf = protos.tile("turf").unwrap();
    for cy in -3..=3 {
        for cx in -3..=5 {
            b.tiles(S, cx, cy, &[turf; 1024]);
        }
    }
    b.hive(HIVE, 0.25);
    for (n, x, y, force) in plan() {
        let proto = protos.entity(n).unwrap();
        let w = protos.entities[proto.idx()].w as i32;
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: PLAIN, force }).unwrap();
    }
    b.pollution(S, 1, 0, 90.0);
    assert!(b.creature(nipper, S, HIVE, Pos::from_tile(60, 0), None).is_some());
    let (mut w, ignored) = b.finish_counted();
    assert_eq!(ignored, 0);
    // The worm covers the chest that was there and the one built later.
    d.run(1);
    w.tick();
    tp_sim::testing::forget_stats(&mut d.world);
    tp_sim::testing::forget_stats(&mut w);
    for _ in 0..1000 {
        assert_eq!(w.checksum(), d.world.checksum());
        w.tick();
        d.run(1);
    }
    no_rejects(&d.events());
    let c = w.combat().counts();
    assert!(c.damaged > 0 || c.structures() < 9, "{c:?}");
}

#[test]
fn a_saved_state_is_put_back() {
    let protos = std::sync::Arc::new(protos());
    let mut b = tp_sim::testing::builder(protos.clone(), 5);
    b.surface("", Pos::default(), Day::default());
    b.hive(HIVE, 0.5);
    b.neutral(WILD);
    b.free_power(S);
    let put = |b: &mut WorldBuilder, n: &str, x: i32, y: i32, force| {
        let proto = protos.entity(n).unwrap();
        let w = protos.entities[proto.idx()].w as i32;
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: PLAIN, force }).unwrap()
    };
    let item = |n: &str| protos.item(n).unwrap();
    let nest = put(&mut b, "zzz-burrow", 100, 0, HIVE);
    b.nest(nest, 3.0, Some(50));
    let nipper = protos.entity("zzz-nipper").unwrap();
    (0..4).for_each(|i| assert!(b.creature(nipper, S, HIVE, Pos::from_tile(100 + i, 10), Some(nest)).is_some()));
    let gun = put(&mut b, "zzz-popper", 0, 0, US);
    b.slot(gun, role::AMMO, 0, ItemStack { item: item("zzz-pellets"), quality: PLAIN, count: 7 });
    b.turret(gun, TurretSetup { loaded: Some((item("zzz-pellets"), 3)), aim: Some(1234), ..Default::default() });
    let wall = put(&mut b, "zzz-wall", 5, 0, US);
    assert!(b.health(wall, 0.5));
    let bench = put(&mut b, "bench-mid", 10, 0, US);
    assert!(b.health(bench, 0.25));
    let gate = put(&mut b, "zzz-gate", 6, 0, US);
    b.gate_open(gate);
    let radar = put(&mut b, "zzz-radar", 0, 10, US);
    b.radar(radar, 0.5, 3);
    let tree = put(&mut b, "zzz-fir", 0, 20, WILD);
    b.tree(tree, 1, None);
    let port = put(&mut b, "zz-nest", 14, 10, US);
    b.docked_robots(port, ItemStack { item: item("zz-mason"), quality: PLAIN, count: 2 }, None);
    b.slot(port, role::MAIN, 0, ItemStack { item: item("zzz-putty"), quality: PLAIN, count: 9 });
    b.pollution(S, 0, 0, 12.5);
    let (w, ignored) = b.finish_counted();
    assert_eq!(ignored, 0);
    let half = |id| w.health(id).map(|h| h.0 * 4 / h.1);
    assert_eq!((half(wall), half(bench), half(gun)), (Some(2), Some(1), Some(4)));
    let mut n = 0;
    w.visit_damaged(S, TileRect { x0: 0, y0: 0, w: 20, h: 5 }, |_, _| n += 1);
    assert_eq!(n, 2);
    let v = w.turret_view(gun).unwrap();
    assert_eq!((v.rounds, v.facing, v.empty), (3, 1234, false));
    assert!(w.gate_is_open(gate));
    assert_eq!((w.tree_stage(tree), w.pollution_at(S, 0, 0)), (Some(1), 12 * POLLUTION + POLLUTION / 2));
    assert_eq!(w.nest_view(nest).map(|n| (n.absorbed, n.creatures)), Some((3 * POLLUTION, 4)));
    assert!((w.evolution(HIVE) - 0.5).abs() < 1e-9);
    assert!((32000..=32800).contains(&w.radar_progress(radar).unwrap()));
    assert_eq!(hash_after(&w, 50), hash_after(&w, 50));

    let mut d = Driver::powered(Prototypes::default());
    d.world = w;
    d.run(52);
    assert_eq!(d.world.nest_view(nest).unwrap().creatures, 5);
    // Kits out of the roboport: two for the wall, three for the bench.
    d.run(1500);
    assert_eq!((half_of(&d, wall), half_of(&d, bench)), (4, 4));
    assert_eq!(d.count(port, role::MAIN, "zzz-putty"), 9 - 2 - 3);
    assert_eq!(d.events().iter().filter(|e| matches!(e, Event::EntityMended { .. })).count(), 2);
    assert!(!d.world.gate_is_open(gate));
}
fn half_of(d: &Driver, id: EntityId) -> u64 {
    d.world.health(id).map(|h| h.0 * 4 / h.1).unwrap()
}

/// The numbers of the owner's own save.
#[test]
fn a_quiet_front_costs_nothing() {
    let protos = std::sync::Arc::new(protos());
    let mut b = tp_sim::testing::builder(protos.clone(), 5);
    b.surface("", Pos::default(), Day::default());
    b.free_power(S);
    b.hive(HIVE, 0.9);
    let put = |b: &mut WorldBuilder, n: &str, x: i32, y: i32, force| {
        let proto = protos.entity(n).unwrap();
        let w = protos.entities[proto.idx()].w as i32;
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: PLAIN, force }).unwrap()
    };
    let gnasher = protos.entity("zzz-gnasher").unwrap();
    for i in 0..4300 {
        let (x, y) = (1000 + i % 80 * 12, i / 80 * 14);
        let nest = put(&mut b, "zzz-burrow", x, y, HIVE);
        // Full nests.
        (0..6).for_each(|k| assert!(b.creature(gnasher, S, HIVE, Pos::from_tile(x + k, y + 7), Some(nest)).is_some()));
    }
    for i in 0..9000 {
        put(&mut b, ["zzz-popper", "zzz-lamp"][i as usize % 2], i % 200 * 3, i / 200 * 4, US);
    }
    for i in 0..19_000 {
        put(&mut b, "zzz-wall", i % 500, 200 + i / 500 * 2, US);
    }
    let (mut w, ignored) = b.finish_counted();
    assert_eq!(ignored, 0);
    // Each turret looks around once, and each nest finds that it is full.
    (0..400).for_each(|_| w.tick());
    let work = w.combat().work();
    w.set_timing(true);
    (0..1000).for_each(|_| w.tick());
    assert_eq!((w.combat().work(), w.stage_times().combat, w.stage_times().woken), (work, 0, 0));
    let c = w.combat().counts();
    assert_eq!((c.turrets, c.creatures, c.nests, c.moving), (9000, 25_800, 4300, 0));
    println!("combat stage: {:.6} ms per tick", w.stage_times().ns[Stage::Combat as usize] as f64 / 1e9);
}

#[test]
fn gates_open_for_friendly_trains() {
    use tp_sim::rail_sched::{TrainRecord, TrainSchedule, WaitCond, WaitFor};
    use tp_sim::rail_testing::{rail_protos, Pen};
    for gates_first in [false, true] {
        let mut d = Driver::new(c::add(rail_protos()));
        let gates = |d: &mut Driver| (-1..=0).for_each(|y| d.build("zzz-gate", 80, y));
        if gates_first {
            gates(&mut d);
        }
        let mut pen = Pen::new(0, 0, Dir::E);
        pen.ahead(65).stop().ahead(2);
        pen.laid.sort_by_key(|l| l.name == "halt");
        for l in &pen.laid {
            let proto = d.world.protos().entity(&l.name).unwrap();
            d.act(ActionKind::Build { surface: S, proto, pos: l.pos, dir: l.dir, quality: PLAIN, force: US });
        }
        if !gates_first {
            gates(&mut d);
        }
        // A wall may not stand on the track.
        d.build("zzz-wall", 90, 0);
        for (n, x) in [("hauler", 24), ("tub", 17), ("tub", 10)] {
            let proto = d.world.protos().entity(n).unwrap();
            d.act(ActionKind::Build { surface: S, proto, pos: Pos::new(x * FX, 0), dir: Dir::E, quality: PLAIN, force: US });
        }
        d.run(2);
        let bad = d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count();
        assert_eq!(bad, 1);
        let ids: Vec<EntityId> = (0..d.world.entities().next_id().0).map(EntityId).collect();
        let named = |d: &Driver, n: &str| {
            let p = d.world.protos().entity(n);
            ids.iter().copied().filter(|e| d.world.entities().info(*e).map(|i| i.proto) == p).collect::<Vec<_>>()
        };
        let (halt, hauler, tubs, gate) = (named(&d, "halt")[0], named(&d, "hauler")[0], named(&d, "tub"), d.at(80, 0));
        d.put(hauler, role::FUEL, "peat-brick", 50);
        d.act(ActionKind::SetStop { entity: halt, name: "far".into(), limit: u32::MAX, priority: 50, enabled: true });
        let records = vec![TrainRecord::stop("far", vec![WaitFor::and(WaitCond::Time { ticks: 1_000_000 })])];
        d.act(ActionKind::SetSchedule { entity: hauler, schedule: TrainSchedule { records, interrupts: vec![] }, current: 0 });
        d.run(1);
        assert!(!d.world.gate_is_open(gate));
        d.act(ActionKind::SetTrainManual { entity: hauler, manual: false });
        let x = |d: &Driver, e: EntityId| d.world.carriage(e).unwrap().pos.x / FX;
        let (mut opened_at, mut crossed) = (None, false);
        for tick in 0..4000 {
            d.run(1);
            let open = d.world.gate_is_open(gate) && d.world.gate_is_open(d.at(80, -1));
            if open && opened_at.is_none() {
                opened_at = Some(x(&d, hauler));
                assert_eq!(hash_after(&d.world, 60), hash_after(&d.world, 60));
                let copy = hash_after(&d.world, 60);
                let own: Vec<u64> = (0..60).map(|_| { d.run(1); d.world.checksum() }).collect();
                assert_eq!(copy, own);
            }
            // No carriage ever stands in a closed gate.
            for e in [hauler, tubs[0], tubs[1]] {
                let there = (x(&d, e) - 80).abs() < 3;
                crossed |= there;
                assert!(!there || d.world.gate_is_open(gate), "tick {tick}");
            }
        }
        let far = opened_at.expect("it opened");
        assert!(crossed && (30..77).contains(&far), "opened with the train at {far}");
        assert!(x(&d, tubs[1]) > 90 && !d.world.gate_is_open(gate));
        let moves = d.events().iter().filter(|e| matches!(e, Event::GateMoved { entity, .. } if *entity == gate)).count();
        assert_eq!(moves, 2);
        // Without the track nobody waits for trains there.
        d.act(ActionKind::Mine { entity: gate });
        d.run(1);
    }
}

/// The crate counts one tick more than the world, and its world clock is the
/// world's. What is due at a time happens in the world's tick of that time.
#[test]
fn shots_go_off_and_land_in_the_tick_they_are_due() {
    let mut d = site();
    let gun = popper(&mut d, 0, 0, 5);
    d.build("zzz-wall", 60, 0);
    conjure(&mut d, "zzz-stalk", 70, 0, HIVE);
    creatures(&mut d, "zzz-gnasher", 12, 0, 1, false);
    let all = Rect { min: Pos::from_tile(-500, -500), max: Pos::from_tile(500, 500) };
    let (mut fired, mut landed) = (0, 0);
    let mut ready: Option<u64> = None;
    let mut due: Vec<u64> = vec![];
    for _ in 0..600 {
        let tick = d.world.now();
        let rounds = d.world.turret_view(gun).unwrap().rounds;
        d.events();
        d.run(1);
        // During tick `t` the world clock reads `t + 1` ticks.
        let clock = d.world.clock_value(ClockId::WORLD);
        assert_eq!(clock, (tick + 1) * CLOCK_ONE);
        if let Some(at) = ready {
            let shot = d.world.turret_view(gun).unwrap().rounds != rounds;
            assert_eq!(shot, clock >= at, "tick {tick}");
            fired += shot as u32;
        }
        let body = d.world.turret_body(gun).unwrap();
        ready = d.world.combat().turret(body).unwrap().ready;

        // Projectiles planned to arrive in this tick are gone and have hurt.
        let now = tick + 1;
        let arrived = due.iter().filter(|a| **a == now).count();
        let mut left = vec![];
        d.world.combat().shots_in(S, all, |s| left.push(s.arrive));
        assert!(left.iter().all(|a| *a > now));
        if arrived > 0 {
            landed += 1;
            let wall = d.world.entity_at(S, 60, 0).and_then(|w| d.world.health(w));
            assert!(wall.is_none_or(|h| h.0 < h.1), "tick {tick}");
        } else if landed == 0 {
            let wall = d.world.health(d.at(60, 0)).unwrap();
            assert_eq!(wall.0, wall.1);
        }
        due = left;
    }
    assert!(fired > 5 && landed > 2, "{fired} {landed}");
}

/// A builder on open ground with a hive, and a way to place things.
fn field(evolution: f64) -> (WorldBuilder, impl Fn(&mut WorldBuilder, &str, i32, i32, ForceId) -> EntityId) {
    let protos = std::sync::Arc::new(protos());
    let mut b = tp_sim::testing::builder(protos.clone(), 5);
    b.surface("", Pos::default(), Day::default());
    b.free_power(S);
    b.hive(HIVE, evolution);
    let put = move |b: &mut WorldBuilder, n: &str, x: i32, y: i32, force| {
        let proto = protos.entity(n).unwrap();
        let w = protos.entities[proto.idx()].w as i32;
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: PLAIN, force }).unwrap()
    };
    (b, put)
}

#[test]
fn artillery_shells_nests_from_afar_and_farther_with_research() {
    let run = |range: i32| {
        let (mut b, put) = field(0.0);
        let gun = put(&mut b, "zzz-mortar", 0, 0, US);
        let shell = b.protos().item("zzz-shell").unwrap();
        b.slot(gun, role::AMMO, 0, ItemStack { item: shell, quality: PLAIN, count: 40 });
        b.force(US).bonuses.artillery_range = range;
        // Too near, in range, and in range only with research.
        let nests = [12, 50, 90].map(|x| put(&mut b, "zzz-burrow", x, 0, HIVE));
        // Creatures are none of its business; walls beside a nest are hit.
        let nipper = b.protos().entity("zzz-nipper").unwrap();
        assert!(b.creature(nipper, S, HIVE, Pos::from_tile(30, 20), None).is_some());
        let wall = put(&mut b, "zzz-wall", 48, 2, US);
        let (mut w, ignored) = b.finish_counted();
        assert_eq!(ignored, 0);
        let (mut flights, mut longest) = (0, 0);
        for _ in 0..3000 {
            w.tick();
            w.visit_shots(S, TileRect { x0: -5, y0: -5, w: 120, h: 30 }, |f| {
                flights += 1;
                longest = longest.max((f.to.x - f.from.x) / FX);
            });
        }
        assert_eq!(hash_after(&w, 50), hash_after(&w, 50));
        let stands = nests.map(|n| w.entities().info(n).is_some());
        (stands, w.entities().info(wall).is_some(), flights > 0, longest)
    };
    let (stands, wall, flew, longest) = run(0);
    assert_eq!((stands, wall, flew), ([true, false, true], false, true));
    assert!((48..=54).contains(&longest), "{longest}");
    let (stands, _, _, longest) = run(6000);
    assert_eq!(stands, [true, false, false]);
    assert!((88..=95).contains(&longest), "{longest}");
}

#[test]
fn a_rebuilt_turret_has_its_settings_again() {
    let mut d = site();
    d.build("zz-nest", 10, 0);
    d.build("zz-bin-offer", 8, 0);
    let gun = popper(&mut d, 0, 0, 1);
    let (port, bin) = (d.at(10, 0), d.at(8, 0));
    d.put(port, role::ROBOTS, "zz-mason", 2);
    d.put(bin, role::MAIN, "zzz-popper", 3);
    d.act(ActionKind::SetRebuild { force: US, on: true });
    let targets = vec![d.world.protos().entity("zzz-gnasher").unwrap()];
    d.act(ActionKind::SetPriority { entity: gun, targets: targets.clone(), only: true });
    let control = Control { gated: true, when: tp_circuit_condition(&d), ..Default::default() };
    d.act(ActionKind::SetControl { entity: gun, control: control.clone() });
    d.act(ActionKind::DebugDamage { entity: gun, kind: 0, amount: 10_000 });
    d.run(1);
    assert_eq!(d.world.entity_at(S, 0, 0), None);
    assert_eq!(hash_after(&d.world, 200), hash_after(&d.world, 200));
    d.run(1500);
    let new = d.at(0, 0);
    assert!(new != gun);
    assert_eq!(d.world.turret_priority(new), Some((&targets[..], true)));
    assert_eq!(d.world.control(new), Some(&control));
    no_rejects(&d.events());
}

#[test]
fn parties_go_on_where_they_were() {
    let (mut b, put) = field(0.0);
    let crate_ = put(&mut b, "crate", 140, 5, US);
    let nipper = b.protos().entity("zzz-nipper").unwrap();
    let mut pack = |x: i32| -> Vec<BodyId> { (0..4).map(|i| b.creature(nipper, S, HIVE, Pos::from_tile(x + i, 5), None).unwrap()).collect() };
    let (raid, settlers, idle) = (pack(20), pack(-100), pack(300));
    b.party(&raid, Pos::from_tile(20, 5), Some((4, 0)), false);
    b.party(&settlers, Pos::from_tile(-100, 5), Some((-8, 0)), true);
    b.party(&idle, Pos::from_tile(300, 5), None, false);
    // Settlers need ground they know.
    let turf = b.protos().tile("turf").unwrap();
    b.tiles(S, -8, 0, &[turf; 1024]);
    let mut w = b.finish();
    w.tick();
    assert_eq!(w.combat().counts().groups, 3);
    assert_eq!(hash_after(&w, 300), hash_after(&w, 300));
    let mut events = vec![];
    for _ in 0..4000 {
        w.tick();
        w.drain_events(&mut events);
    }
    assert!(w.entities().info(crate_).is_none(), "the raid came to its chunk and found it");
    let founded = events.iter().filter(|e| matches!(e, Event::EntityBuilt { pos, .. } if pos.chunk() == (-8, 0))).count();
    assert!(founded > 0);
}

/// A forest of a chunk in air that stays dirty, until nothing changes any more.
fn forest(stage: Option<(u8, Option<u8>)>) -> (World, Vec<EntityId>) {
    let mut b = tp_sim::testing::builder(std::sync::Arc::new(protos()), 5);
    b.surface("", Pos::default(), Day::default());
    b.pollution(S, 0, 0, 50_000_000.0);
    let proto = b.protos().entity("zzz-fir").unwrap();
    let trees: Vec<_> = (0..1024)
        .map(|i| {
            let pos = Pos::new(i % 32 * FX + FX / 2, i / 32 * FX + FX / 2);
            let id = b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: PLAIN, force: WILD }).unwrap();
            stage.into_iter().for_each(|(s, g)| b.tree(id, s, g));
            id
        })
        .collect();
    (b.finish(), trees)
}

/// Recorded: how the trees of long polluted forests stand, all of them for good.
#[test]
fn trees_end_as_they_do_in_old_forests() {
    let (mut w, trees) = forest(None);
    let state = |w: &World| trees.iter().map(|t| (w.tree_stage(*t).unwrap(), w.tree_grey(*t).unwrap())).collect::<Vec<_>>();
    let (mut last, mut rounds) = (vec![], 0);
    // A last tree alone waits a thousand visits for each step.
    while last != state(&w) {
        last = state(&w);
        (0..64 * 8000).for_each(|_| w.tick());
        rounds += 1;
        assert!(rounds < 20, "it never ends");
    }
    let share = |f: &dyn Fn(u8, u8) -> bool| last.iter().filter(|e| f(e.0, e.1)).count() * 100 / last.len();
    // In the recording 22, 51 and 28 of a hundred, and nobody with all leaves.
    assert_eq!(share(&|s, _| s == 0), 0);
    for (stage, want) in [(1, 22), (2, 51), (3, 28)] {
        let have = share(&|s, _| s == stage);
        assert!(have.abs_diff(want) <= 7, "stage {stage}: {have} instead of {want}");
    }
    // About nine steps each.
    let steps: usize = last.iter().map(|e| e.0 as usize + e.1 as usize).sum();
    assert!((8 * 1024..11 * 1024).contains(&steps), "{steps}");
}

/// What an export says of old forests is taken for their end.
#[test]
fn spent_trees_clean_no_more_air() {
    let clean = |stage| {
        let (mut w, trees) = forest(stage);
        (0..64 * 400).for_each(|_| w.tick());
        let whole = trees.iter().filter(|t| w.tree_stage(**t) == Some(stage.map_or(0, |s: (u8, _)| s.0))).count();
        (whole, w.combat().pollution_totals().absorbed / POLLUTION)
    };
    // By their leaves and the air alone, or by how grey they are.
    let (idle, _) = clean(Some((2, None)));
    assert_eq!(idle, 1024);
    assert_eq!(clean(Some((2, None))), clean(Some((2, Some(15)))));
    // The rest is what trees breathe, whatever their state.
    let breath = clean(Some((2, None))).1;
    let fresh = clean(None).1;
    assert!((3000..5000).contains(&(fresh - breath)), "about 400 steps at ten units each: {}", fresh - breath);
}

/// The ground takes up what its trees do, reckoned when they change and again
/// for all of it after loading: both must count a tree in the same chunk.
#[test]
fn a_tree_across_a_chunk_edge_withers_in_one_chunk() {
    let mut p = protos();
    p.entities.edit("zzz-fir", |e| {
        (e.w, e.h) = (2, 2);
        e.data = proto::EntityData::Tree { stages: 3 };
    });
    let mut b = tp_sim::testing::builder(std::sync::Arc::new(p), 5);
    b.surface("", Pos::default(), Day::default());
    let turf = b.protos().tile("turf").unwrap();
    for (cx, cy) in [(0, 0), (1, 0), (0, 1), (1, 1)] {
        b.tiles(S, cx, cy, &[turf; 1024]);
        b.pollution(S, cx, cy, 9_000_000.0);
    }
    // Across the edge to the east, to the south, and on the corner.
    let proto = b.protos().entity("zzz-fir").unwrap();
    let trees: Vec<_> = (0..16)
        .flat_map(|i| [(32, i * 2 + 1), (i * 2 + 1, 32)])
        .chain([(32, 32)])
        .filter_map(|(x, y)| {
            let info = EntityInfo { pos: Pos::from_tile(x, y), proto, surface: S, dir: Dir::N, quality: PLAIN, force: WILD };
            let id = b.entity(info).ok()?;
            // All leaves lost but a stage, and nearly as grey as can be.
            b.tree(id, 1, Some(2));
            Some(id)
        })
        .collect();
    assert!(trees.len() > 25);
    let mut w = b.finish();
    let steps = |w: &World| trees.iter().map(|t| w.tree_stage(*t).unwrap() as u32 + w.tree_grey(*t).unwrap() as u32).sum::<u32>();
    let (first, mut before) = (steps(&w), 0);
    let mut idle = 0;
    // Each round some of them come to their end, until all have.
    while idle < 4 {
        let mut again = World::load(&w.save()).unwrap();
        for t in 0..64 * 500 {
            w.tick();
            again.tick();
            if t % 64 == 0 {
                assert_eq!(w.checksum(), again.checksum(), "{t} ticks after {before} steps");
            }
        }
        idle = if steps(&w) == before { idle + 1 } else { 0 };
        before = steps(&w);
    }
    assert!(before > first + 30, "{first} to {before}");
}

/// The trees of a chunk are listed when some first suffer; felling and planting
/// have to be seen in that list as a loaded world sees them.
#[test]
fn trees_felled_and_planted_in_dirty_air() {
    let mut d = site();
    for i in 0..32 * 32 {
        if i / 32 != 9 {
            conjure(&mut d, "zzz-fir", i % 32, i / 32, WILD);
        }
    }
    d.act(ActionKind::DebugPollution { surface: S, cx: 0, cy: 0, amount: 100_000 });
    d.run(64 * 4);
    for round in 0..4 {
        let row = d.world.surface(S).expect("the only one");
        let stands = (0..32).rev().map(|x| row.at(x, 3)).find(|e| e.is_some()).expect("some still stand");
        d.act(ActionKind::Mine { entity: stands });
        conjure(&mut d, "zzz-fir", round * 3, 9, WILD);
        d.run(2);
        // A loaded world has no list yet, this one has had one for a while.
        let ahead = hash_after(&d.world, 64 * 3);
        for (t, want) in ahead.into_iter().enumerate() {
            d.run(1);
            assert_eq!(d.world.checksum(), want, "round {round}, {t} ticks after loading");
        }
    }
    assert!(d.events().iter().any(|e| matches!(e, Event::EntityChanged { .. })));
}
