//! Building, determinism and snapshots.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::proto::Product;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;
use tp_sim::testing::PLAIN;

fn rejects(d: &mut Driver) -> Vec<u8> {
    let ev = d.events();
    ev.iter().filter_map(|e| if let Event::ActionRejected { reason, .. } = e { Some(*reason) } else { None }).collect()
}

#[test]
fn building_checks_tiles_and_rotation_moves_the_footprint() {
    let mut d = Driver::new(t::protos());
    let mut tiles = vec![d.world.protos().tile("turf").unwrap(); 1024];
    tiles[10] = d.world.protos().tile("bog").unwrap();
    d.act(ActionKind::SetTiles { surface: SurfaceId(0), cx: 0, cy: 0, tiles });
    d.build("trough", 0, 0); // 1 x 3
    d.build("crate", 0, 2); // taken
    d.build("crate", 10, 0); // bog
    d.build("crate", 1, 1);
    d.build("streamer", 0, 0); // overlaps freely
    d.build("bench-slow", 30, 30); // spans four chunks
    d.run(1);
    assert_eq!(rejects(&mut d), vec![Reject::Blocked as u8; 2]);
    let s = SurfaceId(0);
    assert_eq!(d.world.entity_at(s, 0, 2), Some(EntityId(0)));
    assert_eq!(d.world.surface(s).unwrap().entities_in(0, 0), [0, 1, 2, 3].map(EntityId));
    assert_eq!(d.world.surface(s).unwrap().entities_in(1, 1), vec![EntityId(3)]);

    d.act(ActionKind::Rotate { entity: EntityId(0), dir: Dir::E }); // hits the crate
    d.run(1);
    assert_eq!(rejects(&mut d), vec![Reject::Blocked as u8]);
    d.act(ActionKind::Mine { entity: EntityId(1) });
    d.act(ActionKind::Rotate { entity: EntityId(0), dir: Dir::E });
    d.run(1);
    assert!(rejects(&mut d).is_empty());
    let at = |x, y| d.world.entity_at(s, x, y);
    assert_eq!((at(-1, 1), at(1, 1), at(0, 0)), (Some(EntityId(0)), Some(EntityId(0)), None));
}

#[test]
fn actions_run_in_player_and_sequence_order_whatever_the_arrival() {
    let mk = |player, seq, x| Action {
        tick: 1,
        player: PlayerId(player),
        seq,
        kind: ActionKind::Build {
            surface: SurfaceId(0),
            proto: t::protos().entity("crate").unwrap(),
            pos: Pos::new(x * 256 + 128, 128),
            dir: Dir::N,
            quality: PLAIN,
            force: tp_sim::testing::PLAYER,
        },
    };
    let all = [mk(0, 1, 5), mk(0, 2, 6), mk(1, 0, 5), mk(1, 1, 7)];
    let run = |order: [usize; 4]| {
        let mut d = Driver::new(t::protos());
        order.iter().for_each(|&i| d.world.push_action(all[i].clone()).unwrap());
        assert_eq!(d.world.push_action(all[0].clone()), Err(PushError::Duplicate));
        d.run(2);
        assert_eq!(d.world.push_action(all[0].clone()), Err(PushError::Late));
        let ev = d.events();
        assert!(ev.contains(&Event::ActionRejected { player: PlayerId(1), seq: 0, reason: Reject::Blocked as u8 }));
        d.world.checksum()
    };
    assert_eq!(run([0, 1, 2, 3]), run([3, 2, 1, 0]));
}

#[test]
fn a_hundred_thousand_idle_machines_cost_nothing() {
    let mut d = Driver::new(t::protos());
    for i in 0..100_000 {
        d.build(["bench-slow", "kiln"][i as usize % 2], i % 400 * 3, i / 400 * 3);
    }
    d.run(1);
    for i in (0..100_000).step_by(2) {
        d.recipe(EntityId(i), "press-ratchet");
    }
    d.run(1);
    assert_eq!(d.world.entities().len(), 100_000);
    d.world.set_timing(false);
    d.run(1000);
    let s = d.world.stage_times();
    assert_eq!((s.ticks, s.woken, s.events_fired, s.deferred, s.popped), (1000, 0, 0, 0, 0));
}

/// A random but reproducible stream of player actions over a grid of machines.
fn script(d: &mut Driver, rng: &mut Rng, n: u32) {
    let kinds = ["bench-slow", "bench-mid", "bench-quick", "bench-frantic", "kiln", "crate", "trough"];
    let recipes = ["press-ratchet", "string-beads", "brew-ratchet", "sift-ash"];
    let items = ["ash", "glow-bead", "murk-lump", "plate-blank", "ratchet", "peat-brick", "tuner-yield", "tuner-fine", "tuner-swift"];
    for _ in 0..n {
        let made = d.world.entities().len() as u32 + 50;
        let e = EntityId(rng.below(made));
        match rng.below(40) {
            0 => d.act(ActionKind::Mine { entity: e }),
            1 | 2 => d.recipe(e, recipes[rng.below(4) as usize]),
            3 => d.act(ActionKind::Rotate { entity: e, dir: Dir((rng.below(4) * 4) as u8) }),
            4 | 5 => {
                let q = QualityId(rng.below(2) as u8);
                let (x, y) = (rng.below(300) as i32 - 150, rng.below(300) as i32 - 150);
                d.build_with(kinds[rng.below(7) as usize], x, y, Dir::N, q);
            }
            6 => d.act(ActionKind::SetBar { entity: e, role: role::MAIN, bar: rng.below(5) as u16 }),
            7..=19 => d.take(e, [role::OUTPUT, role::MAIN, role::MODULES][rng.below(3) as usize], rng.below(80)),
            _ => {
                let r = [role::INPUT, role::INPUT, role::INPUT, role::FUEL, role::MODULES, role::MAIN];
                d.put(e, r[rng.below(6) as usize], items[rng.below(9) as usize], 1 + rng.below(60));
            }
        }
    }
}

fn factory() -> Driver {
    let mut d = Driver::new(t::protos());
    let kinds = ["bench-slow", "bench-mid", "bench-quick", "bench-frantic", "kiln"];
    for i in 0..5000 {
        d.build(kinds[i as usize % 5], i % 80 * 4 - 160, i / 80 * 4 - 130);
    }
    d.run(1);
    for i in 0..5000 {
        if i % 5 != 4 {
            d.recipe(EntityId(i), ["press-ratchet", "sift-ash", "string-beads"][i as usize % 3]);
        }
    }
    d.run(1);
    // Some machines live on a clock that keeps changing speed.
    let c = t::add_clock(&mut d.world);
    for i in (0..5000).step_by(3) {
        t::rehome(&mut d.world, EntityId(i), c);
    }
    d.run(1);
    d
}

fn advance(d: &mut Driver, rng: &mut Rng, ticks: u64) -> Vec<u64> {
    let mut sums = vec![];
    for _ in 0..ticks {
        t::set_clock_step(&mut d.world, ClockId(2), rng.below(CLOCK_ONE as u32 + 1) as u64);
        script(d, rng, 200);
        d.run(1);
        if d.world.now().is_multiple_of(50) {
            sums.push(d.world.checksum());
        }
    }
    sums
}

#[test]
fn replay_and_snapshot_continue_identically() {
    let (mut a, mut b) = (factory(), factory());
    let (mut ra, mut rb) = (Rng::new(5), Rng::new(5));
    assert_eq!(advance(&mut a, &mut ra, 600), advance(&mut b, &mut rb, 600));
    let made: u64 = (0..9).map(|i| a.world.stats().made(ItemId(i))).sum();
    assert!(made > 15_000, "the script must do real work, made {made}");

    assert!(a.world.stage_times().popped > 100, "the slow clock's queue must be in use");

    let bytes = a.world.save();
    let mut c = a.resume(World::load(&bytes).unwrap());
    assert_eq!(c.world.save(), bytes);
    assert_eq!(c.world.checksum(), a.world.checksum());
    let mut rc = ra.clone();
    assert_eq!(advance(&mut a, &mut ra, 600), advance(&mut c, &mut rc, 600));
    assert_eq!(a.world.save(), c.world.save());
}

#[test]
fn damaged_snapshots_are_refused() {
    let mut d = Driver::new(t::protos());
    d.build("kiln", 0, 0);
    d.run(3);
    let good = d.world.save();
    for i in [0, 5, 100, good.len() / 2, good.len() - 1] {
        let mut bad = good.clone();
        bad[i] ^= 1;
        assert!(World::load(&bad).is_err());
    }
    assert!(World::load(&good[..good.len() - 1]).is_err());
    assert!(World::load(&[]).is_err());
}

#[test]
fn host_reads_and_saved_events() {
    let mut d = Driver::new(t::protos());
    d.build("crate", 0, 0);
    d.build("kiln", 2, 0);
    d.run(1);
    let (c, k) = (EntityId(0), EntityId(1));
    let ash = d.stack("ash", 1).item;
    d.act(ActionKind::SetFilter { entity: c, role: role::MAIN, slot: 1, item: ash });
    d.act(ActionKind::SetBar { entity: c, role: role::MAIN, bar: 3 });
    let drained = d.events();
    d.run(1);
    assert_eq!(d.world.bar(c, role::MAIN), Some(3));
    assert_eq!(d.world.bar(c, role::FUEL), None);
    let f = |s| d.world.filter(c, role::MAIN, s);
    assert_eq!((f(0), f(1), f(99)), (ItemId::NONE, ash, ItemId::NONE));
    assert_eq!(d.world.clock_step(ClockId::WORLD), CLOCK_ONE);
    assert_eq!(d.world.fluid_amounts(k), None);
    assert_eq!(d.world.surface_info(SurfaceId(0)), Some(("", Pos::new(0, 0))));
    assert_eq!(d.world.surface_info(SurfaceId(1)), None);

    let mut back = World::load(&d.world.copy(&drained).bytes()).unwrap();
    let mut got = vec![];
    back.drain_events(&mut got);
    let want: Vec<_> = drained.into_iter().chain(d.events()).collect();
    assert_eq!(got, want);
    assert_eq!(back.checksum(), d.world.checksum());

    d.act(ActionKind::Rotate { entity: k, dir: Dir::S });
    d.act(ActionKind::Mine { entity: k });
    d.run(1);
    let ev = d.events();
    assert!(ev.contains(&Event::EntityChanged { entity: k, old_dir: Dir::N }));
    let proto = d.world.protos().entity("kiln").unwrap();
    assert!(ev.iter().any(|e| matches!(e, Event::EntityRemoved { proto: p, dir: Dir::S, .. } if *p == proto)));
}

/// A rock gives a different number each time, every one of its span about as often, and the same ones in every
/// copy of the world. What always gives the same draws no number, so that nothing else changes for it.
#[test]
fn what_a_rock_gives_is_drawn_from_its_span() {
    let mut p = t::protos();
    let stone = p.item("ash").unwrap();
    let coal = p.item("murk-lump").unwrap();
    let rock = |min, max| Product { min, max, ..Product::plain(stone, 1) };
    assert!(p.entities.edit("trough", |e| e.mined = vec![rock(19, 25), Product { item: coal, chance: 1 << 31, ..rock(3, 3) }]));
    let mut d = Driver::new(p);
    let gone = |d: &mut Driver, n: usize| -> Vec<(ItemId, u32)> {
        let mut out = vec![];
        for _ in 0..n {
            d.build("trough", 0, 0);
            d.run(1);
            let entity = d.at(0, 0);
            d.events();
            d.act(ActionKind::Mine { entity });
            d.run(1);
            out.extend(d.events().iter().filter_map(|e| if let Event::GiveItems { stack, .. } = e { Some((stack.item, stack.count)) } else { None }));
        }
        out
    };
    let first = gone(&mut d, 700);
    let of = |item, n| first.iter().filter(|g| **g == (item, n)).count();
    assert_eq!(first.iter().filter(|g| g.0 == stone).count(), 700);
    assert!((19..=25).all(|n| (60..140).contains(&of(stone, n))), "{:?}", (19..=25).map(|n| of(stone, n)).collect::<Vec<_>>());
    assert!((280..420).contains(&of(coal, 3)), "{}", of(coal, 3));
    let mut copy = d.resume(World::load(&d.world.save()).unwrap());
    assert_eq!(gone(&mut d, 40), gone(&mut copy, 40));
}
