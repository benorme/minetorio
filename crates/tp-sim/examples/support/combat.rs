//! A front the size of a big save's: 9,000 turrets, 19,000 walls, 4,300 nests
//! with 25,800 creatures. First with nothing going on, then with a raid of a
//! thousand creatures every ten seconds and dirty air over the nests.

use std::sync::Arc;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::entity::EntityInfo;
use tp_sim::testing::Driver;
use tp_sim::testing_combat::{add, HIVE, US};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);

pub fn run(ticks: usize, allocs: impl Fn() -> u64) {
    let protos = Arc::new(add(tp_sim::robot_testing::protos()));
    let mut b = tp_sim::testing::builder(protos.clone(), 5);
    b.surface("", Pos::default(), Day::default());
    b.free_power(S);
    b.hive(HIVE, 0.9);
    let put = |b: &mut WorldBuilder, n: &str, x: i32, y: i32, force| {
        let proto = protos.entity(n).unwrap();
        let w = protos.entities[proto.idx()].w as i32;
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: QualityId(0), force }).unwrap()
    };
    let gnasher = protos.entity("zzz-gnasher").unwrap();
    for i in 0..4300 {
        let (x, y) = (300 + i % 60 * 12, i / 60 * 14);
        let nest = put(&mut b, "zzz-burrow", x, y, HIVE);
        (0..6).for_each(|k| assert!(b.creature(gnasher, S, HIVE, Pos::from_tile(x + k, y + 7), Some(nest)).is_some()));
    }
    let shells = ItemStack { item: protos.item("zzz-pellets").unwrap(), quality: QualityId(0), count: 100 };
    // Twenty walls deep, the turrets in columns behind.
    for i in 0..19_000 {
        put(&mut b, "zzz-wall", 180 + i / 950, i % 950, US);
    }
    for i in 0..9000 {
        let e = put(&mut b, ["zzz-popper", "zzz-lamp"][i as usize % 2], 130 + i / 450 * 2, i % 450 * 2, US);
        if i % 2 == 0 {
            b.slot(e, role::AMMO, 0, shells);
        }
    }
    let (mut w, ignored) = b.finish_counted();
    assert_eq!(ignored, 0);
    (0..400).for_each(|_| w.tick());
    measure("idle", &mut w, ticks, &allocs, |_, _| {});

    let mut d = Driver::powered(Prototypes::default());
    d.world = w;
    let raid = |d: &mut Driver, t: usize| {
        if t.is_multiple_of(600) {
            for k in 0..20 {
                let (pos, force) = (Pos::from_tile(240, 20 + k * 45), HIVE);
                d.act(ActionKind::DebugCreatures { surface: S, proto: gnasher, pos, count: 50, force, raid: true });
            }
            for cy in 0..28 {
                (9..32).for_each(|cx| d.act(ActionKind::DebugPollution { surface: S, cx, cy, amount: 30 }));
            }
        }
    };
    let mut t = 0;
    while t < 1800 {
        raid(&mut d, t);
        d.run(1);
        t += 1;
    }
    let before = d.world.combat().work();
    let mut v = vec![];
    let mut events = vec![];
    d.world.set_timing(true);
    for t in 0..ticks {
        raid(&mut d, t);
        let from = d.world.stage_times().ns[Stage::Combat as usize];
        d.run(1);
        v.push(d.world.stage_times().ns[Stage::Combat as usize] - from);
        d.world.drain_events(&mut events);
    }
    let (now, n) = (d.world.combat().work(), ticks as u64);
    print("attack", &mut v);
    let died = events.iter().filter(|e| matches!(e, Event::CreatureDied { .. })).count();
    let lost = events.iter().filter(|e| matches!(e, Event::EntityDestroyed { .. })).count();
    println!(
        "per tick: {} creatures moved, {} turrets run, {} timers, {} chunks; {died} creatures died, {lost} entities lost, {:?}",
        (now.creatures_moved - before.creatures_moved) / n, (now.turrets_run - before.turrets_run) / n,
        (now.timers - before.timers) / n, (now.chunks_visited - before.chunks_visited) / n, d.world.combat().counts()
    );
}

fn print(name: &str, v: &mut [u64]) {
    v.sort_unstable();
    let ms = |ns: u64| ns as f64 / 1e6;
    let n = v.len();
    println!("combat stage, {name}, {n} ticks: best {:.5} median {:.5} p99 {:.5} worst {:.5} ms", ms(v[0]), ms(v[n / 2]), ms(v[n * 99 / 100]), ms(v[n - 1]));
}

fn measure(name: &str, w: &mut World, ticks: usize, allocs: &impl Fn() -> u64, mut each: impl FnMut(&mut World, usize)) {
    let mut v = Vec::with_capacity(ticks);
    w.set_timing(true);
    let from = allocs();
    for t in 0..ticks {
        each(w, t);
        let before = w.stage_times().ns[Stage::Combat as usize];
        w.tick();
        v.push(w.stage_times().ns[Stage::Combat as usize] - before);
    }
    println!("{} allocations, {} visits", allocs() - from, w.stage_times().combat);
    print(name, &mut v);
}
