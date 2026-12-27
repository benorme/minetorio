//! One behaviour at a time, on a small made-up map.

mod common;
use common::{key, step, Wheel, Q32, T};
use tp_base::*;
use tp_space::*;

const HOME: LocationId = LocationId(0);
const FAR: LocationId = LocationId(1);
const EDGE: LocationId = LocationId(2);
const ORE: Key = key_of(0);
const GEAR: Key = key_of(1);
const CHUNK: KindId = KindId(0);

const fn key_of(i: u16) -> Key {
    Key::new(ItemId(i), QualityId(0))
}

/// Everything outside: thrust per platform, tanks that run dry, and answers.
struct Ship {
    thrust: u64,
    yes: Vec<Cond>,
}
impl Query for Ship {
    fn thrust(&self, _: PlatformId) -> u64 {
        self.thrust
    }
    fn check(&self, _: PlatformId, c: &Cond) -> bool {
        self.yes.contains(c)
    }
}

struct Rig {
    s: Space,
    w: Wheel,
    rng: Rng,
    q: Ship,
    log: Vec<(Tick, Effect)>,
}

fn spawn(rate: u64, at: u64) -> SpawnPoint {
    SpawnPoint { at, rate, speed: 300_000, arc: 65_536 }
}

impl Rig {
    /// `Home` and `Far` joined by 400 units, and `Edge` beyond `Far`.
    fn new(rate: u64) -> Rig {
        let mut s = Space::new(0);
        s.add_kind(Kind { health: 0, half: 30, pieces: vec![] }).unwrap();
        s.add_kind(Kind { health: 100, half: 200, pieces: vec![Piece { kind: CHUNK, offset: Pos::new(50, 0), spread: 0 }; 2] }).unwrap();
        let place = |pull: i64, solar: i64, fly| LocationSpec {
            pull,
            properties: vec![solar, 7],
            trickle: vec![Spawn { kind: CHUNK, points: vec![spawn(rate, 0)] }],
            fly,
        };
        s.add_location(place(Q32 / 6, 3000, false)).unwrap();
        s.add_location(place(Q32 / 6, 1000, false)).unwrap();
        s.add_location(place(-Q32 / 6, 10, true)).unwrap();
        let spawns = vec![Spawn { kind: KindId(1), points: vec![spawn(rate, 0), spawn(2 * rate, 1 << 32)] }];
        s.add_route(RouteSpec { from: HOME, to: FAR, length: 400, spawns: spawns.clone() }).unwrap();
        s.add_route(RouteSpec { from: FAR, to: EDGE, length: 4000, spawns }).unwrap();
        s.set_item_loads(ORE.item(), 50, 80);
        s.set_item_loads(GEAR.item(), 20, 30);
        Rig { s, w: Wheel::default(), rng: Rng::new(9), q: Ship { thrust: 60_000, yes: vec![] }, log: vec![] }
    }
    fn platform(&mut self, at: LocationId) -> PlatformId {
        let place = Place::At(at);
        let p = self.s.add_platform(PlatformSpec { force: ForceId(0), surface: SurfaceId(3), tag: 0, stage: Stage::Built, place, mass: 40_000, paused: false }).unwrap();
        for i in 0..36 {
            self.s.set_tile(p, i % 6 - 3, i / 6 - 3, true).unwrap();
        }
        p
    }
    fn schedule(&mut self, p: PlatformId, records: &[(LocationId, &[Wait])]) {
        let records = records.iter().map(|(l, w)| Record::new(*l, w)).collect();
        self.s.set_schedule(p, Schedule { records, interrupts: vec![] }, 0).unwrap();
    }
    fn run(&mut self, ticks: u64) {
        for _ in 0..ticks {
            let e = step(&mut self.s, &mut self.w, &mut self.rng, &self.q);
            self.log.extend(e.into_iter().map(|e| (self.s.now(), e)));
        }
    }
    fn state(&self, p: PlatformId) -> State {
        self.s.platform(p).unwrap().state
    }
    fn when(&self, f: impl Fn(&Effect) -> bool) -> Vec<Tick> {
        self.log.iter().filter(|(_, e)| f(e)).map(|(t, _)| *t).collect()
    }
}

/// Runs a platform that waits at `Home` for `wait`, changes the world with
/// `change`, and checks that it stays before and leaves right after.
fn leaves_when(wait: &[Wait], before: u64, change: impl Fn(&mut Rig, PlatformId)) {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    r.s.set_requests(p, &[Request::from_planet(ORE, 10, HOME), Request::from_planet(GEAR, 5, FAR)]).unwrap();
    r.schedule(p, &[(HOME, wait), (FAR, &[Wait::and(Cond::Time(1 << 30))])]);
    r.run(before);
    assert_eq!(r.state(p), State::Waiting, "{wait:?}");
    change(&mut r, p);
    r.run(1);
    assert_eq!(r.state(p), State::OnPath, "{wait:?}");
}

#[test]
fn every_wait_condition() {
    let nothing = |_: &mut Rig, _: PlatformId| {};
    let one = |c| [Wait::and(c)];
    // It starts to wait in tick 1.
    leaves_when(&one(Cond::Time(100)), 100, nothing);
    leaves_when(&one(Cond::Inactivity(100)), 100, nothing);
    leaves_when(&one(Cond::Damage(70)), 200, |r, p| {
        r.s.damaged(p, 69).unwrap();
        r.run(1);
        assert_eq!(r.state(p), State::Waiting);
        r.s.damaged(p, 1).unwrap();
    });
    // The request that applies elsewhere does not count.
    let ore = |r: &mut Rig, p| r.s.set_hub_stock(p, ORE, 10).unwrap();
    leaves_when(&one(Cond::AllRequests), 50, ore);
    leaves_when(&one(Cond::Request(ORE)), 50, ore);
    leaves_when(&one(Cond::AnyRequestShort), 1, nothing);
    leaves_when(&one(Cond::AnyRequestZero), 1, nothing);
    leaves_when(&one(Cond::AnyImportZero(FAR)), 1, nothing);
    leaves_when(&one(Cond::AnyImportZero(LocationId::NONE)), 1, nothing);
    leaves_when(&one(Cond::NoRequest(GEAR)), 1, nothing);
    leaves_when(&one(Cond::At(HOME)), 1, nothing);
    leaves_when(&one(Cond::NotAt(FAR)), 1, nothing);
    let asked = [
        Cond::Full,
        Cond::Empty,
        Cond::NotEmpty,
        Cond::Items { key: GEAR, cmp: Cmp::Ge, count: 3 },
        Cond::Fluid { fluid: FluidId(1), cmp: Cmp::Lt, count: 3 },
        Cond::Passenger,
        Cond::NoPassenger,
        Cond::RobotsIdle,
        Cond::Circuit(4),
    ];
    for c in asked {
        leaves_when(&one(c), 30, |r, p| {
            r.q.yes.push(c);
            r.s.touch(p, false).unwrap();
        });
    }
    // (Full and a second) or damage.
    let groups = [Wait::and(Cond::Full), Wait::and(Cond::Time(60)), Wait::or(Cond::Damage(1))];
    leaves_when(&groups, 90, |r, p| r.s.damaged(p, 1).unwrap());
    leaves_when(&groups, 90, |r, p| {
        r.q.yes.push(Cond::Full);
        r.s.touch(p, false).unwrap();
    });
}

#[test]
fn activity_puts_off_inactivity() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    r.schedule(p, &[(HOME, &[Wait::and(Cond::Inactivity(50))]), (FAR, &[])]);
    r.run(40);
    r.s.touch(p, true).unwrap();
    r.run(49);
    assert_eq!(r.state(p), State::Waiting);
    r.run(1);
    assert_eq!(r.state(p), State::OnPath);
}

#[test]
fn a_round_trip_that_runs_short_of_fuel() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    r.q.thrust = 12_000;
    let wait = [Wait::and(Cond::Time(30))];
    r.schedule(p, &[(HOME, &wait), (FAR, &wait)]);
    r.run(3000);
    let arrivals = |r: &Rig, l| r.when(|e| *e == Effect::Arrived { platform: p, location: l });
    let trips = (arrivals(&r, FAR).len(), arrivals(&r, HOME).len());
    assert!(trips.0 > 1 && trips.0.abs_diff(trips.1) <= 1, "{trips:?}");
    // Used never exceeds what was offered, and is reported every tick aloft.
    assert!(r.log.iter().all(|(_, e)| !matches!(e, Effect::Burn { used, offered, .. } if used > offered)));

    // Dry before half way: it falls back to where it came from.
    let left = |r: &mut Rig, from| {
        while !matches!(r.s.platform(p).unwrap().place, Place::On { .. }) || r.s.platform(p).unwrap().last != from {
            r.run(1);
        }
    };
    let until = |r: &mut Rig, share: i64| loop {
        let Place::On { pos, .. } = r.s.platform(p).unwrap().place else { panic!("arrived") };
        if pos > 400 * Q32 / 10 * share {
            break;
        }
        r.run(1);
    };
    left(&mut r, HOME);
    until(&mut r, 1);
    r.q.thrust = 0;
    r.log.clear();
    r.run(20_000);
    assert_eq!((arrivals(&r, HOME).len(), arrivals(&r, FAR).len()), (1, 0));
    assert_eq!(r.state(p), State::NoThrust);
    // Refuelled, it takes up the same record.
    r.q.thrust = 12_000;
    r.s.touch(p, false).unwrap();
    r.run(1);
    assert_eq!(r.state(p), State::OnPath);
    // Dry beyond half way: it drifts in, and the schedule goes on.
    until(&mut r, 7);
    r.q.thrust = 0;
    r.log.clear();
    r.run(20_000);
    assert_eq!((arrivals(&r, HOME).len(), arrivals(&r, FAR).len()), (0, 1));
    assert_eq!((r.state(p), r.s.platform(p).unwrap().current), (State::NoThrust, 0));
}

#[test]
fn properties_follow_the_way() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    r.schedule(p, &[(FAR, &[Wait::and(Cond::Time(1 << 30))])]);
    let steps = r.s.tuning().property_steps as i64;
    let mut known = 0;
    let mut reports = 0;
    for _ in 0..3000 {
        let had = r.log.len();
        r.run(1);
        for (_, e) in &r.log[had..] {
            if let Effect::Property { index: 0, value, .. } = e {
                known = *value;
                reports += 1;
            }
        }
        let truth = match r.s.platform(p).unwrap().place {
            Place::At(l) => r.s.location(l).unwrap().properties[0],
            Place::On { pos, .. } => 3000 - (2000 * (pos / 400) as i128 / Q32 as i128) as i64,
        };
        assert!((known - truth).abs() <= 2000 / steps + 1, "{known} {truth}");
    }
    assert_eq!((known, r.state(p)), (1000, State::Waiting));
    assert!(reports <= steps + 2);
    assert_eq!(r.when(|e| matches!(e, Effect::Property { index: 1, .. })).len(), 2, "one per location");
}

#[test]
fn conditions_on_the_way_turn_it_round() {
    let mut r = Rig::new(0);
    let p = r.platform(FAR);
    r.schedule(p, &[(EDGE, &[Wait::and(Cond::Damage(10))]), (HOME, &[])]);
    r.run(400);
    let Place::On { forward: true, speed, .. } = r.s.platform(p).unwrap().place else { panic!() };
    assert!(speed > 0);
    r.s.damaged(p, 10).unwrap();
    r.run(1);
    assert!(matches!(r.s.platform(p).unwrap().place, Place::On { forward: false, .. }));
    let home = Effect::Arrived { platform: p, location: HOME };
    while r.when(|e| *e == home).is_empty() {
        r.run(1);
    }
    // Through `Far` without stopping.
    assert_eq!(r.when(|e| *e == Effect::Passed { platform: p, location: FAR }).len(), 1);
    assert!(r.when(|e| *e == Effect::Arrived { platform: p, location: FAR }).is_empty());
}

#[test]
fn interrupts_and_closed_locations() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    let hold = [Wait::and(Cond::Circuit(1))];
    let detour = Interrupt { tag: 0, when: vec![Wait::and(Cond::NoPath)], targets: vec![Record::new(HOME, &hold)], inside_interrupt: false };
    r.s.set_location_open(FAR, ForceId(0), false).unwrap();
    r.s.set_schedule(p, Schedule { records: vec![Record::new(FAR, &[])], interrupts: vec![detour] }, 0).unwrap();
    r.run(5);
    let s = r.s.schedule(p).unwrap();
    assert!(s.records.len() == 2 && s.records[0].temporary && s.records[0].by_interrupt);
    assert_eq!(r.state(p), State::Waiting);
    r.q.yes.push(Cond::Circuit(1));
    r.s.touch(p, false).unwrap();
    r.run(1);
    assert_eq!((r.state(p), r.s.schedule(p).unwrap().records.len()), (State::NoPath, 1));
    r.q.yes.clear();
    r.s.set_location_open(FAR, ForceId(0), true).unwrap();
    r.run(1);
    assert_eq!(r.state(p), State::OnPath);
}

#[test]
fn rockets_reach_the_hub_that_asked() {
    let mut r = Rig::new(0);
    let up = r.s.tuning().pod_up as u64;
    let ships: Vec<_> = (0..3).map(|_| r.platform(HOME)).collect();
    let silos: Vec<_> = (0..2).map(|i| r.s.add_silo(HOME, ForceId(0), i).unwrap()).collect();
    let abroad = r.s.add_silo(FAR, ForceId(0), 9).unwrap();
    r.s.set_silo_ready(abroad, true).unwrap();
    r.s.set_silo_stock(abroad, ORE, 500).unwrap();
    r.s.set_requests(ships[1], &[Request::from_planet(ORE, 120, HOME)]).unwrap();
    r.run(1);
    let demand = |n| Effect::Demand { location: HOME, force: ForceId(0), key: ORE, missing: n };
    assert_eq!(r.when(|e| *e == demand(120)), [1]);
    // Not a full rocket: nothing goes.
    r.s.set_silo_ready(silos[0], true).unwrap();
    r.s.set_silo_stock(silos[0], ORE, 49).unwrap();
    r.run(5);
    assert_eq!(r.s.pods().count(), 0);
    r.s.set_silo_stock(silos[0], ORE, 200).unwrap();
    r.run(1);
    let sent = r.s.now();
    r.run(up + 5);
    let unload = |e: &Effect| matches!(e, Effect::Unload { to, key: ORE, count: 50, lost: false, .. } if *to == End::Hub(ships[1]));
    assert_eq!(r.when(unload), [sent + up]);
    assert_eq!((r.s.hub_stock(ships[1], ORE), r.s.demands().map(|d| d.3).sum::<u32>()), (50, 70));
    // The next needs a new rocket each. The last one brings more than asked.
    for s in silos {
        r.s.set_silo_ready(s, true).unwrap();
        r.s.set_silo_stock(s, ORE, 200).unwrap();
    }
    r.run(up + 5);
    assert_eq!(r.s.hub_stock(ships[1], ORE), 150);
    assert_eq!(r.when(|e| matches!(e, Effect::Send { .. })).len(), 3);
    assert_eq!(r.when(|e| *e == demand(0)).len(), 1);
}

#[test]
fn it_waits_for_pods_and_takes_no_more() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    let s = r.s.add_silo(HOME, ForceId(0), 0).unwrap();
    r.schedule(p, &[(HOME, &[Wait::and(Cond::Time(50))]), (FAR, &[Wait::and(Cond::Time(1 << 30))])]);
    r.run(40);
    let pod = r.s.launch(s, p, &[(GEAR, 3), (ORE, 1)], 77).unwrap();
    let due = r.s.pods().next().unwrap().arrive;
    r.run(20);
    assert_eq!(r.state(p), State::Leaving);
    assert_eq!(r.s.launch(s, p, &[(GEAR, 3)], 0), Err(SpaceError::NotThere));
    r.run(due - r.s.now());
    let landed = Effect::Landed { pod, from: End::Silo(s), to: End::Hub(p), tag: 77, lost: false };
    assert_eq!(r.when(|e| *e == landed), [due]);
    assert_eq!(r.when(|e| matches!(e, Effect::Departed { .. })), [due]);
    assert_eq!((r.s.hub_stock(p, GEAR), r.s.hub_stock(p, ORE)), (3, 1));
}

#[test]
fn drops_to_pads_and_other_hubs() {
    let mut r = Rig::new(0);
    let (a, b) = (r.platform(HOME), r.platform(HOME));
    let pad = r.s.add_pad(HOME, ForceId(0), 0).unwrap();
    r.s.set_hub_stock(a, ORE, 200).unwrap();
    // It keeps the 40 it asks for itself.
    r.s.set_requests(a, &[Request::from_planet(ORE, 40, HOME)]).unwrap();
    let mut keep = Record::new(HOME, &[Wait::and(Cond::Circuit(0))]);
    keep.unload = false;
    r.s.set_schedule(a, Schedule { records: vec![keep.clone()], interrupts: vec![] }, 0).unwrap();
    r.s.set_pad_requests(pad, &[Request { key: ORE, count: 1000, ..Default::default() }]).unwrap();
    r.run(10);
    assert_eq!(r.s.pods().count(), 0, "this stop does not allow it");
    keep.unload = true;
    r.s.set_schedule(a, Schedule { records: vec![keep], interrupts: vec![] }, 0).unwrap();
    r.run(1);
    let sent: Vec<u32> = r.s.pods().map(|p| r.s.pod_cargo(p.id)[0].1).collect();
    assert_eq!(sent, [80, 80]);
    let down = r.s.tuning().pod_down as u64;
    let due = r.s.now() + down;
    r.run(down);
    assert_eq!(r.when(|e| matches!(e, Effect::Unload { to: End::Pad(_), .. })), [due; 2]);
    // From hub to hub, once the giver agrees.
    r.s.set_requests(a, &[]).unwrap();
    r.s.set_pad_requests(pad, &[]).unwrap();
    r.s.set_requests(b, &[Request { key: ORE, count: 25, platforms: true, ..Default::default() }]).unwrap();
    r.run(5);
    assert_eq!(r.s.pods().count(), 0);
    r.s.set_sharing(a, true).unwrap();
    r.run(r.s.tuning().pod_across as u64 + 1);
    assert_eq!((r.s.hub_stock(a, ORE), r.s.hub_stock(b, ORE)), (15, 25));
}

#[test]
fn a_platform_from_its_starter_pack_to_its_end() {
    let mut r = Rig::new(0);
    let spec = PlatformSpec { force: ForceId(0), surface: SurfaceId(1), tag: 4, stage: Stage::Wanted, place: Place::At(HOME), mass: 1000, paused: false };
    let p = r.s.add_platform(spec).unwrap();
    let s = r.s.add_silo(HOME, ForceId(0), 0).unwrap();
    r.run(2);
    assert_eq!(r.state(p), State::StarterWanted);
    r.s.launch(s, p, &[(GEAR, 1)], 0).unwrap();
    r.run(1);
    assert_eq!(r.state(p), State::StarterOnWay);
    r.run(r.s.tuning().pod_up as u64);
    assert_eq!(r.state(p), State::NoSchedule);
    r.s.launch(s, p, &[(GEAR, 2)], 0).unwrap();
    r.s.remove_platform(p).unwrap();
    // Its place in the market is not reused while the pod is under way.
    let q = r.platform(HOME);
    r.run(r.s.tuning().pod_up as u64);
    assert_eq!(r.when(|e| matches!(e, Effect::Unload { count: 2, lost: true, .. })).len(), 1);
    assert_eq!((r.s.platform(p), r.s.hub_stock(q, GEAR)), (None, 0));
    assert_eq!(r.s.touch(p, true), Err(SpaceError::Unknown));
}

/// Counts against brute force: every asteroid's straight line is followed tick
/// by tick from where it is first seen.
#[test]
fn captures_and_impacts_at_rest() {
    let mut r = Rig::new(Q32 as u64 / 30);
    let p = r.platform(HOME);
    let spec = CollectorSpec { centre: Pos::new(0, -4 * FX), reach: 6 * FX as u32, arms: 1000, arm_speed: 1 << 24, accept: 1 };
    r.s.add_collector(p, spec).unwrap();
    let (mut caught, mut struck, mut seen) = (vec![], vec![], 0);
    for _ in 0..30_000 {
        r.run(1);
        for a in r.s.asteroids(p).filter(|a| a.id.0 >= seen).collect::<Vec<_>>() {
            seen = a.id.0 + 1;
            let (x, y) = ((a.pos.x as i64) << 16, (a.pos.y as i64) << 16);
            for k in 1..20_000 {
                let (x, y) = (x + a.velocity.0 as i64 * k, y + a.velocity.1 as i64 * k);
                let (dx, dy) = (x as i128, y as i128 + 4 * T as i128);
                let half = 30 << 16;
                if dx * dx + dy * dy <= (6 * T as i128).pow(2) {
                    caught.push(r.s.now() + k as u64);
                    break;
                }
                if x + half >= -3 * T && x - half < 3 * T && y + half >= -3 * T && y - half < 3 * T {
                    struck.push(r.s.now() + k as u64);
                    break;
                }
            }
        }
    }
    let end = r.s.now();
    let known = |mut v: Vec<Tick>| {
        v.sort();
        v.retain(|&t| t <= end);
        v
    };
    assert!(caught.len() > 100 && struck.len() > 100, "{} {}", caught.len(), struck.len());
    // Brute force starts from rounded positions, so a tick may differ.
    for (mine, theirs) in [(r.when(|e| matches!(e, Effect::Caught { .. })), known(caught)), (r.when(|e| matches!(e, Effect::Impact { .. })), known(struck))] {
        assert!(mine.len().abs_diff(theirs.len()) <= 1);
        assert!(mine.iter().zip(&theirs).all(|(a, b)| a.abs_diff(*b) <= 1));
    }
    assert_eq!(r.when(|e| matches!(e, Effect::Stored { .. })).len() + r.s.arms_out(p, CollectorId(0)).count(), r.when(|e| matches!(e, Effect::Caught { .. })).len());
}

#[test]
fn one_arm_takes_one_at_a_time() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    let spec = CollectorSpec { centre: Pos::new(0, -20 * FX), reach: 5 * FX as u32, arms: 1, arm_speed: 1 << 20, accept: 1 };
    let c = r.s.add_collector(p, spec).unwrap();
    for _ in 0..2 {
        r.s.add_asteroid(p, CHUNK, Pos::new(0, -18 * FX), (0, 0), 0).unwrap();
    }
    r.run(1);
    let back = r.s.arms_out(p, c).next().unwrap().0;
    // 2 tiles out and back at 1/16 tile a tick.
    assert_eq!((back - r.s.now(), r.s.asteroids(p).count()), (64, 1));
    r.run(63);
    assert_eq!(r.s.asteroids(p).count(), 1);
    r.run(1);
    assert_eq!(r.when(|e| matches!(e, Effect::Caught { .. })), [1, 65]);
    // Switched off, it lets the next one be.
    r.s.set_collector_accept(p, c, 0).unwrap();
    r.s.add_asteroid(p, CHUNK, Pos::new(0, -18 * FX), (0, 0), 0).unwrap();
    r.run(200);
    assert_eq!(r.s.asteroids(p).count(), 1);
    let near = |a: (i32, i32), b: (i32, i32)| r.s.asteroids_in(p, Pos::from_tile(a.0, a.1), Pos::from_tile(b.0, b.1)).count();
    assert_eq!((near((-1, -19), (1, -17)), near((2, -19), (4, -17))), (1, 0));
}

#[test]
fn what_is_shot_breaks_up() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    let a = r.s.add_asteroid(p, KindId(1), Pos::new(0, -20 * FX), (0, 0), 100).unwrap();
    assert_eq!(r.s.hit_asteroid(p, a, 99), Ok(false));
    assert_eq!(r.s.hit_asteroid(p, a, 99), Ok(true));
    assert_eq!(r.s.asteroids(p).count(), 0);
    r.run(1);
    assert_eq!(r.s.asteroids(p).map(|a| (a.kind, a.pos.x)).collect::<Vec<_>>(), [(CHUNK, 50); 2]);
    assert_eq!(r.s.hit_asteroid(p, a, 1), Err(SpaceError::Unknown));
    assert_eq!(r.s.hit_asteroid(p, AsteroidId(1), 1), Ok(false), "chunks cannot be shot");
}

/// Seven platforms at rest and a thousand silos: ticks in which nothing falls
/// due do no work at all, and draw no random numbers.
#[test]
fn rest_costs_nothing() {
    let mut r = Rig::new(Q32 as u64 / 400);
    let wait = [Wait::and(Cond::AllRequests), Wait::or(Cond::Inactivity(1 << 30))];
    for i in 0..7 {
        let p = r.platform(LocationId(i % 2));
        r.s.set_requests(p, &[Request::from_planet(ORE, 100, LocationId::NONE)]).unwrap();
        r.schedule(p, &[(LocationId(i % 2), &wait), (LocationId(1 - i % 2), &wait)]);
    }
    for i in 0..1000 {
        let s = r.s.add_silo(LocationId(i % 2), ForceId(0), 0).unwrap();
        r.s.set_silo_ready(s, true).unwrap();
        r.s.set_silo_stock(s, GEAR, 500).unwrap();
    }
    r.run(10);
    let (before, mut quiet) = (r.s.work(), 0);
    for _ in 0..5000 {
        let (w, rng) = (r.s.work(), r.rng.clone());
        r.w.take(&mut r.s);
        let due = r.w.0.contains_key(&(r.s.now() + 1));
        r.run(1);
        if !due {
            assert_eq!((r.s.work(), r.rng.clone()), (w, rng));
            quiet += 1;
        }
    }
    let w = r.s.work();
    assert!(quiet > 4000, "{quiet}");
    assert!(w.field_events > before.field_events);
    assert_eq!((w.platforms_moved, w.asteroids_moved, w.decisions, w.trades), (before.platforms_moved, before.asteroids_moved, before.decisions, before.trades));
}

#[test]
fn bad_input_is_refused() {
    let mut r = Rig::new(0);
    let p = r.platform(HOME);
    let bad = Schedule { records: vec![Record::new(LocationId(9), &[])], interrupts: vec![] };
    assert_eq!(r.s.set_schedule(p, bad, 0), Err(SpaceError::Invalid));
    assert_eq!(r.s.set_tile(p, DECK_LIMIT, 0, true), Err(SpaceError::Invalid));
    assert_eq!(r.s.add_asteroid(p, KindId(1), Pos::new(0, 0), (0, 0), 0), Err(SpaceError::Invalid));
    assert_eq!(r.s.set_silo_ready(SiloId(0), true), Err(SpaceError::Unknown), "a hub is no silo");
    assert_eq!(r.s.go_to(p, 0), Err(SpaceError::Invalid));
    let route = RouteSpec { from: HOME, to: HOME, length: 5, spawns: vec![] };
    assert_eq!(r.s.add_route(route), Err(SpaceError::Invalid));
    assert_eq!(key(3), Key::new(ItemId(3), QualityId(0)));
}
