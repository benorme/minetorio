//! The heat graph against a model that recomputes every connection each tick.

use std::collections::BTreeMap;
use tp_base::{Hasher64, Reader, Rng, Snapshot, StateHash, Writer};
use tp_fluid::heat::*;

const KILO: u64 = 1_000_000_000;

fn spec(per_degree: u64) -> HeatSpec {
    HeatSpec {
        per_degree,
        max_temp: 80_000,
        conductance: per_degree / 3,
        max_transfer: 700 * KILO,
        min_gradient: 0,
    }
}

#[derive(Clone)]
struct MNode {
    spec: HeatSpec,
    energy: u64,
    source: u64,
    sink: (u64, u32),
    produced: u64,
    drawn: u64,
}

impl MNode {
    fn step(&self) -> u64 {
        (self.spec.per_degree / 100).max(1)
    }
    fn temp(&self) -> u64 {
        self.energy / self.step()
    }
}

#[derive(Default)]
struct Model {
    nodes: BTreeMap<u32, MNode>,
    edges: Vec<(u32, u32)>,
}

impl Model {
    fn tick(&mut self) {
        for n in self.nodes.values_mut() {
            n.produced = n.source.min((n.spec.max_temp as u64 * n.step()).saturating_sub(n.energy));
            n.energy += n.produced;
        }
        let before = self.nodes.clone();
        let count = |n: u32| self.edges.iter().filter(|e| e.0 == n || e.1 == n).count() as u128;
        for &(a, b) in &self.edges {
            let (x, y) = (&before[&a], &before[&b]);
            let (sx, sy) = (x.step() as u128, y.step() as u128);
            let stable = sx * sy / (sx + sy) / (count(a).max(count(b)) + 1);
            let g = (x.spec.conductance.min(y.spec.conductance) as u128 / 100).min(stable);
            let by = x.temp().abs_diff(y.temp());
            if by <= x.spec.min_gradient.max(y.spec.min_gradient).max(1) as u64 {
                continue;
            }
            let flow = (by as u128 * g).min(x.spec.max_transfer.min(y.spec.max_transfer) as u128) as u64;
            let (hot, cold) = if x.temp() > y.temp() { (a, b) } else { (b, a) };
            self.nodes.get_mut(&hot).unwrap().energy -= flow;
            self.nodes.get_mut(&cold).unwrap().energy += flow;
        }
        for n in self.nodes.values_mut() {
            n.drawn = n.sink.0.min(n.energy.saturating_sub(n.sink.1 as u64 * n.step()));
            n.energy -= n.drawn;
        }
    }
}

fn hash(h: &Heat) -> u64 {
    let mut x = Hasher64::default();
    h.state_hash(&mut x);
    x.finish()
}

fn run(seed: u64, reload: bool) -> Vec<u64> {
    let mut rng = Rng::new(seed);
    let (mut h, mut m) = (Heat::new(), Model::default());
    let mut hashes = Vec::new();
    for tick in 0..400 {
        let ids: Vec<u32> = m.nodes.keys().copied().collect();
        let any = |rng: &mut Rng| ids.get(rng.below(ids.len().max(1) as u32) as usize).copied();
        let (a, b) = (any(&mut rng), any(&mut rng));
        match (rng.below(16), a, b) {
            (0..=2, _, _) if ids.len() < 25 => {
                let s = HeatSpec {
                    min_gradient: rng.below(3) * 40,
                    max_transfer: (1 + rng.below(900) as u64) * KILO,
                    ..spec((1 + rng.below(50) as u64) * KILO)
                };
                let temp = rng.below(50_000);
                let id = h.add_node(s, temp).0;
                let mut n =
                    MNode { spec: s, energy: 0, source: 0, sink: (0, 0), produced: 0, drawn: 0 };
                n.energy = temp as u64 * n.step();
                m.nodes.insert(id, n);
            }
            (3..=6, Some(a), Some(b)) => {
                let new = a != b && !m.edges.contains(&(a, b)) && !m.edges.contains(&(b, a));
                assert_eq!(h.connect(HeatId(a), HeatId(b)), new);
                if new {
                    m.edges.push((a, b));
                }
            }
            (7, _, _) if !m.edges.is_empty() => {
                let e = m.edges.swap_remove(rng.below(m.edges.len() as u32) as usize);
                assert!(h.disconnect(HeatId(e.1), HeatId(e.0)));
            }
            (8, Some(a), _) if rng.below(3) == 0 => {
                assert_eq!(h.remove_node(HeatId(a)), m.nodes.remove(&a).unwrap().energy);
                m.edges.retain(|e| e.0 != a && e.1 != a);
            }
            (9, Some(a), _) => {
                let rate = rng.below(3) as u64 * 90 * KILO;
                h.set_source(HeatId(a), rate);
                m.nodes.get_mut(&a).unwrap().source = rate;
            }
            (10, Some(a), _) => {
                let sink = (rng.below(3) as u64 * 60 * KILO, rng.below(40_000));
                h.set_sink(HeatId(a), sink.0, sink.1);
                m.nodes.get_mut(&a).unwrap().sink = sink;
            }
            _ => {}
        }
        if reload && tick % 5 == 0 {
            let mut w = Writer::default();
            h.save(&mut w);
            let mut r = Reader::new(&w.buf);
            h = Heat::load(&mut r).unwrap();
            assert!(r.is_done());
        }
        h.tick();
        m.tick();
        for (&id, n) in &m.nodes {
            let got = (h.energy(HeatId(id)), h.temp(HeatId(id)) as u64, h.produced(HeatId(id)), h.drawn(HeatId(id)));
            assert_eq!(got, (n.energy, n.temp(), n.produced, n.drawn), "seed {seed} tick {tick} node {id}");
        }
        hashes.push(hash(&h));
    }
    hashes
}

#[test]
fn matches_the_model() {
    for seed in 0..300 {
        run(seed, false);
    }
}

#[test]
fn replay_and_reload_change_nothing() {
    for seed in 500..540 {
        let a = run(seed, false);
        assert!(a == run(seed, false));
        assert!(a == run(seed, true));
    }
}

#[test]
fn heat_is_conserved_and_comes_to_rest() {
    let mut h = Heat::new();
    let n: Vec<HeatId> =
        (0..60).map(|i| h.add_node(spec((1 + i % 7) * KILO), 1500 + (i as u32 * 7919) % 60_000)).collect();
    n.windows(2).for_each(|p| assert!(h.connect(p[0], p[1])));
    n.iter().step_by(9).zip(n.iter().skip(30).step_by(5)).for_each(|(a, b)| {
        h.connect(*a, *b);
    });
    let total: u64 = n.iter().map(|&x| h.energy(x)).sum();
    let mut ticks = 0;
    while h.active() > 0 {
        h.tick();
        ticks += 1;
        assert!(ticks < 100_000, "never settles");
    }
    assert_eq!(total, n.iter().map(|&x| h.energy(x)).sum::<u64>());
    h.tick();
    assert_eq!(h.work(), HeatWork::default());
}

#[test]
fn a_reactor_feeds_an_exchanger() {
    let mut h = Heat::new();
    let n: Vec<HeatId> = (0..8).map(|_| h.add_node(spec(4 * KILO), 1500)).collect();
    n.windows(2).for_each(|p| assert!(h.connect(p[0], p[1])));
    let rate = source_output(10 * KILO, 500, 2);
    assert_eq!(rate, 20 * KILO);
    h.set_source(n[0], rate);
    h.set_sink(n[7], 50 * KILO, 30_000);
    for _ in 0..200_000 {
        h.tick();
    }
    // All that is made is used, and the hot end is hotter.
    let used: u64 = (0..1000)
        .map(|_| {
            h.tick();
            h.drawn(n[7])
        })
        .sum();
    assert!(used.abs_diff(1000 * rate) <= rate, "{used}");
    assert!(h.temp(n[0]) > h.temp(n[7]) && h.temp(n[7]) >= 29_999);
    h.set_sink(n[7], 0, 0);
    while h.active() > 0 {
        h.tick();
    }
    assert_eq!((h.temp(n[0]), h.produced(n[0])), (80_000, 0));
}

#[test]
fn a_node_reports_once_when_it_is_warm_enough() {
    let mut h = Heat::new();
    let s = HeatSpec { per_degree: 100_000, max_temp: 100_000, conductance: 50_000, max_transfer: 1 << 40, min_gradient: 0 };
    let (a, b) = (h.add_node(s, 1500), h.add_node(s, 1500));
    h.connect(a, b);
    assert!(!h.wait_temp(b, 1500));
    assert!(h.wait_temp(b, 5000));
    h.set_source(a, 1_000_000);
    let mut at = None;
    for t in 0..2000 {
        // The wait survives a save.
        let mut w = Writer::default();
        h.save(&mut w);
        h = Heat::load(&mut Reader::new(&w.buf)).unwrap();
        h.tick();
        let warm: Vec<u32> = h.drain_warm().collect();
        if !warm.is_empty() {
            assert_eq!((warm, at), (vec![b.0], None));
            assert!(h.temp(b) >= 5000);
            at = Some(t);
        }
    }
    assert!(at.is_some());
    h.set_temp(a, 700);
    assert_eq!(h.temp(a), 700);
}
