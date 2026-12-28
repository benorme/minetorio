//! Random worlds checked against a model with no segments, no sleeping and no
//! caches: it flood-fills connectivity whenever it needs it and visits every
//! machine, pump and flow every tick.

use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};
use tp_base::{FluidId, Hasher64, Reader, Rng, Snapshot, StateHash, Writer};
use tp_fluid::*;

const NONE: u16 = u16::MAX;

#[derive(Clone)]
struct MNode {
    cap: u64,
    filter: u16,
    tiles: [i32; 4],
    limit: u32,
    links: BTreeSet<u32>,
}

/// Contents of one component, kept under its lowest node.
#[derive(Clone, Copy, PartialEq, Debug)]
struct Pool {
    fluid: u16,
    amount: u64,
    heat: i128,
}

impl Pool {
    fn temp(&self) -> i32 {
        self.heat.div_euclid(self.amount as i128) as i32
    }
}

#[derive(Clone)]
struct Machine {
    node: Option<u32>,
    fluid: u16,
    batch: u64,
    temp: i32,
    /// Takes `batch` when it can; otherwise puts it.
    takes: bool,
    done: u64,
}

#[derive(Clone)]
struct MPump {
    from: Option<u32>,
    to: Option<u32>,
    spec: PumpSpec,
    frac: u64,
    moved: u64,
}

#[derive(Clone)]
struct MFlow {
    node: Option<u32>,
    fluid: u16,
    temp: i32,
    rate: u64,
    moved: u64,
}

/// What a flood fill finds out about a component.
#[derive(Clone, Copy)]
struct Facts {
    key: u32,
    size: usize,
    cap: u64,
    filter: u16,
    blocked: bool,
}

#[derive(Clone, Default)]
struct Model {
    /// Flood fills done since the last edit or tick.
    facts: RefCell<BTreeMap<u32, Facts>>,
    nodes: BTreeMap<u32, MNode>,
    pools: BTreeMap<u32, Pool>,
    machines: BTreeMap<u32, Machine>,
    pumps: BTreeMap<u32, MPump>,
    flows: BTreeMap<u32, MFlow>,
}

impl Model {
    /// The only way to edit the graph: forgets every flood fill.
    fn edit(&mut self) -> &mut BTreeMap<u32, MNode> {
        self.facts.get_mut().clear();
        &mut self.nodes
    }
    fn facts(&self, n: u32) -> Facts {
        if let Some(f) = self.facts.borrow().get(&n) {
            return *f;
        }
        let mut seen = BTreeSet::from([n]);
        let mut todo = vec![n];
        while let Some(x) = todo.pop() {
            for &l in &self.nodes[&x].links {
                if seen.insert(l) {
                    todo.push(l);
                }
            }
        }
        let c: Vec<&MNode> = seen.iter().map(|x| &self.nodes[x]).collect();
        let t = |i: usize| c.iter().map(move |x| x.tiles[i]);
        let w = t(2).max().unwrap() - t(0).min().unwrap();
        let h = t(3).max().unwrap() - t(1).min().unwrap();
        let f = Facts {
            key: *seen.first().unwrap(),
            size: seen.len(),
            cap: c.iter().map(|x| x.cap).sum(),
            filter: c.iter().map(|x| x.filter).find(|&f| f != NONE).unwrap_or(NONE),
            blocked: w.max(h) as u32 > c.iter().map(|x| x.limit).min().unwrap(),
        };
        self.facts.borrow_mut().extend(seen.iter().map(|&x| (x, f)));
        f
    }
    fn key(&self, n: u32) -> u32 {
        self.facts(n).key
    }
    fn cap(&self, n: u32) -> u64 {
        self.facts(n).cap
    }
    fn filter(&self, n: u32) -> u16 {
        self.facts(n).filter
    }
    fn blocked(&self, n: u32) -> bool {
        self.facts(n).blocked
    }
    fn pool(&self, n: u32) -> Option<Pool> {
        self.pools.get(&self.key(n)).copied()
    }
    fn amount(&self, n: u32) -> u64 {
        self.pool(n).map_or(0, |p| p.amount)
    }
    fn accepts(&self, n: u32, fluid: u16) -> bool {
        let f = self.filter(n);
        self.pool(n).is_none_or(|p| p.fluid == fluid) && (f == NONE || f == fluid)
    }
    fn put(&mut self, n: u32, fluid: u16, amount: u64, temp: i32) {
        if amount > 0 {
            let p = self.pools.entry(self.key(n)).or_insert(Pool { fluid, amount: 0, heat: 0 });
            assert_eq!(p.fluid, fluid);
            p.amount += amount;
            p.heat += amount as i128 * temp as i128;
        }
    }
    fn take(&mut self, n: u32, amount: u64) -> i32 {
        let k = self.key(n);
        let Some(p) = self.pools.get_mut(&k) else { return 0 };
        let t = p.temp();
        let rem = p.heat - p.amount as i128 * t as i128;
        p.amount -= amount;
        if p.amount == 0 {
            self.pools.remove(&k);
        } else {
            p.heat = p.amount as i128 * t as i128 + rem.min(p.amount as i128 - 1);
        }
        t
    }
    fn total(&self) -> u64 {
        self.pools.values().map(|p| p.amount).sum()
    }

    fn can_connect(&self, a: u32, b: u32) -> bool {
        if a == b || self.nodes[&a].links.contains(&b) {
            return false;
        }
        let mut fluids: BTreeSet<u16> = [self.filter(a), self.filter(b)].into();
        fluids.extend(self.pool(a).map(|p| p.fluid));
        fluids.extend(self.pool(b).map(|p| p.fluid));
        fluids.remove(&NONE);
        fluids.len() <= 1
    }
    fn connect(&mut self, a: u32, b: u32) {
        let (ka, kb) = (self.key(a), self.key(b));
        self.edit().get_mut(&a).unwrap().links.insert(b);
        self.edit().get_mut(&b).unwrap().links.insert(a);
        if ka != kb {
            if let Some(p) = self.pools.remove(&ka.max(kb)) {
                let q = self.pools.entry(ka.min(kb)).or_insert(Pool { fluid: p.fluid, amount: 0, heat: 0 });
                q.amount += p.amount;
                q.heat += p.heat;
            }
        }
    }
    /// Shares out what `old` held after a cut next to `starts`.
    fn divide(&mut self, old: Option<Pool>, cap: u64, starts: &BTreeSet<u32>, gone: u64) {
        let Some(old) = old else { return };
        let mut pieces = Vec::new();
        for &s in starts {
            if !pieces.contains(&self.key(s)) {
                pieces.push(self.key(s));
            }
        }
        let part = |q: u64, a: u64, b: u64| (q as u128 * a as u128 / b as u128) as u64;
        let shares: Vec<u64> = pieces.iter().map(|&k| part(old.amount, self.cap(k), cap)).collect();
        let mut left = old.amount - gone - shares.iter().sum::<u64>();
        let t = old.temp();
        let rem = (old.heat - old.amount as i128 * t as i128) as u64;
        for (k, share) in pieces.into_iter().zip(shares) {
            let amount = share + left.min(1);
            left -= left.min(1);
            if amount > 0 {
                let r = part(rem, amount, old.amount).min(amount - 1);
                let heat = amount as i128 * t as i128 + r as i128;
                self.pools.insert(k, Pool { fluid: old.fluid, amount, heat });
            }
        }
        assert_eq!(left, 0);
    }
    fn disconnect(&mut self, a: u32, b: u32) {
        let (old, cap) = (self.pool(a), self.cap(a));
        self.pools.remove(&self.key(a));
        self.edit().get_mut(&a).unwrap().links.remove(&b);
        self.edit().get_mut(&b).unwrap().links.remove(&a);
        self.divide(old, cap, &[a, b].into(), 0);
    }
    fn remove(&mut self, n: u32) -> u64 {
        let (old, cap) = (self.pool(n), self.cap(n));
        self.pools.remove(&self.key(n));
        let node = self.edit().remove(&n).unwrap();
        for l in &node.links {
            self.edit().get_mut(l).unwrap().links.remove(&n);
        }
        let gone = old.map_or(0, |p| (p.amount as u128 * node.cap as u128 / cap as u128) as u64);
        self.divide(old, cap, &node.links, gone);
        let drop = |x: &mut Option<u32>| {
            if *x == Some(n) {
                *x = None
            }
        };
        self.machines.values_mut().for_each(|m| drop(&mut m.node));
        self.flows.values_mut().for_each(|m| drop(&mut m.node));
        for p in self.pumps.values_mut() {
            drop(&mut p.from);
            drop(&mut p.to);
        }
        gone
    }

    fn run_machine(&mut self, id: u32) -> bool {
        let m = self.machines[&id].clone();
        let Some(n) = m.node else { return false };
        if self.blocked(n) {
            return false;
        }
        if m.takes {
            if self.pool(n).is_none_or(|p| p.fluid != m.fluid || p.amount < m.batch) {
                return false;
            }
            self.take(n, m.batch);
        } else {
            if !self.accepts(n, m.fluid) || self.cap(n) - self.amount(n) < m.batch {
                return false;
            }
            self.put(n, m.fluid, m.batch, m.temp);
        }
        self.machines.get_mut(&id).unwrap().done += 1;
        true
    }

    fn tick(&mut self, power: impl Fn(u32) -> u64) -> (u64, u64) {
        self.facts.get_mut().clear();
        let (mut made, mut used) = (0, 0);
        let ids = |m: &BTreeMap<u32, MFlow>, source: bool| -> Vec<u32> {
            m.iter().filter(|f| (f.1.fluid != NONE) == source).map(|f| *f.0).collect()
        };
        for id in ids(&self.flows, true) {
            let f = self.flows[&id].clone();
            let mut n = 0;
            if let Some(at) = f.node.filter(|&at| !self.blocked(at) && self.accepts(at, f.fluid)) {
                n = f.rate.min(self.cap(at) - self.amount(at));
                self.put(at, f.fluid, n, f.temp);
            }
            self.flows.get_mut(&id).unwrap().moved = n;
            made += n;
        }
        for id in self.pumps.keys().copied().collect::<Vec<_>>() {
            let p = self.pumps[&id].clone();
            let mut n = 0;
            let mut frac = p.frac;
            if let (Some(a), Some(b)) = (p.from, p.to) {
                let fluid = self.pool(a).map_or(NONE, |p| p.fluid);
                let ok = self.key(a) != self.key(b)
                    && !self.blocked(a)
                    && !self.blocked(b)
                    && fluid != NONE
                    && (p.spec.filter.is_none() || p.spec.filter.0 == fluid)
                    && self.accepts(b, fluid)
                    && self.amount(b) < self.cap(b);
                if ok {
                    let mut rate = p.spec.rate as u128;
                    let ends = [(self.amount(a), self.cap(a)), (self.cap(b) - self.amount(b), self.cap(b))];
                    for ((level, cap), size) in ends.into_iter().zip(p.spec.sizes) {
                        if size > 0 {
                            let most = size as u128 * level as u128 * 4 / (5 * cap as u128);
                            rate = rate.min(most.max(65_536 / 10));
                        }
                    }
                    let owed = rate * power(id) as u128 + frac as u128;
                    frac = (owed % CLOCK_ONE as u128) as u64;
                    n = ((owed / CLOCK_ONE as u128) as u64).min(self.amount(a)).min(self.cap(b) - self.amount(b));
                    if n > 0 {
                        let t = self.take(a, n);
                        self.put(b, fluid, n, t);
                    }
                }
            }
            let p = self.pumps.get_mut(&id).unwrap();
            (p.frac, p.moved) = (frac, n);
        }
        for id in ids(&self.flows, false) {
            let f = self.flows[&id].clone();
            let mut n = 0;
            if let Some(at) = f.node.filter(|&at| !self.blocked(at)) {
                n = f.rate.min(self.amount(at));
                if n > 0 {
                    self.take(at, n);
                }
            }
            self.flows.get_mut(&id).unwrap().moved = n;
            used += n;
        }
        (made, used)
    }
}

/// The library, driven as the world crate will: machines run only when awake.
struct World {
    f: Fluids,
    taps: BTreeMap<u32, TapId>,
    awake: BTreeSet<u32>,
}

impl World {
    /// True if the machine did its batch.
    fn run_machine(&mut self, id: u32, m: &Machine) -> bool {
        let tap = self.taps[&id];
        let fluid = FluidId(m.fluid);
        let asleep = if m.takes {
            self.f.wait_take(tap, fluid, m.batch)
        } else {
            self.f.wait_put(tap, fluid, m.batch)
        };
        if asleep || self.f.tap_segment(tap).is_none() {
            self.awake.remove(&id);
            return false;
        }
        if m.takes {
            let got = self.f.take(tap, m.batch);
            assert_eq!((got.fluid, got.amount), (fluid, m.batch));
        } else {
            assert_eq!(self.f.put(tap, fluid, m.batch, m.temp), m.batch);
        }
        true
    }

    fn reload(&mut self) {
        let mut w = Writer::default();
        self.f.save(&mut w);
        let mut r = Reader::new(&w.buf);
        let back = Fluids::load(&mut r).expect("loads");
        assert!(r.is_done());
        assert_eq!(hash(&back), hash(&self.f));
        assert_eq!(back.active(), self.f.active());
        self.f = back;
    }
}

fn hash(f: &Fluids) -> u64 {
    let mut h = Hasher64::default();
    f.state_hash(&mut h);
    h.finish()
}

fn pick<T>(rng: &mut Rng, m: &BTreeMap<u32, T>) -> Option<u32> {
    (!m.is_empty()).then(|| *m.keys().nth(rng.below(m.len() as u32) as usize).unwrap())
}

fn compare(w: &World, m: &Model) {
    for (&n, node) in &m.nodes {
        let id = NodeId(n);
        let i = w.f.info(w.f.segment(id));
        let p = m.pool(n);
        let got = (i.fluid.0, i.amount, i.temp);
        assert_eq!(got, p.map_or((NONE, 0, 0), |p| (p.fluid, p.amount, p.temp())), "node {n}");
        let (cap, over) = (m.cap(n), m.blocked(n));
        assert_eq!((i.capacity, i.filter.0, i.over_extent()), (cap, m.filter(n), over));
        assert_eq!(w.f.over_extent(w.f.segment(id)), over);
        assert_eq!(i.nodes as usize, m.facts(n).size);
        assert_eq!(w.f.node_amount(id), (i.amount as u128 * node.cap as u128 / cap as u128) as u64);
    }
    for (&p, x) in &m.pumps {
        assert_eq!(w.f.pump_moved(PumpId(p)), x.moved, "pump {p}");
    }
    for (&f, x) in &m.flows {
        assert_eq!(w.f.flow_moved(FlowId(f)), x.moved, "flow {f}");
    }
    let total: u64 = w.f.segments().map(|s| w.f.info(s).amount).sum();
    assert_eq!(total, m.total());
}

/// Runs a random world, returning a hash per tick.
fn run(seed: u64, ticks: u32, reload_every: u32, check: bool) -> Vec<u64> {
    let mut rng = Rng::new(seed);
    let mut m = Model::default();
    let mut w = World { f: Fluids::new(), taps: BTreeMap::new(), awake: BTreeSet::new() };
    let mut hashes = Vec::new();
    let mut next_machine = 0;
    let mut balance = 0u64;
    // Small amounts make rounding and exact fills common.
    let scale = [7, 1000, 90 * UNIT][rng.below(3) as usize];
    let amount = |rng: &mut Rng| 1 + rng.next_u32() as u64 * scale / u32::MAX as u64;
    // Mostly one fluid, or nothing would ever connect.
    let fluid = |rng: &mut Rng| if rng.below(8) == 0 { 1 + rng.below(2) as u16 } else { 0 };
    let temp = |rng: &mut Rng| rng.below(60_000) as i32 - 9_000;

    for tick in 0..ticks {
        for _ in 0..rng.below(4) {
            let node = pick(&mut rng, &m.nodes);
            let other = pick(&mut rng, &m.nodes);
            match rng.below(26) {
                0..=6 if m.nodes.len() < 40 => {
                    let filter = if rng.below(6) == 0 { fluid(&mut rng) } else { NONE };
                    let (x, y) = (rng.below(30) as i32 - 15, rng.below(30) as i32 - 15);
                    let tiles = [x, y, x + 1 + rng.below(3) as i32, y + 1];
                    let limit = 24 + rng.below(40);
                    let cap = amount(&mut rng) * 3;
                    let spec = NodeSpec { capacity: cap, filter: FluidId(filter), tiles, max_extent: limit };
                    let id = w.f.add_node(spec).0;
                    let links = BTreeSet::new();
                    assert!(m.edit().insert(id, MNode { cap, filter, tiles, limit, links }).is_none());
                }
                7..=14 => {
                    if let (Some(a), Some(b)) = (node, other) {
                        let ok = m.can_connect(a, b);
                        assert_eq!(w.f.connect(NodeId(a), NodeId(b)).is_ok(), ok);
                        if ok {
                            m.connect(a, b);
                        }
                    }
                }
                15 | 16 => {
                    if let Some(a) = node {
                        let link = m.nodes[&a].links.first().copied();
                        if let Some(b) = link {
                            assert!(w.f.disconnect(NodeId(a), NodeId(b)));
                            m.disconnect(a, b);
                        }
                    }
                }
                17 if rng.below(2) == 0 => {
                    if let Some(a) = node {
                        let gone = m.remove(a);
                        assert_eq!(w.f.remove_node(NodeId(a)).amount, gone);
                        balance -= gone;
                    }
                }
                18 => {
                    if let Some(a) = node {
                        let filter = if rng.below(2) == 0 { fluid(&mut rng) } else { NONE };
                        let mut after = m.clone();
                        after.edit().get_mut(&a).unwrap().filter = NONE;
                        let ok = filter == NONE || after.accepts(a, filter);
                        assert_eq!(w.f.set_filter(NodeId(a), FluidId(filter)).is_ok(), ok);
                        if ok {
                            m.edit().get_mut(&a).unwrap().filter = filter;
                        }
                    }
                }
                19 | 20 => {
                    if let Some(a) = node {
                        let takes = rng.below(2) == 0;
                        let (fluid, batch, temp) = (fluid(&mut rng), amount(&mut rng), temp(&mut rng));
                        let id = next_machine;
                        next_machine += 1;
                        w.taps.insert(id, w.f.add_tap(NodeId(a), id));
                        w.awake.insert(id);
                        m.machines.insert(id, Machine { node, fluid, batch, temp, takes, done: 0 });
                    }
                }
                21 | 22 => {
                    if let (Some(a), Some(b)) = (node, other) {
                        let filter = FluidId(if rng.below(4) == 0 { fluid(&mut rng) } else { NONE });
                        let spec = PumpSpec { rate: amount(&mut rng), filter, sizes: [0; 2].map(|_| if rng.below(2) == 0 { amount(&mut rng) } else { 0 }) };
                        let id = w.f.add_pump(NodeId(a), NodeId(b), spec, 0);
                        // The token is the id, known only now.
                        w.f.remove_pump(id);
                        assert_eq!(w.f.add_pump(NodeId(a), NodeId(b), spec, id.0), id);
                        m.pumps.insert(id.0, MPump { from: node, to: other, spec, frac: 0, moved: 0 });
                    }
                }
                23 => {
                    if let Some(a) = node {
                        let (rate, temp) = (amount(&mut rng), temp(&mut rng));
                        let fluid = if rng.below(2) == 0 { fluid(&mut rng) } else { NONE };
                        let id = if fluid == NONE {
                            w.f.add_sink(NodeId(a), rate, 0)
                        } else {
                            w.f.add_source(NodeId(a), FluidId(fluid), temp, rate, 0)
                        };
                        m.flows.insert(id.0, MFlow { node, fluid, temp, rate, moved: 0 });
                    }
                }
                24 => match rng.below(3) {
                    0 => {
                        if let Some(id) = pick(&mut rng, &m.pumps) {
                            w.f.remove_pump(PumpId(id));
                            m.pumps.remove(&id);
                        }
                    }
                    1 => {
                        if let Some(id) = pick(&mut rng, &m.flows) {
                            w.f.remove_flow(FlowId(id));
                            m.flows.remove(&id);
                        }
                    }
                    _ => {
                        if let Some(id) = pick(&mut rng, &m.machines) {
                            w.f.remove_tap(w.taps.remove(&id).unwrap());
                            w.awake.remove(&id);
                            m.machines.remove(&id);
                        }
                    }
                },
                _ => {
                    if let Some(id) = pick(&mut rng, &m.flows) {
                        let rate = if rng.below(3) == 0 { 0 } else { amount(&mut rng) };
                        w.f.set_flow_rate(FlowId(id), rate);
                        m.flows.get_mut(&id).unwrap().rate = rate;
                        if rate == 0 {
                            m.flows.get_mut(&id).unwrap().moved = 0;
                        }
                    }
                    if let Some(id) = pick(&mut rng, &m.pumps) {
                        let spec = PumpSpec { rate: amount(&mut rng), ..m.pumps[&id].spec };
                        w.f.set_pump(PumpId(id), spec);
                        m.pumps.get_mut(&id).unwrap().spec = spec;
                    }
                }
            }
        }
        if reload_every > 0 && tick % reload_every == 0 {
            w.reload();
        }

        for id in m.machines.keys().copied().collect::<Vec<_>>() {
            // A token may outlive its machine.
            let woken: Vec<u32> = w.f.drain_woken().filter(|t| m.machines.contains_key(t)).collect();
            w.awake.extend(woken);
            let ran = w.awake.contains(&id) && w.run_machine(id, &m.machines[&id]);
            assert_eq!(ran, m.run_machine(id), "seed {seed} tick {tick} machine {id}");
            if ran {
                let x = &m.machines[&id];
                balance = if x.takes { balance - x.batch } else { balance + x.batch };
            }
        }

        // Brownouts, blackouts and full power, by pump and time.
        let power = |id: u32| match (tick / 16 + id) % 4 {
            0 => 0,
            1 => CLOCK_ONE / 3,
            _ => CLOCK_ONE,
        };
        w.f.tick(power);
        let (made, used) = m.tick(power);
        balance = balance + made - used;
        assert_eq!(m.total(), balance, "conservation");
        if check {
            compare(&w, &m);
        }
        hashes.push(hash(&w.f));
    }
    hashes
}

#[test]
fn matches_the_model() {
    for seed in 0..300 {
        run(seed, 300, 0, true);
    }
}

#[test]
fn replay_and_reload_change_nothing() {
    for seed in 1000..1040 {
        let a = run(seed, 300, 0, false);
        assert!(a == run(seed, 300, 0, false), "replay, seed {seed}");
        assert!(a == run(seed, 300, 7, false), "reload, seed {seed}");
    }
}
