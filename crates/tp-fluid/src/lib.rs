//! Fluid segments, pumps and heat. See docs/DESIGN.md section 16.
//!
//! **Segments.** A segment is a connected set of nodes sharing one volume:
//! one fluid, one amount, one temperature. Nothing flows between the nodes of
//! a segment, so pipes cost nothing per tick.
//!
//! **Ports.** Everything that touches a segment (a machine's tap, either end
//! of a pump, a continuous source or sink) is a port on one of its nodes. A
//! port finds its segment through the node, so merges and splits never touch
//! ports.
//!
//! **Waiting.** A port that cannot proceed waits on its segment for an amount
//! (`rise`) or for room (`fall`). Each list keeps the smallest requirement of
//! its waiters, so a change that satisfies nobody costs one comparison. Any
//! change of topology or filter wakes every waiter of the segments involved.
//! Woken taps are reported through [`Fluids::drain_woken`]; pumps and flows go
//! back on their active set.
//!
//! **Tick order.** [`Fluids::tick`] runs sources, then pumps, then sinks, each
//! in ascending id, each seeing the effects of those before it. Node and
//! segment ids play no part. Tap calls take effect at once, in call order.
//!
//! **Temperature.** A segment stores `temp` and `rem` with
//! `heat = amount * temp + rem` and `0 <= rem < amount`: the exact weighted
//! sum of everything put in, so inflows mix the same in any order. Fluid
//! leaves at `temp`, which does not change the temperature of what stays.
#![forbid(unsafe_code)]

pub mod heat;
mod share;
mod snap;
mod tick;
mod topology;

pub use share::{Given, Stock, ROUND};
use tp_base::Bits;
use tp_base::{dense_id, FluidId};

dense_id!(/// A pipe, tank or machine fluid box: a node of the pipe graph.
    NodeId, u32);
dense_id!(/// A connected set of nodes. Freed ids are reused, last freed first.
    SegId, u32);
dense_id!(/// A machine's access to a segment.
    TapId, u32);
dense_id!(PumpId, u32);
dense_id!(/// A continuous source or sink.
    FlowId, u32);

/// Amounts are in `1 / UNIT` of a fluid unit.
pub const UNIT: u64 = 1 << 16;
/// Temperatures are in `1 / DEGREE` of a degree.
pub const DEGREE: i32 = 100;
/// A power clock's advance per tick at full power (DESIGN section 6).
pub const CLOCK_ONE: u64 = 1 << 20;
/// Largest node capacity, and largest pump or flow rate per tick.
pub const MAX_AMOUNT: u64 = 1 << 40;

const NIL: u32 = u32::MAX;
/// A requirement no segment meets: only a topology change wakes the waiter.
const NEVER: u64 = u64::MAX;
const NO_FLUID: u16 = FluidId::NONE.0;

/// Fluid leaving a segment. `fluid` is `NONE` when `amount` is zero.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Parcel {
    pub fluid: FluidId,
    pub amount: u64,
    pub temp: i32,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct NodeSpec {
    /// Clamped to `1..=MAX_AMOUNT`.
    pub capacity: u64,
    /// The only fluid allowed in the node's segment, or `NONE`.
    pub filter: FluidId,
    /// Tiles covered: `[x0, y0, x1, y1]`, upper bounds exclusive.
    pub tiles: [i32; 4],
    /// Longest side, in tiles, of a segment containing this node.
    pub max_extent: u32,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct PumpSpec {
    /// Amount per tick at full power, clamped to [`MAX_AMOUNT`].
    pub rate: u64,
    /// The only fluid it moves, or `NONE` for any.
    pub filter: FluidId,
    /// Size of the pump's own box as it counts towards the segment it draws from
    /// and towards the one it fills: no more passes than between a machine's box
    /// and a pipe. Zero where it always runs at full rate, as at a wagon.
    pub sizes: [u64; 2],
}

/// Why two nodes cannot share a segment.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum ConnectError {
    SameNode,
    AlreadyConnected,
    /// The two sides hold different fluids.
    Fluids(FluidId, FluidId),
    /// The two sides have different filters.
    Filters(FluidId, FluidId),
    /// One side's filter rejects the fluid in the other.
    Filtered { filter: FluidId, fluid: FluidId },
}

/// A segment as the GUI and renderer see it.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct SegInfo {
    pub fluid: FluidId,
    pub filter: FluidId,
    pub amount: u64,
    pub capacity: u64,
    pub temp: i32,
    pub nodes: u32,
    /// Longest side of the bounding box in tiles, and the limit on it. A
    /// segment over the limit neither gives nor accepts fluid.
    pub extent: u32,
    pub max_extent: u32,
}

/// What a machine that works every tick asks of its segment: no more than the
/// row the tick reads anyway.
#[derive(Copy, Clone, Debug, PartialEq)]
pub struct Level {
    pub seg: SegId,
    pub fluid: FluidId,
    pub filter: FluidId,
    pub amount: u64,
    pub capacity: u64,
    pub temp: i32,
    /// Over the extent limit.
    pub blocked: bool,
}

impl SegInfo {
    pub fn over_extent(&self) -> bool {
        self.extent > self.max_extent
    }
}

/// What one flow did in the last tick. A flow that stops is reported once
/// with a zero amount, then not again until it moves something.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct FlowReport {
    pub flow: FlowId,
    pub token: u32,
    pub moved: Parcel,
}

/// Things visited by the last tick. Not part of the state.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Work {
    pub flows: u32,
    pub pumps: u32,
    /// Waiter lists walked, by the tick and by tap calls since the one before.
    pub lists: u32,
    /// Taps that had a part in a round.
    pub shared: u32,
}

/// Hot per-segment row: one cache line.
#[derive(Clone)]
struct Seg {
    amount: u64,
    capacity: u64,
    rem: u64,
    /// Smallest requirement in each waiter list, or lower; `NEVER` if none.
    need: [u64; 2],
    /// First waiter of each list. Lists are circular.
    head: [u32; 2],
    temp: i32,
    fluid: u16,
    filter: u16,
    /// Over the extent limit.
    blocked: bool,
    /// Has watched nodes, and is on the list of those that changed.
    watched: bool,
    changed: bool,
    alive: bool,
}

impl Seg {
    const DEAD: Seg = Seg {
        amount: 0,
        capacity: 0,
        rem: 0,
        need: [NEVER; 2],
        head: [NIL; 2],
        temp: 0,
        fluid: NO_FLUID,
        filter: NO_FLUID,
        blocked: false,
        watched: false,
        changed: false,
        alive: false,
    };

    #[inline]
    fn room(&self) -> u64 {
        self.capacity - self.amount
    }

    /// Whether `fluid` could be in here, now or once there is room.
    #[inline]
    fn accepts(&self, fluid: u16) -> bool {
        (self.fluid == fluid || self.fluid == NO_FLUID) && (self.filter == fluid || self.filter == NO_FLUID)
    }

    /// Adds fluid whose heat is `amount * temp + rem`.
    #[inline]
    fn mix(&mut self, fluid: u16, amount: u64, temp: i32, rem: u64) {
        if amount == 0 {
            return;
        }
        if self.amount == 0 {
            (self.fluid, self.amount, self.temp, self.rem) = (fluid, amount, temp, rem);
            return;
        }
        debug_assert_eq!(self.fluid, fluid);
        self.amount += amount;
        if temp == self.temp && rem == 0 {
            return;
        }
        // Heat above `amount * self.temp`. The narrow path covers all but
        // absurd amounts and is several times cheaper than a 128-bit division.
        let by = temp as i64 - self.temp as i64;
        let narrow = (amount as i64)
            .checked_mul(by)
            .and_then(|h| h.checked_add(self.rem as i64))
            .and_then(|h| h.checked_add(rem as i64));
        let (steps, rem) = match narrow {
            Some(h) => {
                let a = self.amount as i64;
                (h.div_euclid(a), h.rem_euclid(a) as u64)
            }
            None => {
                let h = amount as i128 * by as i128 + self.rem as i128 + rem as i128;
                let a = self.amount as i128;
                (h.div_euclid(a) as i64, h.rem_euclid(a) as u64)
            }
        };
        self.temp = (self.temp as i64 + steps) as i32;
        self.rem = rem;
    }

    /// Removes fluid at `temp`. Capping `rem`, rather than scaling it, gives
    /// the same result for any order of removals.
    #[inline]
    fn draw(&mut self, amount: u64) {
        self.amount -= amount;
        if self.amount == 0 {
            (self.fluid, self.temp, self.rem) = (NO_FLUID, 0, 0);
        } else {
            self.rem = self.rem.min(self.amount - 1);
        }
    }
}

/// Per-segment data only topology changes and queries read.
#[derive(Clone, Default)]
struct SegCold {
    /// When it last had something again after it was empty, and room again after
    /// it was full.
    since: [u64; 2],
    nodes: Vec<u32>,
    /// Bounding box and smallest `max_extent` of the nodes, or of a superset
    /// of them if `stale`.
    tiles: [i32; 4],
    limit: u32,
    stale: bool,
    /// Nodes with a filter.
    filtered: u32,
    /// Watched nodes.
    watched: Vec<u32>,
}

#[derive(Clone)]
struct Node {
    capacity: u64,
    tiles: [i32; 4],
    limit: u32,
    /// Position in the segment's node list.
    slot: u32,
    /// First port.
    ports: u32,
    filter: u16,
    /// Whom to tell when the contents change, or `NIL`.
    watcher: u32,
    alive: bool,
    /// Neighbours, sorted.
    links: Vec<u32>,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[repr(u8)]
enum PortKind {
    Free = 0,
    /// `owner` is the caller's token; the port id is the tap id.
    Tap = 1,
    /// `owner` is a pump.
    PumpIn = 2,
    PumpOut = 3,
    /// `owner` is a flow.
    Flow = 4,
}

const RISE: u8 = 0;
const FALL: u8 = 1;
const AWAKE: u8 = 2;

#[derive(Copy, Clone)]
struct Port {
    need: u64,
    /// `NIL` once the node has been removed.
    node: u32,
    /// Neighbours in the node's port list.
    next: u32,
    prev: u32,
    /// Neighbours in the waiter list.
    wait_next: u32,
    wait_prev: u32,
    owner: u32,
    kind: PortKind,
    /// `RISE`, `FALL` or `AWAKE`.
    wait: u8,
    /// Its stock has a `twin`. Here because every request asks. Not saved.
    forked: bool,
    /// See `Stock::pipe`. Not saved either.
    pipe: bool,
}

#[derive(Copy, Clone)]
struct Pump {
    rate: u64,
    /// Fraction of an amount owed, in `1 / CLOCK_ONE`.
    frac: u64,
    moved: u64,
    from: u32,
    to: u32,
    token: u32,
    filter: u16,
    sizes: [u64; 2],
    alive: bool,
}

#[derive(Copy, Clone)]
struct Flow {
    rate: u64,
    moved: u64,
    port: u32,
    token: u32,
    temp: i32,
    /// What a source gives; `NO_FLUID` for a sink.
    fluid: u16,
    alive: bool,
}

/// Every fluid segment of the world.
#[derive(Default)]
pub struct Fluids {
    segs: Vec<Seg>,
    cold: Vec<SegCold>,
    free_segs: Vec<u32>,
    nodes: Vec<Node>,
    /// Segment of each node: the union-find in its quick-find form.
    node_seg: Vec<u32>,
    free_nodes: Vec<u32>,
    ports: Vec<Port>,
    free_ports: Vec<u32>,
    pumps: Vec<Pump>,
    free_pumps: Vec<u32>,
    flows: Vec<Flow>,
    free_flows: Vec<u32>,
    /// Active sets. Something not in its set waits, is detached or has no rate.
    pumps_on: Bits,
    sources_on: Bits,
    sinks_on: Bits,
    /// Tokens of woken taps not yet drained.
    woken: Vec<u32>,
    reports: Vec<FlowReport>,
    pump_changes: Vec<(u32, bool)>,
    /// Watched segments whose contents changed since the last drain.
    changed: Vec<u32>,
    sharing: share::Sharing,
    /// The tick of the last call of `share`.
    now: u64,
    work: Work,
    lists: u32,
    /// Scratch for `split`; all `NIL` between calls.
    mark: Vec<u32>,
}

fn alloc<T>(rows: &mut Vec<T>, free: &mut Vec<u32>, row: T) -> u32 {
    if let Some(i) = free.pop() {
        rows[i as usize] = row;
        i
    } else {
        rows.push(row);
        rows.len() as u32 - 1
    }
}

impl Fluids {
    pub fn new() -> Self {
        Self::default()
    }

    // --- ports -----------------------------------------------------------

    fn add_port(&mut self, node: NodeId, kind: PortKind, owner: u32) -> u32 {
        assert!(self.nodes[node.idx()].alive, "port on a removed node");
        let port = Port {
            need: 0,
            node: node.0,
            next: NIL,
            prev: NIL,
            wait_next: NIL,
            wait_prev: NIL,
            owner,
            kind,
            wait: AWAKE,
            forked: false,
            pipe: false,
        };
        let p = alloc(&mut self.ports, &mut self.free_ports, port);
        self.forget_stock(p);
        self.link_port(p);
        p
    }

    fn link_port(&mut self, p: u32) {
        let node = &mut self.nodes[self.ports[p as usize].node as usize];
        let next = std::mem::replace(&mut node.ports, p);
        self.ports[p as usize].next = next;
        if next != NIL {
            self.ports[next as usize].prev = p;
        }
    }

    fn remove_port(&mut self, p: u32) {
        self.unwait(p);
        let Port { node, next, prev, .. } = self.ports[p as usize];
        if node != NIL {
            if prev == NIL {
                self.nodes[node as usize].ports = next;
            } else {
                self.ports[prev as usize].next = next;
            }
            if next != NIL {
                self.ports[next as usize].prev = prev;
            }
        }
        self.ports[p as usize].kind = PortKind::Free;
        self.free_ports.push(p);
    }

    #[inline]
    fn port_seg(&self, p: u32) -> Option<u32> {
        self.node_seg.get(self.ports[p as usize].node as usize).copied()
    }

    // --- waiting ---------------------------------------------------------

    /// Appends the port to a waiter list of its segment `s`.
    fn wait(&mut self, p: u32, s: u32, list: u8, need: u64) {
        debug_assert_eq!(self.ports[p as usize].wait, AWAKE);
        let asks = self.asks(p, s, list, need);
        let seg = &mut self.segs[s as usize];
        let l = list as usize;
        seg.need[l] = seg.need[l].min(asks);
        let head = seg.head[l];
        let (next, prev) = if head == NIL {
            seg.head[l] = p;
            (p, p)
        } else {
            (head, self.ports[head as usize].wait_prev)
        };
        let port = &mut self.ports[p as usize];
        (port.wait, port.need, port.wait_next, port.wait_prev) = (list, need, next, prev);
        self.ports[prev as usize].wait_next = p;
        self.ports[next as usize].wait_prev = p;
    }

    /// Takes the port off its waiter list, if it is on one.
    fn unwait(&mut self, p: u32) {
        let Port { node, wait, wait_next, wait_prev, .. } = self.ports[p as usize];
        if wait == AWAKE {
            return;
        }
        let seg = &mut self.segs[self.node_seg[node as usize] as usize];
        let head = &mut seg.head[wait as usize];
        if wait_next == p {
            *head = NIL;
            seg.need[wait as usize] = NEVER;
        } else if *head == p {
            *head = wait_next;
        }
        self.ports[wait_prev as usize].wait_next = wait_next;
        self.ports[wait_next as usize].wait_prev = wait_prev;
        self.ports[p as usize].wait = AWAKE;
    }

    fn wake(&mut self, p: u32) {
        self.unwait(p);
        let Port { kind, owner, .. } = self.ports[p as usize];
        match kind {
            PortKind::Free => {}
            PortKind::Tap => self.woken.push(owner),
            PortKind::PumpIn | PortKind::PumpOut => {
                let Pump { from, to, .. } = self.pumps[owner as usize];
                self.unwait(from);
                self.unwait(to);
                self.pumps_on.set(owner);
            }
            PortKind::Flow => self.flow_set(owner).set(owner),
        }
    }

    fn flow_set(&mut self, f: u32) -> &mut Bits {
        if self.flows[f as usize].fluid == NO_FLUID {
            &mut self.sinks_on
        } else {
            &mut self.sources_on
        }
    }

    /// Wakes, in waiting order, the waiters that `have` satisfies, and calls
    /// for a round if any of them share.
    fn notify(&mut self, s: u32, list: u8, have: u64) {
        let l = list as usize;
        let head = self.segs[s as usize].head[l];
        if head == NIL {
            return;
        }
        self.lists += 1;
        let last = self.ports[head as usize].wait_prev;
        let mut least = NEVER;
        let mut p = head;
        loop {
            // Waking a pump also takes its other port off a list, but never
            // off this one: a pump waits on two segments or with one port.
            let Port { need, wait_next, .. } = self.ports[p as usize];
            if have != NEVER && self.shares(p, s, list) {
                self.call_round(s);
            } else if need <= have {
                self.wake(p);
            } else {
                least = least.min(need);
            }
            if p == last {
                break;
            }
            p = wait_next;
        }
        self.segs[s as usize].need[l] = least;
    }

    fn wake_all(&mut self, s: u32) {
        self.notify(s, RISE, NEVER);
        self.notify(s, FALL, NEVER);
    }

    // --- contents --------------------------------------------------------

    /// Adds `amount > 0`, which must fit, and wakes `rise` waiters.
    #[inline]
    fn fill(&mut self, s: u32, fluid: u16, amount: u64, temp: i32) {
        let seg = &mut self.segs[s as usize];
        if seg.amount == 0 {
            self.cold[s as usize].since[RISE as usize] = self.now;
        }
        seg.mix(fluid, amount, temp, 0);
        if seg.watched && !seg.changed {
            seg.changed = true;
            self.changed.push(s);
        }
        let seg = &self.segs[s as usize];
        if seg.amount >= seg.need[RISE as usize] {
            let have = seg.amount;
            self.notify(s, RISE, have);
        }
    }

    /// Removes `amount > 0`, which must be there, and wakes `fall` waiters.
    #[inline]
    fn drain(&mut self, s: u32, amount: u64) -> Parcel {
        let seg = &mut self.segs[s as usize];
        let out = Parcel { fluid: FluidId(seg.fluid), amount, temp: seg.temp };
        if seg.room() == 0 {
            self.cold[s as usize].since[FALL as usize] = self.now;
        }
        seg.draw(amount);
        if seg.watched && !seg.changed {
            seg.changed = true;
            self.changed.push(s);
        }
        let seg = &self.segs[s as usize];
        if seg.room() >= seg.need[FALL as usize] {
            let have = seg.room();
            self.notify(s, FALL, have);
        }
        out
    }

    /// Replaces a segment's contents, for loading a world. False, with no
    /// effect, if the fluid is filtered out. The amount is cut to capacity.
    pub fn set_contents(&mut self, s: SegId, fluid: FluidId, amount: u64, temp: i32) -> bool {
        let seg = &mut self.segs[s.idx()];
        let amount = amount.min(seg.capacity);
        if amount > 0 && (fluid.is_none() || (seg.filter != NO_FLUID && seg.filter != fluid.0)) {
            return false;
        }
        seg.draw(seg.amount);
        seg.mix(fluid.0, amount, temp, 0);
        self.note_change(s.0);
        self.wake_all(s.0);
        true
    }

    /// Throws away a node's part of what its segment holds, or with `all` the
    /// whole of it, even where the segment is too long to work. Filters stay.
    pub fn flush(&mut self, node: NodeId, all: bool) -> Parcel {
        let s = self.segment(node).0;
        let n = if all { self.segs[s as usize].amount } else { self.node_amount(node) };
        if n == 0 { Parcel::default() } else { self.drain(s, n) }
    }

    // --- watching --------------------------------------------------------

    /// Have [`Fluids::drain_changed`] list `token` whenever the node's segment
    /// has changed its contents, capacity or temperature; `None` to stop. Costs
    /// nothing while nothing changes.
    pub fn watch(&mut self, node: NodeId, token: Option<u32>) {
        let s = self.segment(node).0 as usize;
        self.nodes[node.idx()].watcher = token.unwrap_or(NIL);
        let watched = &mut self.cold[s].watched;
        watched.retain(|&n| n != node.0);
        if token.is_some() {
            watched.push(node.0);
        }
        self.segs[s].watched = !watched.is_empty();
    }

    fn note_change(&mut self, s: u32) {
        let seg = &mut self.segs[s as usize];
        if seg.watched && !seg.changed {
            seg.changed = true;
            self.changed.push(s);
        }
    }

    /// Calls `tell` with the token of every watched node whose segment changed
    /// since the last call.
    pub fn drain_changed(&mut self, mut tell: impl FnMut(u32)) {
        for s in self.changed.drain(..) {
            // The segment may be gone, or its id in use again and listed twice.
            if std::mem::take(&mut self.segs[s as usize].changed) {
                self.cold[s as usize].watched.iter().for_each(|&n| tell(self.nodes[n as usize].watcher));
            }
        }
    }

    // --- taps ------------------------------------------------------------

    /// `token` is what [`Fluids::drain_woken`] reports for this tap.
    pub fn add_tap(&mut self, node: NodeId, token: u32) -> TapId {
        TapId(self.add_port(node, PortKind::Tap, token))
    }

    pub fn remove_tap(&mut self, tap: TapId) {
        self.check_tap(tap);
        self.remove_port(tap.0);
    }

    #[inline]
    fn check_tap(&self, tap: TapId) {
        debug_assert_eq!(self.ports[tap.idx()].kind, PortKind::Tap);
    }

    /// Segment the tap is on; `None` once its node has been removed.
    pub fn tap_segment(&self, tap: TapId) -> Option<SegId> {
        self.check_tap(tap);
        self.port_seg(tap.0).map(SegId)
    }

    /// The state of the tap's segment. O(1), unlike [`Fluids::info`], which
    /// measures a segment again that has lost nodes.
    #[inline]
    pub fn level(&self, tap: TapId) -> Option<Level> {
        self.check_tap(tap);
        let s = self.port_seg(tap.0)?;
        let seg = &self.segs[s as usize];
        Some(Level {
            seg: SegId(s),
            fluid: FluidId(seg.fluid),
            filter: FluidId(seg.filter),
            amount: seg.amount,
            capacity: seg.capacity,
            temp: seg.temp,
            blocked: seg.blocked,
        })
    }

    /// Takes up to `amount` of whatever the segment holds.
    pub fn take(&mut self, tap: TapId, amount: u64) -> Parcel {
        self.check_tap(tap);
        let Some(s) = self.port_seg(tap.0) else { return Parcel::default() };
        let seg = &self.segs[s as usize];
        let n = amount.min(seg.amount);
        if n == 0 || seg.blocked {
            return Parcel::default();
        }
        self.drain(s, n)
    }

    /// Puts in up to `amount` and returns how much was accepted: nothing if
    /// the segment holds or is filtered to another fluid.
    pub fn put(&mut self, tap: TapId, fluid: FluidId, amount: u64, temp: i32) -> u64 {
        self.check_tap(tap);
        let Some(s) = self.port_seg(tap.0) else { return 0 };
        let seg = &self.segs[s as usize];
        let n = amount.min(seg.room());
        if n == 0 || seg.blocked || fluid.is_none() || !seg.accepts(fluid.0) {
            return 0;
        }
        self.fill(s, fluid.0, n, temp);
        n
    }

    /// How much of `fluid` the tap's segment can give.
    pub fn available(&self, tap: TapId, fluid: FluidId) -> u64 {
        self.check_tap(tap);
        match self.port_seg(tap.0).map(|s| &self.segs[s as usize]) {
            Some(s) if s.fluid == fluid.0 && !s.blocked => s.amount,
            _ => 0,
        }
    }

    /// How much of `fluid` the tap's segment has room for.
    pub fn room(&self, tap: TapId, fluid: FluidId) -> u64 {
        self.check_tap(tap);
        match self.port_seg(tap.0).map(|s| &self.segs[s as usize]) {
            Some(s) if s.accepts(fluid.0) && !s.blocked => s.room(),
            _ => 0,
        }
    }

    /// Sleeps until `need` of `fluid` may be available. False, without
    /// waiting, if it already is or the tap is detached. A woken caller must
    /// check again. A tap has one wait; a new one replaces it.
    pub fn wait_take(&mut self, tap: TapId, fluid: FluidId, need: u64) -> bool {
        self.unwait(tap.0);
        let Some(s) = self.port_seg(tap.0) else { return false };
        let seg = &self.segs[s as usize];
        if seg.blocked {
            self.wait(tap.0, s, FALL, NEVER);
        } else if seg.amount > 0 && seg.fluid != fluid.0 {
            // Only an empty segment can change to another fluid.
            let empty = seg.capacity;
            self.wait(tap.0, s, FALL, empty);
        } else if seg.amount < need.max(1) {
            self.wait(tap.0, s, RISE, need.max(1));
        } else {
            return false;
        }
        true
    }

    /// Sleeps until there may be room for `need` of `fluid`. As
    /// [`Fluids::wait_take`].
    pub fn wait_put(&mut self, tap: TapId, fluid: FluidId, need: u64) -> bool {
        self.unwait(tap.0);
        let Some(s) = self.port_seg(tap.0) else { return false };
        !self.wait_room(tap.0, s, fluid.0, need.max(1))
    }

    /// True if there is room for `need`; otherwise the port now waits for it.
    fn wait_room(&mut self, p: u32, s: u32, fluid: u16, need: u64) -> bool {
        let seg = &self.segs[s as usize];
        let until = if seg.blocked {
            NEVER
        } else if !seg.accepts(fluid) {
            seg.capacity
        } else if seg.room() < need {
            need
        } else {
            return true;
        };
        self.wait(p, s, FALL, until);
        false
    }

    pub fn cancel_wait(&mut self, tap: TapId) {
        self.check_tap(tap);
        self.unwait(tap.0);
    }

    /// Tokens of taps woken since the last call, in wake order. A tap is
    /// listed once per wait.
    pub fn drain_woken(&mut self) -> std::vec::Drain<'_, u32> {
        self.woken.drain(..)
    }

    // --- pumps -----------------------------------------------------------

    /// A link moving fluid from `from`'s segment to `to`'s. `token` is passed
    /// to the `advance` argument of [`Fluids::tick`].
    pub fn add_pump(&mut self, from: NodeId, to: NodeId, spec: PumpSpec, token: u32) -> PumpId {
        let pump = Pump {
            rate: spec.rate.min(MAX_AMOUNT),
            frac: 0,
            moved: 0,
            from: NIL,
            to: NIL,
            token,
            filter: spec.filter.0,
            sizes: spec.sizes,
            alive: true,
        };
        let i = alloc(&mut self.pumps, &mut self.free_pumps, pump);
        self.pumps[i as usize].from = self.add_port(from, PortKind::PumpIn, i);
        self.pumps[i as usize].to = self.add_port(to, PortKind::PumpOut, i);
        self.pumps_on.reserve(i);
        self.pumps_on.set(i);
        PumpId(i)
    }

    pub fn remove_pump(&mut self, pump: PumpId) {
        let Pump { from, to, alive, .. } = self.pumps[pump.idx()];
        assert!(alive, "pump removed twice");
        self.remove_port(from);
        self.remove_port(to);
        self.pumps_on.clear(pump.0);
        self.pumps[pump.idx()].alive = false;
        self.free_pumps.push(pump.0);
    }

    /// Changes rate, filter and sizes, and wakes the pump.
    pub fn set_pump(&mut self, pump: PumpId, spec: PumpSpec) {
        let p = &mut self.pumps[pump.idx()];
        debug_assert!(p.alive);
        (p.rate, p.filter, p.sizes) = (spec.rate.min(MAX_AMOUNT), spec.filter.0, spec.sizes);
        let from = p.from;
        if self.port_seg(from).is_some() && self.port_seg(self.pumps[pump.idx()].to).is_some() {
            self.wake(from);
        }
    }

    /// Tokens of pumps that began to move fluid (true) or went to sleep (false)
    /// in the last tick, in id order. A pump slowed to a stop by its clock is
    /// not asleep, and may be listed as begun again. Not saved.
    pub fn pump_changes(&self) -> &[(u32, bool)] {
        &self.pump_changes
    }

    /// Amount moved in the last tick.
    pub fn pump_moved(&self, pump: PumpId) -> u64 {
        self.pumps[pump.idx()].moved
    }

    // --- flows -----------------------------------------------------------

    fn add_flow(&mut self, node: NodeId, fluid: u16, temp: i32, rate: u64, token: u32) -> FlowId {
        let flow = Flow { rate: 0, moved: 0, port: NIL, token, temp, fluid, alive: true };
        let i = alloc(&mut self.flows, &mut self.free_flows, flow);
        self.flows[i as usize].port = self.add_port(node, PortKind::Flow, i);
        self.sources_on.reserve(i);
        self.sinks_on.reserve(i);
        self.set_flow_rate(FlowId(i), rate);
        FlowId(i)
    }

    /// Puts in up to `rate` every tick, for example an offshore pump.
    pub fn add_source(&mut self, node: NodeId, fluid: FluidId, temp: i32, rate: u64, token: u32) -> FlowId {
        assert!(fluid.is_some(), "a source needs a fluid");
        self.add_flow(node, fluid.0, temp, rate, token)
    }

    /// Takes up to `rate` every tick, for example a generator. Restrict the
    /// fluid with the node's filter.
    pub fn add_sink(&mut self, node: NodeId, rate: u64, token: u32) -> FlowId {
        self.add_flow(node, NO_FLUID, 0, rate, token)
    }

    pub fn remove_flow(&mut self, flow: FlowId) {
        assert!(self.flows[flow.idx()].alive, "flow removed twice");
        self.remove_port(self.flows[flow.idx()].port);
        self.flow_set(flow.0).clear(flow.0);
        self.flows[flow.idx()].alive = false;
        self.free_flows.push(flow.0);
    }

    /// Changes the rate, clamped to [`MAX_AMOUNT`]. A flow with no rate is
    /// not visited. A sleeping flow stays asleep.
    pub fn set_flow_rate(&mut self, flow: FlowId, rate: u64) {
        let f = &mut self.flows[flow.idx()];
        debug_assert!(f.alive);
        f.rate = rate.min(MAX_AMOUNT);
        let port = f.port;
        if rate == 0 {
            f.moved = 0;
            self.unwait(port);
            self.flow_set(flow.0).clear(flow.0);
        } else if self.ports[port as usize].wait == AWAKE && self.port_seg(port).is_some() {
            self.flow_set(flow.0).set(flow.0);
        }
    }

    /// Amount moved in the last tick.
    pub fn flow_moved(&self, flow: FlowId) -> u64 {
        self.flows[flow.idx()].moved
    }

    /// Every flow visited by the last tick: sources, then sinks, each in id
    /// order. Not saved; read it before saving.
    pub fn flow_reports(&self) -> &[FlowReport] {
        &self.reports
    }

    // --- queries ---------------------------------------------------------

    pub fn segment(&self, node: NodeId) -> SegId {
        debug_assert!(self.nodes[node.idx()].alive);
        SegId(self.node_seg[node.idx()])
    }

    /// Nodes directly connected to one, in id order.
    pub fn links(&self, node: NodeId) -> impl Iterator<Item = NodeId> + '_ {
        self.nodes[node.idx()].links.iter().map(|&n| NodeId(n))
    }

    /// Live segments, in id order.
    pub fn segments(&self) -> impl Iterator<Item = SegId> + '_ {
        (0..self.segs.len() as u32).filter(|&s| self.segs[s as usize].alive).map(SegId)
    }

    /// Nodes of a segment, in no useful order.
    pub fn nodes(&self, s: SegId) -> impl Iterator<Item = NodeId> + '_ {
        self.cold[s.idx()].nodes.iter().map(|&n| NodeId(n))
    }

    pub fn info(&self, s: SegId) -> SegInfo {
        let (seg, cold) = (&self.segs[s.idx()], &self.cold[s.idx()]);
        debug_assert!(seg.alive);
        let (tiles, max_extent) = if cold.stale { self.measure(&cold.nodes) } else { (cold.tiles, cold.limit) };
        SegInfo {
            fluid: FluidId(seg.fluid),
            filter: FluidId(seg.filter),
            amount: seg.amount,
            capacity: seg.capacity,
            temp: seg.temp,
            nodes: cold.nodes.len() as u32,
            extent: topology::extent(tiles),
            max_extent,
        }
    }

    /// Whether the segment is too long to work. O(1).
    pub fn over_extent(&self, s: SegId) -> bool {
        self.segs[s.idx()].blocked
    }

    /// How full a node is, `0..=65536`: the same for its whole segment. Not
    /// zero unless the segment is empty.
    pub fn node_fill(&self, node: NodeId) -> u32 {
        let s = &self.segs[self.segment(node).idx()];
        ((s.amount as u128) << 16).div_ceil(s.capacity as u128) as u32
    }

    /// A node's part of its segment's contents, rounded down.
    pub fn node_amount(&self, node: NodeId) -> u64 {
        let s = &self.segs[self.segment(node).idx()];
        part(s.amount, self.nodes[node.idx()].capacity, s.capacity)
    }

    /// Pumps and flows the next tick will visit.
    pub fn active(&self) -> u32 {
        self.pumps_on.len() + self.sources_on.len() + self.sinks_on.len()
    }

    pub fn work(&self) -> Work {
        self.work
    }
}

/// `floor(q * a / b)` for `a <= b`.
fn part(q: u64, a: u64, b: u64) -> u64 {
    (q as u128 * a as u128 / b as u128) as u64
}
