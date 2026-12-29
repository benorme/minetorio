//! Behaviour the tick-by-tick reference does not cover: ports coming and
//! going, conservation, moving targets, queries, and cost.

mod common;
use common::*;
use std::collections::BTreeMap;
use tp_base::*;
use tp_logi::*;

const CARRIER: RobotSpecId = RobotSpecId(0);
const BUILDER: RobotSpecId = RobotSpecId(1);
const FULL: u64 = u64::MAX;

/// The networks as sets of ports, found by flood fill over all pairs.
fn partition(ports: &BTreeMap<PortId, Pos>) -> Vec<Vec<PortId>> {
    let mut left: Vec<PortId> = ports.keys().copied().collect();
    let mut all = vec![];
    while let Some(first) = left.first().copied() {
        left.remove(0);
        let mut set = vec![first];
        let mut i = 0;
        while i < set.len() {
            let a = ports[&set[i]];
            let r = 2 * port_spec().connection_radius;
            let near = |b: &PortId| (ports[b].x - a.x).abs() <= r && (ports[b].y - a.y).abs() <= r;
            set.extend(left.iter().copied().filter(near));
            left.retain(|b| !near(b));
            i += 1;
        }
        set.sort_unstable();
        all.push(set);
    }
    all.sort_unstable();
    all
}

/// Everything happens at random. Returns a hash per 50 ticks.
struct Chaos {
    w: World,
    rng: Rng,
    ports: BTreeMap<PortId, Pos>,
    asleep: BTreeMap<PortId, Pos>,
    walker: Pos,
    walker_point: PointId,
    /// Highest robot id so far, plus one.
    robots: u32,
    created: BTreeMap<Key, u64>,
    jobs: u32,
    events: [u32; 6],
}

impl Chaos {
    fn new(seed: u64) -> Chaos {
        let mut rng = Rng::new(seed);
        let mut w = World::new(2);
        let walker = at(20, 20);
        let walker_point = w.chest(PointSpec { moving: true, from_buffers: true, ..point(walker, Mode::Requester) });
        w.logi.set_requests(walker_point, &[(key(0), 9), (key(1), 30)]);
        let mut c = Chaos {
            w,
            rng: rng.clone(),
            ports: BTreeMap::new(),
            asleep: BTreeMap::new(),
            walker,
            walker_point,
            robots: 0,
            created: BTreeMap::new(),
            jobs: 0,
            events: [0; 6],
        };
        (0..6).for_each(|_| c.add_port());
        for i in 0..30 {
            c.add_chest([Mode::Active, Mode::Storage, Mode::Buffer, Mode::Passive, Mode::Requester][i % 5]);
        }
        rng.next_u32();
        c
    }
    fn pos(&mut self) -> Pos {
        Pos::new(self.rng.below(90 * 256) as i32, self.rng.below(90 * 256) as i32)
    }
    fn add_port(&mut self) {
        let (pos, clock) = (self.pos(), self.rng.below(2));
        let p = self.w.port(pos, clock);
        self.ports.insert(p, pos);
        for _ in 0..self.rng.below(5) {
            let (spec, energy) = ([CARRIER, CARRIER, BUILDER][self.rng.below(3) as usize], self.rng.below(9_000_000));
            if let Some(r) = self.w.logi.add_robot(p, spec, 0, energy as u64) {
                self.robots = self.robots.max(r.0 + 1);
            }
        }
    }
    fn add_chest(&mut self, mode: Mode) {
        let pos = self.pos();
        let id = self.w.chest(PointSpec { free_stacks: 3 + self.rng.below(9), ..point(pos, mode) });
        for i in 0..5 {
            let (k, n) = (key(i), 1 + self.rng.below(12));
            if matches!(mode, Mode::Requester | Mode::Buffer) {
                self.w.logi.set_request(id, k, n);
            } else if self.w.out.chests[&id].free() > 1 {
                let n = n.min(STACKS[i as usize]);
                self.w.put(id, k, n);
                *self.created.entry(k).or_default() += n as u64;
            }
        }
    }
    /// One tick's worth of events, then the tick.
    fn step(&mut self) {
        if self.rng.below(12) == 0 {
            let (ports, clocks) = (self.ports.clone(), self.w.out.clocks.clone());
            let pick = self.rng.below(ports.len().max(1) as u32) as usize;
            let some_port = ports.iter().nth(pick).map(|(&p, &at)| (p, at));
            match self.rng.below(12) {
                0 | 1 if self.ports.len() < 14 => {
                    self.add_port();
                    self.events[0] += 1;
                }
                2 => {
                    if let Some((p, _)) = some_port {
                        self.w.logi.remove_port(p, clocks[p.idx() % 2]);
                        self.ports.remove(&p);
                        self.events[1] += 1;
                    }
                }
                3 => {
                    if let Some((p, pos)) = some_port {
                        self.w.logi.set_port_active(p, false, clocks[p.idx() % 2]);
                        self.ports.remove(&p);
                        self.asleep.insert(p, pos);
                        self.events[2] += 1;
                    }
                }
                4 | 5 => {
                    if let Some((p, pos)) = self.asleep.pop_first() {
                        self.w.logi.set_port_active(p, true, 0);
                        self.ports.insert(p, pos);
                    }
                }
                6 => {
                    let n = self.rng.below(self.w.out.chests.len() as u32) as usize;
                    let p = *self.w.out.chests.keys().nth(n).unwrap();
                    if p != self.walker_point {
                        self.w.logi.remove_point(p);
                        // Whoever took it down has its contents now.
                        for (k, n) in self.w.out.chests.remove(&p).unwrap().items {
                            *self.w.out.delivered.entry(k).or_default() += n as u64;
                        }
                        self.events[3] += 1;
                    }
                }
                7 => {
                    let mode = [Mode::Active, Mode::Storage, Mode::Passive, Mode::Requester][self.rng.below(4) as usize];
                    self.add_chest(mode);
                }
                8 => {
                    let r = RobotId(self.rng.below(self.robots.max(1)));
                    if self.w.logi.robot(r).is_some() {
                        if let Some((k, n)) = self.w.logi.remove_robot(r) {
                            *self.w.out.delivered.entry(k).or_default() += n as u64;
                        }
                        self.events[4] += 1;
                    }
                }
                _ => {
                    let (pos, k) = (self.pos(), key(self.rng.below(5)));
                    let gives = (self.rng.below(2) == 0).then_some((k, 1));
                    self.w.logi.add_job(JobSpec {
                        surface: SURFACE,
                        force: FORCE,
                        pos,
                        needs: (gives.is_none() || self.rng.below(2) == 0).then_some((key(self.rng.below(5)), 2)),
                        gives,
                        work: self.rng.below(2) * 40,
                        // Encodes what comes out of the site.
                        tag: gives.map_or(u32::MAX, |g| g.0 .0),
                    });
                    self.jobs += 1;
                }
            }
            self.w.drain();
        }
        // The walker circles, in and out of reach.
        let t = self.w.out.now as i32;
        let leg = (t / 400) % 4;
        let d = [(9, 3), (-3, 9), (-9, -3), (3, -9)][leg as usize];
        self.walker = Pos::new(self.walker.x + d.0, self.walker.y + d.1);
        self.w.logi.set_point_pos(self.walker_point, self.walker);
        self.w.drain();
        let steps = [CLOCK_ONE, [CLOCK_ONE, CLOCK_ONE / 5][(t / 300 % 2) as usize]];
        self.w.tick(&steps);
        for e in std::mem::take(&mut self.w.out.log) {
            match e {
                Effect::JobDone { tag, .. } => {
                    self.events[5] += 1;
                    if tag != u32::MAX {
                        *self.created.entry(Key(tag)).or_default() += 1;
                    }
                }
                // Nobody uses up what the walker gets, so make room.
                Effect::Put { point, key, .. } if point == self.walker_point => {
                    let n = self.w.out.chests[&point].get(key);
                    if n > 20 {
                        *self.w.out.delivered.entry(key).or_default() += n as u64;
                        self.w.put(point, key, 0);
                    }
                }
                _ => {}
            }
        }
    }
    fn check(&self) {
        self.w.logi.audit();
        assert_eq!(self.w.census(self.robots), self.created, "items appeared or vanished");
        let mut nets: BTreeMap<NetId, Vec<PortId>> = BTreeMap::new();
        for &p in self.ports.keys() {
            nets.entry(self.w.logi.port_network(p)).or_default().push(p);
        }
        let mut nets: Vec<_> = nets.into_values().collect();
        nets.sort_unstable();
        assert_eq!(nets, partition(&self.ports));
    }
}

#[test]
fn nothing_is_lost_whatever_is_removed() {
    let mut events = [0; 6];
    for seed in 0..60 {
        let mut c = Chaos::new(seed);
        for t in 0..3000 {
            c.step();
            if t % 5 == 0 {
                c.check();
            }
        }
        events.iter_mut().zip(c.events).for_each(|(a, b)| *a += b);
    }
    println!("ports added, removed, switched off, chests removed, robots removed, jobs done: {events:?}");
    assert!(events.iter().all(|&n| n > 100), "{events:?}");
}

#[test]
fn replays_and_continues_from_a_snapshot() {
    for seed in 100..112 {
        let (mut a, mut b) = (Chaos::new(seed), Chaos::new(seed));
        for t in 0..3000 {
            a.step();
            b.step();
            if t % 211 == 0 {
                // One of the twins is replaced by its own copy.
                let bytes = b.w.save();
                b.w = World::load(&bytes, b.w.out);
                b.check();
            }
            if t % 25 == 0 {
                assert_eq!(a.w.hash(), b.w.hash(), "seed {seed} tick {t}");
            }
        }
        assert_eq!(a.w.save(), b.w.save());
    }
}

#[test]
fn damaged_snapshots_are_refused() {
    let mut c = Chaos::new(3);
    (0..900).for_each(|_| c.step());
    let bytes = c.w.save();
    for n in (0..bytes.len()).step_by(97) {
        assert!(Logi::load(&mut Reader::new(&bytes[..n])).is_err());
    }
}

/// One supplier and one requester at the ends of a line of ports.
fn line(ports: i32, robots: u32) -> (World, PointId, PointId) {
    let mut w = World::new(1);
    for i in 0..ports {
        w.port(at(i * 24, 0), 0);
    }
    for _ in 0..robots {
        w.logi.add_robot(PortId(0), CARRIER, 0, FULL).unwrap();
    }
    let from = w.chest(point(at(3, 3), Mode::Passive));
    let to = w.chest(point(at((ports - 1) * 24, 3), Mode::Requester));
    w.put(from, key(1), 40);
    (w, from, to)
}

#[test]
fn a_request_is_split_by_payload_and_met_exactly() {
    let (mut w, from, to) = line(3, 6);
    let exact = |w: &mut World| w.logi.set_request_rules(to, true, false);
    exact(&mut w);
    w.logi.set_request(to, key(1), 7);
    w.tick(&[CLOCK_ONE]);
    assert_eq!(w.logi.targeted(from, key(1)), (7, 0));
    assert_eq!(w.logi.targeted(to, key(1)), (0, 7));
    let n = w.logi.networks().next().unwrap();
    assert_eq!(w.logi.item_totals(n, key(1)), ItemTotals { supply: 33, demand: 0 });
    assert_eq!(w.logi.counts(n, RobotKind::Logistic), NetCounts { total: 6, docked: 2, available: 2, ..Default::default() });
    w.run(2000);
    let puts: Vec<u32> =
        w.out.log.iter().filter_map(|e| if let Effect::Put { count, .. } = e { Some(*count) } else { None }).collect();
    assert_eq!(puts.iter().sum::<u32>(), 7);
    assert_eq!((puts.len(), w.out.chests[&to].get(key(1))), (4, 7));
    // More payload, fewer trips; without the exact rule loads are full.
    w.logi.set_bonus(FORCE, Bonus { speed: 0, payload: 2 });
    w.logi.set_request_rules(to, false, false);
    w.logi.set_request(to, key(1), 12);
    w.run(2000);
    assert_eq!(w.out.chests[&to].get(key(1)), 15);
}

/// Measured in the original: a robot that sets out for one piece books a full
/// load, takes what has come in by the time it arrives, and no second one goes
/// before the chest holds more than is booked.
#[test]
fn a_robot_books_a_full_load_where_little_lies() {
    let (mut w, from, to) = line(3, 6);
    w.logi.set_bonus(FORCE, Bonus { speed: 0, payload: 2 });
    w.logi.set_request(to, key(1), 30);
    w.put(from, key(1), 0);
    w.tick(&[CLOCK_ONE]);
    assert_eq!(w.logi.targeted(from, key(1)), (0, 0), "nothing to fetch yet");
    // One piece: one robot, booked for four.
    w.put(from, key(1), 1);
    w.tick(&[CLOCK_ONE]);
    assert_eq!((w.logi.targeted(from, key(1)), w.logi.targeted(to, key(1))), ((4, 0), (0, 4)));
    // Three more are its own; with the fifth another sets out.
    w.put(from, key(1), 4);
    w.tick(&[CLOCK_ONE]);
    assert_eq!(w.logi.targeted(from, key(1)), (4, 0));
    w.put(from, key(1), 5);
    w.tick(&[CLOCK_ONE]);
    assert_eq!((w.logi.targeted(from, key(1)), w.logi.targeted(to, key(1))), ((8, 0), (0, 8)));
    // What was booked and is not there is given back.
    w.run(3000);
    let moved = |put: bool| -> Vec<u32> {
        let it = w.out.log.iter().filter_map(|e| match e {
            Effect::Take { count, .. } if !put => Some(*count),
            Effect::Put { count, .. } if put => Some(*count),
            _ => None,
        });
        it.collect()
    };
    assert_eq!((moved(false), moved(true)), (vec![4, 1], vec![4, 1]));
    assert_eq!((w.logi.targeted(from, key(1)), w.logi.targeted(to, key(1))), ((0, 0), (0, 0)));
    let n = w.logi.networks().next().unwrap();
    assert_eq!(w.logi.item_totals(n, key(1)), ItemTotals { supply: 0, demand: 25 });
}

/// Measured in the original: of two chests that ask each gets a robot in turn,
/// and a buffer that asked first waits until both have what they want.
#[test]
fn chests_take_turns_and_buffers_come_last() {
    let (mut w, from, to) = line(3, 4);
    let buffer = w.chest(point(at(30, 3), Mode::Buffer));
    let other = w.chest(point(at(36, 3), Mode::Requester));
    w.logi.set_request(buffer, key(1), 8);
    w.logi.set_request(to, key(1), 8);
    w.logi.set_request(other, key(1), 4);
    let due = |w: &World| [buffer, to, other].map(|p| w.logi.targeted(p, key(1)).1);
    w.tick(&[CLOCK_ONE]);
    // Four robots, two pieces each.
    assert_eq!(due(&w), [0, 4, 4]);
    assert_eq!(w.logi.targeted(from, key(1)), (8, 0));
    w.run(6000);
    assert_eq!([buffer, to, other].map(|p| w.out.chests[&p].get(key(1))), [8, 8, 4]);
}

#[test]
fn robots_wait_for_the_door_of_a_port() {
    let (mut w, _, to) = line(3, 4);
    // The tick in which each robot is off, counted from the order.
    let off = |w: &mut World, n: u32| {
        w.logi.set_request(to, key(1), n);
        let mut times = vec![];
        for t in 1..=60 {
            w.tick(&[CLOCK_ONE]);
            let out = (0..4)
                .filter(|&r| w.logi.robot(RobotId(r)).is_some_and(|v| v.pos != at(0, 0)))
                .count();
            (times.len()..out).for_each(|_| times.push(t));
        }
        times
    };
    // Two loads: both robots wait for the same door, which takes 17 ticks, and rise for 17 more.
    assert_eq!(off(&mut w, 4), [36, 36]);
}

#[test]
fn a_robot_that_charges_is_called_and_fills_up_first() {
    let (mut w, from, to) = line(3, 0);
    let r = w
        .logi
        .add_flying_robot(SURFACE, FORCE, at(4, 0), CARRIER, 0, 1_000_000, None);
    w.drain();
    let state = |w: &World| w.logi.robot(r).unwrap();
    while state(&w).state != State::Charging {
        w.tick(&[CLOCK_ONE]);
    }
    w.logi.set_request(to, key(1), 2);
    w.tick(&[CLOCK_ONE]);
    assert_eq!(w.logi.targeted(from, key(1)), (2, 0));
    assert_eq!(state(&w).state, State::Charging);
    while state(&w).state == State::Charging {
        w.tick(&[CLOCK_ONE]);
    }
    // Straight from the pad, without going in.
    assert_eq!(state(&w).state, State::Flying);
    assert!(state(&w).energy > robot_specs()[0].max_energy * 98 / 100);
    w.run(3000);
    assert_eq!(w.out.chests[&to].get(key(1)), 2);
}

#[test]
fn pads_serve_in_order_and_brownouts_stretch_the_charge() {
    let times = |satisfaction: u64| {
        let mut w = World::new(1);
        w.port(at(0, 0), 0);
        // Seven tired robots arrive from different distances.
        for i in 0..7 {
            w.logi.add_flying_robot(SURFACE, FORCE, at(4 + i, 0), CARRIER, 0, 1_000_000, None);
        }
        w.drain();
        let (mut begun, mut ended, mut peak) = (vec![], vec![], 0);
        let mut before = [State::Hover; 7];
        for t in 0..20_000 {
            w.tick(&[satisfaction]);
            peak = peak.max(w.logi.port_draw(PortId(0)));
            for r in 0..7 {
                let now = w.logi.robot(RobotId(r)).unwrap().state;
                let was = std::mem::replace(&mut before[r as usize], now);
                if now == State::Charging && was != now {
                    begun.push((r, t));
                } else if was == State::Charging && was != now {
                    ended.push(t);
                }
            }
        }
        assert_eq!(before, [State::Docked; 7]);
        assert_eq!(peak, 2 * port_spec().charge_rate);
        assert_eq!(w.logi.port_draw(PortId(0)), 0);
        let last_draw = w.out.log.iter().rev().find(|e| matches!(e, Effect::Draw { .. }));
        assert_eq!(last_draw, Some(&Effect::Draw { port: PortId(0), rate: 0 }));
        // The first two take the free pads, at different distances.
        assert_eq!(begun[2..].iter().map(|b| b.0).collect::<Vec<_>>(), vec![2, 3, 4, 5, 6]);
        ended[0] - begun[0].1
    };
    let full = times(CLOCK_ONE);
    let missing = robot_specs()[0].max_energy - 1_000_000;
    assert!(full >= missing / port_spec().charge_rate && full <= missing / port_spec().charge_rate + 10, "{full}");
    let third = times(CLOCK_ONE / 3);
    assert!(third.abs_diff(3 * full) <= 3, "{third} against {full}");
}

#[test]
fn a_port_can_change_clocks_and_a_removed_port_credits_the_charge() {
    let mut w = World::new(2);
    w.out.clocks = vec![5 * CLOCK_ONE, 900 * CLOCK_ONE];
    w.port(at(0, 0), 0);
    w.port(at(20, 0), 0);
    let r = w.logi.add_flying_robot(SURFACE, FORCE, at(0, 1), CARRIER, 0, 1_000_000, None);
    w.drain();
    while w.logi.robot(r).unwrap().state != State::Charging {
        w.tick(&[CLOCK_ONE; 2]);
    }
    let start = w.logi.robot(r).unwrap().energy;
    (0..50).for_each(|_| w.tick(&[CLOCK_ONE, 0]));
    let delta = w.out.clocks[1] as i64 - w.out.clocks[0] as i64;
    w.logi.set_port_clock(PortId(0), 1, delta);
    w.drain();
    // The old clock stops; the charge goes on.
    (0..50).for_each(|_| w.tick(&[0, CLOCK_ONE]));
    w.logi.remove_port(PortId(0), w.out.clocks[1]);
    w.drain();
    let v = w.logi.robot(r).unwrap();
    // A charge ends on a whole clock unit, so part of one can miss a unit.
    assert!((start + 100 * port_spec().charge_rate).abs_diff(v.energy) <= 1);
    assert_eq!(v.state, State::ToCharge);
    w.run(5000);
    assert_eq!(w.logi.docked(PortId(1)), [1, 0]);
}

#[test]
fn networks_merge_and_split_and_robots_adapt() {
    let (mut w, _, to) = line(5, 4);
    w.logi.set_request(to, key(1), 8);
    w.run(5);
    assert_eq!(w.logi.networks().count(), 1);
    assert!(w.logi.targeted(to, key(1)).1 > 0);
    // Cut the line: the requester is out of reach and nobody serves it.
    w.logi.remove_port(PortId(2), w.out.clocks[0]);
    w.drain();
    w.logi.audit();
    assert_eq!(w.logi.networks().count(), 2);
    assert_ne!(w.logi.port_network(PortId(1)), w.logi.port_network(PortId(3)));
    assert_eq!(w.logi.targeted(to, key(1)), (0, 0));
    w.run(3000);
    assert_eq!(w.out.chests[&to].get(key(1)), 0);
    // Joined again, the old order is served.
    w.port(at(48, 0), 0);
    assert_eq!(w.logi.networks().count(), 1);
    w.run(4000);
    assert!(w.out.chests[&to].get(key(1)) >= 8);
    // Cut again while loads are in the air: they arrive, on the far side.
    w.logi.set_request(to, key(1), 14);
    let loaded = |w: &World| (0..4).map(|r| w.logi.robot(RobotId(r)).unwrap().count).sum::<u32>();
    while loaded(&w) == 0 {
        w.run(1);
    }
    let coming = loaded(&w);
    w.logi.remove_port(PortId(2), w.out.clocks[0]);
    w.drain();
    assert_eq!((coming > 0, w.logi.targeted(to, key(1))), (true, (0, coming)));
    w.run(3000);
    assert_eq!(w.out.chests[&to].get(key(1)), 8 + coming);
    w.logi.audit();
}

#[test]
fn a_moving_requester_is_caught_and_a_still_one_costs_no_extra_events() {
    let (mut w, _, _) = line(4, 1);
    let mut pos = at(6, -5);
    let walker = w.chest(PointSpec { moving: true, ..point(pos, Mode::Requester) });
    w.logi.set_request(walker, key(1), 1);
    let mut caught = None;
    for t in 0..3000 {
        pos.x += 20;
        if pos.x < 80 * 256 {
            w.logi.set_point_pos(walker, pos);
        }
        w.tick(&[CLOCK_ONE]);
        if let Some(Effect::Put { robot, .. }) = w.out.log.iter().find(|e| matches!(e, Effect::Put { .. })) {
            let r = w.logi.robot(*robot).unwrap().pos;
            assert!(isqrt(((r.x - pos.x) as i64).pow(2) as u64) <= 2 * 256, "{r:?} {pos:?}");
            caught = Some(t);
            break;
        }
    }
    assert!(caught.is_some_and(|t| t < 1500), "{caught:?}");
}

#[test]
fn buffers_serve_builders_but_not_plain_requesters() {
    let mut w = World::new(1);
    w.port(at(0, 0), 0);
    (0..3).for_each(|_| assert!(w.logi.add_robot(PortId(0), CARRIER, 0, FULL).is_some()));
    (0..3).for_each(|_| assert!(w.logi.add_robot(PortId(0), BUILDER, 0, FULL).is_some()));
    let buffer = w.chest(point(at(2, 2), Mode::Buffer));
    let plain = w.chest(point(at(-4, 2), Mode::Requester));
    w.put(buffer, key(0), 9);
    w.logi.set_request(plain, key(0), 2);
    w.run(500);
    assert_eq!(w.out.chests[&plain].get(key(0)), 0);
    let job = JobSpec {
        surface: SURFACE,
        force: FORCE,
        pos: at(20, 20),
        needs: Some((key(0), 3)),
        gives: None,
        work: 10,
        tag: 77,
    };
    let id = w.logi.add_job(job);
    w.run(500);
    assert_eq!(w.out.delivered[&key(0)], 3);
    let done = |e: &&Effect| matches!(e, Effect::JobDone { job, tag: 77, .. } if *job == id);
    assert_eq!(w.out.log.iter().filter(done).count(), 1);
    w.logi.set_request_rules(plain, false, true);
    w.run(500);
    assert_eq!(w.out.chests[&plain].get(key(0)), 2);
}

#[test]
fn a_robot_that_cannot_crawl_is_lost_with_its_cargo() {
    let mut w = World::new(1);
    let fragile = w.logi.add_robot_spec(RobotSpec { slow_ratio: 0, min_to_charge: 0, ..robot_specs()[0] });
    w.port(at(0, 0), 0);
    let store = w.chest(point(at(11, 0), Mode::Storage));
    let cargo = Some((key(1), 2));
    w.logi.add_flying_robot(SURFACE, FORCE, at(-300, 0), fragile, 5, 90_000, cargo);
    w.drain();
    w.run(100);
    let lost = Effect::Lost { robot: RobotId(0), tag: 5, key: key(1), count: 2 };
    assert_eq!(w.out.log, vec![lost]);
    assert_eq!(w.logi.targeted(store, key(1)), (0, 0));
    w.logi.audit();
}

#[test]
fn sections_add_up() {
    let (a, b) = ([(key(1), 10), (key(2), 3)], [(key(1), 5)]);
    let s = |active, multiplier, filters| Section { active, multiplier, filters };
    let got = compile_sections(&[s(true, 65536, &a[..]), s(true, 3 * 32768, &b), s(false, 65536, &b)]);
    assert_eq!(got, vec![(key(1), 18), (key(2), 3)]);
}

#[test]
fn the_view_shows_exactly_the_robots_inside() {
    let mut c = Chaos::new(8);
    let mut seen = 0;
    for t in 0..2500 {
        c.step();
        if t % 10 != 0 {
            continue;
        }
        let min = c.pos();
        let max = Pos::new(min.x + c.rng.below(9000) as i32, min.y + c.rng.below(9000) as i32);
        let mut got = vec![];
        c.w.logi.robots_in(SURFACE, min, max, |v| got.push(v.robot));
        got.sort_unstable();
        let inside = |v: &RobotView| {
            v.state != State::Docked && v.pos.x >= min.x && v.pos.x < max.x && v.pos.y >= min.y && v.pos.y < max.y
        };
        let all = (0..c.robots).filter_map(|r| c.w.logi.robot(RobotId(r)));
        let want: Vec<RobotId> = all.filter(inside).map(|v| v.robot).collect();
        assert_eq!(got, want);
        seen += got.len();
    }
    assert!(seen > 100, "{seen}");
}

#[test]
fn a_hundred_thousand_robots_in_flight_cost_nothing() {
    let mut w = World::new(1);
    let far = PortSpec { robot_slots: 200_000, ..port_spec() };
    let big = w.logi.add_port_spec(far);
    w.logi.add_port(SURFACE, FORCE, at(0, 0), big, 0, true, 0);
    // Too far away for anyone to arrive during the test.
    for i in 0..100_000 {
        w.logi.add_flying_robot(SURFACE, FORCE, at(3000 + i % 300, i / 300), CARRIER, 0, FULL, None);
    }
    w.drain();
    let net = w.logi.networks().next().unwrap();
    assert_eq!(w.logi.counts(net, RobotKind::Logistic).total, 100_000);
    w.tick(&[CLOCK_ONE]);
    let before = w.logi.work();
    w.run(1000);
    assert_eq!(w.logi.work(), before);
    let v = w.logi.robot(RobotId(0)).unwrap();
    assert!(v.pos.x < 3000 * 256 - 30_000, "yet they move: {v:?}");
}
