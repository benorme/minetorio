//! `cargo run --release -p tp-logi --example bench`
//!
//! 20 networks with 5,000 ports, 100,000 chests and 100,000 robots in all.
//! 5,000 orders are posted per second by emptying requesters, and suppliers
//! are topped up, so the flow never dries out.

use std::hint::black_box;
use std::time::Instant;
use tp_base::*;
use tp_logi::*;

const NETS: i32 = 20;
/// Ports per network: `SIDE` by `ROWS`.
const SIDE: i32 = 25;
const ROWS: i32 = 10;
const SPACING: i32 = 44;
const CHESTS: usize = 5_000;
const ROBOTS: usize = 5_000;
const ITEMS: u32 = 60;
const ORDERS_PER_SECOND: u32 = 5_000;
const WARM_UP: u64 = 6_000;
const TICKS: u64 = 3_600;
const HORIZON: usize = 1 << 14;

struct Outside {
    wheel: Vec<Vec<u32>>,
    /// `(clock value, token)`, one clock at full speed.
    waiting: std::collections::BinaryHeap<std::cmp::Reverse<(u64, u32)>>,
    arrivals: u64,
}

impl Outside {
    fn drain(&mut self, l: &mut Logi) {
        for w in l.out.wakes.drain(..) {
            match w {
                Wake::At { at, token } => self.wheel[at as usize % HORIZON].push(token),
                Wake::Clock { end, token, .. } => self.waiting.push(std::cmp::Reverse((end, token))),
            }
        }
        self.arrivals += l.out.effects.drain(..).filter(|e| matches!(e, Effect::Put { .. })).count() as u64;
    }
    fn wake(&mut self, l: &mut Logi, now: Tick) {
        self.wheel[now as usize % HORIZON].drain(..).for_each(|t| l.on_timer(t));
        while self.waiting.peek().is_some_and(|w| w.0 .0 <= now * CLOCK_ONE) {
            l.on_timer(self.waiting.pop().unwrap().0 .1);
        }
    }
}

fn main() {
    let mut rng = Rng::new(1);
    let mut l = Logi::new();
    (0..ITEMS).for_each(|i| l.set_stack_size(ItemId(i as u16), 100));
    let robot = l.add_robot_spec(RobotSpec {
        kind: 0,
        speed: (1 << 24) / 6,
        max_speed: 0,
        slow_ratio: 1 << 14,
        max_energy: 2_000_000_000_000,
        energy_per_tick: 60_000_000,
        energy_per_tile: 6_000_000_000,
        min_to_charge: 13_000,
        max_to_charge: 60_000,
        payload: 4,
        max_payload: 0,
    });
    let port = l.add_port_spec(PortSpec {
        logistic_radius: 24 * FX,
        connection_radius: 24 * FX,
        construction_radius: 50 * FX,
        approach: 5 * FX as u32,
        charge_rate: 20_000_000_000,
        pads: vec![Pos::new(-300, -300), Pos::new(300, -300), Pos::new(-300, 300), Pos::new(300, 300)],
        robot_slots: 200,
    });

    let t = Instant::now();
    let mut ports = vec![];
    // Networks lie in a row, out of each other's reach.
    let left = |n: i32| n * (SIDE * SPACING + 200);
    for n in 0..NETS {
        for i in 0..SIDE * ROWS {
            let pos = Pos::from_tile(left(n) + i % SIDE * SPACING, i / SIDE * SPACING);
            ports.push(l.add_port(SurfaceId(0), ForceId(0), pos, port, 0, true, 0));
        }
    }
    assert_eq!(l.networks().count(), NETS as usize);
    let mut requesters = vec![];
    let mut suppliers = vec![];
    for n in 0..NETS {
        for i in 0..CHESTS {
            let pos = Pos::from_tile(
                left(n) + rng.below((SIDE * SPACING - 4) as u32) as i32 - 20,
                rng.below((ROWS * SPACING - 4) as u32) as i32 - 20,
            );
            let mode = [Mode::Requester, Mode::Requester, Mode::Passive, Mode::Passive, Mode::Storage][i % 5];
            let p = l.add_point(PointSpec {
                surface: SurfaceId(0),
                force: ForceId(0),
                pos,
                mode,
                tag: 0,
                free_stacks: UNLIMITED,
                filter: Key::NONE,
                exact: false,
                from_buffers: false,
                moving: false,
            });
            let k = Key::new(ItemId(rng.below(ITEMS) as u16), QualityId(0));
            if mode == Mode::Requester {
                l.set_contents(p, k, 50, UNLIMITED);
                l.set_request(p, k, 50);
                requesters.push((p, k));
            } else {
                l.set_contents(p, k, 1_000_000, UNLIMITED);
                suppliers.push((p, k));
            }
        }
    }
    for n in 0..NETS as usize {
        for i in 0..ROBOTS {
            let p = ports[n * (SIDE * ROWS) as usize + i % (SIDE * ROWS) as usize];
            l.add_robot(p, robot, 0, u64::MAX).expect("there is room");
        }
    }
    println!("build {:?}", t.elapsed());

    let mut o = Outside { wheel: vec![vec![]; HORIZON], waiting: Default::default(), arrivals: 0 };
    o.drain(&mut l);
    let (mut tick_ns, mut worst, mut post_ns, mut posted) = (0u128, 0u128, 0u128, 0u64);
    let mut before = l.work();
    let mut arrivals = 0;
    let (mut all, mut seen) = (vec![], (0, 0));
    for now in 1..=WARM_UP + TICKS {
        if now == WARM_UP + 1 {
            (tick_ns, worst, post_ns, posted) = (0, 0, 0, 0);
            (before, arrivals) = (l.work(), o.arrivals);
        }
        let orders = (ORDERS_PER_SECOND as u64 * now / 60 - ORDERS_PER_SECOND as u64 * (now - 1) / 60) as u32;
        let t = Instant::now();
        for _ in 0..orders {
            // Someone took out one load.
            let (p, k) = requesters[rng.below(requesters.len() as u32) as usize];
            l.set_contents(p, k, 46 - rng.below(3), UNLIMITED);
            posted += 1;
        }
        post_ns += t.elapsed().as_nanos();
        if now % 600 == 0 {
            suppliers.iter().for_each(|&(p, k)| l.set_contents(p, k, 1_000_000, UNLIMITED));
        }
        o.drain(&mut l);
        let t = Instant::now();
        o.wake(&mut l, now);
        l.tick(now, &[now * CLOCK_ONE]);
        let ns = t.elapsed().as_nanos();
        o.drain(&mut l);
        (tick_ns, worst) = (tick_ns + ns, worst.max(ns));
        if now > WARM_UP {
            all.push((ns, now, l.work().robots_visited - seen.0, l.work().assignments - seen.1));
        }
        seen = (l.work().robots_visited, l.work().assignments);
    }
    let w = l.work();
    let (assigned, visits) = (w.assignments - before.assignments, w.robots_visited - before.robots_visited);
    let mut total = NetCounts::default();
    for n in l.networks() {
        let c = l.counts(n, RobotKind::Logistic);
        total.total += c.total;
        total.docked += c.docked;
        total.charging += c.charging;
        total.waiting += c.waiting;
    }
    println!("robots {}, outside a port {}, charging {}, waiting {}", total.total, total.total - total.docked, total.charging, total.waiting);
    println!("tick     {:>9} ns average, {worst} ns worst ({TICKS} ticks)", tick_ns / TICKS as u128);
    all.sort_unstable();
    println!("         {:>9} ns median, {} ns 99th percentile", all[all.len() / 2].0, all[all.len() * 99 / 100].0);
    if std::env::args().nth(1).is_some() {
        all.iter().rev().take(12).for_each(|a| println!("   {} ns at tick {}: {} robots, {} assignments", a.0, a.1, a.2, a.3));
    }
    println!("per tick {:>9.1} assignments, {:.1} robot events, {:.1} deliveries", assigned as f64 / TICKS as f64, visits as f64 / TICKS as f64, (o.arrivals - arrivals) as f64 / TICKS as f64);
    println!("posting  {:>9} ns per order", post_ns / posted as u128);

    // Dispatch alone: orders posted at once, then ticks in which nobody lands.
    // The clock does not move, so only the assignment stage has work.
    let now = WARM_UP + TICKS;
    for _ in 0..2_000 {
        let (p, k) = requesters[rng.below(requesters.len() as u32) as usize];
        l.set_contents(p, k, 40, UNLIMITED);
    }
    o.drain(&mut l);
    let a = l.work().assignments;
    let t = Instant::now();
    for _ in 0..40 {
        l.tick(now, &[now * CLOCK_ONE]);
    }
    let (ns, n) = (t.elapsed().as_nanos(), l.work().assignments - a);
    println!("dispatch {:>9} ns each ({n} assignments)", ns / n.max(1) as u128);
    o.drain(&mut l);

    // A tick in which nothing is due.
    let t = Instant::now();
    for _ in 0..1_000_000 {
        black_box(&mut l).tick(now, &[now * CLOCK_ONE]);
    }
    println!("idle     {:>9.1} ns per tick", t.elapsed().as_nanos() as f64 / 1e6);

    let (mut seen, views) = (0u64, 2_000);
    let t = Instant::now();
    for _ in 0..views {
        let x = left(rng.below(NETS as u32) as i32) + rng.below((SIDE * SPACING - 200) as u32) as i32;
        let min = Pos::from_tile(x, rng.below((ROWS * SPACING - 200) as u32) as i32);
        let max = Pos::new(min.x + 200 * FX, min.y + 200 * FX);
        l.robots_in(SurfaceId(0), min, max, |v| {
            black_box(v);
            seen += 1;
        });
    }
    let ns = t.elapsed().as_nanos();
    println!("view     {:>9} ns for 200x200 tiles, {} robots inside, {} ns each", ns / views as u128, seen / views, ns / seen.max(1) as u128);
}
