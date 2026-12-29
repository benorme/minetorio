//! Lines, links and splitters, and how they become segments.
//!
//! Edits are recorded and applied by [`BeltNet::commit`]: segments that contain
//! an edited line are dissolved and rebuilt (at most a few times `SEG_CAP`),
//! then the processing order is recomputed for the connected parts of the
//! network they belong to. Parts are independent, so each owns a run of places
//! in the order; a new run goes to the end and leaves holes behind.
//!
//! # Processing order
//! A depth-first walk from the lanes that end nowhere, in ascending line order,
//! going upstream: a lane, then its straight feeder with everything behind it,
//! then its side feeders by (entry, line). The two inputs of a splitter lane
//! come next to each other once both outputs are placed. The order depends on
//! lines only, never on where segments were cut.
//!
//! A line shorter than one step is always joined to its seamless feeder, even
//! past the cap; otherwise items would pause at its end depending on the cap.
//!
//! What remains is upstream of a cycle. Starting from the lowest remaining line
//! we walk downstream until the cycle closes and cut it at its lowest line that
//! leaves through a side entry or splitter, or at its lowest line if it has
//! none. The cut edge gets a hand (see `CutNode`), placed directly after the
//! edge's targets.

use crate::net::*;
use crate::units::Units;
use crate::{BeltNet, LineId, Loc, Payload, SegId, SplitterId, MAX_SPEED, SEG_CAP, SPACING};
use tp_base::EntityId;

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct LineDesc {
    pub owner: EntityId,
    /// Which of the owner's lines this is.
    pub index: u8,
    /// Units per tick, `1..=MAX_SPEED`.
    pub speed: u8,
    /// Units, `1..=32768`.
    pub len: u16,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct SplitterConfig {
    /// Side (0 left, 1 right) served first, if any.
    pub in_prio: Option<u8>,
    /// Side filled first, if any. With a filter: the side matching items go to.
    pub out_prio: Option<u8>,
    /// `(key, mask)`: payloads with `payload & mask == key` go only to the
    /// `out_prio` side (left if unset), all others only to the other side.
    pub filter: Option<(u32, u32)>,
}

impl SplitterConfig {
    pub const NONE: SplitterConfig = SplitterConfig { in_prio: None, out_prio: None, filter: None };
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum TopoError {
    BadLine,
    BadLength,
    BadSpeed,
    BadEntry,
    /// The line already takes part in a splitter, or would be fed twice.
    InUse,
}

/// An item that lost its place in a `commit`: its line was removed.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Spill {
    pub owner: EntityId,
    pub index: u8,
    pub payload: Payload,
}

// Line.flags
pub(crate) const L_LIVE: u8 = 1;
/// Fed by a splitter: `feed` holds the split lane.
pub(crate) const L_FROM_SPLIT: u8 = 2;
/// Never merge with the line downstream: a cycle is cut here, or an item
/// stood exactly at that line's start at the last commit.
pub(crate) const L_BREAK: u8 = 4;
/// Queued for rebuilding.
pub(crate) const L_TOUCHED: u8 = 8;
/// Stands still, see `set_hold`.
pub(crate) const L_HOLD: u8 = 16;
/// Has an entry in `Watches::of`.
pub(crate) const L_WATCHED: u8 = 32;
/// While its segment is built anew: it slept, and nobody touched it.
pub(crate) const L_SLEPT: u8 = 64;
// Line.kind
pub(crate) const T_NONE: u8 = 0;
pub(crate) const T_LINE: u8 = 1;
/// `tgt` is a split lane, `entry` the input side.
pub(crate) const T_SPLIT: u8 = 2;

#[derive(Clone, Debug)]
pub(crate) struct Line {
    pub owner: u32,
    /// Next line of the same owner.
    pub sibling: u32,
    pub seg: u32,
    /// Next line upstream in the same segment.
    pub up: u32,
    pub tgt: u32,
    /// Head of the feeder list, ordered by (entry, line).
    pub feed: u32,
    pub feed_next: u32,
    pub len: u16,
    /// Start of this line within its segment.
    pub off: u16,
    pub entry: u16,
    pub speed: u8,
    pub index: u8,
    pub kind: u8,
    pub flags: u8,
}

#[derive(Clone, Debug)]
pub(crate) struct Splitter {
    pub live: bool,
    pub owner: u32,
    /// `[side][lane]`
    pub ins: [[u32; 2]; 2],
    pub outs: [[u32; 2]; 2],
}

struct Loose {
    line: u32,
    off: u16,
    payload: u32,
}

#[derive(Clone, Debug)]
pub(crate) struct Seed {
    line: u32,
    pos: u16,
    payload: u32,
    /// The line's length when `pos` was given.
    len: u16,
}

impl BeltNet {
    pub fn new() -> Self {
        Self::with_segment_cap(SEG_CAP)
    }

    /// The cap (in units) only affects speed, never behaviour.
    pub fn with_segment_cap(cap: u32) -> Self {
        BeltNet { cap: cap.clamp(1, 32768), ..Default::default() }
    }

    // ---- editing ----

    pub fn add_line(&mut self, d: LineDesc) -> Result<LineId, TopoError> {
        check_len_speed(d.len, d.speed)?;
        let line = Line {
            owner: d.owner.0,
            sibling: self.by_owner.get(&d.owner.0).copied().unwrap_or(NONE),
            seg: NONE,
            up: NONE,
            tgt: NONE,
            feed: NONE,
            feed_next: NONE,
            len: d.len,
            off: 0,
            entry: 0,
            speed: d.speed,
            index: d.index,
            kind: T_NONE,
            flags: L_LIVE,
        };
        let id = match self.free_lines.pop() {
            Some(i) => {
                self.lines[i as usize] = line;
                i
            }
            None => {
                self.lines.push(line);
                self.lines.len() as u32 - 1
            }
        };
        self.by_owner.insert(d.owner.0, id);
        self.touch(id);
        Ok(LineId(id))
    }

    /// Changes length and speed. Items keep their relative place on the line,
    /// so on a shorter one they stand closer together: in the export, items on
    /// shortened lines are 64 times the ratio of the lengths apart. The
    /// distance opens again once they move.
    pub fn set_line(&mut self, line: LineId, len: u16, speed: u8) -> Result<(), TopoError> {
        self.check(line)?;
        check_len_speed(len, speed)?;
        let l = &mut self.lines[line.idx()];
        if (l.len, l.speed) == (len, speed) {
            return Ok(());
        }
        let old = l.len;
        l.speed = speed;
        if old != len {
            l.len = len;
            if !self.resized.iter().any(|r| r.0 == line.0) {
                self.resized.push((line.0, old));
            }
        }
        // Entries past the new end move to the end.
        let mut f = if l.flags & L_FROM_SPLIT != 0 { NONE } else { l.feed };
        while f != NONE {
            let next = self.lines[f as usize].feed_next;
            self.lines[f as usize].entry = self.lines[f as usize].entry.min(len);
            f = next;
        }
        self.touch(line.0);
        Ok(())
    }

    /// Makes `from` continue into `to` at `entry` units from its start, or end
    /// there if `to` is `None`. At `entry == 0` the lowest such feeder joins
    /// seamlessly; every other feeder waits for a gap.
    pub fn link(&mut self, from: LineId, to: Option<(LineId, u16)>) -> Result<(), TopoError> {
        self.check(from)?;
        if self.lines[from.idx()].kind == T_SPLIT {
            return Err(TopoError::InUse);
        }
        if let Some((t, e)) = to {
            self.check(t)?;
            let tl = &self.lines[t.idx()];
            if e > tl.len {
                return Err(TopoError::BadEntry);
            }
            if tl.flags & L_FROM_SPLIT != 0 {
                return Err(TopoError::InUse);
            }
            let l = &self.lines[from.idx()];
            if l.kind == T_LINE && l.tgt == t.0 && l.entry == e {
                return Ok(());
            }
        }
        self.unlink(from.0);
        if let Some((t, e)) = to {
            let l = &mut self.lines[from.idx()];
            l.kind = T_LINE;
            l.tgt = t.0;
            l.entry = e;
            // Sorted insert.
            let (mut prev, mut cur) = (NONE, self.lines[t.idx()].feed);
            while cur != NONE && (self.lines[cur as usize].entry, cur) < (e, from.0) {
                prev = cur;
                cur = self.lines[cur as usize].feed_next;
            }
            self.lines[from.idx()].feed_next = cur;
            if prev == NONE {
                self.lines[t.idx()].feed = from.0;
            } else {
                self.lines[prev as usize].feed_next = from.0;
            }
            self.touch(t.0);
        }
        Ok(())
    }

    /// Stops a line or lets it go. While held, its items stay where they are and
    /// nothing comes in from upstream, so the lanes behind fill up and sleep.
    /// It stays linked, and machines can still take from it and insert. Takes
    /// effect at once, without a `commit`.
    pub fn set_hold(&mut self, line: LineId, hold: bool) -> Result<(), TopoError> {
        self.check(line)?;
        let l = &mut self.lines[line.idx()];
        if (l.flags & L_HOLD != 0) == hold {
            return Ok(());
        }
        l.flags ^= L_HOLD;
        let id = l.seg;
        if id == NONE {
            return Ok(()); // the commit that places it will see
        }
        let any = self.held_from(id) < FAR;
        let s = &mut self.segs[id as usize];
        s.flags = s.flags & !HELD | if any { HELD } else { 0 };
        let slot = s.slot;
        if slot != NONE {
            let p = self.lines[line.idx()].off as i32 + 1;
            self.hit(id, p);
            if self.segs[id as usize].joint & MOUTHS != 0 {
                self.segs[id as usize].joint |= LOOSE;
                self.doubt(id);
            }
            self.stir_feeders(id, false);
        }
        self.recheck(id);
        self.recheck_ahead(id);
        self.recheck_behind(id);
        self.mark_dirty(id);
        Ok(())
    }

    pub fn is_held(&self, line: LineId) -> bool {
        self.check(line).is_ok() && self.lines[line.idx()].flags & L_HOLD != 0
    }

    fn unlink(&mut self, from: u32) {
        self.touch(from);
        let l = &mut self.lines[from as usize];
        l.flags &= !L_BREAK;
        if l.kind != T_LINE {
            return;
        }
        let (t, next) = (l.tgt, l.feed_next);
        l.kind = T_NONE;
        l.tgt = NONE;
        l.entry = 0;
        l.feed_next = NONE;
        if self.lines[t as usize].feed == from {
            self.lines[t as usize].feed = next;
        } else {
            let mut p = self.lines[t as usize].feed;
            while self.lines[p as usize].feed_next != from {
                p = self.lines[p as usize].feed_next;
            }
            self.lines[p as usize].feed_next = next;
        }
        self.touch(t);
    }

    /// Joins lines through a splitter. Arrays are `[side][lane]`, side 0 being
    /// the left half; `LineId::NONE` marks a missing line. Inputs must have no
    /// target and outputs no feeder yet.
    pub fn add_splitter(
        &mut self,
        ins: [[LineId; 2]; 2],
        outs: [[LineId; 2]; 2],
        cfg: SplitterConfig,
    ) -> Result<SplitterId, TopoError> {
        let mut owner = NONE;
        let mut seen = [NONE; 8];
        for (i, (l, input)) in ins.iter().flatten().map(|l| (l, true)).chain(outs.iter().flatten().map(|l| (l, false))).enumerate() {
            if l.is_none() {
                continue;
            }
            self.check(*l)?;
            let line = &self.lines[l.idx()];
            let used = if input { line.kind != T_NONE } else { line.feed != NONE };
            if used || seen.contains(&l.0) {
                return Err(TopoError::InUse);
            }
            seen[i] = l.0;
            if owner == NONE {
                owner = line.owner;
            }
        }
        let raw = |a: [[LineId; 2]; 2]| a.map(|s| s.map(|l| l.0));
        let sp = Splitter { live: true, owner, ins: raw(ins), outs: raw(outs) };
        let lane = SplitLane {
            ins: [NONE; 2],
            outs: [NONE; 2],
            slot: NONE,
            key: 0,
            mask: 0,
            hand: [0; 2],
            hand_want: [0; 2],
            hand_at: [0; 2],
            occupied: [false; 2],
            waited: [false; 2],
            // The first piece goes right. Measured: with one belt in, and with an arm that lays on it.
            out_turn: 1,
            in_turn: 0,
            in_prio: 2,
            out_prio: 2,
            cut: false,
            pending: 0,
        };
        let id = match self.free_splitters.pop() {
            Some(i) => {
                self.splitters[i as usize] = sp;
                self.lanes[i as usize * 2] = lane.clone();
                self.lanes[i as usize * 2 + 1] = lane;
                i
            }
            None => {
                self.splitters.push(sp);
                self.lanes.push(lane.clone());
                self.lanes.push(lane);
                self.splitters.len() as u32 - 1
            }
        };
        for lane in 0..2 {
            for side in 0..2 {
                let (i, o) = (ins[side][lane], outs[side][lane]);
                if i.is_some() {
                    self.touch(i.0);
                    let l = &mut self.lines[i.idx()];
                    l.kind = T_SPLIT;
                    l.tgt = id * 2 + lane as u32;
                    l.entry = side as u16;
                }
                if o.is_some() {
                    self.touch(o.0);
                    let l = &mut self.lines[o.idx()];
                    l.flags |= L_FROM_SPLIT;
                    l.feed = id * 2 + lane as u32;
                }
            }
        }
        self.topo_dirty = true;
        self.configure_splitter(SplitterId(id), cfg);
        Ok(SplitterId(id))
    }

    /// Lanes out of a splitter that does not cram let go only what has room.
    fn set_gate(&mut self, lane: u32) {
        let l = &self.lanes[lane as usize];
        let gate = if l.in_prio < 2 { 0 } else { GATE };
        for o in l.outs.into_iter().filter(|o| *o != NONE) {
            let s = &mut self.segs[o as usize];
            s.joint = s.joint & !GATE | gate;
        }
    }

    /// Takes effect at once; no `commit` needed.
    pub fn configure_splitter(&mut self, id: SplitterId, cfg: SplitterConfig) {
        for lane in id.idx() * 2..id.idx() * 2 + 2 {
            let l = &mut self.lanes[lane];
            let (key, mask) = cfg.filter.unwrap_or((0, 0));
            l.key = key & mask;
            l.mask = mask;
            l.in_prio = cfg.in_prio.map_or(2, |s| s & 1);
            l.out_prio = cfg.out_prio.map_or(2, |s| s & 1);
            self.set_gate(lane as u32);
            if self.topo_dirty {
                continue; // everything wakes at commit
            }
            // What was blocked under the old rules may pass now.
            let l = &self.lanes[lane];
            let (ins, slot) = (l.ins, l.slot);
            if slot != NONE {
                self.stir(TAG_SPLIT | lane as u32, false);
            }
            for i in ins {
                if i != NONE {
                    self.stir(i, false);
                }
            }
        }
    }

    /// Whose turn it is on lane 0 (left) or 1: `(input, output)` sides tried
    /// first next time, where no priority or filter decides.
    pub fn splitter_turn(&self, id: SplitterId, lane: u8) -> (u8, u8) {
        let l = &self.lanes[id.idx() * 2 + (lane & 1) as usize];
        (l.in_turn, l.out_turn)
    }

    /// Sets it. Part of the state the game does not reveal, so an importer that
    /// learns it some other way can put it here.
    pub fn set_splitter_turn(&mut self, id: SplitterId, lane: u8, input: u8, output: u8) {
        let l = &mut self.lanes[id.idx() * 2 + (lane & 1) as usize];
        (l.in_turn, l.out_turn) = (input & 1, output & 1);
    }

    /// The lines on which something may go that is put on `line`, if that leaves a splitter: that whose turn it is first, unless a
    /// filter or a side that comes first decides. `NONE` for the second if there is but one. `None` for any other line.
    pub fn exits(&self, line: LineId, payload: Payload) -> Option<[LineId; 2]> {
        let l = &self.lines[line.idx()];
        if l.flags & L_FROM_SPLIT == 0 {
            return None;
        }
        let lane = &self.lanes[l.feed as usize];
        let outs = &self.splitters[l.feed as usize / 2].outs;
        let out = |side: usize| LineId(outs[side][l.feed as usize & 1]);
        if lane.mask != 0 {
            let side = (lane.out_prio == 1) as usize;
            let side = if payload.0 & lane.mask == lane.key { side } else { 1 - side };
            return Some([out(side), LineId::NONE]);
        }
        let first = if lane.out_prio < 2 { lane.out_prio } else { lane.out_turn } as usize;
        Some([out(first), out(1 - first)])
    }
    /// Something was put on an exit that `exits` named.
    pub fn took_exit(&mut self, line: LineId) {
        let feed = self.lines[line.idx()].feed as usize;
        self.lanes[feed].out_turn = (self.splitters[feed / 2].outs[0][feed & 1] == line.0) as u8;
    }

    pub fn remove_splitter(&mut self, id: SplitterId) {
        let Some(s) = self.splitters.get_mut(id.idx()).filter(|s| s.live) else { return };
        s.live = false;
        let s = s.clone();
        for lane in 0..2 {
            for side in 0..2 {
                let (i, o) = (s.ins[side][lane], s.outs[side][lane]);
                let l = &mut self.lanes[id.idx() * 2 + lane];
                if core::mem::take(&mut l.occupied[side]) {
                    let payload = Payload(l.hand[side]);
                    self.spilled.push(Spill { owner: EntityId(s.owner), index: 0, payload });
                    self.crossed_line(s.ins[side][lane], NONE, payload.0);
                }
                if i != NONE {
                    self.touch(i);
                    let l = &mut self.lines[i as usize];
                    l.kind = T_NONE;
                    l.tgt = NONE;
                    l.entry = 0;
                }
                if o != NONE {
                    self.touch(o);
                    let l = &mut self.lines[o as usize];
                    l.flags &= !L_FROM_SPLIT;
                    l.feed = NONE;
                }
            }
        }
        for k in id.idx() * 2..id.idx() * 2 + 2 {
            let slot = core::mem::replace(&mut self.lanes[k].slot, NONE);
            self.vacate(slot);
            (self.lanes[k].ins, self.lanes[k].outs) = ([NONE; 2], [NONE; 2]);
            self.lanes[k].cut = false;
        }
        self.free_splitters.push(id.0);
        self.topo_dirty = true;
    }

    /// Removes a line, its links, and any splitter it is part of. Its items are
    /// spilled by the next `commit`; the id is reused only after that.
    pub fn remove_line(&mut self, line: LineId) -> Result<(), TopoError> {
        self.check(line)?;
        let l = &self.lines[line.idx()];
        if l.kind == T_SPLIT {
            self.remove_splitter(SplitterId(l.tgt / 2));
        }
        let l = &self.lines[line.idx()];
        if l.flags & L_FROM_SPLIT != 0 {
            self.remove_splitter(SplitterId(l.feed / 2));
        }
        while self.lines[line.idx()].feed != NONE {
            self.unlink(self.lines[line.idx()].feed);
        }
        self.unlink(line.0);
        let (owner, sibling) = (self.lines[line.idx()].owner, self.lines[line.idx()].sibling);
        let head = self.by_owner[&owner];
        if head == line.0 {
            if sibling == NONE {
                self.by_owner.remove(&owner);
            } else {
                self.by_owner.insert(owner, sibling);
            }
        } else {
            let mut p = head;
            while self.lines[p as usize].sibling != line.0 {
                p = self.lines[p as usize].sibling;
            }
            self.lines[p as usize].sibling = sibling;
        }
        self.lines[line.idx()].flags &= !L_LIVE;
        self.dead_lines.push(line.0);
        Ok(())
    }

    /// Queues an item for a line; the next `commit` puts it down. Items may
    /// stand closer than `SPACING`; they keep their places and the distance
    /// opens once they move. `pos` is on the line's length as it is now, after
    /// any `set_line`. For import.
    pub fn seed_item(&mut self, line: LineId, pos: u16, payload: Payload) -> Result<(), TopoError> {
        self.check(line)?;
        self.touch(line.0);
        let len = self.lines[line.idx()].len;
        self.seeds.push(Seed { line: line.0, pos: pos.min(len), payload: payload.0, len });
        Ok(())
    }

    pub(crate) fn check(&self, line: LineId) -> Result<(), TopoError> {
        match self.lines.get(line.idx()) {
            Some(l) if l.flags & L_LIVE != 0 => Ok(()),
            _ => Err(TopoError::BadLine),
        }
    }

    pub(crate) fn touch(&mut self, line: u32) {
        self.topo_dirty = true;
        let l = &mut self.lines[line as usize];
        if l.flags & L_TOUCHED == 0 {
            l.flags |= L_TOUCHED;
            self.touched.push(line);
        }
    }

    // ---- lookups ----

    /// The line `index` of `owner`. Keep the `LineId`; this walks a short list.
    pub fn line_of(&self, owner: EntityId, index: u8) -> Option<LineId> {
        let mut l = self.by_owner.get(&owner.0).copied().unwrap_or(NONE);
        while l != NONE {
            if self.lines[l as usize].index == index {
                return Some(LineId(l));
            }
            l = self.lines[l as usize].sibling;
        }
        None
    }

    /// Where a position on a line is stored. One array read; valid until the
    /// next `commit` that changes something (see [`BeltNet::version`]).
    #[inline]
    pub fn locate(&self, line: LineId, pos: i32) -> Loc {
        let l = &self.lines[line.idx()];
        Loc { seg: SegId(l.seg), pos: l.off as i32 + pos }
    }

    /// The line and position on it for a place in a segment.
    pub fn line_at(&self, loc: Loc) -> (LineId, i32) {
        let mut l = self.cold[loc.seg.idx()].last;
        loop {
            let line = &self.lines[l as usize];
            if line.up == NONE || loc.pos > line.off as i32 {
                return (LineId(l), loc.pos - line.off as i32);
            }
            l = line.up;
        }
    }

    /// `(line, start in segment, length)`, from the segment's end backwards, in
    /// step with [`BeltNet::items`].
    pub fn segment_lines(&self, seg: SegId) -> impl Iterator<Item = (LineId, u16, u16)> + '_ {
        let mut l = self.cold[seg.idx()].last;
        core::iter::from_fn(move || {
            let line = self.lines.get(l as usize)?;
            let r = (LineId(l), line.off, line.len);
            l = line.up;
            Some(r)
        })
    }

    pub fn line_desc(&self, line: LineId) -> LineDesc {
        let l = &self.lines[line.idx()];
        LineDesc { owner: EntityId(l.owner), index: l.index, speed: l.speed, len: l.len }
    }

    pub fn is_line(&self, line: LineId) -> bool {
        self.check(line).is_ok()
    }

    pub fn line_target(&self, line: LineId) -> Option<(LineId, u16)> {
        let l = &self.lines[line.idx()];
        (l.kind == T_LINE).then_some((LineId(l.tgt), l.entry))
    }

    pub fn segments(&self) -> impl Iterator<Item = SegId> + '_ {
        self.segs.iter().enumerate().filter(|(_, s)| s.flags & LIVE != 0).map(|(i, _)| SegId(i as u32))
    }

    /// Segments that are awake. After a tick, a segment whose items are not
    /// exactly where they were at the end of the tick before is awake, except
    /// near an edit; one that just came to rest was awake then.
    pub fn awake_segments(&self) -> impl Iterator<Item = SegId> + '_ {
        let slots = self.awake.iter().enumerate().flat_map(|(w, &bits)| {
            let mut left = bits;
            core::iter::from_fn(move || {
                let b = left.trailing_zeros();
                (left != 0).then(|| {
                    left &= left - 1;
                    w << 6 | b as usize
                })
            })
        });
        slots.map(|s| self.order[s]).filter(|e| e & (TAG_CUT | TAG_SPLIT) == 0).map(|e| SegId(e & IDX))
    }

    pub fn segment_len(&self, seg: SegId) -> i32 {
        self.segs[seg.idx()].len as i32
    }

    /// Changes whenever segments were rebuilt and stored `Loc`s went stale.
    pub fn version(&self) -> u32 {
        self.version
    }

    // ---- commit ----

    /// Feeds the start of its target with nobody else at entry 0 before it.
    pub(crate) fn is_straight(&self, l: u32) -> bool {
        let line = &self.lines[l as usize];
        line.kind == T_LINE && line.entry == 0 && self.lines[line.tgt as usize].feed == l
    }

    fn can_merge(&self, a: u32) -> bool {
        if !self.is_straight(a) || self.lines[a as usize].flags & L_BREAK != 0 {
            return false;
        }
        let t = &self.lines[self.lines[a as usize].tgt as usize];
        // A side-fed line starts its own segment, which keeps the search for a
        // gap at its entries short.
        let l = &self.lines[a as usize];
        let alike = (l.flags | t.flags) & L_WATCHED == 0 || self.same_watches(a, l.tgt);
        t.speed == l.speed && l.feed_next == NONE && alike
    }

    /// `a` leads into the ground: the game ends a lane there, although it goes
    /// straight on, see `tick`. Seen at every entrance of an underground belt,
    /// between its two stretches, and nowhere else but at splitters.
    fn is_mouth(&self, a: u32) -> bool {
        let l = &self.lines[a as usize];
        let t = &self.lines[l.tgt as usize];
        l.owner == t.owner && l.len.min(t.len) as i32 >= LONG
    }
    /// Straight on into a piece of the same line.
    fn is_soft(&self, a: u32) -> bool {
        self.is_straight(a) && self.lines[a as usize].speed == self.lines[self.lines[a as usize].tgt as usize].speed && !self.is_mouth(a)
    }

    /// Applies all edits since the last call and returns the items that lost
    /// their place. Waiters on rebuilt segments are reported by the next `tick`
    /// so their owners can look again.
    pub fn commit(&mut self) -> Vec<Spill> {
        if !self.topo_dirty {
            return Vec::new();
        }
        self.version = self.version.wrapping_add(1);
        let mut touched = core::mem::take(&mut self.touched);
        let edited = touched.len();
        // Pull in neighbours that would now share a segment.
        for i in 0..edited {
            let l = touched[i];
            if self.lines[l as usize].flags & L_LIVE == 0 {
                continue;
            }
            let line = &self.lines[l as usize];
            let mut near = [NONE; 2];
            if line.flags & L_FROM_SPLIT == 0 && line.feed != NONE && self.can_merge(line.feed) {
                near[0] = line.feed;
            }
            if self.can_merge(l) {
                near[1] = line.tgt;
            }
            for (k, x) in near.into_iter().enumerate() {
                if x == NONE || self.lines[x as usize].flags & L_TOUCHED != 0 {
                    continue;
                }
                let s = self.lines[x as usize].seg;
                let short = self.lines[if k == 0 { l } else { x } as usize].len < MAX_SPEED as u16;
                let fits = |s: u32| self.segs[s as usize].len as u32 + self.lines[l as usize].len as u32 <= self.cap;
                if s != NONE && (short || fits(s)) {
                    self.lines[x as usize].flags |= L_TOUCHED;
                    touched.push(x);
                }
            }
        }
        let mut items = Vec::new();
        let mut loose = Vec::new();
        for &l in &touched {
            self.lines[l as usize].flags &= !L_TOUCHED;
            let s = self.lines[l as usize].seg;
            if s != NONE {
                self.dissolve(s, &mut loose, &mut items);
            } else if self.lines[l as usize].flags & L_LIVE != 0 {
                loose.push(l);
            }
        }
        for &l in &touched[..edited] {
            self.lines[l as usize].flags &= !L_SLEPT;
        }
        let resized = core::mem::take(&mut self.resized);
        for it in &mut items {
            if let Some(&(_, old)) = resized.iter().find(|r| r.0 == it.line) {
                let len = self.lines[it.line as usize].len as u32;
                it.off = (it.off as u32 * len / old as u32).min(len) as u16;
            }
        }
        let mut came = Vec::new();
        // Seeds were placed knowing the length, unless it changed after them.
        for s in self.seeds.drain(..) {
            let len = self.lines[s.line as usize].len as u32;
            let off = (s.pos as u32 * len / s.len as u32) as u16;
            came.push((s.line, s.payload));
            items.push(Loose { line: s.line, off, payload: s.payload });
        }
        for &l in &loose {
            self.lines[l as usize].flags &= !L_BREAK;
        }
        for (l, p) in came {
            self.crossed_line(NONE, l, p);
        }
        self.settle(&mut items);
        let mut fresh = Vec::new();
        self.chain(&loose, &mut fresh);
        self.refill(items);
        for l in core::mem::take(&mut self.dead_lines) {
            self.drop_watched(l);
            self.free_lines.push(l);
        }
        // Finding a new pure cycle may ask for one more cut in a segment.
        let (parts, order) = loop {
            let parts = self.connected(&fresh);
            let mut order = Vec::with_capacity(parts.len());
            let breaks = self.build_order(&parts, &mut order);
            if breaks.is_empty() {
                break (parts, order);
            }
            let (mut loose, mut items) = (Vec::new(), Vec::new());
            for l in breaks {
                self.lines[l as usize].flags |= L_BREAK;
                let s = self.lines[l as usize].seg;
                if s != NONE {
                    self.dissolve(s, &mut loose, &mut items);
                }
            }
            self.chain(&loose, &mut fresh);
            self.refill(items);
        };
        if !self.gone.is_empty() {
            let mut gone = core::mem::take(&mut self.gone);
            gone.sort_unstable();
            self.release_strays(&gone, &parts);
        }
        self.install(&parts, order);
        if fresh.len() == self.segs.len() - self.free_segs.len() {
            self.renumber();
        } else if self.holes as usize > self.order.len() / 2 {
            self.pack_order();
        }
        if self.stale_feeds as usize > self.feeds.len() / 2 {
            self.pack_feeds();
        }
        self.pack_mouths();
        self.topo_dirty = false;
        core::mem::take(&mut self.spilled)
    }

    /// Everything linked to `from`, up- or downstream, in ascending order.
    fn connected(&mut self, from: &[u32]) -> Vec<u32> {
        self.scratch.resize(self.segs.len(), 0);
        let mut found: Vec<u32> = from.to_vec();
        for &s in from {
            self.scratch[s as usize] = 1;
        }
        let mut i = 0;
        let mut near: Vec<u32> = Vec::new();
        while i < found.len() {
            let c = &self.cold[found[i] as usize];
            i += 1;
            let (first, last) = (&self.lines[c.first as usize], &self.lines[c.last as usize]);
            let mut lanes = [NONE; 2];
            match last.kind {
                T_LINE => near.push(last.tgt),
                T_SPLIT => lanes[0] = last.tgt,
                _ => {}
            }
            if first.flags & L_FROM_SPLIT != 0 {
                lanes[1] = first.feed;
            } else {
                let mut f = first.feed;
                while f != NONE {
                    near.push(f);
                    f = self.lines[f as usize].feed_next;
                }
            }
            for k in lanes {
                if k != NONE {
                    let (sp, k) = (&self.splitters[k as usize / 2], k as usize & 1);
                    near.extend([sp.ins[0][k], sp.ins[1][k], sp.outs[0][k], sp.outs[1][k]].iter().filter(|l| **l != NONE));
                }
            }
            for l in near.drain(..) {
                let s = self.lines[l as usize].seg;
                if self.scratch[s as usize] == 0 {
                    self.scratch[s as usize] = 1;
                    found.push(s);
                }
            }
        }
        for &s in &found {
            self.scratch[s as usize] = 0;
        }
        found.sort_unstable();
        found
    }

    /// Takes a segment apart: its live lines go to `loose`, its items to `items`.
    fn dissolve(&mut self, s: u32, loose: &mut Vec<u32>, items: &mut Vec<Loose>) {
        for it in self.items(SegId(s), 0, i32::MAX) {
            let (line, off) = self.line_at(Loc { seg: SegId(s), pos: it.pos });
            items.push(Loose { line: line.0, off: off as u16, payload: it.payload.0 });
        }
        let placed = self.segs[s as usize].slot != NONE;
        let mut l = self.cold[s as usize].last;
        while l != NONE {
            let slept = placed && !self.is_active_at(s, self.lines[l as usize].off as i32 + 1);
            let line = &mut self.lines[l as usize];
            line.flags = line.flags & !L_SLEPT | if slept { L_SLEPT } else { 0 };
            let up = line.up;
            line.seg = NONE;
            line.up = NONE;
            if line.flags & L_LIVE != 0 {
                loose.push(l);
            }
            l = up;
        }
        self.release_waiters(s);
        self.gone.push(s);
        self.drop_cut(s);
        let slot = self.segs[s as usize].slot;
        self.vacate(slot);
        self.stale_feeds += self.cold[s as usize].feed_n;
        let seg = &mut self.segs[s as usize];
        let (base, cap) = (seg.base, seg.cap());
        seg.flags = 0;
        seg.n = 0;
        self.free_ring(base, cap);
        self.free_segs.push(s);
    }

    /// Groups loose lines into segments.
    fn chain(&mut self, loose: &[u32], fresh: &mut Vec<u32>) {
        for &start in loose {
            if self.lines[start as usize].seg != NONE {
                continue;
            }
            let mut head = start;
            loop {
                let line = &self.lines[head as usize];
                let f = line.feed;
                if line.flags & L_FROM_SPLIT != 0
                    || f == NONE
                    || f == start
                    || self.lines[f as usize].seg != NONE
                    || !self.can_merge(f)
                {
                    break;
                }
                head = f;
            }
            // Downstream from the head, a new segment whenever the cap is hit.
            let mut next = head;
            while next != NONE && self.lines[next as usize].seg == NONE {
                let id = match self.free_segs.pop() {
                    Some(i) => i,
                    None => {
                        self.segs.push(Seg {
                            base: 0, next: NONE, slot: NONE, g0: 0, back: 0, len: 0, n: 0,
                            head: 0, fs: 1, entry: 0, flags: 0, speed: 0, m0: 0, tv: 0, joint: 0,
                        });
                        self.cold.push(SegCold {
                            first: NONE, last: NONE, min_line: NONE, prev: NONE,
                            feed_start: 0, feed_n: 0, wait_head: NONE, wait_due: 0, log_head: NONE,
                        });
                        self.units.push(Units::default());
                        self.segs.len() as u32 - 1
                    }
                };
                fresh.push(id);
                let (mut len, mut up, mut cur) = (0u32, NONE, next);
                loop {
                    let line = &mut self.lines[cur as usize];
                    line.seg = id;
                    line.off = len as u16;
                    line.up = up;
                    len += line.len as u32;
                    up = cur;
                    let more = self.can_merge(cur);
                    next = if more { self.lines[cur as usize].tgt } else { NONE };
                    if next == NONE || self.lines[next as usize].seg != NONE {
                        break;
                    }
                    let more = self.lines[next as usize].len;
                    let total = len + more as u32;
                    if (total > self.cap && more >= MAX_SPEED as u16) || total > u16::MAX as u32 {
                        break;
                    }
                    cur = next;
                }
                self.init_seg(id, up, len as u16);
            }
        }
        // A segment may have been split again by a later pass.
        fresh.retain(|&s| self.segs[s as usize].flags & LIVE != 0);
        fresh.sort_unstable();
        fresh.dedup();
    }

    /// Sets up an empty segment whose lines are already in place.
    pub(crate) fn init_seg(&mut self, id: u32, last: u32, len: u16) {
        let (mut l, mut first, mut min) = (last, last, last);
        let mut flags = LIVE;
        let mut mouths = Vec::new();
        while l != NONE {
            let own = self.lines[l as usize].flags;
            flags |= if own & L_HOLD != 0 { HELD } else { 0 } | if own & L_WATCHED != 0 { WATCHED } else { 0 };
            first = l;
            min = min.min(l);
            let up = self.lines[l as usize].up;
            if up != NONE && self.is_mouth(up) {
                mouths.push(self.lines[l as usize].off);
            }
            l = up;
        }
        let base = self.take_ring(ring_cap(len));
        let c = &mut self.cold[id as usize];
        (c.first, c.last, c.min_line) = (first, last, min);
        (c.wait_head, c.log_head, c.feed_n) = (NONE, NONE, 0);
        self.segs[id as usize] = Seg {
            base, next: NONE, slot: NONE, g0: 0, back: len, len, n: 0, head: 0, fs: 1,
            entry: 0, flags, speed: self.lines[last as usize].speed, m0: 0, tv: 0,
            joint: if mouths.is_empty() { 0 } else { MOUTHS },
        };
        self.set_mouths(id, &mouths);
    }

    /// Spills the items of removed lines. All others keep their places however
    /// close they stand.
    fn settle(&mut self, items: &mut Vec<Loose>) {
        items.sort_by_key(|it| (it.line, u16::MAX - it.off));
        items.retain(|it| {
            let l = &self.lines[it.line as usize];
            let live = l.flags & L_LIVE != 0;
            if !live {
                let (owner, index) = (EntityId(l.owner), l.index);
                self.spilled.push(Spill { owner, index, payload: Payload(it.payload) });
                self.crossed_line(it.line, NONE, it.payload);
            }
            live
        });
        // An item at the very start would change hands to the line before.
        for it in items.iter().filter(|it| it.off == 0) {
            let l = &self.lines[it.line as usize];
            if l.flags & L_FROM_SPLIT == 0 && l.feed != NONE && self.can_merge(l.feed) {
                let f = l.feed;
                self.lines[f as usize].flags |= L_BREAK;
            }
        }
    }

    fn refill(&mut self, mut items: Vec<Loose>) {
        // Front first within each segment.
        let place = |lines: &[Line], it: &Loose| {
            let l = &lines[it.line as usize];
            (l.seg, l.off as i32 + it.off as i32)
        };
        items.sort_by_key(|it| {
            let (seg, p) = place(&self.lines, it);
            (seg, -p)
        });
        for it in &items {
            let (seg, p) = place(&self.lines, it);
            self.append(seg, p, it.payload);
        }
    }

    pub(crate) fn append(&mut self, seg: u32, p: i32, payload: u32) {
        if self.segs[seg as usize].n as usize == self.segs[seg as usize].cap() {
            self.grow(seg);
        }
        let s = &mut self.segs[seg as usize];
        let k = s.at(s.n as usize);
        let gap = (s.back as i32 - p) as u16;
        if s.n == 0 {
            s.g0 = gap;
        } else if (gap as i32) < SPACING {
            s.flags |= TIGHT;
        }
        s.back = p as u16;
        s.n += 1;
        self.ring[k] = Slot::new(gap, payload);
    }

    /// Leaves a hole where something was in the order.
    fn vacate(&mut self, slot: u32) {
        if slot != NONE {
            self.order[slot as usize] = HOLE;
            self.awake[slot as usize >> 6] &= !(1 << (slot & 63));
            self.holes += 1;
        }
    }

    /// Takes back the cut node at the end of `s`, if there is one. An item in
    /// its hand is kept in `held`.
    fn drop_cut(&mut self, s: u32) {
        let seg = &mut self.segs[s as usize];
        if seg.kind() != HAND {
            return;
        }
        let idx = seg.next;
        seg.flags &= !KIND;
        let c = &mut self.cuts[idx as usize];
        let old = c.clone();
        (c.occupied, c.src, c.slot) = (false, NONE, NONE);
        self.free_cuts.push(idx);
        self.vacate(old.slot);
        if old.occupied {
            self.held.push(old);
        }
    }

    fn new_cut(&mut self, c: CutNode) {
        let idx = match self.free_cuts.pop() {
            Some(i) => {
                self.cuts[i as usize] = c;
                i
            }
            None => {
                self.cuts.push(c);
                self.cuts.len() as u32 - 1
            }
        };
        self.link_cut(idx);
    }

    /// Computes the order, cuts and exits of whole connected parts. Returns
    /// lines that must first become the end of their segment, if any.
    fn build_order(&mut self, parts: &[u32], order: &mut Vec<u32>) -> Vec<u32> {
        // Hands still holding an item keep their edge cut.
        for &s in parts {
            self.drop_cut(s);
        }
        let mut held = core::mem::take(&mut self.held);
        held.sort_by_key(|c| c.src_line);
        held.retain(|c| {
            let l = &self.lines[c.src_line as usize];
            let ok = l.flags & L_LIVE != 0 && l.kind == T_LINE;
            if !ok {
                let (owner, index) = (EntityId(l.owner), l.index);
                self.spilled.push(Spill { owner, index, payload: Payload(c.payload) });
                self.crossed_line(c.src_line, NONE, c.payload);
            }
            ok
        });
        let mut breaks: Vec<u32> = held.iter().map(|c| c.src_line).collect();
        breaks.retain(|&l| self.cold[self.lines[l as usize].seg as usize].last != l);
        if !breaks.is_empty() {
            self.held = held;
            return breaks;
        }
        let lanes = self.set_exits(parts);
        let mut roots: Vec<(u32, u32)> = Vec::new();
        for &s in parts {
            if self.segs[s as usize].kind() == DEAD {
                roots.push((self.cold[s as usize].last, s));
            }
        }
        for c in held {
            let line = c.src_line;
            let seg = self.lines[line as usize].seg;
            roots.push((line, seg));
            self.new_cut(c);
        }
        for &k in &lanes {
            let l = &mut self.lanes[k as usize];
            l.pending = l.outs.iter().filter(|o| **o != NONE).count() as u8;
            l.cut = l.occupied[0] || l.occupied[1];
            if l.cut || l.pending == 0 {
                let sp = &self.splitters[k as usize / 2];
                roots.push((sp.ins[0][k as usize & 1].min(sp.ins[1][k as usize & 1]), TAG_SPLIT | k));
            }
        }
        roots.sort_unstable();
        // `scratch`: 0 unvisited, 1 placed, otherwise 2 + place on the path.
        let mut w = Walk { order, stack: Vec::new() };
        for (_, r) in roots {
            self.walk(&mut w, r);
        }
        // Whatever is left hangs off a cycle.
        let mut rest: Vec<(u32, u32)> = parts
            .iter()
            .filter(|&&s| self.scratch[s as usize] == 0)
            .map(|&s| (self.cold[s as usize].min_line, s))
            .collect();
        rest.sort_unstable();
        let mut path: Vec<u32> = Vec::new();
        for (_, start) in rest {
            while self.scratch[start as usize] == 0 {
                path.clear();
                let mut cur = start;
                while self.scratch[cur as usize] == 0 {
                    self.scratch[cur as usize] = 2 + path.len() as u32;
                    path.push(cur);
                    let s = &self.segs[cur as usize];
                    cur = s.next;
                    if s.kind() == SPLIT {
                        let outs = self.lanes[s.next as usize].outs;
                        let o = (outs[0] == NONE || self.scratch[outs[0] as usize] == 1) as usize;
                        cur = outs[o];
                    }
                }
                let cycle = &path[self.scratch[cur as usize] as usize - 2..];
                let node = cycle.iter().copied().filter(|&s| self.segs[s as usize].kind() != START);
                let cut = match node.min_by_key(|&s| self.cold[s as usize].last) {
                    Some(s) => s,
                    None => {
                        let s = *cycle.iter().min_by_key(|&&s| self.cold[s as usize].min_line).unwrap();
                        let c = &self.cold[s as usize];
                        if c.min_line != c.last {
                            breaks.push(c.min_line);
                        } else {
                            let l = c.last;
                            self.lines[l as usize].flags |= L_BREAK;
                        }
                        s
                    }
                };
                for &s in &path {
                    self.scratch[s as usize] = 0;
                }
                let s = &self.segs[cut as usize];
                if s.kind() == SPLIT {
                    let k = s.next;
                    self.lanes[k as usize].cut = true;
                    self.walk(&mut w, TAG_SPLIT | k);
                } else {
                    let c = CutNode {
                        src_line: self.cold[cut as usize].last,
                        src: cut, tgt: s.next, entry: s.entry, side: s.kind() == SIDE,
                        occupied: false, waited: false, want: 0, at: 0, speed: s.speed, payload: 0, slot: NONE,
                    };
                    self.new_cut(c);
                    self.walk(&mut w, cut);
                }
            }
        }
        for &s in parts {
            self.scratch[s as usize] = 0;
        }
        breaks
    }

    /// Fills in how each segment ends, ignoring cuts. Returns the splitter
    /// lanes at either end of any of them.
    fn set_exits(&mut self, parts: &[u32]) -> Vec<u32> {
        let mut lanes = Vec::new();
        for &i in parts {
            let i = i as usize;
            let first = &self.lines[self.cold[i].first as usize];
            if first.flags & L_FROM_SPLIT != 0 {
                lanes.push(first.feed);
            }
            let last = self.cold[i].last;
            let l = &self.lines[last as usize];
            let (kind, next) = match l.kind {
                T_NONE => (DEAD, NONE),
                T_SPLIT => (SPLIT, l.tgt),
                _ if self.is_straight(last) => (START, self.lines[l.tgt as usize].seg),
                _ => (SIDE, self.lines[l.tgt as usize].seg),
            };
            let s = &mut self.segs[i];
            s.flags = s.flags & !KIND | kind;
            s.next = next;
            s.entry = l.entry;
            if kind == SPLIT {
                lanes.push(next);
            }
        }
        lanes.sort_unstable();
        lanes.dedup();
        let seg_of = |l: u32| if l == NONE { NONE } else { self.lines[l as usize].seg };
        for &k in &lanes {
            let (sp, side) = (&self.splitters[k as usize / 2], k as usize & 1);
            let l = &mut self.lanes[k as usize];
            l.ins = [seg_of(sp.ins[0][side]), seg_of(sp.ins[1][side])];
            l.outs = [seg_of(sp.outs[0][side]), seg_of(sp.outs[1][side])];
        }
        lanes
    }

    /// Refreshes a cut node from its source line and routes the source to it.
    fn link_cut(&mut self, idx: u32) {
        let c = &mut self.cuts[idx as usize];
        let l = &self.lines[c.src_line as usize];
        let side = !(l.entry == 0 && self.lines[l.tgt as usize].feed == c.src_line);
        (c.src, c.entry, c.side, c.speed) = (l.seg, l.entry, side, l.speed);
        c.tgt = self.lines[l.tgt as usize].seg;
        c.want = c.want.min(c.speed);
        c.waited = false;
        let s = &mut self.segs[l.seg as usize];
        s.flags = s.flags & !KIND | HAND;
        s.next = idx;
    }

    fn walk(&mut self, w: &mut Walk, root: u32) {
        // A root splitter lane is entered from its inputs, not its hand.
        w.stack.push(if root & TAG_SPLIT != 0 { root | PAIR } else { root });
        while let Some(e) = w.stack.pop() {
            if e & PAIR == PAIR {
                self.place_inputs(w, e & IDX);
            } else if e & BEHIND != 0 {
                self.push_feeders(w, e & IDX);
            } else if e & (TAG_CUT | TAG_SPLIT) != 0 {
                w.order.push(e);
            } else {
                self.place_seg(w, e, 0);
                self.push_feeders(w, e);
            }
        }
    }

    fn place_inputs(&mut self, w: &mut Walk, k: u32) {
        let l = &self.lanes[k as usize];
        let ins = l.ins;
        let both = !l.cut && ins[0] != NONE && ins[1] != NONE;
        for (n, i) in ins.into_iter().enumerate() {
            if i != NONE {
                self.place_seg(w, i, if both && n == 0 { TAG_FIRST } else { 0 });
            }
        }
        // Everything behind the first input comes before anything behind the
        // second, however many lines share the second one's segment.
        for i in [ins[1], ins[0]] {
            if i != NONE {
                w.stack.push(BEHIND | i);
            }
        }
    }

    fn place_seg(&mut self, w: &mut Walk, s: u32, tag: u32) {
        debug_assert!(self.scratch[s as usize] == 0);
        self.scratch[s as usize] = 1;
        w.order.push(s | tag);
    }

    /// Queues what feeds `s`, so that the straight feeder comes first.
    fn push_feeders(&mut self, w: &mut Walk, s: u32) {
        let line = &self.lines[self.cold[s as usize].first as usize];
        if line.flags & L_FROM_SPLIT != 0 {
            let k = line.feed;
            let l = &mut self.lanes[k as usize];
            l.pending -= 1;
            if l.pending == 0 {
                w.stack.push(k | if l.cut { TAG_SPLIT } else { PAIR });
            }
            return;
        }
        let from = w.stack.len();
        let mut f = line.feed;
        while f != NONE {
            let fs = self.lines[f as usize].seg;
            let g = &self.segs[fs as usize];
            w.stack.push(if g.kind() == HAND { TAG_CUT | g.next } else { fs });
            f = self.lines[f as usize].feed_next;
        }
        w.stack[from..].reverse();
    }

    /// Puts freshly ordered parts at the end of the order and derives their
    /// feeder lists. New ones are active, those that slept only if they can move.
    fn install(&mut self, parts: &[u32], order: Vec<u32>) {
        let mut slept = Vec::new();
        for &s in parts {
            let slot = core::mem::replace(&mut self.segs[s as usize].slot, NONE);
            if slot != NONE && (!self.is_awake(slot) || self.segs[s as usize].flags & (DOUBT | UNEVEN) != 0) {
                self.segs[s as usize].slot = slot;
                slept.push((s, self.active(s)));
                self.segs[s as usize].slot = NONE;
            } else if slot == NONE {
                let act = self.kept_awake(s);
                if act == 0 || act != !0 && self.segs[s as usize].joint & MOUTHS != 0 {
                    slept.push((s, act));
                }
            }
            self.vacate(slot);
            self.stale_feeds += self.cold[s as usize].feed_n;
        }
        for &s in parts {
            // Lanes of splitters removed meanwhile gave up their slot already.
            for k in self.lanes_at(s) {
                if k != NONE {
                    let slot = core::mem::replace(&mut self.lanes[k as usize].slot, NONE);
                    self.vacate(slot);
                    self.lanes[k as usize].waited = [false; 2];
                }
            }
        }
        self.order.extend(order);
        let from = self.assign_slots();
        for slot in from..self.order.len() as u32 {
            self.wake_slot(slot);
            let e = self.order[slot as usize];
            if e & (TAG_CUT | TAG_SPLIT) != 0 {
                self.doubts.push(e);
            }
        }
        for (s, act) in slept {
            if self.segs[s as usize].joint & MOUTHS != 0 {
                self.set_active(s, act);
                // An edit may have left room anywhere.
                self.segs[s as usize].joint |= LOOSE;
            }
            self.segs[s as usize].flags |= DOUBT;
            self.doubts.push(s);
        }
        for &i in parts {
            self.segs[i as usize].flags &= !WAITED;
            self.segs[i as usize].joint &= !(SOFT_UP | NEAR | GATE);
            let line = &self.lines[self.cold[i as usize].first as usize];
            let start = self.feeds.len() as u32;
            let mut prev = NONE;
            if line.flags & L_FROM_SPLIT != 0 {
                let l = &self.lanes[line.feed as usize];
                if l.in_prio == 2 {
                    self.segs[i as usize].joint |= GATE;
                }
                if l.cut {
                    self.feeds.push(TAG_SPLIT | line.feed);
                } else {
                    self.feeds.extend(l.ins.iter().filter(|s| **s != NONE));
                }
            } else {
                let mut f = line.feed;
                while f != NONE {
                    let fs = self.lines[f as usize].seg;
                    let g = &self.segs[fs as usize];
                    let e = if g.kind() == HAND { TAG_CUT | g.next } else { fs };
                    self.feeds.push(e);
                    if self.is_straight(f) {
                        prev = e;
                    }
                    f = self.lines[f as usize].feed_next;
                }
            }
            let c = &mut self.cold[i as usize];
            c.prev = prev;
            c.feed_start = start;
            c.feed_n = self.feeds.len() as u32 - start;
        }
        for &i in parts {
            let s = &self.segs[i as usize];
            let soft = s.kind() == START && self.is_soft(self.cold[i as usize].last);
            let next = s.next;
            let s = &mut self.segs[i as usize];
            s.joint = s.joint & !SOFT_DOWN | if soft { SOFT_DOWN } else { 0 };
            if soft {
                self.segs[next as usize].joint |= SOFT_UP;
            }
        }
        for &i in parts {
            let s = &self.segs[i as usize];
            if s.joint & SOFT_UP != 0 {
                let p = &self.segs[self.cold[i as usize].prev as usize];
                if p.slot == s.slot + 1 && p.joint & SOFT_UP == 0 {
                    self.segs[i as usize].joint |= NEAR;
                }
            }
        }
    }

    /// Which lines of a segment just built are active: those that were before,
    /// and those with an edit in them.
    fn kept_awake(&mut self, s: u32) -> u64 {
        let (mut act, mut l) = (0, self.cold[s as usize].last);
        while l != NONE {
            let slept = core::mem::replace(&mut self.lines[l as usize].flags, 0);
            self.lines[l as usize].flags = slept & !L_SLEPT;
            if slept & L_SLEPT == 0 {
                act |= self.line_bit(s, self.lines[l as usize].off as i32 + 1);
            }
            l = self.lines[l as usize].up;
        }
        act
    }

    /// The splitter lanes a segment starts and ends at.
    fn lanes_at(&self, s: u32) -> [u32; 2] {
        let c = &self.cold[s as usize];
        let (first, last) = (&self.lines[c.first as usize], &self.lines[c.last as usize]);
        [
            if first.flags & L_FROM_SPLIT != 0 { first.feed } else { NONE },
            if last.kind == T_SPLIT { last.tgt } else { NONE },
        ]
    }

    /// Gives a slot to every order entry past the end of `awake`'s last use,
    /// found by looking back from the end. Returns the first one.
    fn assign_slots(&mut self) -> u32 {
        self.awake.resize(self.order.len().div_ceil(64), 0);
        self.fresh.resize(self.awake.len(), 0);
        self.was.resize(self.awake.len(), 0);
        let mut i = self.order.len();
        while i > 0 {
            let e = self.order[i - 1];
            if e == HOLE || self.slot_of(e) == i as u32 - 1 {
                break;
            }
            i -= 1;
            let slot = i as u32;
            if e & TAG_CUT != 0 {
                self.cuts[(e & IDX) as usize].slot = slot;
            } else if e & TAG_SPLIT != 0 {
                self.lanes[(e & IDX) as usize].slot = slot;
            } else {
                self.segs[(e & IDX) as usize].slot = slot;
            }
        }
        i as u32
    }

    /// Closes the holes in the order. Relative order and awake bits are kept.
    fn pack_order(&mut self) {
        let old = core::mem::take(&mut self.order);
        let was = core::mem::take(&mut self.awake);
        self.awake.resize((old.len() - self.holes as usize).div_ceil(64), 0);
        self.fresh.resize(self.awake.len(), 0);
        self.was.resize(self.awake.len(), 0);
        for (i, e) in old.into_iter().enumerate().filter(|(_, e)| *e != HOLE) {
            let slot = self.order.len() as u32;
            self.order.push(e);
            let idx = (e & IDX) as usize;
            if e & TAG_CUT != 0 {
                self.cuts[idx].slot = slot;
            } else if e & TAG_SPLIT != 0 {
                self.lanes[idx].slot = slot;
            } else {
                self.segs[idx].slot = slot;
            }
            if was[i >> 6] >> (i & 63) & 1 != 0 {
                self.wake_slot(slot);
            }
        }
        self.holes = 0;
    }

    fn pack_feeds(&mut self) {
        let old = core::mem::take(&mut self.feeds);
        for (s, c) in self.segs.iter().zip(&mut self.cold) {
            if s.flags & LIVE != 0 {
                let run = &old[c.feed_start as usize..(c.feed_start + c.feed_n) as usize];
                c.feed_start = self.feeds.len() as u32;
                self.feeds.extend_from_slice(run);
            }
        }
        self.stale_feeds = 0;
    }

    /// Renames segments so that index order is processing order, and packs the
    /// rings the same way. Only done when every segment is new anyway.
    fn renumber(&mut self) {
        self.pack_order();
        let mut map = vec![NONE; self.segs.len()];
        let live = self.segs.len() - self.free_segs.len();
        let (mut segs, mut cold, mut units) = (Vec::with_capacity(live), Vec::with_capacity(live), Vec::with_capacity(live));
        let mut ring = Vec::with_capacity(self.ring.len());
        for e in &mut self.order {
            if *e & (TAG_CUT | TAG_SPLIT) != 0 {
                continue;
            }
            let i = (*e & IDX) as usize;
            let mut s = self.segs[i].clone();
            let from = s.base as usize;
            s.base = ring.len() as u32;
            ring.extend_from_slice(&self.ring[from..from + s.cap()]);
            map[i] = segs.len() as u32;
            cold.push(self.cold[i].clone());
            units.push(core::mem::take(&mut self.units[i]));
            *e = segs.len() as u32 | *e & TAG_FIRST;
            segs.push(s);
        }
        let to = |s: &mut u32| {
            if *s & (TAG_CUT | TAG_SPLIT) == 0 {
                *s = map[*s as usize];
            }
        };
        for (s, c) in segs.iter_mut().zip(&mut cold) {
            if matches!(s.kind(), START | SIDE) {
                to(&mut s.next);
            }
            to(&mut c.prev);
        }
        self.feeds.iter_mut().for_each(to);
        for l in &mut self.lines {
            to(&mut l.seg);
        }
        for c in &mut self.cuts {
            to(&mut c.src);
            to(&mut c.tgt);
        }
        for l in &mut self.lanes {
            l.ins.iter_mut().chain(&mut l.outs).for_each(to);
        }
        (self.segs, self.cold, self.units, self.ring) = (segs, cold, units, ring);
        self.stale_mouths = self.mouths.len() as u32;
        self.free_segs.clear();
        self.free_rings.clear();
        self.scratch.clear();
        self.dirty.clear();
        // What names a lane that is gone falls away.
        self.doubts.iter_mut().for_each(to);
        self.doubts.retain(|e| *e != NONE);
    }

    /// Rebuilds derived data after loading, from a stored order and set of cuts.
    pub(crate) fn restore(&mut self, order: Vec<u32>) {
        let parts: Vec<u32> = (0..self.segs.len() as u32).filter(|&s| self.segs[s as usize].flags & LIVE != 0).collect();
        self.set_exits(&parts);
        for i in 0..self.cuts.len() as u32 {
            if self.cuts[i as usize].src_line != NONE {
                self.link_cut(i);
            }
        }
        self.install(&parts, order);
    }
}

/// Walk stack entry: place both inputs of a splitter lane.
const PAIR: u32 = TAG_CUT | TAG_SPLIT;
/// Walk stack entry: a segment already placed, go on with its feeders.
const BEHIND: u32 = TAG_FIRST;

struct Walk<'a> {
    order: &'a mut Vec<u32>,
    stack: Vec<u32>,
}

fn check_len_speed(len: u16, speed: u8) -> Result<(), TopoError> {
    if len == 0 || len > 32768 {
        return Err(TopoError::BadLength);
    }
    if speed == 0 || speed > MAX_SPEED {
        return Err(TopoError::BadSpeed);
    }
    Ok(())
}
