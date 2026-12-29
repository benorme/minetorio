//! Behaviour of single features, with invented fluids and numbers.

use tp_base::{FluidId, Hasher64, Reader, Rng, Snapshot, StateHash, Writer};
use tp_fluid::*;

const BRINE: FluidId = FluidId(3);
const SYRUP: FluidId = FluidId(5);

fn spec(capacity: u64) -> NodeSpec {
    NodeSpec { capacity, filter: FluidId::NONE, tiles: [0, 0, 1, 1], max_extent: 50 }
}

fn pump(rate: u64) -> PumpSpec {
    PumpSpec { rate, filter: FluidId::NONE, sizes: [0; 2] }
}

fn line(f: &mut Fluids, n: usize, capacity: u64) -> Vec<NodeId> {
    let v: Vec<NodeId> = (0..n).map(|_| f.add_node(spec(capacity))).collect();
    v.windows(2).for_each(|p| f.connect(p[0], p[1]).unwrap());
    v
}

fn amount(f: &Fluids, n: NodeId) -> u64 {
    f.info(f.segment(n)).amount
}

#[test]
fn a_segment_is_one_volume() {
    let mut f = Fluids::new();
    let v = line(&mut f, 5, 40);
    let (a, b) = (f.add_tap(v[0], 1), f.add_tap(v[4], 2));
    assert_eq!(f.put(a, BRINE, 500, 1000), 200);
    assert_eq!(f.take(b, 150), Parcel { fluid: BRINE, amount: 150, temp: 1000 });
    assert_eq!(f.node_fill(v[2]), 65536 / 4);
    assert_eq!(f.node_amount(v[2]), 10);
    assert_eq!(f.put(a, SYRUP, 1, 0), 0);
    assert_eq!(f.take(b, 999).amount, 50);
    assert_eq!(f.info(f.segment(v[0])).fluid, FluidId::NONE);
    assert_eq!(f.put(a, SYRUP, 1, 0), 1);
}

#[test]
fn flushing_empties_a_node_or_all_that_is_joined() {
    let mut f = Fluids::new();
    let v = line(&mut f, 4, 40);
    let tap = f.add_tap(v[0], 7);
    f.set_filter(v[3], BRINE).unwrap();
    f.watch(v[2], Some(9));
    assert_eq!(f.flush(v[1], true), Parcel::default());
    assert_eq!(f.put(tap, BRINE, 160, 1000), 160);
    assert!(f.wait_put(tap, BRINE, 30));
    f.drain_changed(|_| {});
    f.drain_woken().for_each(drop);

    assert_eq!(f.flush(v[1], false), Parcel { fluid: BRINE, amount: 40, temp: 1000 });
    assert_eq!((amount(&f, v[0]), f.node_amount(v[1])), (120, 30), "the rest spreads out");
    assert_eq!(f.drain_woken().collect::<Vec<_>>(), [7], "whoever waits for room hears of it");
    let mut told = vec![];
    f.drain_changed(|t| told.push(t));
    assert_eq!(told, [9]);

    assert_eq!(f.flush(v[1], true).amount, 120);
    let s = f.info(f.segment(v[0]));
    assert_eq!((s.fluid, s.amount, s.filter), (FluidId::NONE, 0, BRINE));
    // Nothing can be taken from one that is too long, but thrown away it can be.
    let long = f.add_node(NodeSpec { tiles: [0, 0, 60, 1], ..spec(40) });
    let tap = f.add_tap(long, 8);
    f.set_contents(f.segment(long), SYRUP, 25, 0);
    assert!(f.over_extent(f.segment(long)));
    assert_eq!((f.take(tap, 25).amount, f.flush(long, false).amount), (0, 25));
}

#[test]
fn mixing_fluids_is_refused() {
    let mut f = Fluids::new();
    let (a, b, c) = (f.add_node(spec(40)), f.add_node(spec(40)), f.add_node(spec(40)));
    f.set_contents(f.segment(a), BRINE, 5, 0);
    f.set_contents(f.segment(b), SYRUP, 5, 0);
    assert_eq!(f.connect(a, b), Err(ConnectError::Fluids(BRINE, SYRUP)));
    assert_eq!(f.can_join(FluidId::NONE, &[a, c, b]), Err(ConnectError::Fluids(BRINE, SYRUP)));
    assert_eq!(f.can_join(SYRUP, &[a]), Err(ConnectError::Filtered { filter: SYRUP, fluid: BRINE }));
    f.set_filter(c, SYRUP).unwrap();
    assert_eq!(f.connect(a, c), Err(ConnectError::Filtered { filter: SYRUP, fluid: BRINE }));
    assert_eq!(f.connect(b, c), Ok(()));
    assert_eq!(f.connect(c, b), Err(ConnectError::AlreadyConnected));
    assert_eq!(f.connect(c, c), Err(ConnectError::SameNode));
    assert_eq!(f.set_filter(b, BRINE), Err(ConnectError::Filters(SYRUP, BRINE)));
}

#[test]
fn a_cut_divides_by_capacity() {
    let mut f = Fluids::new();
    let v: Vec<NodeId> = [10, 20, 30].map(|c| f.add_node(spec(c))).into();
    f.connect(v[0], v[1]).unwrap();
    f.connect(v[1], v[2]).unwrap();
    f.set_contents(f.segment(v[0]), BRINE, 31, 700);
    // Shares are 15.5 and 15.5; the odd one goes to the lower node's piece.
    f.disconnect(v[1], v[2]);
    assert_eq!((amount(&f, v[0]), amount(&f, v[2])), (16, 15));
    assert_eq!(f.info(f.segment(v[2])).temp, 700);
    // A removed node takes its share, rounded down, with it.
    assert_eq!(f.remove_node(v[1]), Parcel { fluid: BRINE, amount: 10, temp: 700 });
    assert_eq!(amount(&f, v[0]), 6);
    assert_eq!(f.remove_node(v[0]).amount, 6);
}

#[test]
fn temperature_is_exact_and_order_free() {
    let mut rng = Rng::new(4);
    for _ in 0..200 {
        let parts: Vec<(u64, i32)> =
            (0..6).map(|_| (1 + rng.below(1 << 20) as u64, rng.below(90_000) as i32 - 30_000)).collect();
        let total: i128 = parts.iter().map(|p| p.0 as i128 * p.1 as i128).sum();
        let sum: u64 = parts.iter().map(|p| p.0).sum();
        let mix = |order: &[usize]| {
            let mut f = Fluids::new();
            let n = f.add_node(spec(1 << 30));
            let t = f.add_tap(n, 0);
            for &i in order {
                assert_eq!(f.put(t, BRINE, parts[i].0, parts[i].1), parts[i].0);
            }
            let mut w = Writer::default();
            f.save(&mut w);
            (f.info(f.segment(n)).temp, w.buf)
        };
        let a = mix(&[0, 1, 2, 3, 4, 5]);
        assert_eq!(a, mix(&[5, 2, 0, 4, 1, 3]));
        assert_eq!(a.0 as i128, total.div_euclid(sum as i128));
    }
}

#[test]
fn a_flushed_tank_reaches_the_new_temperature() {
    // Slow inflow into a big volume must not stall on rounding.
    for (from, to) in [(1500, 9000), (9000, 1500)] {
        let mut f = Fluids::new();
        let n = f.add_node(spec(20_000 * UNIT));
        f.set_contents(f.segment(n), BRINE, 19_999 * UNIT, from);
        f.add_source(n, BRINE, to, UNIT / 2, 0);
        f.add_sink(n, UNIT / 2, 0);
        for _ in 0..1_200_000 {
            f.tick(|_| CLOCK_ONE);
        }
        assert!((f.info(f.segment(n)).temp - to).abs() <= 1, "{:?}", f.info(f.segment(n)));
    }
}

#[test]
fn waiters_wake_only_when_satisfied() {
    let mut f = Fluids::new();
    let v = line(&mut f, 2, 50);
    let (a, b, c) = (f.add_tap(v[0], 10), f.add_tap(v[1], 11), f.add_tap(v[1], 12));
    assert!(f.wait_take(a, BRINE, 30));
    assert!(f.wait_take(b, BRINE, 20));
    f.put(c, BRINE, 19, 0);
    assert_eq!(f.drain_woken().count(), 0);
    f.put(c, BRINE, 1, 0);
    assert_eq!(f.drain_woken().collect::<Vec<_>>(), [11]);
    f.put(c, BRINE, 80, 0);
    assert_eq!(f.drain_woken().collect::<Vec<_>>(), [10]);
    assert!(!f.wait_take(a, BRINE, 100));
    assert!(f.wait_put(a, BRINE, 5));
    // Another fluid must wait for the segment to empty.
    assert!(f.wait_put(b, SYRUP, 1));
    f.take(c, 99);
    assert_eq!(f.drain_woken().collect::<Vec<_>>(), [10]);
    f.take(c, 1);
    assert_eq!(f.drain_woken().collect::<Vec<_>>(), [11]);
    // Topology changes wake everyone, in waiting order.
    assert!(f.wait_take(b, BRINE, 1));
    assert!(f.wait_take(a, BRINE, 1));
    f.remove_node(v[0]);
    assert_eq!(f.drain_woken().collect::<Vec<_>>(), [11, 10]);
    assert_eq!(f.tap_segment(a), None);
    assert_eq!(f.put(a, BRINE, 1, 0), 0);
}

#[test]
fn pumps_follow_their_clock() {
    let mut f = Fluids::new();
    let (a, b) = (f.add_node(spec(1 << 30)), f.add_node(spec(1 << 30)));
    f.set_contents(f.segment(a), BRINE, 1 << 30, 0);
    let p = f.add_pump(a, b, pump(100), 9);
    for _ in 0..30 {
        f.tick(|token| {
            assert_eq!(token, 9);
            CLOCK_ONE / 8
        });
    }
    // An eighth of 100, thirty times, with no rounding loss.
    assert_eq!(amount(&f, b), 375);
    f.tick(|_| 0);
    assert_eq!((f.pump_moved(p), f.active()), (0, 1));
    // Its own box counts towards the pipe it draws from, or the one it fills.
    let (full, room) = (amount(&f, a), (1 << 30) - amount(&f, b));
    for (sizes, level) in [([1 << 20, 0], full), ([0, 1 << 20], room)] {
        f.set_contents(f.segment(a), BRINE, full, 0);
        f.set_contents(f.segment(b), BRINE, (1 << 30) - room, 0);
        f.set_pump(p, PumpSpec { sizes, ..pump(1 << 30) });
        f.tick(|_| CLOCK_ONE);
        assert_eq!(f.pump_moved(p), (level * 4 / 5) >> 10);
    }
}

#[test]
fn an_overlong_segment_stops() {
    let mut f = Fluids::new();
    let at = |x: i32| NodeSpec { tiles: [x, 0, x + 1, 1], max_extent: 10, ..spec(40) };
    let (a, b, c) = (f.add_node(at(0)), f.add_node(at(9)), f.add_node(at(10)));
    let t = f.add_tap(a, 0);
    f.connect(a, b).unwrap();
    assert_eq!(f.put(t, BRINE, 5, 0), 5);
    f.connect(b, c).unwrap();
    let i = f.info(f.segment(a));
    assert_eq!((i.extent, i.max_extent, i.over_extent()), (11, 10, true));
    assert_eq!((f.put(t, BRINE, 5, 0), f.take(t, 5).amount), (0, 0));
    assert!(f.wait_take(t, BRINE, 1));
    f.disconnect(b, c);
    assert_eq!(f.drain_woken().count(), 1);
    assert!(!f.over_extent(f.segment(a)));
    assert!(f.take(t, 5).amount > 0);
}

#[test]
fn results_do_not_depend_on_node_order() {
    // The same plant, with its nodes added in several orders.
    let build = |order: &[usize]| {
        let mut f = Fluids::new();
        let mut n = [NodeId::NONE; 12];
        for &i in order {
            n[i] = f.add_node(spec(700 + 90 * i as u64));
        }
        for c in n.chunks(4) {
            c.windows(2).for_each(|p| f.connect(p[0], p[1]).unwrap());
        }
        f.add_source(n[0], BRINE, 1500, 130, 0);
        f.add_source(n[3], BRINE, 8000, 70, 1);
        f.add_pump(n[1], n[4], pump(150), 0);
        f.add_pump(n[2], n[8], pump(110), 1);
        f.add_pump(n[6], n[11], pump(45), 2);
        f.add_sink(n[9], 60, 2);
        let mut log = Vec::new();
        for _ in 0..500 {
            f.tick(|p| CLOCK_ONE / (1 + p as u64));
            log.extend([n[0], n[4], n[8]].map(|x| f.info(f.segment(x))).map(|i| (i.amount, i.temp)));
        }
        log
    };
    let a = build(&[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]);
    assert_eq!(a, build(&[11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0]));
    assert_eq!(a, build(&[5, 0, 11, 3, 8, 1, 6, 10, 2, 7, 4, 9]));
}

#[test]
fn an_idle_network_does_no_work() {
    let mut f = Fluids::new();
    let mut lines = Vec::new();
    for _ in 0..1000 {
        lines.push(line(&mut f, 100, 10 * UNIT));
    }
    f.add_source(lines[0][0], BRINE, 0, 700 * UNIT, 0);
    for p in lines.windows(2) {
        f.add_pump(p[0][99], p[1][0], pump(600 * UNIT), 0);
    }
    f.add_sink(lines[999][50], 0, 0);
    let mut ticks = 0;
    while f.active() > 0 {
        f.tick(|_| CLOCK_ONE);
        ticks += 1;
        assert!(ticks < 20_000);
    }
    assert!(lines.iter().all(|l| f.node_fill(l[7]) == 65536));
    f.tick(|_| panic!("asked for a clock"));
    assert_eq!(f.work(), Work::default());
    assert!(f.flow_reports().is_empty());
    // One draw at the end wakes the chain back to the source.
    let t = f.add_tap(lines[999][0], 0);
    f.take(t, UNIT);
    assert_eq!(f.active(), 1);
    while f.active() > 0 {
        f.tick(|_| CLOCK_ONE);
    }
    assert_eq!(f.node_fill(lines[0][0]), 65536);
}

#[test]
fn damaged_snapshots_are_errors_not_panics() {
    let mut f = Fluids::new();
    let v = line(&mut f, 6, 90);
    let far = f.add_node(spec(50));
    f.add_pump(v[2], far, pump(7), 1);
    f.add_source(v[0], BRINE, 100, 9, 2);
    f.add_sink(far, 1, 3);
    let t = f.add_tap(far, 4);
    f.wait_take(t, BRINE, 40);
    f.remove_node(v[4]);
    for _ in 0..3 {
        f.tick(|_| CLOCK_ONE);
    }
    let mut w = Writer::default();
    f.save(&mut w);
    for cut in 0..w.buf.len() {
        assert!(Fluids::load(&mut Reader::new(&w.buf[..cut])).is_err());
    }
    let mut rng = Rng::new(8);
    for _ in 0..20_000 {
        let mut bad = w.buf.clone();
        let at = rng.below(bad.len() as u32) as usize;
        bad[at] ^= 1 << rng.below(8);
        if let Ok(mut f) = Fluids::load(&mut Reader::new(&bad)) {
            let mut h = Hasher64::default();
            f.state_hash(&mut h);
            f.tick(|_| CLOCK_ONE);
        }
    }
}

#[test]
fn pumps_tell_when_they_start_and_stop() {
    let mut f = Fluids::new();
    let node = |f: &mut Fluids| f.add_node(NodeSpec { capacity: 100, filter: FluidId::NONE, tiles: [0, 0, 1, 1], max_extent: 9 });
    let (a, b) = (node(&mut f), node(&mut f));
    f.add_pump(a, b, PumpSpec { rate: 30, filter: FluidId::NONE, sizes: [0; 2] }, 7);
    let mut log = vec![];
    let run = |f: &mut Fluids, log: &mut Vec<_>| {
        for _ in 0..6 {
            f.tick(|_| CLOCK_ONE);
            log.extend_from_slice(f.pump_changes());
        }
    };
    run(&mut f, &mut log);
    let tap = f.add_tap(a, 0);
    f.put(tap, FluidId(1), 60, 0);
    run(&mut f, &mut log);
    assert_eq!(log, [(7, false), (7, true), (7, false)]);
    assert_eq!(f.links(a).count(), 0);
}

#[test]
fn watched_nodes_hear_of_every_change_once() {
    let mut f = Fluids::new();
    let v = line(&mut f, 4, 100);
    let tap = f.add_tap(v[0], 0);
    f.watch(v[3], Some(9));
    let told = |f: &mut Fluids| {
        // What is noted survives a save.
        let mut w = Writer::default();
        f.save(&mut w);
        *f = Fluids::load(&mut Reader::new(&w.buf)).unwrap();
        let mut t = vec![];
        f.drain_changed(|x| t.push(x));
        t
    };
    assert_eq!(told(&mut f), []);
    f.put(tap, BRINE, 30, 0);
    f.take(tap, 10);
    assert_eq!(told(&mut f), [9]);
    assert_eq!(told(&mut f), []);
    // The far piece keeps its watcher through a split and a merge.
    f.disconnect(v[1], v[2]);
    assert_eq!(told(&mut f), [9]);
    f.put(tap, BRINE, 5, 0);
    assert_eq!(told(&mut f), []);
    f.connect(v[1], v[2]).unwrap();
    assert_eq!(told(&mut f), [9]);
    f.watch(v[3], None);
    f.put(tap, BRINE, 5, 0);
    assert_eq!(told(&mut f), []);
}

/// The short answer for machines that work every tick says the same as the
/// long one, also after a cut, and for a segment that is too long.
#[test]
fn a_level_is_the_state_of_the_segment() {
    let mut f = Fluids::new();
    let v: Vec<NodeId> = (0..60).map(|x| f.add_node(NodeSpec { tiles: [x, 0, x + 1, 1], ..spec(40) })).collect();
    v.windows(2).for_each(|p| f.connect(p[0], p[1]).unwrap());
    let (a, b) = (f.add_tap(v[0], 1), f.add_tap(v[30], 2));
    let same = |f: &Fluids, t: TapId| {
        let (l, i) = (f.level(t).unwrap(), f.info(f.tap_segment(t).unwrap()));
        assert_eq!((l.fluid, l.filter, l.amount, l.capacity, l.temp), (i.fluid, i.filter, i.amount, i.capacity, i.temp));
        assert_eq!((Some(l.seg), l.blocked), (f.tap_segment(t), i.over_extent()));
        l.blocked
    };
    assert!(same(&f, a));
    f.remove_node(v[59]);
    f.remove_node(v[45]);
    assert!(!same(&f, a) && !same(&f, b));
    assert_eq!(f.put(a, BRINE, 500, 1000), 500);
    f.remove_node(v[44]);
    f.remove_node(v[20]);
    assert!(!same(&f, a) && !same(&f, b));
    f.remove_node(v[0]);
    assert_eq!(f.level(a), None);
}

/// Too little for all: it is divided to the last unit by what passes through
/// each, and in every tick the one built last is served first. Standing first in
/// the list of waiters is no advantage.
#[test]
fn what_is_short_is_shared_out() {
    const U: u64 = 1 << 16;
    let run = |order: [usize; 4]| {
        let mut f = Fluids::new();
        let v = line(&mut f, 5, 200 * U);
        let sizes = [400, 100, 100, 57];
        let taps: Vec<TapId> = (0..4).map(|k| f.add_tap(v[k + 1], k as u32)).collect();
        let fill = f.add_tap(v[0], 9);
        assert_eq!(f.put(fill, BRINE, 100 * U + 1, 0), 100 * U + 1);
        for k in order {
            f.set_stock(taps[k], Stock { size: sizes[k] * U, fluid: BRINE, gives: false, ..Stock::default() });
            f.share_take(taps[k], BRINE, 390 * U);
            assert!(f.is_sharing(taps[k]));
        }
        let mut got = [0; 4];
        let mut ticks = 0;
        // It has stood there for a while.
        for now in 1000..1016 {
            f.share(now);
            f.given().iter().for_each(|g| got[g.token as usize] += g.amount);
            ticks += !f.given().is_empty() as u32;
        }
        assert_eq!((ticks, amount(&f, v[0])), (1, 0), "all of it in the one round, and then nothing runs");
        got
    };
    let got = run([0, 1, 2, 3]);
    assert_eq!(got.iter().sum::<u64>(), 100 * U + 1);
    // In a tick 0.8 of its size of a full pipe passes through each opening, here
    // of one that holds 1,000. The last stands at the end and has one, the others
    // two. Each finds what those before it have left.
    let (mut rest, mut parts) = (1.0, [0.0; 4]);
    for (k, passes) in [(3, 0.0456), (2, 0.16), (1, 0.16), (0, 0.64)] {
        parts[k] = passes * rest;
        rest *= 1.0 - passes;
    }
    for (g, part) in got.iter().zip(parts) {
        let want = 100.0 * U as f64 * part / parts.iter().sum::<f64>();
        // Of the last little a tenth passes, however low the pipe is.
        assert!((*g as f64 - want).abs() < 0.3 * U as f64, "{got:?}, wanted {want}");
    }
    for order in [[3, 2, 1, 0], [2, 0, 3, 1], [1, 3, 0, 2]] {
        assert_eq!(run(order), got);
    }
}

/// Of a little that comes into an empty pipe, a machine that has not asked for
/// long gets no more than one that waits: nothing passed while there was
/// nothing. It joins them. Recorded on 104 machines on one pipe that a burst of
/// 90 came into: it went down by about 11 a tick, a tenth of a unit for each.
#[test]
fn a_burst_into_an_empty_pipe_is_not_for_the_first_to_ask() {
    const U: u64 = 1 << 16;
    let mut f = Fluids::new();
    let v = line(&mut f, 12, 4_000 * U);
    let taps: Vec<TapId> = (0..12).map(|k| f.add_tap(v[k], k as u32)).collect();
    for k in 1..12 {
        f.set_stock(taps[k], Stock { size: 80 * U, fluid: BRINE, gives: false, ..Stock::default() });
    }
    for k in 2..12 {
        f.share_take(taps[k], BRINE, 20 * U);
    }
    let mut got = [0; 12];
    for now in 1..=200 {
        f.share(now);
        f.given().iter().for_each(|g| got[g.token as usize] += g.amount);
        match now {
            100 => assert_eq!(f.put(taps[0], BRINE, 9 * U, 0), 9 * U),
            // Three ticks later one asks that last did so long ago.
            103 => {
                assert_eq!(f.draw(taps[1], BRINE, 40 * U, 100), 0);
                f.share_take(taps[1], BRINE, 40 * U);
            }
            _ => {}
        }
    }
    assert_eq!(got.iter().sum::<u64>(), 9 * U);
    // A tenth in a tick through each opening, four ticks long; then what is left
    // is not enough for all. The one at the end of the pipe has one opening, the
    // others two.
    assert_eq!(got[1], got[2]);
    for (g, openings) in got[1..].iter().zip([2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1]) {
        assert!((4 * openings * U / 10 - 4..=5 * openings * U / 10 + 4).contains(g), "{got:?}");
    }
}

/// Recorded: three plants with room for 120 each on one pipe, which gets 20
/// units each second, less than half of what they use. In ten minutes the one
/// built last made 4,243 of another fluid, then 3,944 and 3,675 with 14 pipes,
/// and 4,064, 3,944 and 3,855 with 34.
#[test]
fn the_one_built_last_is_served_first() {
    const U: u64 = 1 << 16;
    for (pipes, made) in [(14, [3675.0, 3944.0, 4243.0]), (34, [3855.0, 3944.0, 4064.0])] {
        let mut f = Fluids::new();
        let v = line(&mut f, pipes, 100 * U);
        let fill = f.add_tap(v[0], 9);
        // Each has one opening, so it stands beside the pipe.
        let taps = [1, 2, 3].map(|k| {
            let side = f.add_node(spec(1));
            f.connect(side, v[k * 3]).unwrap();
            f.add_tap(side, k as u32 - 1)
        });
        for t in taps {
            f.set_stock(t, Stock { size: 120 * U, fluid: BRINE, gives: false, ..Stock::default() });
            f.share_take(t, BRINE, 1_000_000 * U);
        }
        let mut got = [0; 3];
        for now in 1..=36_000 {
            if now % 60 == 0 {
                f.put(fill, BRINE, 20 * U, 0);
            }
            f.share(now);
            f.given().iter().for_each(|g| got[g.token as usize] += g.amount);
        }
        let (all, total) = (got.iter().sum::<u64>() as f64, made.iter().sum::<f64>());
        for (g, made) in got.iter().zip(made) {
            let (ours, game) = (*g as f64 / all, made / total);
            assert!((ours / game - 1.0).abs() < 0.01, "{pipes} pipes: {ours} of all, in the game {game}");
        }
    }
}

/// A box with two openings on pipes of their own, each `capacity` units big.
fn forked(f: &mut Fluids, capacity: u64, stock: Stock) -> ([NodeId; 2], [TapId; 2]) {
    let pipes = [0, 1].map(|_| line(f, 2, capacity / 2));
    let taps = [0, 1].map(|k| f.add_tap(pipes[k][1], 7));
    f.set_stock(taps[0], Stock { twin: taps[1], ..stock });
    f.set_stock(taps[1], Stock { twin: taps[0], ..stock });
    ([pipes[0][0], pipes[1][0]], taps)
}

/// Recorded on a chemical plant between two pipes of one fluid: it draws from
/// both, and nothing passes from one to the other.
#[test]
fn a_box_draws_through_all_its_openings() {
    const U: u64 = 1 << 16;
    let mut f = Fluids::new();
    let stock = Stock { size: 100 * U, fluid: BRINE, gives: false, ..Stock::default() };
    let (ends, taps) = forked(&mut f, 1_000 * U, stock);
    f.share(1_000);
    let fill = ends.map(|n| f.add_tap(n, 9));
    f.put(fill[0], BRINE, 900 * U, 0);
    f.put(fill[1], BRINE, 300 * U, 0);
    // In one tick 72 could pass on the one side, 24 on the other.
    assert_eq!(f.draw(taps[1], BRINE, 48 * U, 1), 48 * U);
    assert_eq!(ends.map(|n| f.info(f.segment(n)).amount / U), [864, 288]);
    // No more than what passes.
    assert_eq!(f.draw(taps[0], BRINE, 900 * U, 1) / U, 92);
    // Another fluid in one of the pipes stays there.
    f.set_contents(f.segment(ends[1]), SYRUP, 500 * U, 0);
    let before = f.info(f.segment(ends[0])).amount;
    let got = f.draw(taps[1], BRINE, 10 * U, 1);
    assert_eq!((got, before - f.info(f.segment(ends[0])).amount), (10 * U, 10 * U));
    assert_eq!(f.info(f.segment(ends[1])).amount, 500 * U);
}

/// What it makes leaves through both, and a full pipe on one side does not
/// hold it up.
#[test]
fn a_box_empties_through_all_its_openings() {
    const U: u64 = 1 << 16;
    let mut f = Fluids::new();
    let (ends, taps) = forked(&mut f, 100 * U, Stock { size: 100 * U, fluid: BRINE, gives: true, ..Stock::default() });
    f.share(1_000);
    assert_eq!(f.push(taps[0], BRINE, 40 * U, 0, 100), 40 * U);
    assert_eq!(ends.map(|n| f.info(f.segment(n)).amount / U), [20, 20]);
    f.set_contents(f.segment(ends[0]), BRINE, 100 * U, 0);
    assert_eq!(f.push(taps[0], BRINE, 30 * U, 0, 100), 30 * U);
    assert_eq!(ends.map(|n| f.info(f.segment(n)).amount / U), [100, 50]);
}

/// It waits at both pipes at once, gets what it asked for and not that much
/// from each, and is told once.
#[test]
fn a_box_waits_at_all_its_openings_for_one_amount() {
    const U: u64 = 1 << 16;
    for lone in [false, true] {
        let mut f = Fluids::new();
        let (ends, taps) = forked(&mut f, 1_000 * U, Stock { size: 100 * U, fluid: BRINE, gives: false, ..Stock::default() });
        f.share(1_000);
        f.share_take(taps[0], BRINE, 30 * U);
        assert!(taps.iter().all(|&t| f.is_sharing(t)));
        let fill = ends.map(|n| f.add_tap(n, 9));
        f.put(fill[1], BRINE, 200 * U, 0);
        if !lone {
            f.put(fill[0], BRINE, 200 * U, 0);
        }
        let (mut got, mut woken) = (0, vec![]);
        for now in 1_001..1_100 {
            f.share(now);
            got += f.given().iter().map(|g| g.amount).sum::<u64>();
            woken.extend(f.drain_woken());
        }
        assert_eq!((got, woken), (30 * U, vec![7]));
        let left: u64 = ends.iter().map(|&n| f.info(f.segment(n)).amount).sum();
        assert_eq!(left, if lone { 170 } else { 370 } * U);
        assert!(!taps.iter().any(|&t| f.is_sharing(t)));
    }
}
