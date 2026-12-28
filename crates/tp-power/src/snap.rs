//! Snapshot and hash. Both walk the same `emit`, so the hash covers exactly
//! what is saved. Totals, slots and multi-network entries are derived and are
//! rebuilt on load.

use super::*;
use tp_base::{Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

trait Sink {
    fn n8(&mut self, v: u8);
    fn n16(&mut self, v: u16);
    fn n32(&mut self, v: u32);
    fn n64(&mut self, v: u64);
    fn n128(&mut self, v: u128) {
        self.n64(v as u64);
        self.n64((v >> 64) as u64);
    }
    fn list(&mut self, v: &[u32]) {
        self.n32(v.len() as u32);
        v.iter().for_each(|&x| self.n32(x));
    }
    fn ids(&mut self, v: &[MemberId]) {
        self.n32(v.len() as u32);
        v.iter().for_each(|x| self.n32(x.0));
    }
}

impl Sink for Writer {
    fn n8(&mut self, v: u8) {
        self.u8(v)
    }
    fn n16(&mut self, v: u16) {
        self.u16(v)
    }
    fn n32(&mut self, v: u32) {
        self.u32(v)
    }
    fn n64(&mut self, v: u64) {
        self.u64(v)
    }
}

impl Sink for Hasher64 {
    fn n8(&mut self, v: u8) {
        self.u64(v as u64)
    }
    fn n16(&mut self, v: u16) {
        self.u64(v as u64)
    }
    fn n32(&mut self, v: u32) {
        self.u64(v as u64)
    }
    fn n64(&mut self, v: u64) {
        self.u64(v)
    }
}

const CLASSES: [Class; 3] = [Class::Primary, Class::Secondary, Class::Tertiary];

const VERSION: u8 = 5;

impl Power {
    fn emit<S: Sink>(&self, s: &mut S) {
        s.n8(VERSION);
        s.n32(self.acc_specs.len() as u32);
        for a in &self.acc_specs {
            [a.capacity, a.input, a.output].iter().for_each(|&v| s.n64(v));
        }
        s.n32(self.poles.len() as u32);
        for p in &self.poles {
            s.n8(p.alive as u8);
            if p.alive {
                s.n16(p.surface);
                s.list(&p.wires);
                s.list(&p.members);
            }
        }
        s.list(&self.free_poles);

        s.n32(self.nets.len() as u32);
        for (i, (n, l)) in self.nets.iter().zip(&self.lists).enumerate() {
            let st = self.stats(NetId(i as u32));
            s.n8(n.alive as u8);
            if !n.alive {
                continue;
            }
            s.n16(n.surface);
            s.list(&l.poles);
            s.ids(&l.consumers);
            s.ids(&l.suppliers);
            n.sat.iter().for_each(|&v| s.n64(v));
            for c in CLASSES {
                s.n64(self.clock(NetId(i as u32), c));
            }
            let f = &n.flow;
            f.demand.iter().for_each(|&v| s.n64(v));
            f.delivered.iter().for_each(|&v| s.n64(v));
            [f.solar_available, f.offered, f.solar, f.generated, f.discharged, f.charged].iter().for_each(|&v| s.n64(v));
            for t in [&st, &self.joined[i]] {
                t.demand.iter().chain(&t.delivered).for_each(|&v| s.n128(v));
                [t.offered, t.solar, t.generated, t.discharged, t.charged].iter().for_each(|&v| s.n128(v));
            }
            s.n64(n.serial);
            // The rates follow from the members.
            s.n32(n.by.len() as u32);
            self.by_tag(NetId(i as u32)).for_each(|v| s.n128(v));
            s.n32(n.gens.len() as u32);
            for t in &n.gens {
                s.n64(t.used);
                s.n64(t.avail);
            }
            s.n32(n.accs.len() as u32);
            for g in &n.accs {
                s.n128(g.charge);
            }
        }
        s.list(&self.free_nets);
        s.n64(self.serials);

        s.n32(self.members.len() as u32);
        for (i, m) in self.members.iter().enumerate() {
            s.n8(m.kind as u8);
            if m.kind == Kind::Free {
                continue;
            }
            s.n16(m.aux);
            s.n8(m.tag);
            s.n64(m.amount);
            let mut l = m.head;
            while l != NIL {
                s.n32(self.links[l as usize].pole);
                l = self.links[l as usize].next;
            }
            s.n32(NIL);
            if m.kind == Kind::Consumer && m.net == NIL {
                s.n64(self.frozen.get(&(i as u32)).copied().unwrap_or(0));
            }
        }
        s.list(&self.free_members);
        s.n32(self.rehomed.len() as u32);
        for &(m, delta) in &self.rehomed {
            s.n32(m.0);
            s.n64(delta as u64);
        }
        s.n8(self.track_moved as u8);
        s.ids(&self.moved);
    }
}

impl StateHash for Power {
    fn state_hash(&self, h: &mut Hasher64) {
        self.emit(h);
    }
}

fn bad<T>(what: &'static str) -> Result<T, SnapError> {
    Err(SnapError::Invalid(what))
}

fn check(ok: bool, what: &'static str) -> Result<(), SnapError> {
    if ok {
        Ok(())
    } else {
        bad(what)
    }
}

fn list(r: &mut Reader<'_>) -> Result<Vec<u32>, SnapError> {
    (0..r.u32()?).map(|_| r.u32()).collect()
}

fn ids(r: &mut Reader<'_>) -> Result<Vec<MemberId>, SnapError> {
    (0..r.u32()?).map(|_| r.u32().map(MemberId)).collect()
}

fn n128(r: &mut Reader<'_>) -> Result<u128, SnapError> {
    Ok(r.u64()? as u128 | (r.u64()? as u128) << 64)
}

fn arr<const N: usize, T: Copy + Default>(
    mut f: impl FnMut() -> Result<T, SnapError>,
) -> Result<[T; N], SnapError> {
    let mut a = [T::default(); N];
    for x in &mut a {
        *x = f()?;
    }
    Ok(a)
}

/// Saved per-network values that attach to rebuilt tiers and pools.
struct Saved {
    gens: Vec<[u64; 2]>,
    charges: Vec<u128>,
    by: Vec<u128>,
}

impl Snapshot for Power {
    fn save(&self, w: &mut Writer) {
        self.emit(w);
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut pw = Power::new();
        check(r.u8()? == VERSION, "power version")?;
        for _ in 0..r.u32()? {
            let [capacity, input, output] = arr(|| r.u64())?;
            check(
                capacity <= MAX_CAPACITY_UJ && input.max(output) <= MAX_RATE_UJ,
                "accumulator spec",
            )?;
            pw.acc_specs.push(AccSpec { capacity, input, output });
        }
        for _ in 0..r.u32()? {
            let mut p = Pole { net: NIL, ..Pole::default() };
            if r.bool()? {
                p.alive = true;
                p.surface = r.u16()?;
                p.wires = list(r)?;
                p.members = list(r)?;
            }
            pw.poles.push(p);
            pw.mark.push(NIL);
        }
        for (i, p) in pw.poles.iter().enumerate() {
            check(p.wires.windows(2).all(|w| w[0] < w[1]), "wire order")?;
            for &q in &p.wires {
                let back = pw.poles.get(q as usize).is_some_and(|o| {
                    o.surface == p.surface && o.wires.binary_search(&(i as u32)).is_ok()
                });
                check(back && q as usize != i, "wire")?;
            }
        }
        pw.free_poles = list(r)?;
        check_free(&pw.free_poles, pw.poles.iter().map(|p| p.alive))?;

        let mut saved = Vec::new();
        for i in 0..r.u32()? {
            let mut n = Net::new(0);
            let mut l = NetLists::default();
            let (mut st, mut joined) = (Stats::default(), Stats::default());
            let mut sv = Saved { gens: Vec::new(), charges: Vec::new(), by: Vec::new() };
            n.alive = r.bool()?;
            if n.alive {
                n.surface = r.u16()?;
                l.poles = list(r)?;
                l.consumers = ids(r)?;
                l.suppliers = ids(r)?;
                n.sat = arr(|| r.u64())?;
                check(n.sat.iter().all(|&s| s <= CLOCK_ONE), "satisfaction")?;
                n.clock = arr(|| r.u64())?;
                check(n.clock.iter().all(|&c| c < 1 << 63), "clock")?;
                n.flow.demand = arr(|| r.u64())?;
                n.flow.delivered = arr(|| r.u64())?;
                let f = &mut n.flow;
                [f.solar_available, f.offered, f.solar, f.generated, f.discharged, f.charged] =
                    arr(|| r.u64())?;
                for t in [&mut st, &mut joined] {
                    t.demand = arr(|| n128(r))?;
                    t.delivered = arr(|| n128(r))?;
                    [t.offered, t.solar, t.generated, t.discharged, t.charged] = arr(|| n128(r))?;
                }
                n.serial = r.u64()?;
                let tags = r.u32()?;
                check(tags <= NO_TAG as u32, "tags")?;
                for _ in 0..tags {
                    sv.by.push(n128(r)?);
                }
                for _ in 0..r.u32()? {
                    let g: [u64; 2] = arr(|| r.u64())?;
                    check(g[0] <= g[1], "dispatch")?;
                    sv.gens.push(g);
                }
                for _ in 0..r.u32()? {
                    sv.charges.push(n128(r)?);
                }
            }
            for (slot, &p) in l.poles.iter().enumerate() {
                match pw.poles.get_mut(p as usize) {
                    Some(q) if q.alive && q.net == NIL && q.surface == n.surface => {
                        q.net = i;
                        q.slot = slot as u32;
                    }
                    _ => return bad("network pole"),
                }
            }
            pw.live.reserve(i);
            if n.alive {
                pw.live.set(i);
            }
            pw.nets.push(n);
            pw.lists.push(l);
            pw.stats.push(st);
            pw.joined.push(joined);
            pw.counted.push(0);
            pw.rest.push(if pw.nets[i as usize].alive { ACTIVE } else { RESTING });
            saved.push(sv);
        }
        check(pw.poles.iter().all(|p| !p.alive || p.net != NIL), "pole without network")?;
        pw.free_nets = list(r)?;
        check_free(&pw.free_nets, pw.nets.iter().map(|n| n.alive))?;
        pw.serials = r.u64()?;

        let mut n_links = 0;
        let mut nets = Vec::new();
        for m in 0..r.u32()? {
            let kind = match r.u8()? {
                0 => Kind::Free,
                1 => Kind::Consumer,
                2 => Kind::Solar,
                3 => Kind::Generator,
                4 => Kind::Accumulator,
                _ => return bad("member kind"),
            };
            let mut mem = Member { amount: 0, net: NIL, slot: 0, head: NIL, aux: 0, kind, tag: NO_TAG };
            if kind == Kind::Free {
                pw.members.push(mem);
                continue;
            }
            mem.aux = r.u16()?;
            mem.tag = r.u8()?;
            mem.amount = r.u64()?;
            let (aux_end, max) = match kind {
                Kind::Consumer => (3, MAX_RATE_UJ),
                Kind::Solar => (1, MAX_RATE_UJ),
                Kind::Generator => (256, MAX_RATE_UJ),
                _ => (
                    pw.acc_specs.len(),
                    pw.acc_specs.get(mem.aux as usize).map_or(0, |s| s.capacity),
                ),
            };
            check((mem.aux as usize) < aux_end && mem.amount <= max, "member")?;
            pw.members.push(mem);
            let mut tail = NIL;
            loop {
                let p = r.u32()?;
                if p == NIL {
                    break;
                }
                check(pw.poles.get(p as usize).is_some_and(|p| p.alive), "member pole")?;
                tail = pw.push_link(m, tail, p);
                n_links += 1;
            }
            pw.resolve_nets(m, &mut nets);
            match nets.len() {
                0 => {}
                1 => pw.members[m as usize].net = nets[0],
                _ => {
                    pw.members[m as usize].net = MULTI;
                    pw.multi.insert(m, nets.iter().map(|&n| (n, NIL)).collect());
                }
            }
            if kind == Kind::Consumer && nets.is_empty() {
                let clock = r.u64()?;
                check(clock < 1 << 63, "clock")?;
                if clock != 0 {
                    pw.frozen.insert(m, clock);
                }
            }
            let k = nets.len();
            for (i, &n) in nets.iter().enumerate() {
                // Pool charges are restored below.
                let part = if kind == Kind::Accumulator { 0 } else { share(mem.amount, k, i) };
                pw.add_to_totals(n, &mem, k, i, part as u128);
            }
        }
        // Every link is listed by its pole, and nothing else is.
        let mut listed = 0;
        for (p, pole) in pw.poles.iter().enumerate() {
            listed += pole.members.len();
            for &m in &pole.members {
                let mut l = pw.members.get(m as usize).map_or(NIL, |m| m.head);
                while l != NIL && pw.links[l as usize].pole != p as u32 {
                    l = pw.links[l as usize].next;
                }
                check(l != NIL, "pole member")?;
            }
        }
        check(listed == n_links, "pole members")?;

        let mut seen = 0;
        let mut expect = pw.members.iter().filter(|m| m.net != NIL && m.net != MULTI).count();
        expect += pw.multi.values().map(|v| v.len()).sum::<usize>();
        for (n, sv) in saved.iter().enumerate() {
            for consumers in [true, false] {
                let l = &pw.lists[n];
                let l = if consumers { &l.consumers } else { &l.suppliers }.clone();
                seen += l.len();
                for (slot, m) in l.iter().enumerate() {
                    let ok = pw.members.get(m.idx()).is_some_and(|mem| {
                        (mem.kind == Kind::Consumer) == consumers
                            && (mem.net == n as u32
                                || pw.multi.get(&m.0).is_some_and(|e| {
                                    e.iter().any(|e| e.0 == n as u32)
                                }))
                    });
                    check(ok, "network member")?;
                    pw.set_slot(m.0, n as u32, slot as u32);
                }
            }
            let net = &mut pw.nets[n];
            check(
                sv.gens.len() == net.gens.len() && sv.charges.len() == net.accs.len(),
                "network groups",
            )?;
            check(net.by.len() <= sv.by.len(), "tags")?;
            let rate = |i: usize| net.by.get(i).map_or(0, |r| r.rate());
            net.by = sv.by.iter().enumerate().map(|(i, &total)| Rate::new(rate(i), total, 0)).collect();
            for (t, g) in net.gens.iter_mut().zip(&sv.gens) {
                [t.used, t.avail] = *g;
            }
            for (g, &c) in net.accs.iter_mut().zip(&sv.charges) {
                check(c <= g.count as u128 * g.spec.capacity as u128, "charge")?;
                g.charge = c;
            }
        }
        check(seen == expect, "network members")?;
        pw.free_members = list(r)?;
        check_free(&pw.free_members, pw.members.iter().map(|m| m.kind != Kind::Free))?;
        for _ in 0..r.u32()? {
            let (m, delta) = (MemberId(r.u32()?), r.u64()? as i64);
            let kind = pw.members.get(m.idx()).map(|m| m.kind);
            check(kind == Some(Kind::Consumer), "re-homed member")?;
            pw.rehomed.push((m, delta));
        }
        pw.track_moved = r.bool()?;
        pw.moved = ids(r)?;
        check(pw.track_moved || pw.moved.is_empty(), "moved while not tracking")?;
        let consumer = |m: &MemberId| {
            pw.members.get(m.idx()).is_some_and(|m| m.kind == Kind::Consumer)
        };
        check(pw.moved.iter().all(consumer), "moved member")?;
        Ok(pw)
    }
}

/// The free list must name every dead index exactly once.
fn check_free(free: &[u32], alive: impl Iterator<Item = bool>) -> Result<(), SnapError> {
    let mut sorted = free.to_vec();
    sorted.sort_unstable();
    let dead = alive.enumerate().filter(|x| !x.1).map(|x| x.0 as u32);
    check(dead.eq(sorted), "free list")
}
