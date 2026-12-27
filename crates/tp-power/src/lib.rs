//! Electric networks. See docs/DESIGN.md section 10.
//!
//! **Cost.** Machines are never visited by [`Power::tick`]. Each network keeps
//! running totals that change only on events, so a tick is
//! O(networks + generator priorities + accumulator specs). A network whose
//! inputs did not change and whose accumulators did not move would compute the
//! same result again, so it *rests*: the tick only reads one word for it, and
//! its statistics are brought up to date when read.
//!
//! **Why totals are integers.** Floating-point totals kept by adding and
//! subtracting deltas depend on the order of those operations and drift. All
//! energy here is therefore an integer number of microjoules: inputs in joules
//! are rounded once, at the API boundary, and every total is exact and
//! independent of event order. Loading a snapshot rebuilds the totals from the
//! members and gets the same bits. The only float in the state is the
//! satisfaction ratio, one division of two integers. A single rate is capped at
//! [`MAX_RATE_UJ`], so a network total overflows `u64` only above about 1 PW.
//!
//! **Membership.** A member is attached to every pole whose supply area covers
//! it. Its networks are the distinct networks of those poles, in attach order,
//! so merges and splits re-home it without the caller's help.
//!
//! **Members in several networks.** With `k` networks every quantity (draw,
//! generator output, solar peak, accumulator capacity, limits and charge) is
//! divided equally: network `i` gets `q / k`, plus one microjoule if
//! `i < q % k`. A consumer's satisfaction is the mean over its networks.
#![forbid(unsafe_code)]

mod snap;
mod tick;
mod topology;

use std::collections::BTreeMap;
use tp_base::{dense_id, f2i, SurfaceId};

pub use tick::TickReport;

dense_id!(/// A pole: a node of the wire graph.
    PoleId, u32);
dense_id!(/// An electric network. Freed ids are reused, last freed first.
    NetId, u32);
dense_id!(/// A consumer, generator, solar panel or accumulator.
    MemberId, u32);

/// Microjoules per joule.
pub const UJ: f64 = 1_000_000.0;
/// Largest rate one member can have, in microjoules per tick (about 1 GW).
pub const MAX_RATE_UJ: u64 = 1 << 44;
/// Largest capacity one accumulator can have, in microjoules.
pub const MAX_CAPACITY_UJ: u64 = 1 << 60;

/// Rounds joules to microjoules, clamped to `0..=max`. NaN becomes zero.
pub fn to_uj(joules: f64, max: u64) -> u64 {
    (f2i(joules * UJ + 0.5).max(0) as u64).min(max)
}

pub fn to_joules(uj: u128) -> f64 {
    uj as f64 / UJ
}

/// Consumer priority. A class is served only after the ones before it.
/// `Tertiary` is served from generation surplus, never from accumulators, and
/// comes before accumulator charging.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Class {
    Primary = 0,
    Secondary = 1,
    Tertiary = 2,
}

/// What a network did in its last tick, in microjoules.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Flow {
    /// Demand and delivery per [`Class`].
    pub demand: [u64; 3],
    pub delivered: [u64; 3],
    /// What the panels could have given, and what was used.
    pub solar_available: u64,
    pub solar: u64,
    pub generated: u64,
    pub discharged: u64,
    pub charged: u64,
}

/// Lifetime totals of a network in microjoules. A merge adds them; on a split
/// they stay with the piece that keeps the id.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Stats {
    pub delivered: [u128; 3],
    pub solar: u128,
    pub generated: u128,
    pub discharged: u128,
    pub charged: u128,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[repr(u8)]
enum Kind {
    Free = 0,
    /// `aux` is the class.
    Consumer = 1,
    Solar = 2,
    /// `aux` is the dispatch priority.
    Generator = 3,
    /// `aux` indexes `acc_specs`.
    Accumulator = 4,
}

const NIL: u32 = u32::MAX;
/// `Member::net` value: the networks are listed in `Power::multi`.
const MULTI: u32 = u32::MAX - 1;

/// Values of `Power::rest` that are not a surface.
const ACTIVE: u32 = u32::MAX;
const RESTING: u32 = u32::MAX - 1;

#[derive(Copy, Clone)]
struct Member {
    /// Draw, solar peak or generator maximum. For an accumulator, its charge
    /// while detached (an attached one keeps its charge in the pool).
    amount: u64,
    net: u32,
    /// Position in the network's list, when `net` is a single network.
    slot: u32,
    /// First attached pole, in `Power::links`.
    head: u32,
    aux: u16,
    kind: Kind,
}

#[derive(Copy, Clone)]
struct Link {
    pole: u32,
    next: u32,
}

#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Debug)]
struct AccSpec {
    capacity: u64,
    input: u64,
    output: u64,
}

impl AccSpec {
    fn share(self, k: usize, i: usize) -> AccSpec {
        AccSpec {
            capacity: share(self.capacity, k, i),
            input: share(self.input, k, i),
            output: share(self.output, k, i),
        }
    }
}

/// All accumulators of one spec in one network, as a single store.
#[derive(Copy, Clone)]
struct AccGroup {
    spec: AccSpec,
    count: u32,
    charge: u128,
}

/// Generators of one priority in one network.
#[derive(Copy, Clone)]
struct GenTier {
    priority: u8,
    count: u32,
    max: u64,
    /// Dispatch result: `used` out of `avail`, shared in proportion.
    used: u64,
    avail: u64,
}

/// Per-network data the tick reads.
struct Net {
    alive: bool,
    surface: u16,
    demand: [u64; 3],
    solar_peak: u64,
    sat: [f64; 3],
    gens: Vec<GenTier>,
    accs: Vec<AccGroup>,
    flow: Flow,
}

impl Net {
    fn new(surface: u16) -> Net {
        Net {
            alive: true,
            surface,
            demand: [0; 3],
            solar_peak: 0,
            sat: [1.0; 3],
            gens: Vec::new(),
            accs: Vec::new(),
            flow: Flow::default(),
        }
    }
}

/// Per-network membership, touched only by events.
#[derive(Default)]
struct NetLists {
    poles: Vec<u32>,
    consumers: Vec<MemberId>,
    suppliers: Vec<MemberId>,
}

impl NetLists {
    fn of(&mut self, kind: Kind) -> &mut Vec<MemberId> {
        if kind == Kind::Consumer {
            &mut self.consumers
        } else {
            &mut self.suppliers
        }
    }
    fn weight(&self) -> usize {
        self.poles.len() + self.consumers.len() + self.suppliers.len()
    }
}

#[derive(Default)]
struct Pole {
    alive: bool,
    surface: u16,
    net: u32,
    /// Position in the network's pole list.
    slot: u32,
    /// Neighbours, sorted.
    wires: Vec<u32>,
    members: Vec<u32>,
}

/// Every electric network of the world.
#[derive(Default)]
pub struct Power {
    poles: Vec<Pole>,
    free_poles: Vec<u32>,
    members: Vec<Member>,
    free_members: Vec<u32>,
    links: Vec<Link>,
    free_links: Vec<u32>,
    /// `(network, slot)` of each member that is in more than one network.
    multi: BTreeMap<u32, Vec<(u32, u32)>>,
    nets: Vec<Net>,
    lists: Vec<NetLists>,
    stats: Vec<Stats>,
    /// Whether each network can be skipped: `ACTIVE`, `RESTING`, or the surface
    /// whose sun must not change for it to rest. Derived; not in snapshots.
    rest: Vec<u32>,
    /// Up to which tick `stats` includes the network's (constant) flow.
    counted: Vec<u64>,
    /// Ticks run by this instance. Only differences to `counted` matter.
    now: u64,
    /// Fixed-point solar multiplier per surface in the last tick.
    suns: Vec<u64>,
    free_nets: Vec<u32>,
    acc_specs: Vec<AccSpec>,
    /// Consumers re-homed since the last tick, reported by the next one.
    pending: Vec<MemberId>,
    // Scratch and report buffers; not state.
    changed: Vec<NetId>,
    rehomed: Vec<MemberId>,
    mark: Vec<u32>,
}

/// Part `i` of `q` divided over `k` networks.
#[inline]
fn share(q: u64, k: usize, i: usize) -> u64 {
    if k == 1 {
        return q;
    }
    let k = k as u64;
    q / k + ((i as u64) < q % k) as u64
}

/// `ceil(max * used / avail)`: one generator's part of its tier's output.
fn gen_output(max: u64, t: &GenTier) -> u64 {
    if t.avail == 0 {
        return 0;
    }
    let a = t.avail as u128;
    (max as u128 * t.used as u128).div_ceil(a) as u64
}

impl Power {
    pub fn new() -> Self {
        Self::default()
    }

    // --- members ---------------------------------------------------------

    fn add_member(&mut self, kind: Kind, aux: u16, amount: u64) -> MemberId {
        let m = Member { amount, net: NIL, slot: 0, head: NIL, aux, kind };
        if let Some(i) = self.free_members.pop() {
            self.members[i as usize] = m;
            MemberId(i)
        } else {
            self.members.push(m);
            MemberId(self.members.len() as u32 - 1)
        }
    }

    /// A consumer with zero draw. Attach it, then call [`Power::set_draw`].
    pub fn add_consumer(&mut self, class: Class) -> MemberId {
        self.add_member(Kind::Consumer, class as u16, 0)
    }

    /// A panel giving `peak` joules per tick at a solar multiplier of 1.
    pub fn add_solar(&mut self, peak: f64) -> MemberId {
        self.add_member(Kind::Solar, 0, to_uj(peak, MAX_RATE_UJ))
    }

    /// A dispatchable generator with zero maximum output. Lower `priority`
    /// runs first; equal priorities share the load in proportion to maximum.
    pub fn add_generator(&mut self, priority: u8) -> MemberId {
        self.add_member(Kind::Generator, priority as u16, 0)
    }

    /// Capacity and charge in joules, limits in joules per tick. Accumulators
    /// of one spec in one network share a pool and so have equal charge.
    pub fn add_accumulator(
        &mut self,
        capacity: f64,
        input: f64,
        output: f64,
        charge: f64,
    ) -> MemberId {
        let spec = AccSpec {
            capacity: to_uj(capacity, MAX_CAPACITY_UJ),
            input: to_uj(input, MAX_RATE_UJ),
            output: to_uj(output, MAX_RATE_UJ),
        };
        let ix = self.acc_specs.iter().position(|s| *s == spec).unwrap_or_else(|| {
            self.acc_specs.push(spec);
            self.acc_specs.len() - 1
        });
        let ix = u16::try_from(ix).expect("too many accumulator specs");
        self.add_member(Kind::Accumulator, ix, to_uj(charge, spec.capacity))
    }

    /// Removes a member. Returns the charge it held (accumulators only), in
    /// microjoules.
    pub fn remove_member(&mut self, m: MemberId) -> u64 {
        self.leave(m.0);
        while self.members[m.idx()].head != NIL {
            let pole = self.links[self.members[m.idx()].head as usize].pole;
            self.unlink(m.0, pole);
        }
        let mem = &mut self.members[m.idx()];
        let charge = if mem.kind == Kind::Accumulator { mem.amount } else { 0 };
        *mem = Member { amount: 0, net: NIL, slot: 0, head: NIL, aux: 0, kind: Kind::Free };
        self.free_members.push(m.0);
        charge
    }

    /// Puts `m` in the supply area of `pole`. False if it already was.
    pub fn attach(&mut self, m: MemberId, pole: PoleId) -> bool {
        debug_assert!(self.poles[pole.idx()].alive);
        let mut tail = NIL;
        let mut l = self.members[m.idx()].head;
        while l != NIL {
            if self.links[l as usize].pole == pole.0 {
                return false;
            }
            tail = l;
            l = self.links[l as usize].next;
        }
        self.push_link(m.0, tail, pole.0);
        self.poles[pole.idx()].members.push(m.0);
        self.refresh(m.0);
        true
    }

    /// Takes `m` out of the supply area of `pole`. Not needed before
    /// [`Power::remove_pole`] or [`Power::remove_member`].
    pub fn detach(&mut self, m: MemberId, pole: PoleId) -> bool {
        let found = self.unlink(m.0, pole.0);
        if found {
            self.refresh(m.0);
        }
        found
    }

    /// Appends a link after `tail` (the member's last link, or `NIL`).
    fn push_link(&mut self, m: u32, tail: u32, pole: u32) -> u32 {
        let link = Link { pole, next: NIL };
        let l = if let Some(l) = self.free_links.pop() {
            self.links[l as usize] = link;
            l
        } else {
            self.links.push(link);
            self.links.len() as u32 - 1
        };
        if tail == NIL {
            self.members[m as usize].head = l;
        } else {
            self.links[tail as usize].next = l;
        }
        l
    }

    /// Drops the member-pole link from both sides, leaving networks alone.
    fn unlink(&mut self, m: u32, pole: u32) -> bool {
        let mut prev = NIL;
        let mut l = self.members[m as usize].head;
        while l != NIL && self.links[l as usize].pole != pole {
            prev = l;
            l = self.links[l as usize].next;
        }
        if l == NIL {
            return false;
        }
        let next = self.links[l as usize].next;
        if prev == NIL {
            self.members[m as usize].head = next;
        } else {
            self.links[prev as usize].next = next;
        }
        self.free_links.push(l);
        let list = &mut self.poles[pole as usize].members;
        let at = list.iter().position(|&x| x == m).expect("link without pole entry");
        list.swap_remove(at);
        true
    }

    /// Sets a consumer's draw in joules per tick, idle drain included. O(1).
    #[inline]
    pub fn set_draw(&mut self, m: MemberId, joules_per_tick: f64) {
        debug_assert!(self.members[m.idx()].kind == Kind::Consumer);
        self.set_amount(m, to_uj(joules_per_tick, MAX_RATE_UJ));
    }

    /// Sets what a generator could produce this tick, in joules. Call it only
    /// when the value changes.
    #[inline]
    pub fn set_generator_max(&mut self, m: MemberId, joules_per_tick: f64) {
        debug_assert!(self.members[m.idx()].kind == Kind::Generator);
        self.set_amount(m, to_uj(joules_per_tick, MAX_RATE_UJ));
    }

    #[inline]
    fn set_amount(&mut self, m: MemberId, new: u64) {
        let mem = &mut self.members[m.idx()];
        let old = mem.amount;
        if old == new {
            return;
        }
        mem.amount = new;
        let mem = *mem;
        match mem.net {
            NIL => {}
            MULTI => {
                let ents = &self.multi[&m.0];
                for (i, &(n, _)) in ents.iter().enumerate() {
                    let k = ents.len();
                    let net = &mut self.nets[n as usize];
                    self.rest[n as usize] = ACTIVE;
                    change_amount(net, &mem, share(old, k, i), share(new, k, i));
                }
            }
            n => {
                self.rest[n as usize] = ACTIVE;
                change_amount(&mut self.nets[n as usize], &mem, old, new);
            }
        }
    }

    // --- moving members between networks ----------------------------------

    /// Distinct networks of the member's poles, in attach order.
    fn resolve_nets(&self, m: u32) -> Vec<u32> {
        let mut out = Vec::new();
        let mut l = self.members[m as usize].head;
        while l != NIL {
            let link = self.links[l as usize];
            let n = self.poles[link.pole as usize].net;
            if !out.contains(&n) {
                out.push(n);
            }
            l = link.next;
        }
        out
    }

    /// Re-homes a member after its poles, or their networks, changed.
    fn refresh(&mut self, m: u32) {
        let want = self.resolve_nets(m);
        let mem = self.members[m as usize];
        let same = match mem.net {
            NIL => want.is_empty(),
            MULTI => self.multi[&m].iter().map(|e| e.0).eq(want.iter().copied()),
            n => want == [n],
        };
        if same {
            return;
        }
        let before = self.member_satisfaction(MemberId(m));
        self.leave(m);
        self.join(m, &want);
        if mem.kind == Kind::Consumer
            && self.member_satisfaction(MemberId(m)).to_bits() != before.to_bits()
        {
            self.pending.push(MemberId(m));
        }
    }

    /// Takes the member out of all its networks; an accumulator takes the
    /// average charge of its pool along.
    fn leave(&mut self, m: u32) {
        let mem = self.members[m as usize];
        let single = [(mem.net, mem.slot)];
        let many;
        let ents: &[(u32, u32)] = match mem.net {
            NIL => return,
            MULTI => {
                many = self.multi.remove(&m).expect("multi entry");
                &many
            }
            _ => &single,
        };
        let k = ents.len();
        let mut charge = 0;
        for (i, &(n, slot)) in ents.iter().enumerate() {
            let net = &mut self.nets[n as usize];
            self.rest[n as usize] = ACTIVE;
            match mem.kind {
                Kind::Accumulator => {
                    let spec = self.acc_specs[mem.aux as usize].share(k, i);
                    let at = net.accs.binary_search_by(|g| g.spec.cmp(&spec)).expect("pool");
                    let g = &mut net.accs[at];
                    let part = g.charge / g.count as u128;
                    g.charge -= part;
                    g.count -= 1;
                    charge += part as u64;
                    if g.count == 0 {
                        net.accs.remove(at);
                    }
                }
                Kind::Generator => {
                    change_amount(net, &mem, share(mem.amount, k, i), 0);
                    let at = tier_at(net, mem.aux as u8).expect("tier");
                    net.gens[at].count -= 1;
                    if net.gens[at].count == 0 {
                        net.gens.remove(at);
                    }
                }
                _ => change_amount(net, &mem, share(mem.amount, k, i), 0),
            }
            let list = self.lists[n as usize].of(mem.kind);
            list.swap_remove(slot as usize);
            if let Some(&moved) = list.get(slot as usize) {
                self.set_slot(moved.0, n, slot);
            }
        }
        let mem = &mut self.members[m as usize];
        mem.net = NIL;
        if mem.kind == Kind::Accumulator {
            mem.amount = charge;
        }
    }

    fn set_slot(&mut self, m: u32, n: u32, slot: u32) {
        let mem = &mut self.members[m as usize];
        if mem.net == n {
            mem.slot = slot;
        } else {
            let ents = self.multi.get_mut(&m).expect("multi entry");
            ents.iter_mut().find(|e| e.0 == n).expect("listed network").1 = slot;
        }
    }

    /// Puts a detached member into `nets`.
    fn join(&mut self, m: u32, nets: &[u32]) {
        let k = nets.len();
        if k == 0 {
            return;
        }
        let mem = self.members[m as usize];
        let mut ents = Vec::new();
        for (i, &n) in nets.iter().enumerate() {
            let part = share(mem.amount, k, i);
            self.add_to_totals(n, &mem, k, i, part as u128);
            let list = self.lists[n as usize].of(mem.kind);
            list.push(MemberId(m));
            ents.push((n, list.len() as u32 - 1));
        }
        let stored = &mut self.members[m as usize];
        if mem.kind == Kind::Accumulator {
            stored.amount = 0;
        }
        if k == 1 {
            (stored.net, stored.slot) = ents[0];
        } else {
            stored.net = MULTI;
            self.multi.insert(m, ents);
        }
    }

    /// Adds part `i` of `k` of a member to network `n`'s totals. `part` is its
    /// share of `amount` (the charge, for an accumulator).
    fn add_to_totals(&mut self, n: u32, mem: &Member, k: usize, i: usize, part: u128) {
        let net = &mut self.nets[n as usize];
        self.rest[n as usize] = ACTIVE;
        match mem.kind {
            Kind::Accumulator => {
                let spec = self.acc_specs[mem.aux as usize].share(k, i);
                match net.accs.binary_search_by(|g| g.spec.cmp(&spec)) {
                    Ok(at) => {
                        net.accs[at].count += 1;
                        net.accs[at].charge += part;
                    }
                    Err(at) => net.accs.insert(at, AccGroup { spec, count: 1, charge: part }),
                }
            }
            Kind::Generator => {
                let priority = mem.aux as u8;
                match tier_at(net, priority) {
                    Ok(at) => net.gens[at].count += 1,
                    Err(at) => net
                        .gens
                        .insert(at, GenTier { priority, count: 1, max: 0, used: 0, avail: 0 }),
                }
                change_amount(net, mem, 0, part as u64);
            }
            _ => change_amount(net, mem, 0, part as u64),
        }
    }

    // --- queries ----------------------------------------------------------

    pub fn network_of(&self, pole: PoleId) -> NetId {
        NetId(self.poles[pole.idx()].net)
    }

    /// Live networks in id order.
    pub fn networks(&self) -> impl Iterator<Item = NetId> + '_ {
        (0..self.nets.len()).filter(|&i| self.nets[i].alive).map(|i| NetId(i as u32))
    }

    /// Networks a member draws from or feeds.
    pub fn networks_of(&self, m: MemberId) -> Vec<NetId> {
        self.resolve_nets(m.0).into_iter().map(NetId).collect()
    }

    /// Satisfaction of normal ([`Class::Primary`]) consumers.
    #[inline]
    pub fn satisfaction(&self, net: NetId) -> f64 {
        self.nets[net.idx()].sat[0]
    }

    #[inline]
    pub fn class_satisfaction(&self, net: NetId, class: Class) -> f64 {
        self.nets[net.idx()].sat[class as usize]
    }

    /// What a consumer should run at: its class's satisfaction, averaged over
    /// its networks, or 0 when attached to none.
    pub fn member_satisfaction(&self, m: MemberId) -> f64 {
        let mem = &self.members[m.idx()];
        if mem.kind != Kind::Consumer {
            return 0.0;
        }
        let c = mem.aux as usize;
        match mem.net {
            NIL => 0.0,
            MULTI => {
                let ents = &self.multi[&m.0];
                let mut sum = 0.0;
                for e in ents {
                    sum += self.nets[e.0 as usize].sat[c];
                }
                sum / ents.len() as f64
            }
            n => self.nets[n as usize].sat[c],
        }
    }

    /// Current demand per class, in microjoules per tick.
    pub fn demand(&self, net: NetId) -> [u64; 3] {
        self.nets[net.idx()].demand
    }

    pub fn flow(&self, net: NetId) -> &Flow {
        &self.nets[net.idx()].flow
    }

    pub fn stats(&self, net: NetId) -> Stats {
        let mut s = self.stats[net.idx()];
        s.add(&self.nets[net.idx()].flow, self.now - self.counted[net.idx()]);
        s
    }

    /// Accumulator `(charge, capacity)` of a network, in microjoules.
    pub fn stored(&self, net: NetId) -> (u128, u128) {
        self.nets[net.idx()].accs.iter().fold((0, 0), |(q, c), g| {
            (q + g.charge, c + g.count as u128 * g.spec.capacity as u128)
        })
    }

    /// Consumers of a network: the list to rebase when its satisfaction
    /// changes. The order is part of the state.
    pub fn consumers(&self, net: NetId) -> &[MemberId] {
        &self.lists[net.idx()].consumers
    }

    /// Generators, panels and accumulators of a network.
    pub fn suppliers(&self, net: NetId) -> &[MemberId] {
        &self.lists[net.idx()].suppliers
    }

    /// What a generator produced in the last tick, in microjoules. Read it
    /// right after the tick: it is derived from the generator's current
    /// maximum and network, so any later change to either invalidates it.
    ///
    /// Rounded up, so a tier's generators together burn at most one microjoule
    /// each more than the network received.
    pub fn produced(&self, m: MemberId) -> u64 {
        let mem = &self.members[m.idx()];
        debug_assert!(mem.kind == Kind::Generator);
        let one = |n: u32, max: u64| {
            let net = &self.nets[n as usize];
            tier_at(net, mem.aux as u8).map_or(0, |at| gen_output(max, &net.gens[at]))
        };
        match mem.net {
            NIL => 0,
            MULTI => {
                let ents = &self.multi[&m.0];
                let k = ents.len();
                ents.iter().enumerate().map(|(i, e)| one(e.0, share(mem.amount, k, i))).sum()
            }
            n => one(n, mem.amount),
        }
    }

    /// Charge of one accumulator (its pool's average), in microjoules.
    pub fn charge(&self, m: MemberId) -> u64 {
        let mem = &self.members[m.idx()];
        debug_assert!(mem.kind == Kind::Accumulator);
        let spec = self.acc_specs[mem.aux as usize];
        let one = |n: u32, spec: AccSpec| {
            let net = &self.nets[n as usize];
            let at = net.accs.binary_search_by(|g| g.spec.cmp(&spec)).expect("pool");
            (net.accs[at].charge / net.accs[at].count as u128) as u64
        };
        match mem.net {
            NIL => mem.amount,
            MULTI => {
                let ents = &self.multi[&m.0];
                let k = ents.len();
                ents.iter().enumerate().map(|(i, e)| one(e.0, spec.share(k, i))).sum()
            }
            n => one(n, spec),
        }
    }

    /// Poles wired to `pole`, in id order.
    pub fn wires(&self, pole: PoleId) -> impl Iterator<Item = PoleId> + '_ {
        self.poles[pole.idx()].wires.iter().map(|&p| PoleId(p))
    }

    pub fn surface_of(&self, net: NetId) -> SurfaceId {
        SurfaceId(self.nets[net.idx()].surface)
    }
}

fn tier_at(net: &Net, priority: u8) -> Result<usize, usize> {
    net.gens.binary_search_by_key(&priority, |t| t.priority)
}

/// Replaces `old` by `new` in the total that `mem` counts towards.
#[inline]
fn change_amount(net: &mut Net, mem: &Member, old: u64, new: u64) {
    let total = match mem.kind {
        Kind::Consumer => &mut net.demand[mem.aux as usize],
        Kind::Solar => &mut net.solar_peak,
        Kind::Generator => {
            let at = tier_at(net, mem.aux as u8).expect("tier");
            &mut net.gens[at].max
        }
        _ => unreachable!("no running total for this kind"),
    };
    *total = *total - old + new;
}
