//! Classic layouts, run for a long time. Trains must keep arriving and never
//! touch.

mod common;

use common::*;
use tp_rail::*;

struct Run {
    arrivals: Vec<u32>,
}

/// Runs a layout, checking on the way that nothing overlaps or overruns and
/// that no stop is over its limit.
fn run(y: &mut Yard, trains: &[TrainId], stops: &[StopId], ticks: u32) -> Run {
    let mut arrivals = vec![0; trains.len()];
    for _ in 0..ticks {
        y.rail.tick(&NoQuery);
        for e in y.rail.events() {
            match e {
                Event::Arrived { train, .. } => arrivals[trains.iter().position(|t| t == train).unwrap()] += 1,
                Event::Overlap { .. } | Event::Overrun { .. } => panic!("{e:?} at {}", y.rail.now()),
                _ => {}
            }
        }
        y.rail.clear_events();
        for &s in stops {
            assert!(y.rail.stop_trains(s).count() as u64 <= y.rail.stop_spec(s).unwrap().limit as u64);
        }
    }
    println!("arrivals {arrivals:?}");
    Run { arrivals }
}

fn put(y: &mut Yard, piece: PieceId, tile: u32, cars: &[Carriage], names: &[u32], first: u32) -> TrainId {
    let t = y.rail.add_train(cars, TrackPos { piece, dir: 0, offset: tile * TILE }, &[]).unwrap();
    y.rail.set_schedule(t, timed(names, 60), first).unwrap();
    t
}

/// Two platforms at either end of a single track with one passing loop. The
/// loop is held by chain signals until the platform beyond is free.
#[test]
fn passing_loop_does_not_deadlock() {
    let mut y = Yard::new();
    // Platforms west, throat, single track, loop, single track, throat, east.
    let (w1, w2) = (y.joint(0, -4), y.joint(0, 4));
    let (w1e, w2e) = (y.joint(60, -4), y.joint(60, 4));
    let wt = y.joint(80, 0);
    let lw = y.joint(200, 0);
    let (up0, dn0, up1, dn1) = (y.joint(220, -4), y.joint(220, 4), y.joint(300, -4), y.joint(300, 4));
    let le = y.joint(320, 0);
    let et = y.joint(440, 0);
    let (e1w, e2w) = (y.joint(460, -4), y.joint(460, 4));
    let (e1, e2) = (y.joint(520, -4), y.joint(520, 4));
    let pw = [y.track(w1, w1e), y.track(w2, w2e)];
    let throat_w = [y.track(w1e, wt), y.track(w2e, wt)];
    y.track(wt, lw);
    let up = [y.track(lw, up0), y.track(up0, up1), y.track(up1, le)];
    let dn = [y.track(lw, dn0), y.track(dn0, dn1), y.track(dn1, le)];
    y.track(le, et);
    let throat_e = [y.track(et, e1w), y.track(et, e2w)];
    let pe = [y.track(e1w, e1), y.track(e2w, e2)];
    let mut sig = |p: PieceId, end: u8, kind: SignalKind| y.rail.add_signal(p, end, kind).unwrap();
    use SignalKind::*;
    for k in 0..2 {
        // Out of a platform, only when the way into the loop is free.
        sig(pw[k], 1, Chain);
        sig(pe[k], 0, Chain);
        // Into a platform.
        sig(throat_w[k], 0, Normal);
        sig(throat_e[k], 1, Normal);
    }
    // East-bound trains use the upper track, west-bound ones the lower.
    sig(up[0], 1, Normal);
    sig(up[1], 1, Chain);
    sig(dn[2], 0, Normal);
    sig(dn[1], 0, Chain);
    let mut stops = vec![];
    for k in 0..2 {
        stops.push(y.stop(pw[k], 1, 1, 1));
        stops.push(y.stop(pe[k], 0, 2, 1));
    }
    let cars = consist(2, true);
    let trains = [
        put(&mut y, pw[0], 50, &cars, &[2, 1], 0),
        put(&mut y, pw[1], 50, &cars, &[2, 1], 0),
        put(&mut y, pe[0], 50, &cars, &[1, 2], 0),
    ];
    let r = run(&mut y, &trains, &stops, 60_000);
    assert!(r.arrivals.iter().all(|&n| n > 25), "{:?}", r.arrivals);
}

/// A one-way ring with four arms. Every arm leads to a loop with a stop and
/// back. Chain signals guard the ring, normal ones the ways out.
#[test]
fn roundabout() {
    let mut y = Yard::new();
    let ring_at = [(20, 6), (6, 20), (-6, 20), (-20, 6), (-20, -6), (-6, -20), (6, -20), (20, -6)];
    let ring: Vec<_> = ring_at.iter().map(|&(x, z)| y.joint(x, z)).collect();
    let around: Vec<_> = (0..8).map(|i| y.track(ring[i], ring[(i + 1) % 8])).collect();
    let mut stops = vec![];
    let mut homes = vec![];
    for arm in 0..4 {
        let (off, on) = (ring[arm * 2 + 1], ring[(arm * 2 + 2) % 8]);
        let (sx, sz) = [(1, 1), (-1, 1), (-1, -1), (1, -1)][arm];
        let out = y.joint(sx * 40, sz * 60);
        let far = y.joint(sx * 60, sz * 160);
        let near = y.joint(sx * 90, sz * 100);
        let back = y.joint(sx * 60, sz * 40);
        let leave = y.track(off, out);
        let platform = y.track(out, far);
        let turn = y.track(far, near);
        let home = y.track(near, back);
        y.track(back, on);
        y.rail.add_signal(leave, 1, SignalKind::Normal).unwrap();
        y.rail.add_signal(platform, 1, SignalKind::Normal).unwrap();
        y.rail.add_signal(turn, 1, SignalKind::Normal).unwrap();
        y.rail.add_signal(home, 1, SignalKind::Chain).unwrap();
        stops.push(y.stop(platform, 0, arm as u32, 2));
        homes.push(home);
    }
    // Two chain signals cut the ring in halves that can be used at once.
    y.rail.add_signal(around[7], 1, SignalKind::Chain).unwrap();
    y.rail.add_signal(around[3], 1, SignalKind::Chain).unwrap();
    let trains: Vec<_> = (0..4)
        .map(|i| put(&mut y, homes[i], 45, &consist(2, false), &[0, 2, 1, 3], i as u32))
        .collect();
    let r = run(&mut y, &trains, &stops, 60_000);
    assert!(r.arrivals.iter().all(|&n| n > 20), "{:?}", r.arrivals);
}

/// A circle with a two-platform station fed by a stacker, and more trains than
/// the station takes: the limits keep the rest away.
#[test]
fn stacker_and_limits() {
    let mut y = Yard::new();
    let split = y.joint(0, 0);
    let mid = y.joint(100, 0);
    let join = y.joint(260, 0);
    let mut stops = vec![];
    // Stacker lanes.
    for k in 0..3 {
        let (a, b) = (y.joint(20, 6 * k - 6), y.joint(80, 6 * k - 6));
        let entry = y.track(split, a);
        let lane = y.track(a, b);
        y.track(b, mid);
        y.rail.add_signal(entry, 1, SignalKind::Normal).unwrap();
        y.rail.add_signal(lane, 1, SignalKind::Chain).unwrap();
    }
    for k in 0..2 {
        let (a, b) = (y.joint(120, 6 * k - 3), y.joint(200, 6 * k - 3));
        let entry = y.track(mid, a);
        let platform = y.track(a, b);
        y.track(b, join);
        y.rail.add_signal(entry, 1, SignalKind::Normal).unwrap();
        y.rail.add_signal(platform, 1, SignalKind::Normal).unwrap();
        stops.push(y.stop(platform, 0, 1, 2));
    }
    // Back round through a depot of six parallel lanes, where trains wait
    // without being in anyone's way.
    let (turn, fan) = (y.joint(320, 60), y.joint(260, 120));
    y.track(join, turn);
    let back = y.track(turn, fan);
    y.rail.add_signal(back, 1, SignalKind::Chain).unwrap();
    let gather = y.joint(40, 120);
    let mut depot = vec![];
    for k in 0..6 {
        let (a, b) = (y.joint(230, 105 + 6 * k), y.joint(70, 105 + 6 * k));
        let entry = y.track(fan, a);
        let lane = y.track(a, b);
        y.track(b, gather);
        y.rail.add_signal(entry, 1, SignalKind::Normal).unwrap();
        y.rail.add_signal(lane, 1, SignalKind::Normal).unwrap();
        stops.push(y.stop(lane, 0, 2, 1));
        depot.push(lane);
    }
    let last = y.track(gather, split);
    y.rail.add_signal(last, 1, SignalKind::Chain).unwrap();
    let trains: Vec<_> = (0..6).map(|i| put(&mut y, depot[i], 60, &consist(2, false), &[1, 2], 0)).collect();
    y.rail.tick(&NoQuery);
    let full = trains.iter().filter(|&&t| y.rail.train_state(t) == Some(TrainState::DestinationFull)).count();
    assert_eq!(full, 2);
    let r = run(&mut y, &trains, &stops, 60_000);
    assert!(r.arrivals.iter().all(|&n| n > 20), "{:?}", r.arrivals);
}

/// Trains longer than several blocks on a ring keep their distance.
#[test]
fn long_trains_span_blocks() {
    let mut y = Yard::new();
    let n = 24;
    let joints: Vec<_> = (0..n)
        .map(|i| {
            let (x, z) = if i < 12 { (i * 20, 0) } else { ((23 - i) * 20, 60) };
            y.joint(x, z)
        })
        .collect();
    let ring: Vec<_> = (0..n as usize).map(|i| y.track(joints[i], joints[(i + 1) % n as usize])).collect();
    for &p in &ring {
        y.rail.add_signal(p, 1, SignalKind::Normal).unwrap();
    }
    let a = y.stop(ring[3], 0, 1, NO_LIMIT);
    let b = y.stop(ring[15], 0, 2, NO_LIMIT);
    let cars = consist(11, false);
    let trains = [put(&mut y, ring[5], 10, &cars, &[1, 2], 0), put(&mut y, ring[17], 10, &cars, &[1, 2], 1)];
    let mut most = 0;
    let mut r = Run { arrivals: vec![0; 2] };
    for _ in 0..300 {
        let part = run(&mut y, &trains, &[a, b], 100);
        r.arrivals.iter_mut().zip(part.arrivals).for_each(|(x, n)| *x += n);
        let held: std::collections::BTreeSet<_> =
            ring.iter().map(|&p| y.rail.block_of(p)).filter(|&b| y.rail.is_block_occupied(b)).collect();
        most = most.max(held.len());
    }
    assert!(y.rail.train_length(trains[0]) > 3 * 20 * TILE);
    assert!(most >= 8, "both trains span at least four blocks, saw {most}");
    assert!(r.arrivals.iter().all(|&n| n > 15), "{:?}", r.arrivals);
}

/// Two trains sent at each other on track without signals pass through, and
/// that is reported once.
#[test]
fn unsignalled_overlap_is_reported() {
    let mut y = Yard::new();
    let j: Vec<_> = (0..5).map(|i| y.joint(i * 50, 0)).collect();
    let p = y.line(&j);
    y.stop(p[3], 0, 1, NO_LIMIT);
    y.stop(p[0], 1, 2, NO_LIMIT);
    let a = y.rail.add_train(&consist(1, false), TrackPos { piece: p[0], dir: 0, offset: 40 * TILE }, &[]).unwrap();
    let b = y.rail.add_train(&consist(1, false), TrackPos { piece: p[3], dir: 1, offset: 40 * TILE }, &[]).unwrap();
    y.rail.set_schedule(a, timed(&[1], 1), 0).unwrap();
    y.rail.set_schedule(b, timed(&[2], 1), 0).unwrap();
    let mut seen = vec![];
    for _ in 0..3000 {
        y.rail.tick(&NoQuery);
        seen.extend(y.rail.events().iter().filter(|e| matches!(e, Event::Overlap { .. })).copied());
        y.rail.clear_events();
    }
    assert_eq!(seen, [Event::Overlap { a, b }]);
}
