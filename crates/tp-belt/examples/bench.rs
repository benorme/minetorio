//! cargo run -p tp-belt --release --example bench
use std::time::Instant;
use tp_base::{Dir, EntityId, ItemId, QualityId, Rng, SurfaceId};
use tp_belt::*;

const TILES: u32 = 200_000;

fn item(n: u32) -> Payload {
    Payload::new(ItemId((n % 50) as u16), QualityId(0), 1)
}

/// `rows` belts of `len` tiles, two lanes each; `ring` closes every lane into a
/// loop so that a compressed lane keeps moving for ever.
fn rows(rows: u32, len: u32, speed: u8, ring: bool, every: u32) -> BeltNet {
    let mut net = BeltNet::new();
    for r in 0..rows {
        for lane in 0..2 {
            let mut first = LineId::NONE;
            let mut prev = LineId::NONE;
            for i in 0..len {
                let l = net
                    .add_line(LineDesc { owner: EntityId(r * len + i), index: lane, speed, len: 256 })
                    .unwrap();
                if i == 0 {
                    first = l;
                } else {
                    net.link(prev, Some((l, 0))).unwrap();
                }
                for k in 0..4 {
                    if (i * 4 + k) % every == 0 {
                        net.seed_item(l, k as u16 * 64 + 1 + (r * 8 % 64) as u16, item(i)).unwrap();
                    }
                }
                prev = l;
            }
            if ring {
                net.link(prev, Some((first, 0))).unwrap();
            }
        }
    }
    net.commit();
    net
}

fn measure(name: &str, net: &mut BeltNet, warm: u32, ticks: u32, mut each: impl FnMut(&mut BeltNet)) {
    for _ in 0..warm {
        net.tick();
        each(net);
    }
    let mut times = Vec::with_capacity(ticks as usize);
    let mut awake = 0u64;
    for _ in 0..ticks {
        awake += net.stats().awake as u64;
        let t = Instant::now();
        net.tick();
        times.push(t.elapsed().as_nanos() as u64);
        each(net);
    }
    let sum: u64 = times.iter().sum();
    times.sort_unstable();
    let s = net.stats();
    println!(
        "{name:<34} {:>7.1} us/tick  median {:>7.1}  min {:>7.1}  p99 {:>7.1}  {:>6.2} ns/awake segment  (segments {}, awake {}, items {})",
        sum as f64 / ticks as f64 / 1e3,
        times[ticks as usize / 2] as f64 / 1e3,
        times[0] as f64 / 1e3,
        times[ticks as usize * 99 / 100] as f64 / 1e3,
        if awake < ticks as u64 { 0.0 } else { sum as f64 / awake as f64 },
        s.segments,
        awake / ticks as u64,
        s.items,
    );
}

fn main() {
    // `bench mesh` runs one part for longer, to profile it.
    match std::env::args().nth(1).as_deref() {
        Some("mesh") => return mesh(),
        Some("mesh-long") => return (0..5).for_each(|_| mesh()),
        Some("arms") => return arms(),
        Some("moving") => return measure("moving", &mut rows(200, 1000, 8, true, 1), 200, 60_000, |_| {}),
        _ => {}
    }
    let t = Instant::now();
    let mut net = rows(200, 1000, 8, true, 1);
    println!("build and commit {TILES} tiles: {:.0} ms", t.elapsed().as_secs_f64() * 1e3);
    println!("heap {:.0} bytes per belt tile (two lanes, all items)", net.stats().heap_bytes as f64 / TILES as f64);
    measure("(a) compressed, moving, 8/tick", &mut net, 200, 3000, |_| {});
    let mut fast = rows(200, 1000, 32, true, 1);
    measure("(a) compressed, moving, 32/tick", &mut fast, 200, 3000, |_| {});

    let mut net = rows(200, 1000, 8, false, 1);
    measure("(b) blocked", &mut net, 200, 3000, |_| {});

    let mut net = rows(200, 1000, 8, true, 16);
    measure("(c) sparse, one item per 4 tiles", &mut net, 200, 3000, |_| {});

    mesh();
    arms();
    edits();
}

/// 25,000 machine arms on 150,000 belt tiles: each takes an item from one lane
/// and puts it on another 12 ticks later, or waits to be told that it can.
fn arms() {
    const ARMS: usize = 25_000;
    for (name, ring, every) in [("full, moving", true, 1), ("full, blocked", false, 1), ("half full, moving", true, 2)] {
        let mut net = rows(150, 1000, 16, ring, every);
        let mut r = Rng::new(7);
        let mut spot = |net: &BeltNet| {
            let l = LineId(r.below(300_000));
            net.locate(l, 64 + r.below(128) as i32)
        };
        let from: Vec<Loc> = (0..ARMS).map(|_| spot(&net)).collect();
        let to: Vec<Loc> = (0..ARMS).map(|_| spot(&net)).collect();
        let mut hand = vec![None; ARMS];
        // Arms that act at a tick, by tick modulo the length of the wheel.
        let mut wheel: Vec<Vec<u32>> = vec![vec![]; 16];
        (0..ARMS).for_each(|i| wheel[i % 12].push(i as u32));
        let (mut ops, mut moved, mut in_arms, mut in_tick) = (0u64, 0u64, 0u128, 0u128);
        const TICKS: usize = 2000;
        for t in 0..TICKS {
            let now = Instant::now();
            let mut due = std::mem::take(&mut wheel[t % 16]);
            for i in due.drain(..) {
                let k = i as usize;
                ops += 1;
                let (f, d) = (from[k], to[k]);
                let done = match hand[k] {
                    None => match net.peek(f.seg, f.pos - 32, f.pos + 32) {
                        Some(h) => {
                            hand[k] = net.take(f.seg, h.index);
                            true
                        }
                        None => !net.wait(f.seg, WaitKind::Item { lo: f.pos - 32, hi: f.pos + 32 }, i),
                    },
                    Some(p) => {
                        let ok = net.try_insert(d.seg, d.pos, p);
                        if ok {
                            hand[k] = None;
                            moved += 1;
                        }
                        ok || !net.wait(d.seg, WaitKind::Space { pos: d.pos }, i)
                    }
                };
                if done {
                    wheel[(t + 12) % 16].push(i);
                }
            }
            wheel[t % 16] = due;
            let mid = Instant::now();
            for i in net.tick() {
                wheel[(t + 1) % 16].push(*i);
            }
            in_arms += (mid - now).as_nanos();
            in_tick += mid.elapsed().as_nanos();
        }
        println!(
            "(e) 25,000 arms, {name:<18} arms {:>7.1} us/tick ({:>5.1} ns per try, {} tries, {moved} moved)  tick {:>7.1} us",
            in_arms as f64 / TICKS as f64 / 1e3, in_arms as f64 / ops as f64, ops, in_tick as f64 / TICKS as f64 / 1e3,
        );
    }
}

/// 20,000 splitters, butterfly-wired in blocks of 16 lanes by 40 stages, fed at
/// about 80 % and drained at the end.
fn mesh() {
    const W: usize = 32;
    const STAGES: usize = 40;
    const BLOCKS: usize = 20_000 / (W / 2 * STAGES) + 1;
    let mut net = BeltNet::new();
    let (mut starts, mut ends) = (vec![], vec![]);
    let mut splitters = 0;
    let mut owner = 0;
    let mut line = |net: &mut BeltNet, len: u16| {
        owner += 1;
        net.add_line(LineDesc { owner: EntityId(owner), index: 0, speed: 16, len }).unwrap()
    };
    for _ in 0..BLOCKS {
        let mut cur: Vec<[LineId; 2]> = (0..W).map(|_| [line(&mut net, 256), line(&mut net, 256)]).collect();
        starts.extend(cur.iter().flatten().copied());
        for s in 0..STAGES {
            let gap = 1 << (s % 5);
            let mut next = cur.clone();
            for a in (0..W).filter(|a| a & gap == 0) {
                if splitters == 20_000 {
                    break;
                }
                let b = a | gap;
                let ins = [a, b].map(|i| {
                    [0, 1].map(|k| {
                        let l = line(&mut net, 128);
                        net.link(cur[i][k], Some((l, 0))).unwrap();
                        l
                    })
                });
                let outs = [a, b].map(|_| [0, 1].map(|_| line(&mut net, 128)));
                net.add_splitter(ins, outs, SplitterConfig::NONE).unwrap();
                splitters += 1;
                for (i, o) in [(a, outs[0]), (b, outs[1])] {
                    next[i] = o.map(|o| {
                        let l = line(&mut net, 256);
                        net.link(o, Some((l, 0))).unwrap();
                        l
                    });
                }
            }
            cur = next;
        }
        ends.extend(cur.iter().flatten().copied());
    }
    net.commit();
    let mut r = Rng::new(1);
    let mut n = 0;
    measure("(d) 20,000 splitters", &mut net, 4000, 2000, |net| {
        n += 1;
        for &l in &starts {
            if r.below(5) > 0 {
                let at = net.locate(l, 0);
                net.try_insert(at.seg, at.pos, item(n));
            }
        }
        for &l in &ends {
            let at = net.locate(l, 256);
            if let Some(h) = net.peek(at.seg, at.pos - 40, at.pos) {
                net.take(at.seg, h.index);
            }
        }
    });
}

/// Placing belts one at a time next to a large factory.
fn edits() {
    let mut net = rows(200, 1000, 8, true, 1);
    let mut b = TileBuilder::new();
    let mut times = vec![];
    for x in 0..500 {
        let p = Piece {
            entity: EntityId(1_000_000 + x),
            surface: SurfaceId(0),
            tile: (x as i32, 0),
            dir: Dir::E,
            speed: 8,
            kind: PieceKind::Belt,
        };
        let t = Instant::now();
        b.add(&mut net, p);
        net.commit();
        times.push(t.elapsed().as_nanos() as f64 / 1e3);
        net.tick();
    }
    times.sort_by(f64::total_cmp);
    println!("place one belt next to {TILES} tiles:  median {:.0} us, max {:.0} us", times[250], times[499]);
}
