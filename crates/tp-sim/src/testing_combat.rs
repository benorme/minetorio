//! Invented creatures, turrets and defences on top of any other test
//! prototypes. For tests and benchmarks only.

use crate::combat_protos::*;
use crate::job::CLOCK_ONE;
use crate::proto::*;
use tp_base::*;

/// Forces of the tests: the player's, the creatures' and the trees'.
pub const US: ForceId = crate::testing::PLAYER;
pub const HIVE: ForceId = ForceId(0);
pub const WILD: ForceId = ForceId(1);
/// Rounds per magazine.
pub const MAGAZINE: u32 = 10;
/// Pollution of the benches of `testing::protos` per tick.
pub const FUMES: u64 = POLLUTION / 20;

const TILE: u32 = FX as u32;

fn body(hp: u64, half: i32, class: u8, group: u16) -> BodySpec {
    BodySpec { health: hp * HP, half: Pos::new(half, half), class, group, ..Default::default() }
}

/// Names start with `zzz`, so the ids of everything that was there stay.
pub fn add(mut p: Prototypes) -> Prototypes {
    let hit = |kind, amount: u64, radius| Hit { kind, amount: amount * HP, radius, reckless: false };
    let shot = |hits: Vec<Hit>| ShotSpec { hits, ..Default::default() };
    let wall = BodySpec { blocks: true, leaves: 1, ..body(150, 120, class::BARRIER, 1) };
    let machine = BodySpec { blocks: true, ..body(200, 370, class::STRUCTURE, 2) };
    let bodies = vec![
        wall.clone(),
        machine,
        BodySpec { gate_ticks: 14, gate_hold: 40, ..wall },
        BodySpec { blocks: true, ..body(300, 250, class::MILITARY, 3) },
        BodySpec { heal: HP / 100, leaves: 2, ..body(16, 50, class::CREATURE, 10) },
        BodySpec { heal: HP / 50, resists: vec![Resist { kind: 0, flat: 2 * HP, pass: ONE / 10 * 9 }], ..body(70, 80, class::CREATURE, 11) },
        BodySpec { heal: HP / 20, ..body(300, 600, class::NEST, 20) },
        BodySpec { heal: HP / 50, ..body(200, 250, class::MILITARY, 21) },
        // Small things: belts, arms, chests, masts.
        BodySpec { blocks: true, ..body(100, 120, class::STRUCTURE, 4) },
    ];
    let shots = vec![
        ShotSpec { look: look::BULLET, ..shot(vec![hit(0, 6, 0)]) },
        ShotSpec { look: look::RAY, ..shot(vec![hit(1, 12, 0)]) },
        ShotSpec { look: look::FLAME, speed: 80 * 256, lead: true, patch: PatchSpecId(0), ..shot(vec![hit(1, 3, 2 * TILE)]) },
        shot(vec![hit(0, 7, 0)]),
        shot(vec![hit(0, 15, 0)]),
        ShotSpec { look: look::SPIT, speed: 70 * 256, ..shot(vec![hit(2, 9, TILE)]) },
        // A shell, which spares nobody.
        ShotSpec { look: look::SHELL, speed: 256 * 256, ..shot(vec![Hit { reckless: true, ..hit(0, 100, 4 * TILE) }]) },
    ];
    let aim = |category, range: u32, cooldown: u64, shot: u16| Attack {
        category,
        range: range * TILE,
        cooldown: cooldown * CLOCK_ONE,
        shot: ShotSpecId(shot),
        ..Default::default()
    };
    let gun = TurretSpec {
        body: BodySpecId(3),
        attack: aim(0, 18, 6, 0),
        supply: Supply::Rounds as u8,
        low: 0,
        energy: 0,
        prepare: 10,
        stay: 60,
        turn: 1500,
    };
    let bite = |shot: u16, reach: u32, cooldown| Attack { range: reach, deviation: ONE / 8, mask: class::MILITARY | class::STRUCTURE, ..aim(5, 0, cooldown, shot) };
    let always = |spec, turret| Choice { turret, spec, weights: vec![[0, 100]] };
    let nipper = CreatureSpec {
        body: BodySpecId(4),
        attack: bite(3, 128, 35),
        speed: 51 * 256,
        vision: 25 * TILE,
        cost: 4 * POLLUTION,
        pursue_ticks: 300,
        pursue_dist: 40 * TILE,
        builds: vec![always(0, false), always(3, true)],
    };
    let names = ["zzz-popper", "zzz-lamp", "zzz-spray", "zzz-stalk", "zzz-wall", "zzz-gate", "zzz-radar", "zzz-pellets", "zzz-putty", "zzz-mortar", "zzz-shell"];
    let mut items: Vec<(String, ItemProto)> = p.items.iter().map(|(n, i)| (n.into(), i.clone())).collect();
    for n in names {
        let magazine_size = match n {
            "zzz-pellets" => MAGAZINE,
            "zzz-shell" => 1,
            _ => 0,
        };
        items.push((n.into(), ItemProto { stack_size: 100, magazine_size, ..Default::default() }));
    }
    let table = Table::new(items.clone()).expect("unique names");
    let item = |n: &str| ItemId(table.find(n).expect("just added") as u16);

    let electric = |drain: u64| EnergySource { kind: source::ELECTRIC, drain, effectivity: BP as u32, ..Default::default() };
    let none = EnergySource::default();
    let radar = EntityData::Radar { usage: 5_000_000_000, source: electric(0), sector: 1_000_000_000_000, near: 1, far: 3 };
    let turret = |spec, slots, source| EntityData::Turret { spec, slots, ammo: 1, stock: 10, fluid_per_shot: FLUID_ONE / 10, source };
    let new: Vec<(&str, u8, EntityData)> = vec![
        ("zzz-popper", 2, turret(0, 1, none)),
        ("zzz-lamp", 2, turret(1, 0, electric(1_000_000))),
        ("zzz-spray", 2, turret(2, 0, none)),
        ("zzz-stalk", 2, turret(3, 0, none)),
        ("zzz-mortar", 3, EntityData::Turret { spec: 4, slots: 1, ammo: 1 << 3, stock: 5, fluid_per_shot: 0, source: none }),
        ("zzz-wall", 1, EntityData::Wall {}),
        ("zzz-gate", 1, EntityData::Gate {}),
        ("zzz-radar", 3, radar),
        ("zzz-burrow", 5, EntityData::Nest { spec: 0 }),
        ("zzz-nipper", 1, EntityData::Creature { spec: 0 }),
        ("zzz-gnasher", 1, EntityData::Creature { spec: 1 }),
        ("zzz-fir", 1, EntityData::Tree { stages: 4 }),
    ];
    let mut rows: Vec<(String, EntityProto)> = p.entities.iter().map(|(n, e)| (n.into(), e.clone())).collect();
    for (name, w, data) in new {
        let mined = names.contains(&name).then(|| Product::plain(item(name), 1)).into_iter().collect();
        let mut fluid_boxes = vec![];
        if name == "zzz-spray" {
            let ports = vec![PipePort { pos: Pos::new(-FX / 2, FX / 2), dir: Dir::W, underground: 0 }];
            fluid_boxes.push(FluidBox { volume: 100 * FLUID_ONE, role: 1, filter: FluidId::NONE, through: true, ports });
        }
        rows.push((name.into(), EntityProto { w, h: w, solid: true, mask: 1, mined, fluid_boxes, group: 0, data, kind: KindId::NONE, turns: false }));
    }
    p.entities = Table::new(rows).expect("unique names");
    for (name, i) in items.iter_mut().filter(|i| i.0.starts_with("zzz-")) {
        i.places = p.entity(name).unwrap_or(EntityProtoId::NONE);
    }
    p.items = Table::new(items).expect("unique names");

    let of = |n: &str| p.entity(n).expect("just added");
    let mut c = CombatProtos {
        settings: Settings {
            diffusion: ONE / 50,
            min_to_diffuse: 15 * POLLUTION,
            tree_min: 60 * POLLUTION,
            tree_restores: 10 * POLLUTION,
            evolve_time: EVOLUTION_ONE / 250_000,
            evolve_pollution: EVOLUTION_ONE / 1_100_000,
            evolve_nest: EVOLUTION_ONE / 500,
            gather: [100, 300],
            group_max: 20,
            gathering_max: 5,
            expand: [0, 0],
            settlers: [2, 5],
            expand_dist: [2, 5],
            influence: [2, 2],
            influence_weight: [2, 2],
        },
        tuning: tp_combat::Tuning { settle_gather: 200, ..Default::default() },
        bodies,
        shots,
        patches: vec![PatchSpec { hit: hit(1, 1, TILE), interval: 15, pulses: 5 }],
        ammo: vec![
            AmmoSpec { category: 0, shot: ShotSpecId(0), power: ONE, cooldown: ONE },
            AmmoSpec { category: 2, shot: ShotSpecId(2), power: ONE, cooldown: ONE },
            AmmoSpec { category: 3, shot: ShotSpecId(6), power: ONE, cooldown: ONE },
        ],
        turrets: vec![
            gun,
            TurretSpec { attack: aim(1, 22, 30, 1), supply: Supply::Power as u8, energy: 200_000_000_000, turn: 0, ..gun },
            TurretSpec { attack: aim(2, 20, 5, 2), low: 5, ..gun },
            TurretSpec { body: BodySpecId(7), attack: aim(5, 20, 80, 5), supply: Supply::Free as u8, turn: 0, ..gun },
            TurretSpec {
                attack: Attack { min_range: 20 * TILE, mask: class::NEST | class::MILITARY, ..aim(3, 60, 200, 6) },
                turn: 200,
                ..gun
            },
        ],
        artillery: vec![TurretSpecId(4)],
        creatures: vec![
            nipper.clone(),
            CreatureSpec { body: BodySpecId(5), attack: bite(4, 256, 40), speed: 44 * 256, cost: 12 * POLLUTION, ..nipper },
        ],
        nests: vec![NestSpec {
            body: BodySpecId(6),
            absorb: 5 * POLLUTION,
            absorb_share: ONE / 100,
            capacity: 6,
            cooldown: [300, 150],
            radius: 3 * TILE,
            units: vec![always(0, false), Choice { turret: false, spec: 1, weights: vec![[ONE / 4, 0], [ONE, 200]] }],
        }],
        remains: vec![
            Remains::default(),
            Remains { loot: vec![], contents: true },
            Remains { loot: vec![(ItemId(0), 1)], contents: false },
        ],
        kits: vec![Kit { item: item("zzz-putty"), health: 60 * HP, per_tick: 2 * HP }],
        nest_mask: 1,
        walk_mask: 1,
        ..Default::default()
    };
    for (name, e) in p.entities.iter() {
        let id = of(name);
        match (&e.data, e.w.max(e.h)) {
            (EntityData::Wall {}, _) => drop(c.body_of.insert(id, BodySpecId(0))),
            (EntityData::Gate {}, _) => drop(c.body_of.insert(id, BodySpecId(2))),
            (EntityData::Tree { .. }, _) => drop(c.tree_absorbs.insert(id, POLLUTION / 60_000)),
            (EntityData::Track { .. } | EntityData::Stock { .. } | EntityData::RailSignal { .. }, _) => {}
            (EntityData::Robot { .. } | EntityData::Creature { .. } | EntityData::Nest { .. } | EntityData::Turret { .. }, _) => {}
            (_, 1) => drop(c.body_of.insert(id, BodySpecId(8))),
            _ => drop(c.body_of.insert(id, BodySpecId(1))),
        }
        if matches!(e.data, EntityData::Crafter { .. } | EntityData::Drill { .. } | EntityData::Boiler { .. }) {
            c.emission.insert(id, FUMES);
        }
    }
    c.ammo_of.insert(item("zzz-pellets"), AmmoSpecId(0));
    c.ammo_of.insert(item("zzz-shell"), AmmoSpecId(2));
    c.fluid_ammo.insert(FluidId(0), AmmoSpecId(1));
    if let Some(t) = p.tile("turf") {
        c.tile_absorbs.insert(t, POLLUTION / 400_000);
    }
    p.combat = c;
    p.index();
    p
}
