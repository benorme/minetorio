//! Snapshot and state hash.
//!
//! Saved: lines, links, splitters, segments with their items, hands, waiters
//! and the processing order, and which lanes are awake. Everything else is
//! derived. Ids, including segment ids, survive a round trip.

use crate::access::{Waiter, W_GAP};
use crate::net::*;
use crate::topo::{Line, Splitter, L_FROM_SPLIT, L_HOLD, L_LIVE, L_WATCHED, T_LINE, T_NONE, T_SPLIT};
use crate::units::Units;
use crate::watch::Watch;
use crate::{BeltNet, Payload, MAX_SPEED};
use tp_base::{Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

/// 3 says which lanes are awake.
const VERSION: u16 = 3;

fn ids(w: &mut Writer, v: &[u32]) {
    w.u32(v.len() as u32);
    v.iter().for_each(|x| w.u32(*x));
}

fn read_ids(r: &mut Reader<'_>) -> Result<Vec<u32>, SnapError> {
    let n = r.u32()?;
    (0..n).map(|_| r.u32()).collect()
}

fn ensure(ok: bool, what: &'static str) -> Result<(), SnapError> {
    if ok { Ok(()) } else { Err(SnapError::Invalid(what)) }
}

impl Snapshot for BeltNet {
    fn save(&self, w: &mut Writer) {
        assert!(!self.topo_dirty, "commit() before save()");
        w.u16(VERSION);
        w.u64(self.now);
        w.u32(self.cap);
        w.u32(self.version);
        w.u32(self.lines.len() as u32);
        for l in &self.lines {
            w.u8(l.flags);
            if l.flags & L_LIVE == 0 {
                continue;
            }
            for v in [l.owner, l.sibling, l.seg, l.up, l.tgt, l.feed, l.feed_next] {
                w.u32(v);
            }
            for v in [l.len, l.off, l.entry] {
                w.u16(v);
            }
            for v in [l.speed, l.index, l.kind] {
                w.u8(v);
            }
        }
        ids(w, &self.free_lines);
        w.u32(self.splitters.len() as u32);
        for (i, s) in self.splitters.iter().enumerate() {
            w.bool(s.live);
            if !s.live {
                continue;
            }
            w.u32(s.owner);
            s.ins.iter().chain(&s.outs).flatten().for_each(|l| w.u32(*l));
            for l in &self.lanes[i * 2..i * 2 + 2] {
                w.u32(l.key);
                w.u32(l.mask);
                for i in 0..2 {
                    w.bool(l.occupied[i]);
                    w.u32(l.hand[i]);
                }
                for v in [l.out_turn, l.in_turn, l.in_prio, l.out_prio] {
                    w.u8(v);
                }
                w.bool(l.cut);
            }
        }
        ids(w, &self.free_splitters);
        w.u32(self.segs.len() as u32);
        for (i, (s, c)) in self.segs.iter().zip(&self.cold).enumerate() {
            let live = s.flags & LIVE != 0;
            w.u32(if live { c.last } else { NONE });
            if !live {
                continue;
            }
            w.u32(c.wait_head);
            let uneven = s.flags & UNEVEN != 0;
            w.u8(self.is_awake(s.slot) as u8 | (s.flags & DOUBT != 0) as u8 * 2 | uneven as u8 * 4);
            if uneven {
                w.u64(self.active(i as u32));
            }
            w.u16(s.len);
            w.u16(s.n);
            for i in 0..s.n as usize {
                let slot = self.ring[s.at(i)];
                w.u16(if i == 0 { s.g0 } else { slot.gap });
                w.u32(slot.payload());
            }
        }
        ids(w, &self.free_segs);
        // Holes in the order are not worth keeping. The numbering of cut nodes
        // is: the hash and `held_items` go by it.
        let order: Vec<u32> = self.order.iter().copied().filter(|e| *e != HOLE).collect();
        ids(w, &order);
        w.u32(self.cuts.len() as u32);
        for c in &self.cuts {
            w.u32(if c.src == NONE { NONE } else { c.src_line });
            w.bool(c.occupied);
            w.u32(c.payload);
        }
        // Hands awake.
        let hands: Vec<u32> = order.iter().copied().filter(|e| e & (TAG_CUT | TAG_SPLIT) != 0 && self.is_awake(self.slot_of(*e))).collect();
        ids(w, &hands);
        ids(w, &self.free_cuts);
        w.u32(self.waiters.len() as u32);
        for t in &self.waiters {
            for v in [t.next, t.token, t.seg] {
                w.u32(v);
            }
            w.u16(t.lo);
            w.u16(t.hi);
            w.u8(t.kind);
            w.u64(t.check);
        }
        ids(w, &self.free_waiters);
        ids(w, &self.dirty);
        ids(w, &self.carry);
        w.u32(self.watches.list.len() as u32);
        for x in &self.watches.list {
            w.bool(x.live);
            w.u32(x.token);
            ids(w, &x.lines);
        }
        ids(w, &self.watches.free);
        ids(w, &self.watches.next);
        w.u32(self.watches.incoming.len() as u32);
        for (t, p) in &self.watches.incoming {
            w.u32(*t);
            w.u32(p.0);
        }
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let version = r.u16()?;
        ensure(version <= VERSION, "belt version")?;
        let mut net = BeltNet { now: r.u64()?, cap: r.u32()?, version: r.u32()?, ..Default::default() };
        let n_lines = r.u32()?;
        for i in 0..n_lines {
            let flags = r.u8()?;
            let mut l = Line {
                owner: NONE, sibling: NONE, seg: NONE, up: NONE, tgt: NONE, feed: NONE, feed_next: NONE,
                len: 1, off: 0, entry: 0, speed: 1, index: 0, kind: T_NONE, flags,
            };
            if flags & L_LIVE != 0 {
                for v in [&mut l.owner, &mut l.sibling, &mut l.seg, &mut l.up, &mut l.tgt, &mut l.feed, &mut l.feed_next] {
                    *v = r.u32()?;
                }
                for v in [&mut l.len, &mut l.off, &mut l.entry] {
                    *v = r.u16()?;
                }
                for v in [&mut l.speed, &mut l.index, &mut l.kind] {
                    *v = r.u8()?;
                }
                ensure(l.len > 0 && l.speed > 0 && l.speed <= MAX_SPEED && l.kind <= T_SPLIT, "line")?;
                // The head of each owner's list is the line no sibling points to.
                net.by_owner.entry(l.owner).or_insert(i);
            }
            net.lines.push(l);
        }
        let line_ok = |l: u32| l == NONE || net.lines.get(l as usize).is_some_and(|l| l.flags & L_LIVE != 0);
        let mut inner = vec![false; net.lines.len()];
        for l in net.lines.iter().filter(|l| l.flags & L_LIVE != 0) {
            let feed_ok = l.flags & L_FROM_SPLIT != 0 || line_ok(l.feed);
            let tgt_ok = l.kind != T_LINE || (l.tgt != NONE && line_ok(l.tgt));
            ensure(line_ok(l.sibling) && line_ok(l.up) && line_ok(l.feed_next) && feed_ok && tgt_ok, "line link")?;
            if l.sibling != NONE {
                inner[l.sibling as usize] = true;
            }
        }
        for (i, l) in net.lines.iter().enumerate() {
            if l.flags & L_LIVE != 0 && !inner[i] {
                net.by_owner.insert(l.owner, i as u32);
            }
        }
        net.free_lines = read_ids(r)?;
        let n = r.u32()?;
        for _ in 0..n {
            let mut s = Splitter { live: r.bool()?, owner: NONE, ins: [[NONE; 2]; 2], outs: [[NONE; 2]; 2] };
            if s.live {
                s.owner = r.u32()?;
                for l in s.ins.iter_mut().chain(&mut s.outs).flatten() {
                    *l = r.u32()?;
                    ensure(*l == NONE || (*l as usize) < net.lines.len(), "splitter line")?;
                }
            }
            for _ in 0..2 {
                let mut l = SplitLane {
                    ins: [NONE; 2], outs: [NONE; 2], slot: NONE, key: 0, mask: 0, hand: [0; 2], hand_want: [0; 2], hand_at: [0; 2],
                    occupied: [false; 2], waited: [false; 2], out_turn: 0, in_turn: 0, in_prio: 2, out_prio: 2, cut: false, pending: 0,
                };
                if s.live {
                    l.key = r.u32()?;
                    l.mask = r.u32()?;
                    for i in 0..2 {
                        l.occupied[i] = r.bool()?;
                        l.hand[i] = r.u32()?;
                    }
                    for v in [&mut l.out_turn, &mut l.in_turn, &mut l.in_prio, &mut l.out_prio] {
                        *v = r.u8()?;
                    }
                    ensure(l.out_turn < 2 && l.in_turn < 2, "splitter turn")?;
                    l.cut = r.bool()?;
                }
                net.lanes.push(l);
            }
            net.splitters.push(s);
        }
        for l in net.lines.iter().filter(|l| l.flags & L_LIVE != 0) {
            let ok = |k: u32| (k as usize) < net.lanes.len();
            ensure(l.kind != T_SPLIT || (ok(l.tgt) && l.entry < 2), "splitter link")?;
            ensure(l.flags & L_FROM_SPLIT == 0 || ok(l.feed), "splitter link")?;
        }
        net.free_splitters = read_ids(r)?;
        let n = r.u32()?;
        ensure(net.lines.iter().all(|l| l.flags & L_LIVE == 0 || l.seg < n), "line segment")?;
        let mut states = Vec::new();
        for id in 0..n {
            let last = r.u32()?;
            net.segs.push(Seg {
                base: 0, next: NONE, slot: NONE, g0: 0, back: 0, len: 0, n: 0, head: 0, fs: 1,
                entry: 0, flags: 0, speed: 0, m0: 0, tv: 0, joint: 0,
            });
            net.cold.push(SegCold {
                first: NONE, last: NONE, min_line: NONE, prev: NONE, feed_start: 0, feed_n: 0,
                wait_head: NONE, wait_due: 0, log_head: NONE,
            });
            net.units.push(Units::default());
            if last == NONE {
                continue;
            }
            ensure((last as usize) < net.lines.len(), "segment line")?;
            let wait_head = r.u32()?;
            let state = r.u8()?;
            let act = if state & 4 != 0 { r.u64()? } else { 0 };
            if state != 1 {
                states.push((id, state, act));
            }
            let (len, items) = (r.u16()?, r.u16()?);
            ensure(len > 0 && (items as usize) <= ring_cap(len) << 7, "segment size")?;
            net.init_seg(id, last, len);
            ensure(state < 8 && (state & 4 == 0 || (state & 1 != 0 && net.segs[id as usize].joint & MOUTHS != 0)), "segment state")?;
            net.cold[id as usize].wait_head = wait_head;
            if wait_head != NONE {
                net.segs[id as usize].flags |= HAS_WAITERS;
            }
            let mut p = len as i32;
            for i in 0..items {
                p -= r.u16()? as i32;
                let s = &net.segs[id as usize];
                ensure(p >= 0 && (i == 0 || p <= s.back as i32), "item gap")?;
                let payload = r.u32()?;
                net.append(id, p, payload);
            }
        }
        net.free_segs = read_ids(r)?;
        let order = read_ids(r)?;
        for _ in 0..r.u32()? {
            let (src_line, occupied, payload) = (r.u32()?, r.bool()?, r.u32()?);
            let ok = net.lines.get(src_line as usize).is_some_and(|l| l.flags & L_LIVE != 0 && l.kind == T_LINE);
            ensure(ok || (src_line == NONE && !occupied), "cut line")?;
            net.cuts.push(CutNode {
                src_line, src: NONE, tgt: NONE, entry: 0, side: false, occupied, waited: false, want: 0, at: 0,
                speed: 1, payload, slot: NONE,
            });
        }
        let hands = read_ids(r)?;
        net.free_cuts = read_ids(r)?;
        let known = |e: &u32| {
            let i = (*e & IDX) as usize;
            if *e & TAG_CUT != 0 { i < net.cuts.len() } else if *e & TAG_SPLIT != 0 { i < net.lanes.len() } else { i < net.segs.len() }
        };
        ensure(order.iter().chain(&hands).all(known), "order")?;
        for _ in 0..r.u32()? {
            net.waiters.push(Waiter {
                next: r.u32()?, token: r.u32()?, seg: r.u32()?, lo: r.u16()?, hi: r.u16()?, kind: r.u8()?, check: r.u64()?,
            });
        }
        ensure(net.waiters.iter().all(|w| w.kind <= W_GAP), "waiter kind")?;
        net.free_waiters = read_ids(r)?;
        net.dirty = read_ids(r)?;
        net.carry = read_ids(r)?;
        for &d in &net.dirty {
            ensure((d as usize) < net.segs.len(), "dirty segment")?;
            if net.segs[d as usize].flags & HAS_WAITERS != 0 {
                net.segs[d as usize].flags |= DIRTY;
            }
        }
        {
            for i in 0..r.u32()? {
                let x = Watch { live: r.bool()?, token: r.u32()?, lines: read_ids(r)?, pending: false };
                for &l in &x.lines {
                    let known = net.lines.get(l as usize).is_some_and(|l| l.flags & L_LIVE != 0 && l.flags & L_WATCHED != 0);
                    ensure(known, "watched line")?;
                    net.watches.of.entry(l).or_default().push(i);
                }
                net.watches.list.push(x);
            }
            net.watches.free = read_ids(r)?;
            net.watches.next = read_ids(r)?;
            for &i in &net.watches.next {
                ensure((i as usize) < net.watches.list.len(), "changed watch")?;
                net.watches.list[i as usize].pending = true;
            }
            for _ in 0..r.u32()? {
                net.watches.incoming.push((r.u32()?, Payload(r.u32()?)));
            }
        }
        net.restore(order);
        net.lull(&states, &hands);
        Ok(net)
    }
}

impl StateHash for BeltNet {
    fn state_hash(&self, h: &mut Hasher64) {
        h.u64(self.now);
        for (i, l) in self.lines.iter().enumerate().filter(|(_, l)| l.flags & L_LIVE != 0) {
            h.u64((i as u64) << 32 | l.owner as u64);
            h.u64((l.seg as u64) << 32 | (l.off as u64) << 16 | l.len as u64);
            h.u64((l.tgt as u64) << 32 | (l.entry as u64) << 16 | (l.speed as u64) << 8 | ((l.flags & L_HOLD) as u64) << 3 | l.kind as u64);
        }
        for (i, s) in self.segs.iter().enumerate().filter(|(_, s)| s.flags & LIVE != 0) {
            let up = self.is_awake(s.slot) && s.flags & DOUBT == 0;
            if s.flags & UNEVEN != 0 {
                h.u64(self.active(i as u32));
            }
            h.u64((i as u64) << 32 | (up as u64) << 16 | s.n as u64);
            for k in 0..s.n as usize {
                let slot = self.ring[s.at(k)];
                let gap = if k == 0 { s.g0 } else { slot.gap };
                h.u64((gap as u64) << 32 | slot.payload() as u64);
            }
        }
        for (i, l) in self.lanes.iter().enumerate().filter(|(i, _)| self.splitters[i / 2].live) {
            h.u64((i as u64) << 32 | l.key as u64);
            h.u64((l.mask as u64) << 32 | u32::from_le_bytes([l.out_turn, l.in_turn, l.in_prio, l.out_prio]) as u64);
            for k in (0..2).filter(|&k| l.occupied[k]) {
                h.u32(l.hand[k]);
            }
        }
        for c in self.cuts.iter().filter(|c| c.occupied) {
            h.u64((c.src_line as u64) << 32 | c.payload as u64);
        }
        for (i, c) in self.cold.iter().enumerate() {
            let mut w = if self.segs[i].flags & LIVE != 0 { c.wait_head } else { NONE };
            while w != NONE {
                let t = &self.waiters[w as usize];
                h.u64((t.seg as u64) << 32 | t.token as u64);
                h.u64((t.lo as u64) << 32 | (t.hi as u64) << 2 | t.kind as u64);
                w = t.next;
            }
        }
        self.carry.iter().for_each(|t| h.u32(*t));
        for (i, x) in self.watches.list.iter().enumerate().filter(|(_, x)| x.live) {
            h.u64((i as u64) << 32 | x.token as u64);
            h.u64((x.lines.len() as u64) << 1 | x.pending as u64);
            x.lines.iter().for_each(|l| h.u32(*l));
        }
        self.watches.incoming.iter().for_each(|(t, p)| h.u64((*t as u64) << 32 | p.0 as u64));
    }
}
