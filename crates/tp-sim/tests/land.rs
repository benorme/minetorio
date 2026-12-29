//! Land made up from a seed, opened chunk by chunk.

use std::collections::BTreeMap;
use tp_base::*;
use tp_land::{Dweller, Settings};
use tp_sim::testing::Driver;
use tp_sim::testing_land as l;
use tp_sim::*;

/// The next after that of the driver.
const S: SurfaceId = SurfaceId(1);

fn site(seed: u64) -> Driver {
    let mut d = Driver::new(l::protos());
    d.act(ActionKind::OpenLand { name: "land".into(), land: Settings::usual(seed) });
    d.run(1);
    d.events();
    d
}
fn open(d: &mut Driver, chunks: Vec<(i32, i32)>) {
    let n = chunks.len() as u64;
    d.act(ActionKind::OpenChunks { surface: S, chunks });
    d.run(n + 1);
}
/// What stands in a chunk, without the numbers it goes by.
fn stands(w: &World, (cx, cy): (i32, i32)) -> Vec<(EntityProtoId, i32, i32)> {
    let ids = w.surface(S).unwrap().entities_in(cx, cy);
    let mut all: Vec<_> = ids.iter().map(|e| w.entities().info(*e).unwrap()).map(|i| (i.proto, i.pos.x, i.pos.y)).collect();
    all.sort();
    all
}
fn tiles(w: &World, c: (i32, i32)) -> &[TileId] {
    &w.surface(S).unwrap().chunk(c.0, c.1).unwrap().tiles
}
fn camp(s: &Settings) -> (i32, i32) {
    let mut found = None;
    tp_land::nests(s, tp_land::Area { x0: -600, y0: -600, x1: 600, y1: 600 }, |n| {
        found = found.or((n.what <= Dweller::Spitters).then(|| (n.x.div_euclid(CHUNK), n.y.div_euclid(CHUNK))))
    });
    found.expect("a camp within 600 tiles")
}
fn is_open(w: &World, (cx, cy): (i32, i32)) -> bool {
    w.unopened(S, cx, cy).is_none()
}

#[test]
fn a_day_is_as_long_as_the_prototypes_say() {
    let day = |d: &Driver| *d.world.surface(S).unwrap().day();
    let mut p = l::protos();
    assert_eq!((day(&site(1)), p.extra.day.length), (p.extra.day, 21_000));
    p.extra.day = Day::default();
    let mut d = Driver::new(p);
    d.act(ActionKind::OpenLand { name: "land".into(), land: Settings::usual(1) });
    d.run(1);
    assert_eq!(day(&d), Day { length: 72_000, ..Day::default() });
}

#[test]
fn a_chunk_is_as_it_was_foretold() {
    let mut d = site(77_000);
    let s = Settings::usual(77_000);
    let at = camp(&s);
    // One with ore that would lie in a lake as well.
    let lake = (0..4000).map(|i| (i % 80, i / 80)).find(|c| {
        let (g, l) = (tp_land::chunk(&s, c.0, c.1), tp_land::land(&s, c.0, c.1));
        let ore = |dry| (0..1024).any(|i| g.kind[i] > 0 && l.is_dry(i % 32, i / 32) == dry);
        ore(true) && ore(false)
    });
    let all: Vec<_> = (-3..=3).flat_map(|y| (-3..=3).map(move |x| (x, y))).chain([at, lake.unwrap()]).collect();
    let told: Vec<_> = all.iter().map(|c| d.world.unopened(S, c.0, c.1).expect("not open yet").look()).collect();
    open(&mut d, all.clone());
    let (mut trees, mut ores) = (0, 0);
    let wet = ["water", "deepwater"].map(|n| d.world.protos().tile(n));
    for (c, (ground, ore)) in all.iter().zip(&told) {
        assert!(is_open(&d.world, *c), "{c:?}");
        assert_eq!(tiles(&d.world, *c), ground);
        for (i, kind, n) in ore {
            assert!(!wet.contains(&Some(ground[*i as usize])), "ore under water at {c:?}");
            let (x, y) = (c.0 * CHUNK + *i as i32 % CHUNK, c.1 * CHUNK + *i as i32 / CHUNK);
            assert_eq!(d.world.surface(S).unwrap().ore(x, y), Some((*kind, *n)));
        }
        ores += ore.len();
        trees += stands(&d.world, *c).len();
    }
    assert!(ores > 500 && trees > 20, "{ores} tiles of ore, {trees} trees");
    let nests = ["biter-spawner", "spitter-spawner"].map(|n| d.world.protos().entity(n).unwrap());
    assert!(stands(&d.world, at).iter().any(|e| nests.contains(&e.0)), "a nest at {at:?}");
    // Nobody built any of it, so the statistics have nothing of it.
    let stats = d.world.stats();
    for row in 0..stats.rows().len() {
        assert!((0..d.world.protos().entities.len()).all(|e| stats.get(row, tp_sim::stats::Count::Built, e) == 0), "made-up land counts as built");
    }
}

#[test]
fn cliffs_meet_from_chunk_to_chunk() {
    // The land counts the ways as everybody else does.
    let sides = ["north", "east", "south", "west", "none"];
    let names = tp_land::RUNS.map(|(from, to)| format!("{}-to-{}", sides[from as usize], sides[to as usize]));
    assert_eq!(names.each_ref().map(|n| n.as_str()), view::shape::CLIFF);

    let mut d = site(77_000);
    open(&mut d, (-6..=6).flat_map(|y| (12..=24).map(move |x| (x, y))).collect());
    let w = &d.world;
    let ways: BTreeMap<_, _> = w.cliffs().map(|(id, way)| (w.entities().info(id).unwrap().pos, tp_land::RUNS[way as usize - 1])).collect();
    let (mut met, mut rocks) = (0, 0);
    for (p, (_, to)) in ways.iter().filter(|(_, r)| r.1 < 4) {
        let step = [(0, -4), (4, 0), (0, 4), (-4, 0)][*to as usize];
        // Where one leaves its square the next comes in, unless something is in its place.
        if let Some(next) = ways.get(&Pos::new(p.x + step.0 * FX, p.y + step.1 * FX)) {
            assert_eq!(next.0, (to + 2) % 4, "from {p:?} on");
            met += 1;
        }
    }
    for y in -6..=6 {
        for x in 12..=24 {
            let rock = |e: &&(EntityProtoId, i32, i32)| tp_land::ROCKS.iter().any(|r| w.protos().entity(r) == Some(e.0));
            rocks += stands(w, (x, y)).iter().filter(rock).count();
        }
    }
    assert!(ways.len() > 60 && met * 10 > ways.len() * 7 && rocks > 20, "{} pieces, {met} go on, {rocks} rocks", ways.len());
}

#[test]
fn the_order_does_not_matter() {
    let all: Vec<_> = (-4..=4).flat_map(|y| (-4..=4).map(move |x| (x, y))).collect();
    let camp = camp(&Settings::usual(5_000));
    let camps: Vec<_> = (-2..=2).flat_map(|y| (-2..=2).map(move |x| (camp.0 + x, camp.1 + y))).collect();
    let (mut a, mut b) = (site(5_000), site(5_000));
    // One player after the other, and two far apart at once, one of them coming from the other side.
    open(&mut a, all.clone());
    open(&mut a, camps.clone());
    let mixed = all.iter().rev().zip(camps.iter().rev().chain(&all)).flat_map(|(x, y)| [*x, *y]);
    open(&mut b, mixed.chain(camps.clone()).collect());
    for c in all.into_iter().chain(camps) {
        assert_eq!(stands(&a.world, c), stands(&b.world, c), "{c:?}");
        assert_eq!(tiles(&a.world, c), tiles(&b.world, c), "{c:?}");
    }
}

#[test]
fn no_tick_opens_more_than_a_little() {
    let mut d = site(9_000);
    let all: Vec<_> = (0..200).map(|x| (x, 0)).collect();
    d.act(ActionKind::OpenChunks { surface: S, chunks: all.clone() });
    let mut before = 0;
    for _ in 0..120 {
        d.run(1);
        let now = all.iter().filter(|c| is_open(&d.world, **c)).count();
        assert!(now - before <= 2, "{} in one tick", now - before);
        before = now;
    }
    assert_eq!(before, 200);
}

#[test]
fn a_save_knows_what_is_still_to_be_opened() {
    let mut d = site(9_000);
    d.act(ActionKind::OpenChunks { surface: S, chunks: (0..40).map(|x| (x, 0)).collect() });
    d.run(5);
    let mut again = World::load(&d.world.save()).unwrap();
    assert_eq!(again.checksum(), d.world.checksum());
    assert!(!is_open(&again, (39, 0)));
    for _ in 0..60 {
        again.tick();
    }
    d.run(60);
    assert_eq!(again.checksum(), d.world.checksum());
    assert!(is_open(&again, (39, 0)) && !is_open(&again, (40, 0)));
}

#[test]
fn dirty_air_opens_the_land_it_drifts_into() {
    let mut d = site(9_000);
    open(&mut d, vec![(0, 0)]);
    assert!(!is_open(&d.world, (1, 0)));
    d.act(ActionKind::DebugPollution { surface: S, cx: 0, cy: 0, amount: 100_000 });
    d.run(60 * 30);
    for c in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
        assert!(is_open(&d.world, c), "{c:?}");
    }
    assert!(!is_open(&d.world, (40, 0)));
}

#[test]
fn paving_comes_after_the_land() {
    let mut d = site(9_000);
    // On a chunk that nobody has opened: its trees stand all the same.
    let c = (0..30).map(|x| (x, 2)).find(|c| !tp_land::land(&Settings::usual(9_000), c.0, c.1).trees.is_empty()).unwrap();
    let grass = d.world.protos().tile("grass-1").unwrap();
    d.act(ActionKind::SetTiles { surface: S, cx: c.0, cy: c.1, tiles: vec![grass; 1024] });
    d.run(1);
    assert!(!stands(&d.world, c).is_empty());
    assert!(tiles(&d.world, c).iter().all(|t| *t == grass));
    d.events();
    // And no second land takes the place of the first.
    d.act(ActionKind::OpenLand { name: "land".into(), land: Settings::usual(1) });
    d.run(1);
    assert!(d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
}

#[test]
fn a_floor_on_made_up_land_stays_and_comes_up_again() {
    use tp_sim::floors::{Floor, Lays};
    let mut p = l::protos();
    let mut rows: Vec<(String, tp_sim::proto::TileProto)> = p.tiles.iter().map(|(n, t)| (n.into(), t.clone())).collect();
    rows.push(("zz-flags".into(), Default::default()));
    p.tiles = tp_sim::proto::Table::new(rows).unwrap();
    p.index();
    let (flags, item) = (p.tile("zz-flags").unwrap(), p.item("ratchet").unwrap());
    let on = (0..p.tiles.len()).map(|i| TileId(i as u16)).filter(|t| p.tiles[t.idx()].mask & 1 == 0).collect();
    p.extra.floors.lays.insert(item, Lays { tile: flags, on, space: false });
    p.extra.floors.made.insert(flags, Floor { item, count: 1, ground: false, next: flags });
    let mut d = Driver::new(p);
    d.act(ActionKind::OpenLand { name: "land".into(), land: Settings::usual(9_000) });
    d.run(1);

    // Over the rim of the middle chunk, into one that nobody has looked at.
    open(&mut d, vec![(0, 0)]);
    let at: Vec<Pos> = (30..34).map(|x| Pos::new(x, 5)).collect();
    assert!(!is_open(&d.world, (1, 0)));
    let quality = d.world.protos().quality("b-fine").unwrap();
    d.act(ActionKind::LayFloor { surface: S, item, quality, turns: 0, tiles: at.clone() });
    d.run(1);
    assert!(is_open(&d.world, (1, 0)) && !d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
    let row = |w: &World| (30..34).map(|x| tiles(w, (x / CHUNK, 0))[(5 * CHUNK + x % CHUNK) as usize]).collect::<Vec<_>>();
    assert_eq!(row(&d.world), [flags; 4]);

    // Kept with the world, where opening the land once more leaves it alone; and under it is what was there before.
    d.world = World::load(&d.world.save()).unwrap();
    open(&mut d, vec![(0, 0), (1, 0), (2, 0)]);
    assert_eq!(row(&d.world), [flags; 4]);
    d.act(ActionKind::TakeFloor { surface: S, tiles: at });
    d.run(1);
    let mut plain = site(9_000);
    open(&mut plain, vec![(0, 0), (1, 0)]);
    let named = |w: &World| row(w).iter().map(|t| w.protos().tiles.name(t.idx()).to_string()).collect::<Vec<_>>();
    assert_eq!(named(&d.world), named(&plain.world));
}

/// `cargo test --profile quick -p tp-sim --test land cost -- --ignored --nocapture`
#[test]
#[ignore]
fn cost_of_opening() {
    // Far enough out that there are nests, as a player walks through it. The same
    // five times over: what else the computer does falls on another tick each time.
    let all: Vec<_> = (0..1000).map(|i| (20 + i / 20, i % 20 - 10)).collect();
    let mut least = vec![f64::MAX; 1000];
    for _ in 0..5 {
        let mut d = site(77_000);
        d.act(ActionKind::OpenChunks { surface: S, chunks: all.clone() });
        for l in &mut least {
            let t = std::time::Instant::now();
            d.run(1);
            *l = l.min(t.elapsed().as_secs_f64() * 1e6);
        }
        assert!(is_open(&d.world, all[999]));
    }
    let (ticks, idle) = least.split_at_mut(500);
    let worst: Vec<_> = (0..500).filter(|i| ticks[*i] > 600.0).map(|i| (i, ticks[i] as u32)).collect();
    ticks.sort_by(f64::total_cmp);
    println!("a tick that opens two chunks: {:.0} us half of them, {:.0} us one of 100, {:.0} us at most; {:.0} us with all open; {worst:?}", ticks[250], ticks[495], ticks[499], idle.iter().sum::<f64>() / 500.0);
}

/// One begun before the land's numbers had generations, saved half seen and opened again. That the land of generation 0
/// is that of those days is held by the checksums in `tp-land/tests/generations.rs`.
#[test]
fn a_world_goes_on_with_the_land_it_began_with() {
    let new = Settings::usual(77_000);
    let old = Settings::read(&new.write()[..Settings::BYTES_AT_FIRST]).unwrap();
    let begin = |land: &Settings| {
        let mut d = Driver::new(l::protos());
        d.act(ActionKind::OpenLand { name: "land".into(), land: land.clone() });
        d.run(1);
        d.events();
        d
    };
    let mut d = begin(&old);
    open(&mut d, vec![(0, 0), (1, 0)]);
    let mut again = World::load(&d.world.save()).unwrap();
    assert!(is_open(&again, (0, 0)) && !is_open(&again, (2, 0)));
    let ahead = || (-6..=6).flat_map(|y| (-6..=6).map(move |x| (x, y))).filter(|c| !matches!(c, (0 | 1, 0)));
    let told = |w: &World| ahead().map(|c| w.unopened(S, c.0, c.1).expect("not open yet").look()).collect::<Vec<_>>();
    assert_eq!(told(&again), told(&begin(&old).world));
    let other = told(&begin(&new).world);
    assert!(told(&again).iter().zip(&other).filter(|(a, b)| a != b).count() > 10, "the generations are not alike");
    // And what then opens is what was foretold.
    let c = ahead().zip(told(&again)).find(|(_, (_, ore))| !ore.is_empty()).unwrap().0;
    let foretold = again.unopened(S, c.0, c.1).unwrap().look().0;
    again.push_action(Action { tick: again.now(), player: PlayerId(0), seq: 999, kind: ActionKind::OpenChunks { surface: S, chunks: vec![c] } }).unwrap();
    (0..3).for_each(|_| again.tick());
    assert_eq!(tiles(&again, c), &foretold[..]);
}
