//! Random play against a naive reference: it visits every body, projectile and
//! patch every tick, heals everybody tick by tick, lets every idle turret look
//! for a target every tick, counts every flight down, and finds everything by
//! looking at all of it. After every tick all bodies must be in the same place
//! with the same health and state, the same effects must have happened in the
//! same order, and the RNG must have been asked the same questions.

#![allow(clippy::manual_is_multiple_of, clippy::too_many_arguments)]

mod common;
use common::*;
use std::collections::BTreeMap;
use tp_base::*;
use tp_combat::*;

/// Ids as the crate hands them out: the last one freed first.
struct Ids<T> {
    v: Vec<Option<T>>,
    free: Vec<usize>,
}
impl<T> Default for Ids<T> {
    fn default() -> Self {
        Ids { v: vec![], free: vec![] }
    }
}
impl<T> Ids<T> {
    fn add(&mut self, x: T) -> usize {
        let i = self.free.pop().unwrap_or(self.v.len());
        if i == self.v.len() {
            self.v.push(None);
        }
        self.v[i] = Some(x);
        i
    }
    fn del(&mut self, i: usize) -> T {
        self.free.push(i);
        self.v[i].take().unwrap()
    }
    fn ids(&self) -> Vec<usize> {
        (0..self.v.len()).filter(|&i| self.v[i].is_some()).collect()
    }
    fn get(&self, i: usize) -> Option<&T> {
        self.v.get(i)?.as_ref()
    }
}
impl<T> std::ops::Index<usize> for Ids<T> {
    type Output = T;
    fn index(&self, i: usize) -> &T {
        self.v[i].as_ref().unwrap()
    }
}
impl<T> std::ops::IndexMut<usize> for Ids<T> {
    fn index_mut(&mut self, i: usize) -> &mut T {
        self.v[i].as_mut().unwrap()
    }
}

/// A body by id and serial number; the serial is never reused.
type Who = (usize, u64);

#[derive(Clone)]
struct Body {
    serial: u64,
    kind: Kind,
    force: u8,
    spec: usize,
    pos: Pos,
    tag: u32,
    health: u64,
    /// Index of the creature, turret or nest.
    part: usize,
    /// Gates: state (0 closed, 1 opening, 2 open, 3 closing) and ticks left.
    gate: (u8, u64),
}
#[derive(Clone)]
struct Cr {
    body: usize,
    spec: usize,
    state: State,
    nest: Option<usize>,
    group: Option<usize>,
    slot: u32,
    target: Option<Who>,
    home: Pos,
    vel: Pos,
    frac: u32,
    since: u64,
    origin: Pos,
    strike: u64,
    /// Where it came to a wall last, and whether it is still busy with it.
    wall: (Pos, bool),
}
#[derive(Clone)]
struct Tu {
    body: usize,
    spec: usize,
    clock: Option<usize>,
    enabled: bool,
    facing: u16,
    aim: u16,
    ammo: Option<usize>,
    rounds: u32,
    asked: bool,
    target: Option<Who>,
    engaged: bool,
    ready: u64,
    warm: u64,
    priority: Vec<u16>,
    only: bool,
    kills: u32,
    dealt: u64,
}
#[derive(Clone)]
struct Ne {
    body: usize,
    spec: usize,
    store: u64,
    /// Ticks to the next spawn.
    spawn: Option<u64>,
    calm: u64,
}
#[derive(Clone, Copy, PartialEq)]
enum Goal {
    Raid,
    Settle,
    Home,
}
#[derive(Clone, Copy, PartialEq)]
enum Stage {
    Gather,
    Travel,
    Hunt,
}
#[derive(Clone)]
struct Gr {
    force: u8,
    goal: Goal,
    stage: Stage,
    rally: Pos,
    anchor: Pos,
    frac: u32,
    speed: u32,
    site: Pos,
    path: Vec<Pos>,
    depart: Option<u64>,
    started: usize,
    places: u32,
    raids: u8,
}
#[derive(Clone)]
struct Fly {
    shot: usize,
    force: u8,
    source: Who,
    target: Who,
    from: Pos,
    to: Pos,
    power: u32,
    left: u64,
}
#[derive(Clone)]
struct Pa {
    spec: usize,
    force: u8,
    source: Who,
    host: Option<Who>,
    pos: Pos,
    power: u32,
    pulses: u32,
    next: u64,
}
#[derive(Clone, Default)]
struct Ch {
    amount: u64,
    rate: u64,
    /// Emitted in this period so far, and in those before.
    now: u64,
    before: u64,
}

struct Reference {
    d: Data,
    land: Terrain,
    now: Tick,
    in_tick: bool,
    serial: u64,
    enemies: [u64; 3],
    evolution: [u64; 3],
    expand: [Option<u64>; 3],
    bodies: Ids<Body>,
    creatures: Ids<Cr>,
    turrets: Ids<Tu>,
    nests: Ids<Ne>,
    groups: Ids<Gr>,
    one_left: bool,
    flying: Ids<Fly>,
    patches: Ids<Pa>,
    /// By position, x first.
    chunks: BTreeMap<Pos, Ch>,
    /// Passed on, by period in which it arrives.
    passed: BTreeMap<(u64, Pos), u64>,
    produced: u64,
    log: Vec<Effect>,
}

fn part(v: u64, ratio: u64) -> u64 {
    (v as u128 * ratio as u128 / 65536) as u64
}
fn root(v: u64) -> u64 {
    let mut r = f2i((v as f64).sqrt()) as u64;
    while r * r > v {
        r -= 1;
    }
    while (r + 1) * (r + 1) <= v {
        r += 1;
    }
    r
}
fn d2(a: Pos, b: Pos) -> u64 {
    let (x, y) = ((a.x - b.x) as i64, (a.y - b.y) as i64);
    (x * x + y * y) as u64
}
fn box2(a: Pos, ha: Pos, b: Pos, hb: Pos) -> u64 {
    let f = |a: i32, ha: i32, b: i32, hb: i32| (((a - b).abs() - ha - hb) as i64).max(0);
    let (x, y) = (f(a.x, ha.x, b.x, hb.x), f(a.y, ha.y, b.y, hb.y));
    (x * x + y * y) as u64
}
fn towards(a: Pos, b: Pos, len: u64) -> Pos {
    if d2(a, b) <= len * len {
        return b;
    }
    let d = root(d2(a, b)) as i64;
    // Nearest whole unit, halves upwards.
    let f = |a: i32, b: i32| a + (2 * (b - a) as i64 * len as i64 + d).div_euclid(2 * d) as i32;
    Pos::new(f(a.x, b.x), f(a.y, b.y))
}
/// Walks round square after square.
fn place(p: Pos, k: u32, spacing: i32) -> Pos {
    let mut all = vec![(0, 0)];
    for r in 1.. {
        if all.len() > k as usize {
            break;
        }
        all.extend((-r..r).map(|i| (i, -r)));
        all.extend((-r..r).map(|i| (r, i)));
        all.extend((-r..r).map(|i| (-i, r)));
        all.extend((-r..r).map(|i| (-r, -i)));
    }
    let (x, y) = all[k as usize];
    Pos::new(p.x + x * spacing, p.y + y * spacing)
}
fn centre(c: Pos) -> Pos {
    Pos::from_tile(c.x * 32 + 16, c.y * 32 + 16)
}
/// What a hit takes off a body of this kind.
fn through(s: &BodySpec, h: Hit, power: u32) -> u64 {
    let mut amount = part(h.amount, power as u64);
    if let Some(r) = s.resists.iter().find(|r| r.kind == h.kind) {
        if r.flat > 0 {
            let less = (HP as u128 * HP as u128 / (r.flat + 2 * HP).saturating_sub(amount).max(1) as u128) as u64;
            amount = if amount >= r.flat + HP { amount - r.flat } else { less.min(amount) };
        }
        amount = part(amount, r.pass as u64);
    }
    amount
}
fn chunk(p: Pos) -> Pos {
    Pos::new(p.x.div_euclid(32 * 256), p.y.div_euclid(32 * 256))
}
fn weight(w: &[[u32; 2]], e: u32) -> u32 {
    if e < w[0][0] {
        return 0;
    }
    for p in w.windows(2) {
        let ([a, x], [b, y]) = (p[0], p[1]);
        if e >= a && e < b {
            return (x as i64 + (y as i64 - x as i64) * (e - a) as i64 / (b - a) as i64) as u32;
        }
    }
    w[w.len() - 1][1]
}
fn pick(choices: &[Choice], e: u32, rng: &mut Rng) -> Option<(bool, usize)> {
    let mut urn = vec![];
    for c in choices {
        urn.extend(std::iter::repeat_n((c.turret, c.spec as usize), weight(&c.weights, e) as usize));
    }
    (!urn.is_empty()).then(|| urn[rng.below(urn.len() as u32) as usize])
}
fn mix_range(a: u32, b: u32, e: u32) -> u32 {
    (a as i64 + (b as i64 - a as i64) * e as i64 / 65536) as u32
}
const AROUND: [(i32, i32); 8] = [(0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1)];

impl Reference {
    fn new(d: &Data, land: Terrain) -> Reference {
        Reference {
            d: d.clone(),
            land,
            now: 0,
            in_tick: false,
            serial: 0,
            enemies: [6, 1, 1],
            evolution: [0; 3],
            expand: [None; 3],
            bodies: Ids::default(),
            creatures: Ids::default(),
            turrets: Ids::default(),
            nests: Ids::default(),
            groups: Ids::default(),
            one_left: false,
            flying: Ids::default(),
            patches: Ids::default(),
            chunks: BTreeMap::new(),
            passed: BTreeMap::new(),
            produced: 0,
            log: vec![],
        }
    }
    fn turn(&self) -> u64 {
        if self.in_tick {
            self.now
        } else {
            self.now + 1
        }
    }
    fn stage(&self, f: u8) -> u32 {
        (self.evolution[f as usize] >> 32) as u32
    }
    fn hates(&self, a: u8, b: u8) -> bool {
        self.enemies[a as usize] >> b & 1 == 1
    }
    fn spec(&self, b: &Body) -> &BodySpec {
        &self.d.bodies[b.spec]
    }
    fn who(&self, id: usize) -> Who {
        (id, self.bodies[id].serial)
    }
    fn alive(&self, w: Who) -> Option<&Body> {
        self.bodies.get(w.0).filter(|b| b.serial == w.1)
    }
    fn body_of(&self, c: usize) -> &Body {
        &self.bodies[self.creatures[c].body]
    }
    fn members(&self, g: usize) -> Vec<usize> {
        self.creatures.ids().into_iter().filter(|&c| self.creatures[c].group == Some(g)).collect()
    }
    fn owned(&self, n: usize) -> Vec<usize> {
        self.creatures.ids().into_iter().filter(|&c| self.creatures[c].nest == Some(n)).collect()
    }

    // Bodies.
    fn add_body(&mut self, kind: Kind, spec: usize, force: u8, pos: Pos, tag: u32, part: usize) -> usize {
        self.serial += 1;
        let health = self.d.bodies[spec].health;
        self.bodies.add(Body { serial: self.serial, kind, force, spec, pos, tag, health, part, gate: (0, 0) })
    }
    fn add_structure(&mut self, spec: usize, force: u8, pos: Pos, tag: u32) -> usize {
        self.add_body(Kind::Structure, spec, force, pos, tag, 0)
    }
    fn add_turret(&mut self, spec: usize, force: u8, pos: Pos, facing: u16, clock: Option<usize>, tag: u32) -> usize {
        let t = self.turrets.add(Tu {
            body: 0,
            spec,
            clock,
            enabled: true,
            facing,
            aim: facing,
            ammo: None,
            rounds: 0,
            asked: false,
            target: None,
            engaged: false,
            ready: 0,
            warm: 0,
            priority: vec![],
            only: false,
            kills: 0,
            dealt: 0,
        });
        let id = self.add_body(Kind::Turret, self.d.turrets[spec].body.idx(), force, pos, tag, t);
        self.turrets[t].body = id;
        id
    }
    fn add_nest(&mut self, spec: usize, force: u8, pos: Pos, tag: u32) -> usize {
        let n = self.nests.add(Ne { body: 0, spec, store: 0, spawn: None, calm: 0 });
        let id = self.add_body(Kind::Nest, self.d.nests[spec].body.idx(), force, pos, tag, n);
        self.nests[n].body = id;
        self.breed(n);
        id
    }
    fn add_creature(&mut self, spec: usize, force: u8, pos: Pos, nest: Option<usize>) -> usize {
        let c = self.creatures.add(Cr {
            body: 0,
            spec,
            state: State::Rest,
            nest,
            group: None,
            slot: 0,
            target: None,
            home: pos,
            vel: Pos::default(),
            frac: 0,
            since: 0,
            origin: pos,
            strike: 0,
            wall: (pos, false),
        });
        let id = self.add_body(Kind::Creature, self.d.creatures[spec].body.idx(), force, pos, spec as u32, c);
        self.creatures[c].body = id;
        id
    }
    fn remove(&mut self, id: usize) {
        let b = self.bodies[id].clone();
        match b.kind {
            Kind::Creature => {
                let c = self.creatures[b.part].clone();
                self.creatures[b.part].nest = None;
                if let Some(n) = c.nest {
                    self.breed(n);
                }
                self.creatures.del(b.part);
            }
            Kind::Turret => drop(self.turrets.del(b.part)),
            Kind::Nest => {
                self.owned(b.part).into_iter().for_each(|c| self.creatures[c].nest = None);
                self.nests.del(b.part);
            }
            Kind::Structure => {}
        }
        self.bodies.del(id);
    }
    fn approach_gate(&mut self, id: usize) {
        let s = self.spec(&self.bodies[id]).clone();
        let g = &mut self.bodies[id].gate;
        // One tick more, because the next tick counts one down.
        *g = match *g {
            (0, _) => (1, s.gate_ticks as u64 + 1),
            (3, left) => (1, (s.gate_ticks as u64 + 2 - left).max(1)),
            (2, _) => (2, s.gate_hold as u64 + 1),
            g => g,
        };
    }
    fn move_body(&mut self, id: usize, pos: Pos) {
        self.bodies[id].pos = pos;
        let sight = self.d.tuning.nest_sight as u64;
        // The crate looks chunk by chunk.
        let mut near = vec![];
        for n in self.nests.ids() {
            let b = &self.bodies[self.nests[n].body];
            if self.hates(b.force, self.bodies[id].force) && d2(b.pos, pos) <= sight * sight {
                let c = chunk(b.pos);
                near.push((c.y, c.x, n));
            }
        }
        near.sort();
        let who = self.who(id);
        near.into_iter().for_each(|(_, _, n)| self.alert(n, who));
    }

    // Pollution.
    fn pollution(&mut self) {
        if self.now % 64 == 0 {
            let s = self.d.settings;
            let by = s.evolve_time * 64 + ((s.evolve_pollution as u128 * self.produced as u128) >> 32) as u64;
            self.produced = 0;
            self.evolve(1, by);
            self.evolve(2, by);
            for c in self.chunks.values_mut() {
                c.before += std::mem::take(&mut c.now);
            }
        }
        let due: Vec<Pos> =
            self.chunks.keys().copied().filter(|c| (c.x + 8 * c.y).rem_euclid(64) as u64 == self.now % 64).collect();
        for at in due {
            self.visit(at);
        }
    }
    fn evolve(&mut self, f: usize, by: u64) {
        let left = EVOLUTION_ONE - self.evolution[f];
        let square = ((left as u128 * left as u128) >> 48) as u64;
        self.evolution[f] += ((square as u128 * by as u128) >> 48) as u64;
    }
    fn visit(&mut self, at: Pos) {
        let s = self.d.settings;
        let land = self.land.land(S, at.x, at.y);
        let new = std::mem::take(&mut self.chunks.get_mut(&at).unwrap().before);
        self.produced += new;
        let mut have = self.chunks[&at].amount + new + self.passed.remove(&(self.now / 64, at)).unwrap_or(0);
        for n in self.nests.ids() {
            if chunk(self.bodies[self.nests[n].body].pos) == at {
                have -= self.absorb(n, have);
            }
        }
        if land.trees > 0 {
            have -= have.min(land.trees as u64 * land.per_tree * 64);
            if have >= s.tree_min && tree_suffers(self.now, S.0, at, land.tender) {
                have -= have.min(s.tree_restores);
                self.log.push(Effect::Trees { surface: S, cx: at.x, cy: at.y });
            }
        }
        have -= have.min(land.tiles * 64);
        if have >= s.min_to_diffuse {
            let share = part(have, s.diffusion as u64) / 4;
            if share > 0 {
                for (dx, dy) in &AROUND[..4] {
                    let to = Pos::new(at.x + dx, at.y + dy);
                    self.chunks.entry(to).or_default();
                    *self.passed.entry((self.now / 64 + 1, to)).or_default() += share;
                    have -= share;
                }
            }
        }
        self.chunks.get_mut(&at).unwrap().amount = have;
    }

    // Nests.
    fn breed(&mut self, n: usize) {
        let ne = &self.nests[n];
        let s = &self.d.nests[ne.spec];
        if ne.spawn.is_none() && self.owned(n).len() < s.capacity as usize {
            let wait = mix_range(s.cooldown[0], s.cooldown[1], self.stage(self.bodies[ne.body].force)) as u64;
            self.nests[n].spawn = Some(self.now + 1 + wait);
        }
    }
    fn absorb(&mut self, n: usize, have: u64) -> u64 {
        let ne = &self.nests[n];
        let s = &self.d.nests[ne.spec];
        let hold = s.absorb * self.d.tuning.nest_hold as u64;
        if have == 0 || ne.store >= hold {
            return 0;
        }
        let eaten = have.min(s.absorb + part(have, s.absorb_share as u64)).min(hold - ne.store);
        self.nests[n].store += eaten;
        for c in self.owned(n) {
            let cost = self.d.creatures[self.creatures[c].spec].cost;
            if self.creatures[c].state != State::Rest || cost > self.nests[n].store {
                continue;
            }
            let Some(g) = self.raid_near(n) else { break };
            self.nests[n].store -= cost;
            self.join(c, g);
        }
        eaten
    }
    fn raid_near(&mut self, n: usize) -> Option<usize> {
        let b = self.bodies[self.nests[n].body].clone();
        let raids: Vec<usize> = self
            .groups
            .ids()
            .into_iter()
            .filter(|&g| {
                let g = &self.groups[g];
                g.stage == Stage::Gather && g.goal == Goal::Raid && g.force == b.force
            })
            .collect();
        let r = self.d.tuning.gather_radius as u64;
        let near = |&&g: &&usize| {
            d2(self.groups[g].rally, b.pos) <= r * r && self.members(g).len() < self.d.settings.group_max as usize
        };
        if let Some(&g) = raids.iter().filter(near).min_by_key(|&&g| (d2(self.groups[g].rally, b.pos), g)) {
            return Some(g);
        }
        (raids.len() < self.d.settings.gathering_max as usize).then(|| self.new_group(b.force, Goal::Raid, b.pos, Pos::default(), None))
    }
    fn new_group(&mut self, force: u8, goal: Goal, rally: Pos, site: Pos, depart: Option<u64>) -> usize {
        self.groups.add(Gr {
            force,
            goal,
            stage: Stage::Gather,
            rally,
            anchor: rally,
            frac: 0,
            speed: 0,
            site,
            path: vec![],
            depart,
            started: 0,
            places: 0,
            raids: 0,
        })
    }
    fn join(&mut self, c: usize, g: usize) {
        let n = self.creatures[c].nest.take();
        if let Some(n) = n {
            self.breed(n);
        }
        let slot = self.groups[g].places;
        self.groups[g].places += 1;
        let c = &mut self.creatures[c];
        (c.group, c.slot, c.state) = (Some(g), slot, State::March);
    }
    fn alert(&mut self, n: usize, enemy: Who) {
        let now = self.turn();
        if self.nests[n].calm > now {
            return;
        }
        self.nests[n].calm = now + self.d.tuning.alert_ticks as u64;
        for c in self.owned(n) {
            if self.creatures[c].state == State::Rest {
                self.chase(c, enemy);
            }
        }
    }
    fn spawn(&mut self, n: usize, rng: &mut Rng) {
        self.nests[n].spawn = None;
        let s = self.d.nests[self.nests[n].spec].clone();
        if self.owned(n).len() >= s.capacity as usize {
            return;
        }
        let b = self.bodies[self.nests[n].body].clone();
        if let Some((_, unit)) = pick(&s.units, self.stage(b.force), rng) {
            let r = self.spec(&b).half.x + s.radius as i32;
            let side = rng.below(4);
            let k = rng.below(2 * r as u32 + 1) as i32 - r;
            let (x, y) = [(k, -r), (r, k), (k, r), (-r, k)][side as usize];
            self.add_creature(unit, b.force, Pos::new(b.pos.x + x, b.pos.y + y), Some(n));
        }
        self.breed(n);
    }
    fn next_expansion(&mut self, f: usize, rng: &mut Rng) {
        let [lo, hi] = self.d.settings.expand;
        let hi = mix_range(hi, lo, self.stage(f as u8));
        self.expand[f] = Some(self.now + 1 + (lo + rng.below(hi - lo + 1)) as u64);
    }
    fn send_settlers(&mut self, f: u8, rng: &mut Rng) {
        let ours: Vec<usize> = self.nests.ids().into_iter().filter(|&n| self.bodies[self.nests[n].body].force == f).collect();
        if ours.is_empty() {
            return;
        }
        let origin = self.bodies[self.nests[ours[rng.below(ours.len() as u32) as usize]].body].pos;
        let s = self.d.settings;
        let from = chunk(origin);
        let mut sites = vec![];
        for x in from.x - s.expand_dist[1]..=from.x + s.expand_dist[1] {
            for y in from.y - s.expand_dist[1]..=from.y + s.expand_dist[1] {
                if (x - from.x).abs() < s.expand_dist[0] && (y - from.y).abs() < s.expand_dist[0] || !self.land.can_settle(S, x, y) {
                    continue;
                }
                let (mut built, mut nests) = (vec![], vec![]);
                for id in self.bodies.ids() {
                    let b = &self.bodies[id];
                    let c = chunk(b.pos);
                    match b.kind {
                        Kind::Nest => nests.push(c),
                        Kind::Structure | Kind::Turret if b.force == 0 => built.push(c),
                        _ => {}
                    }
                }
                let mut score = 0;
                for (k, v) in [&mut built, &mut nests].into_iter().enumerate() {
                    v.sort();
                    v.dedup();
                    let far = |c: &Pos| (c.x - x).abs().max((c.y - y).abs());
                    score += v.iter().map(|c| (s.influence[k] + 1 - far(c)).max(0) as u32 * s.influence_weight[k]).sum::<u32>();
                }
                let here = Pos::new(x, y);
                if !built.contains(&here) && !nests.contains(&here) {
                    sites.push((score, here));
                }
            }
        }
        let Some(&(_, site)) = sites.iter().min() else { return };
        let size = mix_range(s.settlers[0], s.settlers[1], self.stage(f)) as usize;
        let r = self.d.tuning.gather_radius as u64;
        let far = |n: usize| d2(self.bodies[self.nests[n].body].pos, origin);
        let mut near: Vec<(u64, usize)> = ours.iter().map(|&n| (far(n), n)).filter(|n| n.0 <= r * r).collect();
        near.sort();
        let mut party: Vec<usize> = near.into_iter().flat_map(|(_, n)| self.owned(n)).collect();
        party.retain(|&c| self.creatures[c].state == State::Rest);
        party.truncate(size);
        if party.len() == size && size > 0 {
            let depart = self.now + self.d.tuning.settle_gather as u64;
            let g = self.new_group(f, Goal::Settle, origin, site, Some(depart));
            party.into_iter().for_each(|c| self.join(c, g));
        }
    }

    // Groups.
    fn step_group(&mut self, g: usize, rng: &mut Rng) {
        let all = self.members(g);
        if all.is_empty() {
            self.groups.del(g);
            return;
        }
        let (s, t) = (self.d.settings, self.d.tuning);
        let count = |f: &dyn Fn(State) -> bool| all.iter().filter(|&&c| f(self.creatures[c].state)).count();
        let idle = count(&|s| s == State::Halt);
        let gr = &mut self.groups[g];
        match gr.stage {
            Stage::Gather => {
                if gr.depart.is_none() {
                    gr.depart = Some(self.now + 1 + (s.gather[0] + rng.below(s.gather[1] - s.gather[0] + 1)) as u64);
                }
                let ready = gr.depart <= Some(self.now) || gr.goal == Goal::Raid && all.len() >= s.group_max as usize;
                if ready && self.first_to_leave() {
                    self.set_off(g, rng);
                }
            }
            Stage::Travel => {
                if gr.goal == Goal::Raid && all.len() as u64 * 65536 < gr.started as u64 * t.retreat_share as u64 {
                    if self.first_to_leave() {
                        self.go_home(g, rng);
                    }
                } else {
                    let to = centre(gr.path[0]);
                    gr.frac += gr.speed;
                    gr.anchor = towards(gr.anchor, to, gr.frac as u64 / 256);
                    gr.frac %= 256;
                    if gr.anchor == to {
                        gr.path.remove(0);
                        if gr.path.is_empty() {
                            self.arrive(g, rng);
                        }
                    }
                }
            }
            Stage::Hunt if idle == all.len() && !self.one_left => {
                self.one_left = true;
                if gr.raids < t.max_raids && all.len() >= t.regroup_min as usize {
                    self.set_off(g, rng);
                } else {
                    self.go_home(g, rng);
                }
            }
            Stage::Hunt => {}
        }
    }
    /// One group a tick may choose a way.
    fn first_to_leave(&mut self) -> bool {
        let first = !self.one_left;
        self.one_left = true;
        first
    }
    fn set_off(&mut self, g: usize, rng: &mut Rng) {
        let gr = &self.groups[g];
        let here = chunk(gr.anchor);
        let mut to = gr.site;
        if gr.goal == Goal::Raid {
            to = here;
            let amount = |p: Pos| self.chunks.get(&p).map_or(0, |c| c.amount);
            for _ in 0..self.d.tuning.climb {
                let around: Vec<Pos> = AROUND.iter().map(|d| Pos::new(to.x + d.0, to.y + d.1)).collect();
                let most = around.iter().map(|&p| amount(p)).max().unwrap();
                if most <= amount(to) {
                    break;
                }
                to = around.into_iter().find(|&p| amount(p) == most).unwrap();
            }
            if gr.stage == Stage::Hunt && to == here {
                return self.go_home(g, rng);
            }
            self.groups[g].raids += 1;
        }
        self.travel(g, to, rng);
    }
    fn go_home(&mut self, g: usize, rng: &mut Rng) {
        self.groups[g].goal = Goal::Home;
        self.travel(g, chunk(self.groups[g].rally), rng);
    }
    fn travel(&mut self, g: usize, to: Pos, rng: &mut Rng) {
        let Some(path) = self.path(chunk(self.groups[g].anchor), to) else { return self.disband(g) };
        let all = self.members(g);
        for &c in &all {
            if self.creatures[c].state == State::Halt {
                self.creatures[c].state = State::March;
            }
        }
        let gr = &mut self.groups[g];
        gr.speed = all.iter().map(|&c| self.d.creatures[self.creatures[c].spec].speed).min().unwrap();
        (gr.stage, gr.started, gr.path) = (Stage::Travel, all.len(), path);
        if gr.path.is_empty() {
            self.arrive(g, rng);
        }
    }
    /// Costs spread from the target until nothing changes any more.
    fn path(&self, from: Pos, to: Pos) -> Option<Vec<Pos>> {
        let r = self.d.tuning.path_radius;
        let inside = |p: Pos| (p.x - to.x).abs() <= r && (p.y - to.y).abs() <= r;
        let cost = |p: Pos| self.land.walk_cost(S, p.x, p.y) as u32;
        if from == to {
            return Some(vec![]);
        }
        if !inside(from) || cost(to) == 0 {
            return None;
        }
        // The price of a step, if it can be made.
        let price = |p: Pos, k: usize| {
            let (dx, dy) = AROUND[k];
            let n = Pos::new(p.x + dx, p.y + dy);
            let corners = k < 4 || cost(Pos::new(n.x, p.y)) > 0 && cost(Pos::new(p.x, n.y)) > 0;
            (inside(n) && cost(n) > 0 && corners).then(|| (n, cost(n) * if k < 4 { 10 } else { 14 }))
        };
        let mut far: BTreeMap<Pos, u32> = BTreeMap::from([(to, 0)]);
        loop {
            let mut changed = false;
            for x in to.x - r..=to.x + r {
                for y in to.y - r..=to.y + r {
                    let p = Pos::new(x, y);
                    if p == to || cost(p) == 0 && p != from {
                        continue;
                    }
                    let best = (0..8).filter_map(|k| price(p, k)).filter_map(|(n, w)| Some(far.get(&n)? + w)).min();
                    if let Some(b) = best {
                        changed |= far.insert(p, b) != Some(b);
                    }
                }
            }
            if !changed {
                break;
            }
        }
        let mut left = *far.get(&from)?;
        let (mut p, mut path) = (from, vec![]);
        while p != to {
            let (n, w) = (0..8).filter_map(|k| price(p, k)).find(|(n, w)| far.get(n).is_some_and(|f| f + w == left)).unwrap();
            path.push(n);
            (p, left) = (n, left - w);
        }
        Some(path)
    }
    fn arrive(&mut self, g: usize, rng: &mut Rng) {
        match self.groups[g].goal {
            Goal::Raid => {
                self.groups[g].stage = Stage::Hunt;
                for c in self.members(g) {
                    if self.creatures[c].state == State::March {
                        self.resume(c);
                    }
                }
            }
            Goal::Settle => {
                self.settle(g, rng);
                self.disband(g);
            }
            Goal::Home => self.disband(g),
        }
    }
    fn settle(&mut self, g: usize, rng: &mut Rng) {
        let (force, site) = (self.groups[g].force, centre(self.groups[g].site));
        for (k, c) in self.members(g).into_iter().enumerate() {
            let Some((turret, spec)) = pick(&self.d.creatures[self.creatures[c].spec].builds, self.stage(force), rng) else { continue };
            let body = if turret { self.d.turrets[spec].body } else { self.d.nests[spec].body };
            let half = self.d.bodies[body.idx()].half;
            let pos = place(site, k as u32, self.d.tuning.site_spacing);
            let taken = self.bodies.ids().into_iter().any(|id| {
                let b = &self.bodies[id];
                b.kind != Kind::Creature && box2(b.pos, self.spec(b).half, pos, half) == 0
            });
            if taken || !self.land.can_build(S, pos, half) {
                continue;
            }
            self.remove(self.creatures[c].body);
            let (kind, id) = if turret {
                let facing = rng.below(65536) as u16;
                (Kind::Turret, self.add_turret(spec, force, pos, facing, None, 0))
            } else {
                (Kind::Nest, self.add_nest(spec, force, pos, 0))
            };
            let (body, spec, force) = (BodyId(id as u32), spec as u16, ForceId(force));
            self.log.push(Effect::Founded { body, kind, spec, surface: S, pos, force });
        }
    }
    fn disband(&mut self, g: usize) {
        for c in self.members(g) {
            let pos = self.body_of(c).pos;
            let c = &mut self.creatures[c];
            (c.group, c.home) = (None, pos);
            if !matches!(c.state, State::Chase | State::Strike) {
                (c.state, c.vel) = (State::Rest, Pos::default());
            }
        }
    }

    // Creatures.
    fn chase(&mut self, c: usize, t: Who) {
        let (now, pos) = (self.turn(), self.body_of(c).pos);
        let wall = self.wall(t);
        let c = &mut self.creatures[c];
        (c.target, c.since, c.origin, c.state) = (Some(t), now, pos, State::Chase);
        c.wall.1 &= wall;
    }
    fn wall(&self, t: Who) -> bool {
        self.alive(t).is_some_and(|b| self.spec(b).class == class::BARRIER)
    }
    fn stand(&mut self, c: usize, s: State) {
        (self.creatures[c].state, self.creatures[c].vel) = (s, Pos::default());
    }
    fn attack(&mut self, c: usize, t: Who) {
        let warmup = self.d.creatures[self.creatures[c].spec].attack.warmup.max(1) as u64;
        self.creatures[c].target = Some(t);
        self.creatures[c].strike = self.creatures[c].strike.max(self.now + warmup);
        self.stand(c, State::Strike);
    }
    fn resume(&mut self, c: usize) {
        self.creatures[c].target = None;
        if let ((from, true), Some(g)) = (self.creatures[c].wall, self.creatures[c].group) {
            if self.groups[g].goal != Goal::Home {
                let mask = self.d.creatures[self.creatures[c].spec].attack.mask;
                let armed = self.nearest(c, mask & class::MILITARY, self.d.tuning.armed_near);
                let along = self.d.tuning.along_wall;
                let close = |b: &Body| box2(from, Pos::default(), b.pos, self.spec(b).half) <= (along as u64).pow(2);
                if let Some(t) = armed.or(self.nearest_of(c, class::BARRIER, 2 * along, close)) {
                    return self.chase(c, t);
                }
            }
        }
        self.creatures[c].wall.1 = false;
        match self.creatures[c].group {
            None if self.body_of(c).pos == self.creatures[c].home => self.stand(c, State::Rest),
            None => self.creatures[c].state = State::Return,
            Some(g) if self.groups[g].stage == Stage::Hunt => {
                let s = self.d.creatures[self.creatures[c].spec].clone();
                let armed = self.nearest(c, s.attack.mask & class::MILITARY, s.vision);
                match armed.or(self.nearest(c, s.attack.mask, self.d.tuning.hunt_radius)) {
                    Some(t) => self.chase(c, t),
                    None => self.stand(c, State::Halt),
                }
            }
            Some(_) => self.creatures[c].state = State::March,
        }
    }
    fn nearest(&self, c: usize, mask: u8, reach: u32) -> Option<Who> {
        self.nearest_of(c, mask, reach, |_| true)
    }
    fn nearest_of(&self, c: usize, mask: u8, reach: u32, also: impl Fn(&Body) -> bool) -> Option<Who> {
        let b = self.body_of(c);
        let far = |id: usize| box2(b.pos, self.spec(b).half, self.bodies[id].pos, self.spec(&self.bodies[id]).half);
        let ok = |&id: &usize| {
            let t = &self.bodies[id];
            self.hates(b.force, t.force) && self.spec(t).class & mask != 0 && far(id) <= reach as u64 * reach as u64 && also(t)
        };
        self.bodies.ids().into_iter().filter(ok).min_by_key(|&id| (far(id), id)).map(|id| self.who(id))
    }
    fn gap(&self, mode: u8, a: &Body, b: &Body) -> u64 {
        let zero = Pos::default();
        match mode {
            0 => d2(a.pos, b.pos),
            1 => box2(a.pos, zero, b.pos, self.spec(b).half),
            _ => box2(a.pos, self.spec(a).half, b.pos, self.spec(b).half),
        }
    }
    fn reaches(&self, c: usize, t: &Body) -> bool {
        let a = self.d.creatures[self.creatures[c].spec].attack;
        let r = (a.range as u64).max(self.d.tuning.touch as u64);
        self.gap(a.mode, self.body_of(c), t) <= r * r
    }
    fn strike(&mut self, c: usize, rng: &mut Rng) {
        let t = self.creatures[c].target.unwrap();
        let Some(b) = self.alive(t) else { return self.resume(c) };
        if !self.reaches(c, b) {
            return self.chase(c, t);
        }
        let a = self.d.creatures[self.creatures[c].spec].attack;
        let scale = ONE - a.deviation + rng.below(2 * a.deviation + 1);
        self.creatures[c].strike = self.now + part(a.cooldown, scale as u64).div_ceil(CLOCK_ONE);
        self.launch(a.shot.idx(), a.power, self.creatures[c].body, t);
    }
    fn walk(&mut self, c: usize) {
        let cr = self.creatures[c].clone();
        let b = self.body_of(c).clone();
        let s = self.d.creatures[cr.spec].clone();
        let t = self.d.tuning;
        let mut speed = s.speed;
        let to;
        match cr.state {
            State::March => {
                let g = self.groups[cr.group.unwrap()].clone();
                if g.stage == Stage::Travel && g.goal != Goal::Home && (self.now + c as u64) % t.look_ticks as u64 == 0 {
                    if let Some(w) = self.nearest(c, s.attack.mask & class::MILITARY, s.vision) {
                        return self.chase(c, w);
                    }
                }
                let cell = place(g.anchor, cr.slot, t.spacing);
                let dice = scramble(((cr.group.unwrap() as u64) << 32) + cr.slot as u64 + 1);
                let off = |v: u64| (v * (2 * t.scatter as u64 + 1) / (1 << 32)) as i32 - t.scatter;
                to = Pos::new(cell.x + off(dice % (1 << 32)), cell.y + off(dice / (1 << 32)));
                if g.stage == Stage::Gather && b.pos == to {
                    return self.stand(c, State::Halt);
                }
                if g.stage == Stage::Travel && d2(b.pos, to) > (t.lag as u64).pow(2) {
                    speed = speed * t.catch_up / 256;
                }
            }
            State::Chase => {
                let Some(o) = self.alive(cr.target.unwrap()).cloned() else { return self.resume(c) };
                if self.reaches(c, &o) {
                    return self.attack(c, cr.target.unwrap());
                }
                let hunting = cr.group.is_some_and(|g| self.groups[g].stage == Stage::Hunt);
                let long = self.now - cr.since > s.pursue_ticks as u64;
                if long && !hunting && d2(b.pos, cr.origin) > (s.pursue_dist as u64).pow(2) {
                    return self.resume(c);
                }
                let (r, h) = (scramble(c as u64), self.spec(&o).half);
                let x = (r as u32 as u64 % (2 * h.x as u64 + 1)) as i32 - h.x;
                let y = ((r >> 32) % (2 * h.y as u64 + 1)) as i32 - h.y;
                to = Pos::new(o.pos.x + x, o.pos.y + y);
            }
            State::Return => {
                if b.pos == cr.home {
                    return self.stand(c, State::Rest);
                }
                to = cr.home;
            }
            _ => return,
        }
        let sum = cr.frac + speed;
        let mut pos = towards(b.pos, to, sum as u64 / 256);
        // The tiles under a box that is smaller by the inset, and the one under
        // the middle, as far as they are new.
        let half = self.spec(&b).half;
        let lie = |p: Pos| {
            let mut at = vec![];
            let (hx, hy) = (0.max(half.x - t.inset), 0.max(half.y - t.inset));
            for y in (p.y - hy).div_euclid(256)..=(p.y + hy).div_euclid(256) {
                at.extend(((p.x - hx).div_euclid(256)..=(p.x + hx).div_euclid(256)).map(|x| (x, y)));
            }
            at
        };
        let old = lie(b.pos);
        let meets = |pos: Pos| {
            let mut met: Vec<(u64, usize)> = vec![];
            for (x, y) in lie(pos) {
                let entered = (x, y) == pos.tile() && pos.tile() != b.pos.tile();
                if old.contains(&(x, y)) && !entered {
                    continue;
                }
                let corner = Pos::from_tile(x, y);
                let far = d2(pos, Pos::new(corner.x + 128, corner.y + 128));
                // The lowest blocking body on that tile.
                let on = |&id: &usize| {
                    let o = &self.bodies[id];
                    let h = self.spec(o).half;
                    let x = o.pos.x - h.x < corner.x + 256 && o.pos.x + h.x > corner.x;
                    self.spec(o).blocks && x && o.pos.y - h.y < corner.y + 256 && o.pos.y + h.y > corner.y
                };
                if let Some(id) = self.bodies.ids().into_iter().find(on) {
                    if self.hates(b.force, self.bodies[id].force) && self.bodies[id].gate.0 != 2 {
                        met.push((far, id));
                    }
                }
            }
            met.iter().min_by_key(|m| m.0).map(|m| m.1)
        };
        // Who is met at the end of the step stops it as late as possible.
        let met = meets(pos).map(|id| self.who(id));
        if met.is_some() {
            pos = (0..sum as u64 / 256).map(|len| towards(b.pos, to, len)).take_while(|p| meets(*p).is_none()).last().unwrap_or(b.pos);
        }
        self.bodies[cr.body].pos = pos;
        let cr = &mut self.creatures[c];
        cr.frac = sum % 256;
        cr.vel = Pos::new(pos.x - b.pos.x, pos.y - b.pos.y);
        if let Some(w) = met {
            let (mut from, busy) = self.creatures[c].wall;
            if self.wall(w) && !busy && d2(from, pos) > (2 * t.along_wall as u64).pow(2) {
                from = pos;
            }
            self.creatures[c].wall = (from, self.wall(w));
            self.attack(c, w);
        }
    }

    // Turrets.
    fn armed(&self, t: usize) -> bool {
        let t = &self.turrets[t];
        t.enabled && (self.d.turrets[t.spec].supply != Supply::Rounds as u8 || t.rounds > 0)
    }
    fn may_shoot(&self, t: usize, id: usize) -> bool {
        let t = &self.turrets[t];
        let (own, b) = (&self.bodies[t.body], &self.bodies[id]);
        let a = self.d.turrets[t.spec].attack;
        let s = self.spec(b);
        self.hates(own.force, b.force)
            && a.mask & s.class != 0
            && self.gap(a.mode, own, b) <= (a.range as u64).pow(2)
            && d2(own.pos, b.pos) >= (a.min_range as u64).pow(2)
            && (a.arc == ONE || turn_between(heading(own.pos, b.pos), t.facing) <= a.arc / 2)
            && (!t.only || t.priority.contains(&s.group))
    }
    fn is_gun(&self, t: usize) -> bool {
        self.d.turrets[self.turrets[t].spec].attack.mask & class::CREATURE == 0
    }
    /// A gun leaves alone what the shells of guns in the air take off, and a twentieth more.
    fn left_to_shells(&self, i: usize, id: usize) -> bool {
        let force = self.bodies[self.turrets[i].body].force;
        let (b, spec) = (&self.bodies[id], self.spec(&self.bodies[id]));
        let (mut sum, mut any) = (0, false);
        for f in self.flying.v.iter().flatten().filter(|f| f.force == force && !self.d.shots[f.shot].homing) {
            if self.alive(f.source).is_some_and(|s| s.kind != Kind::Turret || !self.is_gun(s.part)) {
                continue;
            }
            any = true;
            for h in &self.d.shots[f.shot].hits {
                let hit = if h.radius > 0 { box2(f.to, Pos::default(), b.pos, spec.half) <= (h.radius as u64).pow(2) } else { f.target.0 == id };
                sum += if hit { through(spec, *h, f.power) } else { 0 };
            }
        }
        any && self.is_gun(i) && sum >= b.health + spec.health / 20
    }
    fn choose(&self, i: usize) -> Option<Who> {
        let t = &self.turrets[i];
        let (own, a) = (&self.bodies[t.body], self.d.turrets[t.spec].attack);
        if self.is_gun(i) {
            // Ring by ring of chunks, each row by row, the newest first.
            let key = |&id: &usize| {
                let b = &self.bodies[id];
                let rank = t.priority.iter().position(|&g| g == self.spec(b).group).unwrap_or(99);
                let (from, to) = (chunk(own.pos), chunk(b.pos));
                (rank, (to.x - from.x).abs().max((to.y - from.y).abs()), to.y, to.x, std::cmp::Reverse(id))
            };
            let free = |&id: &usize| self.may_shoot(i, id) && !self.left_to_shells(i, id);
            return self.bodies.ids().into_iter().filter(free).min_by_key(key).map(|id| self.who(id));
        }
        let score = |&id: &usize| {
            let b = &self.bodies[id];
            let s = self.spec(b);
            let rank = t.priority.iter().position(|&g| g == s.group).unwrap_or(99);
            let burning = self.patches.v.iter().flatten().any(|p| p.host == Some(self.who(id)));
            let mut v = root(d2(own.pos, b.pos)) as i64;
            v += (a.health_penalty as i128 * b.health as i128 / s.health as i128) as i64;
            v += a.turn_penalty as i64 * turn_between(t.aim, heading(own.pos, b.pos)) as i64 / 32768;
            v += if burning { a.fire_penalty as i64 } else { 0 };
            (rank, v, id)
        };
        self.bodies.ids().into_iter().filter(|&id| self.may_shoot(i, id)).min_by_key(score).map(|id| self.who(id))
    }
    fn draw(&mut self, i: usize, on: bool) {
        let t = &self.turrets[i];
        let s = self.d.turrets[t.spec];
        if s.supply == Supply::Power as u8 {
            let rate = if on { s.energy * CLOCK_ONE / s.attack.cooldown } else { 0 };
            self.log.push(Effect::Draw { turret: BodyId(t.body as u32), tag: self.bodies[t.body].tag, rate });
        }
    }
    fn turret(&mut self, i: usize, clocks: &[u64]) {
        let s = self.d.turrets[self.turrets[i].spec];
        let clock = self.turrets[i].clock.map_or(self.now * CLOCK_ONE, |c| clocks[c]);
        if self.turrets[i].engaged && self.turrets[i].ready > clock {
            return;
        }
        // Thinks again right after each shot, to turn while it reloads.
        loop {
            let t = self.turrets[i].clone();
            let armed = self.armed(i);
            let keep = armed && t.target.is_some_and(|w| self.alive(w).is_some() && self.may_shoot(i, w.0) && !self.left_to_shells(i, w.0));
            if !keep {
                let new = if armed { self.choose(i) } else { None };
                let Some(w) = new else {
                    if t.engaged {
                        self.turrets[i].engaged = false;
                        self.turrets[i].target = None;
                        self.draw(i, false);
                    }
                    return;
                };
                let aim = heading(self.bodies[t.body].pos, self.bodies[w.0].pos);
                let mut wait = if t.warm < self.now { s.prepare as u64 * CLOCK_ONE } else { 0 };
                if s.turn > 0 {
                    wait += turn_between(aim, t.aim) as u64 * CLOCK_ONE / s.turn as u64;
                }
                let u = &mut self.turrets[i];
                if wait > 0 {
                    u.ready = u.ready.max(clock + wait);
                }
                (u.target, u.aim, u.engaged) = (Some(w), aim, true);
                u.warm = u.warm.max(self.now + s.stay as u64);
                if !t.engaged {
                    self.draw(i, true);
                }
            }
            if self.turrets[i].ready > clock {
                return;
            }
            let t = self.turrets[i].clone();
            let (id, tag) = (t.body, self.bodies[t.body].tag);
            let (mut shot, mut power, mut cooldown) = (s.attack.shot, s.attack.power, s.attack.cooldown);
            if s.supply == Supply::Rounds as u8 {
                let a = self.d.ammo[t.ammo.unwrap()];
                (shot, power, cooldown) = (a.shot, part(power as u64, a.power as u64) as u32, part(cooldown, a.cooldown as u64));
                if t.rounds - 1 <= s.low && !t.asked {
                    self.log.push(Effect::NeedRounds { turret: BodyId(id as u32), tag });
                    self.turrets[i].asked = true;
                }
                self.turrets[i].rounds -= 1;
            }
            let target = t.target.unwrap();
            let aim = heading(self.bodies[id].pos, self.bodies[target.0].pos);
            let u = &mut self.turrets[i];
            (u.aim, u.warm) = (aim, self.now + s.stay as u64);
            u.ready = cooldown + if clock - u.ready < CLOCK_ONE { u.ready } else { clock };
            self.launch(shot.idx(), power, id, target);
        }
    }

    // Damage.
    fn launch(&mut self, shot: usize, power: u32, source: usize, target: Who) {
        let (b, t) = (self.bodies[source].clone(), self.bodies[target.0].clone());
        let s = self.d.shots[shot].clone();
        let source = self.who(source);
        if s.speed == 0 {
            self.log.push(Effect::Beam { shot: ShotSpecId(shot as u16), surface: S, from: b.pos, to: t.pos });
            return self.impact(shot, power, b.force, source, Some(target), b.pos, t.pos);
        }
        let ticks = |to: Pos| (root(d2(b.pos, to)) * 256).div_ceil(s.speed as u64).max(1);
        let mut to = t.pos;
        if s.lead && t.kind == Kind::Creature {
            let (v, n) = (self.creatures[t.part].vel, ticks(to) as i32);
            to = Pos::new(to.x + n * v.x, to.y + n * v.y);
        }
        self.flying.add(Fly { shot, force: b.force, source, target, from: b.pos, to, power, left: ticks(to) });
    }
    fn land(&mut self, f: Fly) {
        let there = self.alive(f.target).cloned();
        let (mut hit, mut to) = (None, f.to);
        if let Some(t) = there {
            if self.d.shots[f.shot].homing {
                (hit, to) = (Some(f.target), t.pos);
            } else if box2(f.to, Pos::default(), t.pos, self.spec(&t).half) == 0 {
                hit = Some(f.target);
            }
        }
        self.impact(f.shot, f.power, f.force, f.source, hit, f.from, to);
    }
    fn impact(&mut self, shot: usize, power: u32, force: u8, source: Who, target: Option<Who>, from: Pos, to: Pos) {
        let s = self.d.shots[shot].clone();
        for h in &s.hits {
            let victims: Vec<Who> = if s.line > 0 {
                let d = root(d2(from, to)).max(1) as i64;
                let far = |a: i32, b: i32| ((b - a) as i64 * s.line as i64 / d) as i32;
                let (dx, dy) = (far(from.x, to.x) as i128, far(from.y, to.y) as i128);
                let len2 = (dx * dx + dy * dy).max(1);
                self.victims(force, h.reckless, |b, half| {
                    let (x, y) = ((b.pos.x - from.x) as i128, (b.pos.y - from.y) as i128);
                    let (t, off) = (x * dx + y * dy, x * dy - y * dx);
                    let wide = (s.width as i32 + half.x.max(half.y)) as i128;
                    b.serial != source.1 && t >= 0 && t <= len2 && off * off <= wide * wide * len2
                })
            } else if h.radius > 0 {
                self.victims(force, h.reckless, |b, half| box2(to, Pos::default(), b.pos, half) <= (h.radius as u64).pow(2))
            } else {
                target.into_iter().collect()
            };
            for w in victims {
                self.hurt(w, *h, power, source, force);
                if s.sticker.is_some() && self.alive(w).is_some() {
                    self.lay(s.sticker.idx(), force, source, Some(w), to, power);
                }
            }
        }
        if s.patch.is_some() {
            self.lay(s.patch.idx(), force, source, None, to, power);
        }
    }
    fn victims(&self, force: u8, reckless: bool, f: impl Fn(&Body, Pos) -> bool) -> Vec<Who> {
        let hit = |&id: &usize| {
            let b = &self.bodies[id];
            (reckless || self.hates(force, b.force)) && f(b, self.spec(b).half)
        };
        self.bodies.ids().into_iter().filter(hit).map(|id| self.who(id)).collect()
    }
    fn lay(&mut self, spec: usize, force: u8, source: Who, host: Option<Who>, pos: Pos, power: u32) {
        let s = self.d.patches[spec];
        let same = |p: &&mut Pa| p.spec == spec && p.force == force && p.host == host && (host.is_some() || p.pos.tile() == pos.tile());
        if let Some(p) = self.patches.v.iter_mut().flatten().find(same) {
            (p.pulses, p.source, p.power) = (s.pulses, source, power);
            return;
        }
        self.patches.add(Pa { spec, force, source, host, pos, power, pulses: s.pulses, next: self.now + s.interval as u64 });
    }
    fn hurt(&mut self, w: Who, h: Hit, power: u32, source: Who, force: u8) {
        let Some(b) = self.alive(w).cloned() else { return };
        let amount = through(self.spec(&b), h, power);
        if amount == 0 {
            return;
        }
        let (id, tag) = (BodyId(w.0 as u32), b.tag);
        if let Some(s) = self.alive(source).cloned() {
            if s.kind == Kind::Turret && self.hates(s.force, b.force) {
                let t = &mut self.turrets[s.part];
                (t.dealt, t.kills) = (t.dealt + b.health.min(amount), t.kills + (amount >= b.health) as u32);
            }
        }
        if amount >= b.health {
            let leaves = self.spec(&b).leaves;
            self.log.push(Effect::Died { body: id, tag, kind: b.kind, surface: S, pos: b.pos, leaves, by: ForceId(force), life: 0, facing: 0 });
            self.remove(w.0);
            if b.kind == Kind::Nest {
                self.evolve(b.force as usize, self.d.settings.evolve_nest);
            }
            return;
        }
        let health = b.health - amount;
        self.bodies[w.0].health = health;
        if b.kind != Kind::Creature {
            self.log.push(Effect::Damaged { body: id, tag, health });
        }
        if self.alive(source).is_none_or(|s| !self.hates(b.force, s.force)) {
            return;
        }
        match b.kind {
            Kind::Nest => self.alert(b.part, source),
            Kind::Creature => {
                let c = self.creatures[b.part].clone();
                if matches!(c.state, State::Rest | State::Halt | State::Return) {
                    self.chase(b.part, source);
                }
                if let (State::Rest, Some(n)) = (c.state, c.nest) {
                    self.alert(n, source);
                }
            }
            _ => {}
        }
    }

    fn tick(&mut self, rng: &mut Rng, clocks: &[u64]) {
        self.now += 1;
        self.in_tick = true;
        for id in self.bodies.ids() {
            let s = self.d.bodies[self.bodies[id].spec].clone();
            let b = &mut self.bodies[id];
            b.health = (b.health + s.heal).min(s.health);
        }
        self.pollution();
        for i in self.flying.ids() {
            self.flying[i].left -= 1;
            if self.flying[i].left == 0 {
                let f = self.flying.del(i);
                self.land(f);
            }
        }
        for i in self.patches.ids() {
            if self.patches[i].next > self.now {
                continue;
            }
            let p = self.patches[i].clone();
            let s = self.d.patches[p.spec];
            let on = match p.host {
                Some(w) => vec![w],
                None => self.victims(p.force, s.hit.reckless, |b, h| box2(p.pos, Pos::default(), b.pos, h) <= (s.hit.radius as u64).pow(2)),
            };
            on.into_iter().for_each(|w| self.hurt(w, s.hit, p.power, p.source, p.force));
            if p.pulses == 1 || p.host.is_some_and(|w| self.alive(w).is_none()) {
                self.patches.del(i);
            } else {
                (self.patches[i].pulses, self.patches[i].next) = (p.pulses - 1, self.now + s.interval as u64);
            }
        }
        for t in self.gates_in_order() {
            let s = self.spec(&self.bodies[t]).clone();
            let g = &mut self.bodies[t].gate;
            if g.0 == 0 {
                continue;
            }
            g.1 -= 1;
            if g.1 == 0 {
                *g = [(0, 0), (2, s.gate_hold as u64), (3, s.gate_ticks as u64), (0, 0)][g.0 as usize];
                if g.0 > 1 {
                    let open = g.0 == 2;
                    self.log.push(Effect::Gate { body: BodyId(t as u32), tag: self.bodies[t].tag, open });
                }
            }
        }
        for n in self.nests.ids() {
            if self.nests[n].spawn.is_some_and(|t| t <= self.now) {
                self.spawn(n, rng);
            }
        }
        for f in 1..3 {
            if self.expand[f].is_some_and(|t| t <= self.now) {
                self.send_settlers(f as u8, rng);
                self.next_expansion(f, rng);
            }
        }
        self.one_left = false;
        self.groups.ids().into_iter().for_each(|g| self.step_group(g, rng));
        for c in self.creatures.ids() {
            if self.creatures.get(c).is_some_and(|c| c.state == State::Strike && c.strike <= self.now) {
                self.strike(c, rng);
            }
        }
        self.creatures.ids().into_iter().for_each(|c| self.walk(c));
        self.in_tick = false;
        for t in self.turrets.ids() {
            if self.turrets.get(t).is_some() {
                self.turret(t, clocks);
            }
        }
        // What is emitted until the next tick.
        for c in self.chunks.values_mut() {
            c.now += c.rate;
        }
    }
    /// The tests build all gates before anything is removed, by rising id.
    fn gates_in_order(&self) -> Vec<usize> {
        self.bodies.ids().into_iter().filter(|&i| self.spec(&self.bodies[i]).gate_ticks > 0).collect()
    }
}

/// Both sides, told the same things.
struct Both {
    w: World,
    r: Reference,
    dice: Rng,
    /// Rounds on their way to turrets: tick, turret.
    deliveries: Vec<(Tick, Who)>,
    seen: BTreeMap<&'static str, u64>,
}

impl Both {
    fn new(seed: u64) -> Both {
        let mut d = data();
        let mut dice = Rng::new(seed ^ 0xABCD);
        if seed % 3 == 1 {
            // Bold raiders.
            d.settings.gather = [40, 120];
            d.tuning.retreat_share = 0;
        }
        let land = Terrain(if seed % 5 == 0 { 0 } else { seed });
        let mut w = World::new(&d, seed, land);
        let mut r = Reference::new(&d, land);
        if seed % 2 == 0 {
            // The hives fight each other as well.
            w.c.set_enemies(HIVE, 1 | 4);
            w.c.set_enemies(RIVAL, 1 | 2);
            r.enemies = [6, 5, 3];
        }
        let evolved = dice.below(3) as u64 * EVOLUTION_ONE / 4;
        w.c.set_hive(HIVE, evolved);
        w.c.set_hive(RIVAL, evolved / 2);
        r.evolution = [0, evolved, evolved / 2];
        let mut b = Both { w, r, dice, deliveries: vec![], seen: BTreeMap::new() };
        b.build();
        for f in [HIVE, RIVAL] {
            let mut copy = b.w.rng.clone();
            b.w.c.start_expansion(f, &mut b.w.rng);
            b.r.next_expansion(f.idx(), &mut copy);
            assert_eq!(copy, b.w.rng);
        }
        b
    }
    fn structure(&mut self, spec: BodySpecId, p: Pos) -> usize {
        let tag = self.dice.next_u32();
        let id = self.w.c.add_structure(spec, S, US, p, tag);
        assert_eq!(self.r.add_structure(spec.idx(), 0, p, tag), id.idx());
        id.idx()
    }
    fn turret(&mut self, spec: TurretSpecId, force: ForceId, p: Pos) {
        let (facing, tag) = (self.dice.below(65536) as u16, self.dice.next_u32());
        let powered = self.r.d.turrets[spec.idx()].supply == Supply::Power as u8;
        let clock = if powered { self.dice.below(2) } else { WORLD_CLOCK };
        let id = self.w.c.add_turret(spec, S, force, p, facing, clock, tag);
        assert_eq!(self.r.add_turret(spec.idx(), force.0, p, facing, powered.then_some(clock as usize), tag), id.idx());
        if self.r.d.turrets[spec.idx()].supply == Supply::Rounds as u8 && self.dice.below(5) > 0 {
            self.load(id.idx());
        }
        if self.dice.below(4) == 0 {
            let groups = [[11, 10], [20, 12], [12, 6]][self.dice.below(3) as usize];
            let only = self.dice.below(3) == 0;
            self.w.c.set_priority(id, &groups, only);
            let t = self.r.bodies[id.idx()].part;
            (self.r.turrets[t].priority, self.r.turrets[t].only) = (groups.to_vec(), only);
        }
    }
    fn load(&mut self, id: usize) {
        let t = self.r.bodies[id].part;
        let ammo = match TurretSpecId(self.r.turrets[t].spec as u16) {
            POPPER => [PELLETS, SLUGS][self.dice.below(2) as usize],
            SPRAY => TAR,
            _ => SHELLS,
        };
        let n = 1 + self.dice.below(if ammo == TAR { 90 } else { 12 });
        self.w.c.give_rounds(BodyId(id as u32), ammo, n);
        let t = &mut self.r.turrets[t];
        t.rounds = n + if t.ammo == Some(ammo.idx()) { t.rounds } else { 0 };
        (t.ammo, t.asked) = (Some(ammo.idx()), false);
    }
    /// A base with walls and gates in the middle, nests around it.
    fn build(&mut self) {
        for i in -12..=12 {
            for (x, y) in [(i, -12), (i, 12), (-12, i), (12, i)] {
                if self.dice.below(6) > 0 {
                    let spec = if i == 0 { GATE } else { WALL };
                    self.structure(spec, Pos::new(x * 256 + 128, y * 256 + 128));
                }
            }
        }
        for i in 0..9 {
            let p = Pos::new((i % 3 - 1) * 1500 + 128, (i / 3 - 1) * 1500 + 128);
            match self.dice.below(7) {
                0 | 1 => drop(self.structure(MACHINE, p)),
                2 | 3 => self.turret(POPPER, US, p),
                4 => self.turret(SPRAY, US, p),
                5 => self.turret([LAMP, LANCE][i as usize % 2], US, p),
                _ => self.turret([LAMP, MORTAR][i as usize % 2], US, p),
            }
        }
        self.structure(PLAYER, at(3, 3));
        for _ in 0..7 {
            let (x, y) = (self.dice.below(240) as i32 - 120, self.dice.below(240) as i32 - 120);
            if x.abs().max(y.abs()) < 38 {
                continue;
            }
            let force = [HIVE, HIVE, RIVAL][self.dice.below(3) as usize];
            let (p, spec) = (at(x, y), [BURROW, WARREN][self.dice.below(2) as usize]);
            let id = self.w.c.add_nest(spec, S, force, p, 7);
            assert_eq!(self.r.add_nest(spec.idx(), force.0, p, 7), id.idx());
            let n = self.r.bodies[id.idx()].part;
            for i in 0..self.dice.below(6) as i32 {
                let (kind, p) = (self.dice.below(3) as u16, Pos::new(p.x + i * 200 - 500, p.y + 900));
                let c = self.w.c.add_creature(CreatureSpecId(kind), S, force, p, Some(id));
                assert_eq!(self.r.add_creature(kind as usize, force.0, p, Some(n)), c.idx());
            }
            if self.dice.below(3) == 0 {
                self.turret(STALK, force, Pos::new(p.x + 1700, p.y));
            }
        }
        for _ in 0..3 {
            let (x, y) = (self.dice.below(3) as i32 - 1, self.dice.below(3) as i32 - 1);
            self.emit(x, y, (1 + self.dice.clone().below(30)) as i64 * POLLUTION as i64 / 25);
        }
    }
    fn emit(&mut self, x: i32, y: i32, change: i64) {
        self.w.c.change_emission(S, x, y, change);
        let c = self.r.chunks.entry(Pos::new(x, y)).or_default();
        c.rate = c.rate.checked_add_signed(change).unwrap();
    }
    fn some_body(&mut self, ok: impl Fn(&Body) -> bool) -> Option<usize> {
        let all: Vec<usize> = self.r.bodies.ids().into_iter().filter(|&i| ok(&self.r.bodies[i])).collect();
        (!all.is_empty()).then(|| all[self.dice.below(all.len() as u32) as usize])
    }
    /// Something a player, a robot or the power grid might do.
    fn meddle(&mut self) {
        match self.dice.below(10) {
            0 => self.w.power[0] = CLOCK_ONE * self.dice.below(5) as u64 / 4,
            1 => self.w.power[1] = CLOCK_ONE - self.dice.below(1 << 20) as u64,
            2 | 3 => {
                if let Some(id) = self.some_body(|b| b.spec == PLAYER.idx()) {
                    let p = self.r.bodies[id].pos;
                    let far = if self.dice.below(6) == 0 { 60 } else { 3 } * 256;
                    let mut go = |v: i32| (v + self.dice.below(2 * far + 1) as i32 - far as i32).clamp(-30000, 30000);
                    let p = Pos::new(go(p.x), go(p.y));
                    self.w.c.move_body(BodyId(id as u32), p);
                    self.r.move_body(id, p);
                }
            }
            4 => {
                if let Some(id) = self.some_body(|b| b.spec == GATE.idx()) {
                    self.w.c.approach_gate(BodyId(id as u32));
                    self.r.approach_gate(id);
                }
            }
            5 => {
                if let Some(id) = self.some_body(|b| b.kind != Kind::Creature) {
                    let n = self.dice.below(90) as u64 * HP;
                    let left = self.w.c.repair(BodyId(id as u32), n);
                    let max = self.r.spec(&self.r.bodies[id]).health;
                    let b = &mut self.r.bodies[id];
                    b.health = (b.health + n).min(max);
                    assert_eq!(left, max - b.health);
                }
            }
            6 => {
                if let Some(id) = self.some_body(|b| b.kind == Kind::Turret && b.force == 0) {
                    let on = self.dice.below(3) > 0;
                    self.w.c.set_enabled(BodyId(id as u32), on);
                    let t = self.r.bodies[id].part;
                    self.r.turrets[t].enabled = on;
                }
            }
            7 => {
                let (x, y) = (self.dice.below(3) as i32 - 1, self.dice.below(3) as i32 - 1);
                let rate = self.r.chunks.get(&Pos::new(x, y)).map_or(0, |c| c.rate) as i64;
                let change = if self.dice.below(2) == 0 { -rate } else { self.dice.below(20) as i64 * POLLUTION as i64 / 25 };
                self.emit(x, y, change);
            }
            8 if self.dice.below(4) == 0 => {
                if let Some(id) = self.some_body(|b| b.kind != Kind::Structure || b.spec == WALL.idx()) {
                    self.w.c.remove(BodyId(id as u32));
                    self.r.remove(id);
                }
            }
            _ => {
                let p = Pos::new((self.dice.below(40) as i32 - 20) * 256 + 128, (self.dice.below(40) as i32 - 20) * 256 + 128);
                let free = |b: &Body| box2(b.pos, self.r.spec(b).half, p, Pos::new(200, 200)) > 0;
                if self.r.bodies.v.iter().flatten().all(free) {
                    match self.dice.below(3) {
                        0 => self.turret(POPPER, US, p),
                        1 => self.turret(LAMP, US, p),
                        _ => drop(self.structure(WALL, p)),
                    }
                }
            }
        }
    }

    fn tick(&mut self) {
        if self.dice.below(25) == 0 {
            self.meddle();
        }
        let now = self.r.now;
        let due: Vec<Who> = self.deliveries.iter().filter(|d| d.0 == now).map(|d| d.1).collect();
        self.deliveries.retain(|d| d.0 > now);
        for w in due {
            if self.r.alive(w).is_some() {
                self.load(w.0);
            }
        }
        let mut rng = self.w.rng.clone();
        let mut effects = self.w.tick();
        for e in &mut effects {
            // Only for show; the model does not keep them.
            if let Effect::Died { life, facing, .. } = e {
                (*life, *facing) = (0, 0);
            }
        }
        self.r.tick(&mut rng, &self.w.out.clocks);
        let expected = std::mem::take(&mut self.r.log);
        assert_eq!(effects, expected, "effects at tick {}", self.r.now);
        assert_eq!(self.w.rng, rng, "rng at tick {}", self.r.now);
        self.compare();
        for g in self.r.groups.v.iter().flatten() {
            let name = match (g.goal, g.stage) {
                (Goal::Raid, Stage::Hunt) => "hunting",
                (Goal::Home, _) => "homeward",
                (Goal::Settle, Stage::Travel) => "settling",
                _ => "raiding",
            };
            *self.seen.entry(name).or_default() += 1;
        }
        for e in effects {
            let name = match e {
                Effect::NeedRounds { turret, .. } => {
                    let wait = 1 + self.dice.below(200) as u64;
                    if self.r.bodies.get(turret.idx()).is_some() {
                        self.deliveries.push((self.r.now + wait, self.r.who(turret.idx())));
                    }
                    "rounds"
                }
                Effect::Draw { .. } => "draw",
                Effect::Damaged { .. } => "damaged",
                Effect::Died { kind: Kind::Creature, .. } => "creatures",
                Effect::Died { kind: Kind::Nest, .. } => "nests",
                Effect::Died { kind: Kind::Turret, .. } => "turrets",
                Effect::Died { .. } => "structures",
                Effect::Founded { .. } => "founded",
                Effect::Gate { .. } => "gate",
                Effect::Trees { .. } => "trees",
                Effect::Beam { .. } => "beam",
            };
            *self.seen.entry(name).or_default() += 1;
        }
    }

    fn compare(&self) {
        let (c, r, now) = (&self.w.c, &self.r, self.r.now);
        let counts = c.counts();
        assert_eq!(counts.bodies, r.bodies.ids().len());
        assert_eq!(counts.shots, r.flying.ids().len(), "projectiles at {now}");
        assert_eq!(counts.patches, r.patches.ids().len(), "patches at {now}");
        assert_eq!(counts.groups, r.groups.ids().len(), "groups at {now}");
        assert_eq!([c.evolution(HIVE), c.evolution(RIVAL)], r.evolution[1..], "evolution at {now}");
        let who = |w: Option<Who>| w.filter(|&w| r.alive(w).is_some()).map(|w| BodyId(w.0 as u32));
        for id in r.bodies.ids() {
            let (b, bid) = (&r.bodies[id], BodyId(id as u32));
            assert_eq!(c.body(bid), Some((b.pos, ForceId(b.force), b.tag)), "body {id} at {now}");
            assert_eq!(c.health(bid), b.health, "health of {id} at {now}");
            match b.kind {
                Kind::Creature => {
                    let x = &r.creatures[b.part];
                    let v = c.creature(bid).unwrap();
                    assert_eq!((v.state, v.vel, v.target), (x.state, x.vel, who(x.target)), "creature {id} at {now}");
                }
                Kind::Turret => {
                    let t = &r.turrets[b.part];
                    let v = c.turret(bid).unwrap();
                    let ready = t.engaged.then_some(t.ready);
                    let expected = (t.aim, who(t.target), t.rounds, ready, now <= t.warm);
                    assert_eq!((v.aim, v.target, v.rounds, v.ready, v.unfolded), expected, "turret {id} at {now}");
                    assert_eq!((v.kills, v.dealt), (t.kills, t.dealt), "what turret {id} did by {now}");
                }
                Kind::Nest => assert_eq!(c.nest(bid), Some((r.nests[b.part].store, r.owned(b.part).len())), "nest at {now}"),
                Kind::Structure => assert_eq!(c.gate_open(bid), b.gate.0 == 2),
            }
        }
        for (at, ch) in &r.chunks {
            assert_eq!(c.pollution(S, at.x, at.y), ch.amount, "pollution of {at:?} at {now}");
        }
        let t = c.pollution_totals();
        assert_eq!(t.emitted, t.stored + t.absorbed);
    }
}

#[test]
fn random_play_matches_the_reference() {
    let (seeds, ticks) = match std::env::var("TP_COMBAT_SEEDS") {
        Ok(n) => (n.parse().unwrap(), 6000),
        _ => (24, 2500),
    };
    let mut seen: BTreeMap<&str, u64> = BTreeMap::new();
    for seed in 0..seeds {
        let mut b = Both::new(seed);
        for t in 0..ticks {
            b.tick();
            // The rest must not notice a save and a load.
            if t % 700 == 699 {
                let again = b.w.reload();
                assert_eq!(again.hash(), b.w.hash());
                b.w = again;
            }
        }
        for (k, n) in b.seen {
            *seen.entry(k).or_default() += n;
        }
    }
    eprintln!("{seen:?}");
    assert_eq!(seen.len(), 15, "every kind of event happened: {seen:?}");
}
