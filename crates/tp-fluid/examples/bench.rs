//! `cargo run --release -p tp-fluid --example bench`
//!
//! 100,000 pipes in 5,000 segments, 2,000 pumps and 20,000 taps.

use std::hint::black_box;
use std::time::Instant;
use tp_base::{FluidId, Rng};
use tp_fluid::heat::{Heat, HeatId, HeatSpec};
use tp_fluid::*;

const SEGS: usize = 5_000;
const PER_SEG: usize = 20;
const PUMPS: usize = 2_000;
const TAPS: usize = 20_000;
const TICKS: usize = 2_000;
const FLUID: FluidId = FluidId(1);

fn time(name: &str, times: usize, unit: &str, mut f: impl FnMut()) {
    let t = Instant::now();
    for _ in 0..times {
        f();
    }
    println!("{name:<48} {:>10} ns/{unit}", t.elapsed().as_nanos() / times as u128);
}

fn main() {
    let mut f = Fluids::new();
    let mut rng = Rng::new(1);
    let mut n = Vec::new();
    let t = Instant::now();
    for i in 0..SEGS * PER_SEG {
        let x = i as i32;
        let spec =
            NodeSpec { capacity: 80 * UNIT, filter: FluidId::NONE, tiles: [x, 0, x + 1, 1], max_extent: 400 };
        n.push(f.add_node(spec));
        if i % PER_SEG > 0 {
            f.connect(n[i - 1], n[i]).unwrap();
        }
    }
    println!("{:<48} {:>10} ns/pipe", "build", t.elapsed().as_nanos() / n.len() as u128);
    let segs: Vec<SegId> = (0..SEGS).map(|i| f.segment(n[i * PER_SEG])).collect();
    let taps: Vec<TapId> =
        (0..TAPS as u32).map(|i| f.add_tap(n[rng.below(n.len() as u32) as usize], i)).collect();
    // Rings of ten segments, so that fluid can go round for ever.
    let ring = |i: usize| i / 10 * 10 + (i + 1) % 10;
    let spec = PumpSpec { rate: 11 * UNIT + 77, filter: FluidId::NONE, sizes: [0; 2] };
    for i in 0..PUMPS {
        f.add_pump(n[i * PER_SEG], n[ring(i) * PER_SEG + 7], spec, i as u32);
    }

    for &s in &segs {
        f.set_contents(s, FLUID, u64::MAX, 2000);
    }
    f.tick(|_| CLOCK_ONE);
    time("steady: everything full and asleep", TICKS, "tick", || black_box(&mut f).tick(|_| CLOCK_ONE));
    assert_eq!(f.work(), Work::default());

    for (i, &s) in segs.iter().enumerate() {
        f.set_contents(s, FLUID, 800 * UNIT, 2000 + (i % 50) as i32 * 100);
    }
    time("2,000 pumps running, mixed temperatures", TICKS, "tick", || {
        black_box(&mut f).tick(|_| CLOCK_ONE);
        assert_eq!(f.work().pumps as usize, PUMPS);
    });

    let picks: Vec<TapId> = (0..1 << 16).map(|_| taps[rng.below(TAPS as u32) as usize]).collect();
    let mut at = 0;
    let mut tap_calls = |f: &mut Fluids| {
        for k in 0..TAPS / 20 {
            let tap = picks[at % picks.len()];
            at += 1;
            if k % 2 == 0 {
                black_box(f.take(tap, 3 * UNIT));
            } else {
                black_box(f.put(tap, FLUID, 3 * UNIT, 1500 + k as i32));
            }
        }
    };
    time("1,000 tap calls (5%), no tick", TICKS, "tick", || tap_calls(&mut f));
    time("active: 2,000 pumps and 1,000 tap calls", TICKS, "tick", || {
        tap_calls(&mut f);
        f.tick(|_| CLOCK_ONE);
    });
    // Every other tap sleeps for more than it will get.
    for t in taps.iter().step_by(2) {
        f.wait_take(*t, FLUID, 5_000 * UNIT);
    }
    time("active, with 10,000 taps asleep", TICKS, "tick", || {
        tap_calls(&mut f);
        f.tick(|_| CLOCK_ONE);
    });
    f.drain_woken();

    let mut cut = 0;
    time("cut and rejoin a 20-pipe segment", 20_000, "pair", || {
        let i = cut % SEGS * PER_SEG + 9;
        cut += 1;
        f.disconnect(n[i], n[i + 1]);
        f.connect(n[i], n[i + 1]).unwrap();
    });

    let mut h = Heat::new();
    let spec = HeatSpec {
        per_degree: 3_000_000_000,
        max_temp: 90_000,
        conductance: 1_000_000_000,
        max_transfer: 50_000_000_000,
        min_gradient: 0,
    };
    let v: Vec<HeatId> = (0..2_000).map(|_| h.add_node(spec, 1500)).collect();
    for i in 0..v.len() {
        if i % 100 > 0 {
            h.connect(v[i - 1], v[i]);
        } else {
            h.set_source(v[i], 9_000_000_000);
            h.set_sink(v[i + 99], 9_000_000_000, 20_000);
        }
    }
    (0..20_000).for_each(|_| h.tick());
    time("heat: 2,000 nodes, all carrying", TICKS, "tick", || h.tick());
    println!("{:?}", h.work());
}
