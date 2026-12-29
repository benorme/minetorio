//! An arm over a belt. It does not wait for items to come by: the hand follows
//! one item at a time, anywhere on the belt piece under its pickup point, and
//! goes home when there is none. All of this was read off recorded ticks.
//!
//! While it hunts an arm is looked at every tick; with nothing to go after it
//! sleeps like any other.

use super::*;
use tp_belt::BeltShape;

/// `Hunt::lane` when it follows nothing.
const NO_LANE: u8 = 2;
/// A turn is counted in 1/2^32, a length in 1/65536 tile.
const TILE: i32 = 65536;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct Hunt {
        /// Where the hand is while it hunts, and where it was when it left.
        pub(super) angle: u32,
        pub(super) reach: i32,
        /// Lane and position on its line of the item it follows.
        lane: u8,
        /// Which way round the hand went from pickup to drop. It comes back the
        /// same side; whatever it turns over a belt after that is noted here as
        /// the way it would have come from, for the next half turn.
        pub(super) clockwise: bool,
        at: u16,
        /// The last tick it was looked at, or one item was laid or picked up.
        pub(super) seen: u32,
        /// Microjoules its moves over the belt took more than it has drawn.
        owed: i64,
    }
}
impl Hunt {
    pub(super) fn new() -> Hunt {
        Hunt { angle: 0, reach: 0, lane: NO_LANE, clockwise: false, at: 0, seen: u32::MAX, owed: 0 }
    }
}

/// Direction and distance of a point from the base.
#[inline]
pub(super) fn aim(p: Pos) -> (u32, i32) {
    // Nearly every arm takes and lays straight ahead of itself.
    let ahead = |quarter: u32, len: i32| (quarter << 30, len * (TILE / FX));
    match (p.x, p.y) {
        (0, y) if y <= 0 => ahead(0, -y),
        (x, 0) if x > 0 => ahead(1, x),
        (0, y) => ahead(2, y),
        (x, 0) => ahead(3, -x),
        _ => aim_aside(p),
    }
}
fn aim_aside(p: Pos) -> (u32, i32) {
    let (turns, len) = bearing(p);
    (single(f2i(turns * 4294967296.0 + 0.5) as u32), f2i(len * (TILE / FX) as f64 + 0.5) as i32)
}
/// A part of a turn as a number of 24 bits holds it. The original's hand turns in
/// such numbers, and where it is exactly two steps from an item their rounding
/// says whether it has it a tick sooner or later (seen over a turbo belt).
fn single(turn: u32) -> u32 {
    let n = 8u32.saturating_sub(turn.leading_zeros());
    let (low, half) = (turn & ((1 << n) - 1), 1 << n >> 1);
    let up = low > half || low == half && n > 0 && turn >> n & 1 == 1;
    (turn - low).wrapping_add((up as u32) << n)
}
pub(super) fn turn_step(turns_per_tick: f64) -> u32 {
    single(f2i(turns_per_tick * 4294967296.0 + 0.5).clamp(1, u32::MAX as i64 / 2) as u32)
}
pub(super) fn reach_step(tiles_per_tick: f64) -> i32 {
    f2i(tiles_per_tick * TILE as f64 + 0.5).clamp(1, i32::MAX as i64 / 4) as i32
}

/// The way from `a` to `b`: the short way round, or for a half turn the way
/// that is asked for.
pub(super) fn way(a: u32, b: u32, clockwise: bool) -> i64 {
    let d = b.wrapping_sub(a) as i32 as i64;
    match is_half(d) {
        true if clockwise => d.rem_euclid(1 << 32),
        true => d.rem_euclid(1 << 32) - (1 << 32),
        false => d,
    }
}
pub(super) fn is_half(d: i64) -> bool {
    (d.abs() - (1 << 31)).abs() < 1 << 16
}

/// Ticks to get from one place to another. A hand arrives as soon as no more is
/// left than `ARRIVE` ticks' movement, turning and reaching at the same time.
pub(super) fn swing_ticks(a: (u32, i32), b: (u32, i32), c: &Cold) -> u32 {
    let n = |d: i64, step: i64| (d * 1000 / step.max(1)).saturating_sub(1).div_euclid(1000) + 2 - tune::ARRIVE as i64;
    let around = n(way(a.0, b.0, true).abs(), c.turn_step as i64);
    let along = n((a.1 - b.1).abs() as i64, c.reach_step as i64);
    around.max(along).clamp(1, 255) as u32
}

/// The first tick of the swing back in which the hand may go after an item: the
/// one after it has come within `HUNT_FROM` of the pickup point.
pub(super) fn back_ticks(swing: u8, c: &Cold) -> u8 {
    let (from, to) = (aim(c.drop), aim(c.pickup));
    let far = |k: u8| {
        let (a, r) = moved(from, to, true, (k as u64) << 16, c);
        let p = point(a, r);
        let (dx, dy) = ((p.x - c.pickup.x) as i64, (p.y - c.pickup.y) as i64);
        dx * dx + dy * dy > (tune::HUNT_FROM as i64).pow(2)
    };
    (0..swing).find(|&k| !far(k)).map_or(swing, |k| k + 1)
}

/// `from` moved towards `to` by `ticks` (1/65536).
pub(super) fn moved(from: (u32, i32), to: (u32, i32), clockwise: bool, ticks: u64, c: &Cold) -> (u32, i32) {
    // A step is below 2^32, and no way as long as what this may be cut off at.
    let most = |step: u64| (step.saturating_mul(ticks) >> 16) as i64;
    let (t, r) = (most(c.turn_step as u64), most(c.reach_step as u64));
    let d = way(from.0, to.0, clockwise).clamp(-t, t);
    (from.0.wrapping_add(d as u32), (from.1 as i64 + (to.1 as i64 - from.1 as i64).clamp(-r, r)) as i32)
}

/// What a move costs, in microjoules: the turn and the reach made in `ticks`.
/// Measured: `energy_per_rotation` is for one whole turn, `energy_per_movement`
/// for one tile, and the turn a hand is spared at the end is not paid for.
pub(super) fn effort(from: (u32, i32), to: (u32, i32), ticks: u32, c: &Cold) -> u64 {
    let turn = way(from.0, to.0, true).unsigned_abs().min(c.turn_step as u64 * ticks as u64);
    let reach = (to.1 as i64 - from.1 as i64).unsigned_abs().min(c.reach_step as u64 * ticks as u64);
    (turn * c.turn_cost as u64 >> 16) + reach * c.reach_cost as u64
}

impl World {
    /// The draw of a swing from over a belt, with what the hand's moves there
    /// left to pay.
    pub(super) fn hunt_pay(&mut self, i: usize, ticks: u32) -> u64 {
        let (c, from) = (&self.inserters.cold[i], self.arm_start(i));
        let swing = effort(from, aim(c.drop), ticks, c) as i64;
        let u = &mut self.inserters.hunts[i];
        let all = swing + u.owed.max(-swing);
        let each = all / ticks as i64;
        u.owed = all - each * ticks as i64;
        c.draw_idle + each as u64
    }

    /// Where on the ground a place on a visible belt line is.
    fn lane_spot(&self, s: usize, line: LineId, pos: i32) -> Pos {
        let b = &self.belts[s];
        let d = b.net.line_desc(line);
        let (id, k, len) = (d.owner, d.index, d.len.max(1) as f64);
        let info = self.ents.info(id).expect("a line's piece");
        let (dx, dy) = info.dir.step();
        let (rx, ry) = info.dir.rotated(4).step();
        let half = (FX / 2) as f64;
        let lane = if k % 2 == 0 { -tune::LANE_OFFSET } else { tune::LANE_OFFSET } as f64;
        let t = pos as f64 / len;
        // A loader is no piece of the builder's.
        let (bend, splitter, buried) = b.tiles.lie(id).map_or((BeltShape::Straight, false, false), |l| (l.shape, l.splitter, l.buried));
        let (along, right) = if bend != BeltShape::Straight {
            let m = if bend == BeltShape::FromLeft { 1.0 } else { -1.0 };
            let radius = half + lane * m;
            let (sin, cos) = crate::view::arc(t);
            (half - radius * cos, m * (radius * sin - half))
        } else {
            let exit = self.is_exit(id);
            let side = if !splitter { 0.0 } else if k & 2 == 0 { -half } else { half };
            let from = if exit || splitter && k >= 4 { 0.0 } else { -half };
            let run = if exit || splitter || buried { half } else { FX as f64 };
            (from + t * run, side + lane)
        };
        let at = |a: i32, r: i32| {
            let v = along * a as f64 + right * r as f64;
            f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 }) as i32
        };
        Pos::new(info.pos.x + at(dx, rx), info.pos.y + at(dy, ry))
    }

    pub(super) fn hunt_home(&mut self, i: usize) {
        let (angle, reach) = aim(self.inserters.cold[i].pickup);
        let u = &mut self.inserters.hunts[i];
        (u.angle, u.reach, u.lane) = (angle, reach, NO_LANE);
    }
    /// The hand has come near its place and may go after something instead. What
    /// is left of the way home it makes tick by tick.
    pub(super) fn hunt_arrive(&mut self, i: usize) {
        let (h, c) = (&self.inserters.hot[i], self.inserters.cold[i]);
        let u = &self.inserters.hunts[i];
        let steps = h.job.length() / CLOCK_ONE;
        let (from, to) = (aim(c.drop), aim(c.pickup));
        // Step by step, for the rounding.
        let (turn, reach) = (c.turn_step as i64, c.reach_step);
        let (angle, reach) = (1..steps).fold(from, |(a, r), _| {
            let d = way(a, to.0, !u.clockwise).clamp(-turn, turn);
            (single(a.wrapping_add(d as u32)), r + (to.1 - r).clamp(-reach, reach))
        });
        let u = &mut self.inserters.hunts[i];
        (u.angle, u.reach, u.lane) = (angle, reach, NO_LANE);
    }
    /// The hand is here, relative to the base; for the importer.
    pub(super) fn hunt_from(&mut self, i: usize, hand: Pos) {
        let (angle, reach) = aim(hand);
        let u = &mut self.inserters.hunts[i];
        (u.angle, u.reach, u.lane) = (angle, reach, NO_LANE);
    }

    /// Look again as soon as its clock has moved.
    pub(super) fn hunt_on(&mut self, i: usize) {
        self.inserter_working(i, true);
        self.inserter_next_tick(i);
    }
    /// Busy without moving: it draws no more than at rest.
    pub(super) fn inserter_stand(&mut self, i: usize) {
        self.inserters.hot[i].flags |= WORKING;
        self.inserter_drive(i, self.inserters.cold[i].draw_idle);
        self.inserter_next_tick(i);
    }
    fn inserter_next_tick(&mut self, i: usize) {
        let clock = self.inserters.hot[i].job.clock;
        if self.clocks.step(clock) > 0 {
            return self.inserter_look_in(i, 1);
        }
        let h = &mut self.inserters.hot[i];
        let id = h.id;
        let token = if h.flags & TIMER != 0 { self.ents.bump_token(id) } else { self.ents.token(id) };
        h.flags |= TIMER;
        let now = self.clocks.value(clock);
        if clock != ClockId::FROZEN {
            self.clocks.enqueue(&Job { start: now, end: now + 1, clock }, id, token);
        }
    }

    /// One tick of an arm over a belt.
    pub(super) fn inserter_hunt(&mut self, i: usize, at: u64) {
        let h = self.inserters.hot[i];
        let c = self.inserters.cold[i];
        if self.inserters.hunts[i].seen == self.now as u32 {
            return self.inserter_look_in(i, 1);
        }
        self.inserters.hunts[i].seen = self.now as u32;
        if h.dst == NOTHING {
            self.hunt_home(i);
            return self.inserter_working(i, false);
        }
        let goal = if h.count > 0 { self.inserter_goal(&h, h.item, h.quality) } else { 0 };
        if h.count > 0 && goal > 0 && h.count as u32 >= goal {
            return self.inserter_swing(i, ToDrop, at);
        }
        // One that has its fill by now is brought what is in the hand, no more.
        let begun = goal == 0 && self.inserter_begun(&h);
        let patient = h.is_patient();
        if begun && (h.count >= h.size || !patient && self.now >= h.job.end) {
            self.inserters.hunts[i].lane = NO_LANE;
            return self.inserter_swing(i, ToDrop, at);
        }
        // A target that wants nothing now stops it, full hand or not.
        let wanting = if h.count > 0 { goal > 0 } else { h.flags & DST_LANE != 0 || h.dst >= GROUND || self.port_wants_any(EntityId(h.dst)) || self.arm_hungers(i) };
        let s = h.surface.idx();
        let net = &self.belts[s].net;
        let mut u = self.inserters.hunts[i];
        let line = |k: usize| {
            let l = net.locate(LineId(h.src[k]), 0);
            (l.seg, l.pos, net.line_desc(LineId(h.src[k])).len as i32, net.segment_len(l.seg))
        };
        let mut target = None;
        // Rearmost item seen on each lane.
        let mut last = [None; 2];
        if !wanting {
            u.lane = NO_LANE;
        } else if u.lane != NO_LANE {
            let k = u.lane as usize;
            let (seg, off, len, _) = line(k);
            // The one that stood there a tick ago. Another may have been laid in
            // its place meanwhile, behind it or where it was.
            let (lo, mut it) = (off + u.at as i32, None);
            for i in net.items(seg, lo, lo + tp_belt::MAX_SPEED as i32) {
                it = Some(i);
                if i.pos - i.velocity == lo {
                    break;
                }
            }
            target = it.filter(|i| i.pos <= off + len).map(|it| (k, seg, it.index, it.pos - off, it.payload));
            if target.is_none() {
                // It left the piece. That costs a tick.
                u.lane = NO_LANE;
                self.inserters.hunts[i] = u;
                return self.hunt_on(i);
            }
        } else {
            let first = (h.flags & RIGHT_FIRST != 0) as usize;
            // One without fuel looks for that on both lanes before anything else.
            let hungry = h.count == 0 && self.arm_hungers(i);
            let looks = [(true, first), (true, 1 - first), (false, first), (false, 1 - first)];
            for (own, k) in looks.into_iter().skip(if hungry { 0 } else { 2 }).filter(|l| h.lanes & 1 << l.1 != 0) {
                let (seg, off, len, _) = line(k);
                for it in net.items(seg, off + (off > 0) as i32, off + len) {
                    let st = stack_of(it.payload);
                    let ok = if own {
                        self.arm_burns(i, st.item)
                    } else if h.count > 0 {
                        (st.item, st.quality) == (h.item, h.quality) && h.count as u32 + st.count <= goal
                    } else {
                        self.inserter_goal(&h, st.item, st.quality) > 0
                    };
                    if ok {
                        target = Some((k, seg, it.index, it.pos - off, it.payload));
                    }
                    last[k] = Some(it.pos);
                }
                if target.is_some() {
                    break;
                }
            }
        }
        if target.is_none() && wanting && h.count > 0 && !patient && self.now >= h.job.end {
            self.inserters.hunts[i] = u;
            return self.inserter_swing(i, ToDrop, at);
        }
        let step = self.clocks.step(h.job.clock) >> 4;
        let from = (u.angle, u.reach);
        let to = match target {
            Some((k, _, _, pos, _)) => {
                let (p, b) = (self.lane_spot(s, LineId(h.src[k]), pos), self.ents.info(h.id).expect("row without entity").pos);
                aim(Pos::new(p.x - b.x, p.y - b.y))
            }
            None => aim(c.pickup),
        };
        // Exactly two steps to turn is near enough, by the sums of `single`, and
        // exactly two to reach is not; both were seen.
        let near = |left: i64, one: i64, slack: i64| left <= (one * step as i64 * tune::ARRIVE as i64 >> 16) + slack;
        let there = near(way(from.0, to.0, true).abs(), c.turn_step as i64, 0)
            && near((from.1 - to.1).abs() as i64, c.reach_step as i64, -4);
        (u.angle, u.reach) = if there { to } else { moved(from, to, true, step, &c) };
        u.angle = single(u.angle);
        let turn = way(from.0, to.0, true);
        if turn != 0 && !is_half(turn) {
            u.clockwise = turn < 0;
        }
        u.owed += effort(from, (u.angle, u.reach), 1, &c) as i64 - ((c.draw - c.draw_idle) * step >> 16) as i64;
        match target {
            Some((k, seg, index, pos, payload)) if there => {
                u.lane = NO_LANE;
                self.inserters.hunts[i] = u;
                let World { belts, ents, inserters, laying, .. } = self;
                let stood = belts[s].net.locate(LineId(h.src[k]), pos).pos;
                belts[s].net.take(seg, index);
                // An arm that waits for the room lays in this very tick.
                belts[s].net.gaps_made(seg, stood, |t| {
                    let (id, bit) = crate::belts::token::split(t);
                    let Some((Class::Inserter, k)) = ents.locate(id) else { return false };
                    inserters.hot[k].waits &= !bit;
                    ents.enqueue_on(id, laying);
                    true
                });
                let st = stack_of(payload);
                let h = &mut self.inserters.hot[i];
                (h.item, h.quality) = (st.item, st.quality);
                h.count = (h.count as u32 + st.count).min(255) as u8;
                h.job.end = self.now + tune::FILL_WAIT;
                let h = *h;
                if h.count as u32 >= self.inserter_goal(&h, h.item, h.quality).max(1) {
                    return self.inserter_swing(i, ToDrop, at);
                }
                return self.hunt_on(i);
            }
            Some((k, _, _, pos, _)) => {
                (u.lane, u.at) = (k as u8, pos as u16);
                self.inserters.hunts[i] = u;
                return self.hunt_on(i);
            }
            None => {
                self.inserters.hunts[i] = u;
                if !there {
                    return self.hunt_on(i);
                }
            }
        }

        // At home with nothing to go after.
        self.inserter_working(i, false);
        if !wanting {
            if begun && !patient {
                self.inserter_look_in(i, (h.job.end - self.now) as u32);
            }
            return self.inserter_wait_target(&h);
        }
        let mut soonest = if h.count > 0 && !patient { h.job.end.saturating_sub(self.now) as u32 } else { u32::MAX };
        let mut waits = h.waits;
        for k in (0..2).filter(|k| h.lanes & 1 << k != 0) {
            let net = &mut self.belts[s].net;
            let l = net.locate(LineId(h.src[k]), 0);
            let len = net.line_desc(LineId(h.src[k])).len as i32;
            match watch(net, l.seg, (l.pos + (l.pos > 0) as i32, l.pos + len), last[k]) {
                Watch::In(t) => soonest = soonest.min(t),
                Watch::On(what) if waits & 1 << k == 0 => {
                    if net.wait(l.seg, what, token::new(h.id, k)) {
                        waits |= 1 << k;
                    } else {
                        soonest = soonest.min(1);
                    }
                }
                Watch::On(_) => {}
            }
        }
        self.inserters.hot[i].waits = waits;
        if soonest != u32::MAX {
            self.inserter_look_in(i, soonest);
        }
        if last != [None; 2] {
            self.inserter_wait_target(&h);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn straight_ahead_is_where_the_sums_put_it() {
        for d in (1..=4 * FX).chain([40 * FX]) {
            for p in [Pos::new(0, -d), Pos::new(d, 0), Pos::new(0, d), Pos::new(-d, 0)] {
                assert_eq!(aim(p), aim_aside(p), "{p:?}");
            }
        }
        assert_eq!(aim(Pos::new(0, 0)), aim_aside(Pos::new(0, 0)));
    }
}
