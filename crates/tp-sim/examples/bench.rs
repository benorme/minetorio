//! 200,000 crafters: 60 % crafting, 30 % with full output, 10 % starved. A
//! scripted feeder stands in for inserters and is not part of the timing.
//!
//! `cargo run --release -p tp-sim --example bench`

use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::Instant;
use tp_base::*;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

struct Counting;
static ALLOCS: AtomicU64 = AtomicU64::new(0);
// SAFETY: forwards to the system allocator unchanged.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        ALLOCS.fetch_add(1, Relaxed);
        System.alloc(l)
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        System.dealloc(p, l)
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        ALLOCS.fetch_add(1, Relaxed);
        System.realloc(p, l, n)
    }
}
#[global_allocator]
static GLOBAL: Counting = Counting;

const N: u32 = 200_000;
/// The feeder visits each running machine once per this many ticks.
const ROUND: u32 = 200;

fn main() {
    let mut d = Driver::new(t::protos());
    // Kinds are mixed so that running machines are scattered in memory.
    let mut rng = Rng::new(1);
    let roles: Vec<u32> = (0..N).map(|_| rng.below(10)).collect();
    for i in 0..N {
        let kind = ["bench-slow", "bench-mid", "bench-quick"][i as usize % 3];
        d.build(kind, i as i32 % 500 * 3, i as i32 / 500 * 3);
    }
    d.run(1);
    (0..N).for_each(|i| d.recipe(EntityId(i), "press-ratchet"));
    d.run(1);
    d.events();
    let plates = d.stack("plate-blank", 100);
    let full: Vec<EntityId> = (0..N).filter(|&i| (6..9).contains(&roles[i as usize])).map(EntityId).collect();
    let mut running: Vec<EntityId> = (0..N).filter(|&i| roles[i as usize] < 6).map(EntityId).collect();
    for i in (1..running.len()).rev() {
        running.swap(i, rng.below(i as u32 + 1) as usize);
    }

    let feed = |w: &mut World, tick: u64| {
        let k = (tick % ROUND as u64) as usize;
        for &e in running.iter().skip(k).step_by(ROUND as usize) {
            t::take(w, e, 100);
            t::put(w, e, plates);
        }
    };
    for tick in 0..6400 {
        if tick % 3200 == 0 {
            for &e in &full {
                t::put(&mut d.world, e, plates);
            }
        }
        feed(&mut d.world, tick);
        d.world.tick();
    }
    let mut states = [0u32; 5];
    (0..N).for_each(|i| states[d.world.crafter_view(EntityId(i)).unwrap().state as usize] += 1);
    println!("states: waiting {} crafting {} output-full {}", states[1], states[2], states[3]);

    let measure = |d: &mut Driver, ticks: u64| {
        let (mut ns, mut worst, mut allocs) = (0u64, 0u64, 0);
        for tick in 0..ticks {
            feed(&mut d.world, tick);
            let (a, s) = (ALLOCS.load(Relaxed), Instant::now());
            d.world.tick();
            let e = s.elapsed().as_nanos() as u64;
            allocs += ALLOCS.load(Relaxed) - a;
            ns += e;
            worst = worst.max(e);
        }
        (ns / ticks, worst, allocs)
    };
    for round in 0..3 {
        d.world.set_timing(false);
        let (mean, worst, allocs) = measure(&mut d, 2000);
        let s = d.world.stage_times();
        let (fired, woken) = (s.events_fired / s.ticks, s.woken / s.ticks);
        println!(
            "run {round}: {mean} ns/tick (worst {worst}), {fired} finishes and {woken} wakes per tick, {} ns per finish, {allocs} allocations",
            mean / fired.max(1)
        );
    }
    d.world.set_timing(true);
    measure(&mut d, 2000);
    let s = d.world.stage_times();
    println!("ns per tick by stage [actions power deadlines belts wake fluids circuits trains robots]:");
    println!("  {:?}", s.ns.map(|n| n / s.ticks));

    println!("bytes per crafter:");
    let mut total = 0;
    for (what, bytes) in d.world.heap_report() {
        println!("  {what:12} {:6.1}", bytes as f64 / N as f64);
        total += bytes;
    }
    println!("  {:12} {:6.1}", "total", total as f64 / N as f64);
    let s = Instant::now();
    let sum = d.world.checksum();
    println!("checksum {sum:016x} in {} us", s.elapsed().as_micros());
    let s = Instant::now();
    let bytes = d.world.save();
    println!("save: {} bytes in {} us", bytes.len(), s.elapsed().as_micros());
}
