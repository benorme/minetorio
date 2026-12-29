//! Schedules, edits, snapshots and sleeping.

mod common;

use common::*;
use std::cell::Cell;
use std::collections::BTreeSet;
use tp_base::{Reader, Rng, Snapshot, Writer};
use tp_rail::*;

/// Answers conditions from a few switches and counts the questions.
#[derive(Default)]
struct Outside {
    full: Cell<bool>,
    fuel_low: Cell<bool>,
    asked: Cell<u32>,
}

impl Query for Outside {
    fn check(&self, _: TrainId, c: &Cond) -> bool {
        self.asked.set(self.asked.get() + 1);
        match c {
            Cond::Full => self.full.get(),
            Cond::Circuit(1) => self.fuel_low.get(),
            _ => false,
        }
    }
}

/// A ring of `n` blocks of 60 tiles with a stop named `i` at the end of each.
fn ring(n: usize) -> (Yard, Vec<PieceId>, Vec<StopId>) {
    let mut y = Yard::new();
    let half = n / 2;
    let joints: Vec<_> = (0..n)
        .map(|i| if i < half { y.joint(i as i32 * 60, 0) } else { y.joint((n - 1 - i) as i32 * 60, 60) })
        .collect();
    let p: Vec<_> = (0..n).map(|i| y.track(joints[i], joints[(i + 1) % n])).collect();
    for &p in &p {
        y.rail.add_signal(p, 1, SignalKind::Normal).unwrap();
    }
    let s = (0..n).map(|i| y.stop(p[i], 0, i as u32, NO_LIMIT)).collect();
    (y, p, s)
}

fn place(y: &mut Yard, p: PieceId) -> TrainId {
    y.rail.add_train(&consist(1, false), TrackPos { piece: p, dir: 0, offset: 30 * TILE }, &[]).unwrap()
}

/// Ticks until the train arrives somewhere.
fn until_arrival(y: &mut Yard, q: &Outside, t: TrainId) -> StopId {
    for _ in 0..20_000 {
        y.rail.clear_events();
        y.rail.tick(q);
        for e in y.rail.events() {
            if let Event::Arrived { train, stop } = *e {
                if train == t {
                    return stop;
                }
            }
        }
    }
    panic!("no arrival, {:?}", y.rail.train_state(t));
}

fn stays(y: &mut Yard, q: &Outside, t: TrainId) -> u32 {
    for n in 0..5000 {
        if !y.rail.is_standing(t) {
            return n;
        }
        y.rail.tick(q);
    }
    5000
}

#[test]
fn wait_groups_and_timers() {
    let (mut y, p, s) = ring(6);
    let q = Outside::default();
    let t = place(&mut y, p[0]);
    // (full and 100 ticks) or 400 ticks without activity.
    let wait = [Wait::and(Cond::Full), Wait::and(Cond::Time(100)), Wait::or(Cond::Inactivity(400))];
    let sched = Schedule { records: vec![Record::stop(name(2), &wait), Record::stop(name(4), &[])], interrupts: vec![] };
    y.rail.set_schedule(t, sched, 0).unwrap();
    assert_eq!(until_arrival(&mut y, &q, t), s[2]);
    assert_eq!(stays(&mut y, &q, t), 400);
    assert_eq!(until_arrival(&mut y, &q, t), s[4]);
    assert_eq!(until_arrival(&mut y, &q, t), s[2]);
    // Full at once, but the time must still pass.
    q.full.set(true);
    y.rail.touch(t, true);
    assert_eq!(stays(&mut y, &q, t), 100);
    until_arrival(&mut y, &q, t);
    q.full.set(false);
    until_arrival(&mut y, &q, t);
    // Activity puts the inactivity timer back; nobody is asked meanwhile.
    for _ in 0..300 {
        y.rail.tick(&q);
    }
    y.rail.touch(t, true);
    y.rail.tick(&q);
    let asked = q.asked.get();
    assert_eq!(stays(&mut y, &q, t), 399);
    assert!(q.asked.get() - asked <= 2, "asked {} times", q.asked.get() - asked);
}

#[test]
fn temporary_records_and_interrupts() {
    let (mut y, p, s) = ring(6);
    let q = Outside::default();
    let t = place(&mut y, p[0]);
    let ten = [Wait::and(Cond::Time(10))];
    let refuel = Interrupt {
        name: name(100),
        when: vec![Wait::and(Cond::Circuit(1)), Wait::and(Cond::NotAtStop(name(5)))],
        targets: vec![Record::stop(name(5), &ten)],
        inside_interrupt: false,
    };
    let once = Record { temporary: true, ..Record::stop(name(3), &ten) };
    let records = vec![Record::stop(name(1), &ten), once, Record::stop(name(2), &ten)];
    y.rail.set_schedule(t, Schedule { records, interrupts: vec![refuel] }, 0).unwrap();
    let mut seen = vec![];
    for k in 0..8 {
        q.fuel_low.set(k == 3);
        seen.push(until_arrival(&mut y, &q, t));
    }
    // The condition is asked as the train leaves its third stop.
    assert_eq!(seen, [s[1], s[3], s[2], s[5], s[1], s[2], s[1], s[2]]);
    assert_eq!(y.rail.schedule(t).unwrap().0.records.len(), 2);
}

#[test]
fn full_destination_interrupt_and_wake() {
    let (mut y, p, s) = ring(6);
    let q = Outside::default();
    y.rail.set_stop_limit(s[1], 0).unwrap();
    let t = place(&mut y, p[0]);
    y.rail.set_schedule(t, timed(&[1], 10), 0).unwrap();
    y.rail.tick(&q);
    assert_eq!(y.rail.train_state(t), Some(TrainState::DestinationFull));
    let before = y.rail.counters();
    for _ in 0..500 {
        y.rail.tick(&q);
    }
    assert_eq!(y.rail.counters(), before);
    y.rail.set_stop_limit(s[1], 1).unwrap();
    assert_eq!(until_arrival(&mut y, &q, t), s[1]);

    // With an interrupt it goes elsewhere instead of waiting.
    y.rail.set_stop_limit(s[2], 0).unwrap();
    let away = Interrupt {
        name: name(101),
        when: vec![Wait::and(Cond::FullOrNoPath)],
        targets: vec![Record::stop(name(4), &[Wait::and(Cond::Time(5))])],
        inside_interrupt: false,
    };
    let records = timed(&[1, 2], 10).records;
    y.rail.set_schedule(t, Schedule { records, interrupts: vec![away] }, 1).unwrap();
    assert_eq!(until_arrival(&mut y, &q, t), s[4]);
}

/// Recorded in the original: near means in a straight line. One that has just
/// passed the stop gets the place before one that would be there sooner and has
/// waited longer.
#[test]
fn a_freed_place_goes_to_the_nearest() {
    let (mut y, p, s) = ring(8);
    let q = Outside::default();
    y.rail.set_stop_limit(s[3], 0).unwrap();
    let (early, near) = (place(&mut y, p[0]), place(&mut y, p[4]));
    for t in [early, near] {
        y.rail.set_schedule(t, timed(&[3], 10), 0).unwrap();
        for _ in 0..50 {
            y.rail.tick(&q);
        }
        assert_eq!(y.rail.train_state(t), Some(TrainState::DestinationFull));
    }
    let bound = |y: &Yard| [early, near].map(|t| y.rail.train_stop(t) == s[3]);
    y.rail.set_stop_limit(s[3], 1).unwrap();
    y.rail.tick(&q);
    assert_eq!(bound(&y), [false, true]);
    assert_eq!(y.rail.train_state(early), Some(TrainState::DestinationFull));
    y.rail.set_stop_limit(s[3], 2).unwrap();
    y.rail.tick(&q);
    assert_eq!(bound(&y), [true, true]);
}

/// Recorded in the original: a train that has set off still counts at the stop
/// until its end is off the track there. Until then nobody gets the place, and
/// saving and loading in between changes nothing.
#[test]
fn a_place_is_free_when_the_train_has_gone() {
    let (mut y, p, s) = ring(8);
    let q = Outside::default();
    y.rail.set_stop_limit(s[3], 1).unwrap();
    let (first, next) = (place(&mut y, p[2]), place(&mut y, p[0]));
    y.rail.set_schedule(first, timed(&[3, 6], 10), 0).unwrap();
    assert_eq!(until_arrival(&mut y, &q, first), s[3]);
    y.rail.set_schedule(next, timed(&[3], 10), 0).unwrap();
    let at_stop = |y: &Yard| y.rail.stop_trains(s[3]).collect::<Vec<_>>();
    let mut kept = 0;
    while !at_stop(&y).is_empty() {
        let gone = y.rail.train_stop(first) == s[6];
        if gone {
            assert_eq!(at_stop(&y), [first]);
            assert_eq!(y.rail.train_state(next), Some(TrainState::DestinationFull));
            if kept == 20 {
                y.rail = reload(&y.rail);
            }
            kept += 1;
        }
        y.rail.tick(&q);
        assert!(kept < 2000);
    }
    y.rail.tick(&q);
    assert_eq!(at_stop(&y), [next]);
    // Its length and what is left of the track at the stop, from rest.
    let went = y.rail.train_length(first) / TILE;
    assert!(kept > 20 && went > 5, "{kept} ticks for {went} tiles");
    assert_eq!(until_arrival(&mut y, &q, first), s[6]);
}

#[test]
fn manual_mode_and_closing_stops() {
    let (mut y, p, s) = ring(8);
    let q = Outside::default();
    let twin = y.stop(p[6], 0, 3, NO_LIMIT);
    let t = place(&mut y, p[0]);
    y.rail.set_schedule(t, timed(&[3], 10), 0).unwrap();
    for _ in 0..120 {
        y.rail.tick(&q);
    }
    assert!(y.rail.train_speed(t) > 0);
    y.rail.set_manual(t, true).unwrap();
    assert_eq!(y.rail.train_state(t), Some(TrainState::ManualStop));
    assert_eq!(y.rail.stop_trains(s[3]).count(), 0);
    for _ in 0..400 {
        y.rail.tick(&q);
    }
    assert_eq!((y.rail.train_state(t), y.rail.train_speed(t)), (Some(TrainState::Manual), 0));
    let claimed = p.iter().filter(|&&p| y.rail.block_claimant(y.rail.block_of(p)).is_some()).count();
    assert_eq!(claimed, 0);
    y.rail.set_manual(t, false).unwrap();
    for _ in 0..100 {
        y.rail.tick(&q);
    }
    assert_eq!(y.rail.train_stop(t), s[3]);
    // The destination closes on the way: the other stop of that name.
    y.rail.set_stop_enabled(s[3], false).unwrap();
    assert_eq!(until_arrival(&mut y, &q, t), twin);
}

#[test]
fn engines_at_both_ends_turn_back_and_report_positions() {
    let mut y = Yard::new();
    let j: Vec<_> = (0..4).map(|i| y.joint(i * 100, 0)).collect();
    let p = y.line(&j);
    let east = y.stop(p[2], 0, 1, 1);
    let west = y.stop(p[0], 1, 2, 1);
    let cars = consist(2, true);
    let t = y.rail.add_train(&cars, TrackPos { piece: p[1], dir: 0, offset: 50 * TILE }, &[]).unwrap();
    y.rail.set_schedule(t, timed(&[1, 2], 10), 0).unwrap();
    let q = Outside::default();
    let mut spots = vec![];
    assert_eq!(until_arrival(&mut y, &q, t), east);
    assert!(!y.rail.is_reversed(t));
    y.rail.carriage_spots(t, &mut spots);
    assert_eq!(spots.len(), 4);
    // One tile of overhang, four between joints, two to the next carriage.
    let front = |k: u32| TrackPos { piece: p[2], dir: 0, offset: (99 - 6 * k) * TILE };
    for (k, s) in spots.iter().enumerate() {
        assert_eq!(s.front, front(k as u32));
        assert_eq!(s.back.offset, s.front.offset - 4 * TILE);
    }
    assert_eq!(until_arrival(&mut y, &q, t), west);
    assert!(y.rail.is_reversed(t));
    // Carriage 0 is now last, still facing east.
    y.rail.carriage_spots(t, &mut spots);
    assert_eq!(spots[3].back, TrackPos { piece: p[0], dir: 0, offset: TILE });
    assert_eq!(spots[0].front, TrackPos { piece: p[0], dir: 0, offset: (1 + 6 * 3 + 4) * TILE });
}

#[test]
fn out_of_fuel_and_back() {
    let (mut y, p, s) = ring(6);
    let q = Outside::default();
    let t = place(&mut y, p[0]);
    y.rail.set_schedule(t, timed(&[3], 10), 0).unwrap();
    for _ in 0..60 {
        y.rail.tick(&q);
    }
    y.rail.set_fuel(t, 0, Fuel::NONE).unwrap();
    for _ in 0..30_000 {
        y.rail.tick(&q);
    }
    if y.rail.train_state(t) == Some(TrainState::NoFuel) {
        let c = y.rail.counters().moved;
        y.rail.tick(&q);
        assert_eq!(y.rail.counters().moved, c);
        y.rail.set_fuel(t, 0, Fuel::PLAIN).unwrap();
        assert_eq!(until_arrival(&mut y, &q, t), s[3]);
    } else {
        // It rolled all the way in.
        assert_eq!(y.rail.train_stop(t), s[3]);
    }
}

/// Trains waiting for signals, stops, conditions and time are not visited.
#[test]
fn sleeping_trains_cost_nothing() {
    let mut y = Yard::new();
    let mut trains = vec![];
    for i in 0..1000 {
        let j: Vec<_> = (0..4).map(|k| y.joint(k * 40, i * 4)).collect();
        let p = y.line(&j);
        y.rail.add_signal(p[1], 1, SignalKind::Normal).unwrap();
        y.stop(p[2], 0, i as u32, NO_LIMIT);
        for (piece, wait) in [(p[2], Cond::Full), (p[1], Cond::Time(1))] {
            let t = place_at(&mut y, piece);
            let r = Record::stop(name(i as u32), &[Wait::and(wait)]);
            y.rail.set_schedule(t, Schedule { records: vec![r], interrupts: vec![] }, 0).unwrap();
            trains.push(t);
        }
    }
    let q = Outside::default();
    for _ in 0..800 {
        y.rail.tick(&q);
    }
    let count = |s| trains.iter().filter(|&&t| y.rail.train_state(t) == Some(s)).count();
    assert_eq!((count(TrainState::WaitStop), count(TrainState::WaitSignal)), (1000, 1000));
    let (before, asked) = (y.rail.counters(), q.asked.get());
    // Longer than nothing, shorter than the interval for a better way.
    let mut quiet = 0;
    for _ in 0..200 {
        let b = y.rail.counters();
        y.rail.tick(&q);
        quiet += (b == y.rail.counters()) as u32;
    }
    let after = y.rail.counters();
    assert_eq!(after.moved, before.moved);
    assert_eq!((after.claims, after.signal_updates, q.asked.get()), (before.claims, before.signal_updates, asked));
    println!("{quiet} of 200 ticks did nothing at all; repaths {}", after.searches - before.searches);
    assert!(quiet >= 100);
}

fn place_at(y: &mut Yard, piece: PieceId) -> TrainId {
    y.rail.add_train(&consist(1, false), TrackPos { piece, dir: 0, offset: 25 * TILE }, &[]).unwrap()
}

// ---- edits ----

/// Blocks and sections as sets of pieces, and signal states: what must not
/// depend on how the network came to be.
fn shape(r: &Rail, pieces: &[PieceId]) -> (BTreeSet<BTreeSet<PieceId>>, BTreeSet<BTreeSet<PieceId>>) {
    let group = |f: &dyn Fn(PieceId) -> u32| {
        let mut m = std::collections::BTreeMap::<u32, BTreeSet<PieceId>>::new();
        pieces.iter().for_each(|&p| {
            m.entry(f(p)).or_default().insert(p);
        });
        m.into_values().collect()
    };
    (group(&|p| r.section_of(p).0), group(&|p| r.block_of(p).0))
}

struct Script {
    rng: Rng,
    ends: Vec<Option<[(usize, u8); 2]>>,
    lens: Vec<u32>,
    signals: Vec<(SignalId, PieceId, u8, SignalKind)>,
}

impl Script {
    /// One random edit under running trains.
    fn edit(&mut self, y: &mut Yard) {
        let rng = &mut self.rng;
        let live: Vec<_> = (0..self.ends.len()).filter(|&i| self.ends[i].is_some()).collect();
        match rng.below(6) {
            0 | 1 => {
                let n = y.at.len() as u32;
                let (a, b) = ((rng.below(n) as usize, 1), (rng.below(n) as usize, 0));
                self.lens.push(y.chord(a.0, b.0) + 5);
                y.piece(a, b, 5);
                self.ends.push(Some([a, b]));
            }
            2 if live.len() > 10 => {
                let i = pick(rng, &live);
                if y.rail.remove_piece(PieceId(i as u32)).is_ok() {
                    self.ends[i] = None;
                }
            }
            3 | 4 => {
                let (i, end) = (pick(rng, &live), rng.below(6).min(1) as u8);
                let kind = pick(rng, &[SignalKind::Normal, SignalKind::Chain]);
                if let Ok(s) = y.rail.add_signal(PieceId(i as u32), end, kind) {
                    self.signals.push((s, PieceId(i as u32), end, kind));
                }
            }
            _ if !self.signals.is_empty() => {
                let k = rng.below(self.signals.len() as u32) as usize;
                y.rail.remove_signal(self.signals.swap_remove(k).0).unwrap();
            }
            _ => {}
        }
    }
}

fn busy(seed: u64) -> (Yard, Script, Vec<TrainId>) {
    let mut rng = Rng::new(seed);
    let mut y = Yard::new();
    let n = 16;
    for i in 0..n {
        y.joint((i % 4) * 50 + rng.below(9) as i32, (i / 4) * 50 + rng.below(9) as i32);
    }
    let mut s = Script { rng, ends: vec![], lens: vec![], signals: vec![] };
    for i in 0..n as usize {
        for to in [(i + 1) % 16, (i * 5 + 3) % 16] {
            s.lens.push(y.chord(i, to) + 5);
            y.piece((i, 1), (to, 0), 5);
            s.ends.push(Some([(i, 1), (to, 0)]));
        }
        let (p, kind) = (PieceId(i as u32 * 2), if i % 3 == 0 { SignalKind::Chain } else { SignalKind::Normal });
        if let Ok(id) = y.rail.add_signal(p, 1, kind) {
            s.signals.push((id, p, 1, kind));
        }
    }
    for k in 0..8 {
        y.stop(PieceId(k * 4), 0, k % 4, if k < 4 { 2 } else { NO_LIMIT });
    }
    let mut ids = vec![];
    for k in 0..5u32 {
        let p = PieceId(k * 6 + 1);
        let head = TrackPos { piece: p, dir: 0, offset: y.rail.piece_length(p) / 2 };
        let t = y.rail.add_train(&consist(k as usize % 3, k == 2), head, &[]).unwrap();
        y.rail.set_schedule(t, timed(&[k % 4, (k + 1) % 4, (k + 2) % 4], 30), 0).unwrap();
        ids.push(t);
    }
    (y, s, ids)
}

#[test]
fn edits_match_a_fresh_build() {
    let mut moved = 0;
    for seed in 0..40 {
        let (mut y, mut s, ids) = busy(seed);
        for step in 0..200 {
            for _ in 0..1 + step % 3 {
                s.edit(&mut y);
            }
            for _ in 0..7 {
                y.rail.tick(&NoQuery);
                moved += ids.iter().filter(|&&t| y.rail.train_speed(t) != 0).count();
            }
            // The same track laid at once.
            let mut fresh = Yard::new();
            fresh.at = y.at.clone();
            let mut map = vec![];
            for (i, e) in s.ends.iter().enumerate() {
                if let Some([a, b]) = *e {
                    let id = fresh.piece(a, b, s.lens[i] - fresh.chord(a.0, b.0));
                    map.push((PieceId(i as u32), id));
                }
            }
            for &(_, p, end, kind) in &s.signals {
                // Signals stay when their piece goes, like their joint.
                if let Some(&(_, id)) = map.iter().find(|m| m.0 == p) {
                    fresh.rail.add_signal(id, end, kind).unwrap();
                }
            }
            let gone = s.signals.iter().any(|x| map.iter().all(|m| m.0 != x.1));
            fresh.rail.commit();
            if !gone {
                let olds: Vec<_> = map.iter().map(|m| m.0).collect();
                let back = |set: BTreeSet<BTreeSet<PieceId>>| -> BTreeSet<BTreeSet<PieceId>> {
                    set.iter().map(|g| g.iter().map(|p| map.iter().find(|m| m.1 == *p).unwrap().0).collect()).collect()
                };
                let news: Vec<_> = map.iter().map(|m| m.1).collect();
                let (sections, blocks) = shape(&fresh.rail, &news);
                assert_eq!(shape(&y.rail, &olds), (back(sections), back(blocks)), "seed {seed} step {step}");
            }
            // Occupancy, claims and signals are what a rebuild derives.
            let copy = reload(&y.rail);
            for (i, e) in s.ends.iter().enumerate().filter(|e| e.1.is_some()) {
                let p = PieceId(i as u32);
                assert!(e.is_some());
                let b = y.rail.block_of(p);
                assert_eq!(copy.is_block_occupied(b), y.rail.is_block_occupied(b));
                assert_eq!(copy.block_claimant(b), y.rail.block_claimant(b));
            }
            for x in &s.signals {
                assert_eq!(copy.signal_state(x.0), y.rail.signal_state(x.0), "seed {seed} step {step} {:?}", x.0);
            }
        }
    }
    assert!(moved > 20_000, "{moved}");
}

#[test]
fn replay_and_round_trip() {
    for seed in 0..12 {
        let play = |save_at: Option<u32>| {
            let (mut y, mut s, _) = busy(seed);
            let mut log = vec![];
            for tick in 0..3000 {
                if tick % 50 == 0 {
                    s.edit(&mut y);
                }
                y.rail.tick(&NoQuery);
                if save_at.is_some_and(|n| tick % n == 0) {
                    let h = hash(&y.rail);
                    y.rail = reload(&y.rail);
                    assert_eq!(hash(&y.rail), h, "seed {seed} tick {tick}");
                }
                log.push(hash(&y.rail));
            }
            log
        };
        let first = play(None);
        assert_eq!(first, play(None));
        for every in [1, 37, 500] {
            let again = play(Some(every));
            let differs = first.iter().zip(&again).position(|(a, b)| a != b);
            assert_eq!(differs, None, "seed {seed}, saved every {every}");
        }
    }
}

#[test]
fn damaged_snapshots_are_refused() {
    let (mut y, _, _) = busy(3);
    for _ in 0..200 {
        y.rail.tick(&NoQuery);
    }
    let mut w = Writer::default();
    y.rail.save(&mut w);
    for cut in (0..w.buf.len()).step_by(61) {
        assert!(Rail::load(&mut Reader::new(&w.buf[..cut])).is_err());
    }
    // Any flipped byte is refused or gives a network that can be used.
    let mut rng = Rng::new(9);
    for _ in 0..3000 {
        let mut b = w.buf.clone();
        let i = rng.below(b.len() as u32) as usize;
        b[i] ^= 1 << rng.below(8);
        if let Ok(r) = Rail::load(&mut Reader::new(&b)) {
            hash(&r);
        }
    }
}

#[test]
fn restored_trains_carry_on() {
    let (mut y, p, s) = ring(6);
    let mut y2 = ring(6).0;
    let q = Outside::default();
    let t = place(&mut y, p[0]);
    let wait = [Wait::and(Cond::Time(500))];
    let sched = Schedule { records: vec![Record::stop(name(2), &wait), Record::stop(name(4), &wait)], interrupts: vec![] };
    y.rail.set_schedule(t, sched.clone(), 0).unwrap();
    for _ in 0..80 {
        y.rail.tick(&q);
    }
    let (v, head) = (y.rail.train_speed(t), y.rail.train_head(t).unwrap());
    assert!(v > 0);
    // Moving: the same speed from the same place.
    let u = y2.rail.add_train(&consist(1, false), head, &[p[5]]).unwrap();
    y2.rail.set_schedule(u, sched.clone(), 0).unwrap();
    y2.rail.set_launch_speed(u, v as u32).unwrap();
    y2.rail.tick(&q);
    assert!(y2.rail.train_speed(u) >= v);
    // Standing: only the rest of the wait is left.
    assert_eq!(until_arrival(&mut y, &q, t), s[2]);
    let mut y3 = ring(6).0;
    y3.rail.start_at(1 << 20);
    let u = y3.rail.add_train(&consist(1, false), y.rail.train_head(t).unwrap(), &[]).unwrap();
    y3.rail.set_schedule(u, sched, 0).unwrap();
    y3.rail.dock(u, s[2], 420, 7).unwrap();
    assert_eq!(stays(&mut y3, &q, u), 80);
    assert_eq!(until_arrival(&mut y3, &q, u), s[4]);
}

#[test]
fn a_renamed_stop_and_a_booked_one() {
    let (mut y, p, s) = ring(6);
    let q = Outside::default();
    let (t, u) = (place(&mut y, p[0]), place(&mut y, p[3]));
    y.rail.set_stop_limit(s[2], 1).unwrap();
    let to = |n| Schedule { records: vec![Record::stop(name(n), &[Wait::and(Cond::Full)])], interrupts: vec![] };
    y.rail.set_schedule(t, to(2), 0).unwrap();
    y.rail.set_schedule(u, to(2), 0).unwrap();
    y.rail.book(u, s[2]).unwrap();
    y.rail.tick(&q);
    assert_eq!((y.rail.train_state(t), y.rail.train_stop(u)), (Some(TrainState::DestinationFull), s[2]));
    y.rail.rename_stop(s[5], name(2)).unwrap();
    assert_eq!(until_arrival(&mut y, &q, t), s[5]);
    assert_eq!(hash(&reload(&y.rail)), hash(&y.rail));
}

#[test]
fn clear_track_and_refuel_marks() {
    let (mut y, p, _) = ring(6);
    let q = Outside::default();
    let t = place(&mut y, p[0]);
    let at = |o: u32, dir| TrackPos { piece: p[0], dir, offset: o * TILE };
    let len = y.rail.train_length(t) / TILE;
    assert_eq!(y.rail.is_vacant(at(30 + 6, 0), 5 * TILE), Ok(true));
    assert_eq!(y.rail.is_vacant(at(30 + 4, 0), 5 * TILE), Ok(false));
    assert_eq!(y.rail.is_vacant(at(60 - (30 - len), 1), 5 * TILE), Ok(false));
    assert_eq!(y.rail.is_vacant(at(60 - (30 - len) + 5, 1), 5 * TILE), Ok(true));
    y.rail.set_refuel(t, [25 << 16, 1]).unwrap();
    let sched = Schedule { records: vec![Record::stop(name(3), &[])], interrupts: vec![] };
    y.rail.set_schedule(t, sched, 0).unwrap();
    let mut told = 0;
    for _ in 0..200 {
        y.rail.clear_events();
        y.rail.tick(&q);
        if y.rail.events().contains(&Event::Refuel { train: t }) {
            told += 1;
            assert_eq!(y.rail.traction(t), [25 << 16, 0]);
        }
    }
    assert_eq!(told, 1);
}

/// Full power up to the top speed, then only what holds it, and none in braking.
#[test]
fn engines_burn_what_they_give() {
    let (mut y, p, _) = ring(6);
    let q = Outside::default();
    let t = place(&mut y, p[0]);
    // Slow enough to reach its top speed in the ring.
    y.rail.set_fuel(t, 0, Fuel { top_speed_q16: 1 << 14, ..Fuel::PLAIN }).unwrap();
    let sched = Schedule { records: vec![Record::stop(name(3), &[])], interrupts: vec![] };
    y.rail.set_schedule(t, sched, 0).unwrap();
    let (mut last, mut seen) = ([0; 2], [0; 3]);
    for _ in 0..3000 {
        let before = y.rail.train_speed(t);
        y.rail.tick(&q);
        let (now, speed) = (y.rail.traction(t), y.rail.train_speed(t));
        let gave = now[0] - last[0];
        last = now;
        match y.rail.train_state(t) {
            Some(TrainState::ArriveStop | TrainState::ArriveSignal) => {
                assert_eq!(gave, 0);
                seen[0] += 1;
            }
            _ if speed == 0 => assert_eq!(gave, 0),
            _ if speed == before => {
                assert!(gave > 0 && gave < 65536, "{gave}");
                seen[1] += 1;
            }
            _ => {
                assert!(gave > 0 && gave <= 65536, "{gave}");
                seen[2] += 1;
            }
        }
    }
    assert!(seen.iter().all(|&n| n > 10), "{seen:?}");
}
