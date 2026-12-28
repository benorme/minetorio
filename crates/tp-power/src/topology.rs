//! Poles and wires: merging and splitting networks.
//!
//! The pole-to-network map is a union-find in its "quick-find" form: every pole
//! and member stores its network directly, and a merge relabels the lighter
//! side. That is amortised O(log n) per element over any sequence of merges,
//! and leaves the hot path (`set_draw`) without a find step.

use super::{Class, Net, NetId, NetLists, Pole, PoleId, Power, Stats, ACTIVE, NIL, RESTING};
use tp_base::SurfaceId;

/// One breadth-first search of a split check: `seen[..head]` is expanded.
struct Search {
    seen: Vec<u32>,
    head: usize,
    /// Search this one was merged into (itself for a root).
    parent: usize,
}

fn root(s: &[Search], mut i: usize) -> usize {
    while s[i].parent != i {
        i = s[i].parent;
    }
    i
}

impl Power {
    /// Adds a pole in a new network of its own.
    pub fn add_pole(&mut self, surface: SurfaceId) -> PoleId {
        let net = self.new_net(surface.0);
        let pole = Pole {
            alive: true,
            surface: surface.0,
            net,
            slot: 0,
            wires: Vec::new(),
            members: Vec::new(),
        };
        let p = if let Some(p) = self.free_poles.pop() {
            self.poles[p as usize] = pole;
            p
        } else {
            self.poles.push(pole);
            self.mark.push(NIL);
            self.poles.len() as u32 - 1
        };
        self.lists[net as usize].poles.push(p);
        PoleId(p)
    }

    /// Wires two poles together, merging their networks. The heavier network
    /// (poles plus members; the lower id on a tie) keeps its id. False, with no
    /// effect, if already wired, the same pole, or on different surfaces.
    pub fn connect(&mut self, a: PoleId, b: PoleId) -> bool {
        debug_assert!(self.poles[a.idx()].alive && self.poles[b.idx()].alive);
        if a == b || self.poles[a.idx()].surface != self.poles[b.idx()].surface {
            return false;
        }
        let Err(at) = self.poles[a.idx()].wires.binary_search(&b.0) else {
            return false;
        };
        self.poles[a.idx()].wires.insert(at, b.0);
        let at = self.poles[b.idx()].wires.binary_search(&a.0).unwrap_err();
        self.poles[b.idx()].wires.insert(at, a.0);
        let (na, nb) = (self.poles[a.idx()].net, self.poles[b.idx()].net);
        if na != nb {
            self.merge(na, nb);
        }
        true
    }

    /// Removes a wire, splitting the network if that disconnects it. False if
    /// there was none.
    pub fn disconnect(&mut self, a: PoleId, b: PoleId) -> bool {
        let Ok(at) = self.poles[a.idx()].wires.binary_search(&b.0) else {
            return false;
        };
        self.poles[a.idx()].wires.remove(at);
        self.drop_wire(b.0, a.0);
        let moved = self.split(&[a.0, b.0]);
        self.rehome(moved);
        true
    }

    /// Removes a pole with its wires and attachments. Members it alone covered
    /// become detached and their clocks freeze.
    pub fn remove_pole(&mut self, p: PoleId) {
        debug_assert!(self.poles[p.idx()].alive);
        let Pole { net, slot, wires, members, .. } = std::mem::take(&mut self.poles[p.idx()]);
        for &w in &wires {
            self.drop_wire(w, p.0);
        }
        // `unlink` edits the pole's own list too, so give it one to edit.
        self.poles[p.idx()].members = members.clone();
        for &m in &members {
            self.unlink(m, p.0);
        }
        self.drop_from_net(net, slot);
        let mut moved = self.split(&wires);
        moved.extend(members);
        self.rehome(moved);
        if self.lists[net as usize].poles.is_empty() {
            self.free_net(net);
        }
        self.free_poles.push(p.0);
    }

    fn drop_wire(&mut self, of: u32, to: u32) {
        let w = &mut self.poles[of as usize].wires;
        let at = w.binary_search(&to).expect("wires are symmetric");
        w.remove(at);
    }

    fn drop_from_net(&mut self, net: u32, slot: u32) {
        let list = &mut self.lists[net as usize].poles;
        list.swap_remove(slot as usize);
        if let Some(&moved) = list.get(slot as usize) {
            self.poles[moved as usize].slot = slot;
        }
    }

    fn put_in_net(&mut self, p: u32, net: u32) {
        let list = &mut self.lists[net as usize].poles;
        list.push(p);
        let pole = &mut self.poles[p as usize];
        pole.net = net;
        pole.slot = list.len() as u32 - 1;
    }

    fn new_net(&mut self, surface: u16) -> u32 {
        let n = if let Some(n) = self.free_nets.pop() {
            self.nets[n as usize] = Net::new(surface);
            self.counted[n as usize] = self.now;
            self.rest[n as usize] = ACTIVE;
            n
        } else {
            self.nets.push(Net::new(surface));
            self.lists.push(NetLists::default());
            self.stats.push(Stats::default());
            self.joined.push(Stats::default());
            self.counted.push(self.now);
            self.rest.push(ACTIVE);
            self.nets.len() as u32 - 1
        };
        self.nets[n as usize].serial = self.serials;
        self.serials += 1;
        self.live.reserve(n);
        self.live.set(n);
        n
    }

    fn free_net(&mut self, n: u32) {
        debug_assert_eq!(self.lists[n as usize].weight(), 0);
        let net = &mut self.nets[n as usize];
        *net = Net::new(0);
        net.alive = false;
        self.lists[n as usize] = NetLists::default();
        self.stats[n as usize] = Stats::default();
        self.joined[n as usize] = Stats::default();
        self.rest[n as usize] = RESTING;
        self.live.clear(n);
        self.free_nets.push(n);
    }

    fn merge(&mut self, a: u32, b: u32) {
        let (wa, wb) = (self.lists[a as usize].weight(), self.lists[b as usize].weight());
        let (keep, gone) = if (wb, a) > (wa, b) { (b, a) } else { (a, b) };
        for p in std::mem::take(&mut self.lists[gone as usize].poles) {
            self.put_in_net(p, keep);
        }
        let l = &self.lists[gone as usize];
        let moved = l.consumers.iter().chain(&l.suppliers).map(|m| m.0).collect();
        self.rehome(moved);
        let s = self.stats(NetId(gone));
        self.stats[keep as usize].each(&s, |a, b| a + b);
        self.joined[keep as usize].each(&s, |a, b| a + b);
        self.free_net(gone);
    }

    /// Splits a network after an edge or pole between `starts` went away.
    ///
    /// One search runs from each start, all advancing one pole per round and
    /// fusing when they meet. It stops as soon as at most one is unfinished, so
    /// the cost follows the smaller pieces (or the detour round the gap), not
    /// the network. The unfinished piece keeps the network id; if all finished
    /// in the same round, the piece with most poles does, then lowest pole id.
    /// The others get new ids in order of their lowest pole id, and continue
    /// the old network's clocks. Returns the members to re-home.
    fn split(&mut self, starts: &[u32]) -> Vec<u32> {
        if starts.len() < 2 {
            return Vec::new();
        }
        let mut s: Vec<Search> = Vec::with_capacity(starts.len());
        for (i, &p) in starts.iter().enumerate() {
            self.mark[p as usize] = i as u32;
            s.push(Search { seen: vec![p], head: 0, parent: i });
        }
        let mut roots = s.len();
        let mut open = vec![false; s.len()];
        loop {
            for i in 0..s.len() {
                let Some(&p) = s[i].seen.get(s[i].head) else { continue };
                s[i].head += 1;
                for &q in &self.poles[p as usize].wires {
                    let owner = self.mark[q as usize];
                    if owner == NIL {
                        self.mark[q as usize] = i as u32;
                        s[i].seen.push(q);
                    } else {
                        let (x, y) = (root(&s, owner as usize), root(&s, i));
                        if x != y {
                            s[x.max(y)].parent = x.min(y);
                            roots -= 1;
                        }
                    }
                }
            }
            open.fill(false);
            for i in 0..s.len() {
                if s[i].head < s[i].seen.len() {
                    open[root(&s, i)] = true;
                }
            }
            if roots == 1 || open.iter().filter(|&&o| o).count() <= 1 {
                break;
            }
        }
        for x in &s {
            for &p in &x.seen {
                self.mark[p as usize] = NIL;
            }
        }
        if roots == 1 {
            return Vec::new();
        }

        let mut pieces: Vec<(usize, Vec<u32>)> = Vec::new();
        for i in 0..s.len() {
            let r = root(&s, i);
            let seen = std::mem::take(&mut s[i].seen);
            match pieces.iter_mut().find(|p| p.0 == r) {
                Some(p) => p.1.extend(seen),
                None => pieces.push((r, seen)),
            }
        }
        for p in &mut pieces {
            p.1.sort_unstable();
        }
        pieces.sort_by_key(|p| p.1[0]);
        let mut keep = 0;
        for i in 1..pieces.len() {
            let rank = |p: &(usize, Vec<u32>)| (open[p.0], p.1.len());
            if rank(&pieces[i]) > rank(&pieces[keep]) {
                keep = i;
            }
        }
        pieces.remove(keep);

        let old = self.poles[starts[0] as usize].net;
        let classes = [Class::Primary, Class::Secondary, Class::Tertiary];
        let clock = classes.map(|c| self.clock(NetId(old), c));
        let sat = self.nets[old as usize].sat;
        let mut moved = Vec::new();
        for (_, piece) in pieces {
            let new = self.new_net(self.nets[old as usize].surface);
            self.nets[new as usize].sat = sat;
            self.nets[new as usize].clock = clock;
            for &p in &piece {
                self.drop_from_net(old, self.poles[p as usize].slot);
                self.put_in_net(p, new);
            }
            for &p in &piece {
                moved.extend_from_slice(&self.poles[p as usize].members);
            }
        }
        moved
    }

    /// Poles of a network. The order is part of the state.
    pub fn poles(&self, net: NetId) -> impl Iterator<Item = PoleId> + '_ {
        self.lists[net.idx()].poles.iter().map(|&p| PoleId(p))
    }
}
