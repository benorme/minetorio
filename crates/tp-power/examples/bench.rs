//! `cargo run --release -p tp-power --example bench`
//!
//! 5,000 networks and 2,000,000 members: 98% consumers, the rest generators,
//! panels and accumulators.

use std::hint::black_box;
use std::time::Instant;
use tp_base::{Rng, SurfaceId};
use tp_power::*;

const NETS: usize = 5_000;
const PER_NET: usize = 400;
const TICKS: usize = 600;

fn main() {
    let mut p = Power::new();
    let mut rng = Rng::new(1);
    let mut consumers = Vec::new();
    let mut gens = Vec::new();
    let t = Instant::now();
    for _ in 0..NETS {
        let pole = p.add_pole(SurfaceId(0));
        for i in 0..PER_NET {
            let m = match i {
                0..=3 => p.add_generator((i / 2) as u8),
                4 | 5 => p.add_solar(700.0),
                6 | 7 => p.add_accumulator(5e6, 5e3, 5e3, 2.5e6),
                _ => p.add_consumer(Class::Primary),
            };
            p.attach(m, pole);
            match i {
                0..=3 => {
                    p.set_generator_max(m, 1e6);
                    gens.push(m);
                }
                4..=7 => {}
                _ => {
                    p.set_draw(m, 2500.0);
                    consumers.push(m);
                }
            }
        }
    }
    println!("build          {:>12} ns total", t.elapsed().as_nanos());
    p.tick(&[1.0]);
    println!("({NETS} networks, {} members, {TICKS} ticks per case)", NETS * PER_NET);

    let report = |p: &Power, name: &str, ns: u128| {
        let short = p.networks().filter(|&n| p.in_brownout(n)).count();
        println!("{name:<42} {:>9} ns/tick ({short} networks short)", ns / TICKS as u128);
    };

    let t = Instant::now();
    for _ in 0..TICKS {
        black_box(&mut p).tick(&[1.0]);
    }
    report(&p, "accumulators charging", t.elapsed().as_nanos());

    for _ in 0..1000 {
        p.tick(&[1.0]);
    }
    let t = Instant::now();
    for _ in 0..TICKS {
        black_box(&mut p).tick(&[1.0]);
    }
    report(&p, "steady", t.elapsed().as_nanos());

    let t = Instant::now();
    for i in 0..TICKS {
        black_box(&mut p).tick(&[i as f64 / TICKS as f64]);
    }
    report(&p, "sun moving", t.elapsed().as_nanos());

    // 1% of members change draw each tick, at random addresses.
    let n = NETS * PER_NET / 100;
    let mut churn = |p: &mut Power, name: &str| {
        let (mut edit, mut tick) = (0, 0);
        for _ in 0..TICKS {
            let script: Vec<(MemberId, f64)> = (0..n)
                .map(|_| {
                    let m = consumers[rng.below(consumers.len() as u32) as usize];
                    (m, if rng.below(2) == 0 { 83.0 } else { 2500.0 })
                })
                .collect();
            let t = Instant::now();
            for &(m, d) in &script {
                p.set_draw(m, d);
            }
            edit += t.elapsed().as_nanos();
            let t = Instant::now();
            black_box(&mut *p).tick(&[1.0]);
            tick += t.elapsed().as_nanos();
        }
        report(p, &format!("{name}: set_draw x{n}"), edit);
        report(p, &format!("{name}: tick"), tick);
    };
    churn(&mut p, "1% churn, enough power");
    for &g in &gens {
        p.set_generator_max(g, 1e5);
    }
    // Drain what the accumulators hold so every network browns out.
    for _ in 0..3000 {
        p.tick(&[0.0]);
    }
    let t = Instant::now();
    for _ in 0..TICKS {
        black_box(&mut p).tick(&[0.0]);
    }
    report(&p, "steady brownout", t.elapsed().as_nanos());
    churn(&mut p, "1% churn, brownout");

    // One 40,000-pole grid: cut and rejoin wires in the middle.
    let mut p = Power::new();
    let side = 200;
    let grid: Vec<PoleId> = (0..side * side).map(|_| p.add_pole(SurfaceId(0))).collect();
    for y in 0..side {
        for x in 0..side {
            let i = y * side + x;
            if x > 0 {
                p.connect(grid[i], grid[i - 1]);
            }
            if y > 0 {
                p.connect(grid[i], grid[i - side]);
            }
        }
    }
    let mid = side * side / 2 + side / 2;
    let t = Instant::now();
    for _ in 0..1000 {
        p.disconnect(grid[mid], grid[mid + 1]);
        p.connect(grid[mid], grid[mid + 1]);
    }
    println!("cut+rejoin in 40k-pole grid    {:>10} ns", t.elapsed().as_nanos() / 1000);
}
