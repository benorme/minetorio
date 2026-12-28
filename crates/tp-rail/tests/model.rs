//! A second implementation that knows only pieces: no sections, no caches, no
//! events. Everything is recomputed by scanning, every tick, and compared.

mod common;

use common::*;
use std::collections::BTreeSet;
use tp_base::Rng;
use tp_rail::*;

type Step = (usize, u8);

#[derive(Clone)]
struct P {
    len: i64,
    ends: [(usize, u8); 2],
    cross: Vec<usize>,
}

#[derive(Clone)]
struct S {
    joint: usize,
    side: u8,
    chain: bool,
    closed: bool,
}

struct T {
    len: i64,
    path: Vec<Step>,
    /// Head distance from the start of `path`, in speed units.
    head: i64,
    v: i64,
    /// Last path index claimed.
    auth: usize,
    goal: Option<(StopId, TrackPos)>,
    standing: bool,
    waiting: bool,
    /// Got its way in this tick and sets off in the next.
    leaving: bool,
    /// How far the end was that it braked for, after its last move.
    braked_for: Option<i64>,
    ticket: u64,
    perf: [Rates; 2],
    flipped: bool,
}

#[derive(Copy, Clone)]
struct Rates {
    accel: i64,
    friction: i64,
    drag: i64,
    vmax: i64,
    brake: i64,
}

struct Model {
    pieces: Vec<P>,
    signals: Vec<S>,
    trains: Vec<T>,
    block: Vec<usize>,
    ticket: u64,
    touching: BTreeSet<(usize, usize)>,
}

fn rates(cars: &[Carriage], flipped: bool) -> Rates {
    let w: i64 = cars.iter().map(|c| c.weight as i64).sum();
    let mut accel = 0;
    let mut n = 0;
    let mut boost = 0;
    for l in cars.iter().filter_map(|c| c.loco).filter(|l| l.faces_front != flipped) {
        accel += l.traction_q16 as i64 * l.fuel.accel_q16 as i64 / 65536;
        boost += l.fuel.top_speed_q16 as i64;
        n += 1;
    }
    let rated: Vec<i64> = cars.iter().map(|c| c.max_speed as i64).filter(|&v| v > 0).collect();
    let top = rated.iter().sum::<i64>() / rated.len() as i64;
    let lead = if flipped { cars.last().unwrap() } else { &cars[0] };
    Rates {
        accel: if n > 0 { accel * 256 / w } else { 0 },
        friction: cars.iter().map(|c| c.friction_q16 as i64).sum::<i64>() * 256 / w,
        brake: cars.iter().map(|c| c.braking_q16 as i64).sum::<i64>() * 256 / w
            + cars.iter().map(|c| c.friction_q16 as i64).sum::<i64>() * 256 / w,
        vmax: if n > 0 { top * (boost) / n / 65536 } else { top },
        drag: lead.air_q16 as i64 * 1000 * 65536 / w,
    }
}

/// Distance to stop in at an even loss of speed, and a 32nd of a tile.
fn stopping(v: i64, b: i64) -> i64 {
    v * v / (2 * b) + (1 << 24) / 32
}

impl Model {
    fn ends_at(&self, joint: usize, side: u8) -> Vec<(usize, u8)> {
        let mut v = Vec::new();
        for (i, p) in self.pieces.iter().enumerate() {
            for e in 0..2 {
                if p.ends[e] == (joint, side) {
                    v.push((i, e as u8));
                }
            }
        }
        v
    }

    fn signal(&self, joint: usize, side: u8) -> Option<usize> {
        self.signals.iter().position(|s| s.joint == joint && s.side == side)
    }

    fn exit(&self, (p, d): Step) -> (usize, u8) {
        self.pieces[p].ends[d as usize ^ 1]
    }

    /// The signal a train passes when leaving a step.
    fn passes(&self, s: Step) -> Option<usize> {
        let (j, side) = self.exit(s);
        self.signal(j, side)
    }

    fn color_blocks(&mut self) {
        let n = self.pieces.len();
        self.block = vec![usize::MAX; n];
        for seed in 0..n {
            if self.block[seed] != usize::MAX {
                continue;
            }
            let mut stack = vec![seed];
            while let Some(p) = stack.pop() {
                if self.block[p] != usize::MAX {
                    continue;
                }
                self.block[p] = seed;
                stack.extend(&self.pieces[p].cross);
                for (j, side) in self.pieces[p].ends {
                    let open = self.signal(j, 0).is_none() && self.signal(j, 1).is_none();
                    stack.extend(self.ends_at(j, side).iter().map(|e| e.0));
                    if open {
                        stack.extend(self.ends_at(j, side ^ 1).iter().map(|e| e.0));
                    }
                }
            }
        }
    }

    /// Parts of pieces under a train, as (path index, from, to) along travel.
    fn body(&self, t: &T) -> Vec<(usize, i64, i64)> {
        let (head, mut at, mut out) = (t.head >> 16, 0, Vec::new());
        for (i, &(p, _)) in t.path.iter().enumerate() {
            let len = self.pieces[p].len;
            let (a, b) = ((head - t.len - at).max(0), (head - at).min(len));
            if a < b {
                out.push((i, a, b));
            }
            at += len;
        }
        out
    }

    fn occupants(&self, block: usize) -> BTreeSet<usize> {
        let inside = |t: &T| self.body(t).iter().any(|x| self.block[t.path[x.0].0] == block);
        (0..self.trains.len()).filter(|&t| inside(&self.trains[t])).collect()
    }

    fn head_index(&self, t: &T) -> usize {
        self.body(t).last().unwrap().0
    }

    /// Blocks claimed and not yet entered.
    fn claims(&self, t: usize) -> Vec<usize> {
        let t = &self.trains[t];
        let h = self.head_index(t);
        (h..t.auth).filter(|&i| self.passes(t.path[i]).is_some()).map(|i| self.block[t.path[i + 1].0]).collect()
    }

    fn claimant(&self, block: usize) -> Option<usize> {
        (0..self.trains.len()).find(|&t| self.claims(t).contains(&block))
    }

    fn block_end(&self, t: usize, from: usize) -> usize {
        let t = &self.trains[t];
        let mut i = from;
        while i + 1 < t.path.len() && self.passes(t.path[i]).is_none() {
            i += 1;
        }
        i
    }

    fn start_of(&self, t: usize, i: usize) -> i64 {
        self.trains[t].path[..i].iter().map(|s| self.pieces[s.0].len).sum()
    }

    fn limit(&self, t: usize) -> i64 {
        let tr = &self.trains[t];
        let end = self.start_of(t, tr.auth + 1);
        if tr.auth + 1 == tr.path.len() {
            if let Some((_, at)) = tr.goal {
                return end - self.pieces[at.piece.idx()].len + at.offset as i64;
            }
        }
        end
    }

    fn try_claim(&mut self, t: usize) -> bool {
        let mut i = self.trains[t].auth;
        loop {
            let tr = &self.trains[t];
            let s = self.passes(tr.path[i]).expect("authority ends at a signal");
            let b = self.block[tr.path[i + 1].0];
            if self.signals[s].closed {
                return false;
            }
            if self.occupants(b).iter().any(|&u| u != t) || self.claimant(b).is_some_and(|u| u != t) {
                return false;
            }
            // Its own earlier passage must be over by the time the head comes.
            let here = self.start_of(t, i + 1);
            for k in 0..=i {
                if self.block[tr.path[k].0] == b && self.start_of(t, k + 1) + tr.len > here {
                    return false;
                }
            }
            i = self.block_end(t, i + 1);
            if i + 1 == self.trains[t].path.len() || !self.signals[s].chain {
                break;
            }
        }
        self.trains[t].auth = i;
        true
    }

    fn wake(&mut self) {
        let mut list: Vec<usize> = (0..self.trains.len()).filter(|&t| self.trains[t].waiting).collect();
        list.sort_by_key(|&t| self.trains[t].ticket);
        for t in list {
            if self.try_claim(t) {
                self.trains[t].waiting = false;
                self.trains[t].ticket = 0;
            }
        }
    }

    fn step(&mut self, t: usize) {
        let tr = &self.trains[t];
        if tr.standing || (tr.v == 0 && (tr.waiting || tr.goal.is_none())) {
            return;
        }
        if std::mem::take(&mut self.trains[t].leaving) {
            return;
        }
        let tr = &self.trains[t];
        let r = tr.perf[tr.flipped as usize];
        let v0 = tr.v;
        let mut v = (v0 - r.friction).max(0);
        v = (v - ((v * r.drag) >> 32) + r.accel).min(r.vmax);
        let need = stopping(v0, r.brake);
        let braked_for = self.trains[t].braked_for.take();
        let mut room;
        loop {
            room = (self.limit(t) << 16) - self.trains[t].head;
            let tr = &self.trains[t];
            if room >= need + v0 || tr.waiting || tr.auth + 1 == tr.path.len() {
                break;
            }
            if !self.try_claim(t) {
                self.trains[t].waiting = true;
                if self.trains[t].ticket == 0 {
                    self.ticket += 1;
                    self.trains[t].ticket = self.ticket;
                }
            }
        }
        // A signal is looked at a tick earlier than a station.
        let last = self.trains[t].auth + 1 == self.trains[t].path.len();
        let need = if last { need } else { need + v0 };
        let same_end = braked_for == Some(room) && room < 2 * need;
        let braking = room < need || same_end;
        if braking {
            // Even loss of speed to the end, as seen from here.
            let hard = (v0 - 2 * r.brake).max(0);
            v = if room <= 4096 { room } else { (v0 - v0 * v0 / (2 * room)).max(0) };
            if room > 4096 && room < (1 << 24) / 16 {
                v = v.max(room / 8);
            }
            v = v.min(room).max(hard);
            self.trains[t].braked_for = Some(room - v);
        }
        self.trains[t].v = v;
        self.trains[t].head += v;
        let limit = self.limit(t) << 16;
        let tr = &mut self.trains[t];
        if tr.head == limit && (tr.waiting || tr.auth + 1 == tr.path.len()) {
            tr.v = 0;
            tr.standing = !tr.waiting && tr.goal.is_some();
        }
        // The track left behind is forgotten.
        while (tr.head >> 16) - tr.len >= self.pieces[tr.path[0].0].len {
            tr.head -= self.pieces[tr.path[0].0].len << 16;
            tr.path.remove(0);
            tr.auth -= 1;
        }
    }

    fn signal_states(&self) -> Vec<SignalState> {
        let mut states: Vec<SignalState> = Vec::new();
        for s in &self.signals {
            let beyond = self.ends_at(s.joint, s.side ^ 1);
            states.push(match beyond.first() {
                _ if s.closed => SignalState::ClosedByCircuit,
                Some(&(p, _)) if !self.occupants(self.block[p]).is_empty() => SignalState::Closed,
                Some(&(p, _)) if self.claimant(self.block[p]).is_some() => SignalState::Reserved,
                _ => SignalState::Open,
            });
        }
        let exits: Vec<BTreeSet<usize>> = self.signals.iter().map(|s| self.exits(s)).collect();
        loop {
            let mut next = states.clone();
            for (i, s) in self.signals.iter().enumerate() {
                if s.chain && matches!(states[i], SignalState::Open | SignalState::Partial) && !exits[i].is_empty() {
                    let open = exits[i].iter().filter(|&&e| states[e] == SignalState::Open).count();
                    let some = exits[i].iter().filter(|&&e| states[e] == SignalState::Partial).count();
                    next[i] = match (open, some) {
                        (n, _) if n == exits[i].len() => SignalState::Open,
                        (0, 0) => SignalState::Closed,
                        _ => SignalState::Partial,
                    };
                }
            }
            if next == states {
                return states;
            }
            states = next;
        }
    }

    fn exits(&self, s: &S) -> BTreeSet<usize> {
        let mut found = BTreeSet::new();
        let mut seen = BTreeSet::new();
        let mut stack = self.ends_at(s.joint, s.side ^ 1);
        while let Some(step) = stack.pop() {
            if !seen.insert(step) {
                continue;
            }
            let (j, side) = self.exit(step);
            if let Some(n) = self.signal(j, side) {
                found.insert(n);
            } else if self.signal(j, side ^ 1).is_none() {
                stack.extend(self.ends_at(j, side ^ 1));
            }
        }
        found
    }

    fn overlapping(&self) -> BTreeSet<(usize, usize)> {
        let spans: Vec<Vec<(usize, i64, i64)>> = self
            .trains
            .iter()
            .map(|t| {
                let real = |(i, a, b): (usize, i64, i64)| {
                    let (p, d) = t.path[i];
                    let len = self.pieces[p].len;
                    if d == 0 { (p, a, b) } else { (p, len - b, len - a) }
                };
                self.body(t).into_iter().map(real).collect()
            })
            .collect();
        let mut out = BTreeSet::new();
        for a in 0..spans.len() {
            for b in a + 1..spans.len() {
                let hit = spans[a].iter().any(|x| {
                    spans[b].iter().any(|y| (x.0 == y.0 && x.1 < y.2 && y.1 < x.2) || self.pieces[x.0].cross.contains(&y.0))
                });
                if hit {
                    out.insert((a, b));
                }
            }
        }
        out
    }
}

/// A random network: joints on a rough grid, each with ways on to neighbours,
/// and a few pieces that connect the "wrong" sides so trains can turn round.
struct World {
    yard: Yard,
    model: Model,
    ids: Vec<TrainId>,
}

fn build(seed: u64) -> World {
    let mut rng = Rng::new(seed);
    let mut y = Yard::new();
    // Two of three networks are laid out to flow: a circuit joins everything
    // and signals only face forward. The rest are left to jam.
    let flows = seed % 3 != 0;
    let (w, h) = (3 + rng.below(3) as i32, 3 + rng.below(2) as i32);
    for i in 0..w * h {
        let pitch = if flows { 60 } else { 24 };
        y.joint((i % w) * pitch + rng.below(6) as i32, (i / w) * pitch + rng.below(6) as i32);
    }
    let mut model =
        Model { pieces: vec![], signals: vec![], trains: vec![], block: vec![], ticket: 0, touching: BTreeSet::new() };
    let lay = |y: &mut Yard, m: &mut Model, rng: &mut Rng, a: (usize, u8), b: (usize, u8)| {
        // One to three pieces, sometimes drawn backwards.
        let parts = 1 + rng.below(3);
        let mut from = a;
        for k in 0..parts {
            let to = if k + 1 == parts {
                b
            } else {
                y.at.push(y.at[a.0]);
                (y.at.len() - 1, if flows { 0 } else { rng.below(2) as u8 })
            };
            let extra = rng.below(3000) + 200;
            let (p, ends) =
                if rng.below(2) == 0 { (y.piece(from, to, extra), [from, to]) } else { (y.piece(to, from, extra), [to, from]) };
            m.pieces.push(P { len: y.rail.piece_length(p) as i64, ends, cross: vec![] });
            from = (to.0, to.1 ^ 1);
        }
    };
    let grid = (w * h) as usize;
    for i in 0..grid {
        if flows {
            lay(&mut y, &mut model, &mut rng, (i, 1), ((i + 1) % grid, 0));
        }
        for _ in 0..if flows { 1 } else { 1 + rng.below(2) } {
            let (dx, dy) = pick(&mut rng, &[(1, 0), (-1, 0), (0, 1), (0, -1)]);
            let (x, z) = ((i as i32 % w + dx).rem_euclid(w), (i as i32 / w + dy).rem_euclid(h));
            lay(&mut y, &mut model, &mut rng, (i, 1), ((z * w + x) as usize, 0));
        }
        if rng.below(if flows { 8 } else { 4 }) == 0 {
            let j = rng.below(grid as u32) as usize;
            let side = rng.below(2) as u8;
            lay(&mut y, &mut model, &mut rng, (i, side), (j, side));
        }
    }
    let n = model.pieces.len();
    for _ in 0..rng.below(3) {
        let (a, b) = (rng.below(n as u32) as usize, rng.below(n as u32) as usize);
        if a != b && !model.pieces[a].cross.contains(&b) {
            y.rail.add_crossing(PieceId(a as u32), PieceId(b as u32)).unwrap();
            model.pieces[a].cross.push(b);
            model.pieces[b].cross.push(a);
        }
    }
    for _ in 0..if flows { 4 * n } else { n } {
        let (p, end) = (rng.below(n as u32) as usize, rng.below(2) as u8);
        let (joint, side) = model.pieces[p].ends[end as usize];
        if side == 1 && (flows || rng.below(5) > 0) {
            continue;
        }
        let chain = rng.below(3) == 0;
        let kind = if chain { SignalKind::Chain } else { SignalKind::Normal };
        if y.rail.add_signal(PieceId(p as u32), end, kind).is_ok() {
            model.signals.push(S { joint, side, chain, closed: false });
        }
    }
    // The way forward along a piece is out of its end on side 0.
    let sides: Vec<[u8; 2]> = model.pieces.iter().map(|p| [p.ends[0].1, p.ends[1].1]).collect();
    let along = |rng: &mut Rng, p: PieceId| match sides[p.idx()] {
        [1, 0] if flows => 0,
        [0, 1] if flows => 1,
        _ => rng.below(2) as u8,
    };
    for k in 0..8 {
        let p = PieceId(rng.below(n as u32));
        let at = TrackPos { piece: p, dir: along(&mut rng, p), offset: 1 + rng.below(y.rail.piece_length(p)) };
        let limit = if rng.below(if flows { 8 } else { 3 }) == 0 { 1 } else { NO_LIMIT };
        let priority = 50 + rng.below(2) as u8;
        y.rail.add_stop(StopSpec { at, name: name(k % 4), limit, priority, enabled: true }).unwrap();
    }
    model.color_blocks();
    let mut ids = vec![];
    for _ in 0..40 {
        if ids.len() == if flows { 1 + seed as usize % 4 % 3 } else { 5 } {
            break;
        }
        let p = PieceId(rng.below(n as u32));
        let head = TrackPos { piece: p, dir: along(&mut rng, p), offset: 1 + rng.below(y.rail.piece_length(p)) };
        let cars = consist(rng.below(if flows { 2 } else { 4 }) as usize, rng.below(2) == 0);
        let Ok(id) = y.rail.add_train(&cars, head, &[]) else { continue };
        let mut under = vec![];
        y.rail.train_pieces(id, &mut under);
        let len = y.rail.train_length(id) as i64;
        let total: i64 = under[1..].iter().map(|p| y.rail.piece_length(*p) as i64).sum::<i64>() + head.offset as i64;
        // Directions follow from how the pieces join.
        let mut path: Vec<Step> = vec![(p.idx(), head.dir)];
        for q in &under[1..] {
            let (qp, last) = (&model.pieces[q.idx()], path[path.len() - 1]);
            let entry = model.pieces[last.0].ends[last.1 as usize];
            let e = (0..2).find(|&e| qp.ends[e] == (entry.0, entry.1 ^ 1)).unwrap();
            path.push((q.idx(), e as u8 ^ 1));
        }
        path.reverse();
        model.trains.push(T {
            len,
            auth: path.len() - 1,
            path,
            head: total << 16,
            v: 0,
            goal: None,
            standing: false,
            waiting: false,
            leaving: false,
            braked_for: None,
            ticket: 0,
            perf: [rates(&cars, false), rates(&cars, true)],
            flipped: false,
        });
        let mut names: Vec<u32> = (0..2 + rng.below(3)).map(|_| rng.below(4)).collect();
        if flows {
            names = vec![0, 1, 2, 3];
        }
        names.dedup();
        y.rail.set_schedule(id, timed(&names, 20 + rng.below(100)), 0).unwrap();
        ids.push(id);
    }
    model.touching = BTreeSet::new();
    World { yard: y, model, ids }
}

impl World {
    /// Takes over the ways the real thing chose this tick. Choosing them is
    /// tested in `routes.rs`.
    fn follow(&mut self, t: usize, departed: bool) {
        let (rail, id) = (&self.yard.rail, self.ids[t]);
        let m = &mut self.model;
        let mut under = vec![];
        rail.train_pieces(id, &mut under);
        let mut ahead = vec![];
        rail.route_ahead(id, &mut ahead);
        let head = rail.train_head(id).unwrap();
        let i = ahead.iter().position(|&(p, d)| p == head.piece && d == head.dir).expect("head is on its route");
        let turned = rail.is_reversed(id) != m.trains[t].flipped;
        if turned {
            let tr = &mut m.trains[t];
            let body: Vec<_> = {
                let tr = &*tr;
                let mut at = 0;
                let (h, l) = (tr.head >> 16, tr.len);
                tr.path
                    .iter()
                    .filter(|s| {
                        let a = at;
                        at += m.pieces[s.0].len;
                        at > h - l && a < h
                    })
                    .copied()
                    .collect()
            };
            // `path[0]` is always under the tail.
            let total: i64 = body.iter().map(|s| m.pieces[s.0].len).sum();
            tr.head = (total - ((tr.head >> 16) - tr.len)) << 16;
            tr.path = body.iter().rev().map(|&(p, d)| (p, d ^ 1)).collect();
            tr.flipped = !tr.flipped;
        }
        let goal = Some(rail.train_stop(id)).filter(|s| s.is_some()).map(|s| (s, rail.stop_spec(s).unwrap().at));
        let mut rest: Vec<Step> = ahead[i..].iter().map(|&(p, d)| (p.idx(), d)).collect();
        if let Some((_, at)) = goal {
            match rest.iter().rposition(|&s| s == (at.piece.idx(), at.dir)) {
                Some(k) => rest.truncate(k + 1),
                None => assert!(rail.is_standing(id), "route ends at the stop"),
            }
        }
        let full = {
            let tr = &m.trains[t];
            let h = m.head_index(tr);
            let body = &tr.path[..=h];
            // Where the body so far meets the pieces now under the train.
            let mut now: Vec<Step> = Vec::new();
            for (k, p) in under.iter().rev().enumerate() {
                if k + 1 == under.len() {
                    break;
                }
                // Direction from the old body or the old route.
                let d = tr.path.iter().chain(&rest).find(|s| s.0 == p.idx());
                now.push(*d.unwrap_or(&(p.idx(), 0)));
            }
            now.extend(&rest);
            let k = (0..body.len()).find(|&k| {
                let n = body.len() - k;
                n <= now.len() && body[k..].iter().map(|s| s.0).eq(now[..n].iter().map(|s| s.0))
            });
            let Some(k) = k else { panic!("train {t}: {body:?} does not lead into {now:?}") };
            let mut full = body.to_vec();
            full.extend(&now[body.len() - k..]);
            full
        };
        let tr = &m.trains[t];
        // While standing the goal is behind the train, not ahead.
        let same_goal = goal.map(|g| g.0) == tr.goal.map(|g| g.0);
        if departed || turned || full != tr.path || !same_goal {
            let tr = &mut m.trains[t];
            if departed {
                tr.standing = false;
            }
            if !tr.standing {
                tr.leaving = tr.v == 0 && !tr.waiting;
                tr.path = full;
                tr.goal = goal;
                tr.waiting = false;
                tr.ticket = 0;
                if tr.v == 0 {
                    let h = m.head_index(&m.trains[t]);
                    m.trains[t].auth = m.block_end(t, h);
                }
            }
        }
    }

    fn tick(&mut self) {
        self.yard.rail.clear_events();
        self.yard.rail.tick(&NoQuery);
        self.model.wake();
        let events = self.yard.rail.events().to_vec();
        for t in 0..self.ids.len() {
            let id = self.ids[t];
            let departed = events.iter().any(|e| matches!(e, Event::Departed { train, .. } if *train == id));
            self.follow(t, departed);
        }
        for t in 0..self.ids.len() {
            self.model.step(t);
        }
        self.compare(&events);
    }

    fn compare(&mut self, events: &[Event]) {
        let (rail, m) = (&self.yard.rail, &mut self.model);
        let now = rail.now();
        for (t, &id) in self.ids.iter().enumerate() {
            let tr = &m.trains[t];
            let state = rail.train_state(id);
            let here = (tr.goal, tr.auth, tr.path.len(), tr.waiting, tr.head & 0xFFFF, (m.limit(t) << 16) - tr.head);
            assert_eq!(rail.train_speed(id).unsigned_abs() as i64, tr.v, "speed of {t} at {now}, {state:?}, {here:?}");
            let (i, _, b) = *m.body(tr).last().unwrap();
            let (piece, dir) = tr.path[i];
            let want = TrackPos { piece: PieceId(piece as u32), dir, offset: b as u32 };
            assert_eq!(rail.train_head(id), Some(want), "head of {t} at {now}");
            assert_eq!(rail.is_standing(id), tr.standing, "standing of {t} at {now}");
        }
        for p in 0..m.pieces.len() {
            let b = rail.block_of(PieceId(p as u32));
            assert_eq!(rail.is_block_occupied(b), !m.occupants(m.block[p]).is_empty(), "occupancy of {p} at {now}");
            let claimed = m.claimant(m.block[p]).map_or(TrainId::NONE, |t| self.ids[t]);
            assert_eq!(rail.block_claimant(b), claimed, "claim of {p} at {now}");
        }
        for (s, want) in m.signal_states().into_iter().enumerate() {
            assert_eq!(rail.signal_state(SignalId(s as u32)), Some(want), "signal {s} at {now}");
        }
        // New overlaps are reported once, when a moving train causes them.
        let touching = m.overlapping();
        for e in events {
            if let Event::Overlap { a, b } = e {
                assert!(touching.contains(&(a.idx(), b.idx())), "false overlap at {now}");
            }
        }
        for &(a, b) in touching.difference(&m.touching) {
            let told = events.contains(&Event::Overlap { a: self.ids[a], b: self.ids[b] });
            assert!(told || now == 1, "missed overlap of {a} and {b} at {now}");
        }
        m.touching = touching;
    }
}

#[test]
fn matches_brute_force() {
    let (mut arrivals, mut waits, mut turns, mut chains) = (0, 0, 0, 0);
    let mut states = std::collections::BTreeMap::new();
    for seed in 0..120 {
        let mut w = build(seed);
        // The partition into blocks is the same.
        w.yard.rail.commit();
        for a in 0..w.model.pieces.len() {
            for b in 0..a {
                let same = w.yard.rail.block_of(PieceId(a as u32)) == w.yard.rail.block_of(PieceId(b as u32));
                assert_eq!(same, w.model.block[a] == w.model.block[b], "seed {seed}: pieces {a} and {b}");
            }
        }
        for (s, sig) in w.model.signals.iter().enumerate() {
            let have: Vec<usize> = w.yard.rail.signal_exits(SignalId(s as u32)).map(|x| x.idx()).collect();
            let want: Vec<usize> = if sig.chain { w.model.exits(sig).into_iter().collect() } else { vec![] };
            assert_eq!(have, want, "seed {seed}: exits of signal {s}");
        }
        let mut rng = Rng::new(seed + 1000);
        for tick in 0..4000 {
            if tick % 97 == 96 && !w.model.signals.is_empty() {
                let s = rng.below(w.model.signals.len() as u32);
                // At most one is held shut: the one that is, is let go first.
                let shut = w.model.signals.iter().position(|s| s.closed);
                let (s, closed) = shut.map_or((s, rng.below(3) == 0), |s| (s as u32, false));
                w.yard.rail.set_signal_closed(SignalId(s), closed).unwrap();
                w.model.signals[s as usize].closed = closed;
            }
            let before: Vec<bool> = w.model.trains.iter().map(|t| t.flipped).collect();
            w.tick();
            arrivals += w.yard.rail.events().iter().filter(|e| matches!(e, Event::Arrived { .. })).count();
            for &t in &w.ids {
                *states.entry(format!("{:?}", w.yard.rail.train_state(t).unwrap())).or_insert(0) += 1;
            }
            waits += w.model.trains.iter().filter(|t| t.waiting).count();
            turns += w.model.trains.iter().zip(before).filter(|(t, b)| t.flipped != *b).count();
            chains += (0..w.model.signals.len() as u32)
                .filter(|&s| w.yard.rail.signal_state(SignalId(s)) == Some(SignalState::Partial))
                .count();
        }
    }
    println!("{states:?}");
    println!("{arrivals} arrivals, {waits} waiting train-ticks, {turns} turns, {chains} partial signal-ticks");
    assert!(arrivals > 120 && waits > 100_000 && turns > 10 && chains > 100_000);
}
