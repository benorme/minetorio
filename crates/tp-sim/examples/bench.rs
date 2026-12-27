//! A large factory running steadily: 150,000 belt tiles with about a million
//! items, 25,000 arms, 10,000 crafters, 2,000 drills, 20 grids of which 5 brown out.
//!
//! `cargo run --release -p tp-sim --example bench`

use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::sync::Arc;
use std::time::Instant;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::entity::EntityInfo;
use tp_sim::testing as t;
use tp_sim::timing::STAGES;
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

const S: SurfaceId = SurfaceId(0);
const GRIDS: i32 = 20;
/// Rows per grid, and tiles per belt of a row.
const ROWS: i32 = 25;
const LEN: i32 = 146;

struct Site {
    b: WorldBuilder,
    protos: Arc<Prototypes>,
    rng: Rng,
}
impl Site {
    fn put(&mut self, name: &str, x: i32, y: i32, dir: Dir) -> EntityId {
        let proto = self.protos.entity(name).unwrap();
        let (w, h) = self.protos.entities[proto.idx()].size(dir);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        let info = EntityInfo { pos, proto, surface: S, dir, quality: QualityId(0), force: ForceId(0) };
        self.b.entity(info).unwrap_or_else(|e| panic!("{name} at {x},{y}: {e:?}"))
    }
    fn stack(&self, item: &str, count: u32) -> ItemStack {
        ItemStack { item: self.protos.item(item).unwrap(), quality: QualityId(0), count }
    }
}

/// A row, top to bottom: supply loop (two belts), arms, crafters, arms, output
/// loop. Loops keep a million items moving for as long as the bench runs.
fn row(s: &mut Site, y: i32, kinds: &mut [u32; 5], last: &mut Option<EntityId>) {
    let plate = s.stack("plate-blank", 1);
    let ring = |s: &mut Site, y: i32, full: bool, item: ItemStack| {
        for x in 0..LEN {
            let a = s.put("slatway", x, y, if x == LEN - 1 { Dir::S } else { Dir::E });
            let b = s.put("slatway", x, y + 1, if x == 0 { Dir::N } else { Dir::W });
            if full {
                for (e, end) in [(a, x == LEN - 1), (b, x == 0)] {
                    // Seven of eight places taken: dense, but always moving.
                    let n = if end { 1 } else if x % 2 == 0 { 4 } else { 3 };
                    for k in 0..2 {
                        (0..n).for_each(|i| s.b.line_item(e, k, i * 64, item));
                    }
                }
            }
        }
        2 * LEN as u32
    };
    kinds[0] += ring(s, y, true, plate);
    // Crafters take a plate off the loop and put one back, so the load is the
    // same for as long as this runs.
    for k in 0..10 {
        let x = k * 14;
        for (dx, kind) in [(0, "bench-mid"), (4, "bench-slow")] {
            let e = s.put(kind, x + dx, y + 3, Dir::N);
            let r = s.protos.recipe("polish").unwrap();
            s.b.recipe(e, r, QualityId(0));
            // Out of step, or all the work would fall on the same few ticks.
            let done = Some(s.rng.below(1000) as f64 / 1000.0);
            s.b.craft(e, build::CraftProgress { done, ..Default::default() });
            kinds[2] += 1;
            s.put("claw", x + dx, y + 2, Dir::N);
            s.put("claw", x + dx + 1, y + 2, Dir::S);
            kinds[1] += 2;
        }
        // One arm from bin to bin, with enough for the whole run.
        let from = s.put("bin", x + 1, y + 7, Dir::N);
        let arm = s.put("claw", x + 2, y + 7, Dir::W);
        let hand = Pos::new(s.rng.below(256) as i32 - 128, -200);
        s.b.arm(arm, build::ArmSetup { hand: Some(hand), ..Default::default() });
        s.put("bin", x + 3, y + 7, Dir::N);
        kinds[1] += 1;
        let ratchets = s.stack("ratchet", 50);
        (0..40).for_each(|i| assert!(s.b.slot(from, role::MAIN, i, ratchets)));
        let m = s.put("mast-wide", x + 8, y + 4, Dir::N);
        if let Some(l) = *last {
            s.b.wire(l, m);
        }
        *last = Some(m);
    }
    // Drills feed an open belt that ends in bins by way of arms.
    for x in 0..8 {
        s.put("slatway", x, y + 12, Dir::E);
        kinds[0] += 1;
    }
    for k in 0..4 {
        let e = s.put("auger", 9 + k * 3, y + 9, Dir::N);
        let done = (1 + s.rng.below(999)) as f64 / 1000.0;
        s.b.drill(e, done, 0);
        s.put("bin", 10 + k * 3, y + 8, Dir::N);
        kinds[3] += 1;
    }
    let ore = s.protos.resource("murk-seam").unwrap();
    for x in 8..23 {
        (8..13).for_each(|dy| s.b.ore(S, x, y + dy, ore, 1_000_000));
    }
    let m = s.put("mast-wide", 24, y + 9, Dir::N);
    s.b.wire(last.unwrap(), m);
    *last = Some(m);
}

/// The test prototypes with numbers for a big layout.
fn protos() -> Prototypes {
    let mut p = t::protos();
    let rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    let mut rows = rows;
    let mast = rows.iter().find(|r| r.0 == "mast").unwrap().1.clone();
    let data = proto::EntityData::Pole { wire_reach: 40 * FX, supply: 8 * FX };
    rows.push(("mast-wide".into(), proto::EntityProto { data, ..mast }));
    p.entities = proto::Table::new(rows).unwrap();
    let mut rows: Vec<_> = p.recipes.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    let mut polish = rows.iter().find(|r| r.0 == "press-ratchet").unwrap().1.clone();
    polish.ingredients[0].count = 1;
    polish.products[0].item = polish.ingredients[0].item;
    polish.energy = 1.0;
    rows.push(("polish".into(), polish));
    p.recipes = proto::Table::new(rows).unwrap();
    p.index();
    p
}

fn main() {
    let protos = Arc::new(protos());
    let start = Instant::now();
    let mut b = WorldBuilder::new(protos.clone(), 1);
    b.surface("bench", Pos::new(0, 0), Day::default());
    let mut s = Site { b, protos, rng: Rng::new(5) };
    let mut kinds = [0u32; 5];
    let mut dynamos = vec![];
    for g in 0..GRIDS {
        let mut last = None;
        for r in 0..ROWS {
            row(&mut s, (g * (ROWS + 2) + r) * 14, &mut kinds, &mut last);
        }
        // Power for the grid; its output is set once the demand is known.
        let y = (g * (ROWS + 2) + ROWS) * 14;
        let m = s.put("mast-wide", 5, y, Dir::N);
        s.b.wire(last.unwrap(), m);
        dynamos.push(s.put("dynamo", 0, y + 1, Dir::N));
        kinds[4] += 1;
    }
    assert_eq!(s.b.ignored, 0);
    let mut w = s.b.finish();
    println!("built in {} ms", start.elapsed().as_millis());
    let net = w.belt_net(S).unwrap().stats();
    println!(
        "{} belt tiles, {} items, {} arms, {} crafters, {} drills, {} grids",
        kinds[0], net.items, kinds[1], kinds[2], kinds[3], kinds[4]
    );
    let grids = w.grid().power().networks().filter(|n| w.grid().power().poles(*n).next().is_some()).count();
    assert_eq!(grids, GRIDS as usize);

    dynamos.iter().for_each(|d| t::set_generator_output(&mut w, *d, 1 << 43));
    for _ in 0..3000 {
        w.tick();
    }
    for d in dynamos.iter().skip(3).step_by(4) {
        // Every fourth grid gets a tenth less than it asks for.
        let n = w.networks_of(*d)[0];
        let need: u64 = w.grid().power().demand(n).iter().sum();
        t::set_generator_output(&mut w, *d, need / 10 * 9);
    }
    for _ in 0..1000 {
        w.tick();
    }
    let mut best = [u64::MAX; STAGES + 1];
    let mut all: Vec<[u64; STAGES + 1]> = vec![];
    let allocs = ALLOCS.load(Relaxed);
    w.set_timing(true);
    let n = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(2000);
    let (mut events, mut woken) = (0, 0);
    for _ in 0..n {
        let before = w.stage_times().clone();
        let t0 = Instant::now();
        w.tick();
        let total = t0.elapsed().as_nanos() as u64;
        let now = w.stage_times();
        let mut row = [0; STAGES + 1];
        for i in 0..STAGES {
            row[i] = now.ns[i] - before.ns[i];
        }
        row[STAGES] = total;
        events += now.events_fired + now.popped - before.events_fired - before.popped;
        woken += now.woken - before.woken;
        for i in 0..=STAGES {
            best[i] = best[i].min(row[i]);
        }
        all.push(row);
    }
    let allocs = ALLOCS.load(Relaxed) - allocs;
    println!("{:10} {:>8} {:>8} {:>8} {:>8}  ms per tick over {n} ticks", "stage", "best", "median", "mean", "worst");
    let names = ["actions", "power", "deadlines", "belts", "wake", "fluids", "circuits", "trains", "robots", "total"];
    for (i, name) in names.iter().enumerate() {
        let mut v: Vec<u64> = all.iter().map(|r| r[i]).collect();
        v.sort_unstable();
        let ms = |ns: u64| ns as f64 / 1e6;
        let mean = v.iter().sum::<u64>() / v.len() as u64;
        println!("{name:10} {:8.3} {:8.3} {:8.3} {:8.3}", ms(best[i]), ms(v[v.len() / 2]), ms(mean), ms(v[v.len() - 1]));
    }
    println!("{} timer events and {} wakes per tick, {} allocations in all", events / n, woken / n, allocs);
    for (what, bytes) in w.heap_report() {
        println!("{what:12} {:8.1} MB", bytes as f64 / 1e6);
        if what == "inserters" {
            println!("  {:.0} bytes per arm in its own rows", bytes as f64 / kinds[1] as f64);
        }
    }
    let busy = |id| w.crafter_view(id).is_some_and(|v| v.state == CrafterState::Crafting);
    let working = w.entities().iter().filter(|(id, _)| busy(*id)).count();
    println!("{working} crafters at work, {} polished, {} awake lane segments", w.stats().made(w.protos().item("plate-blank").unwrap()), w.belt_net(S).unwrap().stats().awake);
    let t0 = Instant::now();
    let sum = w.checksum();
    println!("checksum {sum:016x} in {} ms", t0.elapsed().as_millis());
    let t0 = Instant::now();
    let bytes = w.save();
    println!("save {} MB in {} ms", bytes.len() / 1_000_000, t0.elapsed().as_millis());
    // --- circuits ---
    circuits(n.min(2000));
}

// --- circuits ---
/// 4,000 counters, each stepping every tick; 50,000 idle combinators; 2,000
/// arms held to a chest level; 20,000 stopped arms; 2,000 lamps on counters;
/// 500 belt pieces read one by one and 20 loops of 80 pieces read whole.
fn circuits(n: u64) {
    use tp_circuit::*;
    use tp_sim::control::*;
    let p = Arc::new(tp_sim::testing_circuits::protos());
    let mut b = WorldBuilder::new(p.clone(), 1);
    b.surface("bench", Pos::new(0, 0), tp_sim::Day::default());
    b.free_power(S);
    let mut s = Site { b, protos: p.clone(), rng: Rng::new(9) };
    let (a, one) = (p.signals.named("sig-a"), p.signals.named("sig-b"));
    let ratchet = p.signals.item(p.item("ratchet").unwrap(), QualityId(0));
    let sum = |x: Operand, op, y: Operand, output| Params::Arithmetic { first: x, op, second: y, output };
    let when = |first, cmp, k| Control { gated: true, when: Condition::new(first, cmp, Operand::constant(k)), ..Default::default() };
    let reads = |reads| Control { reads, ..Default::default() };
    let sig = Operand::signal;
    let mut clocks = vec![];
    for c in 0..400 {
        let ring: Vec<_> = (0..10).map(|k| s.put("reckoner", c % 40 * 11 + k, c / 40 * 3, Dir::N)).collect();
        for (k, &e) in ring.iter().enumerate() {
            s.b.combinator(e, sum(sig(a), Op::Add, Operand::constant(1), a), &[(a, k as i32)]);
            s.b.signal_wire((e, 1), (e, 0), Wire::Red);
        }
        for k in 0..5 {
            let l = s.put("glim", c % 40 * 11 + k, c / 40 * 3 + 2, Dir::N);
            s.b.control(l, when(a, Cmp::Lt, 100 * k), None);
            s.b.signal_wire((l, 0), (ring[0], 0), Wire::Red);
        }
        clocks.push(ring[0]);
    }
    for i in 0..50_000 {
        let e = s.put("reckoner", i % 400, 40 + i / 400 * 2, Dir::N);
        s.b.combinator(e, sum(sig(one), Op::Mul, Operand::constant(3), one), &[]);
        s.b.signal_wire((e, 0), (clocks[i as usize % 400], 0), Wire::Red);
    }
    let stock = s.stack("ratchet", 50);
    for i in 0..22_000 {
        let (x, y) = (i % 130 * 3, 300 + i / 130);
        let (from, arm, to) = (s.put("bin", x, y, Dir::N), s.put("claw", x + 1, y, Dir::W), s.put("bin", x + 2, y, Dir::N));
        (0..40).for_each(|k| assert!(s.b.slot(from, role::MAIN, k, stock)));
        let busy = i % 11 == 0;
        s.b.control(arm, when(ratchet, Cmp::Lt, if busy { 1 << 20 } else { 0 }), Some(busy));
        s.b.control(to, reads(read::CONTENTS), None);
        s.b.signal_wire((arm, 0), (to, 0), Wire::Red);
    }
    for r in 0..45 {
        let y = 500 + r * 3;
        let mut ring = vec![];
        for x in 0..40 {
            let top = s.put("slatway", x, y, if x == 39 { Dir::S } else { Dir::E });
            let low = s.put("slatway", x, y + 1, if x == 0 { Dir::N } else { Dir::W });
            for (e, end) in [(top, x == 39), (low, x == 0)] {
                (0..if end { 1 } else { 3 }).for_each(|i| s.b.line_item(e, (x % 2) as u8, i * 64, stock_one(&s)));
            }
            ring.extend([top, low]);
        }
        let read = if r < 20 { vec![ring[0]] } else { ring.into_iter().take(20).collect() };
        for e in read {
            let bits = if r < 20 { read::CONTENTS | read::WHOLE_BELT } else { read::CONTENTS };
            s.b.control(e, reads(bits), None);
            s.b.signal_wire((e, 0), (clocks[0], 0), Wire::Green);
        }
    }
    assert_eq!(s.b.ignored, 0);
    let mut w = s.b.finish();
    (0..1000).for_each(|_| w.tick());
    w.set_timing(true);
    let allocs = ALLOCS.load(Relaxed);
    let mut v: Vec<u64> = Vec::with_capacity(n as usize);
    for _ in 0..n {
        let before = w.stage_times().ns[Stage::Circuits as usize];
        w.tick();
        v.push(w.stage_times().ns[Stage::Circuits as usize] - before);
    }
    let allocs = ALLOCS.load(Relaxed) - allocs;
    v.sort_unstable();
    let ms = |ns: u64| ns as f64 / 1e6;
    let t = w.stage_times();
    println!("circuit-heavy world, {} entities", w.entities().len());
    println!("circuits   {:8.3} best {:8.3} median {:8.3} worst  ms per tick over {n} ticks", ms(v[0]), ms(v[v.len() / 2]), ms(v[v.len() - 1]));
    println!("{} emitters sampled and {} things evaluated per tick, {allocs} allocations in all", t.sampled / t.ticks, t.evaluated / t.ticks);
}
fn stock_one(s: &Site) -> ItemStack {
    s.stack("ratchet", 1)
}
