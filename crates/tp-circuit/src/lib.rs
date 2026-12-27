//! Signal networks. See docs/DESIGN.md section 17.
//!
//! **Model.** A *connector* is a place on an entity that takes red and green
//! wires. Connectors joined by wires of one colour form a *network*. *Emitters*
//! put a sparse vector of signals on their connector; a network's value is the
//! wrapping sum of its emitters. *Combinators* turn the value at their input
//! connector into an emitter on their output connector. *Readers* report when
//! something they watch changes. Whatever looks at a connector sees the sum of
//! its red and green networks, unless told to use one of them.
//!
//! **Timing.** Call the networks' values during tick `t` `V(t)`.
//! 1. Every output set before the call to `tick`, and every combinator output
//!    computed in tick `t - 1`, is part of `V(t)`.
//! 2. Combinators whose inputs differ from `V(t - 1)` compute their output from
//!    `V(t)`. It becomes visible in `V(t + 1)`.
//! 3. Readers are tested on `V(t)` and changes are returned from tick `t`.
//!
//! So each combinator adds exactly one tick, and one that adds 1 to its own
//! output counts up by 1 per tick. Constant combinators have no inputs and act
//! like any other emitter: a change shows in the next `tick`. Wiring and
//! parameter changes take effect in the next `tick` too.
//!
//! **Cost.** A tick touches only networks whose sum changed, and wakes only
//! what depends on a signal that changed. Because sums wrap, adding an
//! emitter's difference to a network is exact in any order, so a network is
//! summed from scratch only after its wiring or its members changed.
//!
//! **Order.** Everything evaluated within a tick reads `V(t)` and writes only
//! what is seen in `V(t + 1)`, so queue order cannot affect results. Random
//! draws are the exception and happen in a fixed order.
#![forbid(unsafe_code)]

mod eval;
mod params;
mod snap;
mod tick;
mod topology;

pub use params::*;

use eval::{normalise, Scratch};
use std::cmp::Reverse;
use std::collections::BinaryHeap;
use tp_base::{dense_id, QualityId, Rng, SurfaceId, Tick};

dense_id!(/// A signal: kind, prototype and quality, numbered by the caller. The order
    /// is visible (first match, ties), so number them in display order.
    SignalId, u32);
dense_id!(/// A pair of red and green wire attachment points.
    ConnectorId, u32);
dense_id!(/// A network of one colour. Freed ids are reused, last freed first.
    NetId, u32);
dense_id!(EmitterId, u32);
dense_id!(CombinatorId, u32);
dense_id!(ReaderId, u32);

impl SignalId {
    /// Stands for each signal present, one at a time.
    pub const EACH: SignalId = SignalId(u32::MAX - 1);
    /// True for at least one signal; as an output, the one that matched.
    pub const ANYTHING: SignalId = SignalId(u32::MAX - 2);
    /// True for all signals (also for none); as an output, all of them.
    pub const EVERYTHING: SignalId = SignalId(u32::MAX - 3);

    pub const fn is_special(self) -> bool {
        self.0 >= Self::EVERYTHING.0 && self.is_some()
    }
    /// A real signal, that can be on a wire.
    pub const fn is_plain(self) -> bool {
        self.0 < Self::EVERYTHING.0
    }
}

/// What selectors need to know about a signal.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct SignalInfo {
    /// Same for all qualities of one signal.
    pub base: u32,
    pub quality: QualityId,
    /// Zero for anything that is not an item.
    pub stack_size: i32,
    pub rocket_capacity: i32,
}

/// Static data about signals, indexed by [`SignalId`].
#[derive(Clone, PartialEq, Eq, Debug, Default)]
pub struct SignalTable {
    info: Vec<SignalInfo>,
    /// Level of each quality, for comparisons.
    levels: Vec<u32>,
    /// `(base, quality, signal)`, sorted. Derived.
    variants: Vec<(u32, QualityId, SignalId)>,
}

impl SignalTable {
    pub fn new(info: Vec<SignalInfo>, quality_levels: Vec<u32>) -> Self {
        let mut variants: Vec<_> =
            info.iter().enumerate().map(|(i, x)| (x.base, x.quality, SignalId(i as u32))).collect();
        variants.sort_unstable();
        SignalTable { info, levels: quality_levels, variants }
    }
    pub fn get(&self, s: SignalId) -> Option<&SignalInfo> {
        self.info.get(s.idx())
    }
    /// The signal with this base and quality.
    pub fn variant(&self, base: u32, quality: QualityId) -> Option<SignalId> {
        let i = self.variants.partition_point(|v| (v.0, v.1) < (base, quality));
        self.variants.get(i).filter(|v| (v.0, v.1) == (base, quality)).map(|v| v.2)
    }
    fn level(&self, q: QualityId) -> u32 {
        self.levels.get(q.idx()).copied().unwrap_or(0)
    }
}

/// Time of day on a surface, for the time selector.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Day {
    pub tick: u32,
    pub length: u32,
}

/// What one tick reports, each list in reader order.
#[derive(Copy, Clone, Debug)]
pub struct Changes<'a> {
    /// Conditions whose truth changed. A new condition counts as false.
    pub flips: &'a [(ReaderId, bool)],
    /// Watched signals that changed, with the new value (a new one counts as
    /// 0), and watched networks that may have changed, with 0.
    pub values: &'a [(ReaderId, i32)],
}

/// How much the last tick did. Not part of the state.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Work {
    pub networks: u32,
    pub combinators: u32,
    pub readers: u32,
}

const NIL: u32 = u32::MAX;

const fn node(c: ConnectorId, w: Wire) -> u32 {
    c.0 * 2 + w as u32
}

fn wire_of(node: u32) -> Wire {
    if node & 1 == 0 {
        Wire::Red
    } else {
        Wire::Green
    }
}

/// One colour of a connector.
#[derive(Clone)]
struct Node {
    net: u32,
    /// Position in the network's node list.
    slot: u32,
    /// Neighbours, sorted.
    wires: Vec<u32>,
    /// Scratch for splitting; 0 between calls.
    mark: u8,
}

impl Node {
    const NEW: Node = Node { net: NIL, slot: 0, wires: Vec::new(), mark: 0 };
}

#[derive(Copy, Clone)]
struct Conn {
    alive: bool,
    /// Combinator that has its input here.
    comb: u32,
    /// Heads of the lists through `Emitter::next` and `ReaderState::next`.
    emitters: u32,
    readers: u32,
}

struct Emitter {
    alive: bool,
    conn: u32,
    sel: Sel,
    next: u32,
    /// Latest output: what the networks will show in the next tick.
    out: Vec<Entry>,
}

#[derive(Default)]
struct Net {
    alive: bool,
    /// In `net_queue`.
    queued: bool,
    /// `value` and `subs` must be rebuilt; `pending` is not kept.
    stale: bool,
    nodes: Vec<u32>,
    /// Sorted by signal, no zeros.
    value: Vec<Entry>,
    /// Output differences not yet in `value`.
    pending: Vec<Entry>,
    /// `(signal or ANY, dependent)`, sorted. Derived.
    subs: Vec<(SignalId, u32)>,
}

struct Comb {
    alive: bool,
    /// False while it has no power: it then outputs nothing.
    active: bool,
    /// In `comb_queue`.
    queued: bool,
    surface: SurfaceId,
    input: u32,
    output: u32,
    emitter: u32,
    /// Random selector: the last draw, and when the next one is.
    held: SignalId,
    due: Tick,
    params: Params,
}

#[derive(Copy, Clone)]
enum ReaderKind {
    Condition(Condition),
    Value(SignalId, Sel),
    Network(Sel),
}

#[derive(Copy, Clone)]
struct ReaderState {
    alive: bool,
    /// In `reader_queue`.
    queued: bool,
    conn: u32,
    next: u32,
    kind: ReaderKind,
    /// Last reported truth or value.
    last: i32,
}

impl ReaderState {
    fn deps(&self, wire: Wire, mut f: impl FnMut(SignalId)) {
        let mut on = |s: SignalId, sel: Sel| {
            if s.is_some() && sel.has(wire) {
                f(if s.is_special() { ANY } else { s });
            }
        };
        match self.kind {
            ReaderKind::Condition(c) => {
                on(c.first.signal, c.first.nets);
                on(c.second.signal, c.second.nets);
            }
            ReaderKind::Value(s, sel) => on(s, sel),
            ReaderKind::Network(sel) => on(SignalId::EVERYTHING, sel),
        }
    }
}

/// Every signal network of the world.
///
/// The three queues hold work for the next tick. An entry outlives the thing it
/// names, as does that thing's `queued` flag, so a reused id is queued once.
pub struct Circuits {
    nodes: Vec<Node>,
    conns: Vec<Conn>,
    free_conns: Vec<u32>,
    emitters: Vec<Emitter>,
    free_emitters: Vec<u32>,
    combs: Vec<Comb>,
    free_combs: Vec<u32>,
    readers: Vec<ReaderState>,
    free_readers: Vec<u32>,
    nets: Vec<Net>,
    free_nets: Vec<u32>,
    net_queue: Vec<u32>,
    comb_queue: Vec<u32>,
    reader_queue: Vec<u32>,
    rng: Rng,
    signals: SignalTable,
    /// `(due, combinator)` of random selectors. Derived.
    timers: BinaryHeap<Reverse<(Tick, u32)>>,
    /// Time selectors, which change every tick. Derived.
    tickers: Vec<u32>,
    flips: Vec<(ReaderId, bool)>,
    changes: Vec<(ReaderId, i32)>,
    work: Work,
    tmp: Vec<Entry>,
    scratch: Scratch,
}

/// Puts `v` in a freed slot, or a new one.
fn alloc<T>(list: &mut Vec<T>, free: &mut Vec<u32>, v: T) -> u32 {
    if let Some(i) = free.pop() {
        list[i as usize] = v;
        i
    } else {
        list.push(v);
        list.len() as u32 - 1
    }
}

impl Circuits {
    pub fn new(seed: u64, signals: SignalTable) -> Self {
        Circuits {
            nodes: Vec::new(),
            conns: Vec::new(),
            free_conns: Vec::new(),
            emitters: Vec::new(),
            free_emitters: Vec::new(),
            combs: Vec::new(),
            free_combs: Vec::new(),
            readers: Vec::new(),
            free_readers: Vec::new(),
            nets: Vec::new(),
            free_nets: Vec::new(),
            net_queue: Vec::new(),
            comb_queue: Vec::new(),
            reader_queue: Vec::new(),
            rng: Rng::new(seed),
            signals,
            timers: BinaryHeap::new(),
            tickers: Vec::new(),
            flips: Vec::new(),
            changes: Vec::new(),
            work: Work::default(),
            tmp: Vec::new(),
            scratch: Scratch::default(),
        }
    }

    pub fn signals(&self) -> &SignalTable {
        &self.signals
    }

    /// Replaces the signal table. Existing signals must keep their ids.
    pub fn set_signals(&mut self, signals: SignalTable) {
        self.signals = signals;
        for c in 0..self.combs.len() as u32 {
            if self.combs[c as usize].alive && matches!(self.combs[c as usize].params, Params::Selector(_)) {
                self.wake_comb(c);
            }
        }
    }

    // --- connectors ------------------------------------------------------

    pub fn add_connector(&mut self) -> ConnectorId {
        let conn = Conn { alive: true, comb: NIL, emitters: NIL, readers: NIL };
        let c = alloc(&mut self.conns, &mut self.free_conns, conn);
        // A freed connector left its nodes unwired.
        self.nodes.resize(self.conns.len() * 2, Node::NEW);
        ConnectorId(c)
    }

    /// Removes a connector with its wires, emitters and readers. A
    /// combinator's connectors go with [`Circuits::remove_combinator`].
    pub fn remove_connector(&mut self, c: ConnectorId) {
        debug_assert!(self.conns[c.idx()].alive);
        for n in [node(c, Wire::Red), node(c, Wire::Green)] {
            while let Some(&to) = self.nodes[n as usize].wires.last() {
                self.cut(n, to);
            }
        }
        while self.conns[c.idx()].emitters != NIL {
            self.remove_emitter(EmitterId(self.conns[c.idx()].emitters));
        }
        while self.conns[c.idx()].readers != NIL {
            self.remove_reader(ReaderId(self.conns[c.idx()].readers));
        }
        self.conns[c.idx()].alive = false;
        self.free_conns.push(c.0);
    }

    /// The network on one wire of a connector, if it has wires.
    pub fn network(&self, c: ConnectorId, wire: Wire) -> Option<NetId> {
        Some(self.nodes[node(c, wire) as usize].net).filter(|&n| n != NIL).map(NetId)
    }

    /// Connectors wired directly to this one.
    pub fn wires(&self, c: ConnectorId, wire: Wire) -> impl Iterator<Item = ConnectorId> + '_ {
        self.nodes[node(c, wire) as usize].wires.iter().map(|&n| ConnectorId(n / 2))
    }

    /// Number of connectors in a network.
    pub fn network_size(&self, net: NetId) -> usize {
        self.nets[net.idx()].nodes.len()
    }

    // --- emitters --------------------------------------------------------

    /// Adds a silent emitter that writes to the chosen wires of a connector.
    /// A connector can have several.
    pub fn add_emitter(&mut self, at: ConnectorId, sel: Sel) -> EmitterId {
        debug_assert!(self.conns[at.idx()].alive);
        let head = self.conns[at.idx()].emitters;
        let em = Emitter { alive: true, conn: at.0, sel, next: head, out: Vec::new() };
        let e = alloc(&mut self.emitters, &mut self.free_emitters, em);
        self.conns[at.idx()].emitters = e;
        EmitterId(e)
    }

    pub fn remove_emitter(&mut self, e: EmitterId) {
        debug_assert!(self.emitters[e.idx()].alive);
        self.stage(e.0, &[]);
        let Emitter { conn, next, .. } = self.emitters[e.idx()];
        if self.conns[conn as usize].emitters == e.0 {
            self.conns[conn as usize].emitters = next;
        } else {
            let mut p = self.conns[conn as usize].emitters;
            while self.emitters[p as usize].next != e.0 {
                p = self.emitters[p as usize].next;
            }
            self.emitters[p as usize].next = next;
        }
        self.emitters[e.idx()] = Emitter { alive: false, conn: NIL, sel: Sel::NEITHER, next: NIL, out: Vec::new() };
        self.free_emitters.push(e.0);
    }

    /// Replaces an emitter's whole output. Any order; duplicates add up.
    pub fn set_output(&mut self, e: EmitterId, values: &[Entry]) {
        let mut v = std::mem::take(&mut self.tmp);
        v.clear();
        v.extend(values.iter().filter(|x| x.0.is_plain()));
        normalise(&mut v);
        self.stage(e.0, &v);
        self.tmp = v;
    }

    /// Adds `delta` to one signal of an emitter's output.
    pub fn add_output(&mut self, e: EmitterId, signal: SignalId, delta: i32) {
        debug_assert!(signal.is_plain());
        if delta != 0 {
            self.stage_delta(e.0, signal, delta);
        }
    }

    /// An emitter's latest output, visible to networks from the next tick.
    pub fn output(&self, e: EmitterId) -> &[Entry] {
        &self.emitters[e.idx()].out
    }

    // --- combinators -----------------------------------------------------

    /// Adds a combinator with its connectors. A constant combinator has one,
    /// used as both input and output.
    pub fn add_combinator(&mut self, params: Params, surface: SurfaceId) -> CombinatorId {
        let output = self.add_connector();
        let constant = matches!(params, Params::Constant { .. });
        let input = if constant { output } else { self.add_connector() };
        let emitter = self.add_emitter(output, Sel::BOTH).0;
        let queued = self.free_combs.last().is_some_and(|&c| self.combs[c as usize].queued);
        let comb = Comb {
            alive: true,
            active: true,
            queued,
            surface,
            input: input.0,
            output: output.0,
            emitter,
            held: SignalId::NONE,
            due: 0,
            params,
        };
        let c = alloc(&mut self.combs, &mut self.free_combs, comb);
        if !constant {
            self.conns[input.idx()].comb = c;
        }
        self.params_changed(c);
        CombinatorId(c)
    }

    pub fn remove_combinator(&mut self, c: CombinatorId) {
        let comb = &mut self.combs[c.idx()];
        debug_assert!(comb.alive);
        comb.alive = false;
        comb.params = Params::Constant { enabled: false, sections: Vec::new() };
        let (input, output) = (comb.input, comb.output);
        self.tickers.retain(|&t| t != c.0);
        self.remove_connector(ConnectorId(output));
        if input != output {
            self.remove_connector(ConnectorId(input));
        }
        self.free_combs.push(c.0);
    }

    /// Changes what a combinator does. A constant combinator must stay one, and
    /// no other can become one. False, with no effect, otherwise.
    pub fn set_params(&mut self, c: CombinatorId, params: Params) -> bool {
        let constant = |p: &Params| matches!(p, Params::Constant { .. });
        let comb = &mut self.combs[c.idx()];
        debug_assert!(comb.alive);
        if constant(&comb.params) != constant(&params) {
            return false;
        }
        comb.params = params;
        comb.held = SignalId::NONE;
        comb.due = 0;
        let input = comb.input;
        self.stale_conn(input);
        self.params_changed(c.0);
        true
    }

    fn params_changed(&mut self, c: u32) {
        self.tickers.retain(|&t| t != c);
        match self.combs[c as usize].params {
            Params::Constant { .. } => return self.emit_constant(c),
            Params::Selector(Selector::Random { .. }) => self.timers.push(Reverse((0, c))),
            Params::Selector(Selector::Time { .. }) => self.tickers.push(c),
            _ => {}
        }
        self.wake_comb(c);
    }

    fn emit_constant(&mut self, c: u32) {
        let mut out = std::mem::take(&mut self.tmp);
        let mut scratch = std::mem::take(&mut self.scratch);
        self.output_of(c, 0, &[], &mut scratch, &mut out);
        self.stage(self.combs[c as usize].emitter, &out);
        self.tmp = out;
        self.scratch = scratch;
    }

    /// Whether the combinator has power. Without, it outputs nothing.
    pub fn set_active(&mut self, c: CombinatorId, active: bool) {
        let comb = &mut self.combs[c.idx()];
        if comb.active == active {
            return;
        }
        comb.active = active;
        if matches!(comb.params, Params::Constant { .. }) {
            self.emit_constant(c.0);
        } else {
            self.wake_comb(c.0);
        }
    }

    pub fn params(&self, c: CombinatorId) -> &Params {
        &self.combs[c.idx()].params
    }
    pub fn input(&self, c: CombinatorId) -> ConnectorId {
        ConnectorId(self.combs[c.idx()].input)
    }
    pub fn output_connector(&self, c: CombinatorId) -> ConnectorId {
        ConnectorId(self.combs[c.idx()].output)
    }
    /// The emitter that carries a combinator's output, to read with
    /// [`Circuits::output`].
    pub fn emitter(&self, c: CombinatorId) -> EmitterId {
        EmitterId(self.combs[c.idx()].emitter)
    }

    // --- readers ---------------------------------------------------------

    fn add_reader(&mut self, at: ConnectorId, kind: ReaderKind) -> ReaderId {
        debug_assert!(self.conns[at.idx()].alive);
        let queued = self.free_readers.last().is_some_and(|&r| self.readers[r as usize].queued);
        let next = self.conns[at.idx()].readers;
        let reader = ReaderState { alive: true, queued, conn: at.0, next, kind, last: 0 };
        let r = alloc(&mut self.readers, &mut self.free_readers, reader);
        self.conns[at.idx()].readers = r;
        self.stale_conn(at.0);
        self.wake_reader(r);
        ReaderId(r)
    }

    /// Watches a condition. It starts as false; if it is true, the next tick
    /// reports that.
    pub fn add_condition(&mut self, at: ConnectorId, c: Condition) -> ReaderId {
        self.add_reader(at, ReaderKind::Condition(c))
    }

    /// Watches the value of one signal, starting from 0.
    pub fn watch_signal(&mut self, at: ConnectorId, sel: Sel, signal: SignalId) -> ReaderId {
        debug_assert!(signal.is_plain());
        self.add_reader(at, ReaderKind::Value(signal, sel))
    }

    /// Watches for any change, for readers that then call
    /// [`Circuits::values`]. It can report without a change after wiring or
    /// members of the network changed.
    pub fn watch_all(&mut self, at: ConnectorId, sel: Sel) -> ReaderId {
        self.add_reader(at, ReaderKind::Network(sel))
    }

    /// Replaces a condition, keeping its last reported truth.
    pub fn set_condition(&mut self, r: ReaderId, c: Condition) {
        let reader = &mut self.readers[r.idx()];
        debug_assert!(reader.alive && matches!(reader.kind, ReaderKind::Condition(_)));
        reader.kind = ReaderKind::Condition(c);
        let conn = reader.conn;
        self.stale_conn(conn);
        self.wake_reader(r.0);
    }

    pub fn remove_reader(&mut self, r: ReaderId) {
        let ReaderState { alive, conn, next, .. } = self.readers[r.idx()];
        debug_assert!(alive);
        if self.conns[conn as usize].readers == r.0 {
            self.conns[conn as usize].readers = next;
        } else {
            let mut p = self.conns[conn as usize].readers;
            while self.readers[p as usize].next != r.0 {
                p = self.readers[p as usize].next;
            }
            self.readers[p as usize].next = next;
        }
        self.readers[r.idx()].alive = false;
        self.stale_conn(conn);
        self.free_readers.push(r.0);
    }

    /// Truth of a condition as of the last tick.
    pub fn is_true(&self, r: ReaderId) -> bool {
        self.readers[r.idx()].last != 0
    }

    /// Value of a watched signal as of the last tick.
    pub fn watched(&self, r: ReaderId) -> i32 {
        self.readers[r.idx()].last
    }

    /// What the last tick did.
    pub fn work(&self) -> Work {
        self.work
    }
}
