//! Random play against a reference that keeps a plain member list, finds the
//! networks from scratch after every edit and recomputes every total, ratio,
//! pool and clock from that list every tick. All comparisons are exact.
//!
//! The reference takes one thing from the crate: which piece of a split or
//! merge keeps the network id. The partition itself is checked.

use std::collections::BTreeMap;
use tp_base::{Hasher64, Reader, Rng, Snapshot, StateHash, SurfaceId, Writer};
use tp_power::*;

const CLASSES: [Class; 3] = [Class::Primary, Class::Secondary, Class::Tertiary];
const J: u64 = 1_000_000;
/// (capacity, input, output) in joules.
const SPECS: [[u64; 3]; 2] = [[50_000, 300, 700], [9_000, 1_000, 200]];

#[derive(Clone, Copy, PartialEq)]
enum K {
    Consumer(usize),
    Solar,
    Gen(u8),
    /// Index into `SPECS`.
    Acc(usize),
}

#[derive(Clone)]
struct M {
    id: MemberId,
    kind: K,
    /// Microjoules per tick; for a detached accumulator its charge.
    amount: u64,
    poles: Vec<usize>,
    nets: Vec<NetId>,
    /// Consumers: the clock, followed through ticks and reported jumps only.
    clock: u64,
}

/// Network and per-share spec, in microjoules.
type PoolKey = (NetId, [u64; 3]);

#[derive(Clone, Default)]
struct Reference {
    /// `None` once removed.
    poles: Vec<Option<(PoleId, u16)>>,
    /// Network of each pole after the last edit.
    homes: Vec<Option<NetId>>,
    wires: Vec<(usize, usize)>,
    members: Vec<M>,
    /// `(count, charge)`
    pools: BTreeMap<PoolKey, (u64, u64)>,
    clocks: BTreeMap<NetId, [u64; 3]>,
    /// By serial number of a network, what was added up tick by tick: by tag (the class of
    /// a consumer, 3 for panels, 4 for generators), then delivered, offered and discharged.
    logs: BTreeMap<u64, ([u128; 5], [u128; 3])>,
}

fn share(q: u64, k: usize, i: usize) -> u64 {
    q / k as u64 + ((i as u64) < q % k as u64) as u64
}

fn mean(v: impl ExactSizeIterator<Item = u64>) -> u64 {
    let n = v.len() as u64;
    v.sum::<u64>() / n
}

impl M {
    fn pool(&self, nets: &[NetId], i: usize) -> PoolKey {
        let K::Acc(s) = self.kind else { unreachable!() };
        (nets[i], SPECS[s].map(|v| share(v * J, nets.len(), i)))
    }
}

impl Reference {
    /// Component label (its lowest pole) of every pole.
    fn components(&self) -> Vec<usize> {
        let mut label: Vec<usize> = (0..self.poles.len()).collect();
        loop {
            let mut moved = false;
            for &(a, b) in &self.wires {
                let l = label[a].min(label[b]);
                moved |= label[a] != l || label[b] != l;
                label[a] = l;
                label[b] = l;
            }
            if !moved {
                return label;
            }
        }
    }

    fn leave(&mut self, i: usize) -> Vec<u64> {
        let m = self.members[i].clone();
        let mut parts = Vec::new();
        if matches!(m.kind, K::Acc(_)) && !m.nets.is_empty() {
            for n in 0..m.nets.len() {
                let key = m.pool(&m.nets, n);
                let pool = self.pools.get_mut(&key).unwrap();
                let q = pool.1 / pool.0;
                *pool = (pool.0 - 1, pool.1 - q);
                parts.push(q);
                if pool.0 == 0 {
                    assert_eq!(self.pools.remove(&key), Some((0, 0)));
                }
            }
            self.members[i].amount = parts.iter().sum();
        }
        parts
    }

    /// Follows one edit: checks the partition, then moves members.
    fn follow(&mut self, p: &mut Power) {
        let label = self.components();
        let mut ids = BTreeMap::new();
        for (i, pole) in self.poles.iter().enumerate() {
            let Some((id, _)) = *pole else { continue };
            let net = p.network_of(id);
            assert_eq!(*ids.entry(label[i]).or_insert(net), net);
        }
        let mut distinct: Vec<NetId> = ids.values().copied().collect();
        distinct.sort();
        distinct.dedup();
        assert_eq!(distinct.len(), ids.len());
        assert_eq!(distinct, p.networks().collect::<Vec<_>>());

        // Clocks: a surviving id keeps its own, a new piece continues the
        // clocks of the network its poles were in, a new pole starts at 0.
        let mut clocks = BTreeMap::new();
        for (&l, &net) in &ids {
            let survives = (0..self.poles.len()).any(|i| self.homes[i] == Some(net));
            let from = if survives { Some(net) } else { self.homes[l] };
            clocks.insert(net, from.map_or([0; 3], |n| self.clocks[&n]));
        }
        self.clocks = clocks;
        for i in 0..self.poles.len() {
            self.homes[i] = self.poles[i].map(|(id, _)| p.network_of(id));
        }

        let jumps: Vec<(MemberId, i64)> = p.drain_rehomed().collect();
        let moved: Vec<MemberId> = p.drain_moved().collect();
        let mut order: Vec<usize> = (0..self.members.len()).collect();
        order.sort_by_key(|&i| self.members[i].id);
        let mut moves = Vec::new();
        for &i in &order {
            let mut nets = Vec::new();
            for &x in &self.members[i].poles {
                let n = self.homes[x].unwrap();
                if !nets.contains(&n) {
                    nets.push(n);
                }
            }
            if nets != self.members[i].nets {
                moves.push((i, self.leave(i), nets));
            }
        }
        let mut expected = Vec::new();
        let consumer = |i: usize| matches!(self.members[i].kind, K::Consumer(_));
        let movers = moves.iter().filter(|m| consumer(m.0)).map(|m| self.members[m.0].id);
        assert_eq!(moved, movers.collect::<Vec<_>>());
        for (i, parts, nets) in moves {
            let m = &mut self.members[i];
            let k = nets.len();
            if let (K::Consumer(c), true) = (m.kind, k > 0) {
                let new = mean(nets.iter().map(|n| self.clocks[n][c]));
                if new != m.clock {
                    expected.push((m.id, new as i64 - m.clock as i64));
                }
            }
            if matches!(m.kind, K::Acc(_)) && k > 0 {
                for n in 0..k {
                    let q = if parts.len() == k { parts[n] } else { share(m.amount, k, n) };
                    let pool = self.pools.entry(m.pool(&nets, n)).or_default();
                    *pool = (pool.0 + 1, pool.1 + q);
                }
            }
            m.nets = nets;
        }
        assert_eq!(jumps, expected);
        for (id, delta) in jumps {
            let m = self.members.iter_mut().find(|m| m.id == id).unwrap();
            m.clock = m.clock.checked_add_signed(delta).unwrap();
        }
        self.check_clocks(p);
    }

    fn check_clocks(&self, p: &Power) {
        for (&n, clocks) in &self.clocks {
            assert_eq!(CLASSES.map(|c| p.clock(n, c)), *clocks);
        }
        for m in &self.members {
            assert_eq!(p.member_clock(m.id), m.clock);
        }
        for (i, m) in self.members.iter().enumerate() {
            if let K::Acc(_) = m.kind {
                assert_eq!(p.charge(m.id), self.charge(i));
            }
        }
    }

    fn set_charge(&mut self, i: usize, q: u64) {
        let m = self.members[i].clone();
        if m.nets.is_empty() {
            self.members[i].amount = q;
        }
        for n in 0..m.nets.len() {
            let pool = self.pools.get_mut(&m.pool(&m.nets, n)).unwrap();
            pool.1 = pool.1 - pool.1 / pool.0 + share(q, m.nets.len(), n);
        }
    }

    fn charge(&self, i: usize) -> u64 {
        let m = &self.members[i];
        if m.nets.is_empty() {
            return m.amount;
        }
        let part = |n| self.pools[&m.pool(&m.nets, n)];
        (0..m.nets.len()).map(part).map(|(n, q)| q / n).sum()
    }

    /// Ticks from scratch and compares with `p`, which has just ticked.
    /// Returns how many networks were short.
    fn tick(&mut self, solar: [u64; 2], p: &Power) -> usize {
        let mut short_nets = 0;
        for (i, pole) in self.poles.iter().enumerate() {
            // Visit each network at its first pole.
            let Some((_, surface)) = *pole else { continue };
            let net = self.homes[i].unwrap();
            if self.homes[..i].contains(&Some(net)) {
                continue;
            }
            let (mut demand, mut peak) = ([0u64; 3], 0u64);
            let mut gens = 0;
            let mut consumers = Vec::new();
            for m in &self.members {
                let Some(i) = m.nets.iter().position(|&n| n == net) else { continue };
                let part = share(m.amount, m.nets.len(), i);
                match m.kind {
                    K::Consumer(c) => {
                        demand[c] += part;
                        consumers.push(m.id);
                    }
                    K::Solar => peak += part,
                    K::Gen(_) => gens += part,
                    K::Acc(_) => {}
                }
            }
            consumers.sort();
            let mut listed = p.consumers(net).to_vec();
            listed.sort();
            assert_eq!(listed, consumers);
            assert_eq!(p.demand(net), demand);

            let all = (net, [0; 3])..=(net, [u64::MAX; 3]);
            let takes = |k: &PoolKey, v: &(u64, u64)| (v.0 * k.1[1]).min(v.0 * k.1[0] - v.1);
            let gives = |k: &PoolKey, v: &(u64, u64)| (v.0 * k.1[2]).min(v.1);
            let room: u64 = self.pools.range(all.clone()).map(|(k, v)| takes(k, v)).sum();
            let reserve: u64 = self.pools.range(all.clone()).map(|(k, v)| gives(k, v)).sum();

            // The sun is given in eighths.
            let sun = peak * solar[surface as usize] / 8;
            let own = sun + gens;
            let (mut sat, mut got) = ([0; 3], [0; 3]);
            let mut short = false;
            for c in 0..3 {
                let used: u64 = got.iter().sum();
                let have = if c < 2 { own + reserve } else { own };
                let left = if short { 0 } else { have.saturating_sub(used) };
                sat[c] = if demand[c] == 0 {
                    CLOCK_ONE
                } else {
                    let q = left as u128 * CLOCK_ONE as u128 / demand[c] as u128;
                    q.min(CLOCK_ONE as u128) as u64
                };
                got[c] = (demand[c] as u128 * sat[c] as u128).div_ceil(1 << 20) as u64;
                assert!(got[c] <= left);
                short |= sat[c] < CLOCK_ONE;
            }
            let spent: u64 = got.iter().sum();
            let out = spent.saturating_sub(own);
            let into = if short { 0 } else { room.min(own.saturating_sub(spent)) };
            for (amount, total, charging) in [(out, reserve, false), (into, room, true)] {
                let (mut amount, mut total) = (amount, total);
                if amount == 0 {
                    continue;
                }
                for (k, v) in self.pools.range_mut(all.clone()) {
                    let limit = if charging { takes(k, v) } else { gives(k, v) };
                    if limit == 0 {
                        continue;
                    }
                    let x = (amount as u128 * limit as u128 / total as u128) as u64;
                    v.1 = if charging { v.1 + x } else { v.1 - x };
                    amount -= x;
                    total -= limit;
                }
                assert_eq!(amount, 0);
            }
            for (c, s) in self.clocks.get_mut(&net).unwrap().iter_mut().zip(sat) {
                *c += s;
            }

            let f = p.flow(net);
            assert_eq!(CLASSES.map(|c| p.satisfaction(net, c)), sat);
            assert_eq!((f.delivered, f.discharged, f.charged), (got, out, into));
            assert_eq!(f.solar + f.generated + f.discharged, spent + into);
            assert_eq!(p.in_brownout(net), sat[0] < CLOCK_ONE || sat[1] < CLOCK_ONE);
            let stored: u64 = self.pools.range(all).map(|(_, v)| v.1).sum();
            assert_eq!(p.stored(net).0, stored as u128);
            short_nets += p.in_brownout(net) as usize;

            let log = self.logs.entry(p.serial(net)).or_default();
            let kinds = [demand[0], demand[1], demand[2], peak, gens];
            log.0.iter_mut().zip(kinds).for_each(|(a, b)| *a += b as u128);
            log.1.iter_mut().zip([spent, own, out]).for_each(|(a, b)| *a += b as u128);
            let m = p.meter(net);
            assert_eq!([m.delivered.iter().sum(), m.offered, m.discharged], log.1);
            assert_eq!(m.demand[..], log.0[..3]);
            let by: Vec<u128> = p.by_tag(net).chain([0; 5]).take(5).collect();
            assert_eq!(by, log.0);
            assert!(p.rates_by_tag(net).zip(kinds).all(|(a, b)| a == b));
        }
        for m in &mut self.members {
            if let (K::Consumer(c), false) = (m.kind, m.nets.is_empty()) {
                let new = mean(m.nets.iter().map(|n| self.clocks[n][c]));
                assert!(new >= m.clock && new - m.clock <= CLOCK_ONE);
                m.clock = new;
            }
        }
        self.check_clocks(p);

        let gens = self.members.iter().filter(|m| matches!(m.kind, K::Gen(_)));
        let produced: u64 = gens.map(|m| p.produced(m.id)).sum();
        let received: u64 = p.networks().map(|n| p.flow(n).generated).sum();
        let slack = 4 * self.members.len() as u64;
        assert!(produced >= received && produced <= received + slack);
        short_nets
    }
}

/// Random edits, identical for identical seeds, applied to the crate and to
/// the reference's lists.
#[derive(Clone)]
struct Play {
    rng: Rng,
    r: Reference,
}

impl Play {
    fn new(seed: u64) -> Self {
        Play { rng: Rng::new(seed), r: Reference::default() }
    }

    fn live_pole(&mut self) -> Option<usize> {
        let live: Vec<usize> =
            (0..self.r.poles.len()).filter(|&i| self.r.poles[i].is_some()).collect();
        (!live.is_empty()).then(|| live[self.rng.below(live.len() as u32) as usize])
    }

    fn some_member(&mut self) -> Option<usize> {
        let n = self.r.members.len() as u32;
        (n > 0).then(|| self.rng.below(n) as usize)
    }

    fn pole_id(&self, i: usize) -> PoleId {
        self.r.poles[i].unwrap().0
    }

    /// One edit, checked by the reference.
    fn edit(&mut self, p: &mut Power) {
        let added = self.apply(p);
        self.r.follow(p);
        if let Some(i) = added {
            self.attach(p, i);
            self.r.follow(p);
        }
    }

    /// Returns the index of a new member, which is still to be attached.
    fn apply(&mut self, p: &mut Power) -> Option<usize> {
        match self.rng.below(100) {
            0..=11 => {
                let s = (self.rng.below(5) == 0) as u16;
                self.r.poles.push(Some((p.add_pole(SurfaceId(s)), s)));
                self.r.homes.push(None);
            }
            12..=33 => {
                let (a, b) = (self.live_pole()?, self.live_pole()?);
                let same = self.r.poles[a].unwrap().1 == self.r.poles[b].unwrap().1;
                let key = (a.min(b), a.max(b));
                let new = a != b && same && !self.r.wires.contains(&key);
                assert_eq!(p.connect(self.pole_id(a), self.pole_id(b)), new);
                if new {
                    self.r.wires.push(key);
                }
            }
            34..=41 if !self.r.wires.is_empty() => {
                let i = self.rng.below(self.r.wires.len() as u32) as usize;
                let (a, b) = self.r.wires.swap_remove(i);
                assert!(p.disconnect(self.pole_id(b), self.pole_id(a)));
            }
            42..=46 => {
                let a = self.live_pole()?;
                p.remove_pole(self.pole_id(a));
                self.r.poles[a] = None;
                self.r.wires.retain(|w| w.0 != a && w.1 != a);
                self.r.members.iter_mut().for_each(|m| m.poles.retain(|&x| x != a));
            }
            47..=60 => {
                let (id, kind, amount) = match self.rng.below(7) {
                    0..=2 => {
                        let c = self.rng.below(3) as usize;
                        (p.add_consumer(CLASSES[c]), K::Consumer(c), 0)
                    }
                    3 => (p.add_solar(640.0), K::Solar, 640 * J),
                    4 => {
                        let pr = self.rng.below(3) as u8;
                        (p.add_generator(pr), K::Gen(pr), 0)
                    }
                    _ => {
                        let s = self.rng.below(2) as usize;
                        let [c, i, o] = SPECS[s];
                        let q = self.rng.below(c as u32 + 1) as u64;
                        let id = p.add_accumulator(c as f64, i as f64, o as f64, q as f64);
                        (id, K::Acc(s), q * J)
                    }
                };
                match kind {
                    K::Consumer(c) => p.set_tag(id, c as u8),
                    K::Solar => p.set_tag(id, 3),
                    K::Gen(_) => p.set_tag(id, 4),
                    K::Acc(_) => {}
                }
                let (poles, nets) = (Vec::new(), Vec::new());
                self.r.members.push(M { id, kind, amount, poles, nets, clock: 0 });
                return Some(self.r.members.len() - 1);
            }
            61..=71 => {
                let i = self.some_member()?;
                self.attach(p, i);
            }
            72..=75 => {
                let i = self.some_member()?;
                if let Some(x) = self.r.members[i].poles.first().copied() {
                    assert!(p.detach(self.r.members[i].id, self.pole_id(x)));
                    self.r.members[i].poles.remove(0);
                }
            }
            76..=78 => {
                let i = self.some_member()?;
                self.r.leave(i);
                let m = self.r.members.swap_remove(i);
                let q = if matches!(m.kind, K::Acc(_)) { m.amount } else { 0 };
                assert_eq!(p.remove_member(m.id), q);
            }
            _ => {
                let i = self.some_member()?;
                // Not whole joules, so that shares and ratios really round.
                let v = self.rng.below(4_000_000) as u64 * 1000 + 7;
                let m = &mut self.r.members[i];
                match m.kind {
                    K::Consumer(_) => p.set_draw_uj(m.id, v),
                    K::Gen(_) => p.set_generator_max(m.id, v as f64 / 1e6),
                    K::Acc(s) => {
                        let q = (v * 13).min(SPECS[s][0] * J);
                        p.set_charge(m.id, q);
                        self.r.set_charge(i, q);
                        return None;
                    }
                    K::Solar => return None,
                }
                m.amount = v;
            }
        }
        None
    }

    fn attach(&mut self, p: &mut Power, i: usize) {
        let Some(x) = self.live_pole() else { return };
        let new = !self.r.members[i].poles.contains(&x);
        assert_eq!(p.attach(self.r.members[i].id, self.pole_id(x)), new);
        if new {
            self.r.members[i].poles.push(x);
        }
    }

    fn tick(&mut self, p: &mut Power) -> usize {
        // Often leave the sun alone so that networks get to rest.
        let solar = if self.rng.below(3) == 0 {
            [self.rng.below(9) as u64, self.rng.below(25) as u64]
        } else {
            [4, 9]
        };
        p.tick(&solar.map(|s| s as f64 / 8.0));
        self.r.tick(solar, p)
    }
}

fn tracking() -> Power {
    let mut p = Power::new();
    p.set_track_moved(true);
    p
}

fn hash(p: &Power) -> u64 {
    let mut h = Hasher64::default();
    p.state_hash(&mut h);
    h.finish()
}

#[test]
fn matches_recomputation_from_scratch() {
    let (mut brownouts, mut shared) = (0, 0);
    for seed in 0..80 {
        let (mut p, mut play) = (tracking(), Play::new(seed));
        for _ in 0..500 {
            for _ in 0..play.rng.below(4) {
                play.edit(&mut p);
            }
            brownouts += play.tick(&mut p);
            let two = |m: &&M| matches!(m.kind, K::Acc(_)) && m.nets.len() > 1;
            shared += play.r.members.iter().filter(two).count();
        }
    }
    assert!(brownouts > 1000 && shared > 1000, "{brownouts} {shared}");
}

#[test]
fn replay_gives_equal_checksums() {
    let run = || {
        let (mut p, mut play) = (tracking(), Play::new(7));
        let mut sums = Vec::new();
        for t in 0..1500 {
            play.edit(&mut p);
            play.tick(&mut p);
            if t % 50 == 0 {
                sums.push(hash(&p));
            }
        }
        sums
    };
    assert_eq!(run(), run());
}

#[test]
fn snapshot_round_trip_then_continue() {
    for seed in 200..220 {
        let (mut a, mut play) = (tracking(), Play::new(seed));
        for _ in 0..8 {
            for _ in 0..60 {
                play.edit(&mut a);
                play.tick(&mut a);
            }
            let mut w = Writer::default();
            a.save(&mut w);
            let mut r = Reader::new(&w.buf);
            let mut b = Power::load(&mut r).unwrap();
            assert!(r.is_done());
            let mut w2 = Writer::default();
            b.save(&mut w2);
            assert!(w.buf == w2.buf);

            let mut play_b = play.clone();
            for _ in 0..40 {
                play.edit(&mut a);
                play.tick(&mut a);
                play_b.edit(&mut b);
                play_b.tick(&mut b);
                assert_eq!(hash(&a), hash(&b));
            }
        }
    }
}
