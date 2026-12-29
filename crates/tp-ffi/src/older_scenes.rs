//! Scenes for the worlds of older forms: a factory with research, pipes and heat, a platform
//! on its way, a pole of a better quality, and track beside its grid. Made by actions with invented prototypes, all of them.
//!
//! This same file made five of the worlds in `older/survival/` and `older/menus/`, with the
//! code of those forms.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::space::{PlatformSchedule, SpaceSection, TIMES_ONE};
use tp_sim::space_testing::{self as st, HOME, REEF};
use tp_sim::testing::{self as t, Driver, PLAIN, PLAYER};
use tp_sim::*;
use tp_space::{Cond, Key, Record, Request, Schedule, Wait};

const GROUND: SurfaceId = SurfaceId(0);
const UP: SurfaceId = SurfaceId(1);

/// Builds with the north-west corner at a tile, and runs a tick.
fn put(d: &mut Driver, surface: SurfaceId, n: &str, x: i32, y: i32, dir: Dir) -> EntityId {
    let proto = d.world.protos().entity(n).unwrap();
    let (w, h) = d.world.protos().entities[proto.idx()].size(dir);
    let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
    d.act(ActionKind::Build { surface, proto, pos, dir, quality: PLAIN, force: PLAYER });
    d.run(1);
    d.world.entity_at(surface, x, y).unwrap_or_else(|| panic!("{n} at {x},{y}: {:?}", d.events()))
}
fn row(d: &mut Driver, s: SurfaceId, n: &str, xs: std::ops::Range<i32>, y: i32, dir: Dir) {
    xs.for_each(|x| _ = put(d, s, n, x, y, dir));
}
/// Nothing was turned down, and the last events are still there.
fn done(mut d: Driver, ticks: u64) -> Driver {
    let all = d.events();
    assert!(!all.iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{all:?}");
    d.run(ticks);
    d
}

/// Ore to plates to ratchets to research, on a grid with a night, and an action that is still
/// to come.
pub fn factory() -> Driver {
    let (s, e, n) = (GROUND, Dir::E, Dir::N);
    let mut d = Driver::powered(t::protos());
    d.act(ActionKind::SetDay { surface: s, day: Day { length: 5000, ..Day::default() } });
    d.ore(0, 7, 9, 3, 4000);
    row(&mut d, s, "slatway", 0..25, 10, e);
    row(&mut d, s, "slatway", 12..26, 5, e);
    put(&mut d, s, "slat-fork", 26, 5, e);
    row(&mut d, s, "slatway", 27..35, 5, e);
    row(&mut d, s, "slatway", 27..35, 6, e);
    for (i, j) in [(1, 11), (9, 8), (16, 8), (21, 8), (26, 8), (31, 8), (31, 4), (9, 12), (36, 3)] {
        put(&mut d, s, "mast", i, j, n);
    }
    put(&mut d, s, "dynamo", 2, 12, n);
    put(&mut d, s, "cell", 0, 12, n);
    put(&mut d, s, "sunplate", 6, 12, n);
    [0, 3, 6].iter().for_each(|&x| _ = put(&mut d, s, "auger", x, 7, Dir::S));
    for x in [12, 17, 22] {
        put(&mut d, s, "claw", x, 9, Dir::S);
        put(&mut d, s, "kiln", x, 7, n);
        put(&mut d, s, "claw-slow", x, 6, Dir::S);
        put(&mut d, s, "claw-slow", x + 2, 8, e);
        let bin = put(&mut d, s, "bin", x + 3, 8, n);
        d.put(bin, role::MAIN, "peat-brick", 50);
    }
    put(&mut d, s, "claw", 29, 4, Dir::S);
    let bench = put(&mut d, s, "bench-mid", 28, 1, n);
    d.recipe(bench, "press-ratchet");
    put(&mut d, s, "claw", 31, 2, Dir::W);
    put(&mut d, s, "study", 32, 1, n);
    put(&mut d, s, "claw", 29, 7, n);
    let bench = put(&mut d, s, "bench-slow", 28, 8, n);
    d.recipe(bench, "press-ratchet");
    put(&mut d, s, "claw", 31, 9, Dir::W);
    put(&mut d, s, "crate", 32, 9, n);
    [(0, false), (2, true)].iter().for_each(|&(t, queue)| d.act(ActionKind::SetResearch { force: PLAYER, tech: TechId(t), queue }));
    let mut d = done(d, 4000);
    let later = ActionKind::Mine { entity: bench };
    let seq = d.last_seq() + 1;
    d.world.push_action(Action { tick: d.world.now() + 200, player: PlayerId(0), seq, kind: later }).unwrap();
    d
}

/// A lake pump, steam, recipes with fluids, a tank behind a pump, and two heat sources.
pub fn pipes() -> Driver {
    let (s, e, n) = (GROUND, Dir::E, Dir::N);
    let mut d = Driver::powered(tp_sim::testing_fluids::protos());
    let bog = d.world.protos().tile("bog").unwrap();
    (-2..4).for_each(|cx| d.act(ActionKind::SetTiles { surface: s, cx, cy: -1, tiles: vec![bog; 1024] }));
    d.run(1);
    put(&mut d, s, "dredge", 0, 0, n);
    (1..12).for_each(|y| _ = put(&mut d, s, "duct", 0, y, n));
    put(&mut d, s, "scalder", 1, 11, Dir::S);
    row(&mut d, s, "duct", 2..7, 13, n);
    [1, 5].iter().for_each(|&x| _ = put(&mut d, s, "whirler", x, 14, n));
    for (x, y) in [(4, 14), (4, 8), (9, 4), (10, 8), (10, 14), (16, 8)] {
        put(&mut d, s, "mast", x, y, n);
    }
    put(&mut d, s, "sunplate", 4, 4, n);
    row(&mut d, s, "slatway", 3..9, 9, Dir::W);
    let fuel = put(&mut d, s, "bin", 10, 9, n);
    put(&mut d, s, "claw", 9, 9, e);
    put(&mut d, s, "claw", 3, 10, n);
    row(&mut d, s, "duct", 1..34, 1, n);
    let stew = put(&mut d, s, "bench-wet", 11, 2, n);
    put(&mut d, s, "duct", 11, 5, n);
    put(&mut d, s, "shunt", 12, 5, e);
    (5..9).for_each(|y| _ = put(&mut d, s, "duct", 14, y, n));
    put(&mut d, s, "vat", 15, 5, n);
    let set = put(&mut d, s, "bench-wet", 14, 9, n);
    put(&mut d, s, "claw", 13, 10, Dir::W);
    let blanks = put(&mut d, s, "bin", 12, 10, n);
    put(&mut d, s, "claw", 17, 10, Dir::W);
    put(&mut d, s, "bin", 18, 10, n);
    let piles = [30, 33].map(|x| put(&mut d, s, "pile", x, 11, n));
    put(&mut d, s, "rod", 31, 10, n);
    put(&mut d, s, "quencher", 30, 8, n);
    (2..10).for_each(|y| _ = put(&mut d, s, "duct", 33, y, n));
    put(&mut d, s, "whirler-hot", 30, 3, n);
    d.recipe(stew, "t-stew");
    d.recipe(set, "v-set");
    (0..4).for_each(|_| d.put(fuel, role::MAIN, "peat-brick", 50));
    (0..5).for_each(|_| d.put(blanks, role::MAIN, "plate-blank", 100));
    piles.iter().for_each(|&p| d.put(p, role::FUEL, "glow-bead", 2));
    d.run(1);
    done(d, 3000)
}

/// A silo that loads what a platform asks for, and the platform with engines, brewers, a net,
/// a list of stops and stones in its way.
pub fn flight() -> Driver {
    let n = Dir::N;
    let mut d = Driver::new(st::with_spawns(&[st::ORE_CLOD, st::ICE_CLOD, st::BOULDER], 3));
    d.act(ActionKind::SetPlanet { surface: GROUND, location: HOME });
    d.run(1);
    let silo = put(&mut d, GROUND, "zzy-silo", 0, 0, n);
    for (x, what) in [(1, "plate-blank"), (3, "ratchet")] {
        let bin = put(&mut d, GROUND, "bin", x, -2, n);
        put(&mut d, GROUND, "claw-bulk", x, -1, n);
        d.put(bin, role::MAIN, what, 2000);
    }
    d.put(silo, role::INPUT, "plate-blank", 20);
    let pad = put(&mut d, GROUND, "zzy-pad", 0, 10, n);
    d.act(ActionKind::CreatePlatform { force: PLAYER, location: HOME, name: "scow".into() });
    d.run(1);
    let deck = d.world.protos().tile("zz-deck").unwrap();
    for (cx, cy) in [(-1, -1), (0, -1), (-1, 0), (0, 0)] {
        let on = |i: i32| (-20..20).contains(&(cx * CHUNK + i % CHUNK)) && (-12..12).contains(&(cy * CHUNK + i / CHUNK));
        let tiles = (0..CHUNK * CHUNK).map(|i| if on(i) { deck } else { TileId::NONE }).collect();
        d.act(ActionKind::SetTiles { surface: UP, cx, cy, tiles });
    }
    d.run(1);
    let hub = put(&mut d, UP, "zzy-helm", -2, -2, n);
    (0..4).for_each(|k| _ = put(&mut d, UP, "sunplate", -20 + k * 3, 9, n));
    [0, 3].iter().for_each(|&x| _ = put(&mut d, UP, "zzy-burner", x, 9, n));
    for (x, y, recipe, ducts, dy) in [(-6, 6, "zz-brew-fuel", -6..0, 9), (9, 7, "zz-brew-oxide", 6..10, 10)] {
        let brewer = put(&mut d, UP, "bench-wet", x, y, n);
        d.recipe(brewer, recipe);
        row(&mut d, UP, "duct", ducts, dy, n);
        let bin = put(&mut d, UP, "bin", x + 1, y - 2, n);
        put(&mut d, UP, "claw", x + 1, y - 1, n);
        d.put(bin, role::MAIN, "ash", 500);
    }
    put(&mut d, UP, "zzy-net", -6, -13, n);
    put(&mut d, UP, "claw", -5, -10, n);
    put(&mut d, UP, "bin", -5, -9, n);
    for (dock, what, count) in [(hub, "ratchet", 100), (pad, "ash", 60)] {
        let requests = vec![Request::from_planet(Key::new(d.world.protos().item(what).unwrap(), PLAIN), count, HOME)];
        let all = SpaceSection { active: true, multiplier: TIMES_ONE, group: String::new(), requests };
        d.act(ActionKind::SetSpaceRequests { entity: dock, sections: vec![all] });
    }
    d.put(hub, role::MAIN, "ash", 300);
    let stop = |at, conds: &[Cond]| Record::new(at, &conds.iter().map(|c| Wait::and(*c)).collect::<Vec<_>>());
    let records = vec![stop(HOME, &[Cond::AllRequests, Cond::Inactivity(50)]), stop(REEF, &[Cond::Time(200)])];
    let schedule = PlatformSchedule { schedule: Schedule { records, interrupts: vec![] }, ..Default::default() };
    d.act(ActionKind::SetPlatformSchedule { platform: 0, schedule, current: 0 });
    d.run(1);
    done(d, 6400)
}

/// A pole of a better quality and two benches. One stands where every pole of its kind gives
/// power, the other where forms from PLACING on let a better one do so. The dynamo comes later.
pub fn poles() -> Driver {
    let n = Dir::N;
    let mut d = Driver::powered(t::protos());
    d.run(1);
    d.build_with("mast", 0, 0, n, QualityId(0));
    d.run(1);
    for x in [-4, 4] {
        let bench = put(&mut d, GROUND, "bench-mid", x, 0, n);
        d.recipe(bench, "press-ratchet");
        d.put(bench, role::INPUT, "plate-blank", 20);
        d.run(1);
    }
    let mut d = done(d, 10);
    let proto = d.world.protos().entity("dynamo").unwrap();
    let kind = ActionKind::Build { surface: GROUND, proto, pos: Pos::new(FX / 2, 5 * FX / 2), dir: n, quality: PLAIN, force: PLAYER };
    d.world.push_action(Action { tick: d.world.now() + 30, player: PlayerId(0), seq: d.last_seq() + 1, kind }).unwrap();
    d
}

/// Three rows of track that lead north, two tiles to a piece. The first lies one tile beside the
/// grid that track keeps to since form PLACING, the second one tile further along, the third on
/// it. Only the code of the fourth demo lays the first two.
pub fn track() -> Driver {
    use tp_sim::proto::{ItemProto, Table};
    let mut p = tp_sim::rail_testing::rail_protos();
    let mut items: Vec<(String, ItemProto)> = p.items.iter().map(|(n, i)| (n.into(), i.clone())).collect();
    for name in ["tieway", "halt"] {
        items.push((name.into(), ItemProto { stack_size: 50, places: p.entity(name).unwrap(), ..Default::default() }));
    }
    p.items = Table::new(items).unwrap();
    p.index();
    let turf = p.tile("turf").unwrap();
    let mut d = Driver::powered(p);
    for c in 0..36 {
        d.act(ActionKind::SetTiles { surface: GROUND, cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![turf; 1024] });
    }
    for (x, y) in [(-9, 2), (0, 3), (8, 2)] {
        (0..4).for_each(|i| d.build("tieway", x, y + 2 * i));
    }
    d.run(10);
    d
}

#[test]
fn factory_is_the_same() {
    crate::older_tests::scene("factory.tps", || factory().world.save());
    let w = factory().world;
    let made = |n| w.stats().made(w.protos().item(n).unwrap());
    assert!(made("ratchet") > 20, "{} ratchets", made("ratchet"));
}

#[test]
fn pipes_are_the_same() {
    crate::older_tests::scene("pipes.tps", || pipes().world.save());
    let w = pipes().world;
    assert!(w.stats().made(w.protos().item("ratchet").unwrap()) > 5);
    assert!((0..4).all(|f| w.stats().fluid_made(FluidId(f)) > 0 || f == 0));
}

#[test]
fn flight_is_the_same() {
    crate::older_tests::scene("flight.tps", || flight().world.save());
    let w = flight().world;
    let p = w.platform(tp_space::PlatformId(0)).unwrap().view;
    let stones = w.space().asteroids(p.id).count();
    assert!(p.state == tp_space::State::OnPath && p.trips > 0 && stones > 20, "{:?}, {} trips, {stones} stones", p.state, p.trips);
}

#[test]
fn poles_are_the_same() {
    crate::older_tests::scene("poles.tps", || poles().world.save());
    let mut today = poles().world;
    let mut older = crate::older_tests::stored("SURVIVAL", "poles.tps", &today);
    let bench = |w: &World, x| {
        let v = w.crafter_view(w.entity_at(GROUND, x, 0).unwrap()).unwrap();
        (v.state, v.cycles, v.progress, v.draw)
    };
    for _ in 0..600 {
        today.tick();
        older.tick();
        for w in [&today, &older] {
            assert_eq!([bench(w, -4), bench(w, 4)], [bench(&today, -4); 2], "at {}", w.now());
        }
    }
    assert!(bench(&older, 4).1 > 2);
}

/// What the fourth demo let lie beside the grid stays there, and what lies on the grid is not
/// joined to it.
#[test]
fn track_beside_the_grid_stays() {
    // How many pieces a row has, by where its middle is, and at how many places two of them meet.
    let row = |w: &World, xs: [i32; 2]| {
        let all: Vec<_> = w.entities().iter().filter_map(|(id, _)| w.track_ends(id)).map(|t| t.0.map(|e| e.pos)).filter(|e| xs.contains(&(e[0].x / FX))).collect();
        let meet = |i: usize, j: usize| all[i].iter().any(|p| all[j].contains(p));
        (all.len(), (0..all.len()).map(|i| (0..i).filter(|j| meet(i, *j)).count()).sum::<usize>())
    };
    let rows = |w: &World| [[-8, -9], [1, 1], [9, 9]].map(|xs| row(w, xs));
    let today = track();
    assert_eq!(rows(&today.world), [(0, 0), (0, 0), (4, 3)], "today it is refused");
    let mut d = today.resume(crate::older_tests::stored("SURVIVAL", "track.tps", &today.world));
    assert_eq!(rows(&d.world), [(4, 3); 3]);
    d.events();
    // The next piece of each row, as near to its end as the grid allows.
    for x in [-10, 0, 8] {
        d.build("tieway", x, 10);
    }
    d.run(2);
    assert!(!d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
    assert_eq!(rows(&d.world), [(5, 3), (5, 3), (5, 4)]);
}
