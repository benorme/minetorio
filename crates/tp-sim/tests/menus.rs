//! What the menus of machines ask for: sorting storage, throwing fluid away,
//! colours, and the tally of turrets. All names and numbers are invented.

use tp_base::*;
use tp_sim::action::{role, ANY_BOX};
use tp_sim::combat_protos::HP;
use tp_sim::proto::FLUID_ONE;
use tp_sim::rail_sched::*;
use tp_sim::rail_testing::{rail_protos, with_rails, Pen};
use tp_sim::rail_view::NO_COLOUR;
use tp_sim::signals::SignalKind;
use tp_sim::testing::{self as t, Driver, PLAIN, PLAYER};
use tp_sim::testing_combat as foes;
use tp_sim::testing_fluids::{self as wet, pour, GRUEL, ICHOR};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const FINE: QualityId = QualityId(0);

fn refused(d: &mut Driver) -> Vec<u8> {
    let why = |e| if let Event::ActionRejected { reason, .. } = e { Some(reason) } else { None };
    d.events().into_iter().filter_map(why).collect()
}

/// Run `play` step by step, 20 ticks each, in three worlds: one that goes on, one that
/// is saved and loaded before every step, and one that starts over. They must agree.
fn agrees(start: impl Fn() -> Driver, steps: &[&dyn Fn(&mut Driver)]) {
    let (mut a, mut b, mut c) = (start(), start(), start());
    for (k, step) in steps.iter().enumerate() {
        b = b.resume(World::load(&b.world.save()).expect("loads"));
        for d in [&mut a, &mut b, &mut c] {
            step(d);
            d.run(20);
        }
        assert_eq!(a.world.checksum(), b.world.checksum(), "after loading, step {k}");
        assert_eq!(a.world.checksum(), c.world.checksum(), "a second run, step {k}");
    }
    assert_eq!(a.world.save(), b.world.save());
}

// --- sorting --------------------------------------------------------------------

/// The test set with an order of display that is not that of the names.
fn listed(mut p: Prototypes) -> Prototypes {
    let first = ["ratchet", "plate-blank", "ash"].map(|n| (SignalKind::Item as u8, p.item(n).unwrap().0));
    p.signals.order = first.to_vec();
    p.index();
    p
}
fn put_at(d: &mut Driver, entity: EntityId, role: u8, slot: u16, item: &str, quality: QualityId, count: u32) {
    let stack = ItemStack { quality, ..d.stack(item, count) };
    d.act(ActionKind::PutStack { entity, role, slot, stack });
}
/// Name, quality and count by slot; an empty slot is `("", _, 0)`.
fn seen(d: &World, e: EntityId, role: u8) -> Vec<(String, u8, u32)> {
    let name = |s: &Slot| if s.count > 0 { d.protos().items.name(s.item.idx()).to_string() } else { String::new() };
    d.slots(e, role).unwrap().iter().map(|s| (name(s), s.quality.0, s.count)).collect()
}
fn full(list: &[(&str, QualityId, u32)], slots: usize) -> Vec<(String, u8, u32)> {
    let mut v: Vec<_> = list.iter().map(|&(n, q, c)| (n.to_string(), q.0, c)).collect();
    v.resize(slots, (String::new(), 0, 0));
    v
}
fn mess(d: &mut Driver, e: EntityId) {
    for (slot, item, quality, count) in [
        (0, "ash", PLAIN, 10),
        (2, "ratchet", FINE, 5),
        (3, "murk-lump", PLAIN, 50),
        (5, "ash", PLAIN, 45),
        (6, "ratchet", PLAIN, 50),
        (8, "plate-blank", PLAIN, 30),
        (9, "ratchet", PLAIN, 1),
    ] {
        put_at(d, e, role::MAIN, slot, item, quality, count);
    }
}
const TIDY: [(&str, QualityId, u32); 7] = [
    ("ratchet", PLAIN, 50),
    ("ratchet", PLAIN, 1),
    ("ratchet", FINE, 5),
    ("plate-blank", PLAIN, 30),
    ("ash", PLAIN, 50),
    ("ash", PLAIN, 5),
    ("murk-lump", PLAIN, 50),
];

#[test]
fn a_chest_is_sorted_as_items_are_displayed() {
    let mut d = Driver::new(listed(t::protos()));
    d.build("bin", 0, 0);
    d.build("bench-slow", 5, 5);
    d.run(1);
    let (bin, bench) = (d.at(0, 0), d.at(5, 5));
    mess(&mut d, bin);
    d.act(ActionKind::Sort { entity: bin, role: role::MAIN });
    d.run(1);
    assert!(refused(&mut d).is_empty());
    assert_eq!(seen(&d.world, bin, role::MAIN), full(&TIDY, 40));

    // The limit and filters stay, and nothing crosses the limit: the lumps' own
    // slot stays empty while they lie behind it.
    let item = d.world.protos().item("murk-lump").unwrap();
    d.act(ActionKind::SetFilter { entity: bin, role: role::MAIN, slot: 1, item });
    d.act(ActionKind::SetBar { entity: bin, role: role::MAIN, bar: 5 });
    d.act(ActionKind::Sort { entity: bin, role: role::MAIN });
    d.run(1);
    // Before it: the five kinds that lay there. The lumps' slot held one of them,
    // which had nowhere to go, since no slot was empty.
    let kinds = |v: &[(String, u8, u32)]| v.iter().map(|s| (s.0.clone(), s.1, s.2)).filter(|s| s.2 > 0).collect::<Vec<_>>();
    let now = seen(&d.world, bin, role::MAIN);
    let sorted = |mut v: Vec<(String, u8, u32)>| { v.sort(); v };
    assert_eq!(sorted(kinds(&now[..5])), sorted(full(&TIDY[..5], 5)));
    assert_eq!(kinds(&now[5..]), full(&TIDY[5..], 2));
    assert_eq!((d.world.bar(bin, role::MAIN), d.world.filter(bin, role::MAIN, 1)), (Some(5), item));

    // Machines have their own places for things, and nothing is nothing.
    d.act(ActionKind::Sort { entity: bench, role: role::INPUT });
    d.act(ActionKind::Sort { entity: bench, role: role::MAIN });
    d.act(ActionKind::Sort { entity: bin, role: role::TRASH });
    d.act(ActionKind::Sort { entity: EntityId(99), role: role::MAIN });
    d.run(1);
    let no = Reject::NotSupported as u8;
    assert_eq!(refused(&mut d), [no, no, no, Reject::NoSuchEntity as u8]);
}

#[test]
fn an_arm_that_waits_for_a_slot_gets_the_one_sorting_frees() {
    let mut d = Driver::new(t::protos());
    d.build("crate", 0, 0);
    d.build("claw", 1, 0);
    d.build("bin", 2, 0);
    d.run(1);
    let (into, from) = (d.at(0, 0), d.at(2, 0));
    d.act(ActionKind::Rotate { entity: d.at(1, 0), dir: Dir::E });
    for (slot, item) in [(0, "ash"), (1, "ash"), (2, "ratchet"), (3, "murk-lump")] {
        put_at(&mut d, into, role::MAIN, slot, item, PLAIN, 20);
    }
    d.run(1);
    d.put(from, role::MAIN, "peat-brick", 3);
    d.run(300);
    assert_eq!(d.count(into, role::MAIN, "peat-brick"), 0, "no slot for it");
    d.act(ActionKind::Sort { entity: into, role: role::MAIN });
    d.run(300);
    assert_eq!(d.count(into, role::MAIN, "peat-brick"), 3);
}

/// To wait at "pit" and go on to "mill".
fn orders(d: &mut Driver, entity: EntityId, wait: WaitCond) {
    let leg = |name: &str, wait| TrainRecord { station: name.into(), rail: EntityId::NONE, wait, ..Default::default() };
    let records = vec![leg("pit", vec![WaitFor { or: false, cond: wait }]), leg("mill", vec![])];
    d.act(ActionKind::SetSchedule { entity, schedule: TrainSchedule { records, interrupts: vec![] }, current: 0 });
}
/// A train of a hauler and a tub that waits at a stop for `wait` and then leaves.
fn halted(wait: WaitCond) -> (Driver, EntityId, EntityId) {
    halted_with(listed(rail_protos()), "tub", wait)
}
fn halted_with(p: Prototypes, car: &str, wait: WaitCond) -> (Driver, EntityId, EntityId) {
    let mut d = Driver::new(p);
    let mut pen = Pen::new(0, 0, Dir::E);
    pen.ahead(20).stop().ahead(20).stop();
    pen.laid.sort_by_key(|l| !l.name.contains("tieway"));
    let build = |d: &mut Driver, name: &str, pos, dir| {
        let proto = d.world.protos().entity(name).unwrap();
        d.act(ActionKind::Build { surface: S, proto, pos, dir, quality: PLAIN, force: PLAYER });
    };
    pen.laid.iter().for_each(|l| build(&mut d, &l.name, l.pos, l.dir));
    let (hauler, tub) = (EntityId(pen.laid.len() as u32), EntityId(pen.laid.len() as u32 + 1));
    build(&mut d, "hauler", Pos::new(24 * FX, 0), Dir::E);
    build(&mut d, car, Pos::new(17 * FX, 0), Dir::E);
    d.run(1);
    let stops: Vec<_> = (0..hauler.0).map(EntityId).filter(|&e| d.world.stop_view(e).is_some()).collect();
    for (e, name) in stops.iter().zip(["pit", "mill"]) {
        d.act(ActionKind::SetStop { entity: *e, name: name.into(), limit: u32::MAX, priority: 50, enabled: true });
    }
    d.put(hauler, role::FUEL, "peat-brick", 20);
    orders(&mut d, tub, wait);
    d.act(ActionKind::SetTrainManual { entity: tub, manual: false });
    d.run(1);
    assert!(refused(&mut d).is_empty());
    for _ in 0..2000 {
        if d.world.train_view(tub).unwrap().state == tp_rail::TrainState::WaitStop {
            return (d, hauler, tub);
        }
        d.run(1);
    }
    panic!("it never came to the stop");
}

#[test]
fn a_wagon_is_sorted_and_its_train_waits_on() {
    let (mut d, hauler, tub) = halted(WaitCond::Inactivity { ticks: 200 });
    mess(&mut d, tub);
    d.run(150);
    d.act(ActionKind::Sort { entity: tub, role: role::MAIN });
    d.act(ActionKind::Sort { entity: hauler, role: role::FUEL });
    d.run(1);
    assert_eq!(refused(&mut d), [Reject::NotSupported as u8]);
    assert_eq!(seen(&d.world, tub, role::MAIN), full(&TIDY, 10));
    let waits = |d: &Driver| d.world.train_view(tub).unwrap().state == tp_rail::TrainState::WaitStop;
    d.run(40);
    assert!(waits(&d));
    d.run(20);
    assert!(!waits(&d), "sorting is no activity");

    // Neither is moving the limit, nor a filter; but another item is.
    for more in [false, true] {
        let (mut d, _, tub) = halted(WaitCond::Inactivity { ticks: 200 });
        mess(&mut d, tub);
        d.run(100);
        d.act(ActionKind::SetBar { entity: tub, role: role::MAIN, bar: 9 });
        d.run(50);
        let item = d.world.protos().item("ash").unwrap();
        d.act(ActionKind::SetFilter { entity: tub, role: role::MAIN, slot: 7, item });
        if more {
            put_at(&mut d, tub, role::MAIN, 5, "ash", PLAIN, 1);
        }
        d.run(60);
        assert_eq!(waits(&d), more);
    }

    // What lies behind the limit does not come before it.
    let (mut d, _, tub) = halted(WaitCond::Full {});
    d.act(ActionKind::SetBar { entity: tub, role: role::MAIN, bar: 2 });
    put_at(&mut d, tub, role::MAIN, 0, "ash", PLAIN, 25);
    put_at(&mut d, tub, role::MAIN, 1, "ash", PLAIN, 24);
    put_at(&mut d, tub, role::MAIN, 4, "ash", PLAIN, 50);
    d.act(ActionKind::Sort { entity: tub, role: role::MAIN });
    d.run(100);
    assert!(waits(&d));
    assert_eq!(seen(&d.world, tub, role::MAIN).iter().map(|s| s.2).collect::<Vec<_>>()[..4], [49, 0, 50, 0]);
    put_at(&mut d, tub, role::MAIN, 0, "ash", PLAIN, 1);
    put_at(&mut d, tub, role::MAIN, 1, "ash", PLAIN, 50);
    d.run(5);
    assert!(!waits(&d));
}

#[test]
fn sorting_agrees_after_loading_and_in_a_second_run() {
    let start = || {
        let (mut d, _, tub) = halted(WaitCond::Inactivity { ticks: 70 });
        d.build("bin", 0, 9);
        d.run(1);
        mess(&mut d, tub);
        d
    };
    let tub = halted(WaitCond::Full {}).2;
    agrees(start, &[
        &|d| { let e = d.at(0, 9); mess(d, e) },
        &|d| d.act(ActionKind::Sort { entity: tub, role: role::MAIN }),
        &|d| d.act(ActionKind::Sort { entity: d.at(0, 9), role: role::MAIN }),
        &|d| d.take(d.at(0, 9), role::MAIN, 20),
        &|d| d.act(ActionKind::Sort { entity: d.at(0, 9), role: role::MAIN }),
        &|_| {},
    ]);
}

// --- throwing fluid away -----------------------------------------------------------

fn flush(d: &mut Driver, entity: EntityId, slot: u8, all: bool) {
    d.act(ActionKind::Flush { entity, slot, all });
    d.run(1);
}
/// What lies in the pipes and in machines, in whole units.
fn held(d: &Driver, f: FluidId) -> u64 {
    d.world.fluid_totals()[f.idx()] / FLUID_ONE
}

#[test]
fn a_tank_is_emptied_alone_or_with_all_it_is_joined_to() {
    let mut d = Driver::new(wet::protos());
    d.build("vat", 0, 0);
    (3..8).for_each(|x| d.build("duct", x, 2)); // where the tank opens to the east
    d.build("crate", 20, 0);
    d.run(1);
    let (vat, duct) = (d.at(0, 0), d.at(3, 2));
    pour(&mut d.world, vat, 0, GRUEL, 10_000 * FLUID_ONE);
    let v = d.world.fluid_view(vat, 0).unwrap();
    assert_eq!((v.total, v.total_capacity), (10_000 * FLUID_ONE, 25_500 * FLUID_ONE));

    flush(&mut d, duct, 0, false);
    let left = d.world.fluid_view(vat, 0).unwrap();
    let gone = 10_000 * FLUID_ONE - left.total;
    assert_eq!(gone, 10_000 * FLUID_ONE * 100 / 25_500, "a duct holds that much of it");
    flush(&mut d, vat, 0, false);
    let few = d.world.fluid_view(duct, 0).unwrap().total;
    assert!(few < 200 * FLUID_ONE && few > 0, "{few}");
    flush(&mut d, duct, ANY_BOX, true);
    let v = d.world.fluid_view(vat, 0).unwrap();
    assert_eq!((v.total, v.fluid), (0, FluidId::NONE));
    // It is not in the books, and any fluid may come now.
    assert_eq!(d.world.stats().fluid_used(GRUEL), 0);
    assert_eq!(pour(&mut d.world, vat, 0, ICHOR, FLUID_ONE), FLUID_ONE);
    flush(&mut d, vat, 0, true);
    flush(&mut d, vat, 0, true); // Empty already.
    assert_eq!(refused(&mut d), []);

    flush(&mut d, vat, 1, true);
    let chest = d.at(20, 0);
    flush(&mut d, chest, ANY_BOX, false);
    flush(&mut d, EntityId(99), 0, false);
    let no = Reject::NotSupported as u8;
    assert_eq!(refused(&mut d), [no, no, Reject::NoSuchEntity as u8]);
}

/// A machine that has filled the duct at its way out and itself.
fn choked() -> (Driver, EntityId) {
    let mut d = Driver::new(wet::protos());
    d.build("bench-wet", 0, 0);
    (-4..0).for_each(|y| d.build("duct", 0, y));
    d.build("duct", 0, 3);
    d.run(1);
    let bench = d.at(0, 0);
    d.recipe(bench, "t-stew");
    d.run(1);
    for _ in 0..80 {
        pour(&mut d.world, bench, 0, GRUEL, 200 * FLUID_ONE);
        d.run(100);
    }
    (d, bench)
}

#[test]
fn a_machine_loses_what_it_keeps_in_the_box_and_goes_on() {
    let (mut d, bench) = choked();
    let made = |d: &Driver| d.world.stats().fluid_made(ICHOR) / FLUID_ONE;
    let own = |d: &Driver| d.world.crafter_fluids(bench).map(|(a, b)| (a[0] / FLUID_ONE, b[0] / FLUID_ONE)).unwrap();
    let before = made(&d);
    assert!(own(&d).1 >= 20 && own(&d).0 >= 20, "{:?}", own(&d));
    d.run(500);
    assert_eq!(made(&d), before, "it stands full");
    let pipes = held(&d, ICHOR);
    flush(&mut d, bench, 1, false);
    assert_eq!(refused(&mut d), []);
    assert!(held(&d, ICHOR) <= pipes / 2, "{} of {pipes}", held(&d, ICHOR));
    d.run(500);
    assert!(made(&d) > before, "there is room again");

    // It keeps its supply in a box of its own: with "all", too, the pipe beside it
    // is not emptied.
    let (there, mine) = (held(&d, GRUEL), own(&d).0);
    flush(&mut d, bench, 0, true);
    let left = held(&d, GRUEL);
    assert!(left < there && there - left <= mine + 1, "{left} of {there}, {mine} its own");
    // The same with what it makes.
    let (there, mine) = (held(&d, ICHOR), own(&d).1);
    flush(&mut d, bench, 1, true);
    assert!(held(&d, ICHOR) + mine + 1 >= there, "{} of {there}, {mine} its own", held(&d, ICHOR));
    // With the pipe emptied as well, nothing is left to begin another craft with.
    let duct = d.at(0, -1);
    flush(&mut d, duct, 0, true);
    flush(&mut d, bench, 0, true);
    assert_eq!((own(&d).0, held(&d, GRUEL)), (0, 0));
    d.run(200);
    let stuck = made(&d);
    d.run(500);
    assert_eq!(made(&d), stuck);
    pour(&mut d.world, bench, 0, GRUEL, 200 * FLUID_ONE);
    flush(&mut d, bench, 1, true);
    d.run(500);
    assert!(made(&d) > stuck, "it takes from the pipes as before");
    // A box its recipe has no use for is not there.
    d.recipe(bench, "press-ratchet");
    d.run(1);
    flush(&mut d, bench, ANY_BOX, true);
    assert_eq!(refused(&mut d), [Reject::NotSupported as u8]);
}

/// A train with a fluid wagon at a stop, and a tank whose pump fills it.
fn loading(wait: WaitCond) -> (Driver, EntityId, EntityId) {
    let (mut d, hauler, bowser) = halted_with(with_rails(wet::protos()), "bowser", wait);
    d.build("vat", 27, -6);
    d.build_dir("shunt", 29, -3, Dir::S);
    d.run(1);
    assert_eq!(refused(&mut d), []);
    (d, hauler, bowser)
}

#[test]
fn a_wagon_is_emptied_at_a_stop_and_on_the_way() {
    let (mut d, hauler, bowser) = loading(WaitCond::Full {});
    let vat = d.at(27, -6);
    let on_board = |d: &Driver| d.world.wagon_fluid(bowser).map(|(f, n)| (f, n / FLUID_ONE)).unwrap();
    let waits = |d: &Driver| d.world.train_view(bowser).unwrap().state == tp_rail::TrainState::WaitStop;
    pour(&mut d.world, vat, 0, GRUEL, 500 * FLUID_ONE);
    d.run(300);
    let some = on_board(&d);
    assert!(waits(&d) && some.0 == GRUEL && some.1 > 300, "{some:?}");
    // Its part alone; the pump's end is joined to it and shares the rest.
    flush(&mut d, bowser, 0, false);
    let few = on_board(&d);
    assert!(few.1 < some.1 / 3, "{few:?} of {some:?}");
    flush(&mut d, bowser, ANY_BOX, true);
    assert_eq!(on_board(&d).1, 0, "but for the dregs the pump still brings");
    flush(&mut d, vat, 0, true);
    flush(&mut d, bowser, 0, true);
    assert_eq!(on_board(&d), (FluidId::NONE, 0));

    pour(&mut d.world, vat, 0, ICHOR, 5_000 * FLUID_ONE);
    d.run(200);
    assert!(!waits(&d), "full, it left");
    assert_eq!(on_board(&d), (ICHOR, 900));
    flush(&mut d, bowser, 0, false);
    assert_eq!(on_board(&d), (FluidId::NONE, 0));
    assert_eq!(refused(&mut d), []);

    flush(&mut d, hauler, 0, true);
    flush(&mut d, bowser, 1, true);
    assert_eq!(refused(&mut d), [Reject::NotSupported as u8; 2]);

    // A train that waits to be empty hears of it.
    let (mut d, _, bowser) = loading(WaitCond::Full {});
    let vat = d.at(27, -6);
    pour(&mut d.world, vat, 0, GRUEL, 500 * FLUID_ONE);
    d.run(300);
    orders(&mut d, bowser, WaitCond::Empty {});
    d.run(100);
    let waits = |d: &Driver| d.world.train_view(bowser).unwrap().state == tp_rail::TrainState::WaitStop;
    flush(&mut d, vat, 0, true); // or the pump would go on
    d.run(5);
    assert!(waits(&d));
    flush(&mut d, bowser, 0, true);
    d.run(5);
    assert!(!waits(&d));
}

#[test]
fn flushing_agrees_after_loading_and_in_a_second_run() {
    let bench = choked().1;
    agrees(|| choked().0, &[
        &|d| d.act(ActionKind::Flush { entity: bench, slot: 1, all: false }),
        &|_| {},
        &|d| d.act(ActionKind::Flush { entity: bench, slot: 0, all: true }),
        &|d| { pour(&mut d.world, bench, 0, GRUEL, 150 * FLUID_ONE); },
        &|d| d.act(ActionKind::Flush { entity: d.at(0, -2), slot: 0, all: false }),
        &|d| d.act(ActionKind::Flush { entity: bench, slot: ANY_BOX, all: true }),
        &|_| {},
    ]);
    let (_, _, bowser) = loading(WaitCond::Full {});
    agrees(|| loading(WaitCond::Full {}).0, &[
        &|d| { let vat = d.at(27, -6); pour(&mut d.world, vat, 0, GRUEL, 400 * FLUID_ONE); },
        &|d| d.act(ActionKind::Flush { entity: bowser, slot: 0, all: false }),
        &|_| {},
        &|d| d.act(ActionKind::Flush { entity: bowser, slot: 0, all: true }),
        &|d| { let vat = d.at(27, -6); pour(&mut d.world, vat, 0, GRUEL, 4_000 * FLUID_ONE); },
        &|_| {},
        &|_| {},
        &|d| d.act(ActionKind::Flush { entity: bowser, slot: 0, all: true }),
        &|_| {},
    ]);
}

// --- colours ------------------------------------------------------------------------

#[test]
fn stops_and_carriages_keep_their_colour() {
    let (mut d, hauler, tub) = halted(WaitCond::Full {});
    let of = |w: &World, n: usize| (0..hauler.0).map(EntityId).filter(|&e| w.stop_view(e).is_some()).nth(n).unwrap();
    let (stop, other) = (of(&d.world, 0), of(&d.world, 1));
    let paint = |d: &mut Driver, entity, colour| d.act(ActionKind::SetColour { entity, colour });
    assert_eq!([stop, hauler, tub].map(|e| d.world.colour(e)), [Some(NO_COLOUR); 3]);
    paint(&mut d, stop, 0x12_AB_40);
    paint(&mut d, hauler, 0);
    paint(&mut d, tub, 0xFF_FFFF);
    d.run(1);
    let told = d.events().into_iter().filter_map(|e| if let Event::EntityChanged { entity, .. } = e { Some(entity) } else { None });
    assert_eq!(told.collect::<Vec<_>>(), [stop, hauler, tub]);
    let seen = |w: &World| [stop, other, hauler, tub].map(|e| w.colour(e).unwrap());
    assert_eq!(seen(&d.world), [0x12_AB_40, NO_COLOUR, 0, 0xFF_FFFF]);

    // Its other settings leave it alone, and so do saving and coming loose.
    d.act(ActionKind::SetStop { entity: stop, name: "quay".into(), limit: 2, priority: 9, enabled: true });
    d.act(ActionKind::PartTrain { entity: hauler });
    d.run(1);
    let mut d = d.resume(World::load(&d.world.save()).unwrap());
    assert_eq!(seen(&d.world), [0x12_AB_40, NO_COLOUR, 0, 0xFF_FFFF]);
    paint(&mut d, stop, NO_COLOUR);
    paint(&mut d, tub, 0x100_0000); // no colour either
    d.run(1);
    assert_eq!(seen(&d.world), [NO_COLOUR, NO_COLOUR, 0, NO_COLOUR]);
    assert_eq!(refused(&mut d), []);

    paint(&mut d, EntityId(0), 1); // Track.
    paint(&mut d, EntityId(9999), 1);
    d.run(1);
    assert_eq!(refused(&mut d), [Reject::NotSupported as u8, Reject::NoSuchEntity as u8]);
}

#[test]
fn colours_agree_after_loading_and_in_a_second_run() {
    let (d, hauler, tub) = halted(WaitCond::Full {});
    let stop = (0..hauler.0).map(EntityId).find(|&e| d.world.stop_view(e).is_some()).unwrap();
    let paint = |d: &mut Driver, entity, colour| d.act(ActionKind::SetColour { entity, colour });
    let sum = d.world.checksum();
    agrees(|| halted(WaitCond::Full {}).0, &[
        &|d| paint(d, stop, 0x33_44_55),
        &|d| { assert_ne!(d.world.checksum(), sum); paint(d, tub, 7) },
        &|d| paint(d, hauler, 0xC0_FF_EE),
        &|d| paint(d, stop, NO_COLOUR),
    ]);
}

// --- what turrets did -----------------------------------------------------------------

/// Two kinds of turrets, a hive, and creatures on their way to them.
fn front() -> (Driver, [EntityId; 3]) {
    let mut d = Driver::new(foes::add(t::protos()));
    let turf = d.world.protos().tile("turf").unwrap();
    for (cx, cy) in (-3..=5).flat_map(|x| (-3..=3).map(move |y| (x, y))) {
        d.act(ActionKind::SetTiles { surface: S, cx, cy, tiles: vec![turf; 1024] });
    }
    d.act(ActionKind::DebugHive { force: foes::HIVE, evolution: 0 });
    for (name, y) in [("zzz-popper", 0), ("zzz-lamp", 6), ("zzz-popper", 12)] {
        d.build(name, 0, y);
    }
    d.run(1);
    let line = [0, 6, 12].map(|y| d.at(0, y));
    d.put(line[0], role::AMMO, "zzz-pellets", 20);
    assert_eq!(refused(&mut d), []);
    (d, line)
}
fn raid(d: &mut Driver, name: &str, count: u32) {
    let proto = d.world.protos().entity(name).unwrap();
    d.act(ActionKind::DebugCreatures { surface: S, proto, pos: Pos::from_tile(14, 3), count, force: foes::HIVE, raid: true });
}
fn tally(w: &World, line: [EntityId; 3]) -> [(u32, u64); 3] {
    line.map(|e| w.turret_view(e).map(|v| (v.kills, v.dealt)).unwrap())
}

#[test]
fn turrets_count_what_they_kill() {
    let (mut d, line) = front();
    assert_eq!(tally(&d.world, line), [(0, 0); 3]);
    raid(&mut d, "zzz-nipper", 12);
    let mut dead = 0;
    for _ in 0..40 {
        d.run(20);
        dead += d.events().iter().filter(|e| matches!(e, Event::CreatureDied { .. })).count() as u32;
    }
    let done = tally(&d.world, line);
    assert_eq!(dead, 12);
    assert_eq!(done.iter().map(|t| t.0).sum::<u32>(), dead);
    // At least the sixteen points each had, and what the last blows were too much.
    let dealt = done.iter().map(|t| t.1).sum::<u64>();
    assert!((12 * 16 * HP..12 * 40 * HP).contains(&dealt), "{}", dealt / HP);
    assert!(done[0].0 > 0 && done[1].0 > 0, "{done:?}");
    assert_eq!(done[2], (0, 0), "it has no magazines");
    // It is the turret's own: kept by a save, gone with it.
    let mut d = d.resume(World::load(&d.world.save()).unwrap());
    assert_eq!(tally(&d.world, line), done);
    d.act(ActionKind::Mine { entity: line[0] });
    d.build("zzz-popper", 0, 0);
    d.run(2);
    let new = d.at(0, 0);
    assert_eq!(d.world.turret_view(new).map(|v| (v.kills, v.dealt)), Some((0, 0)));
}

#[test]
fn tallies_agree_after_loading_and_in_a_second_run() {
    let (_, line) = front();
    let some = |d: &Driver| tally(&d.world, line).iter().map(|t| t.1).sum::<u64>();
    agrees(|| front().0, &[
        &|d| raid(d, "zzz-nipper", 10),
        &|d| raid(d, "zzz-gnasher", 4),
        &|_| (),
        &|d| { assert!(some(d) > 0); d.put(line[2], role::AMMO, "zzz-pellets", 5) },
        &|d| d.act(ActionKind::DebugDamage { entity: line[1], kind: 0, amount: 10_000 }),
        &|_| (),
        &|_| (),
    ]);
}
