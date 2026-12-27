//! A grid of one-way double track with a signal at every block, about 50,000
//! sections, and 1,000 trains running schedules.
//!
//! Searches are timed five times and the fastest counts, ticks are given by
//! their median, so that other work on the machine disturbs little.
//!
//! cargo run --release -p tp-rail --example bench

use std::time::Instant;
use tp_base::{Pos, Rng, FX};
use tp_rail::*;

const T: u32 = FX as u32;
const PITCH: i32 = 64;

struct Grid {
    rail: Rail,
    /// Straight pieces by lane, for trains and stops.
    lanes: Vec<PieceId>,
}

fn end(x: i32, y: i32, axis: u64, side: u8) -> End {
    let joint = (x as u64) << 34 | (y as u64) << 4 | axis;
    End { joint, side, pos: Pos::from_tile(x, y) }
}

/// Every street is a pair of one-way lanes; every crossing lets a train go on
/// or turn either way.
fn grid(n: i32) -> Grid {
    let mut rail = Rail::new(Tuning::default());
    let mut lanes = vec![];
    let dirs = [(1, 0), (0, 1), (-1, 0), (0, -1)];
    // Lane `d` through crossing (i, j) enters at `gate(.., 0)` and leaves at
    // `gate(.., 1)`, to the right of the middle.
    let gate = |i: i32, j: i32, d: usize, out: i32| {
        let ((dx, dy), (rx, ry)) = (dirs[d], dirs[(d + 1) % 4]);
        let along = if out == 1 { 8 } else { -8 };
        (1000 + i * PITCH + dx * along + rx * 3, 1000 + j * PITCH + dy * along + ry * 3)
    };
    for i in 0..n {
        for j in 0..n {
            for (d, &(dx, dy)) in dirs.iter().enumerate() {
                let (ni, nj) = (i + dx, j + dy);
                let inside = |a: i32, b: i32| (0..n).contains(&a) && (0..n).contains(&b);
                // Turns, and straight on, where there is somewhere to go.
                if inside(i - dx, j - dy) {
                    let (ax, ay) = gate(i, j, d, 0);
                    let turns = [d, (d + 1) % 4, (d + 3) % 4];
                    for (k, &to) in turns.iter().enumerate() {
                        let (tx, ty) = dirs[to];
                        if inside(i + tx, j + ty) {
                            let (bx, by) = gate(i, j, to, 1);
                            // A mid joint per way keeps the ways apart.
                            let len = 13 * T;
                            let mid = End {
                                joint: (1 << 63) | (((i * n + j) as u64) << 8) | (d * 4 + k) as u64,
                                side: 0,
                                pos: Pos::from_tile((ax + bx) / 2, (ay + by) / 2),
                            };
                            rail.add_piece(len, [end(ax, ay, 0, 1), mid]).unwrap();
                            let out = rail.add_piece(len, [End { side: 1, ..mid }, end(bx, by, 0, 0)]).unwrap();
                            // Out of the crossing; the ways share one signal.
                            rail.add_signal(out, 1, SignalKind::Normal).ok();
                        }
                    }
                }
                if !inside(ni, nj) {
                    continue;
                }
                // The street, in pieces of 12 tiles with a signal half way.
                let ((ax, ay), (bx, by)) = (gate(i, j, d, 1), gate(ni, nj, d, 0));
                let parts = 4;
                let mut last = end(ax, ay, 0, 1);
                for k in 1..=parts {
                    let at = |a: i32, b: i32| a + (b - a) * k / parts;
                    let next = end(at(ax, bx), at(ay, by), 0, 0);
                    let p = rail.add_piece(12 * T, [last, next]).unwrap();
                    if k == 2 {
                        rail.add_signal(p, 1, SignalKind::Normal).unwrap();
                        lanes.push(p);
                    }
                    if k == parts {
                        rail.add_signal(p, 1, SignalKind::Chain).unwrap();
                    }
                    last = End { side: 1, ..next };
                }
            }
        }
    }
    Grid { rail, lanes }
}

fn train() -> Vec<Carriage> {
    let engine = Carriage {
        joint_distance: 4 * T,
        connection_distance: 2 * T,
        overhang: T,
        weight: 1500,
        friction_q16: Q16 / 3,
        braking_q16: 9 * Q16,
        air_q16: Q16 / 100,
        max_speed: SPEED_ONE,
        loco: Some(Loco { traction_q16: 8 * Q16, faces_front: true, fuel: Fuel::PLAIN }),
    };
    let wagon = Carriage { loco: None, max_speed: 0, weight: 900, ..engine };
    vec![engine, wagon, wagon]
}

fn main() {
    let side: i32 = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(51);
    let mut rng = Rng::new(1);
    let mut g = grid(side);
    let t0 = Instant::now();
    g.rail.commit();
    let build = t0.elapsed();
    println!("{} sections, first commit {:.1} ms", g.rail.section_count(), build.as_secs_f64() * 1e3);

    let count = 1000;
    let names = 400;
    for i in (1..g.lanes.len()).rev() {
        g.lanes.swap(i, rng.below(i as u32 + 1) as usize);
    }
    // Stops on their own lanes, two per name; trains on others.
    for k in 0..names * 2 {
        let at = TrackPos { piece: g.lanes[k], dir: 0, offset: 12 * T };
        let name = NameId((k % names) as u32);
        g.rail.add_stop(StopSpec { at, name, limit: NO_LIMIT, priority: 50, enabled: true }).unwrap();
    }
    let mut trains = vec![];
    for k in 0..count {
        let head = TrackPos { piece: g.lanes[names * 2 + k], dir: 0, offset: 11 * T };
        let id = g.rail.add_train(&train(), head, &[]).unwrap();
        let records = (0..4)
            .map(|_| Record::stop(NameId(rng.below(names as u32)), &[Wait::and(Cond::Time(120 + rng.below(240)))]))
            .collect();
        g.rail.set_schedule(id, Schedule { records, interrupts: vec![] }, 0).unwrap();
        trains.push(id);
    }

    // Searches on their own.
    let mut times = vec![];
    let mut sizes = vec![];
    let mut path = vec![];
    for _ in 0..1000 {
        let mut pick = |offset| {
            let piece = g.lanes[rng.below(g.lanes.len() as u32) as usize];
            TrackPos { piece, dir: 0, offset }
        };
        let (from, goals) = (pick(T), [pick(T), pick(T)]);
        let before = g.rail.counters().expanded;
        let best = (0..5).map(|_| {
            let t = Instant::now();
            assert!(g.rail.find_way(from, &goals, &mut path).is_some());
            t.elapsed().as_nanos() as f64 / 1e3
        });
        times.push(best.fold(f64::MAX, f64::min));
        sizes.push((g.rail.counters().expanded - before) / 5);
    }
    let ns = times.iter().sum::<f64>() * 1e3 / sizes.iter().sum::<u64>() as f64;
    times.sort_by(|a, b| a.total_cmp(b));
    sizes.sort();
    let at = |q: usize| (times[(times.len() - 1) * q / 100], sizes[(sizes.len() - 1) * q / 100]);
    for (what, q) in [("median", 50), ("99%", 99), ("worst", 100)] {
        println!("search, {what}: {:.0} us, {} nodes", at(q).0, at(q).1);
    }
    println!("search: {ns:.0} ns per node");

    // One signal taken away and put back, applied at once.
    let mut edits: Vec<f64> = (0..400)
        .map(|k| {
            let p = g.lanes[k * 7];
            let s = g.rail.add_signal(p, 0, SignalKind::Normal);
            let t = Instant::now();
            g.rail.commit();
            let us = t.elapsed().as_nanos() as f64 / 1e3;
            if let Ok(s) = s {
                g.rail.remove_signal(s).unwrap();
                g.rail.commit();
            }
            us
        })
        .collect();
    edits.sort_by(|a, b| a.total_cmp(b));
    println!("one edit: median {:.1} us", edits[200]);

    // Let everyone get going, then measure.
    for _ in 0..3000 {
        g.rail.tick(&NoQuery);
        g.rail.clear_events();
    }
    let ticks = 20_000;
    let c0 = g.rail.counters();
    let (mut all, mut quiet, mut each) = (vec![], vec![], vec![]);
    let mut arrivals = 0;
    for _ in 0..ticks {
        let c = g.rail.counters();
        let t = Instant::now();
        g.rail.tick(&NoQuery);
        let ns = t.elapsed().as_nanos() as u64;
        all.push(ns);
        let d = g.rail.counters();
        if d.searches == c.searches {
            quiet.push(ns);
            each.push(ns * 10 / (d.moved - c.moved).max(1));
        }
        arrivals += g.rail.events().iter().filter(|e| matches!(e, Event::Arrived { .. })).count();
        g.rail.clear_events();
    }
    let sorted = |mut v: Vec<u64>| {
        v.sort();
        v
    };
    let (all, quiet, each) = (sorted(all), sorted(quiet), sorted(each));
    let c = g.rail.counters();
    let (moved, searches) = (c.moved - c0.moved, c.searches - c0.searches);
    let of = |v: &[u64], q: usize| v[(v.len() - 1) * q / 100];
    println!("tick: median {} ns, 95% {} ns, 99% {} ns", of(&all, 50), of(&all, 95), of(&all, 99));
    println!("{} trains moving on average, {arrivals} arrivals, {searches} searches", moved / ticks);
    println!(
        "ticks without a search ({}): median {} ns, {:.1} ns per moving train",
        quiet.len(),
        of(&quiet, 50),
        of(&each, 50) as f64 / 10.0
    );
    println!("{:.2} signal updates per tick", (c.signal_updates - c0.signal_updates) as f64 / ticks as f64);
    let mut states = [0; 11];
    for &t in &trains {
        states[g.rail.train_state(t).unwrap() as usize] += 1;
    }
    println!("states at the end {states:?}");
}
