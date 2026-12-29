//! Item access for machines, waiters, and the renderer's view.

use crate::geom::{DEAD_END_INSET, SPLITTER_ENTRY};
use crate::net::*;
use crate::{BeltNet, LineId, Loc, Payload, SegId, SPACING};

/// An item found by [`BeltNet::peek`]. `index` counts from the segment's front
/// and is valid until the segment changes.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Hit {
    pub index: u32,
    pub pos: i32,
    pub payload: Payload,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct LaneItem {
    pub index: u32,
    pub pos: i32,
    pub payload: Payload,
    /// Units moved in the last tick.
    pub velocity: i32,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum WaitKind {
    /// An item is somewhere in `[lo, hi]`.
    Item { lo: i32, hi: i32 },
    /// An item could be inserted at the position.
    Space { pos: i32 },
    /// An item that was at or behind the position has gone past it. Never
    /// holds when asked, so `wait` always registers. For a machine that has
    /// seen what lies in its window and wants none of it. May also fire when an
    /// item joins from the side nearby.
    Moved { pos: i32 },
    /// `drop_near` the position with that floor would succeed.
    Gap { pos: i32, floor: i32 },
}

pub(crate) const W_ITEM: u8 = 0;
pub(crate) const W_SPACE: u8 = 1;
pub(crate) const W_MOVED: u8 = 2;
pub(crate) const W_GAP: u8 = 3;

#[derive(Clone, Debug)]
pub(crate) struct Waiter {
    pub next: u32,
    pub token: u32,
    /// The segment asked about. The waiter is listed at the segment holding
    /// whatever blocks it, which may be a neighbour.
    pub seg: u32,
    pub lo: u16,
    pub hi: u16,
    /// One of `W_*`. For `W_MOVED`, `hi` is the position and `lo` where the
    /// nearest item at or behind it stood when last looked at.
    pub kind: u8,
    /// Tick before which the condition cannot come true by belt motion alone.
    pub check: u64,
}

/// `Waiter::lo` of a `W_MOVED` waiter with nothing behind it yet.
const NOBODY: u16 = u16::MAX;

/// Furthest from the start of a lane that an item from upstream or out of a
/// splitter appears.
const NEWCOMER: i32 = crate::MAX_SPEED as i32 + SPLITTER_ENTRY;

/// How far before its drop point a machine may leave an item that has to line
/// up. Measured: 61 is done, 63 is not.
const DROP_BACK: i32 = 61;

pub(crate) struct Around {
    /// Number of items at or ahead of the position.
    pub k: usize,
    pub ahead: Option<i32>,
    pub behind: Option<i32>,
}

impl BeltNet {
    /// The items on both sides of `p`; one exactly at `p` counts as ahead.
    pub(crate) fn around(&self, id: u32, p: i32) -> Around {
        let s = &self.segs[id as usize];
        let n = s.n as usize;
        if n == 0 {
            return Around { k: 0, ahead: None, behind: None };
        }
        let (front, back) = (s.len as i32 - s.g0 as i32, s.back as i32);
        if p <= back {
            return Around { k: n, ahead: Some(back), behind: None };
        }
        if p > front {
            return Around { k: 0, ahead: None, behind: Some(front) };
        }
        let (mut i, mut pos) = (0, front);
        if s.flags & TIGHT == 0 {
            // The first `fs` items stand `SPACING` apart: skip along them.
            i = ((front - p) / SPACING).min(s.fs as i32 - 1) as usize;
            pos -= i as i32 * SPACING;
        }
        if p - back < pos - p {
            let (mut i, mut pos) = (n - 1, back);
            loop {
                let ahead = pos + self.ring[s.at(i)].gap as i32;
                if ahead >= p {
                    return Around { k: i, ahead: Some(ahead), behind: Some(pos) };
                }
                (i, pos) = (i - 1, ahead);
            }
        }
        loop {
            let behind = pos - self.ring[s.at(i + 1)].gap as i32;
            if behind < p {
                return Around { k: i + 1, ahead: Some(pos), behind: Some(behind) };
            }
            (i, pos) = (i + 1, behind);
        }
    }

    /// Distance from the end of `id` to the nearest item beyond, at most
    /// roughly `LONG`, and the segment holding it. Unlike the tick's
    /// `clearance` this also sees across cuts and into their hands. `SPACING`
    /// if an item has to stop at the end anyway.
    pub(crate) fn beyond(&self, id: u32) -> (i32, u32) {
        let (mut acc, mut cur) = (0, id);
        let mut most = i32::MAX;
        loop {
            let s = &self.segs[cur as usize];
            let next = match s.kind() {
                START => s.next,
                HAND => {
                    let c = &self.cuts[s.next as usize];
                    if c.occupied {
                        return (acc.min(most), cur);
                    }
                    most = most.min(acc + SPACING);
                    if c.side {
                        return (most, cur);
                    }
                    c.tgt
                }
                SPLIT => {
                    let l = &self.lanes[s.next as usize];
                    let held = l.cut && l.occupied[s.entry as usize];
                    return (most.min(acc + if held { 0 } else { SPACING }), cur);
                }
                DEAD => return (most.min(acc + SPACING - DEAD_END_INSET), cur),
                _ => return (most.min(acc + SPACING), cur),
            };
            let t = &self.segs[next as usize];
            if t.flags & HELD != 0 {
                // Items stop where the held line begins.
                most = most.min(acc + self.held_from(next) + SPACING);
            }
            acc += t.back as i32; // the length if empty
            if t.n > 0 || acc >= LONG {
                return (acc.min(most), next);
            }
            cur = next;
        }
    }

    /// The furthest position in `[lo, hi]` an item can take without passing or
    /// crowding the item ahead of `lo`, provided the one behind keeps its
    /// distance too. Otherwise the segment holding the blocker.
    pub(crate) fn fit(&self, id: u32, lo: i32, hi: i32) -> Result<i32, u32> {
        self.fit_in(id, lo, hi, &self.around(id, lo))
    }

    /// `fit` with the neighbours of `lo` already looked up.
    fn fit_in(&self, id: u32, lo: i32, hi: i32, a: &Around) -> Result<i32, u32> {
        let (ahead, holder) = match a.ahead {
            Some(p) => (p, id),
            None => {
                let (d, holder) = self.beyond(id);
                (self.segs[id as usize].len as i32 + d, holder)
            }
        };
        let p = hi.min(ahead - SPACING);
        if p < lo {
            return Err(holder);
        }
        if let Some(b) = a.behind {
            return if p - b < SPACING { Err(id) } else { Ok(p) };
        }
        // Items still upstream of this segment.
        let (mut dist, mut cur) = (p, id);
        while dist < SPACING {
            let prev = self.cold[cur as usize].prev;
            if prev == NONE {
                break;
            }
            let src = if prev & TAG_CUT != 0 {
                let c = &self.cuts[(prev & IDX) as usize];
                if c.occupied {
                    return Err(cur);
                }
                c.src
            } else {
                prev
            };
            let u = &self.segs[src as usize];
            if u.n > 0 {
                if dist + (u.g0 as i32) < SPACING {
                    return Err(src);
                }
                break;
            }
            dist += u.len as i32;
            cur = src;
        }
        Ok(p)
    }

    /// The item in `[lo, hi]` nearest the segment's end.
    pub fn peek(&self, seg: SegId, lo: i32, hi: i32) -> Option<Hit> {
        let it = self.items(seg, lo, hi).next()?;
        Some(Hit { index: it.index, pos: it.pos, payload: it.payload })
    }

    /// Items in `[lo, hi]`, front first.
    pub fn items(&self, seg: SegId, lo: i32, hi: i32) -> impl Iterator<Item = LaneItem> + '_ {
        let id = seg.0;
        let s = &self.segs[seg.idx()];
        let a = self.around(id, hi.min(s.len as i32) + 1);
        let mut i = a.k;
        let mut next = a.behind;
        let mut velocity = self.velocity_before(id, i);
        core::iter::from_fn(move || {
            let pos = next.filter(|p| *p >= lo)?;
            velocity += self.velocity_step(id, i);
            let payload = Payload(self.ring[s.at(i)].payload());
            let r = LaneItem { index: i as u32, pos, payload, velocity };
            i += 1;
            next = (i < s.n as usize).then(|| pos - self.ring[s.at(i)].gap as i32);
            Some(r)
        })
    }

    fn velocity_step(&self, id: u32, i: usize) -> i32 {
        if self.segs[id as usize].flags & HAS_LOG == 0 {
            return 0;
        }
        let (mut e, mut d) = (self.cold[id as usize].log_head, 0);
        while e != NONE {
            let l = self.log[e as usize];
            if l.idx as usize == i {
                d += l.d as i32;
            }
            e = l.next;
        }
        d
    }

    /// Units moved by the items just ahead of index `i`; for `i == 0`, what the
    /// front item's own steps are counted from.
    fn velocity_before(&self, id: u32, i: usize) -> i32 {
        let s = &self.segs[id as usize];
        let (mut e, mut v) = (if s.flags & HAS_LOG != 0 { self.cold[id as usize].log_head } else { NONE }, s.m0 as i32);
        while e != NONE {
            let l = self.log[e as usize];
            if (l.idx as usize) < i {
                v += l.d as i32;
            }
            e = l.next;
        }
        v
    }

    /// Items held between lanes at a cut in a cycle, with the line they left.
    /// They belong at that line's end. Rarely more than none.
    pub fn held_items(&self) -> impl Iterator<Item = (LineId, Payload)> + '_ {
        let cuts = self.cuts.iter().filter(|c| c.occupied && c.src != NONE).map(|c| (LineId(c.src_line), Payload(c.payload)));
        let lanes = self.lanes.iter().filter(|l| l.cut).flat_map(move |l| {
            (0..2).filter(|&i| l.occupied[i]).map(move |i| {
                (LineId(self.cold[l.ins[i] as usize].last), Payload(l.hand[i]))
            })
        });
        cuts.chain(lanes)
    }

    pub(crate) fn shift_log(&mut self, id: u32, from: usize, by: i32) {
        if self.segs[id as usize].flags & HAS_LOG == 0 {
            return;
        }
        let mut e = self.cold[id as usize].log_head;
        while e != NONE {
            let l = &mut self.log[e as usize];
            if l.idx as usize >= from {
                l.idx = (l.idx as i32 + by) as u16;
            }
            e = l.next;
        }
    }

    /// Fills the gap between the neighbours `a` of `p`. The caller has checked
    /// the room.
    pub(crate) fn insert_at(&mut self, id: u32, a: Around, p: i32, payload: u32, moved: i32) {
        let k = a.k;
        // Neighbouring velocities, to keep the renderer's record right.
        let vel = |net: &Self, i: usize| net.velocity_before(id, i + 1);
        let n = self.segs[id as usize].n as usize;
        if n == self.segs[id as usize].cap() {
            self.grow(id);
        }
        let ahead = if k > 0 { Some(vel(self, k - 1)) } else { None };
        let behind = if k < n { Some(vel(self, k)) } else { None };
        let s = &mut self.segs[id as usize];
        let cap = s.cap();
        if k < n - k {
            s.head = if s.head == 0 { cap as u16 - 1 } else { s.head - 1 };
            let s = &self.segs[id as usize];
            for i in 0..k {
                let (to, from) = (s.at(i), s.at(i + 1));
                self.ring[to] = self.ring[from];
            }
        } else {
            let s = &self.segs[id as usize];
            for i in (k..n).rev() {
                let (to, from) = (s.at(i + 1), s.at(i));
                self.ring[to] = self.ring[from];
            }
        }
        self.shift_log(id, k, 1);
        let s = &mut self.segs[id as usize];
        s.n += 1;
        s.fs = s.fs.min(k as u16).max(1);
        let gap = (a.ahead.unwrap_or(s.len as i32) - p) as u16;
        if k == 0 {
            s.g0 = gap;
        }
        if a.behind.is_none() {
            s.back = p as u16;
        }
        if (k > 0 && (gap as i32) < SPACING) || a.behind.is_some_and(|b| p - b < SPACING) {
            s.flags |= TIGHT;
        }
        let (at, after) = (s.at(k), s.at((k + 1) % cap));
        self.ring[at] = Slot::new(gap, payload);
        if let Some(b) = a.behind {
            self.ring[after].gap = (p - b) as u16;
        }
        // Record `moved` for this item only.
        match ahead {
            None => {
                let old = self.segs[id as usize].m0 as i32;
                self.segs[id as usize].m0 = moved as u8;
                if n > 0 && old != moved {
                    self.log_change(id, 1, old - moved);
                } else if n == 0 {
                    self.segs[id as usize].tv = moved as u8;
                }
            }
            Some(v) => {
                // An old step at `k` moved on to `k + 1`; bridge around it.
                if v != moved {
                    self.log_change(id, k, moved - v);
                    if behind.is_some() {
                        self.log_change(id, k + 1, v - moved);
                    }
                }
                if behind.is_none() {
                    self.segs[id as usize].tv = moved as u8;
                }
            }
        }
        self.hit(id, p);
        if self.segs[id as usize].joint & MOUTHS != 0 {
            self.units[id as usize].forget();
        }
        self.recheck_added(id, p);
        self.mark_dirty(id);
    }

    /// Puts an item on the lane if `SPACING` is free on both sides of `pos`,
    /// looking past the segment's ends as well. On a seamless joint (`pos == 0`)
    /// the item is stored at the end of the segment upstream.
    pub fn try_insert(&mut self, seg: SegId, pos: i32, payload: Payload) -> bool {
        let len = self.segs[seg.idx()].len as i32;
        if pos < 0 || pos > len {
            return false;
        }
        let a = self.around(seg.0, pos);
        if self.fit_in(seg.0, pos, pos, &a).is_err() {
            return false;
        }
        self.put_at(seg.0, a, pos, payload);
        true
    }

    /// Where a machine that drops at `pos` leaves an item, or the segment that
    /// holds whatever is in the way. The item already takes this tick's step, or
    /// lines up behind the item in front, at most `DROP_BACK` before `pos`.
    /// Whatever follows may be closer than `SPACING`, 3 is on record; it waits.
    /// A `floor` above 0 is the mouth of an underground belt that `pos` lies past:
    /// the item is left right there, without this tick's step, however near the
    /// next one in the tunnel is. Measured on recorded ticks.
    fn gap_near(&self, id: u32, pos: i32, floor: i32) -> Result<(u32, i32), u32> {
        if pos == 0 {
            // What stands on the joint belongs to the segment upstream.
            let prev = self.cold[id as usize].prev;
            if self.segs.get(prev as usize).is_some_and(|u| u.n > 0 && u.g0 == 0) {
                return Err(prev);
            }
        }
        if floor > 0 {
            // Past the mouth only what stands at the mouth itself is in the way.
            return if self.around(id, floor).ahead == Some(floor) { Err(id) } else { Ok((id, floor)) };
        }
        let a = self.around(id, pos);
        let s = &self.segs[id as usize];
        let len = s.len as i32;
        let (ahead, holder) = match a.ahead {
            Some(p) => (p, id),
            None => {
                let (d, holder) = self.beyond(id);
                (len + d, holder)
            }
        };
        // The step ends with the line, which is not where a segment does.
        let end = self.line_end(id, pos);
        let p = (pos + s.speed as i32).min(end).min(ahead - SPACING);
        let back = pos - DROP_BACK;
        if p < back {
            return Err(holder);
        }
        // Something behind is in the way only if it stands close up behind what is
        // ahead: that has to go on first, here and further down.
        if a.behind.is_some_and(|b| b >= p) {
            return Err(self.leader(id, holder));
        }
        if p > len {
            // Lines there may be shorter than the step.
            let (mut cur, mut p) = (s.next, p - len);
            loop {
                let (len, end) = (self.segs[cur as usize].len as i32, self.line_end(cur, 1));
                if p <= len || end <= len {
                    return Ok((cur, p.min(end)));
                }
                (cur, p) = (self.segs[cur as usize].next, p - len);
            }
        }
        if p >= 0 {
            return Ok((id, p));
        }
        // It ends up before the joint to the segment upstream.
        let c = &self.cold[id as usize];
        match self.segs.get(c.prev as usize) {
            Some(u) if c.feed_n == 1 && u.speed == s.speed && u.flags & HELD == 0 => {
                let q = u.len as i32 + p;
                let clear = q >= 0 && (u.n == 0 || u.len as i32 - (u.g0 as i32) < q);
                if clear { Ok((c.prev, q)) } else { Err(self.leader(c.prev, holder)) }
            }
            _ => Err(holder),
        }
    }

    /// The segment to watch for the front item of `id` to move on, when the next
    /// one ahead is in `holder`: up to a hand and to a held line it moves by
    /// itself, otherwise, or once it is held, that depends on what is ahead.
    fn leader(&self, id: u32, holder: u32) -> u32 {
        let s = &self.segs[id as usize];
        if s.flags & HELD != 0 && self.front_wall(id).is_some_and(|w| s.g0 as i32 <= w) {
            return holder;
        }
        // Which is nearer: where a held line starts, or `SPACING` before what is
        // ahead?
        let (mut cur, mut dist, mut wall) = (id, 0, FAR);
        while cur != holder {
            let s = &self.segs[cur as usize];
            if s.kind() != START {
                return id;
            }
            if cur != id {
                dist += s.len as i32;
            }
            cur = s.next;
            if self.segs[cur as usize].flags & HELD != 0 {
                wall = wall.min(dist + self.held_from(cur));
            }
        }
        let ahead = dist + self.segs[holder as usize].back as i32;
        if wall + SPACING <= ahead { id } else { holder }
    }

    /// Leaves an item near `pos`, as an arm or drill does. False if there is no
    /// room; wait for [`WaitKind::Gap`] then.
    pub fn drop_near(&mut self, seg: SegId, pos: i32, floor: i32, payload: Payload) -> bool {
        if pos < 0 || pos > self.segs[seg.idx()].len as i32 {
            return false;
        }
        let Ok((id, p)) = self.gap_near(seg.0, pos, floor) else { return false };
        let a = self.around(id, p);
        self.put_at(id, a, p, payload);
        true
    }

    /// Would [`BeltNet::drop_near`] find room now?
    pub fn has_gap(&self, seg: SegId, pos: i32, floor: i32) -> bool {
        self.gap_near(seg.0, pos, floor).is_ok()
    }

    fn put_at(&mut self, id: u32, mut a: Around, pos: i32, payload: Payload) {
        let (mut id, mut pos) = (id, pos);
        while pos == 0 && self.cold[id as usize].feed_n == 1 {
            // NONE and cut nodes both lie outside the segment range.
            let prev = self.cold[id as usize].prev;
            match self.segs.get(prev as usize) {
                Some(p) if p.speed == self.segs[id as usize].speed => {
                    (id, pos) = (prev, p.len as i32);
                    a = self.around(id, pos);
                }
                _ => break,
            }
        }
        self.insert_at(id, a, pos, payload.0, 0);
        self.crossed(NONE, id, payload.0);
        self.retrack(id);
    }

    /// The position nearest the end in `[lo, hi]` where `try_insert` succeeds.
    pub fn find_space(&self, seg: SegId, lo: i32, hi: i32) -> Option<i32> {
        let s = &self.segs[seg.idx()];
        let lo = lo.max(0);
        let mut p = hi.min(s.len as i32);
        while p >= lo {
            if self.fit(seg.0, p, p).is_ok() {
                return Some(p);
            }
            let a = self.around(seg.0, p);
            let ahead = a.ahead.unwrap_or_else(|| s.len as i32 + self.beyond(seg.0).0);
            if ahead - SPACING < p {
                p = ahead - SPACING;
            } else {
                p = a.behind? - SPACING;
            }
        }
        None
    }

    /// Where item `i` of `id` stands.
    fn pos_of(&self, id: u32, i: usize) -> i32 {
        let s = &self.segs[id as usize];
        let gap = |k: usize| self.ring[s.at(k)].gap as i32;
        if i > s.n as usize / 2 {
            return s.back as i32 + (i + 1..s.n as usize).map(gap).sum::<i32>();
        }
        s.len as i32 - s.g0 as i32 - (1..=i).map(gap).sum::<i32>()
    }

    /// Removes an item by its index from `peek` or `items`.
    pub fn take(&mut self, seg: SegId, index: u32) -> Option<Payload> {
        let (id, i) = (seg.0, index as usize);
        let s = &self.segs[seg.idx()];
        let n = s.n as usize;
        if i >= n {
            return None;
        }
        let payload = self.ring[s.at(i)].payload();
        let p = if s.flags & HAS_WAITERS != 0 || s.joint & MOUTHS != 0 { self.pos_of(id, i) } else { 0 };
        let gap = if i == 0 { s.g0 } else { self.ring[s.at(i)].gap };
        // Velocity of the new item at `i` must survive the merge of two steps.
        if i == 0 && n > 1 {
            let d = self.velocity_step(id, 0) + self.velocity_step(id, 1);
            self.drop_log(id, 0);
            self.drop_log(id, 1);
            let s = &mut self.segs[seg.idx()];
            s.m0 = (s.m0 as i32 + d) as u8;
            self.shift_log(id, 1, -1);
        } else {
            if i + 1 == n {
                let d = self.velocity_step(id, i);
                self.drop_log(id, i);
                let s = &mut self.segs[seg.idx()];
                s.tv = (s.tv as i32 - d) as u8;
            }
            self.shift_log(id, i + 1, -1);
        }
        if i + 1 < n {
            let s = &self.segs[seg.idx()];
            let k = s.at(i + 1);
            self.ring[k].gap += gap;
            if i == 0 {
                let g = self.ring[k].gap;
                self.segs[seg.idx()].g0 = g;
            }
        } else {
            self.segs[seg.idx()].back += gap;
        }
        if i < n - i {
            let s = &self.segs[seg.idx()];
            for j in (0..i).rev() {
                let (to, from) = (s.at(j + 1), s.at(j));
                self.ring[to] = self.ring[from];
            }
            let s = &mut self.segs[seg.idx()];
            s.head = if s.head as usize + 1 == s.cap() { 0 } else { s.head + 1 };
        } else {
            let s = &self.segs[seg.idx()];
            for j in i + 1..n {
                let (to, from) = (s.at(j - 1), s.at(j));
                self.ring[to] = self.ring[from];
            }
        }
        let s = &mut self.segs[seg.idx()];
        s.n -= 1;
        s.fs = s.fs.min(i as u16).max(1);
        if s.n == 0 {
            s.back = s.len;
        }
        // A hand wakes the line and what waits right behind it, whether that can
        // move yet or not. Side feeders just downstream may have been giving way
        // to the item.
        if self.segs[id as usize].joint & MOUTHS != 0 {
            self.took_from(id, p);
        } else {
            self.hit(id, p);
            self.stir_behind(id, true);
        }
        let (mut cur, mut reach) = (id, 0);
        while reach < LONG {
            let s = &self.segs[cur as usize];
            cur = match s.kind() {
                START => s.next,
                HAND if !self.cuts[s.next as usize].side => self.cuts[s.next as usize].tgt,
                _ => break,
            };
            self.stir_feeders(cur, false);
            reach += self.segs[cur as usize].len as i32;
        }
        self.crossed(id, NONE, payload);
        self.recheck_taken(id, p + gap as i32);
        if i == 0 && gap as i32 <= SPACING {
            self.recheck_ahead(id);
        }
        if self.segs[id as usize].flags & HELD != 0 {
            self.recheck_behind(id);
        }
        self.retrack(id);
        self.mark_dirty(id);
        Some(Payload(payload))
    }

    fn drop_log(&mut self, id: u32, idx: usize) {
        if self.segs[id as usize].flags & HAS_LOG == 0 {
            return;
        }
        let mut e = self.cold[id as usize].log_head;
        while e != NONE {
            let l = &mut self.log[e as usize];
            if l.idx as usize == idx {
                l.d = 0;
            }
            e = l.next;
        }
    }

    /// Ticks until the next item now behind `pos` reaches it, assuming nothing
    /// blocks it and nothing joins from the side; 0 if one is there. Follows
    /// straight feeders a little way. `None` if there is none or its lane is at
    /// a standstill: use [`BeltNet::wait`] then.
    pub fn next_arrival(&self, seg: SegId, pos: i32) -> Option<u32> {
        let s = &self.segs[seg.idx()];
        let a = self.around(seg.0, pos);
        if a.ahead == Some(pos) {
            return Some(0);
        }
        if s.flags & HELD != 0 {
            return None;
        }
        if let Some(b) = a.behind {
            return self.is_active_at(seg.0, b).then(|| ((pos - b + s.speed as i32 - 1) / s.speed as i32) as u32);
        }
        // Walk upstream to the first item, then replay its way down.
        let mut path = [0u32; 4];
        let (mut depth, mut cur) = (0, seg.0);
        while depth < path.len() {
            let mut prev = self.cold[cur as usize].prev;
            if prev == NONE {
                return None;
            }
            if prev & TAG_CUT != 0 {
                prev = self.cuts[(prev & IDX) as usize].src;
            }
            path[depth] = prev;
            depth += 1;
            let u = &self.segs[prev as usize];
            if u.flags & HELD != 0 {
                return None;
            }
            if u.n > 0 {
                if !self.is_active_at(prev, u.len as i32 - u.g0 as i32) {
                    return None;
                }
                let (mut ticks, mut at) = (0, u.len as i32 - u.g0 as i32);
                for &p in path[..depth].iter().rev() {
                    let q = &self.segs[p as usize];
                    let left = q.len as i32 - at;
                    if left < 0 {
                        at = -left;
                        continue;
                    }
                    let t = left / q.speed as i32 + 1;
                    ticks += t;
                    at = t * q.speed as i32 - left;
                }
                let speed = s.speed as i32;
                return Some((ticks + ((pos - at).max(0) + speed - 1) / speed) as u32);
            }
            cur = prev;
        }
        None
    }

    // ---- waiters ----

    /// Registers `token` to be returned once by a later `tick`, when the
    /// condition holds at the end of that tick. Returns false, registering
    /// nothing, if it holds already. Rebuilding the segment also returns the
    /// token. A wake is a hint: look again, and wait again if beaten to it.
    pub fn wait(&mut self, seg: SegId, kind: WaitKind, token: u32) -> bool {
        let len = self.segs[seg.idx()].len as i32;
        let (lo, hi, kind) = match kind {
            WaitKind::Item { lo, hi } => (lo, hi, W_ITEM),
            WaitKind::Space { pos } => (pos, pos, W_SPACE),
            WaitKind::Moved { pos } => (pos, pos, W_MOVED),
            WaitKind::Gap { pos, floor } => (pos, floor, W_GAP),
        };
        let (lo, hi) = (lo.clamp(0, len) as u16, hi.clamp(0, len) as u16);
        let mut w = Waiter { next: NONE, token, seg: seg.0, lo, hi, kind, check: 0 };
        let home = if kind == W_MOVED {
            self.track(&mut w);
            seg.0
        } else {
            let Some(home) = self.blocked(&mut w) else { return false };
            home
        };
        let i = match self.free_waiters.pop() {
            Some(i) => {
                self.waiters[i as usize] = w;
                i
            }
            None => {
                self.waiters.push(w);
                self.waiters.len() as u32 - 1
            }
        };
        self.enlist(home, i);
        true
    }

    /// Withdraws a waiter registered for `seg`. Not required: a stale token
    /// can also simply be ignored when it is returned.
    pub fn cancel_wait(&mut self, seg: SegId, token: u32) -> bool {
        for home in 0..self.segs.len() as u32 {
            // Nearly always listed at `seg` itself; try it first.
            let home = if home == 0 { seg.0 } else if home <= seg.0 { home - 1 } else { home };
            let (mut prev, mut i) = (NONE, self.cold[home as usize].wait_head);
            while i != NONE {
                let w = &self.waiters[i as usize];
                let next = w.next;
                if w.seg == seg.0 && w.token == token {
                    if prev == NONE {
                        self.cold[home as usize].wait_head = next;
                    } else {
                        self.waiters[prev as usize].next = next;
                    }
                    self.free_waiters.push(i);
                    if self.cold[home as usize].wait_head == NONE {
                        self.segs[home as usize].flags &= !HAS_WAITERS;
                    }
                    return true;
                }
                (prev, i) = (i, next);
            }
        }
        false
    }

    /// If the condition fails, updates `check` and returns the segment whose
    /// change could make it true.
    fn blocked(&self, w: &mut Waiter) -> Option<u32> {
        let s = &self.segs[w.seg as usize];
        let speed = s.speed as i32;
        if w.kind == W_MOVED {
            let pos = w.hi as i32;
            let a = self.around(w.seg, pos + 1);
            // An item now past the position that was not a tick ago.
            // Not only the nearest: another may have joined in between. One
            // from a faster lane upstream may be further on than `speed`.
            let crossed = self.items(SegId(w.seg), pos + 1, pos + crate::MAX_SPEED as i32).any(|i| i.pos - i.velocity <= pos);
            // Close to the end it may have left altogether: then the nearest
            // one behind did not stand where the tracked one was.
            let tracked = |b: i32| b - self.velocity_before(w.seg, a.k + 1) == w.lo as i32;
            let left = w.lo != NOBODY && pos + speed > s.len as i32 && !a.behind.is_some_and(tracked);
            if crossed || left {
                return None;
            }
            self.track(w);
            return Some(w.seg);
        }
        if w.kind == W_GAP {
            let pos = w.lo as i32;
            let home = self.gap_near(w.seg, pos, w.hi as i32).err()?;
            w.check = self.now + if home == w.seg && w.hi == 0 { self.gap_due(home, pos) } else { 1 };
            return Some(home);
        }
        if w.kind == W_SPACE {
            let pos = w.lo as i32;
            let home = self.fit(w.seg, pos, pos).err()?;
            w.check = self.now + 1;
            if home == w.seg {
                // The rearmost item in the way has to pass or leave first.
                let a = self.around(w.seg, pos);
                let rear = a.behind.filter(|b| pos - b < SPACING).or(a.ahead).unwrap_or(pos + SPACING);
                w.check = self.now + (((pos + SPACING).min(s.len as i32 + 1) - rear + speed - 1) / speed).max(1) as u64;
            }
            return Some(home);
        }
        let a = self.around(w.seg, w.hi as i32 + 1);
        if a.behind.is_some_and(|b| b >= w.lo as i32) {
            return None;
        }
        // Newcomers enter at most `NEWCOMER` from the start; side entries and
        // inserts reset `check`.
        let ticks = match a.behind {
            Some(b) => (w.lo as i32 - b + speed - 1) / speed,
            None => 1 + (w.lo as i32 - NEWCOMER).max(0) / speed,
        };
        w.check = self.now + ticks.max(1) as u64;
        Some(w.seg)
    }

    /// The number of ticks before which no place opens at `pos` by belt motion,
    /// given that something in `id` is in the way.
    ///
    /// Items close up stay close up as long as they are on one line: a place
    /// comes along from the next gap upstream, or from where a line starts, as
    /// that may be a tick late to follow.
    fn gap_due(&self, id: u32, pos: i32) -> u64 {
        let s = &self.segs[id as usize];
        if s.len as i32 - pos < SPACING || s.flags & HELD != 0 {
            return 1; // or beyond the end
        }
        // Nothing further back than this matters before the line starting there.
        let start = if s.joint & MOUTHS != 0 { self.start_before(id, pos + SPACING) + SPACING } else { 0 };
        let a = self.around(id, pos);
        let (Some(mut x), Some(mut i)) = (a.ahead, a.k.checked_sub(1)) else { return 1 };
        for _ in 0..8 {
            if x <= start || i + 1 == s.n as usize {
                break;
            }
            let gap = self.ring[s.at(i + 1)].gap as i32;
            if gap > SPACING {
                break;
            }
            (x, i) = (x - gap, i + 1);
        }
        Self::gap_ticks(s, pos, x.max(start))
    }

    /// Until what stands at `x` is far enough past `pos` to leave room there.
    #[inline]
    fn gap_ticks(s: &Seg, pos: i32, x: i32) -> u64 {
        let speed = s.speed as i32;
        ((pos - DROP_BACK + SPACING - x + speed - 1) / speed).max(1) as u64
    }

    /// Notes where the item stands that a `W_MOVED` waiter waits for, and the
    /// first tick at which it can be past the position.
    fn track(&self, w: &mut Waiter) {
        let s = &self.segs[w.seg as usize];
        let (pos, speed) = (w.hi as i32, s.speed as i32);
        let behind = self.around(w.seg, pos + 1).behind;
        w.lo = behind.map_or(NOBODY, |b| b as u16);
        let ticks = match behind {
            _ if pos + speed > s.len as i32 => 1, // follow it tick by tick
            Some(b) => (pos - b) / speed + 1,
            None => 1 + (pos + 1 - NEWCOMER).max(0) / speed,
        };
        w.check = self.now + ticks as u64;
    }

    /// A machine changed the lane between ticks: `W_MOVED` waiters may have
    /// another item to look out for.
    fn retrack(&mut self, id: u32) {
        let mut i = self.cold[id as usize].wait_head;
        while i != NONE {
            let next = self.waiters[i as usize].next;
            if self.waiters[i as usize].kind == W_MOVED {
                let mut w = self.waiters[i as usize].clone();
                self.track(&mut w);
                self.waiters[i as usize] = w;
            }
            i = next;
        }
    }

    fn enlist(&mut self, home: u32, i: u32) {
        self.segs[home as usize].flags |= HAS_WAITERS;
        self.waiters[i as usize].next = NONE;
        let c = &mut self.cold[home as usize];
        c.wait_due = c.wait_due.min(self.waiters[i as usize].check);
        let mut p = self.cold[home as usize].wait_head;
        if p == NONE {
            self.cold[home as usize].wait_head = i;
            return;
        }
        while self.waiters[p as usize].next != NONE {
            p = self.waiters[p as usize].next;
        }
        self.waiters[p as usize].next = i;
    }

    /// Something changed that no bound allows for.
    pub(crate) fn recheck(&mut self, id: u32) {
        self.hasten(id, |_, _, _| 0);
    }

    /// An item appeared at `p` other than by moving. That leaves no more room
    /// than before.
    pub(crate) fn recheck_added(&mut self, id: u32, p: i32) {
        self.hasten(id, |s, w, now| match w.kind {
            W_ITEM if p > w.hi as i32 => u64::MAX,
            W_ITEM => now + ((w.lo as i32 - p).max(0) / s.speed as i32) as u64,
            W_GAP | W_SPACE => u64::MAX,
            _ => 0,
        });
    }

    /// An item vanished that had stood right behind `x`.
    fn recheck_taken(&mut self, id: u32, x: i32) {
        self.hasten(id, |s, w, now| match w.kind {
            W_ITEM => u64::MAX,
            W_GAP if w.seg == id => now + Self::gap_ticks(s, w.lo as i32, x),
            _ => 0,
        });
    }

    /// Room came up at the end of `id`. Whoever waits for it is listed where the
    /// next item ahead is.
    pub(crate) fn recheck_ahead(&mut self, id: u32) {
        let holder = self.beyond(id).1;
        if holder != id {
            self.look_again(holder);
        }
    }

    /// Room came up in `id`, which is held or was: whoever waits for it may be
    /// listed where the next item behind is.
    pub(crate) fn recheck_behind(&mut self, id: u32) {
        let (mut cur, mut reach) = (id, 0);
        while reach < LONG {
            cur = self.cold[cur as usize].prev;
            let Some(s) = self.segs.get(cur as usize) else { break }; // none, or a cut
            reach += s.len as i32;
            self.look_again(cur);
        }
    }

    fn look_again(&mut self, id: u32) {
        if self.segs[id as usize].flags & HAS_WAITERS != 0 {
            self.recheck(id);
            self.mark_dirty(id);
        }
    }

    fn hasten(&mut self, id: u32, due: impl Fn(&Seg, &Waiter, u64) -> u64) {
        let mut i = self.cold[id as usize].wait_head;
        while i != NONE {
            let w = &mut self.waiters[i as usize];
            w.check = w.check.min(due(&self.segs[id as usize], w, self.now));
            let c = &mut self.cold[id as usize];
            c.wait_due = c.wait_due.min(w.check);
            i = w.next;
        }
    }

    /// To call after a [`BeltNet::take`] of what stood at `at` in `seg`: offers the
    /// tokens of those who waited for a [`WaitKind::Gap`] there and have it now, in the order
    /// they are listed. Whoever `takes` says yes to no longer waits; the others hear
    /// of it in the next tick. Nobody at the mouth of an underground belt is asked.
    pub fn gaps_made(&mut self, seg: SegId, at: i32, mut takes: impl FnMut(u32) -> bool) {
        let id = seg.idx();
        if self.segs[id].flags & HAS_WAITERS == 0 {
            return;
        }
        let (mut prev, mut i) = (NONE, self.cold[id].wait_head);
        while i != NONE {
            let w = &self.waiters[i as usize];
            let (token, next, home, pos) = (w.token, w.next, w.seg, w.lo as i32);
            // What stood further off than two items was in nobody's way.
            let near = w.kind == W_GAP && w.hi == 0 && (home != seg.0 || (pos - at).abs() <= 2 * SPACING);
            if near && self.gap_near(home, pos, 0).is_ok() && takes(token) {
                match prev {
                    NONE => self.cold[id].wait_head = next,
                    _ => self.waiters[prev as usize].next = next,
                }
                self.free_waiters.push(i);
            } else {
                prev = i;
            }
            i = next;
        }
        if self.cold[id].wait_head == NONE {
            self.segs[id].flags &= !HAS_WAITERS;
        }
    }

    pub(crate) fn check_waiters(&mut self) {
        let mut d = 0;
        while d < self.dirty.len() {
            let id = self.dirty[d];
            d += 1;
            let s = &mut self.segs[id as usize];
            if s.flags & DIRTY == 0 {
                continue;
            }
            s.flags &= !DIRTY;
            if self.cold[id as usize].wait_due > self.now {
                continue;
            }
            let mut due = u64::MAX;
            let (mut prev, mut i) = (NONE, self.cold[id as usize].wait_head);
            while i != NONE {
                let next = self.waiters[i as usize].next;
                let check = self.waiters[i as usize].check;
                if check > self.now {
                    due = due.min(check);
                    (prev, i) = (i, next);
                    continue;
                }
                let mut w = self.waiters[i as usize].clone();
                let home = self.blocked(&mut w);
                (self.waiters[i as usize].check, self.waiters[i as usize].lo) = (w.check, w.lo);
                if home == Some(id) {
                    due = due.min(w.check);
                    (prev, i) = (i, next);
                    continue;
                }
                if prev == NONE {
                    self.cold[id as usize].wait_head = next;
                } else {
                    self.waiters[prev as usize].next = next;
                }
                match home {
                    Some(h) => self.enlist(h, i),
                    None => {
                        self.woken.push(w.token);
                        self.free_waiters.push(i);
                    }
                }
                i = next;
            }
            self.cold[id as usize].wait_due = due;
            if self.cold[id as usize].wait_head == NONE {
                self.segs[id as usize].flags &= !HAS_WAITERS;
            }
        }
        self.dirty.clear();
    }

    /// `seg` is about to be rebuilt: hands back every waiter listed there.
    /// Waiters asking about `seg` from a neighbour's list are caught when that
    /// list is next checked, so they are handed back here as well.
    pub(crate) fn release_waiters(&mut self, seg: u32) {
        let mut i = core::mem::replace(&mut self.cold[seg as usize].wait_head, NONE);
        while i != NONE {
            let w = &self.waiters[i as usize];
            self.carry.push(w.token);
            self.free_waiters.push(i);
            i = w.next;
        }
        self.segs[seg as usize].flags &= !(HAS_WAITERS | DIRTY);
    }

    /// Hands back waiters that ask about a segment that no longer exists or was
    /// rebuilt but are listed at one of `homes`.
    pub(crate) fn release_strays(&mut self, gone: &[u32], homes: &[u32]) {
        for &home in homes {
            let home = home as usize;
            if self.segs[home].flags & HAS_WAITERS == 0 {
                continue;
            }
            let (mut prev, mut i) = (NONE, self.cold[home].wait_head);
            while i != NONE {
                let next = self.waiters[i as usize].next;
                if gone.binary_search(&self.waiters[i as usize].seg).is_ok() {
                    if prev == NONE {
                        self.cold[home].wait_head = next;
                    } else {
                        self.waiters[prev as usize].next = next;
                    }
                    self.carry.push(self.waiters[i as usize].token);
                    self.free_waiters.push(i);
                } else {
                    prev = i;
                }
                i = next;
            }
            if self.cold[home].wait_head == NONE {
                self.segs[home].flags &= !HAS_WAITERS;
            }
        }
    }

    /// The segment-relative place of a waiter is only meaningful to the net;
    /// callers holding a line position go through this.
    pub fn wait_on_line(&mut self, line: LineId, kind: WaitKind, token: u32) -> bool {
        let Loc { seg, pos: off } = self.locate(line, 0);
        let kind = match kind {
            WaitKind::Item { lo, hi } => WaitKind::Item { lo: lo + off, hi: hi + off },
            WaitKind::Space { pos } => WaitKind::Space { pos: pos + off },
            WaitKind::Moved { pos } => WaitKind::Moved { pos: pos + off },
            WaitKind::Gap { pos, floor } => WaitKind::Gap { pos: pos + off, floor: if floor > 0 { floor + off } else { 0 } },
        };
        self.wait(seg, kind, token)
    }
}
