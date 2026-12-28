//! A large factory running steadily: 150,000 belt tiles with about a million
//! items, 25,000 arms, 10,000 crafters, 2,000 drills, 20 grids of which 5 brown out.
//! Beside it 20,000 pipes, 500 pumps and 2,000 crafters passing fluid round in
//! loops, on the power of a steam plant.
//!
//! `cargo run --release -p tp-sim --example bench [ticks]`
//!
//! With `combat` as the first argument: a front of 9,000 turrets.
//! With `rail` as the first argument: 500 trains on one connected network. With
//! `space`: seven platforms, parked beside 1,000 silos, then under way.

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

// --- robots ---
#[path = "support/robots.rs"]
mod robots;
// --- combat ---
#[path = "support/combat.rs"]
mod combat;
// --- space ---
#[path = "support/space.rs"]
mod space;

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
    /// Masts at the west end of each row of the fluid field.
    heads: Vec<EntityId>,
}
impl Site {
    fn put(&mut self, name: &str, x: i32, y: i32, dir: Dir) -> EntityId {
        let proto = self.protos.entity(name).unwrap();
        let (w, h) = self.protos.entities[proto.idx()].size(dir);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        let info = EntityInfo { pos, proto, surface: S, dir, quality: QualityId(0), force: tp_sim::testing::PLAYER };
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

// --- fluids ---

/// Two crafters turn gruel to ichor, a shunt passes it on, two turn it back.
fn fluid_block(s: &mut Site, x: i32, y: i32) -> EntityId {
    let ducts = |s: &mut Site, from: (i32, i32), to: (i32, i32)| {
        let mut first = None;
        for j in from.1..=to.1 {
            for i in from.0..=to.0 {
                let e = s.put("duct", x + i, y + j, Dir::N);
                first.get_or_insert(e);
            }
        }
        first.unwrap()
    };
    let gruel = ducts(s, (0, 0), (12, 0));
    ducts(s, (0, -1), (4, -1));
    ducts(s, (12, 1), (12, 8));
    ducts(s, (6, 8), (11, 8));
    ducts(s, (0, 4), (3, 4));
    ducts(s, (6, 4), (9, 4));
    s.put("shunt", x + 4, y + 4, Dir::E);
    for (dx, dy, recipe) in [(0, 1, "t-stew"), (3, 1, "t-stew"), (6, 5, "u-return"), (9, 5, "u-return")] {
        let e = s.put("bench-wet", x + dx, y + dy, Dir::N);
        s.b.recipe(e, s.protos.recipe(recipe).unwrap(), QualityId(0));
        let done = (dy == 1).then(|| s.rng.below(1000) as f64 / 1000.0);
        s.b.craft(e, build::CraftProgress { done, ..Default::default() });
    }
    s.b.segment(gruel, 0, tp_sim::testing_fluids::GRUEL, 1500 << 16, 1500);
    s.put("mast-wide", x + 8, y + 2, Dir::N)
}

/// A row of scalders with two whirlers each, fed by one dredge.
fn plant_row(s: &mut Site, x: i32, y: i32, n: i32, last: &mut EntityId) {
    let dredge = s.put("dredge", x, y, Dir::N);
    s.b.pump_source(dredge, tp_sim::testing_fluids::GRUEL);
    (1..12).for_each(|j| { s.put("duct", x, y + j, Dir::N); });
    let bricks = s.stack("peat-brick", 50);
    for k in 0..n {
        let x = x + 1 + k * 7;
        let e = s.put("scalder", x, y + 11, Dir::S);
        s.b.slot(e, role::FUEL, 0, bricks);
        (3..7).for_each(|i| { s.put("duct", x + i, y + 11, Dir::N); });
        (1..6).for_each(|i| { s.put("duct", x + i, y + 13, Dir::N); });
        s.put("whirler", x, y + 14, Dir::N);
        s.put("whirler", x + 4, y + 14, Dir::N);
        let m = s.put("mast-wide", x + 3, y + 14, Dir::N);
        s.b.wire(*last, m);
        *last = m;
    }
}

fn fluid_field(s: &mut Site) {
    let mut last = None;
    for k in 0..500 {
        let m = fluid_block(s, 200 + k % 20 * 14, k / 20 * 11);
        if let Some(l) = last.filter(|_| k % 20 > 0) {
            s.b.wire(l, m);
        }
        // The first of each row hangs on the first of the row above.
        if k % 20 == 0 {
            if let Some(up) = s.heads.last() {
                s.b.wire(*up, m);
            }
            s.heads.push(m);
        }
        last = Some(m);
    }
    for row in 0..4 {
        // Each row starts at the west end again.
        let m = s.put("mast-wide", 190, 275 + row * 22, Dir::N);
        s.b.wire(*s.heads.last().unwrap(), m);
        s.heads.push(m);
        let mut last = m;
        plant_row(s, 200, 280 + row * 22, 20, &mut last);
    }
}

/// The test prototypes with numbers for a big layout.
fn protos() -> Prototypes {
    let mut p = tp_sim::testing_fluids::protos();
    // Enough in one stack for the whole run.
    let mut items: Vec<_> = p.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
    items.iter_mut().filter(|i| i.0 == "peat-brick").for_each(|i| i.1.fuel_value *= 100);
    p.items = proto::Table::new(items).unwrap();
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

// --- rail ---
/// 50 rings of 1,200 tiles of track side by side, linked both ways to their
/// neighbours, with 10 trains each. They shuttle between the two sides of their ring; every
/// tenth ring lends one train to its neighbour.
fn rail(ticks: usize) {
    use tp_sim::rail_build::{CarSetup, StopSetup, TrainSetup};
    use tp_sim::rail_sched::{TrainRecord, TrainSchedule, WaitCond, WaitFor};
    use tp_sim::rail_testing::{rail_protos, Pen};
    const RINGS: i32 = 50;
    let protos = Arc::new(rail_protos());
    let mut b = tp_sim::testing::builder(protos.clone(), 1);
    b.surface("bench", Pos::new(0, 0), Day::default());
    let info = |n: &str, pos, dir| EntityInfo {
        pos, proto: protos.entity(n).unwrap(), surface: S, dir, quality: QualityId(0), force: tp_sim::testing::PLAYER,
    };
    let mut laid = vec![];
    let mut names = vec![];
    let mut spots = vec![];
    let mut y = 0;
    let mut link: Option<(Pen, Pen)> = None;
    for i in 0..RINGS {
        let mut p = Pen::new(0, y, Dir::E);
        let mut down = None;
        for side in 0..2 {
            for k in 0..15 {
                // Places to leave for the next ring and to come from it, clear
                // of the stops.
                if side == 1 && k == 2 {
                    down = Some(p.clone());
                }
                p.ahead(10);
                if (4..12).contains(&k) && k % 2 == 0 {
                    p.stop();
                    names.push(format!("yard-{i}-{side}"));
                }
                p.ahead(8).signal(k == 1 || k == 12).ahead(2);
                if k % 3 == 1 {
                    let back = if side == 0 { -5 } else { 5 };
                    spots.push((Pos::new(p.at.x + back * FX, p.at.y), p.heading, i));
                }
            }
            p.quarter(1).quarter(1).signal(false);
        }
        assert_eq!(p.at, Pos::new(0, y * FX));
        if let Some((from, to)) = link.take() {
            // Down from the ring above, and back up to it.
            let (mut a, mut c) = (Pen { laid: vec![], ..from }, Pen { laid: vec![], ..to });
            a.quarter(-1).quarter(-1);
            c.quarter(-1).quarter(-1);
            assert_eq!((a.at.y, c.heading), (y * FX, Dir::W));
            laid.extend(a.laid);
            laid.extend(c.laid);
        }
        let turn = { let mut t = Pen::new(0, 0, Dir::E); t.quarter(1).quarter(1); t.at.y / FX };
        let mut up = Pen::new(520, y + 2 * turn, Dir::E);
        up.laid.clear();
        link = down.map(|d| (d, up));
        laid.extend(p.laid);
        y += 2 * turn;
    }
    laid.sort_by_key(|l| !l.name.contains("tieway"));
    let mut n = 0;
    for l in &laid {
        let id = b.entity(info(&l.name, l.pos, l.dir)).unwrap_or_else(|e| panic!("{l:?}: {e:?}"));
        if l.name == "halt" {
            b.stop_settings(id, &StopSetup { name: names[n].clone(), limit: u32::MAX, priority: 50, enabled: true });
            n += 1;
        }
    }
    let coal = ItemStack { item: protos.item("peat-brick").unwrap(), quality: QualityId(0), count: 50_000 };
    let mut rng = Rng::new(3);
    let mut heads = vec![];
    for &(at, dir, i) in &spots {
        let (dx, _) = dir.step();
        let car = |n: &str, k: i32| CarSetup { info: info(n, Pos::new(at.x - dx * k * 7 * FX, at.y), dir), forward: true };
        let mut to = |r: i32, side: i32| {
            let ticks = 10 + rng.below(30);
            TrainRecord::stop(&format!("yard-{r}-{side}"), vec![WaitFor::and(WaitCond::Time { ticks })])
        };
        let away = if i % 10 == 0 && at.x < 200 * FX && dir == Dir::E { i + 1 } else { i };
        let records = [(i, 1), (away, 0)].map(|(r, side)| to(r, side)).to_vec();
        let made = b.train(&TrainSetup {
            cars: vec![car("hauler", 0), car("tub", 1), car("tub", 2)],
            schedule: TrainSchedule { records, interrupts: vec![] },
            ..Default::default()
        }).unwrap_or_else(|e| panic!("train at {at:?}: {e:?}"));
        b.slot(made[0], role::FUEL, 0, coal);
        heads.push(made[0]);
    }
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    (0..3000).for_each(|_| w.tick());
    w.drain_events(&mut vec![]);
    let s = w.rail_stats(S);
    println!("{} pieces, {} sections, {} blocks, {} signals, {} stops, {} trains", s.pieces, s.sections, s.blocks, s.signals, s.stops, s.trains);
    w.set_timing(true);
    let mut events = Vec::with_capacity(1 << 20);
    let (mut v, mut stock, mut arrivals) = (vec![], 0, 0);
    let allocs = ALLOCS.load(Relaxed);
    for _ in 0..ticks {
        let before = w.stage_times().ns[Stage::Trains as usize];
        w.tick();
        v.push(w.stage_times().ns[Stage::Trains as usize] - before);
        w.drain_events(&mut events);
        arrivals += events.iter().filter(|e| matches!(e, Event::TrainArrived { .. })).count();
        assert!(!events.iter().any(|e| matches!(e, Event::TrainsMet { .. })));
        events.clear();
    }
    let allocs = ALLOCS.load(Relaxed) - allocs;
    v.sort_unstable();
    let ms = |ns: u64| ns as f64 / 1e6;
    let c = w.rail_stats(S).counters;
    let per = |a: u64, b: u64| (a - b) as f64 / ticks as f64;
    println!("rail stage over {ticks} ticks: best {:.4} median {:.4} p99 {:.4} worst {:.4} ms", ms(v[0]), ms(v[ticks / 2]), ms(v[ticks * 99 / 100]), ms(v[ticks - 1]));
    println!(
        "per tick: {:.0} trains moving, {:.2} searches, {:.0} nodes, {:.1} allocations; {arrivals} arrivals",
        per(c.moved, s.counters.moved), per(c.searches, s.counters.searches), per(c.expanded, s.counters.expanded), allocs as f64 / ticks as f64
    );
    let mut states = std::collections::BTreeMap::new();
    heads.iter().for_each(|&h| *states.entry(format!("{:?}", w.train_view(h).unwrap().state)).or_insert(0) += 1);
    println!("{states:?}");
    let mut scan = rail_view::TrainScan::default();
    let t0 = Instant::now();
    for _ in 0..100 {
        w.visit_carriages(S, surface::TileRect { x0: 200, y0: 0, w: 128, h: 128 }, &mut scan, |_| stock += 1);
    }
    println!("carriages in 128 x 128 tiles: {} in {:.1} us", stock / 100, t0.elapsed().as_micros() as f64 / 100.0);
}

fn main() {
    // --- robots --- `bench robots [ticks]` runs only that part.
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.first().is_some_and(|a| a == "robots") {
        return robots::run(args.get(1).and_then(|a| a.parse().ok()).unwrap_or(3000), || ALLOCS.load(Relaxed));
    }
    // --- combat --- `bench combat [ticks]`
    if args.first().is_some_and(|a| a == "combat") {
        return combat::run(args.get(1).and_then(|a| a.parse().ok()).unwrap_or(3000), || ALLOCS.load(Relaxed));
    }
    // --- space ---
    if args.first().is_some_and(|a| a == "space") {
        return space::run(args.get(1).and_then(|a| a.parse().ok()).unwrap_or(5000), || ALLOCS.load(Relaxed));
    }
    if args.first().is_some_and(|a| a == "rail") {
        return rail(args.get(1).and_then(|a| a.parse().ok()).unwrap_or(5000));
    }
    let protos = Arc::new(protos());
    let start = Instant::now();
    let mut b = tp_sim::testing::builder(protos.clone(), 1);
    b.surface("bench", Pos::new(0, 0), Day::default());
    let mut s = Site { b, protos, rng: Rng::new(5), heads: vec![] };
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
    fluid_field(&mut s);
    let plant = *s.heads.last().unwrap();
    assert_eq!(s.b.ignored, 0);
    let mut w = s.b.finish();
    println!("built in {} ms", start.elapsed().as_millis());
    let net = w.belt_net(S).unwrap().stats();
    println!(
        "{} belt tiles, {} items, {} arms, {} crafters, {} drills, {} grids",
        kinds[0], net.items, kinds[1], kinds[2], kinds[3], kinds[4]
    );
    let grids = w.grid().power().networks().filter(|n| w.grid().power().poles(*n).next().is_some()).count();
    assert_eq!(grids, GRIDS as usize + 1);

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
    let (mut pumps, mut waits) = (0u64, 0u64);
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
        pumps += w.fluid_net().work().pumps as u64;
        waits += w.fluid_net().work().lists as u64;
        for i in 0..=STAGES {
            best[i] = best[i].min(row[i]);
        }
        all.push(row);
    }
    let allocs = ALLOCS.load(Relaxed) - allocs;
    println!("{:10} {:>8} {:>8} {:>8} {:>8}  ms per tick over {n} ticks", "stage", "best", "median", "mean", "worst");
    let names = ["actions", "power", "deadlines", "belts", "wake", "fluids", "circuits", "trains", "robots", "combat", "total"];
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
    let count = |n: &str| w.entities().iter().filter(|(_, i)| w.protos().entities.name(i.proto.idx()) == n).count();
    println!(
        "{} pipes, {} pumps, {} fluid crafters, {} boilers, {} generators; per tick {:.1} pumps run, {:.1} waiter lists walked",
        count("duct"), count("shunt"), count("bench-wet"), count("scalder"), count("whirler"),
        pumps as f64 / n as f64, waits as f64 / n as f64
    );
    let (net, wet) = (w.networks_of(plant)[0], w.protos().entity("bench-wet").unwrap());
    let flow = w.grid().power().flow(net);
    let stewing = w.entities().iter().filter(|(id, i)| i.proto == wet && w.crafter_view(*id).unwrap().state == CrafterState::Crafting).count();
    println!("{stewing} fluid crafters at work on {:.1} MW of steam power, all asked for: {}", flow.generated as f64 * 60.0 / 1e12, flow.generated == flow.demand.iter().sum::<u64>());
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
    robots::run(3000, || ALLOCS.load(Relaxed)); // robots
}

// --- circuits ---
/// 4,000 counters, each stepping every tick; 50,000 idle combinators; 2,000
/// arms held to a chest level; 20,000 stopped arms; 2,000 lamps on counters;
/// 500 belt pieces read one by one and 20 loops of 80 pieces read whole.
fn circuits(n: u64) {
    use tp_circuit::*;
    use tp_sim::control::*;
    let p = Arc::new(tp_sim::testing_circuits::protos());
    let mut b = tp_sim::testing::builder(p.clone(), 1);
    b.surface("bench", Pos::new(0, 0), tp_sim::Day::default());
    b.free_power(S);
    let mut s = Site { b, protos: p.clone(), rng: Rng::new(9), heads: vec![] };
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
