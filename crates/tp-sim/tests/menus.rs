//! What the menus of machines ask for: sorting storage, throwing fluid away,
//! colours, and the tally of turrets. All names and numbers are invented.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::rail_sched::*;
use tp_sim::rail_testing::{rail_protos, Pen};
use tp_sim::signals::SignalKind;
use tp_sim::testing::{self as t, Driver, PLAIN, PLAYER};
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

    // The limit and filters stay, and count.
    let item = d.world.protos().item("murk-lump").unwrap();
    d.act(ActionKind::SetFilter { entity: bin, role: role::MAIN, slot: 1, item });
    d.act(ActionKind::SetBar { entity: bin, role: role::MAIN, bar: 5 });
    d.act(ActionKind::Sort { entity: bin, role: role::MAIN });
    d.run(1);
    let mut want = full(&TIDY[..6], 40);
    want.insert(1, full(&TIDY[6..], 1).remove(0));
    want.pop();
    assert_eq!(seen(&d.world, bin, role::MAIN), want);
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

/// A train of a hauler and a tub that waits at a stop for `wait` and then leaves.
fn halted(wait: WaitCond) -> (Driver, EntityId, EntityId) {
    let mut d = Driver::new(listed(rail_protos()));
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
    build(&mut d, "tub", Pos::new(17 * FX, 0), Dir::E);
    d.run(1);
    let stops: Vec<_> = (0..hauler.0).map(EntityId).filter(|&e| d.world.stop_view(e).is_some()).collect();
    for (e, name) in stops.iter().zip(["pit", "mill"]) {
        d.act(ActionKind::SetStop { entity: *e, name: name.into(), limit: u32::MAX, priority: 50, enabled: true });
    }
    d.put(hauler, role::FUEL, "peat-brick", 20);
    let leg = |name: &str, wait| TrainRecord { station: name.into(), rail: EntityId::NONE, wait, ..Default::default() };
    let records = vec![leg("pit", vec![WaitFor { or: false, cond: wait }]), leg("mill", vec![])];
    d.act(ActionKind::SetSchedule { entity: tub, schedule: TrainSchedule { records, interrupts: vec![] }, current: 0 });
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

    // Two halves and a full stack behind the limit: only once sorted is it full.
    let (mut d, _, tub) = halted(WaitCond::Full {});
    d.act(ActionKind::SetBar { entity: tub, role: role::MAIN, bar: 1 });
    put_at(&mut d, tub, role::MAIN, 0, "ash", PLAIN, 25);
    put_at(&mut d, tub, role::MAIN, 4, "ash", PLAIN, 50);
    d.run(100);
    assert!(waits(&d));
    d.act(ActionKind::Sort { entity: tub, role: role::MAIN });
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
