use tp_base::{Hasher64, Reader, Rng, Snapshot, StateHash, SurfaceId, Writer};
use tp_power::*;

const S: SurfaceId = SurfaceId(0);
const J: u64 = 1_000_000;
const ONE: u64 = CLOCK_ONE;
const P: Class = Class::Primary;

fn poles<const N: usize>(p: &mut Power) -> [PoleId; N] {
    std::array::from_fn(|_| p.add_pole(S))
}

fn consumer(p: &mut Power, at: PoleId, class: Class, draw: f64) -> MemberId {
    let m = p.add_consumer(class);
    p.attach(m, at);
    p.set_draw(m, draw);
    m
}

fn generator(p: &mut Power, at: PoleId, priority: u8, max: f64) -> MemberId {
    let m = p.add_generator(priority);
    p.attach(m, at);
    p.set_generator_max(m, max);
    m
}

fn accumulator(p: &mut Power, at: PoleId, charge: f64) -> MemberId {
    let m = p.add_accumulator(1000.0, 10.0, 20.0, charge);
    p.attach(m, at);
    m
}

fn hash(p: &Power) -> u64 {
    let mut h = Hasher64::default();
    p.state_hash(&mut h);
    h.finish()
}

#[test]
fn zero_demand_is_satisfied() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    consumer(&mut p, a, P, 0.0);
    p.tick(&[]);
    p.tick(&[]);
    let n = p.network_of(a);
    assert_eq!((p.satisfaction(n, P), p.clock(n, P)), (ONE, 2 * ONE));
    assert!(!p.in_brownout(n));
}

#[test]
fn brownout_ratio_and_clock() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let n = p.network_of(a);
    let c = consumer(&mut p, a, P, 100.0);
    let g = generator(&mut p, a, 0, 25.0);
    p.tick(&[]);
    assert_eq!(p.satisfaction(n, P), ONE / 4);
    assert!(p.in_brownout(n));
    assert_eq!(p.produced(g), 25 * J);
    p.tick(&[]);
    assert_eq!(p.member_clock(c), ONE / 2);
    assert_eq!(p.clock(n, Class::Secondary), 2 * ONE); // no demand there
    p.set_generator_max(g, 200.0);
    p.tick(&[]);
    assert_eq!((p.satisfaction(n, P), p.produced(g)), (ONE, 100 * J));
    assert_eq!(p.member_clock(c), ONE / 2 + ONE);
    assert_eq!(p.stats(n).delivered[0], 150 * J as u128);
}

#[test]
fn energy_matches_the_rounded_clock() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let n = p.network_of(a);
    consumer(&mut p, a, P, 7000.0);
    consumer(&mut p, a, Class::Secondary, 10.0);
    accumulator(&mut p, a, 0.0);
    let g = generator(&mut p, a, 0, 1000.0);
    p.tick(&[]);
    let (sat, f) = (p.satisfaction(n, P), *p.flow(n));
    assert_eq!(sat, ONE / 7);
    assert_eq!(f.delivered[0], (7000 * J * sat).div_ceil(ONE));
    // The crumb goes to nobody: it is not generated.
    assert_eq!((f.delivered[1], f.charged), (0, 0));
    assert_eq!(p.produced(g), f.delivered[0]);
    assert!(f.delivered[0] < 1000 * J);
}

#[test]
fn classes_are_served_in_order() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let n = p.network_of(a);
    consumer(&mut p, a, P, 100.0);
    consumer(&mut p, a, Class::Secondary, 100.0);
    consumer(&mut p, a, Class::Tertiary, 100.0);
    let g = generator(&mut p, a, 0, 150.0);
    p.tick(&[]);
    let sat = |p: &Power| {
        [P, Class::Secondary, Class::Tertiary].map(|c| p.satisfaction(n, c))
    };
    assert_eq!(sat(&p), [ONE, ONE / 2, 0]);
    // Accumulators cover secondary demand but never tertiary.
    for _ in 0..10 {
        accumulator(&mut p, a, 1000.0);
    }
    p.tick(&[]);
    assert_eq!(sat(&p), [ONE, ONE, 0]);
    assert!(!p.in_brownout(n));
    assert_eq!(p.flow(n).discharged, 50 * J);
    // Tertiary comes before charging.
    p.set_generator_max(g, 310.0);
    p.tick(&[]);
    assert_eq!(sat(&p), [ONE; 3]);
    assert_eq!(p.flow(n).charged, 10 * J);
}

#[test]
fn solar_then_generators_by_priority() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let n = p.network_of(a);
    let c = consumer(&mut p, a, P, 100.0);
    for _ in 0..4 {
        let s = p.add_solar(10.0);
        p.attach(s, a);
    }
    let late = generator(&mut p, a, 5, 100.0);
    let g1 = generator(&mut p, a, 1, 20.0);
    let g2 = generator(&mut p, a, 1, 40.0);
    p.tick(&[0.5]); // 20 solar, 60 first tier, 20 second
    let f = *p.flow(n);
    assert_eq!((f.solar, f.generated), (20 * J, 80 * J));
    assert_eq!([g1, g2, late].map(|g| p.produced(g)), [20 * J, 40 * J, 20 * J]);
    p.tick(&[1.75]); // 70 solar: the first tier shares 30 as 1:2
    assert_eq!([g1, g2, late].map(|g| p.produced(g)), [10 * J, 20 * J, 0]);
    p.set_draw(c, 30.0);
    p.tick(&[1.0]);
    let f = *p.flow(n);
    assert_eq!((f.solar_available, f.solar, f.generated), (40 * J, 30 * J, 0));
}

#[test]
fn accumulator_limits() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let n = p.network_of(a);
    let c = consumer(&mut p, a, P, 0.0);
    let g = generator(&mut p, a, 0, 1e6);
    let acc = accumulator(&mut p, a, 985.0);
    accumulator(&mut p, a, 985.0);
    p.tick(&[]);
    assert_eq!((p.flow(n).charged, p.produced(g)), (20 * J, 20 * J)); // input limit
    p.tick(&[]);
    assert_eq!(p.flow(n).charged, 10 * J); // capacity
    assert_eq!(p.stored(n), (2000 * J as u128, 2000 * J as u128));
    p.tick(&[]);
    assert_eq!(p.produced(g), 0);
    p.set_generator_max(g, 0.0);
    p.set_draw(c, 100.0);
    p.tick(&[]);
    let part = ONE * 2 / 5;
    let got = (100 * J * part).div_ceil(ONE);
    assert_eq!((p.flow(n).discharged, p.satisfaction(n, P)), (got, part)); // output limit
    for _ in 0..49 {
        p.tick(&[]);
    }
    assert_eq!((p.charge(acc) / J, p.satisfaction(n, P)), (0, part));
    p.tick(&[]);
    p.tick(&[]);
    assert_eq!(p.satisfaction(n, P), 0);
}

#[test]
fn merge_and_split() {
    let mut p = Power::new();
    let [a, b, c, d] = poles(&mut p);
    let m: Vec<_> = [a, b, c, d].map(|x| consumer(&mut p, x, P, 10.0)).into();
    generator(&mut p, a, 0, 20.0);
    assert!(p.connect(a, b) && p.connect(b, c) && p.connect(c, d) && p.connect(d, a));
    assert!(!p.connect(a, b) && !p.connect(a, a));
    let n = p.network_of(a);
    assert_eq!(p.networks().collect::<Vec<_>>(), [n]);
    assert_eq!(p.demand(n)[0], 40 * J);
    p.tick(&[]);
    assert_eq!(p.satisfaction(n, P), ONE / 2);
    p.drain_rehomed();

    assert!(p.disconnect(a, b)); // the ring still connects them
    assert_eq!(p.networks().count(), 1);
    assert!(p.disconnect(c, d)); // {a, d} and {b, c}
    assert_eq!(p.network_of(a), p.network_of(d));
    assert_eq!(p.network_of(b), p.network_of(c));
    assert_ne!(p.network_of(a), p.network_of(b));
    // Both pieces continue the same clocks: no job has to move.
    assert_eq!(p.drain_rehomed().len(), 0);
    p.tick(&[]);
    let [fed, dark] = [a, b].map(|x| p.network_of(x));
    assert_eq!((p.clock(fed, P), p.clock(dark, P)), (ONE / 2 + ONE, ONE / 2));
    assert!(p.in_brownout(dark) && !p.in_brownout(fed));

    // Merging moves one side to the other's clock: only that side is listed.
    p.connect(b, a);
    let kept = p.network_of(a);
    let delta = if kept == fed { ONE as i64 } else { -(ONE as i64) };
    let side = if kept == fed { [m[1], m[2]] } else { [m[0], m[3]] };
    let jumps: Vec<_> = p.drain_rehomed().collect();
    assert_eq!(jumps, side.map(|m| (m, delta)));
    let mut all = p.consumers(kept).to_vec();
    all.sort();
    assert_eq!(all, m);
}

#[test]
fn hub_removal_makes_pieces_in_pole_order() {
    let mut p = Power::new();
    let [hub, a, b, c, c2] = poles(&mut p);
    for x in [c, b, a] {
        p.connect(hub, x);
    }
    p.connect(c, c2);
    // Use up the ids freed by merging, so that new ones ascend.
    let spare: [PoleId; 4] = poles(&mut p);
    let old = p.network_of(hub);
    let m = consumer(&mut p, hub, P, 1.0);
    p.remove_pole(hub);
    assert_eq!(p.network_of(c), old);
    assert!(p.network_of(a) < p.network_of(b));
    assert_eq!(p.networks().count(), 3 + spare.len());
    assert!(p.networks_of(m).is_empty());
}

#[test]
fn detached_clock_is_frozen() {
    let mut p = Power::new();
    let [a, b] = poles(&mut p);
    let m = p.add_consumer(P);
    assert_eq!(p.member_clock(m), 0);
    for _ in 0..3 {
        p.tick(&[]);
    }
    p.attach(m, a);
    assert_eq!(p.drain_rehomed().collect::<Vec<_>>(), [(m, 3 * ONE as i64)]);
    p.remove_pole(a);
    assert_eq!(p.drain_rehomed().len(), 0);
    for _ in 0..4 {
        p.tick(&[]);
    }
    assert_eq!((p.member_clock(m), p.member_satisfaction(m)), (3 * ONE, 0));
    p.attach(m, b);
    assert_eq!(p.drain_rehomed().collect::<Vec<_>>(), [(m, 4 * ONE as i64)]);
    // A removed member leaves no jump behind for the next owner of its id.
    let late = p.add_pole(S);
    p.detach(m, b);
    p.attach(m, late);
    p.remove_member(m);
    assert_eq!(p.add_consumer(P), m);
    assert_eq!((p.member_clock(m), p.drain_rehomed().len()), (0, 0));
}

#[test]
fn resting_networks_wake_and_keep_counting() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let n = p.network_of(a);
    let c = consumer(&mut p, a, P, 100.0);
    let s = p.add_solar(50.0);
    p.attach(s, a);
    for _ in 0..10 {
        p.tick(&[1.0]);
    }
    assert_eq!(p.stats(n).solar, 500 * J as u128);
    p.tick(&[2.0]); // only the sun changed
    assert_eq!(p.member_clock(c), 6 * ONE);
    assert_eq!(p.stats(n).solar, 600 * J as u128);
    p.set_draw(c, 50.0);
    p.tick(&[2.0]);
    p.tick(&[2.0]);
    assert_eq!(p.stats(n).solar, 700 * J as u128);
    // Fast-forwarding through rests equals recomputing after every load.
    let mut q = Power::load(&mut Reader::new(&{
        let mut w = Writer::default();
        p.save(&mut w);
        w.buf
    }))
    .unwrap();
    for _ in 0..50 {
        p.tick(&[1.5]);
        let mut w = Writer::default();
        q.tick(&[1.5]);
        q.save(&mut w);
        q = Power::load(&mut Reader::new(&w.buf)).unwrap();
        assert_eq!(hash(&p), hash(&q));
    }
}

#[test]
fn surfaces_do_not_connect() {
    let mut p = Power::new();
    let a = p.add_pole(S);
    let b = p.add_pole(SurfaceId(1));
    assert!(!p.connect(a, b));
    for x in [a, b] {
        consumer(&mut p, x, P, 10.0);
        let s = p.add_solar(10.0);
        p.attach(s, x);
    }
    p.tick(&[0.25, 0.5]);
    assert_eq!([a, b].map(|x| p.satisfaction(p.network_of(x), P)), [ONE / 4, ONE / 2]);
}

#[test]
fn members_in_two_networks_split_equally() {
    let mut p = Power::new();
    let [a, b, b2] = poles(&mut p);
    p.connect(b, b2);
    let m = consumer(&mut p, a, P, 0.000_101); // 101 uJ
    p.attach(m, b);
    p.attach(m, b2); // same network as b
    let (na, nb) = (p.network_of(a), p.network_of(b));
    assert_eq!(p.networks_of(m), [na, nb]);
    assert_eq!((p.demand(na)[0], p.demand(nb)[0]), (51, 50));
    p.set_draw(m, 100.0);
    assert_eq!((p.demand(na)[0], p.demand(nb)[0]), (50 * J, 50 * J));
    generator(&mut p, a, 0, 100.0);
    p.tick(&[]);
    assert_eq!((p.member_satisfaction(m), p.member_clock(m)), (ONE / 2, ONE / 2));
    // A generator feeds both halves.
    let g = generator(&mut p, a, 0, 60.0);
    p.attach(g, b);
    p.tick(&[]);
    assert_eq!(p.satisfaction(nb, P), ONE * 3 / 5);
    // An accumulator keeps its charge through any regrouping.
    let acc = accumulator(&mut p, a, 501.0);
    p.attach(acc, b);
    assert_eq!(p.charge(acc), 501 * J);
    assert_eq!(p.stored(na).0 + p.stored(nb).0, 501 * J as u128);
    p.connect(a, b);
    let n = p.network_of(a);
    assert_eq!(p.networks_of(m), [n]);
    assert_eq!(p.demand(n)[0], 100 * J);
    assert_eq!(p.stored(n), (501 * J as u128, 1000 * J as u128));
    p.disconnect(a, b);
    assert_eq!(p.charge(acc), 501 * J);
    assert_eq!(p.remove_member(acc), 501 * J);
    p.remove_member(m);
    assert!(p.networks().collect::<Vec<_>>().iter().all(|&n| p.demand(n) == [0; 3]));
}

#[test]
fn bad_inputs_are_clamped() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let m = consumer(&mut p, a, P, -5.0);
    p.set_draw(m, f64::NAN);
    assert_eq!(p.demand(p.network_of(a))[0], 0);
    p.set_draw(m, 1e300);
    assert_eq!(p.demand(p.network_of(a))[0], MAX_RATE_UJ);
}

#[test]
fn corrupt_snapshots_fail_cleanly() {
    let mut p = Power::new();
    let [a, b, c] = poles(&mut p);
    p.connect(a, b);
    let m = consumer(&mut p, a, P, 10.0);
    p.attach(m, c);
    accumulator(&mut p, b, 5.0);
    generator(&mut p, c, 3, 4.0);
    p.tick(&[]);
    let mut w = Writer::default();
    p.save(&mut w);
    let back = Power::load(&mut Reader::new(&w.buf)).unwrap();
    assert_eq!(hash(&back), hash(&p));
    for cut in 0..w.buf.len() {
        assert!(Power::load(&mut Reader::new(&w.buf[..cut])).is_err());
    }
    // Any single flipped bit must load or be refused, never panic.
    for bit in 0..w.buf.len() * 8 {
        let mut bytes = w.buf.clone();
        bytes[bit / 8] ^= 1 << (bit % 8);
        if let Ok(q) = Power::load(&mut Reader::new(&bytes)) {
            q.member_clock(m);
        }
    }
}

#[test]
fn moved_lists_equal_clocks_too() {
    let mut p = Power::new();
    p.set_track_moved(true);
    let [a, b] = poles(&mut p);
    let m = consumer(&mut p, a, P, 1.0);
    let g = generator(&mut p, a, 0, 1.0);
    assert_eq!(p.drain_moved().collect::<Vec<_>>(), [m]); // not the generator
    p.tick(&[]);
    // Both clocks read 1 tick, so there is a move but no jump.
    p.detach(m, a);
    p.attach(m, b);
    assert_eq!(p.drain_rehomed().len(), 0);
    assert_eq!(p.drain_moved().collect::<Vec<_>>(), [m, m]);
    assert_eq!(p.drain_moved().len(), 0);
    // The network with `g` and `m` side by side: a second pole changes nothing.
    p.connect(a, b);
    p.drain_moved();
    p.attach(m, a);
    p.attach(g, b);
    assert_eq!(p.drain_moved().len(), 0);
    p.detach(m, a);
    p.detach(m, b);
    assert_eq!(p.drain_moved().len(), 1);
    p.attach(m, a);
    p.remove_member(m);
    assert_eq!(p.drain_moved().len(), 0);
}

#[test]
fn set_charge_detached_and_pooled() {
    let mut p = Power::new();
    let [a, b] = poles(&mut p);
    let n = p.network_of(a);
    let m: Vec<_> = [7 * J + 1, 900 * J, 2000 * J]
        .map(|q| {
            let m = p.add_accumulator(1000.0, 10.0, 20.0, 1.0);
            p.set_charge(m, q);
            m
        })
        .into();
    assert_eq!([m[0], m[1], m[2]].map(|m| p.charge(m)), [7 * J + 1, 900 * J, 1000 * J]);
    m.iter().for_each(|&m| assert!(p.attach(m, a)));
    assert_eq!(p.stored(n).0, (1907 * J + 1) as u128);
    // Attached: the pool changes by the difference to the average.
    let before = p.stored(n).0;
    let own = p.charge(m[0]) as u128;
    p.set_charge(m[0], 5 * J);
    assert_eq!(p.stored(n).0, before - own + 5 * J as u128);
    // In two networks, alone in both pools: exact.
    let two = accumulator(&mut p, a, 0.0);
    p.attach(two, b);
    p.set_charge(two, 333 * J + 1);
    assert_eq!(p.charge(two), 333 * J + 1);
    // A resting network notices.
    let [c] = poles(&mut p);
    let nc = p.network_of(c);
    consumer(&mut p, c, P, 10.0);
    let acc = accumulator(&mut p, c, 0.0);
    p.tick(&[]);
    p.tick(&[]);
    assert_eq!(p.satisfaction(nc, P), 0);
    p.set_charge(acc, 10 * J);
    p.tick(&[]);
    assert_eq!((p.satisfaction(nc, P), p.charge(acc)), (ONE, 0));
}

#[test]
fn integer_draw_is_exact() {
    let mut p = Power::new();
    let [a] = poles(&mut p);
    let n = p.network_of(a);
    let m = consumer(&mut p, a, P, 1.0);
    p.set_draw_uj(m, 1_234_567);
    assert_eq!(p.demand(n)[0], 1_234_567);
    p.set_draw_uj(m, u64::MAX);
    assert_eq!(p.demand(n)[0], MAX_RATE_UJ);
}

#[test]
fn moved_is_not_tracked_by_default() {
    let play = |p: &mut Power| {
        let [a, b, c] = poles(p);
        for x in [a, b, c] {
            consumer(p, x, P, 1.0);
        }
        p.connect(a, b);
        p.connect(b, c);
        p.tick(&[]);
        p.disconnect(a, b);
        p.connect(a, b);
        p.remove_pole(b);
    };
    let reload = |p: &Power| {
        let mut w = Writer::default();
        p.save(&mut w);
        Power::load(&mut Reader::new(&w.buf)).unwrap()
    };
    let mut p = Power::new();
    play(&mut p);
    assert_eq!(p.drain_moved().len(), 0);
    // The setting survives a snapshot, and turning it off empties the queue.
    p.set_track_moved(true);
    let mut p = reload(&p);
    play(&mut p);
    let mut q = reload(&p);
    let queued: Vec<_> = p.drain_moved().collect();
    assert!(!queued.is_empty());
    assert_eq!(q.drain_moved().collect::<Vec<_>>(), queued);
    play(&mut q);
    q.set_track_moved(false);
    assert_eq!(q.drain_moved().len(), 0);
    play(&mut q);
    assert_eq!(q.drain_moved().len(), 0);
}

/// Every pole starts a network, so a grid leaves many ended ones behind.
#[test]
fn only_networks_in_use_are_listed() {
    let (mut p, mut rng) = (Power::new(), Rng::new(4));
    let mut all: Vec<PoleId> = (0..300).map(|_| p.add_pole(S)).collect();
    for t in 0..3000 {
        let any = |rng: &mut Rng, n: usize| rng.below(n as u32) as usize;
        let (a, b) = (any(&mut rng, all.len()), any(&mut rng, all.len()));
        match rng.below(20) {
            0 => p.remove_pole(all.swap_remove(a)),
            1 => all.push(p.add_pole(S)),
            2..=6 if a != b => {
                p.disconnect(all[a], all[b]);
            }
            _ if a != b => {
                p.connect(all[a], all[b]);
            }
            _ => {}
        }
        if t % 100 == 0 {
            let mut w = Writer::default();
            p.save(&mut w);
            p = Power::load(&mut Reader::new(&w.buf)).unwrap();
        }
        let mut there: Vec<u32> = all.iter().map(|&q| p.network_of(q).0).collect();
        there.sort_unstable();
        there.dedup();
        assert_eq!(p.networks().map(|n| n.0).collect::<Vec<_>>(), there, "step {t}");
    }
}
