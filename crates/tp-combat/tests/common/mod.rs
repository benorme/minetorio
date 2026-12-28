//! What the world crate will do around `Combat`: timers, clocks, magazines and
//! terrain. All specs and numbers are invented.
#![allow(dead_code, clippy::manual_is_multiple_of)]

use std::collections::BTreeMap;
use tp_base::*;
use tp_combat::*;

pub const S: SurfaceId = SurfaceId(0);
pub const US: ForceId = ForceId(0);
pub const HIVE: ForceId = ForceId(1);
pub const RIVAL: ForceId = ForceId(2);
pub const TILE: u32 = FX as u32;

pub fn at(x: i32, y: i32) -> Pos {
    Pos::from_tile(x, y)
}
fn tiles(n: u32) -> u32 {
    n * TILE
}

// Damage types.
pub const BLUNT: u8 = 0;
pub const CAUSTIC: u8 = 1;
pub const HEAT: u8 = 2;

/// Everything both the crate and the reference are told.
#[derive(Clone, Default)]
pub struct Data {
    pub settings: Settings,
    pub tuning: Tuning,
    pub bodies: Vec<BodySpec>,
    pub shots: Vec<ShotSpec>,
    pub patches: Vec<PatchSpec>,
    pub ammo: Vec<AmmoSpec>,
    pub turrets: Vec<TurretSpec>,
    pub creatures: Vec<CreatureSpec>,
    pub nests: Vec<NestSpec>,
}

// Bodies.
pub const WALL: BodySpecId = BodySpecId(0);
pub const MACHINE: BodySpecId = BodySpecId(1);
pub const GATE: BodySpecId = BodySpecId(2);
pub const PLAYER: BodySpecId = BodySpecId(3);
// Turrets.
pub const POPPER: TurretSpecId = TurretSpecId(0);
pub const LAMP: TurretSpecId = TurretSpecId(1);
pub const SPRAY: TurretSpecId = TurretSpecId(2);
pub const MORTAR: TurretSpecId = TurretSpecId(3);
pub const STALK: TurretSpecId = TurretSpecId(4);
pub const LANCE: TurretSpecId = TurretSpecId(5);
// Ammunition.
pub const PELLETS: AmmoSpecId = AmmoSpecId(0);
pub const SLUGS: AmmoSpecId = AmmoSpecId(1);
pub const TAR: AmmoSpecId = AmmoSpecId(2);
pub const SHELLS: AmmoSpecId = AmmoSpecId(3);
// Creatures.
pub const NIPPER: CreatureSpecId = CreatureSpecId(0);
pub const GNASHER: CreatureSpecId = CreatureSpecId(1);
pub const HURLER: CreatureSpecId = CreatureSpecId(2);
pub const BURROW: NestSpecId = NestSpecId(0);
pub const WARREN: NestSpecId = NestSpecId(1);

pub fn data() -> Data {
    let body = |hp: u64, half: i32, class: u8| BodySpec { health: hp * HP, half: Pos::new(half, half), class, ..Default::default() };
    let resist = |kind, flat: u64, pass: u32| Resist { kind, flat: flat * HP, pass: ONE / 100 * pass };
    let hit = |kind, amount: u64, radius| Hit { kind, amount: amount * HP, radius, reckless: false };
    let shot = |hits: Vec<Hit>| ShotSpec { hits, ..Default::default() };
    let bodies = vec![
        BodySpec { blocks: true, group: 1, resists: vec![resist(BLUNT, 2, 80), resist(CAUSTIC, 0, 40)], leaves: 5, ..body(160, 100, class::STRUCTURE) },
        BodySpec { blocks: true, group: 2, leaves: 6, ..body(220, 370, class::STRUCTURE) },
        BodySpec { blocks: true, group: 3, gate_ticks: 14, gate_hold: 40, ..body(160, 100, class::STRUCTURE) },
        BodySpec { heal: HP / 30, group: 4, ..body(250, 60, class::MILITARY) },
        // Turrets.
        BodySpec { blocks: true, group: 5, leaves: 7, ..body(300, 200, class::MILITARY) },
        BodySpec { heal: HP / 50, group: 6, resists: vec![resist(HEAT, 3, 50)], ..body(260, 250, class::MILITARY) },
        // Creatures.
        BodySpec { heal: HP / 90, group: 10, leaves: 20, ..body(18, 50, class::CREATURE) },
        BodySpec { heal: HP / 40, group: 11, leaves: 21, resists: vec![resist(BLUNT, 4, 90)], ..body(90, 80, class::CREATURE) },
        BodySpec { heal: HP / 70, group: 12, leaves: 22, ..body(35, 70, class::CREATURE) },
        // Nests.
        BodySpec { heal: HP / 20, group: 20, leaves: 30, resists: vec![resist(BLUNT, 2, 85), resist(HEAT, 1, 60)], ..body(280, 550, class::NEST) },
    ];
    let patches = vec![
        PatchSpec { hit: hit(HEAT, 2, tiles(2)), interval: 12, pulses: 9 },
        PatchSpec { hit: hit(HEAT, 1, 0), interval: 9, pulses: 6 },
        PatchSpec { hit: hit(CAUSTIC, 2, tiles(1)), interval: 20, pulses: 5 },
    ];
    let shots = vec![
        shot(vec![hit(BLUNT, 6, 0)]),
        shot(vec![hit(BLUNT, 11, 0), hit(CAUSTIC, 2, 0)]),
        shot(vec![hit(HEAT, 14, 0)]),
        // A jet that leaves burning ground and sets alight what it hits.
        ShotSpec { speed: 90 * 256, lead: true, patch: PatchSpecId(0), sticker: PatchSpecId(1), ..shot(vec![hit(HEAT, 3, tiles(2))]) },
        // A shell.
        ShotSpec { speed: 200 * 256, ..shot(vec![Hit { reckless: true, ..hit(BLUNT, 60, tiles(3)) }, hit(HEAT, 20, tiles(4))]) },
        ShotSpec { speed: 80 * 256, homing: true, ..shot(vec![hit(BLUNT, 25, 0)]) },
        ShotSpec { line: tiles(20), width: 100, ..shot(vec![hit(BLUNT, 30, 0)]) },
        // Bites and spittle.
        shot(vec![hit(BLUNT, 7, 0)]),
        shot(vec![hit(BLUNT, 16, 0)]),
        ShotSpec { speed: 70 * 256, lead: true, patch: PatchSpecId(2), ..shot(vec![hit(CAUSTIC, 9, tiles(1))]) },
    ];
    let ammo = |category, shot, power, cooldown| AmmoSpec { category, shot: ShotSpecId(shot), power, cooldown };
    let aim = |category, range, cooldown: u64| Attack { category, range: tiles(range), cooldown: cooldown * CLOCK_ONE, ..Default::default() };
    let gun = TurretSpec {
        body: BodySpecId(4),
        attack: Attack { health_penalty: 4 * FX, mask: class::ALL, ..aim(0, 17, 7) },
        supply: Supply::Rounds as u8,
        low: 2,
        energy: 0,
        prepare: 12,
        stay: 90,
        turn: 900,
    };
    let power = Supply::Power as u8;
    let turrets = vec![
        gun,
        TurretSpec {
            attack: Attack { mode: RangeMode::CentreToBox as u8, shot: ShotSpecId(2), turn_penalty: 6 * FX, ..aim(1, 22, 31) },
            supply: power,
            energy: 600_000,
            ..gun
        },
        TurretSpec {
            attack: Attack { min_range: tiles(5), arc: ONE / 3, fire_penalty: 12 * FX, ..aim(2, 26, 5) },
            low: 20,
            ..gun
        },
        TurretSpec { attack: Attack { mask: class::NEST | class::MILITARY, min_range: tiles(20), ..aim(3, 90, 130) }, low: 0, turn: 80, ..gun },
        // Belongs to the hive.
        TurretSpec {
            body: BodySpecId(5),
            attack: Attack { shot: ShotSpecId(9), mask: class::ALL, power: 2 * ONE, ..aim(4, 24, 75) },
            supply: Supply::Free as u8,
            turn: 0,
            ..gun
        },
        TurretSpec { attack: Attack { shot: ShotSpecId(6), mode: RangeMode::Centres as u8, ..aim(1, 19, 100) }, supply: power, energy: 9_000_000, turn: 0, prepare: 0, ..gun },
    ];
    let always = |spec, turret| Choice { turret, spec, weights: vec![[0, 100]] };
    let bite = |shot, range: u32, cooldown| Attack { range, deviation: ONE / 7, shot: ShotSpecId(shot), ..aim(5, 0, cooldown) };
    let nipper = CreatureSpec {
        body: BodySpecId(6),
        attack: bite(7, 130, 33),
        speed: 52 * 256 + 77,
        vision: tiles(24),
        cost: 3 * POLLUTION,
        pursue_ticks: 300,
        pursue_dist: tiles(35),
        builds: vec![always(0, false), always(1, false), Choice { turret: true, spec: STALK.0, weights: vec![[ONE / 5, 0], [ONE, 300]] }],
    };
    let creatures = vec![
        nipper.clone(),
        CreatureSpec { body: BodySpecId(7), attack: bite(8, 260, 41), speed: 44 * 256 + 5, cost: 9 * POLLUTION, ..nipper.clone() },
        CreatureSpec {
            body: BodySpecId(8),
            attack: Attack { approach: tiles(8), warmup: 17, ..bite(9, tiles(12), 88) },
            speed: 39 * 256 + 200,
            cost: 6 * POLLUTION,
            ..nipper
        },
    ];
    let weights = |w: &[[u32; 2]]| w.iter().map(|&[e, w]| [ONE / 100 * e, w]).collect::<Vec<_>>();
    let units = vec![
        Choice { turret: false, spec: 0, weights: weights(&[[0, 30], [70, 0]]) },
        Choice { turret: false, spec: 1, weights: weights(&[[10, 0], [60, 40]]) },
        Choice { turret: false, spec: 2, weights: weights(&[[5, 0], [50, 25], [90, 10]]) },
    ];
    let burrow = NestSpec {
        body: BodySpecId(9),
        absorb: 4 * POLLUTION,
        absorb_share: ONE / 50,
        capacity: 5,
        cooldown: [200, 90],
        radius: 2 * TILE,
        units: units.clone(),
    };
    Data {
        settings: Settings {
            diffusion: ONE / 40,
            min_to_diffuse: 5 * POLLUTION,
            tree_min: 30 * POLLUTION,
            tree_max: 90 * POLLUTION,
            tree_damage: 40 * POLLUTION,
            tree_restores: 4 * POLLUTION,
            evolve_time: EVOLUTION_ONE / 400_000,
            evolve_pollution: EVOLUTION_ONE / 900_000,
            evolve_nest: EVOLUTION_ONE / 300,
            gather: [150, 500],
            group_max: 14,
            gathering_max: 4,
            expand: [500, 2500],
            settlers: [2, 6],
            expand_dist: [1, 4],
            influence: [3, 2],
            influence_weight: [5, 2],
        },
        tuning: Tuning { path_radius: 9, settle_gather: 200, regroup_min: 3, ..Default::default() },
        nests: vec![burrow.clone(), NestSpec { capacity: 7, units: units[1..].to_vec(), ..burrow }],
        bodies,
        shots,
        patches,
        ammo: vec![ammo(0, 0, ONE, ONE), ammo(0, 1, ONE, ONE * 5 / 4), ammo(2, 3, ONE, ONE), ammo(3, 4, ONE, ONE)],
        turrets,
        creatures,
    }
}

pub fn build(d: &Data) -> Combat {
    let mut c = Combat::new(d.settings);
    c.set_tuning(d.tuning);
    d.bodies.iter().for_each(|s| assert!(c.add_body_spec(s.clone()).is_some()));
    d.patches.iter().for_each(|&s| assert!(c.add_patch_spec(s).is_some()));
    d.shots.iter().for_each(|s| assert!(c.add_shot_spec(s.clone()).is_some()));
    d.ammo.iter().for_each(|&s| assert!(c.add_ammo_spec(s).is_some()));
    d.turrets.iter().for_each(|&s| assert!(c.add_turret_spec(s).is_some()));
    d.creatures.iter().for_each(|s| assert!(c.add_creature_spec(s.clone()).is_some()));
    d.nests.iter().for_each(|s| assert!(c.add_nest_spec(s.clone()).is_some()));
    c
}

pub fn scramble(mut x: u64) -> u64 {
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    x ^ (x >> 31)
}

/// Terrain made from a seed; seed zero is open land.
#[derive(Clone, Copy)]
pub struct Terrain(pub u64);
impl Terrain {
    fn dice(&self, x: i32, y: i32, salt: u64) -> u64 {
        scramble(scramble(self.0 ^ salt << 40) ^ (x as u32 as u64) << 32 ^ y as u32 as u64)
    }
}
impl Query for Terrain {
    fn land(&self, _: SurfaceId, x: i32, y: i32) -> Land {
        if self.0 == 0 {
            return Land::default();
        }
        let d = self.dice(x, y, 1);
        let trees = (d >> 8) as u32 % 3 * 20;
        let tender = if d >> 20 & 3 == 0 { 0 } else { trees };
        Land { tiles: d % 50 * POLLUTION / 20_000, trees, per_tree: POLLUTION / 90_000, tender }
    }
    fn walk_cost(&self, _: SurfaceId, x: i32, y: i32) -> u8 {
        if self.0 == 0 {
            return 1;
        }
        [0, 1, 1, 1, 2, 3, 1, 1, 1][self.dice(x, y, 2) as usize % 9]
    }
    fn can_settle(&self, _: SurfaceId, x: i32, y: i32) -> bool {
        self.0 == 0 || self.dice(x, y, 3) % 4 != 0
    }
    fn can_build(&self, _: SurfaceId, p: Pos, _: Pos) -> bool {
        self.0 == 0 || self.dice(p.x, p.y, 4) % 5 != 0
    }
}

/// Timers and clocks: all that a caller has to save itself.
#[derive(Clone, Default)]
pub struct Outside {
    pub now: Tick,
    pub wheel: BTreeMap<Tick, Vec<u32>>,
    pub waiting: Vec<(u32, u64, u32)>,
    pub clocks: Vec<u64>,
}

pub struct World {
    pub c: Combat,
    pub out: Outside,
    pub rng: Rng,
    pub land: Terrain,
    /// Satisfaction per clock.
    pub power: Vec<u64>,
}

impl World {
    pub fn new(d: &Data, seed: u64, land: Terrain) -> World {
        let mut c = build(d);
        c.set_enemies(US, 1 << HIVE.0 | 1 << RIVAL.0);
        c.set_enemies(HIVE, 1 << US.0);
        c.set_enemies(RIVAL, 1 << US.0);
        c.set_hive(HIVE, 0);
        c.set_hive(RIVAL, 0);
        World { c, out: Outside { clocks: vec![0; 2], ..Default::default() }, rng: Rng::new(seed), land, power: vec![CLOCK_ONE; 2] }
    }
    pub fn file_wakes(&mut self) {
        for w in self.c.out.wakes.drain(..) {
            match w {
                Wake::At { at, token } => {
                    assert!(at > self.out.now);
                    self.out.wheel.entry(at).or_default().push(token)
                }
                Wake::Clock { clock, end, token } => self.out.waiting.push((clock, end, token)),
            }
        }
    }
    /// Everything due, in an order that must not matter, then the tick.
    pub fn tick(&mut self) -> Vec<Effect> {
        self.file_wakes();
        self.out.now += 1;
        let now = self.out.now;
        for (c, p) in self.out.clocks.iter_mut().zip(&self.power) {
            *c += p;
        }
        let mut due = self.out.wheel.remove(&now).unwrap_or_default();
        let clocks = &self.out.clocks;
        self.out.waiting.retain(|&(clock, end, token)| {
            let done = clocks[clock as usize] >= end;
            if done {
                due.push(token);
            }
            !done
        });
        due.sort_unstable_by_key(|&t| scramble(t as u64 ^ now));
        due.iter().for_each(|&t| self.c.on_timer(t));
        self.c.tick(now, &mut self.rng, &self.out.clocks, &self.land);
        self.file_wakes();
        std::mem::take(&mut self.c.out.effects)
    }
    pub fn run(&mut self, ticks: u64) -> Vec<Effect> {
        (0..ticks).flat_map(|_| self.tick()).collect()
    }
    pub fn hash(&self) -> u64 {
        let mut h = Hasher64::default();
        self.c.state_hash(&mut h);
        self.rng.state_hash(&mut h);
        h.finish()
    }
    /// Saves and loads the crate; the rest is copied.
    pub fn reload(&self) -> World {
        let mut w = Writer::default();
        self.c.save(&mut w);
        let mut r = Reader::new(&w.buf);
        let c = Combat::load(&mut r).unwrap();
        assert!(r.is_done());
        World { c, out: self.out.clone(), rng: self.rng.clone(), land: self.land, power: self.power.clone() }
    }
}
