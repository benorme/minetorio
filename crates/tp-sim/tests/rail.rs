//! Trains in the world: track, platforms, arms, fuel, schedules. All names and
//! numbers are invented.

use std::sync::Arc;
use tp_base::*;
use tp_rail::TrainState;
use tp_sim::action::role;
use tp_sim::entity::EntityInfo;
use tp_sim::proto::FLUID_ONE;
use tp_sim::rail_build::{CarSetup, StopSetup, TrainSetup};
use tp_sim::rail_sched::*;
use tp_sim::rail_testing::{rail_protos, with_rails, Laid, Pen};
use tp_sim::rail_view::TrainScan;
use tp_sim::surface::TileRect;
use tp_sim::testing::Driver;
use tp_sim::*;
use tp_sim::testing::PLAIN;

const S: SurfaceId = SurfaceId(0);

/// A list of things to place, by actions or by the builder, in order. A pen that begins at 0, 0 is one tile off the grid that
/// track keeps to, so everything is put down a tile further south than the numbers here say.
#[derive(Default, Clone)]
struct Plan(Vec<Laid>);
impl Plan {
    fn add(&mut self, p: &Pen) {
        self.0.extend(p.laid.iter().map(|l| Laid { pos: at(l.pos.x, l.pos.y), ..l.clone() }));
    }
    /// Signals need the track on both sides of them.
    fn track_first(mut self) -> Plan {
        self.0.sort_by_key(|l| !l.name.contains("tieway"));
        self
    }
    fn put(&mut self, name: &str, x: i32, y: i32, dir: Dir) {
        // North-west tile of a one-tile thing.
        self.0.push(Laid { name: name.into(), pos: at(x * FX + FX / 2, y * FX + FX / 2), dir });
    }
    fn car(&mut self, name: &str, x: i32, y: i32, dir: Dir) -> u32 {
        self.0.push(Laid { name: name.into(), pos: at(x * FX, y * FX), dir });
        self.0.len() as u32 - 1
    }
    fn ids(&self, name: &str) -> Vec<EntityId> {
        let named = self.0.iter().enumerate().filter(|(_, l)| l.name == name);
        named.map(|(i, _)| EntityId(i as u32)).collect()
    }
    fn act(&self, d: &mut Driver) {
        for l in &self.0 {
            let proto = d.world.protos().entity(&l.name).expect("known entity");
            d.act(ActionKind::Build { surface: S, proto, pos: l.pos, dir: l.dir, quality: PLAIN, force: tp_sim::testing::PLAYER });
        }
    }
    fn info(&self, l: &Laid, p: &Prototypes) -> EntityInfo {
        let proto = p.entity(&l.name).expect("known entity");
        EntityInfo { pos: l.pos, proto, surface: S, dir: l.dir, quality: PLAIN, force: tp_sim::testing::PLAYER }
    }
}

/// Where the world has what the plan has here.
fn at(x: i32, y: i32) -> Pos {
    Pos::new(x, y + FX)
}
fn clean(d: &mut Driver) {
    for e in d.events() {
        assert!(!matches!(e, Event::ActionRejected { .. }), "{e:?}");
    }
}

fn yard(p: &Plan) -> Driver {
    let mut d = Driver::new(rail_protos());
    p.act(&mut d);
    d.run(1);
    clean(&mut d);
    d
}

fn name_stop(d: &mut Driver, entity: EntityId, name: &str, limit: u32) {
    d.act(ActionKind::SetStop { entity, name: name.into(), limit, priority: 50, enabled: true });
}
fn orders(d: &mut Driver, entity: EntityId, records: Vec<TrainRecord>) {
    let schedule = TrainSchedule { records, interrupts: vec![] };
    d.act(ActionKind::SetSchedule { entity, schedule, current: 0 });
    d.act(ActionKind::SetTrainManual { entity, manual: false });
}
fn state(d: &Driver, e: EntityId) -> TrainState {
    d.world.train_view(e).expect("a train").state
}
fn until(d: &mut Driver, most: u32, what: impl Fn(&Driver) -> bool) -> u32 {
    for n in 0..most {
        if what(d) {
            return n;
        }
        d.run(1);
    }
    panic!("did not happen in {most} ticks")
}

/// An oval, clockwise, 120 tiles long inside, with a stop on each long side and
/// signals behind them. A hauler and two tubs stand on the top side.
fn oval() -> Plan {
    let mut p = Plan::default();
    let mut pen = Pen::new(0, 0, Dir::E);
    pen.ahead(20).stop().signal(false).ahead(20).signal(false).quarter(1).quarter(1);
    pen.signal(false).ahead(20).stop().signal(false).ahead(20).signal(false).quarter(1).quarter(1);
    assert_eq!((pen.at, pen.heading), (Pos::new(0, 0), Dir::E), "it closes");
    p.add(&pen);
    p.track_first()
}

/// The oval with chests and arms: tubs are filled at "pit" and emptied at
/// "mill". Returns the hauler, sources and sinks.
fn ferry(p: &mut Plan) -> (EntityId, Vec<EntityId>, Vec<EntityId>) {
    let (mut from, mut to) = (vec![], vec![]);
    // The leading joint rests at tile 38, so carriages stand at 36, 29 and 22.
    let y1 = p.0.iter().filter(|l| l.name == "halt").nth(1).unwrap().pos.y / FX + 1;
    let x1 = p.0.iter().filter(|l| l.name == "halt").nth(1).unwrap().pos.x / FX;
    for (k, mid) in [29, 22].into_iter().enumerate() {
        for dx in [-2, 1] {
            from.push(EntityId(p.0.len() as u32));
            p.put("bin", mid + dx, -3, Dir::N);
            p.put("claw-crank", mid + dx, -2, Dir::N);
            // Second stop, the other way round: carriages trail to the east.
            let mid = x1 + 3 + 7 * (k as i32 + 1);
            to.push(EntityId(p.0.len() as u32));
            p.put("bin", mid + dx, y1 + 2, Dir::N);
            p.put("claw-crank", mid + dx, y1 + 1, Dir::N);
        }
    }
    let hauler = EntityId(p.car("hauler", 24, 0, Dir::E));
    p.car("tub", 17, 0, Dir::E);
    p.car("tub", 10, 0, Dir::E);
    (hauler, from, to)
}

#[test]
fn a_pen_closes_and_the_world_sees_one_railway() {
    let d = yard(&oval());
    let s = d.world.rail_stats(S);
    assert_eq!((s.pieces, s.signals, s.stops, s.trains), (96, 5, 2, 0));
    assert_eq!((s.sections, s.blocks), (5, 5));
}

#[test]
fn carriages_couple_when_put_down_behind_each_other() {
    let mut p = oval();
    let (hauler, ..) = ferry(&mut p);
    let d = yard(&p);
    let v = d.world.train_view(hauler).unwrap();
    assert_eq!(v.cars, [hauler.0, hauler.0 + 1, hauler.0 + 2].map(EntityId));
    assert_eq!((v.manual, v.state), (true, TrainState::Manual));
    let c = d.world.carriage(hauler).unwrap();
    assert_eq!((c.pos, c.orientation, c.height), (at(24 * FX, 0), 16384, 0));
    assert_eq!(d.world.carriage(EntityId(hauler.0 + 2)).unwrap().pos, at(10 * FX, 0));
}

#[test]
fn arms_load_at_one_stop_and_unload_at_the_other() {
    let mut p = oval();
    let (hauler, from, to) = ferry(&mut p);
    let halts = p.ids("halt");
    let mut d = yard(&p);
    name_stop(&mut d, halts[0], "pit", 1);
    name_stop(&mut d, halts[1], "mill", 1);
    from.iter().for_each(|&b| d.put(b, role::MAIN, "murk-lump", 2000));
    d.put(hauler, role::FUEL, "peat-brick", 100);
    orders(&mut d, hauler, vec![
        TrainRecord::stop("pit", vec![WaitFor::and(WaitCond::Full {})]),
        TrainRecord::stop("mill", vec![WaitFor::and(WaitCond::Empty {}), WaitFor::and(WaitCond::Inactivity { ticks: 30 })]),
    ]);
    d.run(1);
    clean(&mut d);
    let held = |d: &Driver, v: &[EntityId]| v.iter().map(|&b| d.count(b, role::MAIN, "murk-lump")).sum::<u32>();
    let tubs = [EntityId(hauler.0 + 1), EntityId(hauler.0 + 2)];
    let at = |d: &Driver, stop: EntityId| state(d, hauler) == TrainState::WaitStop && d.world.train_view(hauler).unwrap().stop == stop;
    until(&mut d, 2000, |d| at(d, halts[0]));
    // Rests with its leading joint on the end by which it came in.
    assert_eq!(d.world.carriage(hauler).unwrap().pos, self::at(36 * FX, 0));
    let loading = until(&mut d, 60_000, |d| !at(d, halts[0]));
    assert_eq!(held(&d, &tubs), 2 * 10 * 50);
    // Two arms a tub, one item per cycle of two half turns.
    let cycle = 2 * d.world.arm_numbers(EntityId(from[0].0 + 1)).unwrap().0;
    let want = 250 * cycle;
    assert!(loading.abs_diff(want) <= 2 * cycle, "{loading} ticks for {want}");
    until(&mut d, 3000, |d| at(d, halts[1]));
    let unloading = until(&mut d, 60_000, |d| !at(d, halts[1]));
    assert!(unloading.abs_diff(want + 30) <= 3 * cycle, "{unloading} ticks for {want}");
    assert_eq!((held(&d, &tubs), held(&d, &to)), (0, 1000));
    // Whole trips from now on take loading, unloading and two journeys.
    until(&mut d, 60_000, |d| at(d, halts[0]));
    let trip = until(&mut d, 60_000, |d| at(d, halts[1])) + until(&mut d, 60_000, |d| at(d, halts[0]));
    let before = held(&d, &to);
    d.run(3 * trip as u64);
    let moved = held(&d, &to) - before;
    assert!((2900..=3100).contains(&moved), "{moved} in three trips of {trip}");
}

#[test]
fn arms_let_go_when_the_train_leaves() {
    let mut p = oval();
    let (hauler, from, _) = ferry(&mut p);
    let halts = p.ids("halt");
    let mut d = yard(&p);
    name_stop(&mut d, halts[0], "pit", 1);
    name_stop(&mut d, halts[1], "mill", 1);
    from.iter().for_each(|&b| d.put(b, role::MAIN, "murk-lump", 2000));
    d.put(hauler, role::FUEL, "peat-brick", 100);
    orders(&mut d, hauler, vec![
        TrainRecord::stop("pit", vec![WaitFor::and(WaitCond::Time { ticks: 200 })]),
        TrainRecord::stop("mill", vec![WaitFor::and(WaitCond::Time { ticks: 1_000_000 })]),
    ]);
    until(&mut d, 5000, |d| d.world.train_view(hauler).unwrap().stop == halts[1] && state(d, hauler) == TrainState::WaitStop);
    d.run(200);
    let tubs = |d: &Driver| (1..3).map(|k| d.count(EntityId(hauler.0 + k), role::MAIN, "murk-lump")).sum::<u32>();
    let all = |d: &Driver| from.iter().map(|&b| d.count(b, role::MAIN, "murk-lump")).sum::<u32>();
    // What left the bins is in the tubs, in the sinks or in a hand.
    let left = all(&d);
    d.run(500);
    assert_eq!(all(&d), left, "nobody loads thin air");
    assert!(tubs(&d) < 40);
    for b in &from {
        let arm = d.world.arm(EntityId(b.0 + 1)).unwrap();
        assert!(arm.held.count <= 1);
    }
    // Everyone sleeps.
    d.world.set_timing(false);
    d.run(300);
    let s = d.world.stage_times();
    assert_eq!((s.woken, s.events_fired), (0, 0));
}

/// Recorded in the original: a train whose wait is over but whose next stop is
/// full stays where it is, and nothing more goes in or out of its wagons.
#[test]
fn a_train_that_is_through_but_cannot_leave_is_closed() {
    let mut p = oval();
    let (hauler, from, _) = ferry(&mut p);
    let halts = p.ids("halt");
    let mut d = yard(&p);
    name_stop(&mut d, halts[0], "pit", 1);
    name_stop(&mut d, halts[1], "mill", 0);
    from.iter().for_each(|&b| d.put(b, role::MAIN, "murk-lump", 2000));
    d.put(hauler, role::FUEL, "peat-brick", 100);
    let wait = |ticks| TrainRecord::stop("pit", vec![WaitFor::and(WaitCond::Time { ticks })]);
    let mill = || TrainRecord::stop("mill", vec![WaitFor::and(WaitCond::Time { ticks: 1_000_000 })]);
    orders(&mut d, hauler, vec![wait(400), mill()]);
    let tubs = |d: &Driver| (1..3).map(|k| d.count(EntityId(hauler.0 + k), role::MAIN, "murk-lump")).sum::<u32>();
    until(&mut d, 5000, |d| state(d, hauler) == TrainState::WaitStop);
    until(&mut d, 1000, |d| state(d, hauler) == TrainState::DestinationFull);
    let loaded = tubs(&d);
    assert!(loaded > 0);
    d.run(1000);
    assert_eq!((state(&d, hauler), tubs(&d)), (TrainState::DestinationFull, loaded));
    // The same after saving in that state.
    let again = World::load(&d.world.save()).unwrap();
    assert_eq!(again.checksum(), d.world.checksum());
    // Ordered to wait there once more, it is open again.
    orders(&mut d, hauler, vec![wait(1_000_000), mill()]);
    d.run(500);
    assert_eq!(state(&d, hauler), TrainState::WaitStop);
    let more = tubs(&d);
    assert!(more > loaded);
    // Through again, and gone as soon as there is room at the next stop.
    orders(&mut d, hauler, vec![wait(0), mill()]);
    d.run(5);
    assert_eq!(state(&d, hauler), TrainState::DestinationFull);
    name_stop(&mut d, halts[1], "mill", 1);
    until(&mut d, 5000, |d| d.world.train_view(hauler).unwrap().stop == halts[1] && state(d, hauler) == TrainState::WaitStop);
}

/// A single line between two stops, with a place to pass: north track eastward,
/// south track westward.
fn single_line() -> Plan {
    let mut p = Plan::default();
    // Main line west to east, x = 0..200.
    let mut main = Pen::new(0, 0, Dir::E);
    main.ahead(1).stop_back().ahead(30).signal(true).signal_back(false);
    main.ahead(1);
    let fork = main.clone();
    main.eighth(-1).eighth(1).signal(false).ahead(20).signal(true).eighth(1).eighth(-1);
    p.add(&main);
    let mut low = Pen { laid: vec![], ..fork };
    low.eighth(1).eighth(-1).signal_back(true).ahead(20).signal_back(false).eighth(-1).eighth(1);
    assert_eq!(low.end(), main.end());
    p.add(&low);
    let mut rest = Pen { laid: vec![], ..main };
    rest.ahead(1).signal(false).signal_back(true).ahead(30).stop();
    p.add(&rest);
    p.track_first()
}

trait StopBack {
    fn stop_back(&mut self) -> &mut Self;
}
impl StopBack for Pen {
    /// A stop for trains going the other way, at the start of the last piece.
    fn stop_back(&mut self) -> &mut Self {
        let at = Pos::new(self.at.x - 2 * FX, self.at.y);
        let mut back = Pen { at, heading: Dir((self.heading.0 + 8) & 15), high: false, laid: vec![] };
        back.stop();
        self.laid.extend(back.laid);
        self
    }
}

#[test]
fn two_trains_pass_on_a_single_line() {
    let mut p = single_line();
    let halts = p.ids("halt");
    let mut cars = vec![];
    for (x, dir) in [(8, Dir::E), (150, Dir::W)] {
        // One hauler facing each way.
        cars.push(EntityId(p.car("hauler", x, 0, dir)));
        p.car("hauler", x + 7, 0, if dir == Dir::E { Dir::W } else { Dir::E });
    }
    let mut d = yard(&p);
    // Room for one that is still on its way.
    name_stop(&mut d, halts[0], "west", 2);
    name_stop(&mut d, halts[1], "east", 2);
    for (k, &c) in cars.iter().enumerate() {
        for i in 0..2 {
            d.put(EntityId(c.0 + i), role::FUEL, "peat-brick", 100);
        }
        let wait = || vec![WaitFor::and(WaitCond::Time { ticks: 60 })];
        let names = if k == 0 { ["east", "west"] } else { ["west", "east"] };
        orders(&mut d, c, names.map(|n| TrainRecord::stop(n, wait())).to_vec());
    }
    d.run(1);
    clean(&mut d);
    let mut trips = [0u32; 2];
    for _ in 0..12_000 {
        d.run(1);
        for e in d.events() {
            match e {
                Event::TrainArrived { stop, .. } => trips[(stop == halts[1]) as usize] += 1,
                Event::TrainsMet { .. } => panic!("they met"),
                _ => {}
            }
        }
    }
    assert!(trips[0] >= 8 && trips[1] >= 8 && trips[0].abs_diff(trips[1]) <= 2, "{trips:?}");
}

/// Three waiting tracks before one platform, on a ring.
fn stacker() -> (Plan, Vec<(i32, i32)>) {
    let mut p = Plan::default();
    let mut lead = Pen::new(0, 0, Dir::E);
    lead.ahead(4).signal(true).ahead(1);
    let fork = lead.clone();
    p.add(&lead);
    let mut out = None;
    let mut bays = vec![];
    for lane in [-1i8, 0, 1] {
        let mut l = Pen { laid: vec![], ..fork.clone() };
        match lane {
            // As long a way as round either side: two eighths are 12 tiles.
            0 => { l.ahead(1); }
            s => { l.eighth(s).eighth(-s); }
        }
        let y = l.at.y / FX;
        let to = 60 * FX;
        l.ahead(((to - l.at.x) / 512) as u32).signal(true);
        bays.push((40, y));
        match lane {
            0 => {}
            s => { l.eighth(-s).eighth(s); }
        }
        let end = *out.get_or_insert(l.end());
        while l.at.x < end.pos.x {
            l.ahead(1);
        }
        assert_eq!(l.end(), end);
        p.add(&l);
    }
    let end = out.unwrap();
    let mut rest = Pen { at: end.pos, heading: end.dir, high: false, laid: vec![] };
    rest.ahead(1).signal(false).ahead(16).stop().signal(false);
    rest.ahead(1).quarter(1).quarter(1);
    rest.ahead((rest.at.x / 512) as u32).ahead(1).quarter(1).quarter(1);
    while rest.at.x < 0 {
        rest.ahead(1);
    }
    assert_eq!((rest.at, rest.heading), (Pos::new(0, 0), Dir::E));
    p.add(&rest);
    (p.track_first(), bays)
}

#[test]
fn a_stop_limit_holds_trains_in_the_stacker() {
    let (mut p, bays) = stacker();
    let halt = p.ids("halt")[0];
    let cars: Vec<_> = bays.iter().map(|&(x, y)| EntityId(p.car("hauler", x, y, Dir::E))).collect();
    let mut d = yard(&p);
    name_stop(&mut d, halt, "pier", 1);
    for &c in &cars {
        d.put(c, role::FUEL, "peat-brick", 100);
        orders(&mut d, c, vec![TrainRecord::stop("pier", vec![WaitFor::and(WaitCond::Time { ticks: 100 })])]);
    }
    until(&mut d, 2000, |d| state(d, cars[0]) == TrainState::WaitStop);
    clean(&mut d);
    assert_eq!([1, 2].map(|k| state(&d, cars[k])), [TrainState::DestinationFull; 2]);
    assert_eq!(d.world.stop_view(halt).unwrap().trains, 1);
    // A second place lets the next one set off and queue behind.
    name_stop(&mut d, halt, "pier", 2);
    d.run(30);
    assert_eq!(d.world.stop_view(halt).unwrap().trains, 2);
    let on_way = cars.iter().filter(|&&c| state(&d, c) != TrainState::DestinationFull).count();
    assert_eq!(on_way, 2);
    // Never more than the limit.
    for _ in 0..3000 {
        d.run(1);
        assert!(d.world.stop_view(halt).unwrap().trains <= 2);
    }
}

#[test]
fn fuel_burns_exactly_and_runs_out() {
    let mut p = oval();
    let hauler = EntityId(p.car("hauler", 24, 0, Dir::E));
    let mut d = yard(&p);
    let halts = p.ids("halt");
    name_stop(&mut d, halts[0], "pit", 9);
    name_stop(&mut d, halts[1], "mill", 9);
    d.put(hauler, role::FUEL, "peat-brick", 10);
    orders(&mut d, hauler, vec![TrainRecord::stop("pit", vec![]), TrainRecord::stop("mill", vec![])]);
    d.run(2);
    clean(&mut d);
    // One is alight, and the ash of it is kept.
    assert_eq!((d.count(hauler, role::FUEL, "peat-brick"), d.count(hauler, role::BURNT, "ash")), (9, 1));
    until(&mut d, 30_000, |d| state(d, hauler) == TrainState::NoFuel);
    assert_eq!((d.count(hauler, role::FUEL, "peat-brick"), d.count(hauler, role::BURNT, "ash")), (0, 10));
    assert_eq!(d.world.engine_fuel(hauler).unwrap().0, ItemId::NONE);
    // 3 MJ at 9 kJ a tick: 333 ticks of pull, with less than a tick's left.
    assert_eq!(d.world.engine_fuel(hauler).unwrap().1, 3_000_000_000_000 - 333 * 9_000_000_000);
    d.world.set_timing(false);
    d.run(100);
    assert_eq!(d.world.stage_times().woken, 0);
    d.put(hauler, role::FUEL, "peat-brick", 1);
    d.run(10);
    assert!(d.world.train_view(hauler).unwrap().speed > 0);
}

#[test]
fn a_train_can_be_taken_apart_on_its_way() {
    let mut p = oval();
    let (hauler, ..) = ferry(&mut p);
    let halts = p.ids("halt");
    let mut d = yard(&p);
    name_stop(&mut d, halts[0], "pit", 1);
    name_stop(&mut d, halts[1], "mill", 1);
    d.put(hauler, role::FUEL, "peat-brick", 50);
    d.put(EntityId(hauler.0 + 1), role::MAIN, "ratchet", 70);
    orders(&mut d, hauler, vec![TrainRecord::stop("mill", vec![]), TrainRecord::stop("pit", vec![])]);
    until(&mut d, 1000, |d| d.world.train_view(hauler).unwrap().speed > 1 << 22);
    let places = |d: &Driver| [0, 2].map(|k| d.world.carriage(EntityId(hauler.0 + k)).unwrap().pos);
    let was = places(&d);
    d.events();
    // No track goes from under a train.
    let under = p.0.iter().position(|l| l.name == "tieway" && (l.pos.x - was[1].x).abs() <= 256 && l.pos.y == was[1].y).unwrap();
    d.act(ActionKind::Mine { entity: EntityId(under as u32) });
    d.act(ActionKind::Mine { entity: EntityId(hauler.0 + 1) });
    d.run(1);
    let e = d.events();
    assert!(e.iter().any(|e| matches!(e, Event::ActionRejected { reason, .. } if *reason == Reject::Blocked as u8)));
    let given: u32 = e.iter().filter_map(|e| if let Event::GiveItems { stack, .. } = e { Some(stack.count) } else { None }).sum();
    assert_eq!(given, 70);
    // Both halves are where they were, each a train with the same orders.
    let now = places(&d);
    assert!((now[0].x - was[0].x).abs() < FX && now[1] == was[1], "{was:?} {now:?}");
    assert_eq!(d.world.rail_stats(S).trains, 2);
    assert_eq!(d.world.train_view(hauler).unwrap().cars.len(), 1);
    assert_eq!(d.world.train_schedule(EntityId(hauler.0 + 2)).unwrap().records.len(), 2);
    // The hauler goes on, and is taken away in the middle of it all.
    until(&mut d, 3000, |d| d.world.train_view(hauler).unwrap().speed > 0);
    d.act(ActionKind::Mine { entity: hauler });
    d.act(ActionKind::Mine { entity: EntityId(hauler.0 + 2) });
    d.run(200);
    assert_eq!((d.world.rail_stats(S).trains, d.world.train_view(hauler)), (0, None));
    d.act(ActionKind::Mine { entity: EntityId(under as u32) });
    d.events();
    d.run(1);
    clean(&mut d);
}

#[test]
fn building_by_hand_is_checked() {
    let mut p = oval();
    let hauler = EntityId(p.car("hauler", 24, 0, Dir::E));
    let mut d = yard(&p);
    let no = |d: &mut Driver, name: &str, x: i32, y: i32, dir: Dir| {
        let proto = d.world.protos().entity(name).unwrap();
        d.act(ActionKind::Build { surface: S, proto, pos: at(x, y), dir, quality: PLAIN, force: tp_sim::testing::PLAYER });
        d.run(1);
        let e = d.events();
        assert!(matches!(e[..], [Event::ActionRejected { .. }]), "{name}: {e:?}");
    };
    no(&mut d, "tieway", 256, 0, Dir::E); // twice the same
    no(&mut d, "tieway", 256, 0, Dir::W);
    no(&mut d, "tieway", 256, 0, Dir(1)); // no such shape
    no(&mut d, "tieway", 300, 0, Dir::N); // off the grid
    no(&mut d, "tieway", 512, 0, Dir::E); // half in one, half in the next
    no(&mut d, "tieway", 256, 256, Dir::E); // half beside it
    no(&mut d, "bin", 24 * 256 + 128, 128, Dir::N); // on the track
    no(&mut d, "lamp", 5000, 5000, Dir::N); // nothing to guard
    no(&mut d, "halt", 5000, 5120, Dir::N);
    no(&mut d, "tub", 24 * 256, 3 * 256, Dir::E); // beside the track
    no(&mut d, "tub", 26 * 256, 0, Dir::E); // in the hauler
    d.act(ActionKind::Rotate { entity: hauler, dir: Dir::W });
    d.run(1);
    assert!(matches!(d.events()[..], [Event::ActionRejected { .. }]));
    // A stop finds its track again.
    let halt = p.ids("halt")[0];
    let (rail, end) = d.world.stop_view(halt).unwrap().rail.unwrap();
    let l = p.0[rail.idx()].clone();
    d.act(ActionKind::Mine { entity: rail });
    d.run(1);
    assert_eq!(d.world.stop_view(halt).unwrap().rail, None);
    Plan(vec![l]).act(&mut d);
    d.run(1);
    let back = d.world.stop_view(halt).unwrap().rail.unwrap();
    assert_eq!(back.1, end);
    assert_ne!(back.0, rail);
}

#[test]
fn parting_and_joining() {
    let mut p = oval();
    let (hauler, ..) = ferry(&mut p);
    let mut d = yard(&p);
    d.act(ActionKind::PartTrain { entity: hauler });
    d.run(1);
    clean(&mut d);
    assert_eq!(d.world.rail_stats(S).trains, 2);
    let tub = EntityId(hauler.0 + 1);
    let at = d.world.carriage(tub).unwrap();
    assert_eq!(at.pos, self::at(17 * FX, 0));
    d.act(ActionKind::JoinTrain { entity: tub });
    d.run(1);
    clean(&mut d);
    assert_eq!(d.world.train_view(tub).unwrap().cars.len(), 3);
    assert_eq!(d.world.carriage(tub).unwrap(), at);
}

/// Trains, belts and arms together.
fn mixed() -> (Plan, EntityId, Vec<EntityId>) {
    let mut p = oval();
    let (hauler, from, _) = ferry(&mut p);
    // A belt that arms fill from a bin and empty into the first source.
    for x in 0..40 {
        p.put("slatway", x, -5, Dir::E);
    }
    p.put("claw-crank", 27, -4, Dir::N);
    p.put("bin", 0, -7, Dir::N);
    p.put("claw-crank", 0, -6, Dir::N);
    (p, hauler, from)
}
fn mixed_orders() -> Vec<TrainRecord> {
    let load = vec![WaitFor::and(WaitCond::Full {}), WaitFor::or(WaitCond::Time { ticks: 700 })];
    let unload = vec![
        WaitFor::and(WaitCond::Empty {}),
        WaitFor::or(WaitCond::Inactivity { ticks: 90 }),
        WaitFor::and(WaitCond::NoPassenger {}),
    ];
    vec![TrainRecord::stop("pit", load), TrainRecord::stop("mill", unload)]
}
fn mixed_by_actions() -> (Driver, EntityId) {
    let (p, hauler, from) = mixed();
    let mut d = Driver::powered(rail_protos());
    p.act(&mut d);
    let halts = p.ids("halt");
    name_stop(&mut d, halts[0], "pit", 1);
    name_stop(&mut d, halts[1], "mill", 1);
    from.iter().for_each(|&b| d.put(b, role::MAIN, "murk-lump", 400));
    d.put(*p.ids("bin").last().unwrap(), role::MAIN, "ratchet", 500);
    d.put(hauler, role::FUEL, "peat-brick", 100);
    orders(&mut d, hauler, mixed_orders());
    (d, hauler)
}
fn sums(w: &mut World, ticks: u64) -> Vec<u64> {
    let every = |w: &mut World| (0..50).for_each(|_| w.tick());
    (0..ticks / 50).map(|_| { every(w); w.checksum() }).collect()
}

#[test]
fn a_mixed_world_replays_and_survives_saving() {
    let ((mut a, hauler), (mut b, _)) = (mixed_by_actions(), mixed_by_actions());
    assert_eq!(sums(&mut a.world, 4000), sums(&mut b.world, 4000));
    clean(&mut a);
    // At a stop, moving, and everything between.
    let mut seen = std::collections::BTreeSet::new();
    for _ in 0..60 {
        a.run(97);
        seen.insert(state(&a, hauler) as u8);
        let mut c = World::load(&a.world.save()).expect("loads");
        assert_eq!(c.checksum(), a.world.checksum());
        let mut on = a.world.save();
        std::mem::swap(&mut on, &mut a.world.save());
        assert_eq!(sums(&mut c, 400), sums(&mut World::load(&on).unwrap(), 400));
    }
    assert!(seen.len() >= 3, "{seen:?}");
    // Loaded and never saved, side by side.
    let mut c = World::load(&a.world.save()).unwrap();
    assert_eq!(sums(&mut c, 6000), sums(&mut a.world, 6000));
    assert!(a.world.train_view(hauler).is_some());
}

#[test]
fn the_builder_and_the_player_build_the_same_railway() {
    let (mut d, hauler) = mixed_by_actions();
    let (p, _, from) = mixed();
    let protos = Arc::new(rail_protos());
    let mut b = tp_sim::testing::builder(protos.clone(), 77);
    b.surface("", Pos::new(0, 0), Day::default());
    b.auto_wires(true);
    for (i, l) in p.0.iter().enumerate() {
        assert_eq!(b.entity(p.info(l, &protos)), Ok(EntityId(i as u32)), "{l:?}");
    }
    let halts = p.ids("halt");
    let set = |name: &str| StopSetup { name: name.into(), limit: 1, priority: 50, enabled: true };
    b.stop_settings(halts[0], &set("pit"));
    b.stop_settings(halts[1], &set("mill"));
    let stack = |n: &str, count| ItemStack { item: protos.item(n).unwrap(), quality: PLAIN, count };
    let mut fill = |e, r, n: &str, count: u32, size: u32| {
        for i in 0..count.div_ceil(size) {
            assert!(b.slot(e, r, i as u16, stack(n, size.min(count - i * size))));
        }
    };
    from.iter().for_each(|&e| fill(e, role::MAIN, "murk-lump", 400, 50));
    fill(*p.ids("bin").last().unwrap(), role::MAIN, "ratchet", 500, 50);
    fill(hauler, role::FUEL, "peat-brick", 100, 50);
    b.train_orders(hauler, &TrainSchedule { records: mixed_orders(), interrupts: vec![] }, 0, false);
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    for t in 0..8000 {
        (w.tick(), d.world.tick());
        if t == 0 {
            // Players' building is counted, an import is not.
            tp_sim::testing::forget_stats(&mut w);
            tp_sim::testing::forget_stats(&mut d.world);
        }
        assert_eq!(w.checksum(), d.world.checksum(), "tick {t}");
    }
}

/// Rebuild a running railway from what can be read of it, as an import does.
#[test]
fn whole_trains_can_be_restored() {
    let (mut d, hauler) = mixed_by_actions();
    let (p, ..) = mixed();
    let halts = p.ids("halt");
    d.run(1);
    for standing in [false, true] {
        if standing {
            until(&mut d, 5000, |d| state(d, hauler) == TrainState::WaitStop);
            d.run(40);
        } else {
            until(&mut d, 5000, |d| d.world.train_view(hauler).unwrap().speed > 1 << 22);
        }
        let old = &d.world;
        let v = old.train_view(hauler).unwrap();
        assert_eq!(v.state == TrainState::WaitStop, standing);
        let protos = old.protos().clone();
        let mut b = tp_sim::testing::builder(protos.clone(), 1);
        b.surface("", Pos::new(0, 0), Day::default());
        let mut rails = vec![];
        for (i, l) in p.0.iter().enumerate().filter(|(_, l)| l.name.contains("tieway")) {
            rails.push(b.track(p.info(l, &protos), old.track_ends(EntityId(i as u32))).unwrap());
        }
        for l in p.0.iter().filter(|l| l.name == "lamp") {
            b.entity(p.info(l, &protos)).unwrap();
        }
        assert_eq!(b.find_crossings(), 0);
        let mut stops = vec![];
        for (&h, name) in halts.iter().zip(["pit", "mill"]) {
            let at = old.stop_view(h).unwrap().rail;
            let set = StopSetup { name: name.into(), limit: 1, priority: 50, enabled: true };
            stops.push(b.stop(p.info(&p.0[h.idx()], &protos), at, &set).unwrap());
        }
        let car = |&e: &EntityId| {
            let info = EntityInfo { pos: old.carriage(e).unwrap().pos, ..*old.entities().info(e).unwrap() };
            CarSetup { info, forward: true }
        };
        let to = stops[halts.iter().position(|&h| h == v.stop).unwrap()];
        let made = b.train(&TrainSetup {
            cars: v.cars.iter().map(car).collect(),
            schedule: old.train_schedule(hauler).unwrap(),
            current: v.current,
            speed: v.speed as f64 / tp_rail::SPEED_ONE as f64,
            at_stop: standing.then_some((to, 40, 5)),
            through: false,
            bound_for: Some(to).filter(|_| !standing),
            ..Default::default()
        });
        let made = made.unwrap();
        let (burning, heat) = old.engine_fuel(hauler).unwrap();
        b.engine_heat(made[0], burning, heat);
        assert_eq!(b.ignored, 0);
        let mut w = b.finish();
        for (&a, &c) in v.cars.iter().zip(&made) {
            let (a, c) = (old.carriage(a).unwrap(), w.carriage(c).unwrap());
            assert!((a.pos.x - c.pos.x).abs() <= 2 && (a.pos.y - c.pos.y).abs() <= 2, "{a:?} {c:?}");
        }
        (0..3).for_each(|_| w.tick());
        let now = w.train_view(made[0]).unwrap();
        if standing {
            // Nothing in it, so it is as good as unloaded or it waits to load.
            assert!(now.stop.is_some());
        } else {
            assert!(now.speed > v.speed / 10 * 9, "{} from {}", now.speed, v.speed);
        }
    }
}

#[test]
fn parked_trains_cost_nothing() {
    let protos = Arc::new(rail_protos());
    let mut b = tp_sim::testing::builder(protos.clone(), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    let info = |n: &str, pos, dir| EntityInfo {
        pos, proto: protos.entity(n).unwrap(), surface: S, dir, quality: PLAIN, force: tp_sim::testing::PLAYER,
    };
    let mut all = vec![];
    for i in 0..2000 {
        let y = (i % 100) * 4 * FX;
        let mut pen = Pen { at: Pos::new(i / 100 * 40 * FX, y), ..Pen::new(0, 0, Dir::E) };
        pen.ahead(12).stop();
        for l in &pen.laid {
            all.push(b.entity(info(&l.name, l.pos, l.dir)).unwrap());
        }
        b.stop_settings(*all.last().unwrap(), &StopSetup { name: "shed".into(), limit: 1, priority: 50, enabled: true });
        let x = i / 100 * 40;
        let car = |n: &str, dx: i32| CarSetup { info: info(n, Pos::new((x + dx) * FX, y), Dir::E), forward: true };
        let made = b.train(&TrainSetup {
            cars: vec![car("hauler", 20), car("tub", 13)],
            schedule: TrainSchedule { records: vec![TrainRecord::stop("shed", vec![WaitFor::and(WaitCond::Full {})])], interrupts: vec![] },
            at_stop: Some((*all.last().unwrap(), 0, 0)),
            through: false,
            ..Default::default()
        });
        b.slot(made.unwrap()[0], role::FUEL, 0, ItemStack { item: protos.item("peat-brick").unwrap(), quality: PLAIN, count: 5 });
    }
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    (0..10).for_each(|_| w.tick());
    assert_eq!(w.rail_stats(S).trains, 2000);
    let before = w.rail_stats(S).counters;
    w.set_timing(false);
    (0..1000).for_each(|_| w.tick());
    assert_eq!(w.rail_stats(S).counters, before);
    assert_eq!((w.stage_times().woken, w.stage_times().events_fired), (0, 0));
}

#[test]
fn ramps_carry_trains_over_a_crossing() {
    // Ground track north to south, and a line that climbs over it.
    let mut p = Plan::default();
    let mut over = Pen::new(0, 0, Dir::E);
    over.ahead(12).climb().ahead(4).climb().ahead(12).stop();
    p.add(&over);
    let mut under = Pen::new(45, -21, Dir::S);
    under.ahead(20);
    p.add(&under);
    let mut level = Pen::new(13, -21, Dir::S);
    level.ahead(20);
    p.add(&level);
    let mut p = p.track_first();
    let (halt, hauler) = (p.ids("halt")[0], EntityId(p.car("hauler", 8, 0, Dir::E)));
    let mut d = yard(&p);
    let s = d.world.rail_stats(S);
    // The one on the level shares a block, the one below does not.
    assert_eq!((s.sections, s.blocks), (3, 2));
    name_stop(&mut d, halt, "far", 1);
    d.put(hauler, role::FUEL, "peat-brick", 20);
    orders(&mut d, hauler, vec![TrainRecord::stop("far", vec![WaitFor::and(WaitCond::Time { ticks: 9999 })])]);
    let (mut scan, mut top, mut seen) = (TrainScan::default(), 0, 0);
    let mid = TileRect { x0: 40, y0: -4, w: 8, h: 8 };
    let (mut up, mut down) = (0, 0);
    while state(&d, hauler) != TrainState::WaitStop {
        d.run(1);
        let c = d.world.carriage(hauler).unwrap();
        // At the foot one joint is a hair up before the middle is.
        assert!(c.bogies == [0, 0] && (c.tilt.abs() < 32 || c.height > 0), "{c:?}");
        (up, down) = (c.tilt.max(up), c.tilt.min(down));
        d.world.visit_carriages(S, mid, &mut scan, |c| {
            seen += 1;
            assert_eq!((c.entity, c.orientation, c.pos.y), (hauler, 16384, FX));
            top = top.max(c.height);
        });
    }
    assert!(seen > 5);
    assert_eq!(top, 256);
    // One in four, up and then down.
    assert!((2540..2570).contains(&up) && (-2570..-2540).contains(&down), "{up} {down}");
    assert_eq!(d.world.carriage(hauler).unwrap().height, 0);
}

#[test]
fn wagons_answer_every_condition() {
    let mut p = oval();
    let halts = p.ids("halt");
    let hauler = EntityId(p.car("hauler", 24, 0, Dir::E));
    let (tub, bowser) = (EntityId(p.car("tub", 17, 0, Dir::E)), EntityId(p.car("bowser", 10, 0, Dir::E)));
    let mut d = yard(&p);
    name_stop(&mut d, halts[0], "pit", 1);
    name_stop(&mut d, halts[1], "mill", 1);
    d.put(hauler, role::FUEL, "peat-brick", 60);
    let lump = d.world.protos().item("murk-lump").unwrap();
    let peat = d.world.protos().item("peat-brick").unwrap();
    let q = PLAIN;
    // Leaves "pit" when the condition holds; tells whether it does.
    let leaves = |d: &mut Driver, cond: WaitCond| {
        let mut e = d.resume(World::load(&d.world.save()).unwrap());
        orders(&mut e, hauler, vec![
            TrainRecord::stop("pit", vec![WaitFor::and(cond)]),
            TrainRecord::stop("mill", vec![WaitFor::and(WaitCond::Time { ticks: 1 << 20 })]),
        ]);
        until(&mut e, 3000, |e| e.world.train_view(hauler).unwrap().stop == halts[0] && state(e, hauler) == TrainState::WaitStop);
        e.run(20);
        state(&e, hauler) != TrainState::WaitStop
    };
    let items = |cmp, count| WaitCond::Items { item: lump, quality: q, cmp, count };
    assert!(leaves(&mut d, WaitCond::Empty {}));
    assert!(!leaves(&mut d, WaitCond::NotEmpty {}));
    d.put(tub, role::MAIN, "murk-lump", 120);
    d.run(1);
    for (cond, want) in [
        (WaitCond::Empty {}, false),
        (WaitCond::NotEmpty {}, true),
        (WaitCond::Full {}, false),
        (items(4, 119), true),
        (items(4, 120), false),
        (items(2, 120), true),
        (items(0, 120), false),
        (WaitCond::Fluid { fluid: FluidId(0), cmp: 2, count: 0 }, true),
        (WaitCond::FuelAll { item: peat, quality: q, cmp: 3, count: 40 }, true),
        (WaitCond::FuelAny { item: peat, quality: q, cmp: 3, count: 99 }, false),
        (WaitCond::FuelFull {}, false),
        (WaitCond::Passenger {}, false),
        (WaitCond::NoPassenger {}, true),
        (WaitCond::RobotsIdle {}, true),
        // No wires at the stop.
        (WaitCond::Circuit { when: Default::default() }, false),
        (WaitCond::StopFull { name: "mill".into() }, false),
        (WaitCond::StopNotFull { name: "mill".into() }, true),
        (WaitCond::AtStop { name: "pit".into() }, true),
    ] {
        assert_eq!(leaves(&mut d, cond.clone()), want, "{cond:?}");
    }
    // A filter and a bar work as in a chest; the bowser still has room.
    d.act(ActionKind::SetFilter { entity: tub, role: role::MAIN, slot: 9, item: peat });
    d.put(tub, role::MAIN, "murk-lump", 9999);
    d.run(1);
    assert_eq!(d.count(tub, role::MAIN, "murk-lump"), 9 * 50);
    d.act(ActionKind::SetBar { entity: tub, role: role::MAIN, bar: 9 });
    d.run(1);
    assert!(!leaves(&mut d, WaitCond::Full {}));
    assert_eq!(d.world.wagon_fluid(bowser), Some((FluidId::NONE, 0)));
}

#[test]
fn pumps_fill_and_empty_fluid_wagons() {
    use tp_sim::testing_fluids::{protos, GRUEL};
    let mut p = oval();
    let halts = p.ids("halt");
    let hauler = EntityId(p.car("hauler", 24, 0, Dir::E));
    let bowser = EntityId(p.car("bowser", 17, 0, Dir::E));
    // It rests at tile 29 of the first stop, and ten past the second.
    let (x, y) = (p.0[halts[1].idx()].pos.x / FX + 10, p.0[halts[1].idx()].pos.y / FX + 1);
    let protos = Arc::new(with_rails(protos()));
    let build = || {
        let mut b = tp_sim::testing::builder(protos.clone(), 5);
        b.surface("", Pos::new(0, 0), Day::default());
        b.free_power(S);
        p.0.iter().for_each(|l| {
            b.entity(p.info(l, &protos)).unwrap();
        });
        let mut put = |n: &str, x: i32, y: i32, w: i32, h: i32, dir| {
            let pos = at(x * FX + w * FX / 2, y * FX + h * FX / 2);
            let l = Laid { name: n.into(), pos, dir };
            b.entity(p.info(&l, &protos)).unwrap()
        };
        let from = put("vat", 27, -6, 3, 3, Dir::N);
        put("shunt", 29, -3, 1, 2, Dir::S);
        put("shunt", x, y + 1, 1, 2, Dir::S);
        let to = put("vat", x, y + 3, 3, 3, Dir::N);
        b.segment(from, 0, GRUEL, 20_000 * FLUID_ONE, 1500);
        let set = |name: &str| StopSetup { name: name.into(), limit: 1, priority: 50, enabled: true };
        b.stop_settings(halts[0], &set("pit"));
        b.stop_settings(halts[1], &set("mill"));
        for i in 0..2 {
            b.slot(hauler, role::FUEL, i, ItemStack { item: protos.item("peat-brick").unwrap(), quality: PLAIN, count: 50 });
        }
        let records = vec![
            TrainRecord::stop("pit", vec![WaitFor::and(WaitCond::Full {})]),
            TrainRecord::stop("mill", vec![WaitFor::and(WaitCond::Empty {}), WaitFor::and(WaitCond::Inactivity { ticks: 20 })]),
        ];
        b.train_orders(hauler, &TrainSchedule { records, interrupts: vec![] }, 0, false);
        assert_eq!(b.ignored, 0);
        (b.finish(), from, to)
    };
    let (mut w, from, to) = build();
    let held = |w: &World, tank| w.fluid_view(tank, 0).map_or(0, |v| v.amount);
    let (mut most, mut cut, mut loading) = (0, None, 0);
    let mut events = vec![];
    for tick in 0..4000 {
        w.tick();
        let on_board = w.wagon_fluid(bowser).unwrap().1;
        most = most.max(on_board);
        let v = w.train_view(hauler).unwrap();
        loading += (tick < 400 && v.stop == halts[0] && v.state == TrainState::WaitStop) as u32;
        if on_board > 300 * FLUID_ONE && cut.is_none() {
            // Half loaded: a copy goes on the same.
            cut = Some((tick, World::load(&w.save()).unwrap()));
        }
        w.drain_events(&mut events);
    }
    let trips = events.iter().filter(|e| matches!(e, Event::TrainDeparted { stop, .. } if *stop == halts[1])).count();
    let (tick, mut copy) = cut.expect("it was loading once");
    (tick + 1..4000).for_each(|_| copy.tick());
    assert_eq!(copy.checksum(), w.checksum());
    assert_eq!(most, 900 * FLUID_ONE);
    // One pump moves 20 a tick.
    assert!((45..=47).contains(&loading), "{loading} ticks");
    assert!(trips >= 3, "{trips} trips");
    // All of it arrived but for what is in pumps and on the way.
    let gone = 20_000 * FLUID_ONE - held(&w, from);
    let there = held(&w, to) + w.wagon_fluid(bowser).unwrap().1;
    assert!(held(&w, to) >= (trips as u64 * 900 - 400) * FLUID_ONE);
    assert!(gone >= there && gone - there <= 1600 * FLUID_ONE, "{gone} {there}");
    // Mined at the platform it takes its fluid along.
    w.push_action(Action { tick: w.now(), player: PlayerId(0), seq: 1, kind: ActionKind::Mine { entity: bowser } }).unwrap();
    (0..50).for_each(|_| w.tick());
    assert_eq!(w.wagon_fluid(bowser), None);
}

#[test]
fn wires_hold_trains_stops_and_signals() {
    use tp_circuit::*;
    use tp_sim::control::Control;
    let mut p = oval();
    let (halts, lamps) = (p.ids("halt"), p.ids("lamp"));
    // Wires do not reach across the oval, so each side has its own.
    p.put("teller", 38, 4, Dir::N);
    let mill = p.0[halts[1].idx()].pos;
    p.put("teller", mill.x / FX, mill.y / FX - 5, Dir::N);
    let tellers = p.ids("teller");
    let hauler = EntityId(p.car("hauler", 24, 0, Dir::E));
    let mut d = Driver::new(with_rails(tp_sim::testing_circuits::protos()));
    p.act(&mut d);
    d.run(1);
    clean(&mut d);
    let s = |d: &Driver, n: &str| {
        d.world.protos().signals.named(n)
    };
    let (a, b) = (s(&d, "sig-a"), s(&d, "sig-b"));
    let tell = |d: &mut Driver, v: &[(SignalId, i32)]| {
        let values = v.iter().map(|&(signal, count)| (signal, count)).collect();
        let params = Params::Constant { enabled: true, sections: vec![Section { active: true, values }] };
        for &entity in &tellers {
            d.act(ActionKind::SetCombinator { entity, params: params.clone() });
        }
    };
    name_stop(&mut d, halts[0], "pit", 1);
    name_stop(&mut d, halts[1], "mill", 1);
    d.put(hauler, role::FUEL, "peat-brick", 100);
    tell(&mut d, &[(a, 3)]);
    for (teller, e) in [(tellers[0], halts[0]), (tellers[1], halts[1]), (tellers[0], lamps[0])] {
        d.act(ActionKind::WireSignal { a: (teller, 0), b: (e, 0), green: false, on: true });
    }
    let above = |x, n| Condition::new(x, Cmp::Gt, Operand::constant(n));
    orders(&mut d, hauler, vec![
        TrainRecord::stop("pit", vec![WaitFor::and(WaitCond::Circuit { when: above(a, 5) })]),
        TrainRecord::stop("mill", vec![WaitFor::and(WaitCond::Time { ticks: 10 })]),
    ]);
    d.run(1);
    clean(&mut d);
    until(&mut d, 3000, |d| state(d, hauler) == TrainState::WaitStop);
    d.run(5);
    // It waits, asleep, for as long as it takes.
    let before = d.world.rail_stats(S).counters;
    d.run(500);
    assert_eq!(d.world.rail_stats(S).counters, before);
    let mut e = d.resume(World::load(&d.world.save()).unwrap());
    for d in [&mut d, &mut e] {
        tell(d, &[(a, 9)]);
        d.run(4);
        assert_ne!(state(d, hauler), TrainState::WaitStop);
    }
    assert_eq!(d.world.checksum(), e.world.checksum());
    // Back at a stop whose signal already holds, it does not even wait.
    until(&mut d, 5000, |d| state(d, hauler) == TrainState::WaitStop && d.world.train_view(hauler).unwrap().stop == halts[0]);
    d.run(5);
    assert_ne!(state(&d, hauler), TrainState::WaitStop);
    // A stop closes and a signal shuts while their condition is false.
    for entity in [halts[1], lamps[0]] {
        d.act(ActionKind::SetControl { entity, control: Control { gated: true, when: above(b, 0), ..Default::default() } });
    }
    d.run(4);
    clean(&mut d);
    assert_eq!(d.world.signal_state(lamps[0]), Some(tp_rail::SignalState::ClosedByCircuit));
    until(&mut d, 5000, |d| matches!(state(d, hauler), TrainState::NoPath | TrainState::WaitSignal | TrainState::DestinationFull));
    tell(&mut d, &[(a, 9), (b, 1)]);
    d.run(5);
    assert_ne!(d.world.signal_state(lamps[0]), Some(tp_rail::SignalState::ClosedByCircuit));
    until(&mut d, 5000, |d| state(d, hauler) == TrainState::WaitStop);
}
