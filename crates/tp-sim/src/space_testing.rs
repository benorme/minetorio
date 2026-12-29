//! Invented places, asteroids and machines for space travel, on top of the
//! robots and fluids of the other test sets. For tests and benchmarks only.

use crate::proto::*;
use crate::space_proto::*;
use crate::testing_fluids::{GRUEL, ICHOR};
use crate::{robot_testing, testing_fluids};
use tp_base::*;
use tp_space::{Kind, KindId as AsteroidKind, LocationId, LocationSpec, Piece, RouteSpec, Spawn, SpawnPoint, Tuning};

/// Two places on the ground and one that is only passed.
pub const HOME: LocationId = LocationId(0);
pub const MOOR: LocationId = LocationId(1);
pub const REEF: LocationId = LocationId(2);
/// Fluids thrusters burn.
pub const FUEL: FluidId = GRUEL;
pub const OXIDE: FluidId = ICHOR;
pub const ORE_CLOD: AsteroidKind = AsteroidKind(0);
pub const ICE_CLOD: AsteroidKind = AsteroidKind(1);
/// Not a chunk. Breaks into two of ore.
pub const BOULDER: AsteroidKind = AsteroidKind(2);
/// Parts of a rocket, and ticks to raise it.
pub const PARTS: u32 = 5;
pub const RAISE: u32 = 120;
/// Ratchets, plates and the like in one rocket.
pub const LOAD: u32 = 100;
/// Tiles of the starter pack: `-START..START` both ways.
pub const START: i32 = 6;

fn rows<T: Clone>(t: &Table<T>) -> Vec<(String, T)> {
    t.iter().map(|(n, r)| (n.to_string(), r.clone())).collect()
}

/// Without asteroids; see [`with_spawns`].
pub fn protos() -> Prototypes {
    let mut p = testing_fluids::protos();
    let robots = robot_testing::protos();
    // Everything new sorts after what is there, whose ids thus stay.
    let mut items = rows(&p.items);
    items.extend(rows(&robots.items).into_iter().filter(|i| i.0.starts_with("zz-")));
    for i in &mut items {
        i.1.weight = 10.0;
    }
    let item = |stack_size, weight| ItemProto { stack_size, weight, ..Default::default() };
    items.push(("zzy-clod-ice".into(), item(1, 100.0)));
    items.push(("zzy-clod-ore".into(), item(1, 100.0)));
    items.push(("zzy-kit".into(), item(1, 1000.0)));
    items.push(("zzy-stage".into(), item(10, 20.0)));
    p.items = Table::new(items).expect("unique names");
    let id = |n: &str| ItemId(p.items.find(n).expect("just added") as u16);

    let base = RecipeProto { categories: 1, energy: 1.0, allowed: allow::ALL, max_productivity: 30_000, enabled: true, ..Default::default() };
    let takes = |n: &str, count| vec![Ingredient { item: id(n), count, no_stats: 0 }];
    let fluid = |fluid, n: u64| vec![FluidOut { fluid, amount: n * FLUID_ONE, temp: f64::MIN, no_bonus: 0, no_stats: 0 }];
    let mut recipes = rows(&p.recipes);
    recipes.push(("zz-crush".into(), RecipeProto { ingredients: takes("zzy-clod-ore", 1), products: vec![Product::plain(id("ash"), 4)], ..base.clone() }));
    recipes.push(("zz-brew-fuel".into(), RecipeProto { ingredients: takes("ash", 1), fluids_out: fluid(FUEL, 50), ..base.clone() }));
    recipes.push(("zz-brew-oxide".into(), RecipeProto { ingredients: takes("ash", 1), fluids_out: fluid(OXIDE, 50), ..base.clone() }));
    let stage = RecipeProto { categories: 8, energy: 0.5, ingredients: takes("plate-blank", 1), products: vec![Product::plain(id("zzy-stage"), 1)], ..base };
    recipes.push(("zz-stage".into(), stage));
    p.recipes = Table::new(recipes).expect("unique names");

    let mut tiles = rows(&p.tiles);
    tiles.push(("zz-deck".into(), TileProto { mask: 0, ground: 7, swallows: false, holds: true }));
    p.tiles = Table::new(tiles).expect("unique names");
    let deck = p.tile("zz-deck").expect("just added");

    let electric = EnergySource { kind: source::ELECTRIC, drain: 1_000, effectivity: BP as u32, ..Default::default() };
    let silo = CrafterProto {
        categories: 8,
        speed: 1.0,
        usage: 1_000_000,
        source: electric,
        module_slots: 2,
        allowed: allow::ALL,
        fixed_recipe: p.recipe("zz-stage").expect("just added"),
        ..Default::default()
    };
    let point = |level: u32, tenths: u64, effectivity: u32| ThrustPoint { level: 65536 / 100 * level, usage: FLUID_ONE * tenths / 10, effectivity };
    let net = CollectorProto {
        centre: Pos::new(0, -4 * FX),
        reach: 6 * FX as u32,
        arms: 1,
        arm_speed: 4 << 20,
        slots: 6,
        arms_per_level: 1,
        arm_speed_per_level: 1 << 18,
        slots_per_level: 2,
        usage: 1_000,
        arm_usage: 5_000,
        source: electric,
    };
    let across = |y: i32| [(-1, Dir::W), (1, Dir::E)].map(|(x, dir)| PipePort { pos: Pos::new(x * FX, y * FX), dir, underground: 0 }).to_vec();
    let tank = |filter, y| FluidBox { volume: 1000 * FLUID_ONE, role: 1, filter, through: false, ports: across(y) };
    let new: Vec<(&str, u8, Vec<FluidBox>, EntityData)> = vec![
        ("zzy-helm", 4, vec![], EntityData::Chest { slots: 10, logistic: 0 }),
        ("zzy-pad", 4, vec![], EntityData::Chest { slots: 10, logistic: 1 }),
        ("zzy-bay", 2, vec![], EntityData::CargoBay { slots: 5, unloads: false }),
        ("zzy-bay-open", 2, vec![], EntityData::CargoBay { slots: 5, unloads: true }),
        ("zzy-silo", 5, vec![], EntityData::Crafter { c: silo }),
        ("zzy-net", 3, vec![], EntityData::Collector { c: net }),
        ("zzy-burner", 3, vec![tank(FUEL, -1), tank(OXIDE, 0)], EntityData::Thruster { low: point(10, 1, 10_000), high: point(80, 10, 5_000) }),
    ];
    let mut entities = rows(&p.entities);
    entities.extend(rows(&robots.entities).into_iter().filter(|e| e.0.starts_with("zz-")));
    for (name, w, fluid_boxes, data) in new {
        entities.push((name.into(), EntityProto { w, h: w, kind: KindId::NONE, turns: true, solid: true, mask: 1, mined: vec![Product::plain(id("ash"), 1)], fluid_boxes, group: 0, data }));
    }
    p.entities = Table::new(entities).expect("unique names");
    // Robots go by the entity their item places.
    let mut items = rows(&p.items);
    for (name, item) in &mut items {
        item.places = p.entity(name).unwrap_or_default();
    }
    p.items = Table::new(items).expect("unique names");
    let ids = p.clone();
    let id = |n: &str| ids.item(n).expect("just added");
    let find = |n: &str| ids.entity(n).expect("just added");
    p.trash_slots = robots.trash_slots.keys().map(|&k| (find(robots.entities.name(k.idx())), 4)).collect();
    p.trash_slots.insert(find("zzy-silo"), 4);
    // Heat goes by entity id, and those have moved.
    let old = testing_fluids::protos();
    p.plumbing.heat = old.plumbing.heat.iter().map(|(k, h)| (find(old.entities.name(k.idx())), h.clone())).collect();

    let named = |names: &[&str]| Table::new(names.iter().map(|n| (n.to_string(), Named)).collect()).expect("unique names");
    p.locations = named(&["home", "moor", "reef"]);
    p.routes = named(&["home-moor", "moor-reef"]);
    p.asteroid_chunks = named(&["clod-ice", "clod-ore"]);
    let chunk = |k: u16, item: &str| AsteroidProto {
        chunk: AsteroidChunkId(k),
        item: id(item),
        entity: EntityProtoId::NONE,
        damage: 0,
        damage_per_health: 0,
        kind: Kind { health: 0, half: 40, pieces: vec![] },
    };
    let piece = |x: i32| Piece { kind: ORE_CLOD, offset: Pos::new(x, 0), spread: 20 };
    let place = |solar: i64, gravity: i64| LocationSpec { pull: 0, properties: vec![solar << 16, gravity], trickle: vec![], fly: false };
    let route = |from, to, length| RouteSpec { from, to, length, spawns: vec![] };
    let rule = |lo: (i32, i32), hi: (i32, i32), solid| GroundRule { lo: Pos::new(lo.0 * FX, lo.1 * FX), hi: Pos::new(hi.0 * FX, hi.1 * FX), solid };
    p.space = SpaceProtos {
        tuning: Tuning { pod_up: 300, pod_down: 200, pod_across: 100, ..Default::default() },
        asteroids: vec![
            chunk(1, "zzy-clod-ore"),
            chunk(0, "zzy-clod-ice"),
            AsteroidProto { chunk: AsteroidChunkId::NONE, item: ItemId::NONE, entity: EntityProtoId::NONE, damage: 0, damage_per_health: 2 << 16, kind: Kind { health: 100, half: 128, pieces: vec![piece(-60), piece(60)] } },
        ],
        locations: vec![place(3, 10), place(1, 40), place(2, 0)],
        routes: vec![route(HOME, MOOR, 2000), route(MOOR, REEF, 1000)],
        foundation: [(deck, 200)].into(),
        docks: [
            (find("zzy-helm"), DockProto { hub: true, trash_slots: 2, weight: 4_000 }),
            (find("zzy-pad"), DockProto { hub: false, trash_slots: 2, weight: 0 }),
        ]
        .into(),
        silos: [(find("zzy-silo"), SiloProto { parts: PARTS, slots: 4, raise_ticks: RAISE, logistic: true })].into(),
        ground: [
            // Open space behind it, and in front of a collector.
            (find("zzy-burner"), vec![rule((-1, -1), (1, 1), true), rule((-1, 2), (1, 12), false)]),
            (find("zzy-net"), vec![rule((-1, 0), (1, 1), true), rule((-1, -3), (1, -1), false)]),
        ]
        .into(),
        starter: Starter {
            item: id("zzy-kit"),
            hub: find("zzy-helm"),
            tiles: (-START..START).flat_map(|y| (-START..START).map(move |x| ((x, y), deck))).collect(),
            items: vec![(id("ash"), 10)],
        },
        rocket_lift: 1000,
        pod_slots: 4,
        ..Default::default()
    };
    p.index();
    p
}

/// The same with asteroids of a kind at every place and on every route: `rate`
/// appearances per 1000 ticks, times ten on the way.
pub fn with_spawns(kinds: &[AsteroidKind], rate: u32) -> Prototypes {
    let mut p = protos();
    let point = |at: u64, per: u64| SpawnPoint { at, rate: (per * rate as u64) << 32 >> 10, speed: 300_000, arc: 40_000 };
    let list = |per: u64| -> Vec<Spawn> { kinds.iter().map(|&kind| Spawn { kind, points: vec![point(0, per)] }).collect() };
    p.space.locations.iter_mut().for_each(|l| l.trickle = list(1));
    p.space.routes.iter_mut().for_each(|r| r.spawns = list(10));
    p
}

/// Put an asteroid into the field of a running platform.
pub fn throw(w: &mut crate::World, p: tp_space::PlatformId, kind: AsteroidKind, pos: Pos, velocity: (i32, i32)) {
    let health = w.space.core.kinds()[kind.idx()].health;
    throw_hurt(w, p, kind, pos, velocity, health);
}
/// One that is damaged already.
pub fn throw_hurt(w: &mut crate::World, p: tp_space::PlatformId, kind: AsteroidKind, pos: Pos, velocity: (i32, i32), health: u32) {
    w.space.core.add_asteroid(p, kind, pos, velocity, health).expect("a sound asteroid");
}
/// Have a pod appear in flight.
pub fn fly(w: &mut crate::World, p: &crate::space_build::PodSetup) {
    w.start_pod(p).expect("both ends exist");
}
