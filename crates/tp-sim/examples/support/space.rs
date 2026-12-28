//! Seven platforms of 1,600 tiles with 8 collectors and 5 thrusters each: at
//! rest beside 1,000 silos with rockets ready, then all under way through
//! 1,200 asteroids each.

use std::sync::Arc;
use std::time::Instant;
use tp_base::*;
use tp_sim::entity::EntityInfo;
use tp_sim::space::PlatformSchedule;
use tp_sim::space_build::{PlatformSetup, SiloSetup};
use tp_sim::space_testing::{self as st, FUEL, HOME, MOOR, OXIDE};
use tp_sim::*;
use tp_space::{Cond, History, Place, Record, Schedule, Stage as Built, Wait};

const Q: QualityId = QualityId(0);

fn world(flying: bool) -> World {
    let mut p = if flying { st::with_spawns(&[st::ORE_CLOD, st::ICE_CLOD], 10) } else { st::protos() };
    // Far enough for the whole run, and tanks to match.
    p.space.routes[0].length = 1 << 24;
    p.entities.edit("zzy-burner", |e| e.fluid_boxes.iter_mut().for_each(|b| b.volume *= 1000));
    p.index();
    let p = Arc::new(p);
    let mut b = tp_sim::testing::builder(p.clone(), 5);
    let info = |s: SurfaceId, n: &str, x: i32, y: i32| {
        let proto = p.entity(n).unwrap();
        let (w, h) = p.entities[proto.idx()].size(Dir::N);
        EntityInfo { pos: Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2), proto, surface: s, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER }
    };
    let ground = b.surface("ground", Pos::new(0, 0), Day::default());
    b.free_power(ground);
    b.planet(ground, HOME);
    for i in 0..1000 {
        let e = b.entity(info(ground, "zzy-silo", i % 40 * 6, i / 40 * 6)).unwrap();
        b.silo(e, SiloSetup { parts: st::PARTS, rocket: true, automatic: true });
    }
    let deck = p.tile("zz-deck").unwrap();
    for k in 0..7 {
        let s = b.surface("ship", Pos::new(0, 0), Day::default());
        for (cx, cy) in [(-1, -1), (0, -1), (-1, 0), (0, 0)] {
            let on = |i: i32| (-20..20).contains(&(cx * CHUNK + i % CHUNK)) && (-20..20).contains(&(cy * CHUNK + i / CHUNK));
            let tiles: Vec<TileId> = (0..CHUNK * CHUNK).map(|i| if on(i) { deck } else { TileId::NONE }).collect();
            b.tiles(s, cx, cy, &tiles);
        }
        let to = if flying { MOOR } else { HOME };
        let records = vec![Record::new(to, &[Wait::and(Cond::Inactivity(u32::MAX))])];
        let schedule = PlatformSchedule { schedule: Schedule { records, interrupts: vec![] }, ..Default::default() };
        let name = format!("ship {k}");
        b.platform(&PlatformSetup { surface: s, force: tp_sim::testing::PLAYER, name, stage: Built::Built, place: Place::At(HOME), paused: false, schedule, current: 0, history: History::default() }).unwrap();
        b.entity(info(s, "zzy-helm", -2, -2)).unwrap();
        for i in 0..8 {
            b.entity(info(s, "zzy-net", -20 + i * 5, -21)).unwrap();
        }
        for i in 0..6 {
            b.entity(info(s, "sunplate", -20 + i * 3, 5)).unwrap();
        }
        let mut last = EntityId::NONE;
        for i in 0..5 {
            last = b.entity(info(s, "zzy-burner", i * 3 - 7, 17)).unwrap();
        }
        b.segment(last, 0, FUEL, 5_000_000 << 16, 1500);
        b.segment(last, 1, OXIDE, 5_000_000 << 16, 1500);
    }
    assert_eq!(b.ignored, 0);
    b.finish()
}

pub fn run(ticks: usize, allocs: impl Fn() -> u64) {
    for flying in [false, true] {
        let start = Instant::now();
        let mut w = world(flying);
        (0..3000).for_each(|_| w.tick());
        w.drain_events(&mut vec![]);
        w.set_timing(true);
        let (before, from) = (w.space().work(), allocs());
        let mut v = Vec::with_capacity(ticks);
        let from = from + 1;
        for _ in 0..ticks {
            let t = w.stage_times().ns[Stage::Space as usize];
            w.tick();
            v.push(w.stage_times().ns[Stage::Space as usize] - t);
        }
        let used = allocs().saturating_sub(from);
        v.sort_unstable();
        let ms = |ns: u64| ns as f64 / 1e6;
        let work = w.space().work();
        let count: usize = w.platforms().map(|p| w.space().asteroids(p.view.id).count()).sum();
        println!(
            "{}: space stage over {ticks} ticks: best {:.6} median {:.6} p99 {:.6} worst {:.4} ms ({} ms in all)",
            if flying { "7 platforms under way" } else { "7 platforms at rest, 1000 idle silos" },
            ms(v[0]), ms(v[ticks / 2]), ms(v[ticks * 99 / 100]), ms(v[ticks - 1]), start.elapsed().as_millis()
        );
        println!(
            "  at work in {} ticks, {} platform steps, {} asteroids at the end, {:.2} allocations a tick",
            w.stage_times().space_ticks, work.platforms_moved - before.platforms_moved, count, used as f64 / ticks as f64
        );
    }
}
