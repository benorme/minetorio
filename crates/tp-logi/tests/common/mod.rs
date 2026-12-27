//! What the world crate will do around `Logi`: timers, clocks, inventories.
#![allow(dead_code)]

use std::collections::BTreeMap;
use tp_base::*;
use tp_logi::*;

pub const SURFACE: SurfaceId = SurfaceId(0);
pub const FORCE: ForceId = ForceId(0);
pub const TILE: i32 = FX;
pub const STACKS: [u32; 5] = [10, 50, 1, 20, 100];

pub fn key(i: u32) -> Key {
    Key::new(ItemId((i % 5) as u16), QualityId((i / 5) as u8))
}
pub fn stacks(k: Key, n: u32) -> u32 {
    n.div_ceil(STACKS[k.item().idx()])
}
pub fn at(x: i32, y: i32) -> Pos {
    Pos::from_tile(x, y)
}

/// Invented robots: a carrier and a builder with small batteries.
pub fn robot_specs() -> [RobotSpec; 2] {
    let carrier = RobotSpec {
        kind: 0,
        speed: (1 << 24) / 7,
        max_speed: 0,
        slow_ratio: 65536 / 4,
        max_energy: 9_000_000,
        energy_per_tick: 300,
        energy_per_tile: 61_000,
        min_to_charge: 65536 / 5,
        max_to_charge: 65536 * 9 / 10,
        payload: 2,
        max_payload: 6,
    };
    let builder = RobotSpec { kind: 1, speed: (1 << 24) / 5, max_energy: 14_000_000, payload: 1, ..carrier };
    [carrier, builder]
}
pub fn port_spec() -> PortSpec {
    PortSpec {
        logistic_radius: 12 * TILE,
        connection_radius: 12 * TILE,
        construction_radius: 26 * TILE,
        approach: 3 * TILE as u32,
        charge_rate: 40_000,
        pads: vec![Pos::new(-300, -200), Pos::new(310, 190)],
        robot_slots: 12,
    }
}
pub fn point(pos: Pos, mode: Mode) -> PointSpec {
    PointSpec {
        surface: SURFACE,
        force: FORCE,
        pos,
        mode,
        tag: 0,
        free_stacks: 16,
        filter: Key::NONE,
        exact: false,
        from_buffers: false,
        moving: false,
    }
}

#[derive(Clone, Default)]
pub struct Chest {
    pub size: u32,
    pub items: BTreeMap<Key, u32>,
}
impl Chest {
    pub fn free(&self) -> u32 {
        self.size - self.items.iter().map(|(&k, &n)| stacks(k, n)).sum::<u32>()
    }
    pub fn get(&self, k: Key) -> u32 {
        self.items.get(&k).copied().unwrap_or(0)
    }
    pub fn set(&mut self, k: Key, n: u32) {
        self.items.insert(k, n);
        self.items.retain(|_, n| *n > 0);
    }
}

/// Timers, clocks and chests; all that a caller has to save itself.
#[derive(Clone, Default)]
pub struct Outside {
    pub now: Tick,
    pub wheel: BTreeMap<Tick, Vec<u32>>,
    pub waiting: Vec<(u32, u64, u32)>,
    pub clocks: Vec<u64>,
    pub chests: BTreeMap<PointId, Chest>,
    pub log: Vec<Effect>,
    /// Items at construction sites, produced by sites, and lost with robots.
    pub delivered: BTreeMap<Key, u64>,
}

pub struct World {
    pub logi: Logi,
    pub out: Outside,
}

impl World {
    pub fn new(clocks: usize) -> World {
        let mut logi = Logi::new();
        for (i, &s) in STACKS.iter().enumerate() {
            logi.set_stack_size(ItemId(i as u16), s);
        }
        robot_specs().into_iter().for_each(|s| assert!(logi.add_robot_spec(s).is_some()));
        logi.add_port_spec(port_spec());
        World { logi, out: Outside { clocks: vec![0; clocks], ..Default::default() } }
    }
    pub fn port(&mut self, pos: Pos, clock: u32) -> PortId {
        let p = self.logi.add_port(SURFACE, FORCE, pos, PortSpecId(0), clock, true, 0);
        self.drain();
        p
    }
    pub fn chest(&mut self, s: PointSpec) -> PointId {
        let p = self.logi.add_point(s);
        self.out.chests.insert(p, Chest { size: s.free_stacks, items: BTreeMap::new() });
        self.drain();
        p
    }
    pub fn put(&mut self, p: PointId, k: Key, n: u32) {
        let c = self.out.chests.get_mut(&p).unwrap();
        c.set(k, n);
        let free = c.free();
        self.logi.set_contents(p, k, n, free);
        self.drain();
    }
    /// Applies effects, checking that each is possible, and files wake-ups.
    pub fn drain(&mut self) {
        let effects = std::mem::take(&mut self.logi.out.effects);
        for e in &effects {
            match *e {
                Effect::Take { point, key, count, .. } => {
                    let c = self.out.chests.get_mut(&point).unwrap();
                    let n = c.get(key).checked_sub(count).expect("took what was not there");
                    c.set(key, n);
                }
                Effect::Put { point, key, count, .. } => {
                    let c = self.out.chests.get_mut(&point).unwrap();
                    let n = c.get(key) + count;
                    c.set(key, n);
                    assert!(c.items.iter().map(|(&k, &n)| stacks(k, n)).sum::<u32>() <= c.size, "overfull");
                }
                Effect::Delivered { key, count, .. } => *self.out.delivered.entry(key).or_default() += count as u64,
                Effect::Lost { key, count, .. } if count > 0 => *self.out.delivered.entry(key).or_default() += count as u64,
                _ => {}
            }
        }
        // Reporting the outcome again must change nothing.
        for e in &effects {
            if let Effect::Take { point, key, .. } | Effect::Put { point, key, .. } = *e {
                if let Some(c) = self.out.chests.get(&point) {
                    self.logi.set_contents(point, key, c.get(key), c.free());
                }
            }
        }
        assert!(self.logi.out.effects.is_empty());
        self.out.log.extend(effects);
        for w in self.logi.out.wakes.drain(..) {
            match w {
                Wake::At { at, token } => {
                    assert!(at > self.out.now || self.out.now == 0, "wake-up in the past");
                    self.out.wheel.entry(at).or_default().push(token);
                }
                Wake::Clock { clock, end, token } => self.out.waiting.push((clock, end, token)),
            }
        }
    }
    /// One tick, in which clock `i` advances by `steps[i]`.
    pub fn tick(&mut self, steps: &[u64]) {
        let o = &mut self.out;
        o.now += 1;
        o.clocks.iter_mut().zip(steps).for_each(|(c, s)| *c += s);
        let mut due = o.wheel.remove(&o.now).unwrap_or_default();
        let clocks = &o.clocks;
        o.waiting.retain(|&(c, end, token)| {
            let wait = clocks[c as usize] < end;
            if !wait {
                due.push(token);
            }
            wait
        });
        // The order of wake-ups must not matter.
        if o.now.is_multiple_of(2) {
            due.reverse();
        }
        due.iter().for_each(|&t| self.logi.on_timer(t));
        self.logi.tick(o.now, &o.clocks);
        self.drain();
    }
    pub fn run(&mut self, ticks: u64) {
        let full = vec![CLOCK_ONE; self.out.clocks.len()];
        (0..ticks).for_each(|_| self.tick(&full));
    }
    pub fn hash(&self) -> u64 {
        let mut h = Hasher64::default();
        self.logi.state_hash(&mut h);
        h.finish()
    }
    pub fn save(&self) -> Vec<u8> {
        let mut w = Writer::default();
        self.logi.save(&mut w);
        w.buf
    }
    pub fn load(bytes: &[u8], out: Outside) -> World {
        let mut r = Reader::new(bytes);
        let logi = Logi::load(&mut r).expect("loads");
        assert!(r.is_done());
        World { logi, out }
    }
    /// Items in chests, in robots and gone to sites.
    pub fn census(&self, robots: u32) -> BTreeMap<Key, u64> {
        let mut t = self.out.delivered.clone();
        for c in self.out.chests.values() {
            c.items.iter().for_each(|(&k, &n)| *t.entry(k).or_default() += n as u64);
        }
        for v in (0..robots).filter_map(|r| self.logi.robot(RobotId(r))).filter(|v| v.count > 0) {
            *t.entry(v.key).or_default() += v.count as u64;
        }
        t.retain(|_, n| *n > 0);
        t
    }
}
