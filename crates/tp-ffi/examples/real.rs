//! Where a tick goes on a saved world, for views around its densest chunk.
//!
//! `cargo run --release -p tp-ffi --example real <world.tps> [ticks]`
use std::hint::black_box;
use std::time::Instant;
use tp_base::*;
use tp_sim::surface::TileRect;
use tp_sim::*;

fn ns(f: impl FnOnce()) -> f64 { let s = Instant::now(); f(); s.elapsed().as_nanos() as f64 / 1e3 }
fn median(mut v: Vec<f64>) -> f64 { v.sort_by(f64::total_cmp); v[v.len() / 2] }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let ticks: usize = a.get(2).map_or(300, |n| n.parse().unwrap());
    let mut w = World::load(&std::fs::read(&a[1]).unwrap()).unwrap();
    let mut best = (0, SurfaceId(0), (0, 0));
    for s in (0..).map(SurfaceId).take_while(|s| w.surface(*s).is_some()) {
        for c in w.surface(s).unwrap().chunk_coords() {
            let r = TileRect { x0: c.0 * 32, y0: c.1 * 32, w: 32, h: 32 };
            let mut n = 0;
            w.visit_belt_items(s, r, |_| n += 1);
            best = best.max((n, s, c));
        }
    }
    println!("densest chunk {:?} of surface {} ({} items), name {:?}", best.2, best.1 .0, best.0, w.surface_info(best.1).unwrap().0);
    let (s, c) = (best.1, best.2);
    let mut ev = vec![];
    for _ in 0..300 { w.tick(); w.drain_events(&mut ev); ev.clear(); }
    println!("tick alone: {:.0} us", median((0..ticks).map(|_| ns(|| w.tick())).collect()));
    for n in [3, 8, 16] {
        let r = TileRect { x0: (c.0 - n) * 32, y0: (c.1 - n) * 32, w: (2 * n + 1) * 32, h: (2 * n + 1) * 32 };
        let (mut t, mut k) = ([vec![], vec![], vec![], vec![]], [0; 4]);
        for _ in 0..ticks {
            t[0].push(ns(|| w.tick()));
            k = [0; 4];
            t[1].push(ns(|| w.visit_belt_items(s, r, |i| { k[0] += 1; k[3] += (i.vx != 0 || i.vy != 0) as u32; black_box(i); })));
            t[2].push(ns(|| w.visit_arms(s, r, |i| { k[1] += 1; black_box(i); })));
            t[3].push(ns(|| w.visit_anims(s, r, |i| { k[2] += 1; black_box(i); })));
        }
        let m = t.map(median);
        println!("radius {n:2}: {} items ({} moving) {:.0} us | {} arms {:.0} us | {} machines {:.0} us | tick {:.0} us", k[0], k[3], m[1], k[1], m[2], k[2], m[3], m[0]);
    }
}
