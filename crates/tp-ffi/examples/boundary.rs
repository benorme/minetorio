//! What the C boundary costs on top of the sim, for a view of 20,000 belt
//! items, 500 arms and 500 machines, alone and inside a world 20 times larger.
//!
//! `cargo run --release -p tp-ffi --example boundary`

use std::ffi::c_void;
use std::hint::black_box;
use std::sync::Arc;
use std::time::Instant;
use tp_base::*;
use tp_ffi::*;
use tp_sim::action::role;
use tp_sim::testing::protos;
use tp_sim::{Day, EntityInfo, World, WorldBuilder};

const TICKS: u32 = 1500;
const ROWS: i32 = 20;
const LENGTH: i32 = 250;

fn median(mut v: Vec<u64>) -> u64 {
    v.sort_unstable();
    v[v.len() / 2]
}
fn clock(f: impl FnOnce()) -> u64 {
    let s = Instant::now();
    f();
    s.elapsed().as_nanos() as u64
}
fn time(n: usize, mut f: impl FnMut()) -> u64 {
    median((0..n).map(|_| clock(&mut f)).collect())
}

/// `copies` identical yards of 250 x 50 tiles, one below the other. The view
/// covers the first.
fn yard(copies: i32) -> World {
    let p = Arc::new(protos());
    let mut b = tp_sim::testing::builder(p.clone(), 1);
    let s = b.surface("yard", Pos::new(0, 0), Day::default());
    b.free_power(s);
    let item = |n: &str, count| ItemStack { item: p.item(n).unwrap(), quality: QualityId(0), count };
    for k in 0..copies {
        let top = k * 320;
        let put = |b: &mut WorldBuilder, name: &str, x: i32, y: i32, dir: Dir| {
            let proto = p.entity(name).unwrap();
            let (w, h) = p.entities[proto.idx()].size(dir);
            let pos = Pos::new(x * FX + w * FX / 2, (top + y) * FX + h * FX / 2);
            b.entity(EntityInfo { pos, proto, surface: s, dir, quality: QualityId(0), force: tp_sim::testing::PLAYER }).unwrap()
        };
        for y in 0..ROWS {
            for x in 0..LENGTH {
                let id = put(&mut b, "slatway", x, y, Dir::E);
                for at in [0, 128] {
                    b.line_item(id, 0, at, item("ratchet", 1));
                    b.line_item(id, 1, at, item("plate-blank", 1));
                }
            }
        }
        for i in 0..500 {
            // An arm that swings all the time, from bin to bin.
            let (x, y) = (i % LENGTH, 21 + i / LENGTH * 4);
            let from = put(&mut b, "bin", x, y, Dir::N);
            put(&mut b, "claw", x, y + 1, Dir::N);
            put(&mut b, "bin", x, y + 2, Dir::N);
            (0..40).for_each(|n| assert!(b.slot(from, role::MAIN, n, item("plate-blank", 100))));
            let bench = put(&mut b, "bench-mid", i % 80 * 3, 30 + i / 80 * 3, Dir::N);
            assert!(b.recipe(bench, p.recipe("press-ratchet").unwrap(), QualityId(0)));
            assert!(b.slot(bench, role::INPUT, 0, item("plate-blank", 100)));
        }
    }
    b.finish()
}

unsafe fn open(bytes: &[u8]) -> *mut c_void {
    let file = std::env::temp_dir().join(format!("tp-ffi-bench-{}.tps", std::process::id()));
    std::fs::write(&file, bytes).unwrap();
    let (path, mut w) = (file.to_str().unwrap(), std::ptr::null_mut());
    assert_eq!(tp_world_load(path.as_ptr(), path.len() as u32, &mut w), 0);
    std::fs::remove_file(&file).unwrap();
    w
}

unsafe fn frame(w: *mut c_void) -> [u32; 4] {
    let (mut p, mut n) = (std::ptr::null(), 0);
    assert_eq!(tp_frame_acquire(w, 0, &mut p, &mut n), 0);
    let at = |o: usize| std::ptr::read_unaligned(p.add(o).cast::<u32>());
    [at(8), at(12), at(16), n]
}

fn main() {
    unsafe {
        for copies in [1, 20] {
            let world = yard(copies);
            println!("{} entities:", world.entities().len());
            let bytes = world.save();
            let mut plain = World::load(&bytes).unwrap();
            let (bare, viewed, aside) = (open(&bytes), open(&bytes), open(&bytes));
            assert_eq!(tp_view_set(viewed, 0, 0, 4, 4, 4, 0), 0);
            // The same size of view over nothing at all.
            assert_eq!(tp_view_set(aside, 0, 0, -1000, 4, 4, 0), 0);
            // A tick of each in turn, so that noise hits all alike.
            let mut ns = [const { Vec::new() }; 4];
            for _ in 0..TICKS {
                ns[0].push(clock(|| plain.tick()));
                ns[1].push(clock(|| { tp_tick(bare); }));
                ns[2].push(clock(|| { tp_tick(viewed); }));
                ns[3].push(clock(|| { tp_tick(aside); }));
            }
            assert_eq!(plain.checksum(), tp_checksum(viewed));
            // Differences tick by tick: the ticks themselves vary a lot.
            let extra = |a: usize, b: usize| {
                let mut d: Vec<i64> = ns[a].iter().zip(&ns[b]).map(|(a, b)| *a as i64 - *b as i64).collect();
                d.sort_unstable();
                d[d.len() / 2]
            };
            let [items, arms, machines, len] = frame(viewed);
            println!("  World::tick {} ns; tp_tick adds {} ns", median(ns[0].clone()), extra(1, 0));
            println!("  frame of {items} items, {arms} arms, {machines} machines ({len} bytes): {} ns", extra(2, 1));
            println!("  frame of an empty view: {} ns", extra(3, 1));
            let mut buf = vec![0u8; 1 << 17];
            for (what, cx, cz) in [("dense belt", 2, 0), ("machine", 2, 1), ("missing", 500, 500)] {
                let mut n = 0;
                let ns = time(3000, || n = black_box(tp_query_chunk(viewed, 0, cx, cz, buf.as_mut_ptr(), buf.len() as u32)));
                println!("  tp_query_chunk, {what} chunk: {ns} ns, {} entities", (n as usize - 2056) / 18);
            }
            println!("  tp_stats: {} ns", time(1000, || { tp_stats(viewed, buf.as_mut_ptr(), 1024); }));
            for (what, id) in [("belt", 100), ("arm", 5001), ("machine", 5003)] {
                let ns = time(1000, || { assert!(tp_query_entity(viewed, id, buf.as_mut_ptr(), 4096) > 0); });
                println!("  tp_query_entity, {what}: {ns} ns");
            }
            for w in [bare, viewed, aside] {
                tp_world_free(w);
            }
        }
    }
}
