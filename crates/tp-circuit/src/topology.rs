//! Wires: merging and splitting networks.
//!
//! A node is one colour of one connector: `connector * 2 + colour`. Every wired
//! node stores its network directly, and a merge relabels the smaller side. A
//! node without wires is in no network and sees nothing, not even its own
//! output.

use super::*;

impl Circuits {
    /// Joins two connectors with a wire, merging their networks of that colour.
    /// The larger network (the lower id on a tie) keeps its id. False, with no
    /// effect, if already wired or the same connector.
    pub fn connect(&mut self, a: ConnectorId, b: ConnectorId, wire: Wire) -> bool {
        debug_assert!(self.conns[a.idx()].alive && self.conns[b.idx()].alive);
        let (a, b) = (node(a, wire), node(b, wire));
        if a == b {
            return false;
        }
        let Err(at) = self.nodes[a as usize].wires.binary_search(&b) else {
            return false;
        };
        self.nodes[a as usize].wires.insert(at, b);
        let at = self.nodes[b as usize].wires.binary_search(&a).unwrap_err();
        self.nodes[b as usize].wires.insert(at, a);
        let (na, nb) = (self.nodes[a as usize].net, self.nodes[b as usize].net);
        let net = match (na, nb) {
            (NIL, NIL) => self.new_net(),
            (NIL, n) | (n, NIL) => n,
            _ if na == nb => return true, // Same nodes, same value.
            _ => {
                let (la, lb) = (self.nets[na as usize].nodes.len(), self.nets[nb as usize].nodes.len());
                let (keep, gone) = if (lb, na) > (la, nb) { (nb, na) } else { (na, nb) };
                for n in std::mem::take(&mut self.nets[gone as usize].nodes) {
                    self.put_in_net(n, keep);
                }
                self.free_net(gone);
                keep
            }
        };
        for n in [a, b] {
            if self.nodes[n as usize].net == NIL {
                self.put_in_net(n, net);
            }
        }
        self.stale(net);
        true
    }

    /// Removes a wire, splitting the network if that disconnects it. False if
    /// there was none.
    pub fn disconnect(&mut self, a: ConnectorId, b: ConnectorId, wire: Wire) -> bool {
        self.cut(node(a, wire), node(b, wire))
    }

    pub(crate) fn cut(&mut self, a: u32, b: u32) -> bool {
        let Ok(at) = self.nodes[a as usize].wires.binary_search(&b) else {
            return false;
        };
        self.nodes[a as usize].wires.remove(at);
        let at = self.nodes[b as usize].wires.binary_search(&a).expect("wires are symmetric");
        self.nodes[b as usize].wires.remove(at);

        let net = self.nodes[a as usize].net;
        let mut whole = true;
        for n in [a, b] {
            if self.nodes[n as usize].wires.is_empty() {
                self.drop_from_net(n);
                self.wake_node(n);
                whole = false;
            }
        }
        if self.nets[net as usize].nodes.is_empty() {
            self.free_net(net);
            return true;
        }
        if whole {
            let Some(piece) = self.severed(a.min(b), a.max(b)) else {
                return true; // Still connected another way.
            };
            let new = self.new_net();
            for n in piece {
                self.drop_from_net(n);
                self.put_in_net(n, new);
            }
            self.stale(new);
        }
        self.stale(net);
        true
    }

    /// The nodes on one side if `a` and `b` are no longer connected.
    ///
    /// Two searches advance one node each in turn, so the cost follows the
    /// smaller side or the detour, not the network. The side that finishes
    /// first (`a`'s on a tie) is returned and leaves; the other keeps the id.
    fn severed(&mut self, a: u32, b: u32) -> Option<Vec<u32>> {
        let mut seen = [vec![a], vec![b]];
        let mut head = [0; 2];
        self.nodes[a as usize].mark = 1;
        self.nodes[b as usize].mark = 2;
        let done = 'search: loop {
            for side in 0..2 {
                let Some(&n) = seen[side].get(head[side]) else {
                    break 'search Some(side);
                };
                head[side] += 1;
                for w in 0..self.nodes[n as usize].wires.len() {
                    let q = self.nodes[n as usize].wires[w];
                    let mark = &mut self.nodes[q as usize].mark;
                    if *mark == 0 {
                        *mark = side as u8 + 1;
                        seen[side].push(q);
                    } else if *mark != side as u8 + 1 {
                        break 'search None;
                    }
                }
            }
        };
        for &n in seen.iter().flatten() {
            self.nodes[n as usize].mark = 0;
        }
        done.map(|side| std::mem::take(&mut seen[side]))
    }

    pub(crate) fn put_in_net(&mut self, n: u32, net: u32) {
        let list = &mut self.nets[net as usize].nodes;
        list.push(n);
        self.nodes[n as usize].slot = list.len() as u32 - 1;
        self.nodes[n as usize].net = net;
    }

    fn drop_from_net(&mut self, n: u32) {
        let Node { net, slot, .. } = self.nodes[n as usize];
        let list = &mut self.nets[net as usize].nodes;
        list.swap_remove(slot as usize);
        if let Some(&moved) = list.get(slot as usize) {
            self.nodes[moved as usize].slot = slot;
        }
        self.nodes[n as usize].net = NIL;
    }

    fn new_net(&mut self) -> u32 {
        let n = self.free_nets.pop().unwrap_or_else(|| {
            self.nets.push(Net::default());
            self.nets.len() as u32 - 1
        });
        self.nets[n as usize].alive = true;
        n
    }

    /// `queued` outlives the network, because its queue entry does.
    fn free_net(&mut self, n: u32) {
        let queued = self.nets[n as usize].queued;
        self.nets[n as usize] = Net { queued, ..Net::default() };
        self.free_nets.push(n);
    }

    /// Schedules a full rebuild of a network whose membership, or whose
    /// members' dependencies, changed.
    pub(crate) fn stale(&mut self, net: u32) {
        self.nets[net as usize].stale = true;
        self.queue_net(net);
    }

    #[inline]
    pub(crate) fn queue_net(&mut self, net: u32) {
        let n = &mut self.nets[net as usize];
        if !n.queued {
            n.queued = true;
            self.net_queue.push(net);
        }
    }

    /// Marks both networks of a connector for a rebuild.
    pub(crate) fn stale_conn(&mut self, c: u32) {
        for n in [c * 2, c * 2 + 1] {
            let net = self.nodes[n as usize].net;
            if net != NIL {
                self.stale(net);
            }
        }
    }

    /// Wakes whatever reads a node's connector.
    fn wake_node(&mut self, n: u32) {
        let c = self.conns[(n / 2) as usize];
        if c.comb != NIL {
            self.wake_comb(c.comb);
        }
        let mut r = c.readers;
        while r != NIL {
            self.wake_reader(r);
            r = self.readers[r as usize].next;
        }
    }
}
