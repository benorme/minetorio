//! 50,000 robots serving 20,000 chests in 20 networks of 250 roboports.
//! Requesters are emptied and suppliers filled through their inventories, so
//! that the robots never run out of work.

use std::sync::Arc;
use std::time::Instant;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::robot_testing as rt;
use tp_sim::robots::{NO_MAX, TIMES_ONE};
use tp_sim::testing as t;
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const NETS: i32 = 20;
const SIDE: i32 = 25;
const ROWS: i32 = 10;
const SPACING: i32 = 40;
const CHESTS: i32 = 1000;
const ROBOTS: u32 = 2500;
const WARM_UP: u32 = 6000;
const ROUNDS: u32 = 5;

pub fn run(ticks: u32, allocs: impl Fn() -> u64) {
    let p = Arc::new(rt::protos());
    let mut rng = Rng::new(3);
    let mut b = tp_sim::testing::builder(p.clone(), 1);
    b.surface("robots", Pos::new(0, 0), Day::default());
    b.free_power(S);
    // 0.3 tiles per tick and five items per robot.
    let f = b.force(tp_sim::testing::PLAYER);
    (f.bonuses.robot_speed, f.bonuses.robot_cargo) = (14_000, 3);
    let start = Instant::now();
    let place = |b: &mut WorldBuilder, n: &str, x: i32, y: i32| {
        let proto = p.entity(n).unwrap();
        let w = p.entities[proto.idx()].w as i32;
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: QualityId(0), force: tp_sim::testing::PLAYER }).ok()
    };
    // The items of `testing::protos`, in two qualities.
    let kinds = 18;
    let (mut calls, mut offers) = (vec![], vec![]);
    for n in 0..NETS {
        let left = n * (SIDE * SPACING + 200);
        for i in 0..SIDE * ROWS {
            let nest = place(&mut b, "zz-nest", left + i % SIDE * SPACING, i / SIDE * SPACING).unwrap();
            let robots = ItemStack { item: p.item("zz-porter").unwrap(), quality: QualityId(0), count: ROBOTS / (SIDE * ROWS) as u32 };
            b.docked_robots(nest, robots, None);
        }
        let mut i = 0;
        while i < CHESTS {
            let (x, y) = (rng.below((SIDE * SPACING - 20) as u32) as i32 - 10, rng.below((ROWS * SPACING - 20) as u32) as i32 - 10);
            let name = ["zz-bin-call", "zz-bin-offer", "zz-bin-call", "zz-bin-offer", "zz-bin-keep"][i as usize % 5];
            let Some(e) = place(&mut b, name, left + x, y) else { continue };
            i += 1;
            let k = rng.below(kinds);
            let st = ItemStack { item: ItemId((k / 2) as u16), quality: QualityId((k % 2) as u8), count: 50 };
            match name {
                "zz-bin-call" => {
                    let filters = vec![RequestFilter { item: st.item, quality: st.quality, min: 100, max: NO_MAX }];
                    b.requests(e, vec![RequestSection { active: true, multiplier: TIMES_ONE, group: String::new(), filters }], RequestRules::default());
                    b.slot(e, role::MAIN, 0, st);
                    calls.push(e);
                }
                "zz-bin-offer" => {
                    (0..12).for_each(|s| assert!(b.slot(e, role::MAIN, s, st)));
                    offers.push((e, st));
                }
                _ => {}
            }
        }
    }
    let mut w = b.finish();
    println!("\nrobots: built in {} ms", start.elapsed().as_millis());

    // About what the robots can carry, so that nearly all are on their way.
    let feed = |w: &mut World, rng: &mut Rng| {
        for _ in 0..80 {
            t::take(w, calls[rng.below(calls.len() as u32) as usize], 5);
            let (e, st) = offers[rng.below(offers.len() as u32) as usize];
            t::put(w, e, ItemStack { count: 20, ..st });
        }
    };
    for _ in 0..WARM_UP {
        feed(&mut w, &mut rng);
        w.tick();
    }
    // The same ticks again and again. What a tick costs is the least it took:
    // anything above that is the machine, for the work is the same each time.
    let saved = w.save();
    let mut rows = vec![[0u64; 5]; ticks as usize];
    let (mut raw, mut wake): (Vec<u64>, Vec<u64>) = (vec![], vec![]);
    let mut heap = 0;
    for round in 0..ROUNDS {
        w = World::load(&saved).unwrap();
        w.set_timing(true);
        let (mut rng, from) = (rng.clone(), allocs());
        for (i, row) in rows.iter_mut().enumerate() {
            feed(&mut w, &mut rng);
            let (s, before) = (w.stage_times().ns, w.robots().work());
            w.tick();
            let (s2, work) = (w.stage_times().ns, w.robots().work());
            let ns = |k: Stage| s2[k as usize] - s[k as usize];
            let robots = ns(Stage::Robots);
            raw.push(robots);
            wake.push(ns(Stage::Wake));
            let least = if round == 0 { robots } else { robots.min(row[0]) };
            *row = [least, i as u64, work.robots_visited - before.robots_visited, work.assignments - before.assignments, work.attempts - before.attempts];
        }
        heap = allocs() - from;
    }
    let mut states = std::collections::BTreeMap::<String, u32>::new();
    w.robots().robots().for_each(|v| *states.entry(format!("{:?}", v.state)).or_default() += 1);
    let mean = |k: usize| rows.iter().map(|r| r[k]).sum::<u64>() as f64 / rows.len() as f64;
    println!("{} robots, at the end {states:?}", w.robots().robots().count());
    println!("{} chests; per tick {:.1} robot events and {:.1} assignments; {heap} allocations in {ticks} ticks", NETS * CHESTS, mean(2), mean(3));
    let show = |what: &str, v: &mut Vec<u64>| {
        v.sort_unstable();
        let ms = |i: usize| v[i] as f64 / 1e6;
        let n = v.len();
        println!("{what:34} best {:.3}  median {:.3}  99% {:.3}  worst {:.3}", ms(0), ms(n / 2), ms(n * 99 / 100), ms(n - 1));
    };
    println!("ms per tick over {ROUNDS} rounds of the same {ticks} ticks");
    show("robot stage, as measured", &mut raw);
    show("robot stage, least of each tick", &mut rows.iter().map(|r| r[0]).collect());
    show("wake stage (chests reporting)", &mut wake);
    rows.sort_unstable();
    for r in rows.iter().rev().take(6) {
        println!("  {:.3} ms at tick {}: {} robots, {} assignments", r[0] as f64 / 1e6, r[1], r[2], r[3]);
    }

    let (mut seen, views) = (0u64, 1000);
    let t0 = Instant::now();
    for _ in 0..views {
        let r = surface::TileRect { x0: rng.below((NETS * SIDE * SPACING) as u32) as i32, y0: rng.below(200) as i32, w: 200, h: 200 };
        w.visit_robots(S, r, |_| seen += 1);
    }
    println!("view of 200x200 tiles: {} us, {} robots inside", t0.elapsed().as_micros() / views as u128, seen / views);
    w.robots().audit();
}
