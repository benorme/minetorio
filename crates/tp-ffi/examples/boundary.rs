//! What the C boundary costs on top of the sim: 20,000 crafters, 5,000 of them
//! in view.
//!
//! `cargo run --release -p tp-ffi --example boundary`

use std::ffi::c_void;
use std::hint::black_box;
use std::time::Instant;
use tp_base::*;
use tp_ffi::*;
use tp_sim::action::role;
use tp_sim::testing::{protos, Driver};
use tp_sim::World;

/// Machines per row, 3 tiles each; ten sim chunks and a bit.
const ROW: u32 = 107;
const N: u32 = 20_000;
const TICKS: u32 = 2000;

fn median(mut v: Vec<u64>) -> u64 {
    v.sort_unstable();
    v[v.len() / 2]
}

fn time(n: usize, mut f: impl FnMut()) -> u64 {
    median((0..n).map(|_| { let s = Instant::now(); f(); s.elapsed().as_nanos() as u64 }).collect())
}

unsafe fn anims(w: *mut c_void) -> (u32, u32) {
    let (mut p, mut n) = (std::ptr::null(), 0);
    assert_eq!(tp_frame_acquire(w, 0, &mut p, &mut n), 0);
    (std::ptr::read_unaligned(p.add(16).cast::<u32>()), n)
}

fn main() {
    let mut d = Driver::new(protos());
    for i in 0..N {
        d.build(["bench-slow", "bench-mid", "bench-quick"][i as usize % 3], (i % ROW) as i32 * 3, (i / ROW) as i32 * 3);
    }
    d.run(1);
    for i in 0..N {
        d.recipe(EntityId(i), "press-ratchet");
        d.put(EntityId(i), role::INPUT, "plate-blank", 100);
    }
    d.run(1);
    d.events();
    let bytes = d.world.save();
    let file = std::env::temp_dir().join(format!("tp-ffi-bench-{}.tps", std::process::id()));
    std::fs::write(&file, &bytes).unwrap();

    unsafe {
        let path = file.to_str().unwrap();
        let open = || {
            let mut w = std::ptr::null_mut();
            assert_eq!(tp_world_load(path.as_ptr(), path.len() as u32, &mut w), 0);
            w
        };
        // The same world ticked four ways, a tick of each in turn, so that
        // drift in clock speed hits all alike.
        let mut plain = World::load(&bytes).unwrap();
        let mut timed = World::load(&bytes).unwrap();
        timed.set_timing(true);
        let (bare, viewed) = (open(), open());
        // Machines are 3 tiles wide: chunks 1..=9 by 0..=4 hold about 5,000.
        assert_eq!(tp_view_set(viewed, 0, 0, 5, 0, 4, 0), 0);
        let mut ns = [const { Vec::new() }; 4];
        for _ in 0..TICKS {
            let s = Instant::now();
            plain.tick();
            ns[0].push(s.elapsed().as_nanos() as u64);
            let s = Instant::now();
            timed.tick();
            ns[1].push(s.elapsed().as_nanos() as u64);
            let s = Instant::now();
            tp_tick(bare);
            ns[2].push(s.elapsed().as_nanos() as u64);
            let s = Instant::now();
            tp_tick(viewed);
            ns[3].push(s.elapsed().as_nanos() as u64);
        }
        assert_eq!(plain.checksum(), tp_checksum(viewed));
        let m = ns.map(median);
        let (seen, len) = anims(viewed);
        println!("median ns per tick over {TICKS} ticks, {N} crafters:");
        println!("  World::tick                    {:8}", m[0]);
        println!("  World::tick with stage timing  {:8}", m[1]);
        println!("  tp_tick, no view               {:8}  (+{} over World::tick)", m[2], m[2] as i64 - m[0] as i64);
        println!("  tp_tick, {seen} machines in view {:8}  (frame {len} bytes: {} ns)", m[3], m[3] as i64 - m[2] as i64);

        // An empty tick shows the fixed cost of the call.
        let mut idle = World::new(std::sync::Arc::new(protos()), 1);
        std::fs::write(&file, idle.save()).unwrap();
        let empty = open();
        let batch = |f: &mut dyn FnMut()| time(500, || (0..100).for_each(|_| f())) / 100;
        println!("  empty world: World::tick {} ns, tp_tick {} ns", batch(&mut || idle.tick()), batch(&mut || { tp_tick(empty); }));

        // Moving the view rebuilds its list.
        let mut x = 0;
        let moved = time(200, || { x ^= 1; tp_view_set(viewed, 0, 0, 5 + x, 0, 4, 0); tp_tick(viewed); });
        println!("  tp_tick right after the view moved {moved}");

        let mut buf = vec![0u8; 1 << 16];
        let mut chunk = |cx, cz| {
            let mut n = 0;
            let ns = time(5000, || n = black_box(tp_query_chunk(viewed, 0, cx, cz, buf.as_mut_ptr(), buf.len() as u32)));
            (ns, n)
        };
        let ((full, n), (void, _)) = (chunk(3, 3), chunk(500, 500));
        println!("tp_query_chunk: {full} ns with {} entities, {void} ns where nothing is", (n as usize - 2052) / 18);
        let mut small = [0u8; 1024];
        println!("tp_query_entity: {} ns", batch(&mut || { black_box(tp_query_entity(viewed, 77, small.as_mut_ptr(), 1024)); }));
        println!("tp_frame_acquire: {} ns", batch(&mut || { black_box(anims(viewed)); }));
        for w in [bare, viewed, empty] { tp_world_free(w); }
    }
    std::fs::remove_file(&file).unwrap();
}
