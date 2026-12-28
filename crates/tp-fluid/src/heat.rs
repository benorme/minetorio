//! Heat: a graph of nodes that store energy and level out over connections.
//!
//! **Tick order.** [`Heat::tick`] runs sources, then connections, then sinks.
//! All connections see the temperatures left by the sources and act together,
//! so the result does not depend on any order.
//!
//! **Cost.** Only connections that carried heat, or whose ends changed
//! temperature, are visited. A connection between unchanged ends that carried
//! nothing would carry nothing again.
//!
//! **Stability.** A connection moves `difference * g`, where `g` is at most
//! `c / (n + 1)` for the pair's series capacity `c` and the larger number of
//! connections `n` at either end. Differences of one temperature step are
//! ignored, being within rounding. Together these make the total of
//! `energy^2 / capacity` fall whenever anything moves, so the graph always
//! comes to rest and never overshoots.
//!
//! VERIFY against the game: the transfer rule as a whole. The game's inputs
//! are a capacity, a transfer limit and a smallest gradient; conductance is
//! ours.

use tp_base::Bits;
use crate::{alloc, DEGREE};
use tp_base::{dense_id, Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

dense_id!(/// A machine's heat buffer or a heat pipe.
    HeatId, u32);

/// Largest energy per degree and per tick, in microjoules.
pub const MAX_ENERGY: u64 = 1 << 46;
/// Highest temperature, in `1 / DEGREE` of a degree.
pub const MAX_TEMP: u32 = 1 << 22;

const NEVER: u32 = u32::MAX;

/// Energies are in microjoules and temperatures in `1 / DEGREE` of a degree
/// above zero.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct HeatSpec {
    /// Energy to warm the node by one degree.
    pub per_degree: u64,
    /// Sources stop here. Connections do not check it.
    pub max_temp: u32,
    /// Energy per tick a connection carries for each degree of difference.
    pub conductance: u64,
    /// Most energy one connection carries per tick.
    pub max_transfer: u64,
    /// Differences up to this move nothing.
    pub min_gradient: u32,
}

/// A source's output: `base` plus `bonus` thousandths of it per neighbour.
/// VERIFY against the game: which neighbours count is the caller's decision.
pub fn source_output(base: u64, bonus: u32, neighbours: u32) -> u64 {
    let extra = base as u128 * bonus as u128 * neighbours as u128 / 1000;
    (base as u128 + extra).min(MAX_ENERGY as u128) as u64
}

/// What a tick reads and writes of a node.
#[derive(Clone, Copy)]
struct Hot {
    energy: u64,
    /// Energy per temperature step.
    step: u64,
    /// `energy / step`.
    temp: u32,
    /// Report the node once it is this warm; `NEVER` if nobody waits.
    wake_at: u32,
    /// Connections that are not on. While none is, a change of temperature has
    /// nothing to wake.
    off: u16,
    /// Has a source or a sink.
    ports: bool,
}

const _: () = assert!(size_of::<Hot>() == 32);

/// The rest of it.
#[derive(Clone)]
struct Node {
    max_temp: u32,
    min_gradient: u32,
    conductance: u64,
    max_transfer: u64,
    /// Per tick. Zero means none.
    source: u64,
    sink: u64,
    sink_min: u32,
    produced: u64,
    drawn: u64,
    alive: bool,
    /// Sorted. The order decides which ids `remove_node` frees first, so it
    /// must not depend on history that a snapshot does not hold.
    edges: Vec<u32>,
}

impl Hot {
    fn set_energy(&mut self, e: u64) {
        self.energy = e;
        self.temp = (e / self.step).min(u32::MAX as u64) as u32;
    }
    fn above(&self, temp: u32) -> u64 {
        self.energy.saturating_sub(temp as u64 * self.step)
    }
}

#[derive(Copy, Clone)]
struct Edge {
    a: u32,
    b: u32,
    /// Smallest difference ignored, and energy per step of difference.
    gate: u32,
    g: u64,
    max: u64,
    alive: bool,
}

/// Things visited by the last tick. Not part of the state.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct HeatWork {
    pub edges: u32,
    pub ports: u32,
}

/// Every heat graph of the world.
#[derive(Default)]
pub struct Heat {
    hot: Vec<Hot>,
    nodes: Vec<Node>,
    free_nodes: Vec<u32>,
    edges: Vec<Edge>,
    free_edges: Vec<u32>,
    edges_on: Bits,
    sources_on: Bits,
    sinks_on: Bits,
    /// Scratch for the tick: energy change per node, and which have one.
    delta: Vec<i64>,
    touched: Bits,
    /// Nodes that reached their `wake_at` and are not drained yet.
    warm: Vec<u32>,
    work: HeatWork,
}

impl Heat {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn add_node(&mut self, spec: HeatSpec, temp: u32) -> HeatId {
        let step = (spec.per_degree.min(MAX_ENERGY) / DEGREE as u64).max(1);
        let mut hot = Hot { energy: 0, step, temp: 0, wake_at: NEVER, off: 0, ports: false };
        let node = Node {
            max_temp: spec.max_temp.min(MAX_TEMP),
            min_gradient: spec.min_gradient,
            conductance: spec.conductance.min(MAX_ENERGY),
            max_transfer: spec.max_transfer.min(MAX_ENERGY),
            source: 0,
            sink: 0,
            sink_min: 0,
            produced: 0,
            drawn: 0,
            alive: true,
            edges: Vec::new(),
        };
        hot.set_energy(temp.min(MAX_TEMP) as u64 * step);
        let n = alloc(&mut self.nodes, &mut self.free_nodes, node);
        self.reserve_node(n);
        self.hot[n as usize] = hot;
        HeatId(n)
    }

    fn reserve_node(&mut self, n: u32) {
        self.sources_on.reserve(n);
        self.sinks_on.reserve(n);
        self.touched.reserve(n);
        self.delta.resize(self.nodes.len(), 0);
        self.hot.resize(self.nodes.len(), Hot { energy: 0, step: 1, temp: 0, wake_at: NEVER, off: 0, ports: false });
    }

    /// Removes a node and its connections. Returns the energy lost with it.
    pub fn remove_node(&mut self, n: HeatId) -> u64 {
        assert!(self.nodes[n.idx()].alive, "heat node removed twice");
        while let Some(&e) = self.nodes[n.idx()].edges.last() {
            self.remove_edge(e);
        }
        self.sources_on.clear(n.0);
        self.sinks_on.clear(n.0);
        self.nodes[n.idx()].alive = false;
        self.warm.retain(|&w| w != n.0);
        self.free_nodes.push(n.0);
        self.hot[n.idx()].energy
    }

    #[inline]
    fn edge_on(&mut self, e: u32) {
        if !self.edges_on.has(e) {
            let Edge { a, b, .. } = self.edges[e as usize];
            self.edges_on.set(e);
            self.hot[a as usize].off -= 1;
            self.hot[b as usize].off -= 1;
        }
    }

    fn find(&self, a: HeatId, b: HeatId) -> Option<u32> {
        self.nodes[a.idx()].edges.iter().copied().find(|&e| {
            let Edge { a: x, b: y, .. } = self.edges[e as usize];
            (x, y) == (a.0, b.0) || (x, y) == (b.0, a.0)
        })
    }

    /// False, with no effect, if already connected or the same node.
    pub fn connect(&mut self, a: HeatId, b: HeatId) -> bool {
        assert!(self.nodes[a.idx()].alive && self.nodes[b.idx()].alive);
        if a == b || self.find(a, b).is_some() {
            return false;
        }
        let edge = Edge { a: a.0, b: b.0, gate: 0, g: 0, max: 0, alive: true };
        let e = alloc(&mut self.edges, &mut self.free_edges, edge);
        self.edges_on.reserve(e);
        for n in [a, b] {
            self.hot[n.idx()].off += 1;
            let edges = &mut self.nodes[n.idx()].edges;
            edges.insert(edges.partition_point(|&x| x < e), e);
        }
        self.refit(a.0);
        self.refit(b.0);
        true
    }

    pub fn disconnect(&mut self, a: HeatId, b: HeatId) -> bool {
        let e = self.find(a, b);
        if let Some(e) = e {
            self.remove_edge(e);
        }
        e.is_some()
    }

    fn remove_edge(&mut self, e: u32) {
        let Edge { a, b, .. } = self.edges[e as usize];
        self.edge_on(e);
        self.edges[e as usize].alive = false;
        self.edges_on.clear(e);
        self.free_edges.push(e);
        for n in [a, b] {
            self.nodes[n as usize].edges.retain(|&x| x != e);
            self.refit(n);
        }
    }

    fn fitted(&self, e: Edge) -> Edge {
        let (a, b) = (&self.nodes[e.a as usize], &self.nodes[e.b as usize]);
        let step = |n: u32| self.hot[n as usize].step as u128;
        let series = step(e.a) * step(e.b) / (step(e.a) + step(e.b));
        let n = a.edges.len().max(b.edges.len()) as u128;
        let stable = (series / (n + 1)) as u64;
        Edge {
            gate: a.min_gradient.max(b.min_gradient).max(1),
            g: (a.conductance.min(b.conductance) / DEGREE as u64).min(stable),
            max: a.max_transfer.min(b.max_transfer),
            ..e
        }
    }

    /// Recomputes and wakes a node's connections after their number changed.
    fn refit(&mut self, n: u32) {
        for i in 0..self.nodes[n as usize].edges.len() {
            let e = self.nodes[n as usize].edges[i];
            self.edges[e as usize] = self.fitted(self.edges[e as usize]);
            self.edge_on(e);
        }
    }

    // --- sources and sinks -----------------------------------------------

    /// Adds up to `rate` every tick until the node is at its maximum. Zero
    /// turns it off. See [`source_output`] for reactors.
    pub fn set_source(&mut self, n: HeatId, rate: u64) {
        let node = &mut self.nodes[n.idx()];
        debug_assert!(node.alive);
        node.source = rate.min(MAX_ENERGY);
        if rate > 0 {
            self.sources_on.set(n.0);
        } else {
            node.produced = 0;
            self.sources_on.clear(n.0);
        }
        self.hot[n.idx()].ports = node.source > 0 || node.sink > 0;
    }

    /// Takes up to `rate` every tick from what is above `min_temp`. Zero
    /// turns it off.
    pub fn set_sink(&mut self, n: HeatId, rate: u64, min_temp: u32) {
        let node = &mut self.nodes[n.idx()];
        debug_assert!(node.alive);
        (node.sink, node.sink_min) = (rate.min(MAX_ENERGY), min_temp.min(MAX_TEMP));
        if rate > 0 {
            self.sinks_on.set(n.0);
        } else {
            node.drawn = 0;
            self.sinks_on.clear(n.0);
        }
        self.hot[n.idx()].ports = node.source > 0 || node.sink > 0;
    }

    /// Energy the node's source added in the last tick.
    pub fn produced(&self, n: HeatId) -> u64 {
        self.nodes[n.idx()].produced
    }

    /// Energy the node's sink took in the last tick.
    pub fn drawn(&self, n: HeatId) -> u64 {
        self.nodes[n.idx()].drawn
    }

    /// Sets a node's energy and wakes whatever that concerns.
    #[inline]
    fn change(&mut self, n: u32, energy: u64) {
        let hot = &mut self.hot[n as usize];
        let (was, temp) = (hot.energy, hot.temp);
        hot.set_energy(energy);
        let Hot { temp: now, off, ports, wake_at, .. } = *hot;
        if ports {
            let node = &self.nodes[n as usize];
            if energy > was && node.sink > 0 {
                self.sinks_on.set(n);
            }
            if energy < was && node.source > 0 {
                self.sources_on.set(n);
            }
        }
        if now != temp && off > 0 {
            for k in 0..self.nodes[n as usize].edges.len() {
                self.edge_on(self.nodes[n as usize].edges[k]);
            }
        }
        if now >= wake_at {
            self.hot[n as usize].wake_at = NEVER;
            self.warm.push(n);
        }
    }

    /// Sleeps until the node is at least at `temp`, when [`Heat::drain_warm`]
    /// lists it. False, without waiting, if it already is. A node has one wait;
    /// a new one replaces it.
    pub fn wait_temp(&mut self, n: HeatId, temp: u32) -> bool {
        let node = &mut self.hot[n.idx()];
        let cold = node.temp < temp;
        node.wake_at = if cold { temp } else { NEVER };
        cold
    }

    /// Nodes that became warm enough since the last call, in that order.
    pub fn drain_warm(&mut self) -> std::vec::Drain<'_, u32> {
        self.warm.drain(..)
    }

    /// Sets a node's temperature, for loading a world.
    pub fn set_temp(&mut self, n: HeatId, temp: u32) {
        let energy = temp.min(MAX_TEMP) as u64 * self.hot[n.idx()].step;
        self.change(n.0, energy);
    }

    /// Adds up to `energy` at once and returns how much fitted.
    pub fn add(&mut self, n: HeatId, energy: u64) -> u64 {
        let node = &self.hot[n.idx()];
        let most = self.nodes[n.idx()].max_temp as u64 * node.step;
        let got = energy.min(most.saturating_sub(node.energy));
        self.change(n.0, node.energy + got);
        got
    }

    /// Takes up to `energy` at once from what is above `min_temp`.
    pub fn take(&mut self, n: HeatId, energy: u64, min_temp: u32) -> u64 {
        let node = &self.hot[n.idx()];
        let got = energy.min(node.above(min_temp));
        self.change(n.0, node.energy - got);
        got
    }

    // --- tick ------------------------------------------------------------

    pub fn tick(&mut self) {
        self.work = HeatWork::default();
        let mut at = 0;
        while let Some(n) = self.sources_on.next(at) {
            at = n + 1;
            self.work.ports += 1;
            let got = self.add(HeatId(n), self.nodes[n as usize].source);
            self.nodes[n as usize].produced = got;
            if got == 0 {
                self.sources_on.clear(n);
            }
        }

        at = 0;
        while let Some(e) = self.edges_on.next(at) {
            at = e + 1;
            self.work.edges += 1;
            let Edge { a, b, gate, g, max, .. } = self.edges[e as usize];
            let (ta, tb) = (self.hot[a as usize].temp, self.hot[b as usize].temp);
            let by = ta.abs_diff(tb);
            // Both factors are bounded so that this cannot overflow.
            let flow = if by > gate { (by as u64 * g).min(max) as i64 } else { 0 };
            if flow == 0 {
                self.edges_on.clear(e);
                self.hot[a as usize].off += 1;
                self.hot[b as usize].off += 1;
                continue;
            }
            let flow = if ta > tb { flow } else { -flow };
            self.delta[a as usize] -= flow;
            self.delta[b as usize] += flow;
            self.touched.set(a);
            self.touched.set(b);
        }
        at = 0;
        while let Some(n) = self.touched.next(at) {
            at = n + 1;
            self.touched.clear(n);
            let by = std::mem::take(&mut self.delta[n as usize]);
            let energy = self.hot[n as usize].energy as i64 + by;
            debug_assert!(energy >= 0);
            self.change(n, energy as u64);
        }

        at = 0;
        while let Some(n) = self.sinks_on.next(at) {
            at = n + 1;
            self.work.ports += 1;
            let Node { sink, sink_min, .. } = self.nodes[n as usize];
            let got = self.take(HeatId(n), sink, sink_min);
            self.nodes[n as usize].drawn = got;
            if got == 0 {
                self.sinks_on.clear(n);
            }
        }
    }

    // --- queries ---------------------------------------------------------

    pub fn temp(&self, n: HeatId) -> u32 {
        self.hot[n.idx()].temp
    }

    pub fn energy(&self, n: HeatId) -> u64 {
        self.hot[n.idx()].energy
    }

    /// Connections, sources and sinks the next tick will visit.
    pub fn active(&self) -> u32 {
        self.edges_on.len() + self.sources_on.len() + self.sinks_on.len()
    }

    pub fn work(&self) -> HeatWork {
        self.work
    }
}

const VERSION: u8 = 2;

impl Snapshot for Heat {
    /// Active sets are saved because a connection that is on but idle is
    /// harmless, while deciding afresh would change which ones are on.
    fn save(&self, w: &mut Writer) {
        w.u8(VERSION);
        w.u32(self.nodes.len() as u32);
        for (i, n) in self.nodes.iter().enumerate() {
            w.bool(n.alive);
            if !n.alive {
                continue;
            }
            let hot = &self.hot[i];
            [hot.energy, hot.step, n.conductance, n.max_transfer, n.source, n.sink, n.produced, n.drawn]
                .iter()
                .for_each(|&v| w.u64(v));
            [n.max_temp, n.min_gradient, n.sink_min, hot.wake_at].iter().for_each(|&v| w.u32(v));
            w.bool(self.sources_on.has(i as u32));
            w.bool(self.sinks_on.has(i as u32));
        }
        w.u32(self.free_nodes.len() as u32);
        self.free_nodes.iter().for_each(|&v| w.u32(v));
        w.u32(self.edges.len() as u32);
        for (i, e) in self.edges.iter().enumerate() {
            w.bool(e.alive);
            if e.alive {
                w.u32(e.a);
                w.u32(e.b);
                w.bool(self.edges_on.has(i as u32));
            }
        }
        w.u32(self.free_edges.len() as u32);
        self.free_edges.iter().for_each(|&v| w.u32(v));
        w.u32(self.warm.len() as u32);
        self.warm.iter().for_each(|&v| w.u32(v));
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        if r.u8()? != VERSION {
            return Err(SnapError::Invalid("heat version"));
        }
        let mut h = Heat::default();
        for i in 0..r.u32()? {
            let alive = r.bool()?;
            let mut v = [0u64; 8];
            let mut t = [0u32; 4];
            let mut on = [false; 2];
            if alive {
                for x in &mut v {
                    *x = r.u64()?;
                }
                for x in &mut t {
                    *x = r.u32()?;
                }
                on = [r.bool()?, r.bool()?];
                let most = MAX_TEMP as u64 * v[1];
                if v[1] == 0 || v[1] > MAX_ENERGY || v[0] > most.saturating_add(v[1]) || t[0] > MAX_TEMP || t[2] > MAX_TEMP {
                    return Err(SnapError::Invalid("heat node"));
                }
                if v[2..].iter().any(|&x| x > MAX_ENERGY) || (on[0] && v[4] == 0) || (on[1] && v[5] == 0) {
                    return Err(SnapError::Invalid("heat rate"));
                }
            }
            let n = Node {
                max_temp: t[0],
                min_gradient: t[1],
                conductance: v[2],
                max_transfer: v[3],
                source: v[4],
                sink: v[5],
                sink_min: t[2],
                produced: v[6],
                drawn: v[7],
                alive,
                edges: Vec::new(),
            };
            let mut hot = Hot { energy: 0, step: v[1].max(1), temp: 0, wake_at: t[3], off: 0, ports: v[4] > 0 || v[5] > 0 };
            hot.set_energy(v[0]);
            h.nodes.push(n);
            h.reserve_node(i);
            h.hot[i as usize] = hot;
            if on[0] {
                h.sources_on.set(i);
            }
            if on[1] {
                h.sinks_on.set(i);
            }
        }
        h.free_nodes = crate::snap::load_free(r, h.nodes.iter().map(|n| n.alive))?;
        for i in 0..r.u32()? {
            let mut e = Edge { a: 0, b: 0, gate: 0, g: 0, max: 0, alive: r.bool()? };
            h.edges_on.reserve(i);
            if e.alive {
                (e.a, e.b) = (r.u32()?, r.u32()?);
                let ok = |n: u32| h.nodes.get(n as usize).is_some_and(|n| n.alive);
                if !ok(e.a) || !ok(e.b) || e.a == e.b || h.find(HeatId(e.a), HeatId(e.b)).is_some() {
                    return Err(SnapError::Invalid("heat edge"));
                }
                h.nodes[e.a as usize].edges.push(i);
                h.nodes[e.b as usize].edges.push(i);
                if r.bool()? {
                    h.edges_on.set(i);
                } else {
                    h.hot[e.a as usize].off += 1;
                    h.hot[e.b as usize].off += 1;
                }
            }
            h.edges.push(e);
        }
        for i in 0..h.edges.len() {
            if h.edges[i].alive {
                h.edges[i] = h.fitted(h.edges[i]);
            }
        }
        h.free_edges = crate::snap::load_free(r, h.edges.iter().map(|e| e.alive))?;
        for _ in 0..r.u32()? {
            let n = r.u32()?;
            if !h.nodes.get(n as usize).is_some_and(|n| n.alive) {
                return Err(SnapError::Invalid("warm node"));
            }
            h.warm.push(n);
        }
        Ok(h)
    }
}

impl StateHash for Heat {
    fn state_hash(&self, h: &mut Hasher64) {
        let mut w = Writer::default();
        self.save(&mut w);
        h.bytes(&w.buf);
    }
}
