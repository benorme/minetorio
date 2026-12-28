//! Runtime storage and the per-tick pass.

use crate::access::Waiter;
use crate::geom::{DEAD_END_INSET, SPLITTER_ENTRY};
use crate::topo::{Line, Seed, Spill, Splitter, L_HOLD};
use crate::units::{Along, Units};
use crate::{MAX_SPEED, SPACING};

pub(crate) const NONE: u32 = u32::MAX;
/// An empty segment at least this long hides everything beyond it from a
/// feeder: no item can both enter it and come within `SPACING` of its end.
pub(crate) const LONG: i32 = SPACING + MAX_SPEED as i32;

// Order entries and `prev` links: a segment index, or a tagged node index.
pub(crate) const TAG_CUT: u32 = 0x4000_0000;
pub(crate) const TAG_SPLIT: u32 = 0x8000_0000;
/// In the order only: first of two adjacent splitter inputs.
pub(crate) const TAG_FIRST: u32 = 0x2000_0000;
pub(crate) const IDX: u32 = 0x1FFF_FFFF;
/// An unused place in the order; its awake bit is never set.
pub(crate) const HOLE: u32 = u32::MAX;

// Seg.flags: exit kind in the low bits.
pub(crate) const KIND: u16 = 7;
pub(crate) const DEAD: u16 = 0;
/// Continues at the start of segment `next`.
pub(crate) const START: u16 = 1;
/// Enters segment `next` at `entry`.
pub(crate) const SIDE: u16 = 2;
/// Input `entry` (0 or 1) of split lane `next`.
pub(crate) const SPLIT: u16 = 3;
/// Leaves through cut node `next`.
pub(crate) const HAND: u16 = 4;
/// A feeder sleeps until this segment's tail moves.
pub(crate) const WAITED: u16 = 1 << 3;
pub(crate) const HAS_WAITERS: u16 = 1 << 4;
pub(crate) const DIRTY: u16 = 1 << 5;
pub(crate) const HAS_LOG: u16 = 1 << 6;
pub(crate) const LIVE: u16 = 1 << 7;
/// Some pair stands closer than `SPACING`: advance item by item.
pub(crate) const TIGHT: u16 = 1 << 8;
/// Three bits: the ring has `ring_cap << wide` slots. Only lanes with close
/// pairs ever need more than their length suggests.
pub(crate) const WIDE_SHIFT: u16 = 9;
const WIDE_MASK: u16 = 7 << WIDE_SHIFT;
/// Contains a held line.
pub(crate) const HELD: u16 = 1 << 12;
/// Its lines are watched.
pub(crate) const WATCHED: u16 = 1 << 13;
/// Woken between ticks only in case it can move now, see `doubts`.
pub(crate) const DOUBT: u16 = 1 << 14;
/// Holds several lines of the game, not all of them active, see `units`.
pub(crate) const UNEVEN: u16 = 1 << 15;

// Seg.joint: the ends that join a piece of the same line of the game.
/// `next` is the piece ahead.
pub(crate) const SOFT_DOWN: u8 = 1;
/// The straight feeder is the piece behind.
pub(crate) const SOFT_UP: u8 = 2;
/// Somebody waiting to enter from the side is held up by what is past the end.
pub(crate) const PAST: u8 = 4;
/// Several lines of the game in one segment.
pub(crate) const MOUTHS: u8 = 8;
/// Of those: a hold in it changed, there may be room anywhere.
pub(crate) const LOOSE: u8 = 16;
/// And those: slept, and only the foremost gets a turn in the first round.
pub(crate) const FIRST: u8 = 32;
/// `SOFT_UP`, and the piece behind is next in the order and the last one.
pub(crate) const NEAR: u8 = 64;
/// Fed by a splitter that needs `SPACING` behind the last item to let one in.
pub(crate) const GATE: u8 = 128;

/// Beyond any lane.
pub(crate) const FAR: i32 = 1 << 24;

/// One ring slot: gap to the item ahead (stale for the front item, see
/// `Seg::g0`) and payload. Six bytes, so that handing an item over touches one
/// cache line per lane.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Slot {
    pub gap: u16,
    lo: u16,
    hi: u16,
}

const _: () = assert!(core::mem::size_of::<Slot>() == 6);

impl Slot {
    #[inline(always)]
    pub fn new(gap: u16, payload: u32) -> Self {
        Slot { gap, lo: payload as u16, hi: (payload >> 16) as u16 }
    }
    #[inline(always)]
    pub fn payload(self) -> u32 {
        self.lo as u32 | (self.hi as u32) << 16
    }
}

/// Hot per-segment state, 32 bytes. The front gap lives here, so a freely
/// moving segment is advanced without touching its ring.
#[derive(Clone, Debug)]
pub(crate) struct Seg {
    /// First slot in `ring`.
    pub base: u32,
    pub next: u32,
    /// Position in the processing order (bit in `awake`).
    pub slot: u32,
    /// Front item to segment end.
    pub g0: u16,
    /// Segment start to last item; `len` if empty.
    pub back: u16,
    pub len: u16,
    pub n: u16,
    pub head: u16,
    /// Hint: no gap in `1..fs` exceeds `SPACING`. Always at least 1.
    pub fs: u16,
    pub entry: u16,
    pub flags: u16,
    pub speed: u8,
    /// Units the front item moved in the last tick, for the renderer.
    pub m0: u8,
    /// Same for the last item.
    pub tv: u8,
    /// `SOFT_DOWN` and those after it.
    pub joint: u8,
}

const _: () = assert!(core::mem::size_of::<Seg>() == 32);

#[derive(Clone, Debug)]
pub(crate) struct SegCold {
    pub first: u32,
    pub last: u32,
    pub min_line: u32,
    /// Straight feeder: segment, tagged cut node, or NONE.
    pub prev: u32,
    pub feed_start: u32,
    pub feed_n: u32,
    pub wait_head: u32,
    /// No waiter listed here is due before this tick. Not saved.
    pub wait_due: u64,
    pub log_head: u32,
}

/// Slots needed by a lane of `len` units (`len / 64 + 1`), rounded up to 4.
#[inline(always)]
pub(crate) fn ring_cap(len: u16) -> usize {
    ((len as usize >> 6) + 4) & !3
}

impl Seg {
    /// Ring slots.
    #[inline(always)]
    pub fn cap(&self) -> usize {
        ring_cap(self.len) << ((self.flags & WIDE_MASK) >> WIDE_SHIFT)
    }
    #[inline(always)]
    pub fn at(&self, i: usize) -> usize {
        let cap = self.cap();
        let mut k = self.head as usize + i;
        if k >= cap {
            k -= cap;
        }
        self.base as usize + k
    }
    #[inline(always)]
    pub fn kind(&self) -> u16 {
        self.flags & KIND
    }
}

/// One edge of a cycle, taken out of the processing order. The item crossing
/// it is parked in `payload` while the source is advanced and put down once
/// the target has moved, normally in the same tick.
#[derive(Clone, Debug)]
pub(crate) struct CutNode {
    pub src_line: u32,
    pub src: u32,
    pub tgt: u32,
    pub entry: u16,
    pub side: bool,
    pub occupied: bool,
    /// The source sleeps until the hand is free.
    pub waited: bool,
    /// Units the parked item may still move in tick `at`; a full step later.
    pub want: u8,
    pub at: u32,
    pub speed: u8,
    pub payload: u32,
    pub slot: u32,
}

/// One lane of a splitter.
#[derive(Clone, Debug)]
pub(crate) struct SplitLane {
    pub ins: [u32; 2],
    pub outs: [u32; 2],
    pub slot: u32,
    pub key: u32,
    /// Zero when no filter is set.
    pub mask: u32,
    pub hand: [u32; 2],
    /// As `CutNode::want` and `at`.
    pub hand_want: [u8; 2],
    pub hand_at: [u32; 2],
    pub occupied: [bool; 2],
    pub waited: [bool; 2],
    /// Output tried first next time.
    pub out_turn: u8,
    /// Input served first next time.
    pub in_turn: u8,
    /// 0, 1, or 2 for none.
    pub in_prio: u8,
    pub out_prio: u8,
    pub cut: bool,
    /// Outputs not placed yet, while ordering.
    pub pending: u8,
}

/// Per-tick record of where along a segment the movement changes, for the
/// renderer: items from `idx` on moved `d` more than those before.
#[derive(Clone, Copy, Debug)]
pub(crate) struct LogEntry {
    pub next: u32,
    pub idx: u16,
    pub d: i16,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub struct Stats {
    pub lines: u32,
    pub segments: u32,
    pub awake: u32,
    pub items: u32,
    pub heap_bytes: usize,
}

/// All transport lanes of a world.
#[derive(Clone, Debug, Default)]
pub struct BeltNet {
    pub(crate) now: u64,
    pub(crate) cap: u32,
    // hot
    pub(crate) segs: Vec<Seg>,
    pub(crate) ring: Vec<Slot>,
    /// Lanes that step in the first round of the next tick, by slot.
    pub(crate) awake: Vec<u64>,
    /// During a tick: those that had their turn in it, or still get it in the
    /// first round.
    pub(crate) was: Vec<u64>,
    /// During a tick: those that step in the second round.
    pub(crate) fresh: Vec<u64>,
    /// First word of `fresh` that a pass has gone past and that holds more.
    pub(crate) again: usize,
    pub(crate) scan: usize,
    /// The slot whose turn it is in the first round.
    pub(crate) at: u32,
    pub(crate) order: Vec<u32>,
    /// Second half of a splitter input pair already handled this tick.
    pub(crate) skip: u32,
    /// In the second round of a tick.
    pub(crate) second: bool,
    /// Order entries let go after their turn: awake next tick if they can move.
    pub(crate) late: Vec<u32>,
    /// Order entries woken between ticks that may turn out unable to move, and
    /// then are asleep after all. Marked `DOUBT`; others are left over.
    pub(crate) doubts: Vec<u32>,
    // warm
    pub(crate) cold: Vec<SegCold>,
    pub(crate) units: Vec<Units>,
    /// See `Units::from`.
    pub(crate) mouths: Vec<u16>,
    pub(crate) stale_mouths: u32,
    /// Order entries feeding each segment, in runs named by `SegCold`.
    pub(crate) feeds: Vec<u32>,
    pub(crate) cuts: Vec<CutNode>,
    pub(crate) free_cuts: Vec<u32>,
    /// Unused places in `order` and unused entries in `feeds`.
    pub(crate) holes: u32,
    pub(crate) stale_feeds: u32,
    pub(crate) lanes: Vec<SplitLane>,
    pub(crate) log: Vec<LogEntry>,
    pub(crate) dirty: Vec<u32>,
    pub(crate) woken: Vec<u32>,
    /// Tokens released by `commit`, reported by the next tick.
    pub(crate) carry: Vec<u32>,
    pub(crate) waiters: Vec<Waiter>,
    pub(crate) free_waiters: Vec<u32>,
    // topology
    pub(crate) lines: Vec<Line>,
    pub(crate) free_lines: Vec<u32>,
    pub(crate) splitters: Vec<Splitter>,
    pub(crate) free_splitters: Vec<u32>,
    pub(crate) free_segs: Vec<u32>,
    pub(crate) free_rings: Vec<Vec<u32>>,
    pub(crate) by_owner: std::collections::HashMap<u32, u32>,
    pub(crate) touched: Vec<u32>,
    pub(crate) dead_lines: Vec<u32>,
    pub(crate) resized: Vec<(u32, u16)>,
    pub(crate) seeds: Vec<Seed>,
    pub(crate) spilled: Vec<Spill>,
    /// Occupied cut nodes of segments being rebuilt.
    pub(crate) held: Vec<CutNode>,
    /// Per segment, all clear between commits.
    pub(crate) scratch: Vec<u32>,
    /// Segments dissolved during a commit.
    pub(crate) gone: Vec<u32>,
    pub(crate) watches: crate::watch::Watches,
    pub(crate) version: u32,
    pub(crate) topo_dirty: bool,
}

impl BeltNet {
    #[inline(always)]
    pub(crate) fn wake_slot(&mut self, slot: u32) {
        self.awake[slot as usize >> 6] |= 1 << (slot & 63);
    }
    #[inline(always)]
    pub(crate) fn sleep_slot(&mut self, slot: u32) {
        self.awake[slot as usize >> 6] &= !(1 << (slot & 63));
    }
    #[inline(always)]
    pub(crate) fn is_awake(&self, slot: u32) -> bool {
        self.awake[slot as usize >> 6] >> (slot & 63) & 1 != 0
    }

    /// Slot of an order entry.
    #[inline(always)]
    pub(crate) fn slot_of(&self, e: u32) -> u32 {
        if e & (TAG_CUT | TAG_SPLIT) == 0 {
            self.segs[(e & IDX) as usize].slot
        } else if e & TAG_CUT != 0 {
            self.cuts[(e & IDX) as usize].slot
        } else {
            self.lanes[(e & IDX) as usize].slot
        }
    }

    /// An item came into `id` at `p`: the line there is active in the next tick,
    /// and any turn it had left in this one is used up.
    #[inline(always)]
    pub(crate) fn hit(&mut self, id: u32, p: i32) {
        let s = &mut self.segs[id as usize];
        let (w, bit) = (s.slot as usize >> 6, 1u64 << (s.slot & 63));
        if s.joint & MOUTHS != 0 {
            if self.awake[w] & bit == 0 || s.flags & UNEVEN != 0 {
                self.hit_line(id, p);
            }
            return;
        }
        s.flags &= !DOUBT;
        self.awake[w] |= bit;
        self.fresh[w] &= !bit;
    }

    /// The tail of `id` moved, during a tick: gives whatever sleeps on it its
    /// turn, now or in the next tick.
    #[inline]
    pub(crate) fn wake_feeders(&mut self, id: u32) {
        let s = &mut self.segs[id as usize];
        if s.flags & WAITED == 0 || (s.joint & GATE != 0 && (s.back as i32) < SPACING && s.n > 0) {
            return;
        }
        s.flags &= !WAITED;
        let c = &self.cold[id as usize];
        for i in c.feed_start..c.feed_start + c.feed_n {
            self.rouse(self.feeds[i as usize]);
        }
    }

    /// Order entry `e` may have been let go. One that has not had its turn yet
    /// steps in the second round, or, being part of a line that is active, in
    /// the first. One that has waits for the next tick.
    #[inline]
    fn rouse(&mut self, e: u32) {
        if e & (TAG_CUT | TAG_SPLIT) != 0 {
            return self.rouse_hand(e);
        }
        let s = &self.segs[e as usize];
        let slot = s.slot;
        if s.n == 0 || s.joint & (MOUTHS | PAST) != 0 {
            return self.rouse_other(e, slot);
        }
        let (w, bit) = (slot as usize >> 6, 1u64 << (slot & 63));
        if self.awake[w] & bit != 0 {
            return;
        }
        if self.was[w] & bit != 0 {
            self.late.push(e);
            return;
        }
        if !self.second {
            let ahead = slot > self.at;
            if ahead && s.kind() == SPLIT {
                // A splitter hands out the room on an output as soon as there
                // is any, to a lane that slept as well, or that one would never
                // get its share. It has had its turn only if it moves.
                self.awake[w] |= bit;
                return;
            }
            if s.joint & (SOFT_DOWN | SOFT_UP) != 0 && (self.is_ahead_active(e) || self.is_behind_active(e)) {
                self.was[w] |= bit;
                if ahead {
                    self.awake[w] |= bit;
                } else {
                    self.late.push(e); // on a loop, already gone past
                }
                return;
            }
        }
        self.let_in(slot);
    }
    fn rouse_hand(&mut self, e: u32) {
        if self.empty_hand(e) {
            // Those behind look through it across a cut.
            return if e & TAG_CUT != 0 { self.wake_feeders(self.cuts[(e & IDX) as usize].src) };
        }
        let slot = self.slot_of(e);
        if self.is_awake(slot) {
            return;
        }
        if self.was[slot as usize >> 6] >> (slot & 63) & 1 != 0 {
            self.late.push(e);
            return;
        }
        self.let_in(slot);
    }
    /// An empty segment, one of several lines, or one with lanes at its side
    /// that wait for what is past its end.
    fn rouse_other(&mut self, id: u32, slot: u32) {
        let s = &mut self.segs[id as usize];
        let (n, joint) = (s.n, s.joint);
        if n == 0 {
            // Nothing in it to move; those behind look through it.
            return self.wake_feeders(id);
        }
        s.joint &= !PAST;
        if joint & MOUTHS != 0 {
            self.give_line(id, slot);
        } else {
            self.rouse(id);
        }
        if joint & PAST != 0 {
            self.wake_feeders(id);
        }
    }
    /// `slot` gets a turn in the second round.
    #[inline]
    pub(crate) fn let_in(&mut self, slot: u32) {
        let w = slot as usize >> 6;
        self.fresh[w] |= 1 << (slot & 63);
        if w < self.scan {
            self.again = self.again.min(w);
        }
    }

    #[inline]
    pub(crate) fn has(v: &[u64], s: &Seg) -> bool {
        v[s.slot as usize >> 6] >> (s.slot & 63) & 1 != 0
    }

    /// In the second round: is it over for the lane at `slot`? The line it is a
    /// piece of has had its turn if it was active or something came into it
    /// further back. Then it is late.
    #[inline(always)]
    fn is_over(&mut self, slot: u32) -> bool {
        let e = self.order[slot as usize] & !TAG_FIRST;
        if e & (TAG_CUT | TAG_SPLIT) != 0 {
            return false;
        }
        let joint = self.segs[e as usize].joint;
        if joint & MOUTHS != 0 {
            // Sees to that itself. Active all over, it moved in the first round.
            if !self.is_awake(slot) {
                let s = &self.segs[e as usize];
                if joint & (SOFT_DOWN | SOFT_UP) == 0 && !Self::has(&self.was, s) && s.flags & (TIGHT | HELD) == 0 {
                    return false; // slept, and does so no longer
                }
                self.set_active(e, 0);
            }
            return self.segs[e as usize].flags & UNEVEN == 0;
        }
        if joint & (SOFT_DOWN | SOFT_UP) == 0 || !(self.is_ahead_done(e) || self.is_behind_done(e)) {
            return false;
        }
        self.use_turn(slot);
        self.late.push(e);
        true
    }
    fn empty_hand(&self, e: u32) -> bool {
        let i = (e & IDX) as usize;
        !if e & TAG_CUT != 0 { self.cuts[i].occupied } else { self.lanes[i].occupied[0] || self.lanes[i].occupied[1] }
    }

    /// Between ticks, an item was taken out of the last line of `id`, or all
    /// behind that one are empty: what waits right behind is active. If it was
    /// the last (`rear`), segments behind may hold more of it.
    pub(crate) fn stir_behind(&mut self, id: u32, rear: bool) {
        self.stir_feeders(id, true);
        let mut cur = id;
        while rear && self.segs[cur as usize].joint & SOFT_UP != 0 {
            cur = self.cold[cur as usize].prev;
            if self.segs[cur as usize].joint & MOUTHS != 0 {
                return self.stir_from(cur, 0);
            }
            self.stir_feeders(cur, true);
        }
    }

    /// Between ticks: the tail of `id` changed. What sleeps on it is active in
    /// the next tick, for sure or only if it can move then.
    pub(crate) fn stir_feeders(&mut self, id: u32, sure: bool) {
        let s = &mut self.segs[id as usize];
        if s.flags & WAITED == 0 {
            return;
        }
        s.flags &= !WAITED;
        let c = &self.cold[id as usize];
        for i in c.feed_start..c.feed_start + c.feed_n {
            self.stir(self.feeds[i as usize], sure);
        }
        if !sure {
            // They wait on: a hand may yet wake them for sure.
            self.segs[id as usize].flags |= WAITED;
        }
    }
    pub(crate) fn stir(&mut self, e: u32, sure: bool) {
        let slot = self.slot_of(e);
        if e & (TAG_CUT | TAG_SPLIT) != 0 {
            if self.empty_hand(e) {
                return if e & TAG_CUT != 0 { self.stir_feeders(self.cuts[(e & IDX) as usize].src, sure && !self.cuts[(e & IDX) as usize].side) };
            }
            // An item in a hand only ever waits for room.
            self.wake_slot(slot);
            self.doubts.push(e);
            return;
        }
        let id = e & IDX;
        if self.segs[id as usize].n == 0 {
            return self.stir_feeders(id, sure);
        }
        let s = &mut self.segs[id as usize];
        if s.joint & PAST != 0 {
            let one = s.joint & SOFT_DOWN != 0;
            self.stir_feeders(id, sure && one);
        }
        if self.segs[id as usize].joint & MOUTHS != 0 {
            return self.stir_line(id, sure);
        }
        if sure {
            self.segs[id as usize].flags &= !DOUBT;
        } else if self.is_awake(slot) {
            return;
        } else {
            self.segs[id as usize].flags |= DOUBT;
            self.doubts.push(id);
        }
        self.wake_slot(slot);
    }

    /// Puts those woken in doubt back to sleep that cannot move.
    #[cold]
    fn settle_doubts(&mut self) {
        let mut doubts = core::mem::take(&mut self.doubts);
        for e in doubts.drain(..) {
            if e & (TAG_CUT | TAG_SPLIT) == 0 {
                let s = &mut self.segs[e as usize];
                if s.flags & DOUBT == 0 {
                    continue;
                }
                s.flags &= !DOUBT;
                if s.joint & MOUTHS != 0 {
                    self.settle_lines(e);
                    continue;
                }
            }
            let slot = self.slot_of(e);
            if slot != NONE && !self.movable(e) {
                self.sleep_slot(slot);
                self.await_room(e);
            }
        }
        self.doubts = doubts;
    }

    #[inline(always)]
    pub(crate) fn mark_dirty(&mut self, id: u32) {
        let s = &mut self.segs[id as usize];
        if s.flags & (HAS_WAITERS | DIRTY) == HAS_WAITERS {
            s.flags |= DIRTY;
            self.dirty.push(id);
        }
    }

    /// Distance from the start of `id` to the first item an entering one meets.
    #[inline(always)]
    pub(crate) fn clearance(&self, id: u32) -> i32 {
        let s = &self.segs[id as usize];
        if s.flags & HELD == 0 && (s.n > 0 || s.len as i32 >= LONG) {
            s.back as i32
        } else {
            self.clearance_short(id)
        }
    }
    #[cold]
    fn clearance_short(&self, id: u32) -> i32 {
        self.clearance_within(id, LONG)
    }
    /// `clearance` for an item that may land up to `reach - SPACING` in: an
    /// empty segment shorter than `reach` does not hide what is beyond.
    fn clearance_within(&self, mut id: u32, reach: i32) -> i32 {
        let (mut acc, mut most) = (0, FAR);
        loop {
            let s = &self.segs[id as usize];
            if s.flags & HELD != 0 {
                // Up to the start of the held line and no further; an item
                // beyond it still keeps its distance.
                most = most.min(acc + self.held_from(id) + SPACING);
            }
            if s.n > 0 || s.len as i32 >= reach {
                return most.min(acc + s.back as i32);
            }
            acc += s.len as i32;
            match s.kind() {
                START => id = s.next,
                DEAD => return most.min(acc + SPACING - DEAD_END_INSET),
                _ => return most.min(acc + SPACING),
            }
        }
    }

    /// Start of the first held line of `id`, far off if there is none.
    #[cold]
    pub(crate) fn held_from(&self, id: u32) -> i32 {
        let (mut l, mut start) = (self.cold[id as usize].last, FAR);
        while l != NONE {
            let line = &self.lines[l as usize];
            if line.flags & L_HOLD != 0 {
                start = line.off as i32;
            }
            l = line.up;
        }
        start
    }
    /// The first line of `id` is held: nothing gets in.
    #[inline(always)]
    fn shut(&self, id: u32) -> bool {
        self.segs[id as usize].flags & HELD != 0 && self.held_from(id) == 0
    }
    /// How far from the end the front item of a lane with held lines has to
    /// stop on their account, if at all.
    #[cold]
    pub(crate) fn front_wall(&self, id: u32) -> Option<i32> {
        let s = &self.segs[id as usize];
        let len = s.len as i32;
        let mut wall = None;
        let mut l = self.cold[id as usize].last;
        loop {
            let line = &self.lines[l as usize];
            let held = line.flags & L_HOLD != 0;
            if len - s.g0 as i32 > line.off as i32 || line.up == NONE {
                // An item just past the held lines still counts.
                let past = if s.kind() == START { SPACING - self.clearance(s.next) } else { 0 };
                return if held { Some(s.g0 as i32) } else { wall.map(|w: i32| w.max(past)) };
            }
            if held {
                wall = Some(len - line.off as i32);
            }
            l = line.up;
        }
    }

    /// Asks to be woken when the item that limits entry to `id` moves.
    fn wait_on(&mut self, mut id: u32) {
        let mut reach = 0;
        loop {
            let s = &mut self.segs[id as usize];
            s.flags |= WAITED;
            if s.n > 0 || reach >= LONG {
                return;
            }
            id = match s.kind() {
                START => s.next,
                HAND if !self.cuts[s.next as usize].side => self.cuts[s.next as usize].tgt,
                _ => return,
            };
            reach += self.segs[id as usize].len as i32;
        }
    }

    /// The same for entering `id` at `entry` from the side: what is in the way
    /// may stand past the end, whatever else there is behind the entry.
    fn wait_beside(&mut self, id: u32, entry: u16) {
        self.wait_on(id);
        let s = &self.segs[id as usize];
        if s.n == 0 || self.around(id, entry as i32 + 1).ahead.is_some() {
            return;
        }
        let next = match s.kind() {
            START => s.next,
            HAND if !self.cuts[s.next as usize].side => self.cuts[s.next as usize].tgt,
            _ => return,
        };
        self.segs[id as usize].joint |= PAST;
        self.wait_on(next);
    }

    /// The hand at the end of `src` was emptied.
    fn hand_freed(&mut self, src: u32, waited: bool) {
        if waited {
            self.rouse(src);
        }
        self.wake_feeders(src);
        self.mark_dirty(src);
    }

    pub(crate) fn log_change(&mut self, id: u32, idx: usize, d: i32) {
        let s = &mut self.segs[id as usize];
        let c = &mut self.cold[id as usize];
        let next = if s.flags & HAS_LOG != 0 { c.log_head } else { NONE };
        s.flags |= HAS_LOG;
        c.log_head = self.log.len() as u32;
        self.log.push(LogEntry { next, idx: idx as u16, d: d as i16 });
    }

    /// Doubles the ring of `id`.
    #[cold]
    pub(crate) fn grow(&mut self, id: u32) {
        let s = &self.segs[id as usize];
        let cap = s.cap();
        let items: Vec<Slot> = (0..s.n as usize).map(|i| self.ring[s.at(i)]).collect();
        self.free_ring(s.base, cap);
        let base = self.take_ring(cap * 2);
        self.ring[base as usize..base as usize + items.len()].copy_from_slice(&items);
        let s = &mut self.segs[id as usize];
        assert!(s.flags & WIDE_MASK != WIDE_MASK, "lane overfull");
        s.flags += 1 << WIDE_SHIFT;
        (s.base, s.head) = (base, 0);
    }

    pub(crate) fn free_ring(&mut self, base: u32, cap: usize) {
        let class = cap / 4;
        if self.free_rings.len() <= class {
            self.free_rings.resize(class + 1, Vec::new());
        }
        self.free_rings[class].push(base);
    }

    pub(crate) fn take_ring(&mut self, cap: usize) -> u32 {
        if let Some(b) = self.free_rings.get_mut(cap / 4).and_then(|f| f.pop()) {
            return b;
        }
        let b = self.ring.len();
        self.ring.resize(b + cap, Slot::default());
        b as u32
    }

    /// Appends an item behind all others at `p`; `moved` is what it travelled
    /// this tick. The caller has checked the room.
    #[inline(always)]
    fn push_back(&mut self, id: u32, p: i32, payload: u32, moved: i32) {
        if self.segs[id as usize].n as usize == self.segs[id as usize].cap() {
            self.grow(id);
        }
        let s = &mut self.segs[id as usize];
        let n = s.n as usize;
        let gap = (s.back as i32 - p) as u16;
        let k = s.at(n);
        s.back = p as u16;
        s.n += 1;
        let mut change = 0;
        if n == 0 {
            s.g0 = gap;
            s.fs = 1;
            s.m0 = moved as u8;
            s.flags &= !HAS_LOG;
        } else {
            change = moved - s.tv as i32;
            if (gap as i32) < SPACING {
                s.flags |= TIGHT;
            }
        }
        s.tv = moved as u8;
        self.ring[k] = Slot::new(gap, payload);
        self.hit(id, p);
        self.mark_dirty(id);
        if change != 0 {
            self.log_change(id, n, change);
        }
    }

    /// Puts an item down at `p` from the start of `id`, walking on through
    /// segments shorter than one step. The caller has checked the room.
    /// Returns the segment it ended up in.
    fn place(&mut self, mut id: u32, mut p: i32, payload: u32, moved: i32) -> u32 {
        loop {
            let s = &self.segs[id as usize];
            if p <= s.len as i32 {
                break;
            }
            p -= s.len as i32;
            id = s.next;
        }
        let s = &self.segs[id as usize];
        if s.n == 0 || p < s.back as i32 {
            self.push_back(id, p, payload, moved);
        } else {
            let a = self.around(id, p);
            self.insert_at(id, a, p, payload, moved);
        }
        id
    }

    /// Lets an item standing at the end of a lane enter `tgt` from the side.
    /// Returns how far past the end it moved.
    ///
    /// It lands `want` past the entry, or right behind the item ahead if that is
    /// nearer, even when this is upstream of the entry. Only an item standing
    /// there or further on keeps it out; one closer behind than `SPACING` has
    /// to wait for the distance to open.
    fn exit_side(&mut self, src: u32, tgt: u32, e: i32, want: i32, reach: i32, payload: u32) -> Option<i32> {
        let p = self.aim_side(tgt, e, want)?;
        let to = self.place(tgt, p, payload, (reach + p - e).max(0));
        self.crossed(src, to, payload);
        self.recheck_added(tgt, p);
        Some(p - e)
    }
    fn aim_side(&self, tgt: u32, e: i32, want: i32) -> Option<i32> {
        let a = self.around(tgt, e + 1);
        let ahead = a.ahead.unwrap_or_else(|| self.segs[tgt as usize].len as i32 + self.beyond(tgt).0);
        let mut p = (e + want).min(ahead - SPACING);
        if self.segs[tgt as usize].flags & HELD != 0 {
            // Lines fed from the side are the first of their segment, so
            // either that one is shut or the held one lies further on.
            if self.shut(tgt) {
                return None;
            }
            p = p.min(self.held_from(tgt));
        }
        (p >= 1 && !a.behind.is_some_and(|b| b >= p)).then_some(p)
    }

    /// Same for a splitter lane: picks the output. The item lands a step past
    /// `SPLITTER_ENTRY`, or right behind the item ahead if that is nearer.
    fn exit_split(&mut self, src: u32, lane: u32, input: usize, want: i32, reach: i32, payload: u32) -> Option<i32> {
        let (o, p, some) = self.aim_split(lane, want, payload)?;
        let l = &mut self.lanes[lane as usize];
        l.out_turn = 1 - o as u8;
        l.in_turn = 1 - input as u8;
        let out = l.outs[o];
        let moved = (reach + p - SPLITTER_ENTRY).max(0);
        let to = if some {
            // Behind what is there: `p < room == back`.
            self.push_back(out, p, payload, moved);
            out
        } else {
            self.place(out, p, payload, moved)
        };
        self.crossed(src, to, payload);
        Some(p)
    }
    /// The output, the place on it, and whether it simply goes behind the last
    /// item there.
    #[inline(always)]
    fn aim_split(&self, lane: u32, want: i32, payload: u32) -> Option<(usize, i32, bool)> {
        let l = &self.lanes[lane as usize];
        let (cut, cram) = (l.cut, l.in_prio < 2);
        let (first, tries) = if l.mask != 0 {
            let matches = payload & l.mask == l.key;
            let side = if l.out_prio == 1 { 1 } else { 0 };
            (if matches { side } else { 1 - side }, 1)
        } else if l.out_prio < 2 {
            (l.out_prio as usize, 2)
        } else {
            (l.out_turn as usize, 2)
        };
        let outs = l.outs;
        // See `step_cut` for why an item in a hand may go down at 0.
        let least = !cut as i32;
        for t in 0..tries {
            let o = first ^ t;
            if outs[o] == NONE {
                continue;
            }
            let t = &self.segs[outs[o] as usize];
            let open = t.flags & HELD == 0;
            if !open && self.held_from(outs[o]) == 0 {
                continue; // shut
            }
            let (back, some) = (t.back as i32, t.n > 0 && open);
            // Nearly always the output holds an item or is long enough.
            let room = if some || (open && t.len as i32 >= LONG + SPLITTER_ENTRY) {
                back
            } else {
                self.clearance_within(outs[o], LONG + SPLITTER_ENTRY)
            };
            let mut p = (SPLITTER_ENTRY + want).min(room - SPACING);
            // A splitter with an input priority crams items in: the spot at the
            // very start of the output only has to be free.
            if cram && room > 1 {
                p = p.max(1);
            }
            if p >= least {
                return Some((o, p, some));
            }
        }
        None
    }

    /// Front item of `id` reaches the end with `want > 0` units left.
    #[inline(always)]
    fn exit(&mut self, id: u32, want: i32) -> Option<i32> {
        let s = &self.segs[id as usize];
        let (kind, next, entry, g0, speed) = (s.kind(), s.next, s.entry, s.g0 as i32, s.speed);
        let payload = self.ring[s.at(0)].payload();
        match kind {
            SIDE => self.exit_side(id, next, entry as i32, want, g0, payload),
            SPLIT => {
                let i = entry as usize;
                if !self.lanes[next as usize].cut {
                    return self.exit_split(id, next, i, want, g0, payload);
                }
                let l = &mut self.lanes[next as usize];
                if l.occupied[i] {
                    return None;
                }
                l.occupied[i] = true;
                l.hand[i] = payload;
                l.hand_want[i] = want as u8;
                l.hand_at[i] = self.now as u32;
                self.rouse(TAG_SPLIT | next);
                Some(want)
            }
            HAND => {
                let c = &mut self.cuts[next as usize];
                if c.occupied {
                    return None;
                }
                c.occupied = true;
                c.payload = payload;
                c.want = want as u8;
                c.at = self.now as u32;
                debug_assert_eq!(c.speed, speed);
                self.rouse(TAG_CUT | next);
                Some(want)
            }
            _ => None,
        }
    }

    /// Nothing in `id` moved: sleep until whatever blocks the front changes.
    fn fall_asleep(&mut self, id: u32) {
        let s = &mut self.segs[id as usize];
        s.m0 = 0;
        s.tv = 0;
        let slot = s.slot;
        self.sleep_slot(slot);
        self.await_room(id);
    }

    /// Asks for order entry `e` to be woken when what holds it back changes.
    pub(crate) fn await_room(&mut self, e: u32) {
        if e & TAG_CUT != 0 {
            let c = &self.cuts[(e & IDX) as usize];
            if c.occupied {
                if c.side { self.wait_beside(c.tgt, c.entry) } else { self.wait_on(c.tgt) }
            }
            return;
        }
        if e & TAG_SPLIT != 0 {
            for o in self.lanes[(e & IDX) as usize].outs {
                if o != NONE {
                    self.wait_on(o);
                }
            }
            return;
        }
        let s = &self.segs[e as usize];
        let (kind, next, entry) = (s.kind(), s.next, s.entry);
        match kind {
            START => self.wait_on(next),
            SIDE => self.wait_beside(next, entry),
            SPLIT => {
                let l = &mut self.lanes[next as usize];
                if l.cut {
                    l.waited[entry as usize] = true;
                } else {
                    for o in l.outs {
                        if o != NONE {
                            self.wait_on(o);
                        }
                    }
                }
            }
            HAND => self.cuts[next as usize].waited = true,
            _ => {}
        }
    }

    #[inline]
    fn step_seg(&mut self, id: u32) {
        if self.segs[id as usize].flags & UNEVEN != 0 {
            return self.step_lines(id);
        }
        self.step_whole(id);
    }
    #[inline(always)]
    pub(crate) fn step_whole(&mut self, id: u32) {
        let s = &mut self.segs[id as usize];
        s.flags &= !HAS_LOG;
        let n = s.n as usize;
        if n == 0 {
            let slot = s.slot;
            self.sleep_slot(slot);
            return;
        }
        let (speed, g0, special) = (s.speed as i32, s.g0 as i32, s.flags & (TIGHT | HELD));
        let (front, popped) = self.lead(id);
        if special != 0 {
            return self.follow(id, front, popped, !0);
        }
        let m0 = g0 - front;
        let (mut left, mut mover) = (speed - m0, 0);
        if left > 0 && n > 1 {
            (left, mover) = self.absorb(id, left, popped, n);
        }
        let tail = speed - left;
        if tail == 0 && !popped {
            self.fall_asleep(id);
            return;
        }
        let s = &mut self.segs[id as usize];
        s.m0 = m0 as u8;
        s.tv = tail as u8;
        s.back = (s.back as i32 + tail) as u16;
        if popped {
            let cap = s.cap() as u16;
            s.head = if s.head + 1 == cap { 0 } else { s.head + 1 };
            s.n -= 1;
            s.fs = (s.fs - 1).max(1);
            if n > 1 {
                s.g0 = (self.ring[s.at(0)].gap as i32 + front) as u16;
            } else {
                s.back = s.len;
            }
        } else {
            s.g0 = front as u16;
        }
        let (flags, parts) = (s.flags, m0 == 0 && s.joint & MOUTHS != 0);
        if flags & (WAITED | HAS_WAITERS) != 0 {
            self.wake_feeders(id);
            self.mark_dirty(id);
        }
        if parts {
            self.part(id, mover);
        }
    }

    /// The step of the front item: its new distance to the end, negative once
    /// handed over, and whether it was.
    #[inline(always)]
    pub(crate) fn lead(&mut self, id: u32) -> (i32, bool) {
        let s = &self.segs[id as usize];
        let g0 = s.g0 as i32;
        let mut front = g0 - s.speed as i32;
        let mut popped = false;
        let wall = if s.flags & HELD != 0 { self.front_wall(id) } else { None };
        if let Some(w) = wall {
            front = front.max(w).min(g0);
        } else if front < SPACING {
            let kind = s.kind();
            if kind == START {
                let next = s.next;
                front = front.max(SPACING - self.clearance(next)).min(g0);
                if front < 0 {
                    let s = &self.segs[id as usize];
                    let payload = self.ring[s.at(0)].payload();
                    popped = true;
                    let t = &self.segs[next as usize];
                    let to = if t.len as i32 >= MAX_SPEED as i32 {
                        self.push_back(next, -front, payload, g0 - front);
                        next
                    } else {
                        self.place(next, -front, payload, g0 - front)
                    };
                    self.crossed(id, to, payload);
                }
            } else if kind == DEAD {
                front = front.max(DEAD_END_INSET).min(g0);
            } else if front < 0 {
                // Once through a side entry or splitter an item is on another
                // lane and no longer holds back the ones behind it, even if it
                // could not use its whole step: `front` stays as it is.
                popped = self.exit(id, -front).is_some();
                if !popped {
                    front = 0;
                }
            }
        }
        (front, popped)
    }

    /// Rest of the step for a lane with close pairs or held lines, one item at a
    /// time. An item closer than `SPACING` to the one ahead waits until the
    /// distance has opened, so such pairs last only while something blocks them.
    /// Also for one where only the lines `who` get their turn.
    #[cold]
    pub(crate) fn follow(&mut self, id: u32, front: i32, popped: bool, who: u64) {
        let s = &self.segs[id as usize];
        if s.joint & MOUTHS == 0 && s.flags & HELD == 0 {
            return self.follow_all(id, front, popped);
        }
        let (n, len, speed, g0) = (s.n as usize, s.len as i32, s.speed as i32, s.g0 as i32);
        let several = s.joint & MOUTHS != 0;
        // Where the items were and are. By line: what moved, what holds items,
        // and what could move but has no turn.
        let (mut from, mut to) = (Along::new(self, id), Along::new(self, id));
        let (mut went, mut filled, mut loose) = (0, 0, 0);
        // An item that left through a side entry or splitter holds nobody back.
        let s = &self.segs[id as usize];
        let free = popped && s.kind() != START;
        let m0 = g0 - front;
        let mut moved = m0;
        if popped || m0 > 0 {
            went |= from.bit(self, len - g0);
        }
        if !popped {
            filled = to.bit(self, len - front);
            went |= if m0 > 0 { filled } else { 0 };
        }
        if popped && self.second {
            self.shift_log(id, 1, -1);
        }
        // The line the item is on, and where a held line further along ends the
        // way, as a distance from the end.
        let s = &self.segs[id as usize];
        let held = s.flags & HELD != 0;
        let (mut line, mut wall) = (self.cold[id as usize].last, 0);
        // Distance of the item ahead to the end, and the new one of the next.
        let (mut ahead, mut old, mut g_front) = (front, g0, front);
        let (mut fs, mut tight) = (NONE as usize, false);
        for k in 1..n {
            let i = self.segs[id as usize].at(k);
            old += self.ring[i].gap as i32;
            let least = if free && k == 1 { 0 } else { ahead + SPACING };
            let mut new = (old - speed).max(least).min(old);
            if held {
                let mut l = &self.lines[line as usize];
                while len - old <= l.off as i32 && l.up != NONE {
                    if l.flags & L_HOLD != 0 {
                        wall = len - l.off as i32;
                    }
                    line = l.up;
                    l = &self.lines[line as usize];
                }
                new = if l.flags & L_HOLD != 0 { old } else { new.max(wall).min(old) };
            }
            let was = from.bit(self, len - old);
            if new < old {
                if who & was != 0 {
                    went |= was | to.bit(self, len - new);
                } else {
                    loose |= was;
                    new = old;
                }
            }
            filled |= to.bit(self, len - new);
            let gap = new - ahead;
            let first = popped && k == 1;
            if first {
                g_front = new;
            } else {
                self.ring[i].gap = gap as u16;
                tight |= gap < SPACING;
                if gap > SPACING && fs == NONE as usize {
                    fs = k - popped as usize;
                }
            }
            let m = old - new;
            if m != moved {
                self.log_change(id, k - popped as usize, m - moved);
                moved = m;
            }
            ahead = new;
        }
        if went == 0 {
            if several {
                if !self.second {
                    let s = &mut self.segs[id as usize];
                    (s.m0, s.tv) = (0, 0);
                }
                return self.followed(id, 0, filled, loose);
            }
            return self.fall_asleep(id);
        }
        let s = &mut self.segs[id as usize];
        if !self.second {
            (s.m0, s.tv) = (0, 0);
        }
        s.m0 += m0 as u8;
        s.tv += moved as u8;
        if popped {
            s.head = if s.head as usize + 1 == s.cap() { 0 } else { s.head + 1 };
            s.n -= 1;
        }
        s.g0 = g_front.max(0) as u16;
        s.back = if s.n == 0 { s.len } else { (len - ahead) as u16 };
        s.fs = fs.min(s.n as usize).max(1) as u16;
        if !tight {
            s.flags &= !TIGHT;
        }
        if several {
            self.followed(id, went, filled, loose);
        }
        self.wake_feeders(id);
        self.mark_dirty(id);
    }

    /// `follow` for the simplest case: no lines to tell apart, none held.
    fn follow_all(&mut self, id: u32, front: i32, popped: bool) {
        let s = &self.segs[id as usize];
        let (n, speed, g0) = (s.n as usize, s.speed as i32, s.g0 as i32);
        let free = popped && s.kind() != START;
        let m0 = g0 - front;
        // Nothing before `fs` can move if the front does not.
        let from = if m0 == 0 && !popped { s.fs as usize } else { 1 };
        let (mut fs, mut tight) = (NONE as usize, from > 1);
        let (mut moved, mut g_front, mut any) = (m0, front, popped || m0 > 0);
        for k in from..n {
            let i = self.segs[id as usize].at(k);
            // The distance to the item ahead where that is now.
            let gap = self.ring[i].gap as i32 + moved;
            let m = if free && k == 1 { speed.min(gap + front) } else { (gap - SPACING).clamp(0, speed) };
            let gap = gap - m;
            if popped && k == 1 {
                g_front = front + gap;
            } else {
                self.ring[i].gap = gap as u16;
                tight |= gap < SPACING;
                if gap > SPACING && fs == NONE as usize {
                    fs = k - popped as usize;
                }
            }
            if m != moved {
                self.log_change(id, k - popped as usize, m - moved);
                moved = m;
            }
            any |= m > 0;
        }
        if !any {
            return self.fall_asleep(id);
        }
        let s = &mut self.segs[id as usize];
        (s.m0, s.tv) = (m0 as u8, moved as u8);
        s.back = (s.back as i32 + moved) as u16;
        if popped {
            s.head = if s.head as usize + 1 == s.cap() { 0 } else { s.head + 1 };
            s.n -= 1;
        }
        s.g0 = g_front.max(0) as u16;
        if s.n == 0 {
            s.back = s.len;
        }
        s.fs = fs.min(s.n as usize).max(1) as u16;
        if !tight {
            s.flags &= !TIGHT;
        }
        self.wake_feeders(id);
        self.mark_dirty(id);
    }

    /// The front fell short by `left`: items behind close up their gaps.
    /// Returns what is left for the last item, and the first one that closed up.
    /// Only looks at those before `n`. Amortised O(1): `fs` only moves towards
    /// the back.
    #[inline(always)]
    pub(crate) fn absorb(&mut self, id: u32, mut left: i32, popped: bool, n: usize) -> (i32, usize) {
        let s = &self.segs[id as usize];
        let mut k = s.fs as usize;
        let mut mover = 0;
        while k < n {
            let i = self.segs[id as usize].at(k);
            let slack = self.ring[i].gap as i32 - SPACING;
            if slack > 0 {
                let a = slack.min(left);
                mover = if mover == 0 { k } else { mover };
                self.ring[i].gap -= a as u16;
                left -= a;
                self.log_change(id, k - popped as usize, a);
                if left == 0 {
                    break;
                }
            }
            k += 1;
        }
        self.segs[id as usize].fs = k as u16;
        (left, mover)
    }

    fn step_cut(&mut self, idx: u32) {
        let c = self.cuts[idx as usize].clone();
        self.sleep_slot(c.slot);
        if !c.occupied {
            return;
        }
        // Parked in this very tick, it goes on with the rest of its step.
        let want = if c.at == self.now as u32 { c.want } else { c.speed } as i32;
        let reach = c.speed as i32 - want;
        let done = if c.side {
            self.exit_side(c.src, c.tgt, c.entry as i32, want, reach, c.payload).is_some()
        } else if let Some(p) = self.aim_across(c.tgt, want) {
            let to = self.place(c.tgt, p, c.payload, reach + p);
            self.crossed(c.src, to, c.payload);
            true
        } else {
            false
        };
        if done {
            self.use_turn(c.slot);
            let node = &mut self.cuts[idx as usize];
            node.occupied = false;
            node.waited = false;
            self.hand_freed(c.src, c.waited);
        } else {
            self.await_room(TAG_CUT | idx);
        }
    }
    /// Where an item in a hand goes down at the start of `tgt`. Unlike a lane's
    /// front, it may do so at 0: it stands there already, and a crammed loop
    /// needs the place it leaves.
    fn aim_across(&self, tgt: u32, want: i32) -> Option<i32> {
        if self.shut(tgt) {
            return None;
        }
        Some(want.min(self.clearance(tgt) - SPACING)).filter(|p| *p >= 0)
    }
    fn use_turn(&mut self, slot: u32) {
        self.was[slot as usize >> 6] |= 1 << (slot & 63);
    }

    fn step_split_hands(&mut self, idx: u32) {
        let l = &self.lanes[idx as usize];
        let (slot, first) = (l.slot, l.first_input());
        self.sleep_slot(slot);
        let mut stuck = false;
        for i in [first, 1 - first] {
            let l = &self.lanes[idx as usize];
            if !l.occupied[i] {
                continue;
            }
            let speed = self.segs[l.ins[i] as usize].speed;
            let want = if l.hand_at[i] == self.now as u32 { l.hand_want[i] } else { speed };
            let (payload, src) = (l.hand[i], l.ins[i]);
            if self.exit_split(src, idx, i, want as i32, (speed - want) as i32, payload).is_some() {
                self.use_turn(slot);
                let l = &mut self.lanes[idx as usize];
                l.occupied[i] = false;
                let waited = core::mem::take(&mut l.waited[i]);
                self.hand_freed(src, waited);
            } else {
                stuck = true;
            }
        }
        if stuck {
            self.await_room(TAG_SPLIT | idx);
        }
    }

    /// Could anything of order entry `e` move as things stand?
    fn movable(&self, e: u32) -> bool {
        if e & TAG_CUT != 0 {
            let c = &self.cuts[(e & IDX) as usize];
            let want = c.speed as i32;
            return c.occupied && if c.side { self.aim_side(c.tgt, c.entry as i32, want) } else { self.aim_across(c.tgt, want) }.is_some();
        }
        if e & TAG_SPLIT != 0 {
            let l = &self.lanes[(e & IDX) as usize];
            return (0..2).any(|i| l.occupied[i] && self.aim_split(e & IDX, self.segs[l.ins[i] as usize].speed as i32, l.hand[i]).is_some());
        }
        self.able(e & IDX) != 0
    }
    /// Could the front item of `id` move, or leave?
    pub(crate) fn can_lead(&self, id: u32) -> bool {
        let s = &self.segs[id as usize];
        let (g0, speed) = (s.g0 as i32, s.speed as i32);
        let wall = if s.flags & HELD != 0 { self.front_wall(id) } else { None };
        match (wall, s.kind()) {
            (Some(w), _) => g0 > w,
            (_, START) => g0 > SPACING - self.clearance(s.next),
            (_, DEAD) => g0 > DEAD_END_INSET,
            _ if g0 > 0 => true,
            (_, SIDE) => self.aim_side(s.next, s.entry as i32, speed).is_some(),
            (_, SPLIT) => {
                let l = &self.lanes[s.next as usize];
                if l.cut { !l.occupied[s.entry as usize] } else { self.aim_split(s.next, speed, self.ring[s.at(0)].payload()).is_some() }
            }
            _ => !self.cuts[s.next as usize].occupied,
        }
    }

    /// The common case, a whole step with nothing in reach: the front stays
    /// `SPACING` from a joint, or short of the end where only that matters.
    /// False, changing nothing, if it is not that.
    #[inline(always)]
    fn slide(&mut self, id: u32) -> bool {
        let s = &mut self.segs[id as usize];
        let speed = s.speed as u16;
        let kind = s.flags & KIND;
        let near = if kind >= SIDE { speed } else { speed + SPACING as u16 };
        if s.n == 0 || s.g0 < near || s.flags & (TIGHT | HELD | UNEVEN) != 0 {
            return false;
        }
        s.flags &= !HAS_LOG;
        s.g0 -= speed;
        s.back += speed;
        (s.m0, s.tv) = (s.speed, s.speed);
        if s.flags & (WAITED | HAS_WAITERS) != 0 {
            self.wake_feeders(id);
            self.mark_dirty(id);
        }
        true
    }

    /// `step` in the second round.
    #[inline(never)]
    fn step_late(&mut self, slot: u32) {
        self.step(slot);
    }
    #[inline(always)]
    fn step(&mut self, slot: u32) {
        let entry = self.order[slot as usize];
        if entry & (TAG_CUT | TAG_SPLIT) != 0 {
            if entry & TAG_CUT != 0 {
                self.step_cut(entry & IDX);
            } else {
                self.step_split_hands(entry & IDX);
            }
            return;
        }
        let id = entry & IDX;
        if self.slide(id) {
            return;
        }
        let (w, other_bit) = ((slot + 1) as usize >> 6, 1u64 << ((slot + 1) & 63));
        let mut both = entry & TAG_FIRST != 0 && if self.second { self.fresh[w] } else { self.awake[w] } & other_bit != 0;
        if both && self.second && self.is_over(slot + 1) {
            self.fresh[w] &= !other_bit;
            both = false;
        }
        if both {
            // Both inputs of a splitter lane, side by side. Whose turn it is
            // only matters if both have an item leaving now.
            let other = self.order[slot as usize + 1] & IDX;
            let (a, b) = (&self.segs[id as usize], &self.segs[other as usize]);
            if a.g0 < a.speed as u16 && b.g0 < b.speed as u16 {
                let l = &self.lanes[a.next as usize];
                if l.first_input() != a.entry as usize {
                    if self.second {
                        self.fresh[w] &= !other_bit;
                        self.awake[w] |= other_bit;
                    } else {
                        self.skip = slot + 1;
                    }
                    self.step_seg(other);
                }
            }
        }
        self.step_seg(id);
    }

    /// Advances every awake lane by one tick. Returns the tokens of waiters
    /// whose condition came true (see [`BeltNet::wait`]); they are unregistered.
    /// Pending topology changes must have been committed.
    ///
    /// Lanes that are active at the start step first, downstream first; then
    /// those that slept and were let go by it, each once. So a queue that sets
    /// off moves as one, but a lane still closing up behind it finds the end of
    /// the queue where it stood, and follows a tick later.
    pub fn tick(&mut self) -> &[u32] {
        assert!(!self.topo_dirty, "commit() before tick()");
        self.now += 1;
        self.log.clear();
        self.woken.clear();
        self.woken.append(&mut self.carry);
        self.skip = NONE;
        if !self.doubts.is_empty() {
            self.settle_doubts();
        }
        self.was.clone_from(&self.awake);
        (self.second, self.scan, self.again) = (false, 0, usize::MAX);
        for w in 0..self.awake.len() {
            // Re-read the word each time: a step may let later slots join.
            let mut mask = !0u64;
            loop {
                let bits = self.awake[w] & mask;
                if bits == 0 {
                    break;
                }
                let b = bits.trailing_zeros();
                mask = (!0u64 << b) << 1;
                let slot = (w as u32) << 6 | b;
                if slot != self.skip {
                    self.at = slot;
                    self.step(slot);
                }
            }
        }
        self.second = true;
        let mut from = 0;
        while from < self.fresh.len() {
            self.again = usize::MAX;
            for w in from..self.fresh.len() {
                self.scan = w;
                let mut mask = !0u64;
                loop {
                    let bits = self.fresh[w] & mask;
                    if bits == 0 {
                        break;
                    }
                    let b = bits.trailing_zeros();
                    mask = (!0u64 << b) << 1;
                    self.fresh[w] &= !(1 << b);
                    let slot = (w as u32) << 6 | b;
                    if self.is_over(slot) {
                        continue;
                    }
                    self.awake[w] |= 1 << b;
                    self.step_late(slot);
                }
                if self.fresh[w] != 0 {
                    self.again = self.again.min(w); // behind itself, on a loop
                }
            }
            from = self.again;
        }
        for i in 0..self.late.len() {
            let e = self.late[i];
            if e & (TAG_CUT | TAG_SPLIT) == 0 && self.segs[e as usize].joint & MOUTHS != 0 {
                self.settle_lines(e);
            } else if self.movable(e) {
                self.wake_slot(self.slot_of(e));
                if e & (TAG_CUT | TAG_SPLIT) != 0 {
                    self.doubts.push(e); // asked again when the tick starts
                }
            } else {
                self.await_room(e);
            }
        }
        self.late.clear();
        if !self.dirty.is_empty() {
            self.check_waiters();
        }
        self.watches.publish();
        &self.woken
    }

    /// After loading, when everything is awake: puts all hands to sleep but
    /// `hands`, and gives the segments their state back.
    pub(crate) fn lull(&mut self, states: &[(u32, u8, u64)], hands: &[u32]) {
        self.doubts.clear();
        for i in 0..self.order.len() {
            let e = self.order[i];
            if e & (TAG_CUT | TAG_SPLIT) != 0 && !hands.contains(&e) {
                self.sleep_slot(i as u32);
                self.await_room(e);
            }
        }
        for &(id, state, act) in states {
            if state & 2 != 0 {
                self.segs[id as usize].flags |= DOUBT;
                self.doubts.push(id);
            }
            if state & 4 != 0 {
                self.set_active(id, act);
            } else if state & 1 == 0 {
                self.sleep_slot(self.segs[id as usize].slot);
            }
            if state != 3 && self.segs[id as usize].n > 0 {
                self.await_room(id);
            }
        }
        self.doubts.extend(hands);
    }

    pub fn stats(&self) -> Stats {
        let vec = |len: usize, size: usize| len * size;
        Stats {
            lines: (self.lines.len() - self.free_lines.len()) as u32,
            segments: (self.segs.len() - self.free_segs.len()) as u32,
            awake: self.awake.iter().map(|w| w.count_ones()).sum(),
            items: self.segs.iter().filter(|s| s.flags & LIVE != 0).map(|s| s.n as u32).sum::<u32>()
                + self.held_items().count() as u32,
            heap_bytes: vec(self.segs.capacity(), 32)
                + vec(self.cold.capacity(), 32)
                + vec(self.units.capacity(), core::mem::size_of::<Units>())
                + vec(self.ring.capacity(), 6)
                + vec(self.awake.capacity(), 8)
                + vec(self.order.capacity(), 4)
                + vec(self.feeds.capacity(), 4)
                + vec(self.lanes.capacity(), core::mem::size_of::<SplitLane>())
                + vec(self.lines.capacity(), core::mem::size_of::<Line>())
                + vec(self.splitters.capacity(), core::mem::size_of::<Splitter>())
                + vec(self.by_owner.capacity(), 10),
        }
    }
}

impl SplitLane {
    #[inline]
    fn first_input(&self) -> usize {
        if self.in_prio < 2 {
            self.in_prio as usize
        } else {
            self.in_turn as usize
        }
    }
}
