//! Searches against a plain Dijkstra over single pieces.

mod common;

use common::*;
use std::collections::{BTreeMap, BTreeSet};
use tp_base::Rng;
use tp_rail::*;

struct Net {
    yard: Yard,
    ends: Vec<[(usize, u8); 2]>,
    signals: BTreeMap<(usize, u8), bool>,
    stops: Vec<TrackPos>,
}

fn network(rng: &mut Rng) -> Net {
    let mut y = Yard::new();
    let n = 10 + rng.below(40) as usize;
    for _ in 0..n {
        y.joint(rng.below(200) as i32, rng.below(200) as i32);
    }
    let mut ends = vec![];
    for i in 0..n {
        for _ in 0..1 + rng.below(4) {
            let a = (i, rng.below(4).min(1) as u8);
            let b = (rng.below(n as u32) as usize, (rng.below(4) == 0) as u8);
            let extra = if rng.below(2) == 0 { 0 } else { rng.below(5000) };
            y.piece(a, b, extra);
            ends.push([a, b]);
        }
    }
    let mut signals = BTreeMap::new();
    for _ in 0..n / 3 {
        let (p, e) = (rng.below(ends.len() as u32) as usize, rng.below(2) as u8);
        if let Ok(s) = y.rail.add_signal(PieceId(p as u32), e, SignalKind::Normal) {
            let closed = rng.below(3) == 0;
            y.rail.set_signal_closed(s, closed).unwrap();
            signals.insert(ends[p][e as usize], closed);
        }
    }
    let mut stops = vec![];
    for _ in 0..n / 4 {
        let at = random_pos(rng, &y.rail, ends.len());
        let spec = StopSpec { at, name: name(0), limit: NO_LIMIT, priority: 1, enabled: true };
        y.rail.add_stop(spec).unwrap();
        stops.push(at);
    }
    Net { yard: y, ends, signals, stops }
}

fn random_pos(rng: &mut Rng, rail: &Rail, pieces: usize) -> TrackPos {
    let piece = PieceId(rng.below(pieces as u32));
    TrackPos { piece, dir: rng.below(2) as u8, offset: 1 + rng.below(rail.piece_length(piece)) }
}

impl Net {
    fn passed(&self, piece: usize, dir: u8, from: u32, to: u32) -> u64 {
        let on = |s: &&TrackPos| s.piece.idx() == piece && s.dir == dir && s.offset > from && s.offset < to;
        self.stops.iter().filter(on).count() as u64 * tiles(self.yard.rail.tuning().pass_stop)
    }

    /// Steps after leaving a piece, and what passing its end costs.
    fn onward(&self, piece: usize, dir: u8) -> (u64, Vec<(usize, u8)>) {
        let (j, side) = self.ends[piece][dir as usize ^ 1];
        let mine = self.signals.get(&(j, side));
        if mine.is_none() && self.signals.contains_key(&(j, side ^ 1)) {
            return (0, vec![]);
        }
        let toll = if mine == Some(&true) { tiles(self.yard.rail.tuning().circuit_signal) } else { 0 };
        let mut out = vec![];
        for (q, e) in self.ends.iter().enumerate() {
            out.extend((0..2).filter(|&k| e[k] == (j, side ^ 1)).map(|k| (q, k as u8)));
        }
        (toll, out)
    }

    fn dijkstra(&self, from: TrackPos, goals: &[TrackPos]) -> Option<u64> {
        let rail = &self.yard.rail;
        let mut best: Option<u64> = None;
        let mut offer = |c: u64| best = Some(best.map_or(c, |b| b.min(c)));
        for g in goals.iter().filter(|g| g.piece == from.piece && g.dir == from.dir && g.offset >= from.offset) {
            offer((g.offset - from.offset) as u64 + self.passed(g.piece.idx(), g.dir, from.offset, g.offset));
        }
        let mut open = BTreeSet::new();
        let leave = |piece: usize, dir: u8, cost: u64, open: &mut BTreeSet<(u64, usize, u8)>| {
            let (toll, next) = self.onward(piece, dir);
            open.extend(next.into_iter().map(|(q, d)| (cost + toll, q, d)));
        };
        let p = from.piece.idx();
        let rest = (rail.piece_length(from.piece) - from.offset) as u64 + self.passed(p, from.dir, from.offset, u32::MAX);
        leave(p, from.dir, rest, &mut open);
        let mut done = BTreeSet::new();
        while let Some((cost, q, d)) = open.pop_first() {
            if !done.insert((q, d)) {
                continue;
            }
            for g in goals.iter().filter(|g| g.piece.idx() == q && g.dir == d) {
                offer(cost + g.offset as u64 + self.passed(q, d, 0, g.offset));
            }
            let through = rail.piece_length(PieceId(q as u32)) as u64 + self.passed(q, d, 0, u32::MAX);
            leave(q, d, cost + through, &mut open);
        }
        best
    }
}

fn tiles(n: u32) -> u64 {
    n as u64 * TILE as u64
}

#[test]
fn cost_equals_dijkstra() {
    let mut rng = Rng::new(77);
    let (mut found, mut missing) = (0, 0);
    for _ in 0..150 {
        let mut net = network(&mut rng);
        for _ in 0..40 {
            let from = random_pos(&mut rng, &net.yard.rail, net.ends.len());
            // More goals than boxes now and then.
            let most = if rng.below(3) == 0 { 30 } else { 4 };
            let count = 1 + rng.below(most);
            let goals: Vec<_> = (0..count).map(|_| random_pos(&mut rng, &net.yard.rail, net.ends.len())).collect();
            let mut path = vec![];
            let got = net.yard.rail.find_way(from, &goals, &mut path);
            assert_eq!(got.map(|f| f.cost), net.dijkstra(from, &goals));
            match got {
                Some(f) => {
                    assert!(goals.contains(&f.at));
                    found += 1;
                }
                None => missing += 1,
            }
        }
    }
    println!("{found} routes equal, {missing} unreachable");
    assert!(found > 2000 && missing > 200);
}

/// A fork into two tracks that meet again, the upper one shorter.
fn fork() -> (Yard, [PieceId; 4], [PieceId; 2]) {
    let mut y = Yard::new();
    let a = y.joint(0, 0);
    let b = y.joint(100, 0);
    let (u, l) = (y.joint(150, -10), y.joint(150, 40));
    let c = y.joint(200, 0);
    let d = y.joint(300, 0);
    let first = y.track(a, b);
    let up = y.line(&[b, u, c]);
    let low = y.line(&[b, l, c]);
    let last = y.track(c, d);
    (y, [first, up[0], low[0], last], [up[1], low[1]])
}

#[test]
fn penalties_change_the_way() {
    let (mut y, [first, up, low, last], [up2, _]) = fork();
    let from = TrackPos { piece: first, dir: 0, offset: 40 * TILE };
    let goal = TrackPos { piece: last, dir: 0, offset: 90 * TILE };
    let mut path = vec![];
    let mut takes = |y: &mut Yard, p: PieceId| {
        y.rail.find_way(from, &[goal], &mut path).unwrap();
        path.contains(&p)
    };
    assert!(takes(&mut y, up));
    // A stop on the short way costs more than the detour.
    let s = y.stop(up, 0, 9, NO_LIMIT);
    assert!(takes(&mut y, low));
    y.rail.remove_stop(s).unwrap();
    assert!(takes(&mut y, up));
    // So does a signal held shut.
    let sig = y.rail.add_signal(up, 1, SignalKind::Normal).unwrap();
    assert!(takes(&mut y, up));
    y.rail.set_signal_closed(sig, true).unwrap();
    assert!(takes(&mut y, low));
    y.rail.set_signal_closed(sig, false).unwrap();
    // And a parked train.
    let t = y.rail.add_train(&consist(0, false), TrackPos { piece: up2, dir: 0, offset: 40 * TILE }, &[]).unwrap();
    assert!(takes(&mut y, low));
    y.rail.remove_train(t).unwrap();
    assert!(takes(&mut y, up));
}

#[test]
fn unreachable_and_one_way() {
    let (mut y, [first, up, low, last], _) = fork();
    let from = TrackPos { piece: first, dir: 0, offset: TILE };
    let back = TrackPos { piece: first, dir: 1, offset: TILE };
    let goal = TrackPos { piece: last, dir: 0, offset: TILE };
    let mut path = vec![];
    assert_eq!(y.rail.find_way(from, &[back], &mut path), None);
    // Signals that only face the other way close a track.
    y.rail.add_signal(low, 0, SignalKind::Normal).unwrap();
    // That joint is shared by both branches.
    assert_eq!(y.rail.find_way(from, &[goal], &mut path), None);
    assert!(y.rail.find_way(TrackPos { piece: up, dir: 0, offset: TILE }, &[goal], &mut path).is_some());
}

/// Trains choose among stops of one name by priority, then distance, and
/// leave full and closed ones alone.
#[test]
fn choice_of_stop() {
    let (mut y, [first, up, low, _], _) = fork();
    let near = y.stop(up, 0, 1, 1);
    let far = y.stop(low, 0, 1, 1);
    let mut go = |near_prio: u8, near_open: bool| {
        y.rail.set_stop_priority(near, near_prio).unwrap();
        y.rail.set_stop_enabled(near, near_open).unwrap();
        let t = y.rail.add_train(&consist(0, false), TrackPos { piece: first, dir: 0, offset: 40 * TILE }, &[]).unwrap();
        y.rail.set_schedule(t, timed(&[1], 10), 0).unwrap();
        y.rail.tick(&NoQuery);
        let to = y.rail.train_stop(t);
        // A second one finds the first choice full.
        let u = y.rail.add_train(&consist(0, false), TrackPos { piece: first, dir: 0, offset: 20 * TILE }, &[]).unwrap();
        y.rail.set_schedule(u, timed(&[1], 10), 0).unwrap();
        y.rail.tick(&NoQuery);
        let second = (y.rail.train_stop(u), y.rail.train_state(u).unwrap());
        y.rail.remove_train(u).unwrap();
        y.rail.remove_train(t).unwrap();
        (to, second.0, second.1)
    };
    assert_eq!(go(50, true), (near, far, TrainState::OnPath));
    assert_eq!(go(49, true), (far, near, TrainState::OnPath));
    assert_eq!(go(99, false), (far, StopId::NONE, TrainState::DestinationFull));
}
