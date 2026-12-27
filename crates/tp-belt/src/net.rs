//! Runtime storage and the per-tick pass.

use crate::access::Waiter;
use crate::geom::{DEAD_END_INSET, SPLITTER_ENTRY};
use crate::topo::{Line, Seed, Spill, Splitter, L_HOLD};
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
    /// Units the parked item may still move.
    pub want: u8,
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
    pub hand_want: [u8; 2],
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
    pub(crate) awake: Vec<u64>,
    pub(crate) order: Vec<u32>,
    /// Second half of a splitter input pair already handled this tick.
    pub(crate) skip: u32,
    // warm
    pub(crate) cold: Vec<SegCold>,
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
    fn sleep_slot(&mut self, slot: u32) {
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

    /// Wakes whatever sleeps on `id`'s tail.
    #[inline]
    pub(crate) fn wake_feeders(&mut self, id: u32) {
        let s = &mut self.segs[id as usize];
        if s.flags & WAITED == 0 {
            return;
        }
        s.flags &= !WAITED;
        let c = &self.cold[id as usize];
        for i in c.feed_start..c.feed_start + c.feed_n {
            let f = self.feeds[i as usize];
            let slot = self.slot_of(f);
            self.wake_slot(slot);
        }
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
    fn front_wall(&self, id: u32) -> Option<i32> {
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

    /// The hand at the end of `src` was emptied.
    fn hand_freed(&mut self, src: u32, waited: bool) {
        if waited {
            let slot = self.segs[src as usize].slot;
            self.wake_slot(slot);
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
        let slot = s.slot;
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
        self.wake_slot(slot);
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
        if p < 1 || a.behind.is_some_and(|b| b >= p) {
            return None;
        }
        let to = self.place(tgt, p, payload, (reach + p - e).max(0));
        self.crossed(src, to, payload);
        self.recheck(tgt);
        Some(p - e)
    }

    /// Same for a splitter lane: picks the output. The item lands a step past
    /// `SPLITTER_ENTRY`, or right behind the item ahead if that is nearer.
    fn exit_split(&mut self, src: u32, lane: u32, input: usize, want: i32, reach: i32, payload: u32) -> Option<i32> {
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
                let l = &mut self.lanes[lane as usize];
                l.out_turn = 1 - o as u8;
                l.in_turn = 1 - input as u8;
                let moved = (reach + p - SPLITTER_ENTRY).max(0);
                let to = if some {
                    // Behind what is there: `p < room == back`.
                    self.push_back(outs[o], p, payload, moved);
                    outs[o]
                } else {
                    self.place(outs[o], p, payload, moved)
                };
                self.crossed(src, to, payload);
                return Some(p);
            }
        }
        None
    }

    /// Front item of `id` reaches the end with `want > 0` units left.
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
                let slot = l.slot;
                self.wake_slot(slot);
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
                debug_assert_eq!(c.speed, speed);
                let slot = c.slot;
                self.wake_slot(slot);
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
        let (slot, kind, next, entry) = (s.slot, s.kind(), s.next, s.entry);
        self.sleep_slot(slot);
        match kind {
            START | SIDE => self.wait_on(next),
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
        let s = &mut self.segs[id as usize];
        s.flags &= !HAS_LOG;
        let n = s.n as usize;
        if n == 0 {
            let slot = s.slot;
            self.sleep_slot(slot);
            self.wake_feeders(id);
            return;
        }
        let speed = s.speed as i32;
        let g0 = s.g0 as i32;
        // `front` is the new distance to the end, negative once handed over.
        let mut front = g0 - speed;
        let mut popped = false;
        let special = s.flags & (TIGHT | HELD);
        let wall = if special & HELD != 0 { self.front_wall(id) } else { None };
        if let Some(w) = wall {
            front = front.max(w).min(g0);
        } else if front < SPACING {
            let s = &self.segs[id as usize];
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
        if special != 0 {
            return self.follow(id, front, popped);
        }
        let m0 = g0 - front;
        let mut left = speed - m0;
        if left > 0 && n > 1 {
            left = self.absorb(id, left, popped);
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
        if s.flags & (WAITED | HAS_WAITERS) != 0 {
            self.wake_feeders(id);
            self.mark_dirty(id);
        }
    }

    /// Rest of `step_seg` for a lane with close pairs or held lines, one item at
    /// a time. An
    /// item closer than `SPACING` to the one ahead waits until the distance has
    /// opened, so such pairs last only while something blocks them.
    #[cold]
    fn follow(&mut self, id: u32, front: i32, popped: bool) {
        let s = &self.segs[id as usize];
        let (n, len, speed, g0) = (s.n as usize, s.len as i32, s.speed as i32, s.g0 as i32);
        // An item that left through a side entry or splitter holds nobody back.
        let free = popped && s.kind() != START;
        let m0 = g0 - front;
        let mut moved = m0;
        let mut any = popped || m0 > 0;
        // The line the item is on, and where a held line further along ends the
        // way, as a distance from the end.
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
            any |= m > 0;
            ahead = new;
        }
        if !any {
            return self.fall_asleep(id);
        }
        let s = &mut self.segs[id as usize];
        s.m0 = m0 as u8;
        s.tv = moved as u8;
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
        self.wake_feeders(id);
        self.mark_dirty(id);
    }

    /// The front fell short by `left`: items behind close up their gaps.
    /// Returns what is left for the last item. Amortised O(1): `fs` only moves
    /// towards the back.
    fn absorb(&mut self, id: u32, mut left: i32, popped: bool) -> i32 {
        let s = &self.segs[id as usize];
        let n = s.n as usize;
        let mut k = s.fs as usize;
        while k < n {
            let i = self.segs[id as usize].at(k);
            let slack = self.ring[i].gap as i32 - SPACING;
            if slack > 0 {
                let a = slack.min(left);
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
        left
    }

    fn step_cut(&mut self, idx: u32) {
        let c = self.cuts[idx as usize].clone();
        self.sleep_slot(c.slot);
        if !c.occupied {
            // Woken by the target on behalf of whoever looks across the cut.
            self.wake_feeders(c.src);
            return;
        }
        let want = c.want as i32;
        let reach = (c.speed - c.want) as i32;
        let done = if c.side {
            self.exit_side(c.src, c.tgt, c.entry as i32, want, reach, c.payload).is_some()
        } else if self.shut(c.tgt) {
            false
        } else {
            let p = want.min(self.clearance(c.tgt) - SPACING);
            // Unlike a lane's front, a parked item may go down at 0: it stands
            // there already, and a crammed loop needs the place it leaves.
            if p >= 0 {
                let to = self.place(c.tgt, p, c.payload, reach + p);
                self.crossed(c.src, to, c.payload);
            }
            p >= 0
        };
        let node = &mut self.cuts[idx as usize];
        if done {
            node.occupied = false;
            node.waited = false;
            self.hand_freed(c.src, c.waited);
        } else {
            node.want = c.speed;
            self.wait_on(c.tgt);
        }
    }

    fn step_split_hands(&mut self, idx: u32) {
        let l = &self.lanes[idx as usize];
        let (slot, first) = (l.slot, l.first_input());
        self.sleep_slot(slot);
        for i in [first, 1 - first] {
            let l = &self.lanes[idx as usize];
            if !l.occupied[i] {
                continue;
            }
            let speed = self.segs[l.ins[i] as usize].speed;
            let (want, payload, outs, src) = (l.hand_want[i], l.hand[i], l.outs, l.ins[i]);
            let done = self.exit_split(src, idx, i, want as i32, (speed - want) as i32, payload).is_some();
            let l = &mut self.lanes[idx as usize];
            if done {
                l.occupied[i] = false;
                let waited = core::mem::take(&mut l.waited[i]);
                self.hand_freed(src, waited);
            } else {
                l.hand_want[i] = speed;
                for o in outs {
                    if o != NONE {
                        self.wait_on(o);
                    }
                }
            }
        }
    }

    /// The common case, a whole step with nothing in reach: the front stays
    /// `SPACING` from a joint, or short of the end where only that matters, and
    /// nobody waits for the tail. False, changing nothing, if it is not that.
    #[inline(always)]
    fn slide(&mut self, id: u32) -> bool {
        let s = &mut self.segs[id as usize];
        let speed = s.speed as u16;
        let kind = s.flags & KIND;
        let near = if kind >= SIDE { speed } else { speed + SPACING as u16 };
        if s.n == 0 || s.g0 < near || s.flags & (TIGHT | WAITED | HAS_WAITERS | HELD) != 0 {
            return false;
        }
        s.flags &= !HAS_LOG;
        s.g0 -= speed;
        s.back += speed;
        (s.m0, s.tv) = (s.speed, s.speed);
        true
    }

    #[inline]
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
        if entry & TAG_FIRST != 0 && self.is_awake(slot + 1) {
            // Both inputs of a splitter lane, side by side. Whose turn it is
            // only matters if both have an item leaving now.
            let other = self.order[slot as usize + 1] & IDX;
            let (a, b) = (&self.segs[id as usize], &self.segs[other as usize]);
            if a.g0 < a.speed as u16 && b.g0 < b.speed as u16 {
                let l = &self.lanes[a.next as usize];
                if l.first_input() != a.entry as usize {
                    self.skip = slot + 1;
                    self.step_seg(other);
                }
            }
        }
        self.step_seg(id);
    }

    /// Advances every awake lane by one tick. Returns the tokens of waiters
    /// whose condition came true (see [`BeltNet::wait`]); they are unregistered.
    /// Pending topology changes must have been committed.
    pub fn tick(&mut self) -> &[u32] {
        assert!(!self.topo_dirty, "commit() before tick()");
        self.now += 1;
        self.log.clear();
        self.woken.clear();
        self.woken.append(&mut self.carry);
        self.skip = NONE;
        for w in 0..self.awake.len() {
            // Re-read the word each time: a step may wake later slots.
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
                    self.step(slot);
                }
            }
        }
        if !self.dirty.is_empty() {
            self.check_waiters();
        }
        self.watches.publish();
        &self.woken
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
