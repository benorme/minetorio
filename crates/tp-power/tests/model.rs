//! Random play against a reference that knows nothing but the member list and
//! recomputes every network from scratch, plus replay and snapshot tests.

use tp_base::{Hasher64, Reader, Rng, Snapshot, StateHash, SurfaceId, Writer};
use tp_power::*;

#[derive(Clone, Copy, PartialEq)]
enum K {
    Consumer(usize),
    Solar,
    Gen(u8),
    /// Index into `SPECS`.
    Acc(usize),
}

/// (capacity, input, output) in joules.
const SPECS: [(u32, u32, u32); 2] = [(50_000, 300, 700), (9_000, 1_000, 200)];

struct M {
    id: MemberId,
    kind: K,
    /// Joules per tick.
    amount: u64,
    poles: Vec<usize>,
    /// Accumulators only, joules.
    charge: f64,
}

#[derive(Default)]
struct Reference {
    /// `None` once removed. (id, surface)
    poles: Vec<Option<(PoleId, u16)>>,
    wires: Vec<(usize, usize)>,
    members: Vec<M>,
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

    fn nets(m: &M, label: &[usize]) -> Vec<usize> {
        let mut v = Vec::new();
        for &p in &m.poles {
            if !v.contains(&label[p]) {
                v.push(label[p]);
            }
        }
        v
    }

    /// Pools share charge equally.
    fn level(&mut self) {
        let label = self.components();
        for c in 0..self.poles.len() {
            for s in 0..SPECS.len() {
                let pool: Vec<usize> = (0..self.members.len())
                    .filter(|&i| {
                        let m = &self.members[i];
                        m.kind == K::Acc(s) && Self::nets(m, &label) == [c]
                    })
                    .collect();
                let sum: f64 = pool.iter().map(|&i| self.members[i].charge).sum();
                for &i in &pool {
                    self.members[i].charge = sum / pool.len() as f64;
                }
            }
        }
    }

    /// Ticks, then compares every network with `p`, which has just ticked.
    fn tick_and_compare(&mut self, solar: &[f64], p: &Power) {
        let label = self.components();
        let homes: Vec<Vec<usize>> = self.members.iter().map(|m| Self::nets(m, &label)).collect();
        let live: Vec<usize> =
            (0..self.poles.len()).filter(|&i| self.poles[i].is_some() && label[i] == i).collect();
        assert_eq!(p.networks().count(), live.len());
        for c in live {
            let (pole, surface) = self.poles[c].unwrap();
            let net = p.network_of(pole);
            let (mut demand, mut sun) = ([0u64; 3], 0u64);
            let mut gens = std::collections::BTreeMap::<u8, u64>::new();
            let (mut room, mut reserve) = (0.0, 0.0);
            let mut consumers = Vec::new();
            for (m, home) in self.members.iter().zip(&homes) {
                let Some(i) = home.iter().position(|&h| h == c) else { continue };
                let (uj, k) = (m.amount * 1_000_000, home.len() as u64);
                let part = uj / k + ((i as u64) < uj % k) as u64;
                match m.kind {
                    K::Consumer(class) => {
                        demand[class] += part;
                        consumers.push(m.id);
                    }
                    K::Solar => sun += part,
                    K::Gen(pr) => *gens.entry(pr).or_default() += part,
                    K::Acc(s) => {
                        let (cap, i, o) = SPECS[s];
                        room += (cap as f64 - m.charge).min(i as f64);
                        reserve += m.charge.min(o as f64);
                    }
                }
            }
            consumers.sort();
            let mut listed = p.consumers(net).to_vec();
            listed.sort();
            assert_eq!(listed, consumers);
            assert_eq!(p.demand(net), demand);

            // Multipliers in this test are multiples of 1/8, so this is exact.
            let sun = (sun as u128 * (solar[surface as usize] * 8.0) as u128 / 8) as u64;
            let firm = demand[0] + demand[1];
            let made = sun + gens.values().sum::<u64>();
            let has_acc = reserve + room > 0.0;
            let f = p.flow(net);
            if has_acc {
                let tol = 1e-3; // joules, on demands of thousands
                let near = |uj: u64, j: f64| assert!((uj as f64 / 1e6 - j).abs() < tol);
                let short = (firm as f64 - made as f64).max(0.0) / 1e6;
                let spare = (made as f64 - (firm + demand[2]) as f64).max(0.0) / 1e6;
                let (out, into) = (short.min(reserve), spare.min(room));
                near(f.discharged, out);
                near(f.charged, into);
                let supply = made as f64 / 1e6 + out;
                let mut left = supply;
                for (cl, class) in CLASSES.iter().enumerate() {
                    let d = demand[cl] as f64 / 1e6;
                    let got = left.min(d).max(0.0);
                    left -= got;
                    let want = if d == 0.0 { 1.0 } else { got / d };
                    assert!((p.class_satisfaction(net, *class) - want).abs() < 1e-5);
                }
                let mut total = 0.0;
                for (m, home) in self.members.iter_mut().zip(&homes) {
                    let K::Acc(s) = m.kind else { continue };
                    if home != &[c] {
                        continue;
                    }
                    let (cap, i, o) = SPECS[s];
                    if out > 0.0 {
                        m.charge -= out * m.charge.min(o as f64) / reserve;
                    } else if into > 0.0 {
                        m.charge += into * (cap as f64 - m.charge).min(i as f64) / room;
                    }
                    total += m.charge;
                    near(p.charge(m.id), m.charge);
                }
                near(p.stored(net).0 as u64, total);
            } else {
                let mut left = made;
                for (cl, class) in CLASSES.iter().enumerate() {
                    let got = left.min(demand[cl]);
                    left -= got;
                    let want =
                        if got == demand[cl] { 1.0 } else { got as f64 / demand[cl] as f64 };
                    assert_eq!(p.class_satisfaction(net, *class).to_bits(), want.to_bits());
                }
            }
            // Energy balances exactly.
            let used: u64 = f.delivered.iter().sum::<u64>() + f.charged;
            assert_eq!(f.solar + f.generated + f.discharged, used);
        }
        // Per-generator output adds up to what networks received.
        let produced: u64 =
            self.members.iter().filter(|m| matches!(m.kind, K::Gen(_))).map(|m| p.produced(m.id)).sum();
        let received: u64 = p.networks().map(|n| p.flow(n).generated).sum();
        let slack = 4 * self.members.len() as u64;
        assert!(produced >= received && produced <= received + slack);
    }
}

const CLASSES: [Class; 3] = [Class::Primary, Class::Secondary, Class::Tertiary];

/// Random edits, identical for identical seeds. The reference drives them.
struct Play {
    rng: Rng,
    r: Reference,
    /// The reference is ticked too, so its charges can be compared.
    track_charge: bool,
}

impl Play {
    fn new(seed: u64) -> Self {
        Play { rng: Rng::new(seed), r: Reference::default(), track_charge: false }
    }

    fn live_pole(&mut self) -> Option<usize> {
        let live: Vec<usize> =
            (0..self.r.poles.len()).filter(|&i| self.r.poles[i].is_some()).collect();
        (!live.is_empty()).then(|| live[self.rng.below(live.len() as u32) as usize])
    }

    fn pole_id(&self, i: usize) -> PoleId {
        self.r.poles[i].unwrap().0
    }

    fn edit(&mut self, p: &mut Power) {
        match self.rng.below(100) {
            0..=11 => {
                let s = (self.rng.below(5) == 0) as u16;
                self.r.poles.push(Some((p.add_pole(SurfaceId(s)), s)));
            }
            12..=33 => {
                let (Some(a), Some(b)) = (self.live_pole(), self.live_pole()) else { return };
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
                let Some(a) = self.live_pole() else { return };
                p.remove_pole(self.pole_id(a));
                self.r.poles[a] = None;
                self.r.wires.retain(|w| w.0 != a && w.1 != a);
                self.r.members.iter_mut().for_each(|m| m.poles.retain(|&x| x != a));
            }
            47..=62 => {
                let (id, kind, amount, charge) = match self.rng.below(7) {
                    0..=2 => {
                        let c = self.rng.below(3) as usize;
                        (p.add_consumer(CLASSES[c]), K::Consumer(c), 0, 0.0)
                    }
                    3 => (p.add_solar(640.0), K::Solar, 640, 0.0),
                    4 | 5 => {
                        let pr = self.rng.below(3) as u8;
                        (p.add_generator(pr), K::Gen(pr), 0, 0.0)
                    }
                    _ => {
                        let s = self.rng.below(2) as usize;
                        let (c, i, o) = SPECS[s];
                        let q = self.rng.below(c + 1) as f64;
                        let id = p.add_accumulator(c as f64, i as f64, o as f64, q);
                        (id, K::Acc(s), 0, q)
                    }
                };
                self.r.members.push(M { id, kind, amount, poles: Vec::new(), charge });
                let last = self.r.members.len() - 1;
                self.attach(p, last);
            }
            63..=70 if !self.r.members.is_empty() => {
                let i = self.rng.below(self.r.members.len() as u32) as usize;
                self.attach(p, i);
            }
            71..=74 if !self.r.members.is_empty() => {
                let i = self.rng.below(self.r.members.len() as u32) as usize;
                if let Some(x) = self.r.members[i].poles.first().copied() {
                    assert!(p.detach(self.r.members[i].id, self.pole_id(x)));
                    self.r.members[i].poles.remove(0);
                }
            }
            75..=77 if !self.r.members.is_empty() => {
                let i = self.rng.below(self.r.members.len() as u32) as usize;
                let m = self.r.members.swap_remove(i);
                let q = p.remove_member(m.id) as f64 / 1e6;
                assert!(!self.track_charge || (q - m.charge).abs() < 1e-3);
            }
            _ if !self.r.members.is_empty() => {
                let i = self.rng.below(self.r.members.len() as u32) as usize;
                let v = self.rng.below(4000) as u64;
                let m = &mut self.r.members[i];
                match m.kind {
                    K::Consumer(_) => p.set_draw(m.id, v as f64),
                    K::Gen(_) => p.set_generator_max(m.id, v as f64),
                    _ => return,
                }
                m.amount = v;
            }
            _ => {}
        }
    }

    fn attach(&mut self, p: &mut Power, i: usize) {
        // One pole per accumulator: what a pool averages when a two-network
        // accumulator is re-homed is covered by the unit tests.
        let m = &self.r.members[i];
        if matches!(m.kind, K::Acc(_)) && !m.poles.is_empty() {
            return;
        }
        let Some(x) = self.live_pole() else { return };
        let new = !self.r.members[i].poles.contains(&x);
        assert_eq!(p.attach(self.r.members[i].id, self.pole_id(x)), new);
        if new {
            self.r.members[i].poles.push(x);
        }
    }

    fn solar(&mut self) -> [f64; 2] {
        [self.rng.below(9) as f64 / 8.0, self.rng.below(25) as f64 / 8.0]
    }
}

fn hash(p: &Power) -> u64 {
    let mut h = Hasher64::default();
    p.state_hash(&mut h);
    h.finish()
}

#[test]
fn matches_recomputation_from_scratch() {
    let mut brownouts = 0;
    for seed in 0..60 {
        let mut p = Power::new();
        let mut play = Play::new(seed);
        play.track_charge = true;
        for _ in 0..400 {
            for _ in 0..play.rng.below(4) {
                play.edit(&mut p);
                play.r.level();
            }
            // Every consumer whose satisfaction moves must be reported.
            let before: Vec<f64> =
                play.r.members.iter().map(|m| p.member_satisfaction(m.id)).collect();
            let solar = play.solar();
            let r = p.tick(&solar);
            let (nets, members) = (r.networks.to_vec(), r.members.to_vec());
            for (m, was) in play.r.members.iter().zip(before) {
                if p.member_satisfaction(m.id) != was {
                    assert!(p.networks_of(m.id).iter().any(|n| nets.contains(n)));
                }
            }
            assert!(members.iter().all(|id| play.r.members.iter().any(|m| m.id == *id)));
            play.r.tick_and_compare(&solar, &p);
            brownouts += p.networks().filter(|&n| p.satisfaction(n) < 1.0).count();
        }
    }
    assert!(brownouts > 1000, "the test must exercise shortages");
}

#[test]
fn rehomed_consumers_are_reported() {
    // Track each consumer's rate only through reports; it must stay right.
    for seed in 100..130 {
        let mut p = Power::new();
        let mut play = Play::new(seed);
        let mut rate = std::collections::BTreeMap::<MemberId, f64>::new();
        for _ in 0..400 {
            let n = play.r.members.len();
            play.edit(&mut p);
            if play.r.members.len() != n {
                rate.retain(|id, _| play.r.members.iter().any(|m| m.id == *id));
            }
            let solar = play.solar();
            let r = p.tick(&solar);
            let (nets, mut ids) = (r.networks.to_vec(), r.members.to_vec());
            nets.iter().for_each(|&n| ids.extend_from_slice(p.consumers(n)));
            for id in ids {
                rate.insert(id, p.member_satisfaction(id));
            }
            for m in play.r.members.iter().filter(|m| matches!(m.kind, K::Consumer(_))) {
                let known = rate.get(&m.id).copied().unwrap_or(0.0);
                assert_eq!(known, p.member_satisfaction(m.id));
            }
        }
    }
}

#[test]
fn replay_gives_equal_checksums() {
    let run = || {
        let (mut p, mut play) = (Power::new(), Play::new(7));
        let mut sums = Vec::new();
        for t in 0..3000 {
            play.edit(&mut p);
            let solar = play.solar();
            p.tick(&solar);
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
        let (mut a, mut play) = (Power::new(), Play::new(seed));
        // Now and then load a copy and play the same script on both.
        for _ in 0..12 {
            for _ in 0..60 {
                play.edit(&mut a);
                let solar = play.solar();
                a.tick(&solar);
            }
            play.edit(&mut a); // leave un-ticked changes pending
            let mut w = Writer::default();
            a.save(&mut w);
            let mut r = Reader::new(&w.buf);
            let mut b = Power::load(&mut r).unwrap();
            assert!(r.is_done());
            assert_eq!(hash(&a), hash(&b));
            let mut w2 = Writer::default();
            b.save(&mut w2);
            assert!(w.buf == w2.buf);

            let rng = play.rng.clone();
            let twin = Reference {
                poles: play.r.poles.clone(),
                wires: play.r.wires.clone(),
                members: play
                    .r
                    .members
                    .iter()
                    .map(|m| M { poles: m.poles.clone(), ..*m })
                    .collect(),
            };
            let mut play_b = Play { rng, r: twin, track_charge: false };
            for _ in 0..60 {
                step(&mut play, &mut a);
                step(&mut play_b, &mut b);
                assert_eq!(hash(&a), hash(&b));
            }
        }
    }
}

fn step(play: &mut Play, p: &mut Power) {
    play.edit(p);
    let solar = play.solar();
    p.tick(&solar);
}
