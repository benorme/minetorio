//! Where the time of `tp_tick` goes on a saved world, for views around its
//! densest chunk: standing still at several radii, then flying across it.
//!
//! `cargo run --release -p tp-ffi --example real <world.tps> [ticks]`

use std::ffi::c_void;
use std::time::Instant;
use tp_base::*;
use tp_ffi::*;
use tp_sim::surface::TileRect;
use tp_sim::*;

fn us(f: impl FnOnce()) -> f64 {
    let s = Instant::now();
    f();
    s.elapsed().as_nanos() as f64 / 1e3
}
fn at(v: &mut [f64], share: f64) -> f64 {
    v.sort_by(f64::total_cmp);
    v[((v.len() - 1) as f64 * share) as usize]
}

/// The chunk with the most belt items, out of all surfaces.
fn densest(w: &World) -> (SurfaceId, (i32, i32)) {
    let mut best = (0, SurfaceId(0), (0, 0));
    for s in (0..).map(SurfaceId).take_while(|s| w.surface(*s).is_some()) {
        for c in w.surface(s).unwrap().chunk_coords() {
            let mut n = 0;
            w.visit_belt_items(s, TileRect { x0: c.0 * CHUNK, y0: c.1 * CHUNK, w: CHUNK, h: CHUNK }, |_| n += 1);
            best = best.max((n, s, c));
        }
    }
    (best.1, best.2)
}

unsafe fn frame(w: *mut c_void) -> (Vec<u32>, usize) {
    let (mut p, mut n) = (std::ptr::null(), 0);
    assert_eq!(tp_frame_acquire(w, 0, &mut p, &mut n), 0);
    ((0..8).map(|i| std::ptr::read_unaligned(p.add(8 + i * 4).cast::<u32>())).collect(), n as usize)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let ticks: usize = args.get(2).map_or(400, |n| n.parse().unwrap());
    let mut plain = World::load(&std::fs::read(&args[1]).unwrap()).unwrap();
    let (s, c) = densest(&plain);
    println!("around chunk {c:?} of surface {}", s.0);
    // What a frame cost when it was read whole every tick.
    for n in [3, 8, 16] {
        let r = TileRect { x0: (c.0 - n) * CHUNK, y0: (c.1 - n) * CHUNK, w: (2 * n + 1) * CHUNK, h: (2 * n + 1) * CHUNK };
        let mut t = [vec![], vec![], vec![]];
        for _ in 0..30 {
            plain.tick();
            t[0].push(us(|| plain.visit_belt_items(s, r, |i| { std::hint::black_box(i); })));
            t[1].push(us(|| plain.visit_arms(s, r, |i| { std::hint::black_box(i); })));
            t[2].push(us(|| plain.visit_anims(s, r, |i| { std::hint::black_box(i); })));
        }
        let [items, arms, machines] = t.map(|mut t| at(&mut t, 0.5));
        println!("read whole, radius {n:2}: items {items:.0} us, arms {arms:.0} us, machines {machines:.0} us");
    }
    drop(plain);
    unsafe {
        let mut w = std::ptr::null_mut();
        assert_eq!(tp_world_load(args[1].as_ptr(), args[1].len() as u32, &mut w), 0);
        let mut events = vec![0u8; 1 << 20];
        // The frame's share, as the core itself times it: (whole call, sim).
        let mut run = |n: usize, mut aim: Box<dyn FnMut(usize) + '_>| {
            let stage_ns = |w| {
                let mut b = [0u8; 512];
                let len = tp_stats(w, b.as_mut_ptr(), 512) as usize;
                let word = |o: usize| u64::from_le_bytes(b[o..o + 8].try_into().unwrap());
                (layout::STATS..len).step_by(8).map(word).sum::<u64>() as f64 / 1e3
            };
            let (mut whole, mut rest, mut changed) = (vec![], vec![], 0);
            for t in 0..n {
                aim(t);
                let before = stage_ns(w);
                let t = us(|| assert_eq!(tp_tick(w), 0));
                whole.push(t);
                rest.push(t - (stage_ns(w) - before));
                changed += frame(w).0[7] as usize;
                while tp_events_drain(w, events.as_mut_ptr(), events.len() as u32) > 0 {}
            }
            (whole, rest, changed / n)
        };
        let look = |cx, cz, near, items| assert_eq!(tp_view_set(w, 0, s.0, cx, cz, near, items), 0);
        for (near, items) in [(3, 3), (8, 8), (16, 16), (8, 3), (16, 3)] {
            look(c.0, c.1, near, items);
            run(20, Box::new(|_| {}));
            let (mut whole, mut rest, changed) = run(ticks, Box::new(|_| {}));
            let (n, len) = frame(w);
            println!(
                "radius {near:2}, items {items:2}: {:6} items {:5} arms {:4} machines {:4} robots {:3} carriages {:4} signals | frame {:6.0} us (95%: {:.0}), tp_tick {:.0} us | {changed} of {} sections changed, buffer {} KB",
                n[0], n[1], n[2], n[3], n[4], n[5], at(&mut rest, 0.5), at(&mut rest, 0.95), at(&mut whole, 0.5), n[6], len / 1024
            );
        }
        for (near, items) in [(3, 3), (8, 3), (8, 8), (16, 3)] {
            look(c.0 - 20, c.1, near, items);
            run(20, Box::new(|_| {}));
            // One chunk east every four ticks: 480 tiles a second.
            let (_, mut rest, _) = run(160, Box::new(|t| look(c.0 - 20 + t as i32 / 4, c.1, near, items)));
            println!(
                "flying, radius {near:2}, items {items:2}: frame {:.0} us median, {:.0} us in ticks that enter chunks, {:.0} us worst",
                at(&mut rest, 0.5), at(&mut rest, 0.88), at(&mut rest, 1.0)
            );
        }
        tp_world_free(w);
    }
}
