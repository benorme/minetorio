//! What stands in the host's world and not in the sim: walls, trees, hills.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::robot_testing as rt;
use tp_sim::surface::TileRect;
use tp_sim::testing::Driver;
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const Q: QualityId = testing::PLAIN;
const ALL: TileRect = TileRect { x0: -2000, y0: -2000, w: 4000, h: 4000 };

fn obstacles(d: &mut Driver, tiles: &[(i32, i32)], on: bool) {
    let tiles = tiles.iter().map(|&(x, y)| (Pos::new(x, y), on)).collect();
    d.act(ActionKind::SetObstacles { surface: S, tiles });
}
fn rejects(d: &mut Driver) -> usize {
    d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count()
}

#[test]
fn nothing_is_built_where_something_else_stands() {
    let mut d = Driver::new(rt::protos());
    obstacles(&mut d, &[(4, 5), (-1, -33)], true);
    d.run(2);
    assert_eq!(rejects(&mut d), 0);
    d.build("bin", 4, 5);
    d.build("bin", -1, -33);
    d.build("bin", 5, 5);
    d.run(2);
    assert_eq!(rejects(&mut d), 2);
    assert_eq!((d.world.entity_at(S, 4, 5), d.world.entity_at(S, -1, -33)), (None, None));
    assert!(d.world.entity_at(S, 5, 5).is_some());

    // Twice is as good as once, and gone is gone.
    obstacles(&mut d, &[(4, 5)], true);
    obstacles(&mut d, &[(4, 5)], false);
    d.run(2);
    d.build("bin", 4, 5);
    d.run(2);
    assert_eq!(rejects(&mut d), 0);
    assert!(d.world.entity_at(S, 4, 5).is_some());
}

#[test]
fn what_stands_there_already_stays_and_can_be_turned() {
    let mut d = Driver::new(rt::protos());
    d.build("claw", 3, 3);
    d.run(2);
    let claw = d.at(3, 3);
    obstacles(&mut d, &[(3, 3)], true);
    d.act(ActionKind::Rotate { entity: claw, dir: Dir::E });
    d.run(2);
    assert_eq!(rejects(&mut d), 0);
    assert_eq!(d.world.entity_at(S, 3, 3), Some(claw));
}

#[test]
fn what_the_host_tells_comes_before_what_players_do() {
    let mut d = Driver::new(rt::protos());
    d.build("bin", 4, 5);
    let kind = ActionKind::SetObstacles { surface: S, tiles: vec![(Pos::new(4, 5), true)] };
    d.world.push_action(Action { tick: d.world.now(), player: action::HOST, seq: 9000, kind }).unwrap();
    d.run(2);
    assert_eq!(rejects(&mut d), 1);
    assert_eq!(d.world.entity_at(S, 4, 5), None);
}

#[test]
fn robots_wait_until_the_way_is_clear() {
    let mut d = Driver::new(rt::protos());
    d.build("zz-nest", 8, 6);
    d.build("zz-bin-offer", 0, 0);
    d.run(1);
    let (nest, bin) = (d.at(8, 6), d.at(0, 0));
    d.put(nest, role::ROBOTS, "zz-mason", 4);
    d.put(bin, role::MAIN, "zz-post", 5);
    let proto = d.world.protos().entity("zz-post").unwrap();
    let ghost = |x: i32| ActionKind::PlaceGhost {
        surface: S,
        proto,
        pos: Pos::new(x * FX + FX / 2, 4 * FX + FX / 2),
        dir: Dir::N,
        quality: Q,
        force: tp_sim::testing::PLAYER,
    };

    // One in the way from the start, one that a wall is put into while a robot is under way.
    obstacles(&mut d, &[(12, 4)], true);
    d.act(ghost(12));
    d.act(ghost(14));
    d.run(3);
    obstacles(&mut d, &[(14, 4)], true);
    d.run(2000);
    assert_eq!(d.world.ghosts_in(S, ALL).len(), 2);
    assert_eq!((d.world.entity_at(S, 12, 4), d.world.entity_at(S, 14, 4)), (None, None));
    assert!(d.world.ghosts_in(S, ALL).iter().all(|g| d.world.ghost(*g).unwrap().job.is_none()));
    d.world.robots().audit();

    obstacles(&mut d, &[(12, 4), (14, 4)], false);
    d.run(2000);
    assert_eq!(d.world.ghosts_in(S, ALL).len(), 0);
    assert!(d.world.entity_at(S, 12, 4).is_some() && d.world.entity_at(S, 14, 4).is_some());
    assert_eq!(rejects(&mut d), 0);
    d.world.robots().audit();
}

#[test]
fn obstacles_and_named_surfaces_are_saved() {
    let mut d = Driver::new(rt::protos());
    d.run(1);
    d.events();
    d.act(ActionKind::OpenSurface { name: "meadow@70".into() });
    d.act(ActionKind::OpenSurface { name: "meadow@70".into() });
    d.act(ActionKind::OpenSurface { name: "meadow@71".into() });
    obstacles(&mut d, &[(40, -40), (41, -40)], true);
    obstacles(&mut d, &[(41, -40)], false);
    d.run(2);
    let made: Vec<_> = d.events().into_iter().filter_map(|e| if let Event::SurfaceCreated { surface } = e { Some(surface) } else { None }).collect();
    assert_eq!(made, [SurfaceId(1), SurfaceId(2)]);
    assert_eq!(d.world.surface_info(SurfaceId(1)).unwrap().0, "meadow@70");

    let mut again = World::load(&d.world.save()).unwrap();
    assert_eq!(again.save(), d.world.save());
    let s = again.surface(S).unwrap();
    assert_eq!((s.obstacle(40, -40), s.obstacle(41, -40), s.obstacle(40, 40)), (true, false, false));
    again.tick();
}

#[test]
fn a_fresh_world_knows_what_the_old_one_did_and_holds_nothing() {
    let mut d = Driver::new(rt::protos());
    d.build("bin", 4, 5);
    d.run(2);
    let mut w = d.world.fresh(true);
    assert_eq!((w.now(), w.entity_at(S, 4, 5), w.surface_info(S)), (0, None, None));
    let act = |w: &mut World, seq, kind| w.push_action(Action { tick: w.now(), player: action::HOST, seq, kind }).unwrap();
    act(&mut w, 1, ActionKind::OpenSurface { name: "meadow@70".into() });
    w.tick();
    assert_eq!(w.surface_info(S).map(|i| i.0), Some("meadow@70"));
    let proto = w.protos().entity("bin").unwrap();
    let pos = Pos::new(4 * FX + FX / 2, 5 * FX + FX / 2);
    act(&mut w, 2, ActionKind::Build { surface: S, proto, pos, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER });
    w.tick();
    assert!(w.entity_at(S, 4, 5).is_some());
    let again = World::load(&w.save()).unwrap();
    assert_eq!(again.checksum(), w.checksum());
}

// --- heights: each level of an ordinary world is a surface ---

/// A new world with that many surfaces and nothing on them.
fn heights(n: u32) -> World {
    let mut w = Driver::new(rt::protos()).world.fresh(true);
    for i in 0..n {
        let kind = ActionKind::OpenSurface { name: format!("meadow@{i}") };
        w.push_action(Action { tick: 0, player: action::HOST, seq: i, kind }).unwrap();
    }
    w.tick();
    w
}
fn build(w: &mut World, s: SurfaceId, name: &str, x: i32, dir: Dir) -> EntityId {
    let proto = w.protos().entity(name).unwrap();
    let kind = ActionKind::Build { surface: s, proto, pos: Pos::new(x * FX + FX / 2, FX / 2), dir, quality: Q, force: tp_sim::testing::PLAYER };
    w.push_action(Action { tick: w.now(), player: PlayerId(0), seq: w.now() as u32 * 64 + x as u32, kind }).unwrap();
    w.tick();
    w.entity_at(s, x, 0).expect(name)
}

#[test]
fn what_runs_every_tick_visits_only_heights_with_something_on_them() {
    let mut w = heights(100);
    assert!(w.surface_info(SurfaceId(99)).is_some());
    assert!(w.entities().surfaces_in_use().is_empty());
    let high = build(&mut w, SurfaceId(57), "bin", 0, Dir::N);
    build(&mut w, SurfaceId(57), "bin", 1, Dir::N);
    build(&mut w, SurfaceId(3), "bin", 0, Dir::N);
    assert_eq!(w.entities().surfaces_in_use(), [3, 57]);

    // It is worked out again after loading, and the two worlds stay the same.
    let mut again = World::load(&w.save()).unwrap();
    assert_eq!(again.entities().surfaces_in_use(), [3, 57]);
    for w in [&mut w, &mut again] {
        for (seq, x) in [(9000, 0), (9001, 1)] {
            let entity = w.entity_at(SurfaceId(57), x, 0).unwrap();
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind: ActionKind::Mine { entity } }).unwrap();
        }
        (0..50).for_each(|_| w.tick());
        assert_eq!(w.entities().surfaces_in_use(), [3]);
        assert!(w.entities().info(high).is_none());
    }
    assert_eq!(again.checksum(), w.checksum());
}

/// How much has come to the end of a short line on a surface, tick by tick.
fn line(w: &mut World, s: SurfaceId) -> Vec<u32> {
    testing::free_power(w, s);
    let from = build(w, s, "bin", 0, Dir::N);
    build(w, s, "claw", 1, Dir::W);
    for x in 2..6 {
        build(w, s, "slatway", x, Dir::E);
    }
    build(w, s, "claw", 6, Dir::W);
    let to = build(w, s, "bin", 7, Dir::N);
    let item = ItemId(w.protos().items.find("plate").unwrap_or(0) as u16);
    testing::put(w, from, ItemStack { item, quality: Q, count: 20 });
    testing::poke_arms(w);
    let held = |w: &World| w.slots(to, role::MAIN).unwrap().iter().map(|s| s.count).sum();
    (0..1200)
        .map(|_| {
            w.tick();
            held(w)
        })
        .collect()
}

#[test]
fn a_height_that_lay_empty_for_long_works_like_a_new_one() {
    let want = line(&mut heights(1), S);
    assert!(*want.last().unwrap() > 5, "the line has to run: {:?}", want.last());
    let mut w = heights(100);
    (0..5000).for_each(|_| w.tick());
    assert_eq!(line(&mut w, SurfaceId(57)), want);
}
