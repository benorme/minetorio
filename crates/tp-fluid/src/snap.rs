//! Snapshot and hash. The hash covers exactly the bytes that are saved.
//!
//! Capacities, filters, extents, list requirements and active sets are derived
//! and rebuilt on load. The order of waiters is state: it is the order they
//! will be woken in.

use super::*;
use tp_base::{Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

const VERSION: u8 = 3;

fn save_list(w: &mut Writer, v: &[u32]) {
    w.u32(v.len() as u32);
    v.iter().for_each(|&x| w.u32(x));
}

fn load_list(r: &mut Reader<'_>) -> Result<Vec<u32>, SnapError> {
    // Not preallocated: the count is not to be trusted.
    let n = r.u32()?;
    (0..n).map(|_| r.u32()).collect()
}

/// Loads a free list and checks that it names exactly the dead rows.
pub(crate) fn load_free(r: &mut Reader<'_>, alive: impl Iterator<Item = bool>) -> Result<Vec<u32>, SnapError> {
    let list = load_list(r)?;
    let mut sorted = list.clone();
    sorted.sort_unstable();
    let dead = alive.enumerate().filter(|a| !a.1).map(|a| a.0 as u32);
    if !dead.eq(sorted) {
        return Err(SnapError::Invalid("free list"));
    }
    Ok(list)
}

fn check(ok: bool, what: &'static str) -> Result<(), SnapError> {
    if ok {
        Ok(())
    } else {
        Err(SnapError::Invalid(what))
    }
}

impl Fluids {
    pub(crate) fn waiters(&self, s: &Seg, list: u8) -> Vec<u32> {
        let head = s.head[list as usize];
        let mut out = Vec::new();
        let mut p = head;
        while p != NIL {
            out.push(p);
            p = self.ports[p as usize].wait_next;
            if p == head {
                break;
            }
        }
        out
    }

    /// Rebuilds the active sets: whatever could be visited and is not waiting.
    fn activate(&mut self) {
        let ready = |f: &Fluids, p: u32| f.ports[p as usize].node != NIL && f.ports[p as usize].wait == AWAKE;
        for i in 0..self.pumps.len() as u32 {
            self.pumps_on.reserve(i);
            let Pump { alive, from, to, .. } = self.pumps[i as usize];
            if alive && ready(self, from) && ready(self, to) {
                self.pumps_on.set(i);
            }
        }
        for i in 0..self.flows.len() as u32 {
            self.sources_on.reserve(i);
            self.sinks_on.reserve(i);
            let Flow { alive, port, rate, .. } = self.flows[i as usize];
            if alive && rate > 0 && ready(self, port) {
                self.flow_set(i).set(i);
            }
        }
    }
}

impl Snapshot for Fluids {
    fn save(&self, w: &mut Writer) {
        w.u8(VERSION);
        w.u32(self.nodes.len() as u32);
        for n in &self.nodes {
            w.bool(n.alive);
            if n.alive {
                w.u64(n.capacity);
                n.tiles.iter().for_each(|&v| w.i32(v));
                w.u32(n.limit);
                w.u16(n.filter);
                w.u32(n.watcher);
                save_list(w, &n.links);
            }
        }
        save_list(w, &self.free_nodes);

        w.u32(self.ports.len() as u32);
        for p in &self.ports {
            w.u8(p.kind as u8);
            if p.kind != PortKind::Free {
                w.u32(p.node);
                w.u32(p.owner);
            }
        }
        save_list(w, &self.free_ports);

        w.u32(self.segs.len() as u32);
        for (s, cold) in self.segs.iter().zip(&self.cold) {
            w.bool(s.alive);
            if !s.alive {
                continue;
            }
            save_list(w, &cold.nodes);
            save_list(w, &cold.watched);
            cold.since.iter().for_each(|&t| w.u64(t));
            w.u16(s.fluid);
            w.u64(s.amount);
            w.i32(s.temp);
            w.u64(s.rem);
            for list in [RISE, FALL] {
                let waiters = self.waiters(s, list);
                w.u32(waiters.len() as u32);
                for p in waiters {
                    w.u32(p);
                    w.u64(self.ports[p as usize].need);
                }
            }
        }
        save_list(w, &self.free_segs);

        w.u32(self.pumps.len() as u32);
        for p in &self.pumps {
            w.bool(p.alive);
            if p.alive {
                [p.rate, p.frac, p.moved].iter().for_each(|&v| w.u64(v));
                [p.from, p.to, p.token].iter().for_each(|&v| w.u32(v));
                w.u16(p.filter);
                p.sizes.iter().for_each(|&v| w.u64(v));
            }
        }
        save_list(w, &self.free_pumps);

        w.u32(self.flows.len() as u32);
        for f in &self.flows {
            w.bool(f.alive);
            if f.alive {
                w.u64(f.rate);
                w.u64(f.moved);
                w.u32(f.port);
                w.u32(f.token);
                w.i32(f.temp);
                w.u16(f.fluid);
            }
        }
        save_list(w, &self.free_flows);
        save_list(w, &self.woken);
        let changed: Vec<u32> = self.changed.iter().copied().filter(|&s| self.segs[s as usize].changed).collect();
        save_list(w, &changed);
        w.u64(self.now);
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        check(r.u8()? <= VERSION, "fluid version")?;
        let mut f = Fluids::default();
        for _ in 0..r.u32()? {
            let mut n = Node {
                capacity: 1,
                tiles: [0; 4],
                limit: 0,
                slot: 0,
                ports: NIL,
                filter: NO_FLUID,
                watcher: NIL,
                alive: r.bool()?,
                links: Vec::new(),
            };
            if n.alive {
                n.capacity = r.u64()?;
                for v in &mut n.tiles {
                    *v = r.i32()?;
                }
                n.limit = r.u32()?;
                n.filter = r.u16()?;
                n.watcher = r.u32()?;
                n.links = load_list(r)?;
                check((1..=MAX_AMOUNT).contains(&n.capacity), "node capacity")?;
                check(n.links.windows(2).all(|l| l[0] < l[1]), "node links")?;
            }
            f.nodes.push(n);
        }
        for (i, n) in f.nodes.iter().enumerate() {
            let back = |&l: &u32| {
                let other = f.nodes.get(l as usize);
                l as usize != i && other.is_some_and(|o| o.links.binary_search(&(i as u32)).is_ok())
            };
            check(n.links.iter().all(back), "node links")?;
        }
        f.free_nodes = load_free(r, f.nodes.iter().map(|n| n.alive))?;
        f.node_seg = vec![NIL; f.nodes.len()];
        f.mark = vec![NIL; f.nodes.len()];

        for i in 0..r.u32()? {
            let kind = match r.u8()? {
                0 => PortKind::Free,
                1 => PortKind::Tap,
                2 => PortKind::PumpIn,
                3 => PortKind::PumpOut,
                4 => PortKind::Flow,
                _ => return Err(SnapError::Invalid("port kind")),
            };
            let (node, owner) = if kind == PortKind::Free { (NIL, 0) } else { (r.u32()?, r.u32()?) };
            f.ports.push(Port {
                need: 0,
                node,
                next: NIL,
                prev: NIL,
                wait_next: NIL,
                wait_prev: NIL,
                owner,
                kind,
                wait: AWAKE,
                forked: false,
                pipe: false,
            });
            if node != NIL {
                check(f.nodes.get(node as usize).is_some_and(|n| n.alive), "port node")?;
                f.link_port(i);
            }
        }
        f.free_ports = load_free(r, f.ports.iter().map(|p| p.kind != PortKind::Free))?;

        for s in 0..r.u32()? {
            f.new_seg();
            if !r.bool()? {
                f.segs[s as usize] = Seg::DEAD;
                f.cold[s as usize] = SegCold::default();
                continue;
            }
            let nodes = load_list(r)?;
            check(!nodes.is_empty(), "segment nodes")?;
            for n in nodes {
                let i = n as usize;
                check(f.nodes.get(i).is_some_and(|n| n.alive) && f.node_seg[i] == NIL, "segment nodes")?;
                let filter = f.nodes[i].filter;
                let have = f.segs[s as usize].filter;
                check(filter == have || filter == NO_FLUID || have == NO_FLUID, "segment filter")?;
                f.adopt(s, &[n]);
            }
            // In the order they are told in.
            let watched = load_list(r)?;
            let sorted = |v: &[u32]| {
                let mut v = v.to_vec();
                v.sort_unstable();
                v
            };
            check(sorted(&watched) == sorted(&f.cold[s as usize].watched), "watched nodes")?;
            f.cold[s as usize].watched = watched;
            f.cold[s as usize].since = [r.u64()?, r.u64()?];
            let (fluid, amount, temp, rem) = (r.u16()?, r.u64()?, r.i32()?, r.u64()?);
            let seg = &mut f.segs[s as usize];
            let ok = if amount == 0 {
                fluid == NO_FLUID && temp == 0 && rem == 0
            } else {
                fluid != NO_FLUID && seg.accepts(fluid) && amount <= seg.capacity && rem < amount
            };
            check(ok, "segment contents")?;
            seg.mix(fluid, amount, temp, rem);
            for list in [RISE, FALL] {
                for _ in 0..r.u32()? {
                    let (p, need) = (r.u32()?, r.u64()?);
                    let port = f.ports.get(p as usize);
                    check(port.is_some_and(|p| p.wait == AWAKE && p.node != NIL), "waiter")?;
                    check(f.port_seg(p) == Some(s), "waiter")?;
                    f.wait(p, s, list, need);
                }
            }
        }
        f.free_segs = load_free(r, f.segs.iter().map(|s| s.alive))?;
        let homeless = f.nodes.iter().zip(&f.node_seg).any(|(n, &s)| n.alive && s == NIL);
        check(!homeless, "segment nodes")?;
        let split = |(n, &s): (&Node, &u32)| n.links.iter().any(|&l| f.node_seg[l as usize] != s);
        check(!f.nodes.iter().zip(&f.node_seg).any(split), "segment links")?;

        // Every port of a pump or flow must be named by exactly its owner.
        let mut owned = 0;
        let is = |f: &Fluids, p: u32, kind: PortKind, owner: u32| {
            f.ports.get(p as usize).is_some_and(|p| p.kind == kind && p.owner == owner)
        };
        for i in 0..r.u32()? {
            let mut p = Pump {
                rate: 0,
                frac: 0,
                moved: 0,
                from: NIL,
                to: NIL,
                token: 0,
                filter: NO_FLUID,
                sizes: [0; 2],
                alive: r.bool()?,
            };
            if p.alive {
                (p.rate, p.frac, p.moved) = (r.u64()?, r.u64()?, r.u64()?);
                (p.from, p.to, p.token) = (r.u32()?, r.u32()?, r.u32()?);
                (p.filter, p.sizes) = (r.u16()?, [r.u64()?, r.u64()?]);
                check(p.rate <= MAX_AMOUNT && p.frac < CLOCK_ONE, "pump rate")?;
                check(is(&f, p.from, PortKind::PumpIn, i) && is(&f, p.to, PortKind::PumpOut, i), "pump ports")?;
                owned += 2;
            }
            f.pumps.push(p);
        }
        f.free_pumps = load_free(r, f.pumps.iter().map(|p| p.alive))?;
        for i in 0..r.u32()? {
            let mut x =
                Flow { rate: 0, moved: 0, port: NIL, token: 0, temp: 0, fluid: NO_FLUID, alive: r.bool()? };
            if x.alive {
                (x.rate, x.moved) = (r.u64()?, r.u64()?);
                (x.port, x.token) = (r.u32()?, r.u32()?);
                (x.temp, x.fluid) = (r.i32()?, r.u16()?);
                check(x.rate <= MAX_AMOUNT, "flow rate")?;
                check(is(&f, x.port, PortKind::Flow, i), "flow port")?;
                owned += 1;
            }
            f.flows.push(x);
        }
        f.free_flows = load_free(r, f.flows.iter().map(|x| x.alive))?;
        let ports = f.ports.iter().filter(|p| !matches!(p.kind, PortKind::Free | PortKind::Tap)).count();
        check(ports == owned, "port owner")?;
        f.woken = load_list(r)?;
        for s in load_list(r)? {
            check(f.segs.get(s as usize).is_some_and(|s| s.alive && s.watched), "changed segment")?;
            if !f.segs[s as usize].changed {
                f.segs[s as usize].changed = true;
                f.changed.push(s);
            }
        }
        f.now = r.u64()?;
        f.activate();
        Ok(f)
    }
}

impl StateHash for Fluids {
    fn state_hash(&self, h: &mut Hasher64) {
        let mut w = Writer::default();
        self.save(&mut w);
        h.bytes(&w.buf);
    }
}
