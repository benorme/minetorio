//! Arms that hand over on bare ground, tick for tick as recorded, and what
//! becomes of an item when something is built where it lies.

use std::sync::Arc;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);

/// A world in which bulk arms carry twelve.
fn yard_with(change: impl FnOnce(&mut WorldBuilder)) -> Driver {
    let mut b = tp_sim::testing::builder(Arc::new(t::protos()), 5);
    b.surface("", Pos::default(), Day::default());
    b.free_power(S);
    let turf = b.protos().tile("turf").unwrap();
    b.tiles(S, 0, 0, &[turf; 1024]);
    b.force(tp_sim::testing::PLAYER).bonuses.bulk_hand = 11;
    change(&mut b);
    Driver::new(t::protos()).resume(b.finish())
}
fn yard() -> Driver {
    yard_with(|_| ())
}
/// bin (0,0) -> giver (1,0) -> ground (2,0) -> taker (3,0) -> bin (4,0)
fn giver(d: &mut Driver, arm: &str, n: u32) -> EntityId {
    d.build("bin", 0, 0);
    d.build_dir(arm, 1, 0, Dir::W);
    d.run(1);
    d.put(d.at(0, 0), role::MAIN, "ratchet", n);
    d.at(1, 0)
}
fn taker(d: &mut Driver, arm: &str) -> EntityId {
    d.build("bin", 4, 0);
    d.build_dir(arm, 3, 0, Dir::W);
    d.run(1);
    d.at(3, 0)
}
fn held(d: &Driver, arm: EntityId) -> u32 {
    d.world.arm(arm).unwrap().held.count
}
fn lying(d: &Driver) -> u32 {
    d.world.lying().map(|l| l.2.count).sum()
}
fn state(d: &Driver, arm: EntityId) -> ArmState {
    d.world.arm(arm).unwrap().state
}
/// Runs until something holds, and once more if it does already.
fn until(d: &mut Driver, what: impl Fn(&Driver) -> bool) {
    for _ in 0..500 {
        d.run(1);
        if what(d) {
            return;
        }
    }
    panic!("never");
}

/// Recorded: the giver lays one of its twelve and waits. The taker takes one a
/// tick from its first tick there, and in the same tick the next one lies there.
#[test]
fn one_item_a_tick_is_handed_over() {
    let mut d = yard();
    let g = giver(&mut d, "claw-bulk", 40);
    d.run(200);
    assert_eq!((held(&d, g), lying(&d), state(&d, g)), (11, 1, ArmState::AtDrop));
    let t = taker(&mut d, "claw-bulk");
    while state(&d, t) == ArmState::ToPickup {
        assert_eq!((held(&d, g), lying(&d), held(&d, t)), (11, 1, 0));
        d.run(1);
    }
    let mut seen = vec![];
    for _ in 0..13 {
        seen.push((held(&d, g), lying(&d), held(&d, t)));
        d.run(1);
    }
    let recorded: Vec<_> = (1..=11).map(|n| (11 - n, 1, n)).chain([(0, 0, 12), (0, 0, 12)]).collect();
    assert_eq!(seen, recorded);
    assert_eq!((state(&d, g), state(&d, t)), (ArmState::ToPickup, ArmState::ToDrop));
}

/// Recorded: one that waits over an empty tile has the item in the tick in which
/// it is laid. It makes no difference which of the two was built first.
#[test]
fn a_waiting_arm_takes_it_out_of_the_other_ones_hand() {
    for taker_first in [false, true] {
        let mut d = yard();
        let (g, t) = if taker_first {
            let t = taker(&mut d, "claw-bulk");
            (giver(&mut d, "claw-bulk", 40), t)
        } else {
            let g = giver(&mut d, "claw-bulk", 0);
            let t = taker(&mut d, "claw-bulk");
            d.put(d.at(0, 0), role::MAIN, "ratchet", 40);
            (g, t)
        };
        until(&mut d, |d| held(d, t) > 0);
        for n in 1..=12 {
            assert_eq!((held(&d, g), lying(&d), held(&d, t)), (12 - n, 0, n), "taker first: {taker_first}");
            d.run(1);
        }
    }
}

/// Recorded, 75 of 75: of two that wait the one built last gets it. And 75 of
/// 75: a hand that is not full leaves 22 ticks after its last item.
#[test]
fn the_newer_arm_is_served_and_a_part_filled_hand_leaves() {
    let mut d = yard();
    let g = giver(&mut d, "claw-bulk", 0);
    let old = taker(&mut d, "claw-bulk");
    d.build("bin", 2, 2);
    d.build_dir("claw-bulk", 2, 1, Dir::N);
    d.run(50);
    let new = d.at(2, 1);
    for _ in 0..3 {
        d.put(d.at(0, 0), role::MAIN, "ratchet", 1);
        until(&mut d, |d| held(d, new) + held(d, old) > 0);
        assert_eq!((held(&d, new), held(&d, old), held(&d, g)), (1, 0, 0));
        d.run(20);
        assert_eq!(state(&d, new), ArmState::AtPickup);
        d.run(1);
        assert_eq!(state(&d, new), ArmState::ToDrop);
        d.run(80);
    }
    assert_eq!(d.count(d.at(2, 2), role::MAIN, "ratchet"), 3);
}

/// Nothing visits what lies there, nor the arms on either side of it.
#[test]
fn a_full_chain_sleeps() {
    let mut d = yard();
    let g = giver(&mut d, "claw-bulk", 40);
    // Its target takes no more.
    let t = taker(&mut d, "claw-bulk");
    d.act(ActionKind::Mine { entity: d.at(4, 0) });
    d.build("crate", 4, 0);
    d.run(2);
    for slot in 0..4 {
        let stack = d.stack("ash", 50);
        d.act(ActionKind::PutStack { entity: d.at(4, 0), role: role::MAIN, slot, stack });
    }
    d.run(300);
    assert_eq!((held(&d, g), lying(&d)), (11, 1));
    assert!(held(&d, t) == 0 || state(&d, t) == ArmState::AtDrop);
    let before = d.world.stage_times().woken;
    d.run(500);
    assert_eq!(d.world.stage_times().woken, before);
    // One slot more, and it goes on by itself.
    d.take(d.at(4, 0), role::MAIN, 50);
    until(&mut d, |d| d.count(d.at(4, 0), role::MAIN, "ratchet") > 0);
}

/// Items beside the drop point: one 60/256 of a tile away was in the way of the
/// next, one 100/256 away was not.
#[test]
fn an_item_beside_the_drop_point() {
    for (aside, blocks) in [(60, true), (100, false)] {
        let mut d = yard_with(|b| {
            let at = Pos::new(2 * FX + FX / 2 + FX / 5 - aside, FX / 2);
            let item = b.protos().item("ash").unwrap();
            b.lay(S, at, ItemStack { item, quality: t::PLAIN, count: 1 });
        });
        let g = giver(&mut d, "claw", 5);
        d.run(100);
        assert_eq!((held(&d, g), lying(&d)), if blocks { (1, 1) } else { (1, 2) }, "{aside}");
        let left = d.count(d.at(0, 0), role::MAIN, "ratchet");
        assert_eq!(left, if blocks { 4 } else { 3 });
    }
}

/// Recorded by building on such spots: a chest or a pole hands the item to who
/// builds it, a belt takes it along where it lies, water and lava have it for good.
#[test]
fn what_is_built_where_an_item_lies() {
    let rest = || {
        let mut d = yard();
        let g = giver(&mut d, "claw-bulk", 13);
        d.run(200);
        assert_eq!((held(&d, g), lying(&d)), (11, 1));
        d.events();
        (d, g)
    };
    let given = |d: &mut Driver| -> Vec<u32> {
        d.events().iter().filter_map(|e| if let Event::GiveItems { stack, player: PlayerId(0), .. } = e { Some(stack.count) } else { None }).collect()
    };
    let (mut d, g) = rest();
    d.build("bin", 2, 0);
    d.run(1);
    assert_eq!((given(&mut d), lying(&d), held(&d, g)), (vec![1], 0, 0), "the whole hand goes in at once");
    assert_eq!(d.count(d.at(2, 0), role::MAIN, "ratchet"), 11);
    // Away with it: the arm lays the next one down.
    d.act(ActionKind::Mine { entity: d.at(2, 0) });
    d.run(60);
    assert_eq!((held(&d, g), lying(&d)), (0, 1));

    let (mut d, g) = rest();
    d.build("mast", 2, 0);
    d.run(5);
    assert_eq!((given(&mut d), lying(&d), held(&d, g)), (vec![1], 0, 11), "and it waits for good");

    let (mut d, g) = rest();
    d.build("slatway", 2, 0);
    d.run(1);
    let mut on = vec![];
    d.world.visit_belt_items(S, surface::TileRect { x0: 2, y0: 0, w: 1, h: 1 }, |i| on.push(i.pos));
    assert_eq!((given(&mut d), lying(&d), held(&d, g)), (vec![], 0, 10));
    // The right lane is the far one: the item came from there, the next one too.
    assert!(on.len() == 2 && on.iter().all(|p| p.x > 2 * FX + FX / 2), "{on:?}");

    for (ground, left) in [("bog", 11), ("pit", 0)] {
        let (mut d, g) = rest();
        let tile = d.world.protos().tile(ground).unwrap();
        let turf = d.world.protos().tile("turf").unwrap();
        let tiles = |t: TileId| (0..1024).map(|i| if i == 2 { t } else { turf }).collect::<Vec<_>>();
        d.act(ActionKind::SetTiles { surface: S, cx: 0, cy: 0, tiles: tiles(tile) });
        d.run(1);
        assert_eq!((given(&mut d), lying(&d), held(&d, g)), (vec![], 0, left), "{ground}");
        d.act(ActionKind::SetTiles { surface: S, cx: 0, cy: 0, tiles: tiles(turf) });
        d.run(1);
        assert_eq!(lying(&d), (left > 0) as u32);
    }
}

/// An arm that goes leaves what it has laid. Whoever ends there next finds it.
#[test]
fn an_item_stays_when_its_arm_goes() {
    let mut d = yard();
    let g = giver(&mut d, "claw", 3);
    d.run(100);
    d.act(ActionKind::Mine { entity: g });
    d.run(1);
    assert_eq!(lying(&d), 1);
    let at: Vec<_> = d.world.lying_in(S, 0, 0).map(|l| l.0).collect();
    assert_eq!(at, [Pos::new(2 * FX + FX / 2 + FX / 5, FX / 2)]);
    taker(&mut d, "claw");
    d.run(60);
    assert_eq!((lying(&d), d.count(d.at(4, 0), role::MAIN, "ratchet")), (0, 1));
}

/// Saved in the middle of a hand-over, in every tick of it, it goes on the same.
#[test]
fn a_saved_hand_over_goes_on() {
    let mut d = yard();
    giver(&mut d, "claw-bulk", 200);
    taker(&mut d, "claw-bulk");
    d.run(40);
    for _ in 0..70 {
        let mut e = d.resume(World::load(&d.world.save()).unwrap());
        assert_eq!(d.world.checksum(), e.world.checksum());
        e.run(60);
        let mut f = d.resume(World::load(&d.world.save()).unwrap());
        f.run(30);
        f = f.resume(World::load(&f.world.save()).unwrap());
        f.run(30);
        assert_eq!(e.world.checksum(), f.world.checksum());
        d.run(1);
    }
    d.run(600);
    let all = d.count(d.at(0, 0), role::MAIN, "ratchet") + d.count(d.at(4, 0), role::MAIN, "ratchet");
    let arms = held(&d, d.at(1, 0)) + held(&d, d.at(3, 0));
    assert_eq!(all + arms + lying(&d), 200);
}

/// A robot that builds where an item lies takes it out of the way, and robots
/// bring it to storage: nothing is lost.
#[test]
fn a_robot_clears_the_ground_it_builds_on() {
    let mut d = Driver::new(tp_sim::robot_testing::protos());
    d.build("zz-nest", 8, 6);
    d.build("zz-bin-keep", 2, 6);
    let g = giver(&mut d, "claw", 2);
    d.run(60);
    assert_eq!((held(&d, g), lying(&d)), (1, 1));
    let nest = d.at(8, 6);
    d.put(nest, role::ROBOTS, "zz-mason", 3);
    d.put(d.at(2, 6), role::MAIN, "zz-post", 1);
    let proto = d.world.protos().entity("zz-post").unwrap();
    let pos = Pos::new(2 * FX + FX / 2, FX / 2);
    d.act(ActionKind::PlaceGhost { surface: S, proto, pos, dir: Dir::N, quality: t::PLAIN, force: tp_sim::testing::PLAYER });
    until(&mut d, |d| d.world.entity_at(S, 2, 0).is_some());
    let loose: u32 = d.world.loose_items().map(|l| l.stack.count).sum();
    assert_eq!((held(&d, g), lying(&d), loose), (1, 0, 1));
    until(&mut d, |d| d.count(d.at(2, 6), role::MAIN, "ratchet") == 1);
}

/// Nothing can lie on track. An arm over it waits with a full hand, and lays its
/// items once the track has gone.
#[test]
fn nothing_lies_on_track() {
    let mut d = Driver::new(tp_sim::rail_testing::rail_protos());
    let g = giver(&mut d, "claw", 3);
    d.run(60);
    assert_eq!((held(&d, g), lying(&d)), (1, 1));
    d.events();
    let mut pen = tp_sim::rail_testing::Pen::new(3, -6, Dir::S);
    pen.ahead(8);
    let pieces = pen.laid.len();
    for l in pen.laid {
        let proto = d.world.protos().entity(&l.name).unwrap();
        d.act(ActionKind::Build { surface: S, proto, pos: l.pos, dir: l.dir, quality: t::PLAIN, force: tp_sim::testing::PLAYER });
    }
    d.run(30);
    let events = d.events();
    assert_eq!(events.iter().filter(|e| matches!(e, Event::EntityBuilt { .. })).count(), pieces, "{events:?}");
    assert!(events.iter().any(|e| matches!(e, Event::GiveItems { stack, .. } if stack.count == 1)));
    assert_eq!((held(&d, g), lying(&d)), (1, 0));
    let track: Vec<_> = d.world.entities().iter().filter(|(e, _)| d.world.entities().locate(*e).unwrap().0 == Class::Track).map(|e| e.0).collect();
    track.into_iter().for_each(|entity| d.act(ActionKind::Mine { entity }));
    d.run(30);
    assert_eq!(lying(&d), 1);
}
