//! Nodes and connections: merging and splitting segments.
//!
//! Every node stores its segment directly and a merge relabels the smaller
//! side: amortised O(log n) per node, and no find step when a port is used.

use super::*;

/// Longest side of a box.
pub(crate) fn extent(t: [i32; 4]) -> u32 {
    let side = |lo: i32, hi: i32| (hi as i64 - lo as i64).clamp(0, u32::MAX as i64) as u32;
    side(t[0], t[2]).max(side(t[1], t[3]))
}

fn cover(a: [i32; 4], b: [i32; 4]) -> [i32; 4] {
    [a[0].min(b[0]), a[1].min(b[1]), a[2].max(b[2]), a[3].max(b[3])]
}

/// One search of a split check: `seen[..head]` is expanded.
struct Search {
    seen: Vec<u32>,
    head: usize,
    /// Search this one was fused into (itself for a root). Never higher than
    /// its own index, so a root is the first start of its piece.
    parent: usize,
}

fn root(s: &[Search], mut i: usize) -> usize {
    while s[i].parent != i {
        i = s[i].parent;
    }
    i
}

/// Combines what two sides hold or are filtered to.
fn agree(a: (u16, u16), b: (u16, u16)) -> Result<(u16, u16), ConnectError> {
    let either = |x: u16, y: u16| if x == NO_FLUID { y } else { x };
    let clash = |x: u16, y: u16| x != y && x != NO_FLUID && y != NO_FLUID;
    if clash(a.0, b.0) {
        return Err(ConnectError::Fluids(FluidId(a.0), FluidId(b.0)));
    }
    if clash(a.1, b.1) {
        return Err(ConnectError::Filters(FluidId(a.1), FluidId(b.1)));
    }
    let (fluid, filter) = (either(a.0, b.0), either(a.1, b.1));
    if clash(fluid, filter) {
        return Err(ConnectError::Filtered { filter: FluidId(filter), fluid: FluidId(fluid) });
    }
    Ok((fluid, filter))
}

impl Fluids {
    /// Adds an empty node in a segment of its own.
    pub fn add_node(&mut self, spec: NodeSpec) -> NodeId {
        let node = Node {
            capacity: spec.capacity.clamp(1, MAX_AMOUNT),
            tiles: spec.tiles,
            limit: spec.max_extent,
            slot: 0,
            ports: NIL,
            filter: spec.filter.0,
            watcher: NIL,
            alive: true,
            links: Vec::new(),
        };
        let n = alloc(&mut self.nodes, &mut self.free_nodes, node);
        if n as usize == self.node_seg.len() {
            self.node_seg.push(NIL);
            self.mark.push(NIL);
        }
        let s = self.new_seg();
        self.adopt(s, &[n]);
        NodeId(n)
    }

    /// Whether [`Fluids::connect`] would succeed.
    pub fn can_connect(&self, a: NodeId, b: NodeId) -> Result<(), ConnectError> {
        if a == b {
            return Err(ConnectError::SameNode);
        }
        if self.nodes[a.idx()].links.binary_search(&b.0).is_ok() {
            return Err(ConnectError::AlreadyConnected);
        }
        self.can_join(FluidId::NONE, &[a, b])
    }

    /// Whether a new node with this filter could be connected to all of
    /// `neighbours`. For checking a build before doing it.
    pub fn can_join(&self, filter: FluidId, neighbours: &[NodeId]) -> Result<(), ConnectError> {
        let mut all = (NO_FLUID, filter.0);
        for n in neighbours {
            let s = &self.segs[self.segment(*n).idx()];
            all = agree(all, (s.fluid, s.filter))?;
        }
        Ok(())
    }

    /// Connects two nodes, merging their segments. The one with more nodes
    /// (the lower id on a tie) keeps its id. No effect on error.
    pub fn connect(&mut self, a: NodeId, b: NodeId) -> Result<(), ConnectError> {
        self.can_connect(a, b)?;
        for (x, y) in [(a, b), (b, a)] {
            let links = &mut self.nodes[x.idx()].links;
            let at = links.binary_search(&y.0).unwrap_err();
            links.insert(at, y.0);
        }
        let (a, b) = (self.segment(a).0, self.segment(b).0);
        if a != b {
            let size = |s: u32| self.cold[s as usize].nodes.len();
            let (keep, gone) = if (size(b), a) > (size(a), b) { (b, a) } else { (a, b) };
            self.merge(keep, gone);
        }
        Ok(())
    }

    /// Removes a connection. If that splits the segment, the contents are
    /// divided by capacity: each piece gets its share rounded down, and what
    /// is left goes one part each to the pieces in order of the lower-numbered
    /// node at the cut. False if there was no connection.
    pub fn disconnect(&mut self, a: NodeId, b: NodeId) -> bool {
        if self.nodes[a.idx()].links.binary_search(&b.0).is_err() {
            return false;
        }
        self.drop_link(a.0, b.0);
        self.drop_link(b.0, a.0);
        let s = self.segment(a).0;
        let whole = self.segs[s as usize].clone();
        self.split(s, &[a.0.min(b.0), a.0.max(b.0)], &whole, 0);
        true
    }

    /// Removes a node, its connections and its hold on any ports, which are
    /// left detached: they do nothing and must still be removed. Returns the
    /// node's share of the contents, rounded down, which leaves the system.
    /// The rest is divided as by [`Fluids::disconnect`].
    ///
    /// VERIFY against the game: whether removing a pipe loses its share.
    pub fn remove_node(&mut self, n: NodeId) -> Parcel {
        assert!(self.nodes[n.idx()].alive, "node removed twice");
        let s = self.segment(n).0;
        self.wake_all(s);
        let mut p = std::mem::replace(&mut self.nodes[n.idx()].ports, NIL);
        while p != NIL {
            let Port { next, kind, owner, .. } = self.ports[p as usize];
            match kind {
                PortKind::PumpIn | PortKind::PumpOut => {
                    let Pump { from, to, .. } = self.pumps[owner as usize];
                    // The far end may still wait on another segment.
                    self.unwait(from);
                    self.unwait(to);
                    self.pumps_on.clear(owner);
                    self.pumps[owner as usize].moved = 0;
                }
                PortKind::Flow => {
                    self.flow_set(owner).clear(owner);
                    self.flows[owner as usize].moved = 0;
                }
                PortKind::Tap | PortKind::Free => {}
            }
            let port = &mut self.ports[p as usize];
            (port.node, port.next, port.prev) = (NIL, NIL, NIL);
            p = next;
        }

        let whole = self.segs[s as usize].clone();
        let gone = part(whole.amount, self.nodes[n.idx()].capacity, whole.capacity);
        let links = std::mem::take(&mut self.nodes[n.idx()].links);
        for &l in &links {
            self.drop_link(l, n.0);
        }
        self.release(s, n.0);
        self.nodes[n.idx()].alive = false;
        self.node_seg[n.idx()] = NIL;
        self.free_nodes.push(n.0);
        if links.is_empty() {
            self.free_seg(s);
        } else {
            self.split(s, &links, &whole, gone);
        }
        if gone == 0 {
            return Parcel::default();
        }
        Parcel { fluid: FluidId(whole.fluid), amount: gone, temp: whole.temp }
    }

    /// Changes a node's filter. Refused, with no effect, if the segment holds
    /// another fluid or another node has a different filter.
    pub fn set_filter(&mut self, n: NodeId, filter: FluidId) -> Result<(), ConnectError> {
        let s = self.segment(n).0;
        let (seg, cold) = (&mut self.segs[s as usize], &mut self.cold[s as usize]);
        let old = self.nodes[n.idx()].filter;
        let others = cold.filtered - (old != NO_FLUID) as u32;
        let rest = if others == 0 { NO_FLUID } else { seg.filter };
        seg.filter = agree((seg.fluid, rest), (NO_FLUID, filter.0))?.1;
        cold.filtered = others + filter.is_some() as u32;
        self.nodes[n.idx()].filter = filter.0;
        self.wake_all(s);
        Ok(())
    }

    // --- segments --------------------------------------------------------

    pub(crate) fn new_seg(&mut self) -> u32 {
        let s = alloc(&mut self.segs, &mut self.free_segs, Seg { alive: true, ..Seg::DEAD });
        let cold = SegCold { tiles: [i32::MAX, i32::MAX, i32::MIN, i32::MIN], limit: u32::MAX, ..SegCold::default() };
        if s as usize == self.cold.len() {
            self.cold.push(cold);
        } else {
            self.cold[s as usize] = cold;
        }
        s
    }

    fn free_seg(&mut self, s: u32) {
        debug_assert!(self.cold[s as usize].nodes.is_empty());
        debug_assert_eq!(self.segs[s as usize].head, [NIL; 2]);
        self.segs[s as usize] = Seg::DEAD;
        self.cold[s as usize] = SegCold::default();
        self.free_segs.push(s);
    }

    pub(crate) fn measure(&self, nodes: &[u32]) -> ([i32; 4], u32) {
        nodes.iter().fold(([i32::MAX, i32::MAX, i32::MIN, i32::MIN], u32::MAX), |(t, l), &n| {
            let n = &self.nodes[n as usize];
            (cover(t, n.tiles), l.min(n.limit))
        })
    }

    /// Appends nodes that belong to no segment list to `s`.
    pub(crate) fn adopt(&mut self, s: u32, nodes: &[u32]) {
        let (seg, cold) = (&mut self.segs[s as usize], &mut self.cold[s as usize]);
        for &n in nodes {
            let node = &mut self.nodes[n as usize];
            node.slot = cold.nodes.len() as u32;
            cold.nodes.push(n);
            self.node_seg[n as usize] = s;
            seg.capacity += node.capacity;
            cold.tiles = cover(cold.tiles, node.tiles);
            cold.limit = cold.limit.min(node.limit);
            if node.filter != NO_FLUID {
                seg.filter = node.filter;
                cold.filtered += 1;
            }
            if node.watcher != NIL {
                cold.watched.push(n);
            }
        }
        seg.watched = !cold.watched.is_empty();
        seg.blocked = extent(cold.tiles) > cold.limit;
    }

    /// Takes a node off its segment's list. Removal can only shorten a
    /// segment, so the box is measured again only if that could unblock it;
    /// otherwise it is left stale. The caller calls `settle` afterwards.
    fn release(&mut self, s: u32, n: u32) {
        let (seg, cold) = (&mut self.segs[s as usize], &mut self.cold[s as usize]);
        let node = &self.nodes[n as usize];
        let slot = node.slot;
        cold.nodes.swap_remove(slot as usize);
        seg.capacity -= node.capacity;
        if node.filter != NO_FLUID {
            cold.filtered -= 1;
            if cold.filtered == 0 {
                seg.filter = NO_FLUID;
            }
        }
        if node.watcher != NIL {
            cold.watched.retain(|&w| w != n);
            seg.watched = !cold.watched.is_empty();
        }
        cold.stale = true;
        if let Some(&moved) = cold.nodes.get(slot as usize) {
            self.nodes[moved as usize].slot = slot;
        }
    }

    /// Measures a segment again if its box is stale and `needed`.
    fn settle(&mut self, s: u32, needed: bool) {
        if self.cold[s as usize].stale && needed {
            let (tiles, limit) = self.measure(&self.cold[s as usize].nodes);
            let cold = &mut self.cold[s as usize];
            (cold.tiles, cold.limit, cold.stale) = (tiles, limit, false);
            self.segs[s as usize].blocked = extent(tiles) > limit;
        }
    }

    fn merge(&mut self, keep: u32, gone: u32) {
        self.wake_all(keep);
        self.wake_all(gone);
        self.settle(keep, true);
        let nodes = std::mem::take(&mut self.cold[gone as usize].nodes);
        self.adopt(keep, &nodes);
        let Seg { fluid, amount, temp, rem, .. } = self.segs[gone as usize];
        self.segs[keep as usize].mix(fluid, amount, temp, rem);
        self.free_seg(gone);
        self.note_change(keep);
    }

    fn drop_link(&mut self, of: u32, to: u32) {
        let links = &mut self.nodes[of as usize].links;
        let at = links.binary_search(&to).expect("links are symmetric");
        links.remove(at);
    }

    /// Re-partitions segment `s` after a connection or node between `starts`
    /// (sorted) went away, and divides `whole.amount - gone` over the pieces.
    ///
    /// A search runs from each start, all advancing one node per round and
    /// fusing when they meet, until at most one is unfinished: the cost
    /// follows the smaller pieces, or the detour round the gap, not the
    /// segment. The unfinished piece keeps the id; if all finished, the first.
    fn split(&mut self, s: u32, starts: &[u32], whole: &Seg, gone: u64) {
        self.wake_all(s);
        let mut runs: Vec<Search> = Vec::with_capacity(starts.len());
        for (i, &n) in starts.iter().enumerate() {
            self.mark[n as usize] = i as u32;
            runs.push(Search { seen: vec![n], head: 0, parent: i });
        }
        let mut roots = runs.len();
        let mut open = vec![true; runs.len()];
        while roots > 1 && open.iter().filter(|&&o| o).count() > 1 {
            for i in 0..runs.len() {
                let Some(&n) = runs[i].seen.get(runs[i].head) else { continue };
                runs[i].head += 1;
                for &q in &self.nodes[n as usize].links {
                    let owner = self.mark[q as usize];
                    if owner == NIL {
                        self.mark[q as usize] = i as u32;
                        runs[i].seen.push(q);
                        continue;
                    }
                    let (x, y) = (root(&runs, owner as usize), root(&runs, i));
                    if x != y {
                        runs[x.max(y)].parent = x.min(y);
                        roots -= 1;
                    }
                }
            }
            open.fill(false);
            for i in 0..runs.len() {
                if runs[i].head < runs[i].seen.len() {
                    open[root(&runs, i)] = true;
                }
            }
        }
        for n in runs.iter().flat_map(|r| &r.seen) {
            self.mark[*n as usize] = NIL;
        }

        let keep = open.iter().position(|&o| o).map_or(0, |i| root(&runs, i));
        let mut pieces = Vec::with_capacity(roots);
        for r in 0..runs.len() {
            if runs[r].parent != r {
                continue;
            }
            if r == keep {
                pieces.push(s);
                continue;
            }
            let new = self.new_seg();
            for i in r..runs.len() {
                if root(&runs, i) == r {
                    let seen = std::mem::take(&mut runs[i].seen);
                    for &n in &seen {
                        self.release(s, n);
                    }
                    self.adopt(new, &seen);
                }
            }
            pieces.push(new);
        }
        self.settle(s, self.segs[s as usize].blocked);

        let share = |c: u64| part(whole.amount, c, whole.capacity);
        let given: u64 = pieces.iter().map(|&p| share(self.segs[p as usize].capacity)).sum();
        let mut left = whole.amount - gone - given;
        for &p in &pieces {
            let seg = &mut self.segs[p as usize];
            // A share that was rounded down, or is less than a full piece, has
            // room for one more.
            let amount = share(seg.capacity) + (left > 0) as u64;
            left = left.saturating_sub(1);
            (seg.fluid, seg.amount, seg.temp, seg.rem) = (NO_FLUID, 0, 0, 0);
            if amount > 0 {
                let rem = part(whole.rem, amount, whole.amount).min(amount - 1);
                seg.mix(whole.fluid, amount, whole.temp, rem);
            }
        }
        debug_assert_eq!(left, 0);
        pieces.into_iter().for_each(|p| self.note_change(p));
    }
}
