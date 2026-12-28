//! `cargo run --release -p tp-combat --example bench`
//!
//! Three cases: everything at rest; pollution over 20,000 chunks; and 2,000
//! creatures attacking a defended perimeter. All numbers are invented.

use std::hint::black_box;
use std::time::Instant;
use tp_base::*;
use tp_combat::*;

const S: SurfaceId = SurfaceId(0);
const US: ForceId = ForceId(0);
const HIVE: ForceId = ForceId(1);
const HORIZON: usize = 1 << 14;
const TILE: u32 = FX as u32;

struct Open;
impl Query for Open {
    fn land(&self, _: SurfaceId, _: i32, _: i32) -> Land {
        Land { tiles: POLLUTION / 1000, trees: 30, per_tree: POLLUTION / 100_000, tender: 30 }
    }
    fn walk_cost(&self, _: SurfaceId, _: i32, _: i32) -> u8 {
        1
    }
    fn can_settle(&self, _: SurfaceId, _: i32, _: i32) -> bool {
        true
    }
    fn can_build(&self, _: SurfaceId, _: Pos, _: Pos) -> bool {
        true
    }
}

/// A caller with one clock at full speed that hands out rounds at once.
struct World {
    c: Combat,
    rng: Rng,
    now: Tick,
    wheel: Vec<Vec<u32>>,
    waiting: std::collections::BinaryHeap<std::cmp::Reverse<(u64, u32)>>,
    died: [u32; 5],
}

impl World {
    fn new() -> World {
        let mut c = Combat::new(Settings {
            diffusion: ONE / 50,
            min_to_diffuse: 15 * POLLUTION,
            tree_min: 60 * POLLUTION,
            tree_max: 150 * POLLUTION,
            tree_damage: 500 * POLLUTION,
            tree_restores: 10 * POLLUTION,
            evolve_time: EVOLUTION_ONE / 250_000_000,
            gather: [1500, 1500],
            group_max: 2000,
            gathering_max: 60,
            ..Default::default()
        });
        c.set_tuning(Tuning { max_raids: 1, ..Default::default() });
        let half = |v: i32| Pos::new(v, v);
        let body = |hp: u64, h: i32, class: u8, blocks: bool| BodySpec { health: hp * HP, half: half(h), class, blocks, ..Default::default() };
        c.add_body_spec(body(350, 90, class::STRUCTURE, true));
        c.add_body_spec(body(800, 190, class::MILITARY, true));
        c.add_body_spec(BodySpec { heal: HP / 100, ..body(200, 80, class::CREATURE, false) });
        c.add_body_spec(BodySpec { heal: HP / 50, ..body(350, 560, class::NEST, false) });
        let hit = |amount: u64| ShotSpec { hits: vec![Hit { kind: 0, amount: amount * HP, radius: 0, reckless: false }], ..Default::default() };
        let (round, ray, bite) = (c.add_shot_spec(hit(9)), c.add_shot_spec(hit(30)), c.add_shot_spec(hit(15)));
        let spit = c.add_shot_spec(ShotSpec { speed: 80 * 256, lead: true, ..hit(12) });
        c.add_ammo_spec(AmmoSpec { category: 0, shot: round, power: ONE, cooldown: ONE });
        let gun = Attack { range: 18 * TILE, cooldown: 7 * CLOCK_ONE, ..Default::default() };
        let gun = TurretSpec { body: BodySpecId(1), attack: gun, supply: Supply::Rounds as u8, low: 3, energy: 0, prepare: 12, stay: 60, turn: 980 };
        c.add_turret_spec(gun);
        let attack = Attack { range: 24 * TILE, cooldown: 40 * CLOCK_ONE, shot: ray, ..gun.attack };
        c.add_turret_spec(TurretSpec { attack, supply: Supply::Power as u8, energy: 800_000, ..gun });
        let attack = Attack { range: TILE, cooldown: 35 * CLOCK_ONE, deviation: ONE / 7, shot: bite, ..Default::default() };
        let biter = CreatureSpec {
            body: BodySpecId(2),
            attack,
            speed: 55 * 256,
            vision: 30 * TILE,
            cost: 20 * POLLUTION,
            pursue_ticks: 600,
            pursue_dist: 50 * TILE,
            builds: vec![],
        };
        c.add_creature_spec(biter.clone());
        let attack = Attack { range: 14 * TILE, approach: 10 * TILE, warmup: 30, shot: spit, cooldown: 100 * CLOCK_ONE, ..attack };
        c.add_creature_spec(CreatureSpec { attack, speed: 40 * 256, ..biter });
        c.add_nest_spec(NestSpec {
            body: BodySpecId(3),
            absorb: 20 * POLLUTION,
            absorb_share: ONE / 100,
            capacity: 5,
            cooldown: [360, 150],
            radius: 2 * TILE,
            units: vec![],
        });
        c.set_enemies(US, 1 << HIVE.0);
        c.set_enemies(HIVE, 1 << US.0);
        c.set_hive(HIVE, EVOLUTION_ONE / 2);
        World { c, rng: Rng::new(4), now: 0, wheel: vec![vec![]; HORIZON], waiting: Default::default(), died: [0; 5] }
    }
    fn turret(&mut self, k: i32, p: Pos) {
        let spec = TurretSpecId(k as u16 % 2);
        let t = self.c.add_turret(spec, S, US, p, 0, if k % 2 == 0 { WORLD_CLOCK } else { 0 }, 0);
        if k % 2 == 0 {
            self.c.give_rounds(t, AmmoSpecId(0), 10);
        }
    }
    fn nest(&mut self, p: Pos, creatures: i32) {
        let n = self.c.add_nest(NestSpecId(0), S, HIVE, p, 0);
        for i in 0..creatures {
            let at = Pos::new(p.x + i * 300 - 700, p.y + 900);
            self.c.add_creature(CreatureSpecId((i % 2) as u16), S, HIVE, at, Some(n));
        }
    }
    /// Returns the nanoseconds spent in the crate.
    fn tick(&mut self) -> u64 {
        for w in self.c.out.wakes.drain(..) {
            match w {
                Wake::At { at, token } => self.wheel[at as usize % HORIZON].push(token),
                Wake::Clock { end, token, .. } => self.waiting.push(std::cmp::Reverse((end, token))),
            }
        }
        self.now += 1;
        let start = Instant::now();
        self.wheel[self.now as usize % HORIZON].drain(..).for_each(|t| self.c.on_timer(t));
        while self.waiting.peek().is_some_and(|w| w.0 .0 <= self.now * CLOCK_ONE) {
            self.c.on_timer(self.waiting.pop().unwrap().0 .1);
        }
        self.c.tick(self.now, &mut self.rng, &[self.now * CLOCK_ONE], &Open);
        let spent = start.elapsed().as_nanos() as u64;
        for e in std::mem::take(&mut self.c.out.effects) {
            match e {
                Effect::NeedRounds { turret, .. } if self.c.turret(turret).is_some() => {
                    self.c.give_rounds(turret, AmmoSpecId(0), 10)
                }
                Effect::Died { kind, .. } => self.died[kind as usize] += 1,
                _ => {}
            }
        }
        spent
    }
}

fn report(name: &str, mut t: Vec<u64>) {
    t.sort_unstable();
    let us = |i: usize| t[i] as f64 / 1000.0;
    let mean = t.iter().sum::<u64>() as f64 / t.len() as f64 / 1000.0;
    println!("{name}: best {:.3}  median {:.3}  mean {mean:.3}  99% {:.3}  worst {:.3} us/tick", us(0), us(t.len() / 2), us(t.len() * 99 / 100), us(t.len() - 1));
}

fn idle() {
    let mut w = World::new();
    let start = Instant::now();
    for i in 0..4300 {
        w.nest(at(i % 100 * 14, 400 + i / 100 * 14), 5);
    }
    for i in 0..10_000 {
        w.turret(i, at(i % 250 * 4, i / 250 * 4));
    }
    for i in 0..20_000 {
        w.c.add_structure(BodySpecId(0), S, US, Pos::new(i % 1000 * 256 + 128, (165 + i / 1000) * 256 + 128), 0);
    }
    println!("idle: {:?}, built in {:.0?}", w.c.counts(), start.elapsed());
    for _ in 0..600 {
        w.tick();
    }
    // Too short to time one by one.
    let mut t = vec![];
    for _ in 0..50 {
        let start = Instant::now();
        for _ in 0..1000 {
            w.now += 1;
            w.c.tick(w.now, &mut w.rng, black_box(&[0]), &Open);
        }
        t.push(start.elapsed().as_nanos() as u64 / 1000);
    }
    report("idle", t);
}

fn pollution() {
    let mut w = World::new();
    for i in 0..20_000 {
        w.c.add_pollution(S, i % 142, i / 142, (100 + i as u64 % 300) * POLLUTION);
        w.c.change_emission(S, i % 142, i / 142, POLLUTION as i64 / 20);
    }
    for _ in 0..640 {
        w.tick();
    }
    let t = (0..6400).map(|_| w.tick()).collect();
    println!("pollution: {} chunks", w.c.counts().polluted_chunks);
    report("pollution", t);
}

fn attack() {
    let mut w = World::new();
    // A square of wall three deep with turrets behind it, machines inside.
    let side = 100;
    for i in -side..=side {
        for d in 0..3 {
            for (x, y) in [(i, -side - d), (i, side + d), (-side - d, i), (side + d, i)] {
                w.c.add_structure(BodySpecId(0), S, US, Pos::new(x * 256 + 128, y * 256 + 128), 0);
            }
        }
        if i % 4 == 0 && i.abs() < side - 4 {
            for (k, (x, y)) in [(i, 6 - side), (i, side - 6), (6 - side, i), (side - 6, i)].into_iter().enumerate() {
                w.turret(i / 4 + k as i32 + 200, at(x, y));
            }
        }
    }
    for i in 0..400 {
        let (x, y) = (at(i % 20 * 14 - 140, 0).x, (260 + i / 20 * 14) * FX);
        w.nest(Pos::new(x, if i % 2 == 0 { y } else { -y }), 5);
    }
    println!("attack: {:?}", w.c.counts());
    let (mut marching, mut fighting, mut most) = (vec![], vec![], 0);
    for _ in 0..12_000 {
        // Every nest smells it, and it is thickest over the base.
        if w.now % 64 == 5 && w.now < 1000 {
            for y in -20..20i32 {
                for x in -8..8i32 {
                    w.c.add_pollution(S, x, y, (600 - 20 * y.abs().max(x.abs()) as u64) * POLLUTION);
                }
            }
        }
        let before = w.c.work();
        let spent = w.tick();
        let moving = w.c.counts().moving;
        most = most.max(moving);
        let work = w.c.work();
        if work.timers + work.turrets_run > before.timers + before.turrets_run + 10 {
            fighting.push(spent);
        } else if moving > 1000 {
            marching.push(spent);
        }
    }
    println!("attack: at most {most} moving; died: {} walls, {} turrets, {} creatures", w.died[1], w.died[2], w.died[4]);
    println!("attack: {:?}", w.c.work());
    report("marching", marching);
    report("fighting", fighting);
}

fn at(x: i32, y: i32) -> Pos {
    Pos::from_tile(x, y)
}

fn main() {
    idle();
    pollution();
    attack();
}
