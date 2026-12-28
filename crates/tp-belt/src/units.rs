//! Lines as the game has them, inside a segment.
//!
//! A segment runs on through the mouths of underground belts, where the game
//! ends a line, see [`BeltNet::tick`]. As long as all of it runs or all of it
//! rests that makes no difference and costs nothing. Only while the front
//! stands and something behind it moves, or a machine reached into a lane at
//! rest, does it matter which lines are active: then the segment is `UNEVEN`
//! and `Units::act` says which. Such a segment has a turn in both rounds.

use crate::net::*;
use crate::topo::L_HOLD;
use crate::{BeltNet, SPACING};

/// A line is one bit, the foremost the lowest; all bits above the last line's
/// go along with it. So `!0` is the whole segment.
#[derive(Clone, Debug, Default)]
pub(crate) struct Units {
    /// While `UNEVEN`: the lines active in the next tick or, until the segment
    /// steps in the first round, in this one.
    act: u64,
    /// In tick `at`: the lines that had their turn, or get it in the first round.
    turn: u64,
    at: u32,
    /// Where all lines but the last start, front first: `count` places in
    /// `BeltNet::mouths` from `from` on. The first and last of them here too.
    from: u32,
    first: u16,
    last: u16,
    /// In tick `at`: the foremost item left standing by those ahead of it in the
    /// first round, 0 if there is none or it is not known.
    left: u16,
    count: u8,
}

const _: () = assert!(core::mem::size_of::<Units>() == 32);

impl Units {
    /// Items were renumbered.
    pub fn forget(&mut self) {
        self.left = 0;
    }
    #[inline]
    fn bit(&self, u: usize) -> u64 {
        if u == self.count as usize { !0 << u } else { 1 << u }
    }
    /// The start of line `u`, below everything for the last.
    #[inline]
    fn start(&self, mouths: &[u16], u: usize) -> i32 {
        if u < self.count as usize { mouths[self.from as usize + u] as i32 } else { -1 }
    }
    /// The line that has position `p`.
    #[inline]
    fn index(&self, mouths: &[u16], p: i32) -> usize {
        if p > self.first as i32 {
            0
        } else if p <= self.last as i32 {
            self.count as usize
        } else {
            let run = &mouths[self.from as usize + 1..];
            1 + run.iter().take_while(|c| p <= **c as i32).count()
        }
    }
}

/// `m` is all lines from some one to the last.
#[inline]
fn is_rear(m: u64) -> bool {
    m != 0 && m == !0 << m.trailing_zeros()
}

/// `m` is some lines in a row and not the last.
#[inline]
fn is_run(m: u64) -> bool {
    let up = m.wrapping_add(m & m.wrapping_neg());
    m != 0 && m >> 63 == 0 && m & up == 0
}

impl BeltNet {
    #[inline]
    fn front_pos(&self, id: u32) -> i32 {
        let s = &self.segs[id as usize];
        s.len as i32 - s.g0 as i32
    }
    /// The bits of the line at position `p`.
    #[inline]
    pub(crate) fn line_bit(&self, id: u32, p: i32) -> u64 {
        let u = &self.units[id as usize];
        u.bit(u.index(&self.mouths, p))
    }
    /// Where the line that has position `p` ends, seen from the start of `id`; one
    /// that goes on in the next segment ends past this one.
    pub(crate) fn line_end(&self, id: u32, p: i32) -> i32 {
        let s = &self.segs[id as usize];
        if s.joint & MOUTHS != 0 {
            let u = &self.units[id as usize];
            let i = u.index(&self.mouths, p);
            if i > 0 {
                return u.start(&self.mouths, i - 1);
            }
        }
        s.len as i32 + if s.joint & SOFT_DOWN != 0 { LONG } else { 0 }
    }
    /// The start of the first line below `p` that does not reach down to the
    /// segment's own start, else far below.
    pub(crate) fn start_before(&self, id: u32, p: i32) -> i32 {
        let u = &self.units[id as usize];
        match u.index(&self.mouths, p) {
            i if i < u.count as usize => u.start(&self.mouths, i),
            _ => -LONG,
        }
    }
    /// Notes where the lines of a new segment start, front first.
    pub(crate) fn set_mouths(&mut self, id: u32, starts: &[u16]) {
        let u = &mut self.units[id as usize];
        self.stale_mouths += u.count as u32;
        *u = Units { at: u32::MAX, from: self.mouths.len() as u32, count: starts.len() as u8, ..Units::default() };
        if let [first, .., last] | [first @ last] = starts {
            (u.first, u.last) = (*first, *last);
        }
        self.mouths.extend_from_slice(starts);
    }
    pub(crate) fn pack_mouths(&mut self) {
        if self.stale_mouths as usize > self.mouths.len() / 2 {
            let old = core::mem::take(&mut self.mouths);
            for u in self.units.iter_mut().filter(|u| u.count > 0) {
                let from = u.from as usize;
                u.from = self.mouths.len() as u32;
                self.mouths.extend_from_slice(&old[from..from + u.count as usize]);
            }
            self.stale_mouths = 0;
        }
    }

    /// The lines of `id` that are active in the next tick, or, if it has not
    /// stepped yet, in this one.
    #[inline]
    pub(crate) fn active(&self, id: u32) -> u64 {
        let s = &self.segs[id as usize];
        if !self.is_awake(s.slot) {
            0
        } else if s.joint & FIRST != 0 {
            1
        } else if s.flags & UNEVEN != 0 {
            self.units[id as usize].act
        } else {
            !0
        }
    }
    /// Is what stands at `p` active?
    pub(crate) fn is_active_at(&self, id: u32, p: i32) -> bool {
        let s = &self.segs[id as usize];
        self.is_awake(s.slot) && (s.flags & UNEVEN == 0 || self.active(id) & self.line_bit(id, p) != 0)
    }
    /// The lines of `id` that had their turn or get it in the first round.
    #[inline]
    pub(crate) fn turn(&self, id: u32) -> u64 {
        let (s, u) = (&self.segs[id as usize], &self.units[id as usize]);
        if u.at == self.now as u32 {
            u.turn
        } else if !Self::has(&self.was, s) || s.joint & FIRST != 0 {
            0
        } else if s.flags & UNEVEN != 0 {
            u.act
        } else {
            !0
        }
    }
    /// Keeps `turn` while `act` changes.
    #[inline]
    fn open(&mut self, id: u32) {
        if self.units[id as usize].at != self.now as u32 {
            let turn = self.turn(id);
            let u = &mut self.units[id as usize];
            (u.turn, u.at, u.left) = (turn, self.now as u32, 0);
        }
    }

    /// Exactly these lines are active. With none the segment is still awake.
    pub(crate) fn set_active(&mut self, id: u32, act: u64) {
        self.units[id as usize].act = act;
        let s = &mut self.segs[id as usize];
        s.flags = s.flags & !UNEVEN | if act == !0 { 0 } else { UNEVEN };
        s.joint &= !FIRST;
        let slot = s.slot;
        self.wake_slot(slot);
    }
    pub(crate) fn rest(&mut self, id: u32) {
        let s = &mut self.segs[id as usize];
        s.flags &= !UNEVEN;
        let slot = s.slot;
        self.sleep_slot(slot);
    }

    /// `hit` for a segment of several lines that is not active all over.
    pub(crate) fn hit_line(&mut self, id: u32, p: i32) {
        let bit = self.line_bit(id, p);
        self.open(id);
        self.units[id as usize].turn |= bit;
        self.set_active(id, self.active(id) | bit);
    }

    /// `give_turn` for the foremost line of several.
    pub(crate) fn give_line(&mut self, id: u32, slot: u32) {
        let s = &mut self.segs[id as usize];
        let (w, bit) = (slot as usize >> 6, 1u64 << (slot & 63));
        if (self.awake[w] | self.was[w]) & bit == 0 {
            // All of it slept so far. These are the usual cases.
            if !self.second && slot > self.at && s.kind() == SPLIT {
                s.flags |= UNEVEN;
                s.joint |= FIRST;
                self.awake[w] |= bit;
                return;
            }
            if s.joint & (SOFT_DOWN | SOFT_UP) == 0 {
                return self.let_in(slot);
            }
        }
        if self.active(id) & 1 != 0 {
            return;
        }
        self.open(id);
        if self.units[id as usize].turn & 1 != 0 {
            self.late.push(id);
            return;
        }
        if !self.second {
            let ahead = slot > self.at;
            let splits = ahead && self.segs[id as usize].kind() == SPLIT;
            if splits || self.is_ahead_active(id) {
                if !splits {
                    self.units[id as usize].turn |= 1;
                }
                if ahead {
                    self.set_active(id, self.active(id) | 1);
                } else {
                    self.late.push(id);
                }
                return;
            }
        }
        self.let_in(slot);
    }

    /// `stir` for a segment of several lines.
    pub(crate) fn stir_line(&mut self, id: u32, sure: bool) {
        let p = self.front_pos(id);
        if self.is_active_at(id, p) {
            return;
        }
        if sure {
            return self.hit_line(id, p);
        }
        self.doubt(id);
    }
    /// Its lines may be able to move when the next tick starts.
    pub(crate) fn doubt(&mut self, id: u32) {
        if !self.is_awake(self.segs[id as usize].slot) {
            self.set_active(id, 0);
        }
        self.segs[id as usize].flags |= DOUBT;
        self.doubts.push(id);
    }
    /// Settles that, see `settle_doubts`.
    pub(crate) fn settle_lines(&mut self, id: u32) {
        let act = self.active(id) | self.able(id);
        self.segs[id as usize].joint &= !LOOSE;
        if act == 0 {
            self.rest(id);
        } else {
            self.set_active(id, act);
        }
        if self.segs[id as usize].n > 0 && act & self.line_bit(id, self.front_pos(id)) == 0 {
            self.await_room(id);
        }
    }

    /// The lines of `id` that can move as things stand.
    pub(crate) fn able(&self, id: u32) -> u64 {
        let s = &self.segs[id as usize];
        if s.n == 0 {
            return 0;
        }
        let front = if self.can_lead(id) { self.line_bit(id, self.front_pos(id)) } else { 0 };
        front | if s.flags & (TIGHT | HELD) != 0 || s.joint & LOOSE != 0 { self.apart(id) } else { 0 }
    }
    /// Those with room between two items, where that is not a given.
    #[cold]
    fn apart(&self, id: u32) -> u64 {
        let s = &self.segs[id as usize];
        let len = s.len as i32;
        let (mut line, mut wall) = (self.cold[id as usize].last, 0);
        let mut ahead = s.g0 as i32;
        let mut able = 0;
        for k in 1..s.n as usize {
            let old = ahead + self.ring[s.at(k)].gap as i32;
            let mut l = &self.lines[line as usize];
            while len - old <= l.off as i32 && l.up != NONE {
                if l.flags & L_HOLD != 0 {
                    wall = len - l.off as i32;
                }
                line = l.up;
                l = &self.lines[line as usize];
            }
            if l.flags & L_HOLD == 0 && old > (ahead + SPACING).max(wall) {
                able |= if s.joint & MOUTHS != 0 { self.line_bit(id, len - old) } else { !0 };
            }
            ahead = old;
        }
        able
    }

    /// A machine took the item at `p` out of `id`: wakes that line and what waits
    /// right behind it, looking through empty ones.
    pub(crate) fn took_from(&mut self, id: u32, p: i32) {
        self.hit(id, p);
        self.stir_from(id, self.units[id as usize].index(&self.mouths, p));
    }
    /// What waits right behind line `i` of `id` is active in the next tick.
    pub(crate) fn stir_from(&mut self, id: u32, i: usize) {
        let s = &self.segs[id as usize];
        let start = self.units[id as usize].start(&self.mouths, i);
        if s.n > 0 && s.back as i32 <= start {
            let next = self.around(id, start + 1).behind;
            self.hit(id, next.unwrap_or(s.back as i32));
            self.stir_feeders(id, false);
        } else {
            self.stir_behind(id, start < 0);
        }
    }

    /// Is the first line of `cur`, which has several, one of those in `lines`
    /// and not just empty?
    fn holds_front(&self, cur: u32, lines: u64) -> bool {
        lines & 1 != 0 && self.segs[cur as usize].n > 0 && self.front_pos(cur) > self.units[cur as usize].first as i32
    }
    /// The quick answer to the next two, without looking at another segment.
    #[inline]
    fn rests_behind(&self, id: u32) -> bool {
        let s = &self.segs[id as usize];
        let (w, bit) = ((s.slot + 1) as usize >> 6, 1u64 << ((s.slot + 1) & 63));
        s.joint & SOFT_UP == 0 || s.joint & NEAR != 0 && (self.was[w] | self.awake[w]) & bit == 0
    }
    /// In the first round: is the line that `id` ends with, or is all of, active
    /// by way of the segments behind?
    pub(crate) fn is_behind_active(&self, id: u32) -> bool {
        if self.rests_behind(id) {
            return false;
        }
        let mut cur = id;
        while self.segs[cur as usize].joint & SOFT_UP != 0 {
            cur = self.cold[cur as usize].prev;
            let s = &self.segs[cur as usize];
            if s.joint & MOUTHS != 0 {
                return self.holds_front(cur, self.turn(cur));
            }
            if Self::has(&self.was, s) {
                return true;
            }
        }
        false
    }
    /// The same for the line it starts with and the segments ahead.
    pub(crate) fn is_ahead_active(&self, id: u32) -> bool {
        let mut s = &self.segs[id as usize];
        while s.joint & SOFT_DOWN != 0 {
            let next = s.next;
            s = &self.segs[next as usize];
            if s.joint & MOUTHS != 0 {
                return (self.turn(next) | self.active(next)) >> 63 != 0;
            }
            if Self::has(&self.was, s) || Self::has(&self.awake, s) {
                return true;
            }
            if s.n > 0 {
                break;
            }
        }
        false
    }
    /// In the second round: has that line had its turn, behind or ahead?
    pub(crate) fn is_behind_done(&self, id: u32) -> bool {
        if self.rests_behind(id) {
            return false;
        }
        let mut cur = id;
        while self.segs[cur as usize].joint & SOFT_UP != 0 {
            cur = self.cold[cur as usize].prev;
            let s = &self.segs[cur as usize];
            if s.joint & MOUTHS != 0 {
                return self.holds_front(cur, self.turn(cur) | self.active(cur));
            }
            if Self::has(&self.was, s) || Self::has(&self.awake, s) {
                return true;
            }
        }
        false
    }
    pub(crate) fn is_ahead_done(&self, id: u32) -> bool {
        let mut s = &self.segs[id as usize];
        while s.joint & SOFT_DOWN != 0 {
            let next = s.next;
            s = &self.segs[next as usize];
            if s.joint & MOUTHS != 0 {
                return self.turn(next) >> 63 != 0;
            }
            if Self::has(&self.was, s) {
                return true;
            }
            if s.n > 0 {
                break; // it has just moved, having asked the same
            }
        }
        false
    }

    /// The front of a segment that was active all over stood while item `k` and
    /// all behind it moved: from here on only the lines these are on are.
    pub(crate) fn part(&mut self, id: u32, k: usize) {
        let p = self.mover_pos(id, k);
        let u = &self.units[id as usize];
        if p <= u.first as i32 {
            let act = !0 << u.index(&self.mouths, p);
            self.open(id);
            self.set_active(id, act);
            self.await_room(id);
        }
    }
    /// Where item `k` stands, the first behind the front that is not right
    /// behind the one ahead, or was not before it moved.
    #[inline]
    fn mover_pos(&self, id: u32, k: usize) -> i32 {
        let s = &self.segs[id as usize];
        self.front_pos(id) - (k as i32 - 1) * SPACING - self.ring[s.at(k)].gap as i32
    }

    /// The turn of an uneven segment, in either round.
    pub(crate) fn step_lines(&mut self, id: u32) {
        let i = id as usize;
        if self.segs[i].joint & FIRST != 0 && self.segs[i].flags & (TIGHT | HELD) == 0 {
            // Often another lane was quicker.
            let (g0, (front, popped)) = (self.segs[i].g0 as i32, self.lead(id));
            if front == g0 && !popped {
                self.segs[i].joint &= !FIRST;
                self.rest(id);
                return self.await_room(id);
            }
            self.open(id);
            self.segs[i].joint &= !FIRST;
            if self.segs[i].joint & SOFT_UP != 0 && self.is_behind_active(id) {
                let last = !0 << self.units[i].count;
                self.units[i].turn |= last;
                return self.follow(id, front, popped, 1 | last);
            }
            return self.go_ahead(id, front, popped, 1);
        }
        self.open(id);
        let first = self.active(id);
        let s = &mut self.segs[i];
        s.joint &= !FIRST;
        let (joint, plain) = (s.joint, s.flags & (TIGHT | HELD) == 0);
        if s.n == 0 {
            s.flags &= !HAS_LOG;
            return self.rest(id);
        }
        let u = &mut self.units[i];
        u.act = first;
        let (act, last) = (first, !0 << u.count);
        let who = if self.second {
            let mut done = u.turn | act;
            if joint & SOFT_DOWN != 0 && done & 1 == 0 && self.is_ahead_done(id) {
                self.units[i].turn |= 1;
                done |= 1;
                self.late.push(id);
            }
            if joint & SOFT_UP != 0 && done >> 63 == 0 && self.is_behind_done(id) {
                self.units[i].turn |= last;
                done |= last;
            }
            if done == 0 && plain {
                // All of it slept and nothing has come in: one step for all.
                self.segs[i].flags &= !UNEVEN;
                return self.step_whole(id);
            }
            !done
        } else {
            s.flags &= !HAS_LOG;
            (s.m0, s.tv) = (0, 0);
            if plain && act & 1 == 0 && (s.g0 as i32) < LONG && is_rear(act) {
                return self.close_up(id);
            }
            if joint & SOFT_UP != 0 && act >> 63 == 0 && self.is_behind_active(id) {
                self.units[i].turn |= last;
                act | last
            } else {
                act
            }
        };
        let leads = who & self.line_bit(id, self.front_pos(id)) != 0;
        let (front, popped) = if leads { self.lead(id) } else { (self.segs[i].g0 as i32, false) };
        if plain && self.second {
            if leads && is_rear(!who) {
                return self.set_off(id, front, popped, !who);
            }
            if !leads && is_rear(who) && self.units[i].left > 0 {
                return self.catch_up(id, who);
            }
        } else if plain && is_run(who) {
            return self.go_ahead(id, front, popped, who);
        }
        self.follow(id, front, popped, who);
    }

    /// First round, the front and some lines behind it asleep, all others
    /// active: these close up.
    fn close_up(&mut self, id: u32) {
        let s = &self.segs[id as usize];
        let (speed, n) = (s.speed as i32, s.n as usize);
        let (left, k) = if n > 1 { self.absorb(id, speed, false, n) } else { (speed, 0) };
        if left == speed {
            self.rest(id);
            return self.await_room(id);
        }
        let s = &mut self.segs[id as usize];
        s.tv = (speed - left) as u8;
        s.back += (speed - left) as u16;
        let wake = s.flags & (WAITED | HAS_WAITERS) != 0;
        let act = !0 << self.units[id as usize].index(&self.mouths, self.mover_pos(id, k));
        self.set_active(id, act);
        if wake {
            self.wake_feeders(id);
            self.mark_dirty(id);
        }
    }

    /// Second round, the front let go, `done` the lines behind that had their
    /// turn: what stands between moves as one, by as much as the front.
    fn set_off(&mut self, id: u32, front: i32, popped: bool, done: u64) {
        let i = id as usize;
        let s = &self.segs[i];
        let (n, g0, at) = (s.n as usize, s.g0 as i32, self.front_pos(id));
        let moved = g0 - front;
        let mut act = self.units[i].act;
        if moved == 0 && !popped {
            if act == 0 {
                self.rest(id);
            }
            return self.await_room(id);
        }
        // The first item on one of the lines `done`. Up to there all stand
        // `SPACING` apart, or they would not have been asleep.
        let u = done.trailing_zeros() as usize;
        let end = self.units[i].start(&self.mouths, u - 1);
        let most = (((at - end + SPACING - 1) / SPACING) as usize).min(n);
        let mut j = (s.fs as usize).min(most);
        while j < most && self.ring[s.at(j)].gap as i32 == SPACING {
            j += 1;
        }
        act |= (1 << u) - 1;
        if popped {
            self.shift_log(id, 1, -1);
        }
        let all = j == n;
        if all {
            let s = &mut self.segs[i];
            s.tv += moved as u8;
            s.back = (s.back as i32 + moved) as u16;
        } else {
            act |= self.line_bit(id, self.mover_pos(id, j)); // late, it has room now
            let k = self.segs[i].at(j);
            self.ring[k].gap += moved as u16;
            self.log_change(id, j - popped as usize, -moved);
        }
        self.segs[i].m0 += moved as u8;
        self.segs[i].fs = j.max(1) as u16;
        self.put_front(id, front, popped);
        self.set_active(id, act);
        if all || self.cold[i].feed_n > 1 {
            self.wake_feeders(id);
        }
        self.mark_dirty(id);
    }

    /// The front item now stands at `front`, or is gone and the next one is it.
    fn put_front(&mut self, id: u32, front: i32, popped: bool) {
        let s = &mut self.segs[id as usize];
        if !popped {
            s.g0 = front as u16;
            return;
        }
        s.head = if s.head as usize + 1 == s.cap() { 0 } else { s.head + 1 };
        s.n -= 1;
        s.fs = (s.fs - 1).max(1);
        if s.n > 0 {
            s.g0 = (self.ring[s.at(0)].gap as i32 + front) as u16;
        } else {
            s.back = s.len;
        }
    }

    /// First round, `who`, lines in a row, active and all behind them asleep:
    /// these leave those behind standing, see `catch_up`.
    fn go_ahead(&mut self, id: u32, front: i32, popped: bool, who: u64) {
        let i = id as usize;
        let s = &self.segs[i];
        let (n, speed, back) = (s.n as usize, s.speed as i32, s.back as i32);
        // The first item behind the lines `who`. From there on all stand
        // `SPACING` apart, or they would not have been asleep.
        let end = self.units[i].start(&self.mouths, 63 - who.leading_zeros() as usize);
        let j = if back <= end { n.saturating_sub(((end - back) / SPACING) as usize + 1) } else { n };
        let m0 = s.g0 as i32 - front;
        let (mut left, mut mover) = (speed - m0, 0);
        if left > 0 && j > 1 {
            (left, mover) = self.absorb(id, left, popped, j);
        }
        let moved = speed - left;
        if moved == 0 || j == 0 {
            self.rest(id);
            return self.await_room(id);
        }
        let act = if m0 > 0 {
            who | if popped { 0 } else { self.line_bit(id, self.segs[i].len as i32 - front) }
        } else {
            let first = self.units[i].index(&self.mouths, self.mover_pos(id, mover));
            !0 << first & !0 >> who.leading_zeros()
        };
        self.segs[i].m0 = m0 as u8;
        self.segs[i].fs = self.segs[i].fs.min(j as u16).max(1);
        if j < n {
            let k = self.segs[i].at(j);
            self.ring[k].gap += moved as u16;
            self.log_change(id, j - popped as usize, -moved);
            self.units[i].left = (j - popped as usize) as u16;
            self.let_in(self.segs[i].slot);
        } else {
            let s = &mut self.segs[i];
            s.tv = moved as u8;
            s.back = (back + moved) as u16;
        }
        self.put_front(id, front, popped);
        self.set_active(id, act);
        if m0 == 0 {
            self.await_room(id);
        }
        if j == n || self.cold[i].feed_n > 1 {
            self.wake_feeders(id);
        }
        self.mark_dirty(id);
    }
    /// Second round, all lines behind the item left standing slept, and nothing
    /// came in: they close up as one.
    fn catch_up(&mut self, id: u32, who: u64) {
        let i = id as usize;
        let j = self.units[i].left as usize;
        let k = self.segs[i].at(j);
        let moved = (self.ring[k].gap as i32 - SPACING).min(self.segs[i].speed as i32);
        self.ring[k].gap -= moved as u16;
        self.log_change(id, j, moved);
        let s = &mut self.segs[i];
        s.tv += moved as u8;
        s.back += moved as u16;
        self.set_active(id, self.units[i].act | who | who >> 1);
        self.wake_feeders(id);
        self.mark_dirty(id);
    }

    /// What `follow` found in a segment of several lines: those that moved, that
    /// hold items, and that did not get a turn but could move now.
    pub(crate) fn followed(&mut self, id: u32, went: u64, filled: u64, loose: u64) {
        self.open(id);
        let mut act = went;
        if self.second {
            act |= self.active(id) | loose;
        } else if loose != 0 {
            let slot = self.segs[id as usize].slot;
            self.let_in(slot);
        }
        if act == 0 {
            self.rest(id);
            return self.await_room(id);
        }
        self.set_active(id, if act | !filled == !0 { !0 } else { act });
        let foremost = filled & filled.wrapping_neg();
        if act & foremost == 0 && filled != 0 {
            self.await_room(id);
        }
    }
}

/// Goes along positions from the front of a segment to its start.
pub(crate) struct Along {
    id: u32,
    line: usize,
    /// Of the line it has come to: its start and bits.
    start: i32,
    bits: u64,
}

impl Along {
    pub fn new(net: &BeltNet, id: u32) -> Self {
        let u = &net.units[id as usize];
        Along { id, line: 0, start: if u.count > 0 { u.first as i32 } else { -1 }, bits: u.bit(0) }
    }
    /// The bits of the line at `p`, which is no further on than the last asked.
    #[inline(always)]
    pub fn bit(&mut self, net: &BeltNet, p: i32) -> u64 {
        while p <= self.start {
            let u = &net.units[self.id as usize];
            self.line += 1;
            (self.start, self.bits) = (u.start(&net.mouths, self.line), u.bit(self.line));
        }
        self.bits
    }
}
