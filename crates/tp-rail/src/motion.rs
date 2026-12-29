//! The per-tick motion of trains.

use crate::graph::sort_dedup;
use crate::signal::Claim;
use crate::*;

// Trains pull and brake as measured in the real game, tick by tick, on 39 runs:
// four fuels, 0 to 16 wagons, 8 to 2,350 tiles, stations and signals. This law
// is never more than 0.0005 tiles per tick away from them, and comes to rest
// within one tick of them.

/// A train brakes this much earlier than it would have to, in speed units: 1/32
/// tile. Measured to lie between 0.014 and 0.050 before a station; before a
/// signal it is one tick's way more, measured between 0.65 and 1.10 at 0.84.
const MARGIN: u64 = (SPEED_ONE / 32) as u64;
/// It is there when no more than this is left: 1/4096 tile.
const THERE: u64 = (SPEED_ONE / 4096) as u64;

/// Distance a train at speed `v` needs to stop if it loses `b` every tick.
fn need(v: u64, b: u64) -> u64 {
    v * v / (2 * b) + MARGIN
}

/// Speed after a tick of braking for an end `room` away: it loses what would
/// bring it to rest just there, were it to lose as much in every tick. So it
/// comes in ever more softly. Never brakes more than twice as hard as `b`.
fn braked(v: u64, b: u64, room: u64) -> u64 {
    if room <= THERE {
        return room.max(v.saturating_sub(2 * b));
    }
    let mut next = v.saturating_sub(v * v / (2 * room));
    if room < 2 * MARGIN {
        // One that set off just before its end is not to creep there for ever.
        next = next.max(room / 8);
    }
    next.min(room).max(v.saturating_sub(2 * b))
}

impl Motion {
    fn accelerated(&self) -> u32 {
        let p = &self.perf;
        if self.v > p.vmax {
            return self.v.saturating_sub(p.brake).max(p.vmax);
        }
        (self.coasted() + p.accel).min(p.vmax)
    }

    /// Its speed after a tick without pull: less friction, less what the air takes.
    fn coasted(&self) -> u32 {
        let v = self.v.saturating_sub(self.perf.friction);
        v - ((v as u64 * self.perf.drag_q32 as u64) >> 32) as u32
    }

    /// Distance to the end of the authority in speed units.
    fn room(&self) -> u64 {
        (((self.limit - self.head) << 16) - self.frac as i64).max(0) as u64
    }
}

impl Rail {
    /// Recomputes what a train can do from its carriages and fuel.
    pub(crate) fn refresh_perf(&mut self, t: u32) {
        let tr = &mut self.trains[t as usize];
        let sum = |f: &dyn Fn(&Carriage) -> u64| tr.cars.iter().map(f).sum::<u64>();
        let weight = sum(&|c| c.weight as u64);
        // A Q16 force over a weight, as speed units per tick.
        let rate = |force: u64| (((force as u128) << 8) / weight as u128).min(MAX_SPEED as u128) as u32;
        let friction = rate(sum(&|c| c.friction_q16 as u64));
        let braking = sum(&|c| c.braking_q16 as u64) as u128 * self.tuning.braking_q16 as u128;
        // Friction helps, and research does nothing to it.
        let brake = (rate((braking >> 16) as u64) + friction).clamp(1, MAX_SPEED);
        let rated = tr.cars.iter().filter(|c| c.max_speed > 0).count().max(1) as u64;
        let top = sum(&|c| c.max_speed as u64) / rated;
        let count = tr.cars.len();
        for flip in 0..2 {
            let ahead = tr.cars.iter().filter_map(|c| c.loco).filter(|l| l.faces_front == (flip == 0));
            let (mut pull, mut boost, mut fueled, mut able) = (0u64, 0u64, 0u64, false);
            for l in ahead {
                able = true;
                if l.fuel.accel_q16 > 0 {
                    pull += (l.traction_q16 as u64 * l.fuel.accel_q16 as u64) >> 16;
                    boost += l.fuel.top_speed_q16 as u64;
                    fueled += 1;
                }
            }
            let vmax = if fueled == 0 { top } else { ((top as u128 * boost as u128 / fueled as u128) >> 16) as u64 };
            let lead = &tr.cars[if flip == 0 { 0 } else { count - 1 }];
            tr.perf[flip] = Perf {
                accel: if fueled == 0 { 0 } else { rate(pull).max(1) },
                friction,
                drag_q32: (lead.air_q16 as u64 * 65_536_000 / weight).min(u32::MAX as u64) as u32,
                vmax: vmax.clamp(1, MAX_SPEED as u64) as u32,
                brake,
                able,
            };
        }
        self.load_perf(t);
    }

    pub(crate) fn load_perf(&mut self, t: u32) {
        let tr = &self.trains[t as usize];
        let m = &mut self.motion[t as usize];
        m.perf = tr.perf[tr.flipped as usize];
        let top = m.perf.vmax as u64;
        m.need_max = 2 * need(top, m.perf.brake as u64);
    }

    /// Has a train move from the next pass on.
    pub(crate) fn activate(&mut self, t: u32) {
        let m = &mut self.motion[t as usize];
        if !m.active {
            m.active = true;
            self.moving.push(t);
        }
    }

    /// Has a train that leaves its place move from the next tick on: it finds
    /// its way in one tick and sets off in the one after.
    pub(crate) fn set_off(&mut self, t: u32) {
        let m = &mut self.motion[t as usize];
        if !m.active {
            m.active = true;
            self.started.push(t);
        }
    }

    // ---- authority ----

    /// Cuts the authority back to the block the head is in.
    pub(crate) fn reset_auth(&mut self, t: u32) {
        let tr = &mut self.trains[t as usize];
        let mut i = tr.front as usize;
        let mut end = self.motion[t as usize].enter;
        while i + 1 < tr.route.len() && self.nodes[tr.route[i].dart as usize].end_sig == NIL {
            let next = tr.route[i + 1];
            if self.sections[(next.dart >> 1) as usize].gen != next.gen {
                break;
            }
            i += 1;
            end += self.nodes[next.dart as usize].len as i64;
        }
        tr.auth = i as u32;
        tr.auth_end = end;
        self.set_limit(t);
    }

    pub(crate) fn set_limit(&mut self, t: u32) {
        let tr = &self.trains[t as usize];
        let last = tr.auth as usize + 1 == tr.route.len();
        let mut limit = tr.auth_end;
        if let (true, true, Some(g)) = (last, tr.complete, tr.goal) {
            let dart = tr.route[tr.auth as usize].dart;
            let p = g.at.piece;
            if p.is_some() && self.pieces[p.idx()].alive && self.dart_of(p.0, g.at.dir) == dart {
                let start = tr.auth_end - self.nodes[dart as usize].len as i64;
                limit = start + (self.offset_in_dart(p.0, dart) + g.at.offset) as i64;
            }
        }
        let m = &mut self.motion[t as usize];
        let limit = limit.max(m.head);
        if limit != m.limit && matches!(m.state, TrainState::ArriveStop | TrainState::ArriveSignal) {
            // Another end than the one it was braking for.
            m.state = TrainState::OnPath;
        }
        m.limit = limit;
        m.more = !last;
        for k in 0..self.watched.len() {
            let (train, piece) = (TrainId(t), PieceId(self.watched[k]));
            if self.gap_ahead(train, piece).is_some() {
                self.events.push(Event::Near { train, piece });
            }
        }
    }

    /// Extends the authority until it is `need` long, or something is in the way.
    fn extend(&mut self, t: u32, need: u64) {
        while self.motion[t as usize].more && self.motion[t as usize].room() < need {
            match self.claim_ahead(t) {
                Claim::Granted => {}
                Claim::Refused(b) => {
                    self.motion[t as usize].more = false;
                    self.wait_for(t, b);
                }
                Claim::Stale => self.reroute(t),
            }
        }
    }

    /// Takes back the authority a moving train had before an edit.
    pub(crate) fn reclaim(&mut self, t: u32) {
        let m = &self.motion[t as usize];
        if m.v > 0 && !m.halt {
            let need = need(m.v as u64, m.perf.brake as u64);
            self.extend(t, need);
        }
    }

    /// The present speed, or less if the train could not stop in time.
    pub(crate) fn speed_within_limit(&self, t: u32) -> u32 {
        let m = &self.motion[t as usize];
        // From twice what it may brake by; it may be past the middle of its braking.
        let safe = (4 * m.perf.brake as u128 * m.room() as u128).isqrt();
        m.v.min(m.perf.vmax).min(safe.min(MAX_SPEED as u128) as u32)
    }

    // ---- the pass ----

    pub(crate) fn move_trains(&mut self) {
        let mut moving = core::mem::take(&mut self.moving);
        sort_dedup(&mut moving);
        self.counters.moved += moving.len() as u64;
        for &t in &moving {
            self.step(t);
        }
        // Overlaps are judged once everyone has moved.
        moving.retain(|&t| {
            if self.motion[t as usize].watch {
                self.check_overlap(t);
            }
            self.motion[t as usize].active
        });
        moving.append(&mut self.moving);
        moving.append(&mut self.started);
        self.moving = moving;
    }

    fn step(&mut self, t: u32) {
        let m = &self.motion[t as usize];
        let before = m.v;
        let mut v = m.accelerated();
        let mut state = TrainState::OnPath;
        // The share of their power the engines give: all while it gets faster, at
        // top speed what holds it there, none in braking. Measured on 9 trains of
        // 1, 2 and 5 engines, every engine giving the same share.
        let mut share = if m.perf.accel == 0 { 0 } else { ((v.saturating_sub(m.coasted()) as u64) << 16) / m.perf.accel as u64 };
        if m.halt {
            share = 0;
            v = m.v.saturating_sub(m.perf.brake);
            state = m.state;
        } else if m.room() < m.need_max {
            let b = m.perf.brake as u64;
            let need = need(before as u64, b);
            // It asks for the next block one tick before it has to brake for it.
            let early = need + before as u64;
            if m.room() < early {
                self.extend(t, early);
            }
            let m = &self.motion[t as usize];
            let room = m.room();
            let tr = &self.trains[t as usize];
            let last = tr.complete && tr.auth as usize + 1 == tr.route.len();
            let need = if last { need } else { early };
            // Once it brakes for an end it goes on braking, though its loss of
            // speed gets a little smaller on the way.
            let braking = matches!(m.state, TrainState::ArriveStop | TrainState::ArriveSignal);
            if room < if braking { 2 * need } else { need } {
                share = 0;
                v = braked(before as u64, b, room) as u32;
                state = if last { TrainState::ArriveStop } else { TrainState::ArriveSignal };
            }
        }
        let m = &mut self.motion[t as usize];
        m.state = state;
        if share > 0 {
            let tr = &mut self.trains[t as usize];
            let way = tr.flipped as usize;
            tr.traction[way] += share;
            if tr.traction[way] >= tr.refuel[way] {
                tr.refuel[way] = u64::MAX;
                self.events.push(Event::Refuel { train: TrainId(t) });
            }
        }
        m.v = v;
        let moved = m.frac + (v & 0xFFFF);
        m.head += ((v >> 16) + (moved >> 16)) as i64;
        m.frac = moved & 0xFFFF;
        if m.head > m.limit {
            self.overrun(t);
        }
        while self.motion[t as usize].head > self.motion[t as usize].enter {
            self.enter_next(t);
        }
        while self.motion[t as usize].head >= self.motion[t as usize].leave {
            self.leave_last(t);
        }
        let m = &self.motion[t as usize];
        if m.v == 0 || (m.head == m.limit && m.frac == 0 && !m.more && !m.halt) {
            self.settle(t);
        }
    }

    fn enter_next(&mut self, t: u32) {
        let tr = &mut self.trains[t as usize];
        let from = tr.route[tr.front as usize].dart;
        tr.front += 1;
        let to = tr.route[tr.front as usize].dart;
        self.motion[t as usize].enter += self.nodes[to as usize].len as i64;
        self.occupy(t, to >> 1);
        // After an overrun the block was never claimed.
        let b = self.block_at(to);
        if self.nodes[from as usize].end_sig != NIL && self.blocks[b as usize].claimed_by == t {
            self.unclaim(b);
        }
    }

    fn leave_last(&mut self, t: u32) {
        let tr = &mut self.trains[t as usize];
        let old = tr.route[tr.tail as usize].dart;
        tr.tail_start += self.nodes[old as usize].len as i64;
        tr.tail += 1;
        let next = tr.route[tr.tail as usize].dart;
        self.motion[t as usize].leave = tr.tail_start + self.nodes[next as usize].len as i64 + tr.len;
        self.vacate(t, old >> 1);
        self.end_left(t, old >> 1);
    }

    /// The head went past the authority, which only an edit can cause. The
    /// train takes the next block by force, or stops dead where its route
    /// ends.
    fn overrun(&mut self, t: u32) {
        while self.motion[t as usize].head > self.motion[t as usize].limit {
            let tr = &self.trains[t as usize];
            let i = tr.auth as usize;
            let next = tr.route.get(i + 1).copied();
            let usable = next.filter(|n| self.sections[(n.dart >> 1) as usize].gen == n.gen);
            let Some(next) = usable else {
                let m = &mut self.motion[t as usize];
                m.head = m.limit;
                m.frac = 0;
                m.v = 0;
                return;
            };
            self.events.push(Event::Overrun { train: TrainId(t) });
            self.stop_waiting(t);
            let tr = &mut self.trains[t as usize];
            tr.auth += 1;
            tr.auth_end += self.nodes[next.dart as usize].len as i64;
            self.set_limit(t);
        }
    }

    // ---- coming to rest ----

    fn settle(&mut self, t: u32) {
        let m = &mut self.motion[t as usize];
        m.v = 0;
        m.frac = 0;
        let at_limit = m.head == m.limit;
        if m.halt {
            m.halt = false;
            m.active = false;
            self.lift_claims(t);
            self.stop_waiting(t);
            let tr = &self.trains[t as usize];
            self.motion[t as usize].state = if tr.manual { TrainState::Manual } else { TrainState::NoSchedule };
            if tr.manual {
                self.events.push(Event::Halted { train: TrainId(t) });
            }
            return;
        }
        if !at_limit {
            // Nothing pulls.
            if m.perf.accel == 0 {
                m.active = false;
                m.state = TrainState::NoFuel;
            }
            return;
        }
        if m.more {
            return;
        }
        m.active = false;
        let tr = &mut self.trains[t as usize];
        if tr.wait_block != NIL {
            tr.since = self.now;
            self.motion[t as usize].state = TrainState::WaitSignal;
            self.arm(t, self.now + self.tuning.signal_repath_ticks.max(1) as u64);
        } else if tr.complete {
            self.arrive(t);
        } else {
            self.motion[t as usize].state = tr.fail;
        }
    }

    // ---- positions ----

    /// The track position `back` units behind the head.
    pub(crate) fn behind(&self, t: u32, back: i64) -> TrackPos {
        let tr = &self.trains[t as usize];
        let at = self.motion[t as usize].head - back.clamp(0, tr.len);
        let mut start = tr.tail_start;
        let mut i = tr.tail as usize;
        let mut len = self.nodes[tr.route[i].dart as usize].len as i64;
        while at > start + len && i < tr.front as usize {
            start += len;
            i += 1;
            len = self.nodes[tr.route[i].dart as usize].len as i64;
        }
        let dart = tr.route[i].dart;
        let along = (at - start) as u32;
        let list = &self.sections[(dart >> 1) as usize].pieces;
        // Pieces are sorted by their offset from the section start.
        let from_start = if dart & 1 == 0 { along } else { len as u32 - along };
        let k = if dart & 1 == 0 {
            list.partition_point(|&p| self.pieces[p as usize].off < from_start).max(1) - 1
        } else {
            list.partition_point(|&p| self.pieces[p as usize].off <= from_start).max(1) - 1
        };
        // At a boundary, prefer the piece the point has travelled through.
        let p = list[k.min(list.len() - 1)];
        TrackPos {
            piece: PieceId(p),
            dir: (dart & 1) as u8 ^ self.pieces[p as usize].flip as u8,
            offset: along - self.offset_in_dart(p, dart),
        }
    }

    // ---- overlaps ----

    /// Parts of the track a train covers in a section, as `(from, to)` from
    /// the section's start.
    fn covered(&self, t: u32, sec: u32, mut f: impl FnMut(u32, u32)) {
        let (tr, m) = (&self.trains[t as usize], &self.motion[t as usize]);
        let mut start = tr.tail_start;
        for h in &tr.route[tr.tail as usize..=tr.front as usize] {
            let len = self.nodes[h.dart as usize].len as i64;
            if h.dart >> 1 == sec {
                let a = (m.head - tr.len - start).max(0);
                let b = (m.head - start).min(len);
                if h.dart & 1 == 0 {
                    f(a as u32, b as u32)
                } else {
                    f((len - b) as u32, (len - a) as u32)
                }
            }
            start += len;
        }
    }

    pub(crate) fn covers(&self, t: u32, sec: u32, from: u32, to: u32) -> bool {
        let mut hit = false;
        self.covered(t, sec, |a, b| hit |= a < to && from < b);
        hit
    }

    /// Compares a train with the others in its blocks. Returns whether it
    /// shares one.
    fn find_overlaps(&self, t: u32, found: &mut Vec<u32>) -> bool {
        let tr = &self.trains[t as usize];
        let mut shared = false;
        for h in &tr.route[tr.tail as usize..=tr.front as usize] {
            let sec = h.dart >> 1;
            if self.blocks[self.block_at(h.dart) as usize].tenant != MANY {
                continue;
            }
            shared = true;
            let s = &self.sections[sec as usize];
            for &u in s.trains.iter().filter(|&&u| u != t) {
                self.covered(t, sec, |a, b| {
                    if self.covers(u, sec, a, b) {
                        found.push(u);
                    }
                });
            }
            if !s.crossed {
                continue;
            }
            for &p in &s.pieces {
                let p = &self.pieces[p as usize];
                if p.cross.is_empty() || !self.covers(t, sec, p.off, p.off + p.len) {
                    continue;
                }
                for &q in &p.cross {
                    let q = &self.pieces[q as usize];
                    let others = self.sections[q.sec as usize].trains.iter();
                    found.extend(others.filter(|&&u| u != t && self.covers(u, q.sec, q.off, q.off + q.len)));
                }
            }
        }
        shared
    }

    fn check_overlap(&mut self, t: u32) {
        let mut found = core::mem::take(&mut self.scratch);
        found.clear();
        let shared = self.find_overlaps(t, &mut found);
        sort_dedup(&mut found);
        self.overlaps.retain(|&(a, b)| (a != t && b != t) || found.binary_search(&(a ^ b ^ t)).is_ok());
        for &u in &found {
            let pair = (t.min(u), t.max(u));
            if let Err(i) = self.overlaps.binary_search(&pair) {
                self.overlaps.insert(i, pair);
                self.events.push(Event::Overlap { a: TrainId(pair.0), b: TrainId(pair.1) });
            }
        }
        self.motion[t as usize].watch = shared;
        self.scratch = found;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// From where it begins to brake it comes to rest exactly at the end,
    /// slower every tick, and hardly brakes harder than it should.
    #[test]
    fn braking_ends_where_it_should() {
        let mut rng = tp_base::Rng::new(5);
        for _ in 0..20_000 {
            let b = 20_000 + rng.below(400_000) as u64;
            let mut v = b * (1 + rng.below(300) as u64);
            // The last pull may take it a tick's way beyond the point.
            let mut room = need(v, b) - rng.below(v as u32) as u64 % need(v, b);
            let mut ticks = 0;
            while room > 0 {
                let next = braked(v, b, room);
                assert!(next > 0 && next <= room, "{v} {b} {room}");
                assert!(next <= v || room < 2 * MARGIN);
                (v, room, ticks) = (next, room - next, ticks + 1);
                assert!(ticks < 2_000);
            }
        }
    }

    /// One that sets off just before its end gets there all the same.
    #[test]
    fn it_does_not_creep() {
        for room in [1, THERE, THERE + 1, MARGIN / 2, MARGIN - 1] {
            let (mut room, mut v, mut ticks) = (room, 0, 0);
            while room > 0 {
                v = braked(v, 80_000, room);
                room -= v;
                ticks += 1;
            }
            assert!(ticks < 60, "{ticks}");
        }
    }
}
