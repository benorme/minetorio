//! Platforms, rockets, collectors and thrusters in the world.

use std::collections::BTreeMap;
use std::sync::Arc;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::combat_protos::{BodySpec, HP};
use tp_sim::entity::EntityInfo;
use tp_sim::proto::AsteroidChunkId;
use tp_sim::space::{PlatformSchedule, SpaceSection, TIMES_ONE};
use tp_sim::space_build::{PlatformSetup, PodEnd, PodSetup, SiloSetup};
use tp_sim::space_testing::{self as st, FUEL, HOME, LOAD, MOOR, OXIDE, REEF};
use tp_sim::surface::TileRect;
use tp_sim::testing::Driver;
use tp_sim::testing_combat as tc;
use tp_sim::testing_fluids as tf;
use tp_sim::*;
use tp_space::{Cond, History, Key, Place, PlatformId, Record, Request, Schedule, Stage, State, Wait};

const Q: QualityId = tp_sim::testing::PLAIN;
const F: ForceId = tp_sim::testing::PLAYER;
const GROUND: SurfaceId = SurfaceId(0);
const P: PlatformId = PlatformId(0);
/// The first platform's surface.
const UP: SurfaceId = SurfaceId(1);
const UNIT: u64 = 1 << 16;

// --- by actions ---

fn yard(p: Prototypes) -> Driver {
    let mut d = Driver::new(p);
    d.act(ActionKind::SetPlanet { surface: GROUND, location: HOME });
    d.run(1);
    d
}
fn item(d: &Driver, n: &str) -> ItemId {
    d.world.protos().item(n).unwrap()
}
fn key(d: &Driver, n: &str) -> Key {
    Key::new(item(d, n), Q)
}
fn info(p: &Prototypes, s: SurfaceId, n: &str, x: i32, y: i32, dir: Dir) -> EntityInfo {
    let proto = p.entity(n).unwrap();
    let (w, h) = p.entities[proto.idx()].size(dir);
    EntityInfo { pos: Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2), proto, surface: s, dir, quality: Q, force: F }
}
/// Builds with the north-west corner at a tile, and runs a tick.
fn put(d: &mut Driver, s: SurfaceId, n: &str, x: i32, y: i32, dir: Dir) -> EntityId {
    let EntityInfo { pos, proto, surface, dir, quality, force } = info(d.world.protos(), s, n, x, y, dir);
    d.act(ActionKind::Build { surface, proto, pos, dir, quality, force });
    d.run(1);
    let e = d.world.entity_at(s, x, y).unwrap_or_else(|| panic!("{n} at {x},{y}: {:?}", d.events()));
    assert_eq!(d.world.entities().info(e).unwrap().proto, proto);
    e
}
/// Deck from `x0,y0` to `x1,y1`, all in as many chunks as it takes.
fn deck(p: &Prototypes, x0: i32, y0: i32, x1: i32, y1: i32) -> Vec<((i32, i32), Vec<TileId>)> {
    let t = p.tile("zz-deck").unwrap();
    let c = |v: i32| v.div_euclid(CHUNK);
    let mut v = vec![];
    for cx in c(x0)..=c(x1 - 1) {
        for cy in c(y0)..=c(y1 - 1) {
            let on = |i: i32| {
                let (x, y) = (cx * CHUNK + i % CHUNK, cy * CHUNK + i / CHUNK);
                (x0..x1).contains(&x) && (y0..y1).contains(&y)
            };
            v.push(((cx, cy), (0..CHUNK * CHUNK).map(|i| if on(i) { t } else { TileId::NONE }).collect()));
        }
    }
    v
}
/// A platform with a hub in the middle of 40 by 24 tiles, and sunplates.
fn platform(d: &mut Driver, at: tp_space::LocationId) -> (PlatformId, EntityId) {
    let p = PlatformId(d.world.platforms().count() as u32);
    d.act(ActionKind::CreatePlatform { force: F, location: at, name: "scow".into() });
    d.run(1);
    let s = d.world.platform(p).unwrap().view.surface;
    for ((cx, cy), tiles) in deck(d.world.protos(), -20, -12, 20, 12) {
        d.act(ActionKind::SetTiles { surface: s, cx, cy, tiles });
    }
    d.run(1);
    let hub = put(d, s, "zzy-helm", -2, -2, Dir::N);
    for k in 0..4 {
        put(d, s, "sunplate", -20 + k * 3, 9, Dir::N);
    }
    d.run(2);
    assert_eq!(d.world.platform(p).unwrap().hub, hub);
    (p, hub)
}
fn ask(d: &mut Driver, dock: EntityId, what: &[(&str, u32, tp_space::LocationId)]) {
    let requests = what.iter().map(|w| Request::from_planet(key(d, w.0), w.1, w.2)).collect();
    let all = SpaceSection { active: true, multiplier: TIMES_ONE, group: String::new(), requests };
    d.act(ActionKind::SetSpaceRequests { entity: dock, sections: vec![all] });
}
fn plan(d: &mut Driver, p: PlatformId, stops: &[(tp_space::LocationId, &[Cond])]) {
    let records = stops.iter().map(|s| Record::new(s.0, &s.1.iter().map(|c| Wait::and(*c)).collect::<Vec<_>>())).collect();
    let schedule = PlatformSchedule { schedule: Schedule { records, interrupts: vec![] }, ..Default::default() };
    d.act(ActionKind::SetPlatformSchedule { platform: p.0, schedule, current: 0 });
}
fn quiet(d: &mut Driver) -> Vec<Event> {
    let ev = d.events();
    assert!(!ev.iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{ev:?}");
    ev
}
fn rejected(d: &mut Driver, kind: ActionKind) -> Option<u8> {
    d.events();
    d.act(kind);
    d.run(1);
    d.events().iter().find_map(|e| if let Event::ActionRejected { reason, .. } = e { Some(*reason) } else { None })
}
fn state(d: &Driver, p: PlatformId) -> State {
    d.world.platform(p).unwrap().view.state
}
fn until(d: &mut Driver, most: u64, what: &str, f: impl Fn(&Driver) -> bool) -> u64 {
    (0..most).find(|_| { let yes = f(d); if !yes { d.run(1) } yes }).unwrap_or_else(|| panic!("never: {what}"))
}
/// Two thrusters at the stern on one line of tanks each fluid.
fn engines(d: &mut Driver, s: SurfaceId) -> [EntityId; 2] {
    [put(d, s, "zzy-burner", 0, 9, Dir::N), put(d, s, "zzy-burner", 3, 9, Dir::N)]
}
fn fuel(d: &mut Driver, e: EntityId, units: u64) {
    for (b, f) in [(0, FUEL), (1, OXIDE)] {
        assert_eq!(tf::pour(&mut d.world, e, b, f, units * UNIT), units * UNIT);
    }
}

// --- a rocket on request ---------------------------------------------------------------

/// Silo, chests and arms on the ground; hub, arm and bin above.
fn supply() -> (Driver, [EntityId; 4]) {
    let mut d = yard(st::protos());
    let silo = put(&mut d, GROUND, "zzy-silo", 0, 0, Dir::N);
    let mut fed = vec![];
    for (x, what, n) in [(1, "plate-blank", 400), (3, "ratchet", 1000)] {
        let bin = put(&mut d, GROUND, "bin", x, -2, Dir::N);
        put(&mut d, GROUND, "claw", x, -1, Dir::N);
        d.put(bin, role::MAIN, what, n);
        fed.push(bin);
    }
    let (_, hub) = platform(&mut d, HOME);
    // Hub, arm, bin from west to east.
    put(&mut d, UP, "claw", 2, 0, Dir::W);
    let bin = put(&mut d, UP, "bin", 3, 0, Dir::N);
    ask(&mut d, hub, &[("ratchet", 100, HOME)]);
    d.run(1);
    quiet(&mut d);
    (d, [silo, hub, bin, fed[1]])
}

#[test]
fn a_silo_supplies_what_a_platform_asks_for() {
    let (mut d, [silo, hub, bin, stock]) = supply();
    let first = until(&mut d, 5000, "a launch", |d| d.world.pods().count() > 0);
    let (pod, ends) = d.world.pods().next().unwrap();
    assert_eq!((ends, pod.arrive - pod.depart), ([silo, hub], 300));
    assert_eq!(d.world.pod_cargo(pod.id), [(key(&d, "ratchet"), LOAD)]);
    let v = d.world.silo_view(silo).unwrap();
    assert_ne!(v.rocket, rocket::READY, "it took {first} ticks");
    until(&mut d, 400, "it lands", |d| d.world.pods().count() == 0);
    let ev = quiet(&mut d);
    let of = |f: &dyn Fn(&Event) -> bool| ev.iter().filter(|e| f(e)).count();
    assert_eq!(of(&|e| matches!(e, Event::PodSent { from, .. } if *from == silo)), 1);
    assert_eq!(of(&|e| matches!(e, Event::PodLanded { at, .. } if *at == hub)), 1);
    // The arm empties the hub, which goes on asking until its bin is full.
    until(&mut d, 40_000, "300 pieces in the bin", |d| d.count(bin, role::MAIN, "ratchet") >= 300);
    let kinds = |d: &Driver, r| d.world.slots(silo, r).unwrap().iter().filter(|s| s.count > 0).map(|s| s.item).collect::<Vec<_>>();
    assert!(!kinds(&d, role::CARGO).contains(&item(&d, "plate-blank")));
    // Nothing got lost on the way.
    let up = |d: &Driver| {
        let on_the_way: u32 = d.world.pods().map(|p| d.world.pod_cargo(p.0.id).iter().map(|c| c.1).sum::<u32>()).sum();
        let hands: u32 = [(3, -1, GROUND), (2, 0, UP)].iter().map(|&(x, y, s)| {
            let e = d.world.entity_at(s, x, y).unwrap();
            d.world.arm(e).unwrap().held.count
        }).sum();
        on_the_way + hands + [(silo, role::CARGO), (hub, role::MAIN), (bin, role::MAIN), (stock, role::MAIN)].iter().map(|&(e, r)| d.count(e, r, "ratchet")).sum::<u32>()
    };
    assert_eq!(up(&d), 1000);
}

#[test]
fn robots_load_an_automatic_silo_with_what_is_asked_for() {
    let mut d = yard(st::protos());
    let nest = put(&mut d, GROUND, "zz-nest", 10, 0, Dir::N);
    d.put(nest, role::ROBOTS, "zz-porter", 20);
    let shelf = put(&mut d, GROUND, "zz-bin-offer", 8, 0, Dir::N);
    d.put(shelf, role::MAIN, "ratchet", 200);
    d.put(shelf, role::MAIN, "murk-lump", 200);
    let silos = [0, 16].map(|y| put(&mut d, GROUND, "zzy-silo", 0, y, Dir::N));
    for s in silos {
        d.put(s, role::INPUT, "plate-blank", 10);
        d.act(ActionKind::SetSilo { entity: s, automatic: true });
    }
    d.run(800);
    // Nothing is asked for, so nothing is brought.
    assert_eq!(silos.map(|s| d.world.silo_view(s).unwrap().task), [Key::NONE; 2]);
    let (_, hub) = platform(&mut d, HOME);
    ask(&mut d, hub, &[("murk-lump", 30, HOME)]);
    d.run(5);
    let tasks = silos.map(|s| d.world.silo_view(s).unwrap().task);
    assert_eq!(tasks, [key(&d, "murk-lump"), Key::NONE], "one rocket is enough");
    until(&mut d, 5000, "lumps in the hub", |d| d.count(hub, role::MAIN, "murk-lump") == LOAD);
    d.run(2000);
    let left = |d: &Driver| silos.map(|s| ["ratchet", "murk-lump"].map(|n| d.count(s, role::CARGO, n) + d.count(s, role::TRASH, n)));
    assert_eq!(left(&d), [[0; 2]; 2]);
    assert_eq!(d.world.space().demands().count(), 0);
    // Both at once: a silo each.
    ask(&mut d, hub, &[("murk-lump", 200, HOME), ("ratchet", 5, HOME)]);
    until(&mut d, 8000, "ratchets too", |d| d.count(hub, role::MAIN, "ratchet") == LOAD);
    until(&mut d, 8000, "and more lumps", |d| d.count(hub, role::MAIN, "murk-lump") == 200);
    quiet(&mut d);
}

// --- flight -----------------------------------------------------------------------------

/// Brewers for both fluids, piped to the engines. Returns the bins they are fed
/// ash from.
fn brewery(d: &mut Driver, s: SurfaceId) -> [EntityId; 2] {
    let mut bins = vec![];
    for (x, y, recipe, ducts, dy) in [(-6, 6, "zz-brew-fuel", -6..0, 9), (9, 7, "zz-brew-oxide", 6..10, 10)] {
        let e = put(d, s, "bench-wet", x, y, Dir::N);
        d.recipe(e, recipe);
        ducts.for_each(|x| _ = put(d, s, "duct", x, dy, Dir::N));
        bins.push(put(d, s, "bin", x + 1, y - 2, Dir::N));
        put(d, s, "claw", x + 1, y - 1, Dir::N);
    }
    quiet(d);
    [bins[0], bins[1]]
}

#[test]
fn a_platform_flies_its_schedule_on_fluids_made_on_board() {
    let mut d = yard(st::protos());
    let (p, _) = platform(&mut d, HOME);
    engines(&mut d, UP);
    let bins = brewery(&mut d, UP);
    plan(&mut d, p, &[(MOOR, &[Cond::Time(60)]), (HOME, &[Cond::Time(60)])]);
    d.run(50);
    assert_eq!((state(&d, p), d.world.platform(p).unwrap().thrust), (State::NoThrust, 0));
    let sun = |d: &Driver| d.world.surface(UP).unwrap().day().strength;
    assert_eq!(sun(&d), 3 << 16);
    // Enough to leave on, not to arrive.
    bins.iter().for_each(|&b| d.put(b, role::MAIN, "ash", 6));
    until(&mut d, 3000, "it leaves", |d| state(d, p) == State::OnPath);
    let speed = |d: &Driver| match d.world.platform(p).unwrap().view.place { Place::On { speed, .. } => speed, _ => -1 };
    until(&mut d, 20_000, "tanks run dry", |d| d.world.platform(p).unwrap().thrust == 0);
    until(&mut d, 20_000, "it comes to rest", |d| speed(d) == 0);
    let stuck = d.world.platform(p).unwrap();
    assert!(stuck.progress > 0 && stuck.progress < 1 << 32 && stuck.ahead == MOOR && stuck.thrust == 0);
    assert!(sun(&d) < 3 << 16 && sun(&d) > 1 << 16, "between the two places");
    assert_eq!(d.world.thruster_level(d.world.entity_at(UP, 1, 10).unwrap()), Some(0));
    // More fuel, and it goes on.
    bins.iter().for_each(|&b| d.put(b, role::MAIN, "ash", 1000));
    until(&mut d, 300, "it moves again", |d| speed(d) > 0);
    assert!(d.world.thruster_level(d.world.entity_at(UP, 1, 10).unwrap()).unwrap() > 0);
    d.events();
    let mut stops = vec![];
    for _ in 0..60_000 {
        d.run(1);
        for e in d.events() {
            match e {
                Event::PlatformArrived { location, .. } => stops.push(location),
                Event::ActionRejected { .. } => panic!("{e:?}"),
                _ => {}
            }
        }
        if stops.len() == 4 {
            break;
        }
    }
    assert_eq!(stops, [MOOR, HOME, MOOR, HOME]);
    assert_eq!((sun(&d), d.world.platform(p).unwrap().view.trips), (3 << 16, 4));
}

/// Every unit that leaves the tanks was burnt in equal parts, for thrust the
/// platform was given.
#[test]
fn thrusters_burn_only_on_the_way_and_only_what_is_used() {
    let mut d = yard(st::protos());
    let (p, _) = platform(&mut d, HOME);
    let [a, _] = engines(&mut d, UP);
    fuel(&mut d, a, 1500);
    let held = |d: &Driver| [0, 1].map(|b| d.world.fluid_view(a, b).unwrap().total);
    d.run(500);
    assert_eq!(held(&d), [1500 * UNIT; 2]);
    let thrust = d.world.platform(p).unwrap().thrust;
    // 75 %: between a tenth of a unit at full effect and one unit at half.
    assert!((90_000..102_000).contains(&thrust), "{thrust}");
    d.act(ActionKind::SendPlatform { platform: p.0, to: MOOR });
    d.run(200);
    let left = held(&d);
    assert_eq!(left[0], left[1]);
    let used = 1500 * UNIT - left[0];
    assert!(used > 250 * UNIT && used < 400 * UNIT, "{}", used / UNIT);
    until(&mut d, 20_000, "it arrives", |d| state(d, p) == State::NoSchedule);
    assert_eq!(d.world.platform(p).unwrap().view.place, Place::At(MOOR));
    let left = held(&d);
    d.run(500);
    assert_eq!((held(&d), left[0] == left[1]), (left, true));
    quiet(&mut d);
}

// --- asteroids ----------------------------------------------------------------------------

/// Collectors at the bow feed a crusher, whose ash becomes both fluids.
#[test]
fn chunks_become_thrust_in_a_closed_loop() {
    let mut d = yard(st::with_spawns(&[st::ORE_CLOD, st::ICE_CLOD], 20));
    let (p, _) = platform(&mut d, HOME);
    let [a, _] = engines(&mut d, UP);
    let bins = brewery(&mut d, UP);
    let ore = AsteroidChunkId(1);
    let mut nets = vec![];
    for (k, x) in [(0, -5), (1, 10)] {
        // Its lower two rows on the deck.
        let n = put(&mut d, UP, "zzy-net", x - 1, -13, Dir::N);
        d.act(ActionKind::SetCollector { entity: n, chunks: vec![ore] });
        put(&mut d, UP, "claw", x, -10, Dir::N);
        let crusher = put(&mut d, UP, "bench-quick", x - 1, -9, Dir::N);
        d.recipe(crusher, "zz-crush");
        put(&mut d, UP, "claw", x, -6, Dir::N);
        // A belt down to the bin of the brewer.
        let end = d.world.entities().info(bins[k]).unwrap().pos.tile();
        assert_eq!(end.0, x);
        (-5..end.1 - 1).for_each(|y| _ = put(&mut d, UP, "slatway", x, y, Dir::S));
        put(&mut d, UP, "claw", x, end.1 - 1, Dir::N);
        nets.push(n);
    }
    // To get under way.
    fuel(&mut d, a, 700);
    plan(&mut d, p, &[(MOOR, &[Cond::Time(60)]), (HOME, &[Cond::Time(60)])]);
    let mut trips = 0;
    for _ in 0..120_000 {
        d.run(1);
        trips = d.world.platform(p).unwrap().view.trips;
        assert!(nets.iter().all(|&n| d.count(n, role::MAIN, "zzy-clod-ice") == 0), "filtered out");
    }
    let made = d.world.stats().fluid_made(FUEL);
    assert!(trips >= 6, "{trips} trips");
    assert!(made > 700 * UNIT, "{made}");
    assert!(nets.iter().all(|&n| d.world.entities().info(n).is_some()));
}

/// The space prototypes with everything that fights, and boulders to shoot at.
fn armed(p: Prototypes) -> Prototypes {
    let mut p = tc::add(p);
    let c = &mut p.combat;
    let body = tp_sim::combat_protos::BodySpecId(c.bodies.len() as u16);
    let half = Pos::new(128, 128);
    c.bodies.push(BodySpec { health: 100 * HP, half, class: tp_sim::combat_protos::class::CREATURE, group: 30, ..Default::default() });
    let proto = p.entity("zz-post").unwrap();
    p.combat.body_of.insert(proto, body);
    p.space.asteroids[st::BOULDER.idx()].entity = proto;
    p.index();
    p
}
fn hits(ev: &[Event]) -> Vec<(i32, i32)> {
    ev.iter().filter_map(|e| if let Event::AsteroidHit { x, y, .. } = e { Some((*x, *y)) } else { None }).collect()
}
const DOWN: (i32, i32) = (0, 1 << 23);

/// A boulder damages what it hits, by what health it has left.
#[test]
fn asteroids_damage_what_stands_in_their_way() {
    let mut d = yard(armed(st::protos()));
    let (p, hub) = platform(&mut d, HOME);
    let machine = put(&mut d, UP, "bench-mid", 5, -12, Dir::N);
    let bin = put(&mut d, UP, "bin", 10, -12, Dir::N);
    d.put(bin, role::MAIN, "ash", 50);
    d.run(1);
    quiet(&mut d);
    let full = d.world.health(machine).unwrap().1;
    for x in [6, 10, 0] {
        st::throw(&mut d.world, P, st::BOULDER, Pos::new(x * FX + 128, -20 * FX), DOWN);
    }
    d.run(300);
    let ev = quiet(&mut d);
    assert_eq!(hits(&ev).len(), 3, "one of them on bare deck");
    // Two points for each of its hundred: the bin had 100, the machine 200.
    assert!(d.world.entities().info(bin).is_none() && d.world.entities().info(machine).is_none());
    assert!(!ev.iter().any(|e| matches!(e, Event::GiveItems { .. })), "its contents are gone");
    assert!(ev.iter().any(|e| matches!(e, Event::EntityDestroyed { entity, .. } if *entity == bin)));
    assert_eq!((d.world.platform(P).unwrap().view.damage, full), (300, 200 * HP));
    // The hub, through a gap in the deck: hurt, then gone with its platform.
    for ((cx, cy), mut tiles) in deck(d.world.protos(), -20, -12, 20, 12).into_iter().filter(|t| t.0 .1 < 0) {
        for (i, t) in tiles.iter_mut().enumerate() {
            let x = cx * CHUNK + i as i32 % CHUNK;
            if (-2..2).contains(&x) && cy * CHUNK + (i as i32) / CHUNK < -2 {
                *t = TileId::NONE;
            }
        }
        d.act(ActionKind::SetTiles { surface: UP, cx, cy, tiles });
    }
    let spec = d.world.protos().combat.body_of[&d.world.protos().entity("zzy-helm").unwrap()];
    let whole = d.world.protos().combat.bodies[spec.idx()].health;
    assert_eq!(whole, 200 * HP);
    st::throw_hurt(&mut d.world, P, st::BOULDER, Pos::new(0, -20 * FX), DOWN, 30);
    d.run(300);
    assert_eq!(hits(&quiet(&mut d)).len(), 1);
    assert_eq!(d.world.health(hub), Some((140 * HP, whole)));
    st::throw(&mut d.world, P, st::BOULDER, Pos::new(0, -20 * FX), DOWN);
    d.run(300);
    assert!(d.world.entities().info(hub).is_none() && d.world.platform(p).is_none());
    d.run(300);
    quiet(&mut d);
}

/// Without any combat data nothing has health, and nothing is hurt.
#[test]
fn impacts_do_nothing_to_what_has_no_health() {
    let mut d = yard(st::protos());
    platform(&mut d, HOME);
    let bin = put(&mut d, UP, "bin", 5, -12, Dir::N);
    st::throw(&mut d.world, P, st::BOULDER, Pos::new(5 * FX + 128, -20 * FX), DOWN);
    d.run(300);
    assert_eq!(hits(&quiet(&mut d)).len(), 1);
    assert!(d.world.entities().info(bin).is_some());
}

/// A turret on a platform at rest shoots what comes into its range; what is left
/// are chunks for the collectors.
#[test]
fn turrets_shoot_asteroids() {
    let mut d = yard(armed(st::protos()));
    platform(&mut d, HOME);
    let gun = put(&mut d, UP, "zzz-popper", 0, -10, Dir::N);
    let bin = put(&mut d, UP, "bin", 5, -12, Dir::N);
    let net = put(&mut d, UP, "zzy-net", 8, -13, Dir::N);
    d.put(gun, role::AMMO, "zzz-pellets", 50);
    d.run(5);
    quiet(&mut d);
    // Nothing is near: the platform rests, turret and all.
    let ticks = |d: &Driver| d.world.stage_times().space_ticks;
    let before = ticks(&d);
    d.run(500);
    assert_eq!(ticks(&d), before);
    // One from far off, on its way to the bin. Until it is near all sleeps on.
    st::throw(&mut d.world, P, st::BOULDER, Pos::new(5 * FX + 128, -60 * FX), (0, 1 << 20));
    d.run(10);
    let before = ticks(&d);
    d.run(50);
    assert_eq!(ticks(&d), before);
    let gone = |d: &Driver| d.world.space().asteroids(P).all(|a| a.health == 0);
    let took = until(&mut d, 1500, "it is shot", gone);
    assert!(took > 100, "{took}");
    assert_eq!(d.world.space().asteroids(P).count(), 2, "two chunks of ore");
    until(&mut d, 5000, "the chunks are gone too", |d| d.world.space().asteroids(P).count() == 0);
    d.run(200);
    let ev = quiet(&mut d);
    assert_eq!(hits(&ev), [], "nothing got through");
    assert!(d.world.entities().info(bin).is_some());
    assert!(d.world.turret_view(gun).unwrap().target.is_none());
    let _ = net;
    // Seventeen shots of six points.
    let left = d.count(gun, role::AMMO, "zzz-pellets") * tc::MAGAZINE + d.world.turret_view(gun).unwrap().rounds;
    assert_eq!(500 - left, 17);
    let before = ticks(&d);
    d.run(500);
    assert_eq!(ticks(&d), before, "and all is quiet again");
    // Out of ammunition the next one gets through, and one that is hurt is
    // hurt in the field as well.
    d.take(gun, role::AMMO, 50);
    d.act(ActionKind::Mine { entity: gun });
    st::throw(&mut d.world, P, st::BOULDER, Pos::new(5 * FX + 128, -30 * FX), DOWN);
    d.run(300);
    assert_eq!(hits(&d.events()).len(), 1);
}

/// A platform with guns flies through boulders; without them it is hit.
#[test]
fn guns_keep_a_travelling_platform_whole() {
    let fly = |guns: bool| {
        let mut d = yard(armed(st::with_spawns(&[st::BOULDER], 4)));
        let (p, _) = platform(&mut d, HOME);
        let [a, _] = engines(&mut d, UP);
        fuel(&mut d, a, 2000);
        if guns {
            for k in 0..8 {
                let gun = put(&mut d, UP, "zzz-popper", -20 + k * 5, -12, Dir::N);
                d.put(gun, role::AMMO, "zzz-pellets", 100);
            }
        }
        d.act(ActionKind::SendPlatform { platform: p.0, to: MOOR });
        d.run(1);
        quiet(&mut d);
        let mut copy = Driver::resume(&d, World::load(&d.world.save()).unwrap());
        for _ in 0..30 {
            d.run(100);
            copy.run(100);
            assert_eq!(d.world.checksum(), copy.world.checksum());
            copy = copy.resume(World::load(&d.world.save()).unwrap());
        }
        (hits(&quiet(&mut d)).len(), d.world.platform(p).unwrap().view.trips)
    };
    let (bare, safe) = (fly(false), fly(true));
    assert!(bare.0 >= 10 && safe.0 * 5 <= bare.0, "{bare:?} {safe:?}");
}

// --- down to the ground ----------------------------------------------------------------------

#[test]
fn a_landing_pad_gets_what_it_asks_of_a_platform() {
    let mut d = yard(st::protos());
    let (_, hub) = platform(&mut d, HOME);
    let pad = put(&mut d, GROUND, "zzy-pad", 0, 0, Dir::N);
    // An arm out of the pad, one that cannot put anything in, and robots.
    put(&mut d, GROUND, "claw", 4, 0, Dir::W);
    let bin = put(&mut d, GROUND, "crate", 5, 0, Dir::N);
    let full = put(&mut d, GROUND, "bin", -2, 0, Dir::N);
    put(&mut d, GROUND, "claw", -1, 0, Dir::W);
    d.put(full, role::MAIN, "ash", 50);
    let nest = put(&mut d, GROUND, "zz-nest", 10, 0, Dir::N);
    d.put(nest, role::ROBOTS, "zz-porter", 10);
    let call = put(&mut d, GROUND, "zz-bin-call", 16, 0, Dir::N);
    let f = RequestFilter { item: item(&d, "ratchet"), quality: Q, min: 50, max: robots::NO_MAX };
    let section = RequestSection { active: true, multiplier: robots::TIMES_ONE, group: String::new(), filters: vec![f] };
    d.act(ActionKind::SetRequests { entity: call, sections: vec![section] });
    ask(&mut d, pad, &[("ratchet", 80, HOME)]);
    d.run(500);
    d.put(hub, role::MAIN, "ratchet", 400);
    d.run(3);
    assert_eq!((d.world.pods().count(), d.count(hub, role::MAIN, "ratchet")), (1, 320));
    until(&mut d, 8000, "robots and the arm have theirs", |d| {
        d.count(call, role::MAIN, "ratchet") >= 50 && d.count(bin, role::MAIN, "ratchet") == 200
    });
    until(&mut d, 3000, "the pad has what it asked for", |d| d.count(pad, role::MAIN, "ratchet") >= 80 && d.world.pods().count() == 0);
    assert_eq!(d.count(full, role::MAIN, "ash"), 50);
    // By hand to the pad, named or not; not at all once there is none.
    let ratchet = item(&d, "ratchet");
    let drop = |pad| ActionKind::DropCargo { hub, pad, item: ratchet, quality: Q, count: 5 };
    let before = d.count(hub, role::MAIN, "ratchet");
    quiet(&mut d);
    d.act(drop(pad));
    d.act(drop(EntityId::NONE));
    d.run(201);
    assert_eq!(d.count(hub, role::MAIN, "ratchet"), before - 10);
    let ev = quiet(&mut d);
    let landed = |ev: &[Event], at| ev.iter().filter(|e| matches!(e, Event::PodLanded { at: a, .. } if *a == at)).count();
    assert_eq!(landed(&ev, pad), 2, "{ev:?}");
    assert!(d.world.dock_view(hub).unwrap().pad);
    // The pad is taken away while one is on its way: what is in it comes back.
    d.act(drop(EntityId::NONE));
    d.run(50);
    assert_eq!((d.count(hub, role::MAIN, "ratchet"), d.world.pods().count()), (before - 15, 1));
    d.act(ActionKind::Mine { entity: pad });
    d.run(1);
    assert!(!d.world.dock_view(hub).unwrap().pad);
    d.run(200);
    assert_eq!((d.count(hub, role::MAIN, "ratchet"), d.world.pods().count()), (before - 10, 0), "nothing is lost with the pad");
    // And without one nothing leaves.
    assert_eq!(rejected(&mut d, drop(EntityId::NONE)), Some(Reject::NotThere as u8));
    d.run(201);
    assert_eq!((d.count(hub, role::MAIN, "ratchet"), d.world.pods().count()), (before - 10, 0), "without a pad nothing leaves");
}

// --- a platform's life -------------------------------------------------------------------------

/// A silo with all the parts it can use stops as a machine does that has no room
/// for its product, but there is no finished craft in it: it gives none away when
/// it goes on, and nobody gets ingredients back for one.
#[test]
fn a_silo_that_has_enough_parts_holds_no_craft() {
    for yields in [0, 2] {
        let mut d = yard(st::protos());
        let silo = put(&mut d, GROUND, "zzy-silo", 0, 0, Dir::N);
        for _ in 0..yields {
            d.put(silo, role::MODULES, "tuner-yield", 1);
        }
        d.put(silo, role::INPUT, "plate-blank", 40);
        d.run(1);
        let view = |d: &Driver| d.world.crafter_view(silo).unwrap();
        let parts = |d: &Driver| d.world.silo_view(silo).unwrap().parts;
        // Everything made became part of a rocket or lies ready, and everything
        // used went into a craft: bonus cycles use nothing.
        let books = |d: &Driver, rockets: u32| {
            let s = d.world.stats();
            let used = 40 - d.count(silo, role::INPUT, "plate-blank");
            assert_eq!(s.used(item(d, "plate-blank")), used as u64);
            assert_eq!(s.made(item(d, "zzy-stage")), view(d).cycles as u64);
            assert_eq!(view(d).cycles, parts(d) + rockets * st::PARTS);
            let running = (view(d).state == CrafterState::Crafting) as u32;
            assert!(yields > 0 || view(d).cycles == used - running);
        };
        until(&mut d, 2000, "enough parts", |d| {
            books(d, (d.world.silo_view(silo).unwrap().rocket != rocket::NONE) as u32);
            view(d).state == CrafterState::OutputFull
        });
        assert!(view(&d).draw > 1_000, "the tick in which the last craft ends is paid for");
        d.run(1);
        let full = view(&d);
        assert_eq!((full.state, full.progress, full.draw), (CrafterState::OutputFull, 0, 1_000), "idle, with nothing under way");
        assert!((st::PARTS..=st::PARTS + 1).contains(&parts(&d)));
        d.run(200);
        d.world.set_timing(false);
        d.run(300);
        assert_eq!((view(&d), d.world.stage_times().woken), (full, 0));

        // Arms and players may go on filling it; that starts nothing.
        d.take(silo, role::INPUT, 1);
        d.put(silo, role::INPUT, "plate-blank", 1);
        d.run(5);
        assert_eq!(view(&d), full);

        // The rocket leaves: the next is raised from the parts at hand, and the
        // machine starts from ingredients.
        d.put(silo, role::CARGO, "zzy-kit", 1);
        d.act(ActionKind::CreatePlatform { force: F, location: HOME, name: "raft".into() });
        d.run(1);
        d.act(ActionKind::LaunchRocket { silo, platform: 0 });
        for _ in 0..40 {
            d.run(1);
            books(&d, 2);
        }
        until(&mut d, 2000, "enough parts again", |d| view(d).state == CrafterState::OutputFull);
        books(&d, 2);
        let left = d.count(silo, role::INPUT, "plate-blank");
        quiet(&mut d);
        d.act(ActionKind::Mine { entity: silo });
        d.run(1);
        let plate = item(&d, "plate-blank");
        let back: u32 = d.events().iter().map(|e| match e {
            Event::GiveItems { stack, .. } if stack.item == plate => stack.count,
            _ => 0,
        }).sum();
        assert_eq!(back, left);
    }
}

#[test]
fn a_starter_pack_founds_a_platform() {
    let mut d = yard(st::protos());
    let silo = put(&mut d, GROUND, "zzy-silo", 0, 0, Dir::N);
    d.act(ActionKind::CreatePlatform { force: F, location: HOME, name: "raft".into() });
    d.put(silo, role::INPUT, "plate-blank", 10);
    d.run(1);
    let launch = ActionKind::LaunchRocket { silo, platform: 0 };
    assert_eq!(rejected(&mut d, launch.clone()), Some(Reject::NoRocket as u8));
    until(&mut d, 2000, "a rocket", |d| d.world.silo_view(silo).unwrap().rocket == rocket::READY);
    d.put(silo, role::CARGO, "ash", 20);
    d.run(1);
    assert_eq!(rejected(&mut d, launch.clone()), Some(Reject::NotSupported as u8), "no pack");
    d.take(silo, role::CARGO, 20);
    d.put(silo, role::CARGO, "zzy-kit", 1);
    d.act(launch);
    d.run(2);
    assert_eq!(state(&d, P), State::StarterOnWay);
    d.run(400);
    let i = d.world.platform(P).unwrap();
    assert_eq!((i.name, i.view.state, i.view.mass), ("raft", State::NoSchedule, 144 * 200 + 4000));
    assert_eq!((d.count(i.hub, role::MAIN, "ash"), d.count(i.hub, role::MAIN, "zzy-kit")), (10, 0));
    let hub = i.hub;
    assert!(quiet(&mut d).iter().any(|e| matches!(e, Event::EntityBuilt { surface: UP, .. })));
    // It is a platform like any other from here on.
    put(&mut d, UP, "bin", 5, 5, Dir::N);
    d.act(ActionKind::Mine { entity: hub });
    d.run(2);
    assert!(d.world.platform(P).is_none() && d.world.platform_on(UP).is_none());
    assert_eq!(rejected(&mut d, ActionKind::SetPlatformPaused { platform: 0, paused: true }), Some(Reject::NoSuchPlatform as u8));
}

#[test]
fn the_deck_decides_what_can_be_built() {
    let mut d = yard(st::protos());
    let (_, hub) = platform(&mut d, HOME);
    let protos = d.world.protos().clone();
    let mut try_at = |d: &mut Driver, s: SurfaceId, n: &str, x: i32, y: i32, dir: Dir| {
        let EntityInfo { pos, proto, surface, dir, quality, force } = info(&protos, s, n, x, y, dir);
        rejected(d, ActionKind::Build { surface, proto, pos, dir, quality, force })
    };
    let ground = Some(Reject::NoFoundation as u8);
    assert_eq!(try_at(&mut d, UP, "bin", 20, 0, Dir::N), ground);
    assert_eq!(try_at(&mut d, UP, "bench-mid", 18, 0, Dir::N), ground);
    assert_eq!(try_at(&mut d, UP, "bench-mid", 17, 0, Dir::N), None);
    // Open space behind a thruster, and before a collector, whichever way.
    assert_eq!(try_at(&mut d, UP, "zzy-burner", 0, 5, Dir::N), ground);
    assert_eq!(try_at(&mut d, UP, "zzy-burner", 0, 9, Dir::N), None);
    assert_eq!(try_at(&mut d, UP, "zzy-net", 0, -12, Dir::N), ground);
    assert_eq!(try_at(&mut d, UP, "zzy-net", 0, -13, Dir::N), None);
    assert_eq!(try_at(&mut d, UP, "zzy-net", 18, 4, Dir::E), None);
    assert_eq!(try_at(&mut d, UP, "zzy-net", -21, 4, Dir::W), None);
    // One hub each; rockets, pads and platforms keep to their own places.
    assert_eq!(try_at(&mut d, UP, "zzy-helm", 5, 0, Dir::N), Some(Reject::Blocked as u8));
    assert_eq!(try_at(&mut d, UP, "zzy-silo", 5, 0, Dir::N), Some(Reject::NotSupported as u8));
    for n in ["zzy-burner", "zzy-net", "zzy-helm"] {
        assert_eq!(try_at(&mut d, GROUND, n, 50, 50, Dir::N), ground);
    }
    // No ground is taken from under anything; elsewhere it is, with its weight.
    let mass = |d: &Driver| d.world.platform(P).unwrap().view.mass;
    assert_eq!(mass(&d), 40 * 24 * 200 + 4000);
    let gone = |cx, cy| ActionKind::SetTiles { surface: UP, cx, cy, tiles: vec![TileId::NONE; 1024] };
    assert_eq!(rejected(&mut d, gone(0, 0)), Some(Reject::Blocked as u8));
    let far = deck(&protos, 64, 0, 74, 10).remove(0);
    d.act(ActionKind::SetTiles { surface: UP, cx: far.0 .0, cy: far.0 .1, tiles: far.1 });
    d.run(1);
    assert_eq!((mass(&d), d.world.space().has_tile(P, 70, 5)), (40 * 24 * 200 + 4000 + 20_000, true));
    assert_eq!(rejected(&mut d, gone(2, 0)), None);
    assert_eq!((mass(&d), d.world.space().has_tile(P, 70, 5)), (40 * 24 * 200 + 4000, false));
    assert!(d.world.entities().info(hub).is_some());
}

#[test]
fn bays_make_room_and_lose_nothing() {
    let mut d = yard(st::protos());
    let (_, hub) = platform(&mut d, HOME);
    let slots = |d: &Driver, e| d.world.slots(e, role::MAIN).unwrap().len();
    // The second only touches the first, the third touches a corner.
    let b1 = put(&mut d, UP, "zzy-bay", 2, 0, Dir::N);
    let b2 = put(&mut d, UP, "zzy-bay-open", 4, 0, Dir::N);
    put(&mut d, UP, "zzy-bay", 2, 2, Dir::N);
    let corner = put(&mut d, UP, "zzy-bay", -4, -4, Dir::N);
    assert_eq!(slots(&d, hub), 25);
    put(&mut d, UP, "claw", 6, 0, Dir::W);
    let bin = put(&mut d, UP, "crate", 7, 0, Dir::N);
    for _ in 0..2 {
        d.put(hub, role::MAIN, "ratchet", 25 * 50);
    }
    until(&mut d, 9000, "the arm takes through the bay", |d| d.count(bin, role::MAIN, "ratchet") == 200);
    d.put(hub, role::MAIN, "ratchet", 1250);
    d.run(1);
    assert_eq!(d.count(hub, role::MAIN, "ratchet"), 1250);
    d.events();
    // Without the first the others hang loose.
    d.act(ActionKind::Mine { entity: b1 });
    d.run(1);
    let back: u32 = d.events().iter().map(|e| match e { Event::GiveItems { stack, .. } if stack.item == item(&d, "ratchet") => stack.count, _ => 0 }).sum();
    assert_eq!((slots(&d, hub), d.count(hub, role::MAIN, "ratchet"), back), (10, 500, 750));
    assert!(d.world.slots(b2, role::MAIN).is_none() && d.world.entities().info(corner).is_some());
    // Cargo beyond the room waits, counts, and goes in when it can.
    let (from, to) = (PodEnd::Ground { location: HOME, pos: Pos::new(0, 0) }, PodEnd::Entity(hub));
    let cargo = vec![d.stack("ratchet", 30), d.stack("ash", 7)];
    tp_sim::space_testing::fly(&mut d.world, &PodSetup { from, to, cargo, left: 5 });
    d.run(6);
    let v = d.world.dock_view(hub).unwrap();
    assert_eq!((v.waiting, v.platform, v.location), (&[(key(&d, "ratchet"), 30), (key(&d, "ash"), 7)][..], P, HOME));
    assert_eq!(d.world.space().hub_stock(P, key(&d, "ratchet")), 530);
    d.take(hub, role::MAIN, 100);
    d.run(2);
    assert!(d.world.dock_view(hub).unwrap().waiting.is_empty());
    assert_eq!(["ratchet", "ash"].map(|n| d.count(hub, role::MAIN, n)), [430, 7]);
}

#[test]
fn collectors_need_power_room_and_a_reason() {
    let mut d = yard(st::with_spawns(&[st::ORE_CLOD, st::ICE_CLOD], 60));
    let (_, _) = platform(&mut d, HOME);
    let a = put(&mut d, UP, "zzy-net", 0, -13, Dir::N);
    let b = put(&mut d, UP, "zzy-net", 5, -13, Dir::N);
    d.act(ActionKind::SetCollector { entity: b, chunks: vec![AsteroidChunkId(0)] });
    let held = |d: &Driver, e| ["zzy-clod-ore", "zzy-clod-ice"].map(|n| d.count(e, role::MAIN, n));
    until(&mut d, 60_000, "both are full", |d| [a, b].iter().all(|&e| held(d, e).iter().sum::<u32>() == 6));
    assert_eq!(held(&d, b), [0, 6]);
    let v = d.world.collector_view(a).unwrap();
    assert_eq!((v.arms, v.arms_out, v.centre), (1, 0, Pos::new(FX + 128, -12 * FX + 128 - 4 * FX)));
    // No power, no chunks.
    let plates: Vec<EntityId> = d.world.entities().iter().filter(|e| e.1.surface == UP && e.1.proto == d.world.protos().entity("sunplate").unwrap()).map(|e| e.0).collect();
    plates.iter().for_each(|&e| d.act(ActionKind::Mine { entity: e }));
    [a, b].iter().for_each(|&e| d.take(e, role::MAIN, 1));
    d.run(3000);
    assert_eq!([a, b].map(|e| held(&d, e).iter().sum::<u32>()), [5; 2]);
    assert_eq!(d.world.collector_view(a).unwrap().arms_out, 0);
    put(&mut d, UP, "sunplate", -20, 9, Dir::N);
    until(&mut d, 20_000, "they go on", |d| held(d, a).iter().sum::<u32>() == 6);
    quiet(&mut d);
    // Asteroids can be seen from outside.
    let mut n = 0;
    d.world.visit_asteroids(UP, TileRect { x0: -200, y0: -200, w: 400, h: 400 }, |_| n += 1);
    assert_eq!(n, d.world.space().asteroids(P).count());
    d.act(ActionKind::Mine { entity: a });
    d.run(300);
    quiet(&mut d);
}

/// A condition on the wires of the hub, and the hub's contents as signals.
#[test]
fn a_hub_reads_and_answers_wires() {
    use tp_sim::control::{read, Control};
    use tp_circuit::{Condition, Operand, Sel};
    let mut d = yard(st::protos());
    let (p, hub) = platform(&mut d, HOME);
    let [a, _] = engines(&mut d, UP);
    fuel(&mut d, a, 1500);
    let bin = put(&mut d, UP, "bin", 5, 0, Dir::N);
    d.act(ActionKind::SetControl { entity: bin, control: Control { reads: read::CONTENTS, input: Sel::BOTH, output: Sel::BOTH, ..Default::default() } });
    let ash = d.world.protos().signals.item(item(&d, "ash"), Q);
    let when = Condition { first: Operand::signal(ash), cmp: tp_circuit::Cmp::Ge, second: Operand::constant(20) };
    let records = vec![Record::new(HOME, &[Wait::and(Cond::Circuit(0))]), Record::new(MOOR, &[])];
    let schedule = PlatformSchedule { schedule: Schedule { records, interrupts: vec![] }, names: vec![], conditions: vec![when] };
    d.act(ActionKind::SetPlatformSchedule { platform: p.0, schedule: schedule.clone(), current: 0 });
    d.put(bin, role::MAIN, "ash", 30);
    d.run(50);
    assert_eq!(state(&d, p), State::Waiting, "not wired yet");
    d.act(ActionKind::WireSignal { a: (hub, 0), b: (bin, 0), green: true, on: true });
    d.run(5);
    assert_eq!(state(&d, p), State::OnPath);
    assert_eq!(d.world.platform_schedule(p), Some(schedule));
    quiet(&mut d);
}

// --- cost, replay, snapshots ------------------------------------------------------------------

/// Sound out a layout with a builder. Ids follow the order of `put`.
struct Site {
    b: WorldBuilder,
    p: Arc<Prototypes>,
}
impl Site {
    fn new(p: Prototypes) -> Site {
        let p = Arc::new(p);
        let mut b = tp_sim::testing::builder(p.clone(), 77);
        b.surface("", Pos::new(0, 0), Day::default());
        b.auto_wires(true);
        assert!(b.planet(GROUND, HOME));
        Site { b, p }
    }
    fn put(&mut self, s: SurfaceId, n: &str, x: i32, y: i32, dir: Dir) -> EntityId {
        self.b.entity(info(&self.p, s, n, x, y, dir)).unwrap_or_else(|e| panic!("{n} at {x},{y}: {e:?}"))
    }
    fn stack(&self, n: &str, count: u32) -> ItemStack {
        ItemStack { item: self.p.item(n).unwrap(), quality: Q, count }
    }
    fn platform(&mut self, name: &str, records: Vec<Record>, history: History) -> (PlatformId, SurfaceId) {
        let surface = self.b.surface(name, Pos::new(0, 0), Day::default());
        for ((cx, cy), tiles) in deck(&self.p, -20, -12, 20, 12) {
            self.b.tiles(surface, cx, cy, &tiles);
        }
        let schedule = PlatformSchedule { schedule: Schedule { records, interrupts: vec![] }, ..Default::default() };
        let place = Place::At(HOME);
        let setup = PlatformSetup { surface, force: F, name: name.into(), stage: Stage::Built, place, paused: false, schedule, current: 0, history };
        (self.b.platform(&setup).unwrap(), surface)
    }
}

#[test]
fn parked_platforms_and_idle_silos_cost_nothing() {
    let mut s = Site::new(st::protos());
    s.b.free_power(GROUND);
    let ratchet = Key::new(s.p.item("ratchet").unwrap(), Q);
    for i in 0..1000 {
        let e = s.put(GROUND, "zzy-silo", i % 40 * 6, i / 40 * 6, Dir::N);
        assert!(s.b.silo(e, SiloSetup { parts: st::PARTS, rocket: true, automatic: i % 2 == 0 }));
    }
    for k in 0..7 {
        let waits = [Wait::and(Cond::AllRequests), Wait::and(Cond::Items { key: ratchet, cmp: tp_space::Cmp::Eq, count: 0 })];
        let (_, up) = s.platform(&format!("barge {k}"), vec![Record::new(HOME, &waits), Record::new(MOOR, &[])], History { waited: 5000, ..Default::default() });
        let hub = s.put(up, "zzy-helm", -2, -2, Dir::N);
        let requests = vec![Request::from_planet(ratchet, 10, HOME)];
        assert!(s.b.space_requests(hub, vec![SpaceSection { active: true, multiplier: TIMES_ONE, group: "stock".into(), requests }]));
        for i in 0..8 {
            s.put(up, "zzy-net", -20 + i * 3, -13, Dir::N);
        }
        s.put(up, "zzy-burner", 0, 9, Dir::N);
        s.put(up, "sunplate", -20, 5, Dir::N);
        s.put(up, "sunplate", -17, 5, Dir::N);
    }
    assert_eq!(s.b.ignored, 0);
    let mut w = s.b.finish();
    (0..300).for_each(|_| w.tick());
    let views: Vec<_> = w.platforms().map(|p| (p.view.state, p.name.to_string())).collect();
    assert_eq!(views[6], (State::Waiting, "barge 6".to_string()));
    assert_eq!(w.space().demands().map(|d| d.3).sum::<u32>(), 70);
    w.set_timing(false);
    let (before, sum) = (w.space().work(), w.space().platforms().map(|p| p.since).sum::<u64>());
    (0..5000).for_each(|_| w.tick());
    let t = w.stage_times();
    assert_eq!((t.space_ticks, t.events_fired, t.woken, w.space().work()), (0, 0, 0, before));
    assert_eq!(w.space().platforms().map(|p| p.since).sum::<u64>(), sum);
}

/// All of it at once: rockets up, pods down, a platform under way in a storm.
fn busy() -> Driver {
    let mut d = yard(st::with_spawns(&[st::ORE_CLOD, st::ICE_CLOD, st::BOULDER], 40));
    let silo = put(&mut d, GROUND, "zzy-silo", 0, 0, Dir::N);
    for (x, what) in [(1, "plate-blank"), (3, "ratchet")] {
        let bin = put(&mut d, GROUND, "bin", x, -2, Dir::N);
        put(&mut d, GROUND, "claw-bulk", x, -1, Dir::N);
        d.put(bin, role::MAIN, what, 2000);
    }
    d.put(silo, role::INPUT, "plate-blank", 20);
    let pad = put(&mut d, GROUND, "zzy-pad", 0, 10, Dir::N);
    let (p, hub) = platform(&mut d, HOME);
    engines(&mut d, UP);
    let bins = brewery(&mut d, UP);
    bins.iter().for_each(|&b| d.put(b, role::MAIN, "ash", 500));
    let net = put(&mut d, UP, "zzy-net", -6, -13, Dir::N);
    put(&mut d, UP, "claw", -5, -10, Dir::N);
    put(&mut d, UP, "bin", -5, -9, Dir::N);
    let _ = net;
    ask(&mut d, hub, &[("ratchet", 100, HOME)]);
    ask(&mut d, pad, &[("ash", 60, HOME)]);
    d.put(hub, role::MAIN, "ash", 300);
    plan(&mut d, p, &[(HOME, &[Cond::AllRequests, Cond::Inactivity(50)]), (REEF, &[Cond::Time(200)])]);
    d.run(1);
    quiet(&mut d);
    d
}

#[test]
fn replays_and_snapshots_agree() {
    let (mut a, mut b) = (busy(), busy());
    let (mut flew, mut pods, mut hits) = (false, false, false);
    for i in 0..120 {
        a.run(100);
        b.run(100);
        assert_eq!(a.world.checksum(), b.world.checksum(), "after {i}");
        flew |= state(&a, P) == State::OnPath;
        pods |= a.world.pods().count() > 0;
        hits |= a.events().iter().any(|e| matches!(e, Event::AsteroidHit { .. }));
        b.events();
        if i % 7 == 3 {
            // From here on `b` is what was saved.
            let saved = a.world.save();
            b = b.resume(World::load(&saved).unwrap());
            assert_eq!(b.world.checksum(), a.world.checksum());
            assert_eq!(b.world.save(), saved);
        }
    }
    assert!(flew && pods && hits, "{flew} {pods} {hits}");
}

#[test]
fn built_worlds_equal_those_made_by_actions() {
    let protos = st::with_spawns(&[st::ORE_CLOD], 30);
    let records = || vec![Record::new(HOME, &[Wait::and(Cond::AllRequests)]), Record::new(MOOR, &[Wait::and(Cond::Time(50))])];
    // Surface, name, place; what is in it; and what has to be said of it.
    let parts: Vec<(SurfaceId, &str, i32, i32, Dir)> = vec![
        (GROUND, "dynamo", -8, 0, Dir::N),
        (GROUND, "mast", -5, 1, Dir::N),
        (GROUND, "mast", -2, 1, Dir::N),
        (GROUND, "zzy-silo", 0, 0, Dir::N),
        (GROUND, "zzy-pad", 0, 10, Dir::N),
        (UP, "zzy-helm", -2, -2, Dir::N),
        (UP, "sunplate", -20, 5, Dir::N),
        (UP, "sunplate", -17, 5, Dir::N),
        (UP, "sunplate", -14, 5, Dir::N),
        (UP, "zzy-net", -6, -13, Dir::N),
        (UP, "zzy-bay", 2, 0, Dir::N),
        (UP, "zzy-burner", 0, 9, Dir::N),
        (UP, "bench-wet", -6, 6, Dir::N),
        (UP, "bench-wet", 9, 7, Dir::N),
        (UP, "claw", 3, 2, Dir::W),
    ];
    let mut all = parts.clone();
    (-6..0).for_each(|x| all.push((UP, "duct", x, 9, Dir::N)));
    (3..10).for_each(|x| all.push((UP, "duct", x, 10, Dir::N)));
    let id = |n: &str, nth: usize| EntityId(all.iter().enumerate().filter(|p| p.1 .1 == n).nth(nth).unwrap().0 as u32);
    let (silo, pad, hub, net) = (id("zzy-silo", 0), id("zzy-pad", 0), id("zzy-helm", 0), id("zzy-net", 0));
    let brewers = [(id("bench-wet", 0), "zz-brew-fuel"), (id("bench-wet", 1), "zz-brew-oxide")];
    let cargo = [(silo, role::CARGO, 0, "ratchet", 50), (silo, role::CARGO, 1, "ratchet", 50), (hub, role::MAIN, 0, "murk-lump", 40), (pad, role::MAIN, 0, "ash", 9)];
    let feed: Vec<_> = brewers.iter().map(|b| (b.0, role::INPUT, 0, "ash", 40)).chain([(silo, role::INPUT, 0, "plate-blank", 40)]).collect();
    let section = |p: &Prototypes, n: &str, count| {
        let requests = vec![Request::from_planet(Key::new(p.item(n).unwrap(), Q), count, HOME)];
        vec![SpaceSection { active: true, multiplier: TIMES_ONE, group: String::new(), requests }]
    };

    let mut d = Driver::powered(protos.clone());
    let p = d.world.protos().clone();
    d.act(ActionKind::SetPlanet { surface: GROUND, location: HOME });
    d.act(ActionKind::CreatePlatform { force: F, location: HOME, name: "scow".into() });
    for ((cx, cy), tiles) in deck(&p, -20, -12, 20, 12) {
        d.act(ActionKind::SetTiles { surface: UP, cx, cy, tiles });
    }
    let schedule = PlatformSchedule { schedule: Schedule { records: records(), interrupts: vec![] }, ..Default::default() };
    d.act(ActionKind::SetPlatformSchedule { platform: 0, schedule, current: 0 });
    for &(s, n, x, y, dir) in &all {
        let EntityInfo { pos, proto, surface, dir, quality, force } = info(&p, s, n, x, y, dir);
        d.act(ActionKind::Build { surface, proto, pos, dir, quality, force });
    }
    brewers.iter().for_each(|b| d.recipe(b.0, b.1));
    d.act(ActionKind::SetSilo { entity: silo, automatic: true });
    d.act(ActionKind::SetSpaceRequests { entity: hub, sections: section(&p, "ratchet", 90) });
    d.act(ActionKind::SetSpaceRequests { entity: pad, sections: section(&p, "murk-lump", 25) });
    d.act(ActionKind::SetCollector { entity: net, chunks: vec![AsteroidChunkId(1)] });
    for &(e, role, slot, n, count) in cargo.iter().chain(&feed) {
        let stack = d.stack(n, count);
        d.act(ActionKind::PutStack { entity: e, role, slot, stack });
    }

    let mut s = Site::new(protos);
    s.platform("scow", records(), History::default());
    for (i, &(on, n, x, y, dir)) in all.iter().enumerate() {
        assert_eq!(s.put(on, n, x, y, dir), EntityId(i as u32), "{n}");
    }
    brewers.iter().for_each(|b| assert!(s.b.recipe(b.0, p.recipe(b.1).unwrap(), Q)));
    assert!(s.b.silo(silo, SiloSetup { automatic: true, ..Default::default() }));
    assert!(s.b.space_requests(hub, section(&p, "ratchet", 90)));
    assert!(s.b.space_requests(pad, section(&p, "murk-lump", 25)));
    assert!(s.b.collector_filter(net, &[AsteroidChunkId(1)]));
    for &(e, role, slot, n, count) in cargo.iter().chain(&feed) {
        let stack = s.stack(n, count);
        assert!(s.b.slot(e, role, slot, stack), "{n}");
    }
    assert_eq!(s.b.ignored, 0);
    let mut w = s.b.finish();
    let mut trips = 0;
    for t in 0..12_000 {
        d.run(1);
        w.tick();
        if t == 0 {
            // Players' building is counted, an import is not.
            tp_sim::testing::forget_stats(&mut d.world);
            tp_sim::testing::forget_stats(&mut w);
        }
        if t < 50 || t % 20 == 0 {
            assert_eq!(d.world.checksum(), w.checksum(), "tick {t}");
        }
        trips = w.platform(P).unwrap().view.trips;
    }
    quiet(&mut d);
    assert!(trips > 0 && w.stats().made(p.item("zzy-stage").unwrap()) >= 10, "{trips}");
    assert_eq!(d.count(pad, role::MAIN, "murk-lump"), 25);
}

/// A platform in mid-flight, pods and asteroids go on where an export left them.
#[test]
fn what_is_under_way_can_be_restored() {
    let mut s = Site::new(st::protos());
    let up = s.b.surface("dinghy", Pos::new(0, 0), Day::default());
    for ((cx, cy), tiles) in deck(&s.p, -20, -12, 20, 12) {
        s.b.tiles(up, cx, cy, &tiles);
    }
    let place = Place::On { route: tp_space::RouteId(0), pos: 700 << 32, speed: 1 << 31, forward: false };
    let schedule = PlatformSchedule { schedule: Schedule { records: vec![Record::new(HOME, &[])], interrupts: vec![] }, ..Default::default() };
    let setup = PlatformSetup { surface: up, force: F, name: "dinghy".into(), stage: Stage::Built, place, paused: false, schedule, current: 0, history: History { trips: 9, ..Default::default() } };
    let p = s.b.platform(&setup).unwrap();
    s.put(up, "zzy-helm", -2, -2, Dir::N);
    let e = s.put(up, "zzy-burner", 0, 9, Dir::N);
    s.b.segment(e, 0, FUEL, 900 * UNIT, 1500);
    s.b.segment(e, 1, OXIDE, 900 * UNIT, 1500);
    let pad = s.put(GROUND, "zzy-pad", 0, 0, Dir::N);
    let silo = s.put(GROUND, "zzy-silo", 10, 0, Dir::N);
    let cargo = vec![s.stack("ratchet", 33)];
    assert!(s.b.pod(&PodSetup { from: PodEnd::Platform(p), to: PodEnd::Entity(pad), cargo: cargo.clone(), left: 40 }).is_some());
    assert!(s.b.asteroid(p, st::BOULDER, Pos::new(3000, -9000), (0, 1000), Some(40)).is_some());
    assert_eq!(s.b.ignored, 0);
    assert!(s.b.pod(&PodSetup { from: PodEnd::Entity(pad), to: PodEnd::Entity(silo), cargo, left: 40 }).is_none(), "nothing lands in a silo");
    let mut w = s.b.finish();
    let i = w.platform(p).unwrap();
    assert_eq!((i.progress, i.ahead, i.view.trips), ((1u64 << 32) - 700 * (1 << 32) / 2000, HOME, 9));
    let mut seen = vec![];
    w.visit_asteroids(up, TileRect { x0: -100, y0: -100, w: 200, h: 200 }, |a| seen.push((a.kind, a.pos, a.health)));
    assert_eq!(seen, [(st::BOULDER, Pos::new(3000, -9000), 40)]);
    (0..41).for_each(|_| w.tick());
    let ratchet = w.protos().item("ratchet").unwrap();
    assert_eq!(w.slots(pad, role::MAIN).unwrap()[0].stack(), ItemStack { item: ratchet, quality: Q, count: 33 });
    (0..3000).for_each(|_| w.tick());
    assert_eq!(w.platform(p).unwrap().view.place, Place::At(HOME));
}

/// What the crate asks for at a tick happens in that tick of the world, from the
/// first one on and far beyond the reach of the timing wheel's near slots.
#[test]
fn timers_fire_in_the_tick_they_name() {
    // The tick, by the world's count, that runs when the pod lands.
    let lands = |w: &mut World| {
        let due = w.pods().next().unwrap().0.arrive;
        while w.pods().count() > 0 {
            w.tick();
        }
        assert_eq!(w.now() - 1, due);
        due
    };
    for (left, first) in [(1, 0), (2, 1), (4096, 4095), (4097, 4096), (9000, 8999)] {
        let mut s = Site::new(st::protos());
        let pad = s.put(GROUND, "zzy-pad", 0, 0, Dir::N);
        let nowhere = PodEnd::Ground { location: HOME, pos: Pos::new(0, 0) };
        let cargo = vec![s.stack("ash", 1)];
        assert!(s.b.pod(&PodSetup { from: nowhere, to: PodEnd::Entity(pad), cargo: cargo.clone(), left }).is_some());
        // One that has waited 1000 ticks of the 1500 it has to, though the world
        // is new.
        let (p, _) = s.platform("late", vec![Record::new(HOME, &[Wait::and(Cond::Time(1500))]), Record::new(MOOR, &[])], History { waited: 1000, ..Default::default() });
        let mut w = s.b.finish();
        assert_eq!(lands(&mut w), first);
        if left == 1 {
            // It counts ticks since the last one before the world.
            let left = |w: &World| w.platform(p).unwrap().view.state != State::Waiting;
            while !left(&w) {
                w.tick();
            }
            assert_eq!(w.now() - 1, 499);
        }
        if left == 9000 {
            // Late in a world's life, and after loading it there.
            (0..1_000_000).for_each(|_| w.tick());
            let mut w = World::load(&w.save()).unwrap();
            tp_sim::space_testing::fly(&mut w, &PodSetup { from: nowhere, to: PodEnd::Entity(pad), cargo, left: 5000 });
            let now = w.now();
            assert_eq!(lands(&mut w), now + 4999);
        }
    }
}

/// The capacity a signal shows is what a rocket takes.
#[test]
fn one_number_says_what_a_rocket_carries() {
    let p = st::protos();
    let load = |n: &str| p.rocket_load(p.item(n).unwrap());
    // By weight, by slots, and just one.
    assert_eq!(["ratchet", "zzy-clod-ore", "zzy-stage", "zzy-kit"].map(load), [100, 4, 40, 1]);
}

/// A platform is one grid from the start; asking for one changes nothing.
#[test]
fn a_platform_has_one_grid() {
    let make = |ask: bool| {
        let mut s = Site::new(st::protos());
        let (_, up) = s.platform("scow", vec![], History::default());
        let e = s.put(up, "zzy-net", 0, -13, Dir::N);
        s.put(up, "sunplate", -20, 5, Dir::N);
        if ask {
            s.b.shared_grid(up);
        }
        let mut w = s.b.finish();
        (0..10).for_each(|_| w.tick());
        assert_eq!(w.networks_of(e).len(), 1);
        assert_eq!(w.clock_step(w.clock_of(e).unwrap()), CLOCK_ONE);
        w.checksum()
    };
    assert_eq!(make(true), make(false));
}

#[test]
fn a_platform_grows_at_its_edge_and_shrinks_again() {
    use tp_sim::floors::{Floor, Lays};
    let mut p = st::protos();
    let (deck, item) = (p.tile("zz-deck").unwrap(), p.item("ratchet").unwrap());
    p.extra.floors.lays.insert(item, Lays { tile: deck, on: vec![deck], space: true });
    p.extra.floors.made.insert(deck, Floor { item, count: 1, ground: true, next: deck });
    let mut d = yard(p);
    let (p, _) = platform(&mut d, HOME);
    let s = d.world.platform(p).unwrap().view.surface;
    let mass = d.world.platform(p).unwrap().view.mass;
    d.events();
    let out: Vec<Pos> = (0..12).map(|i| Pos::new(20 + i % 4, i / 4)).collect();
    d.act(ActionKind::LayFloor { surface: s, item, quality: Q, turns: 0, tiles: out.clone() });
    d.run(1);
    let back = |d: &mut Driver| d.events().iter().filter_map(|e| if let Event::GiveItems { stack, .. } = e { Some(stack.count) } else { None }).sum::<u32>();
    let tiles = |d: &Driver| (0..12).map(|i| d.world.surface(s).unwrap().tile(20 + i % 4, i / 4)).collect::<Vec<_>>();
    assert_eq!((tiles(&d), back(&mut d)), (vec![deck; 12], 0));
    assert!(d.world.platform(p).unwrap().view.mass > mass, "it weighs more");
    put(&mut d, s, "sunplate", 20, 0, Dir::N);
    d.act(ActionKind::TakeFloor { surface: s, tiles: vec![out[3]] });
    d.run(1);
    assert_eq!((tiles(&d)[3], back(&mut d)), (TileId::NONE, 1));
    // Not from under what stands on it.
    d.act(ActionKind::TakeFloor { surface: s, tiles: vec![out[0]] });
    d.run(1);
    assert_eq!((tiles(&d)[0], back(&mut d)), (deck, 0));
}
