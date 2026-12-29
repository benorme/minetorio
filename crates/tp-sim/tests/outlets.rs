//! Machines that put their goods out by themselves, held to what was recorded.
//! The undoer makes two plates and a ratchet of a bead in 30 ticks.

use std::sync::Arc;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);

fn yard(belt_stack: u32) -> Driver {
    let mut b = t::builder(Arc::new(t::protos()), 5);
    b.surface("", Pos::default(), Day::default());
    b.free_power(S);
    let turf = b.protos().tile("turf").unwrap();
    b.tiles(S, 0, 0, &[turf; 1024]);
    b.force(t::PLAYER).bonuses.belt_stack = belt_stack;
    Driver::new(t::protos()).resume(b.finish())
}
/// The undoer over (4..6, 5..9), its way out over (4, 4).
fn undoer(d: &mut Driver) -> EntityId {
    d.build("undoer", 4, 5);
    d.run(1);
    d.at(4, 5)
}
fn feed(d: &mut Driver, e: EntityId, n: u32) {
    d.put(e, role::INPUT, "glow-bead", n);
}
/// Have it know what is in front of it, as it does once something was left inside.
fn used(d: &mut Driver, e: EntityId) {
    feed(d, e, 1);
    d.run(40);
    let from = d.world.crafter_view(e).unwrap().cycles;
    feed(d, e, 1);
    d.run(40);
    assert_eq!(d.world.crafter_view(e).unwrap().cycles, from + 1);
    while t::take(&mut d.world, e, 100).count > 0 {}
    assert_eq!(inside(d, e), [0, 0]);
}
fn belt(d: &mut Driver, x: std::ops::Range<i32>, dir: Dir) {
    for x in x {
        d.build_dir("slatway", x, 4, dir);
    }
}
/// What lies on the belts: units from the corner of the outlet's tile, item, how many.
fn on_belt(d: &Driver) -> Vec<(i32, i32, ItemId, u8)> {
    let mut v = vec![];
    let all = surface::TileRect { x0: 0, y0: 0, w: 32, h: 32 };
    d.world.visit_belt_items(S, all, |i| v.push((i.pos.x - 4 * FX, i.pos.y - 4 * FX, i.payload.item(), i.payload.count())));
    v.sort_unstable_by_key(|i| std::cmp::Reverse(i.0));
    v
}
fn inside(d: &Driver, e: EntityId) -> [u32; 2] {
    ["plate-blank", "ratchet"].map(|i| d.count(e, role::OUTPUT, i))
}
fn lying(d: &Driver) -> u32 {
    d.world.lying().map(|l| l.2.count).sum()
}
fn quiet(d: &mut Driver) -> bool {
    d.world.set_timing(false);
    d.run(200);
    d.world.stage_times().woken + d.world.stage_times().events_fired == 0
}

/// Recorded: the very first craft comes a tick late.
#[test]
fn a_chest_gets_the_whole_craft_in_the_tick_it_ends() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    d.build("bin", 4, 4);
    feed(&mut d, e, 3);
    let bin = |d: &Driver| ["plate-blank", "ratchet"].map(|i| d.count(d.at(4, 4), role::MAIN, i));
    let (mut seen, mut late) = (vec![], 0);
    for tick in 0..100 {
        d.run(1);
        late += (inside(&d, e) != [0, 0]) as u32;
        if seen.last().is_none_or(|s: &(i32, _)| s.1 != bin(&d)) {
            seen.push((tick, bin(&d)));
        }
    }
    assert_eq!(late, 1);
    assert_eq!(seen.iter().map(|s| s.1).collect::<Vec<_>>(), [[0, 0], [2, 1], [4, 2], [6, 3]]);
    assert_eq!((seen[2].0 - seen[1].0, seen[3].0 - seen[2].0), (29, 30));
}

/// Two kinds at once, the third piece as soon as there is room, eight ticks later.
#[test]
fn a_belt_gets_one_piece_of_two_kinds_and_then_one_after_the_other() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    belt(&mut d, 4..20, Dir::E);
    used(&mut d, e);
    d.run(200);
    feed(&mut d, e, 1);
    d.run(29);
    while on_belt(&d).last().is_none_or(|i| i.0 > FX) {
        d.run(1);
    }
    let [plate, ratchet] = ["plate-blank", "ratchet"].map(|i| d.stack(i, 0).item);
    let now: Vec<_> = on_belt(&d).into_iter().filter(|i| i.0 < FX).collect();
    let before = on_belt(&d).len();
    assert_eq!(now.iter().map(|i| (i.0, i.2, i.3)).collect::<Vec<_>>(), [(166 + 8, plate, 1), (102 + 8, ratchet, 1)]);
    assert!(now.iter().all(|i| i.1 > FX / 2), "the near lane");
    assert_eq!(inside(&d, e), [1, 0]);
    let mut ticks = 0;
    while on_belt(&d).len() == before {
        d.run(1);
        ticks += 1;
    }
    assert_eq!(ticks, 8);
    assert_eq!(inside(&d, e), [0, 0]);
}

/// Recorded: until it knows the belt that gets the first kind first, one by one.
#[test]
fn the_very_first_craft_goes_out_slot_by_slot() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    belt(&mut d, 4..20, Dir::E);
    feed(&mut d, e, 1);
    d.run(60);
    let [plate, ratchet] = ["plate-blank", "ratchet"].map(|i| d.stack(i, 0).item);
    assert_eq!(on_belt(&d).iter().map(|i| i.2).collect::<Vec<_>>(), [plate, plate, ratchet]);
}

#[test]
fn research_lets_it_lay_piles_of_one_kind() {
    let mut d = yard(3);
    let e = undoer(&mut d);
    belt(&mut d, 4..20, Dir::E);
    feed(&mut d, e, 1);
    d.run(40);
    let [plate, ratchet] = ["plate-blank", "ratchet"].map(|i| d.stack(i, 0).item);
    assert_eq!(on_belt(&d).iter().map(|i| (i.2, i.3)).collect::<Vec<_>>(), [(plate, 2), (ratchet, 1)]);
}

/// It goes on until a craft would not fit its slots, costs nothing from then on,
/// and gives the first slot away first when there is room again.
#[test]
fn a_full_belt_stops_it_when_it_is_full_itself() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    belt(&mut d, 4..5, Dir::E);
    feed(&mut d, e, 100);
    d.run(30 * 70);
    assert_eq!(d.world.crafter_view(e).unwrap().state, CrafterState::OutputFull);
    assert!(quiet(&mut d));
    let (held, on) = (inside(&d, e), on_belt(&d).len());
    belt(&mut d, 5..12, Dir::E);
    d.run(20);
    assert!(on_belt(&d).len() > on);
    assert_eq!(inside(&d, e)[1], held[1], "the plates go first");
    assert!(inside(&d, e)[0] < held[0]);
}

/// Recorded: a machine that wants only one kind gets it, while what came out with
/// it is stuck.
#[test]
fn a_machine_takes_its_kind_past_one_that_is_stuck() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    d.build("study", 4, 2); // wants ratchets, which are in the second slot
    feed(&mut d, e, 3);
    d.run(100);
    assert_eq!(inside(&d, e), [6, 0]);
    assert_eq!(d.count(d.at(4, 4), role::INPUT, "ratchet"), 3);
}

/// Recorded: 120 of what stacks to 100, a stack and four of the largest hands.
#[test]
fn a_machine_is_filled_far_past_what_arms_bring() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    d.build("bench-slow", 4, 2);
    d.run(1);
    let next = d.at(4, 4);
    d.recipe(next, "string-beads"); // three plates and a ratchet in four seconds
    feed(&mut d, e, 200);
    let mut most = 0;
    for _ in 0..30 * 90 {
        d.run(1);
        most = most.max(d.count(next, role::INPUT, "plate-blank"));
    }
    assert_eq!(most, 100 + 4 * 5);
}

#[test]
fn bare_ground_takes_one_piece_and_the_next_when_it_is_gone() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    feed(&mut d, e, 3);
    d.run(100);
    assert_eq!((lying(&d), inside(&d, e)), (1, [5, 3]));
    assert!(quiet(&mut d));
    // An arm takes it away, and the next, and all of them.
    d.build_dir("claw", 3, 4, Dir::E);
    d.build("bin", 2, 4);
    d.run(9 * 24 + 60);
    assert_eq!((lying(&d), inside(&d, e)), (0, [0, 0]));
    assert_eq!(["plate-blank", "ratchet"].map(|i| d.count(d.at(2, 4), role::MAIN, i)), [6, 3]);
}

/// Recorded for an electric drill: one ore on the ground, one inside, and then
/// it stands; with an arm that clears it away it loses no time.
#[test]
fn a_drill_lays_one_ore_on_bare_ground() {
    let mut d = yard(0);
    d.build("auger", 4, 5); // drops on (5, 4)
    d.ore(4, 5, 3, 3, 1000);
    d.run(119);
    assert_eq!(lying(&d), 0);
    d.run(2);
    assert_eq!(lying(&d), 1);
    d.run(500);
    let made = |d: &Driver| d.world.stats().made(d.stack("murk-lump", 0).item);
    assert_eq!((lying(&d), made(&d)), (1, 2));
    assert_eq!(d.world.drill_view(d.at(4, 5)).unwrap().state, DrillState::OutputFull);
    assert!(quiet(&mut d));
    d.build_dir("claw", 5, 3, Dir::S);
    d.build("bin", 5, 2);
    let before = made(&d);
    d.run(1200);
    assert!((9..=10).contains(&(made(&d) - before)), "{}", made(&d) - before);
}

#[test]
fn it_finds_its_way_out_again_after_turning_and_loading() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    feed(&mut d, e, 1);
    d.run(40);
    let mut twin = d.resume(World::load(&d.world.save()).unwrap());
    for d in [&mut d, &mut twin] {
        assert_eq!((lying(d), inside(d, e)), (1, [1, 1]));
        d.act(ActionKind::Rotate { entity: e, dir: Dir(2) }); // refused, it has an aim
        d.act(ActionKind::Rotate { entity: e, dir: Dir::S });
        d.build("bin", 5, 9);
        d.run(3);
        assert_eq!(inside(d, e), [0, 0]);
        assert_eq!((lying(d), d.count(d.at(5, 9), role::MAIN, "plate-blank")), (1, 1));
    }
    assert_eq!(d.world.checksum(), twin.world.checksum());
    d.act(ActionKind::Mine { entity: e });
    d.run(5);
    assert!(d.world.crafter_view(e).is_none());
}

/// Recorded: while the next craft would not fit, arms bring nothing, although the
/// stock has long fallen below what they keep up; the ground takes one piece only.
#[test]
fn arms_feed_a_full_machine_again_when_a_craft_fits() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    d.build("crate", 7, 7);
    d.build_dir("claw", 6, 7, Dir::E);
    d.run(1);
    let from = d.at(7, 7);
    d.put(from, role::MAIN, "glow-bead", 200);
    let held = |d: &Driver| d.count(e, role::INPUT, "glow-bead");
    d.run(6000);
    assert_eq!(d.world.crafter_view(e).unwrap().state, CrafterState::OutputFull);
    let stock = held(&d);
    assert!(stock >= 2, "it was kept in stock while it worked");
    // Its beads go, its output stays full: no arm comes.
    d.take(e, role::INPUT, stock);
    d.run(300);
    assert_eq!(held(&d), 0);
    assert!(quiet(&mut d), "nobody looks at it");
    // Both kinds are full. Room for one is not enough, for both it is.
    let take = |d: &mut Driver, slot: u16| {
        d.act(ActionKind::TakeStack { entity: e, role: role::OUTPUT, slot, item: ItemId::NONE, count: 20 });
        d.run(100);
    };
    take(&mut d, 0);
    assert_eq!(held(&d), 0);
    take(&mut d, 1);
    assert!(held(&d) > 0);
}

/// Onto a splitter by turns; onto the one exit that has room; and on again once a splitter that let it use one only lets it use both.
#[test]
fn a_splitter_takes_it_on_by_turns() {
    let mut d = yard(0);
    let e = undoer(&mut d);
    d.build_dir("slat-fork", 4, 3, Dir::E);
    for y in [3, 4] {
        for x in 5..8 {
            d.build_dir("slatway", x, y, Dir::E);
        }
    }
    d.run(1);
    let rows = |d: &Driver| on_belt(d).iter().fold([0, 0], |[a, b], i| if i.1 < 0 { [a + 1, b] } else { [a, b + 1] });
    feed(&mut d, e, 4);
    d.run(400);
    assert_eq!(inside(&d, e), [0, 0]);
    assert_eq!(rows(&d), [6, 6], "three pieces of each of the four, one here and one there");
    // The side it lies on is full: everything goes to the other one, until that is full too.
    feed(&mut d, e, 30);
    d.run(3000);
    let full = rows(&d);
    assert!(full[0] == full[1] && inside(&d, e) != [0, 0] && quiet(&mut d), "{full:?}");
    d.act(ActionKind::Mine { entity: d.at(7, 3) });
    d.build_dir("slatway", 8, 3, Dir::E);
    d.run(1);
    d.build_dir("slatway", 7, 3, Dir::E);
    d.run(400);
    let more = rows(&d);
    assert!(more[0] > full[0] && more[1] == full[1], "{more:?} after {full:?}");
    // Only the near side is allowed, and it is full: that the far one gets room helps nobody, until both are allowed again.
    let fork = d.at(4, 3);
    let ash = d.world.protos().item("ash").unwrap();
    let only = |d: &mut Driver, filter| d.act(ActionKind::SetSplitter { entity: fork, in_side: 2, out_side: 2, filter });
    only(&mut d, ash);
    d.build_dir("slatway", 9, 3, Dir::E);
    d.run(400);
    assert!(quiet(&mut d));
    let still = rows(&d);
    only(&mut d, ItemId::NONE);
    d.run(400);
    let on = rows(&d);
    assert!(on[0] > still[0] && on[1] == still[1], "{on:?} after {still:?}");
}
