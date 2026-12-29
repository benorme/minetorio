//! A reference that steps every platform, asteroid, arm and pod every tick,
//! and looks at every condition and every request each time. Written for
//! obviousness; shares only the integer logarithm and power with the crate.
#![allow(dead_code)]

#[path = "../../src/math.rs"]
mod math;

use std::collections::{BTreeMap, BTreeSet};
use tp_base::*;
use tp_space::*;

pub const T: i64 = 256 << 16;
pub const Q32: i64 = 1 << 32;

/// The world outside, as both sides see it.
#[derive(Default, Clone)]
pub struct Outside {
    pub thrust: Vec<u64>,
    /// Answers to `Cond::Circuit(handle)`.
    pub signals: Vec<bool>,
}
impl Query for Outside {
    fn thrust(&self, p: PlatformId) -> u64 {
        self.thrust[p.idx()]
    }
    fn check(&self, _: PlatformId, c: &Cond) -> bool {
        match c {
            Cond::Circuit(h) => self.signals[*h as usize],
            _ => false,
        }
    }
}

/// The caller's timers.
#[derive(Default, Clone)]
pub struct Wheel(pub BTreeMap<Tick, Vec<u32>>);
impl Wheel {
    pub fn take(&mut self, s: &mut Space) {
        for w in s.out.wakes.drain(..) {
            self.0.entry(w.at).or_default().push(w.token);
        }
    }
    pub fn fire(&mut self, now: Tick, s: &mut Space) {
        for t in self.0.remove(&now).unwrap_or_default().into_iter().rev() {
            s.on_timer(t);
        }
    }
}

/// Runs one tick and returns its effects.
pub fn step(s: &mut Space, w: &mut Wheel, rng: &mut Rng, q: &impl Query) -> Vec<Effect> {
    w.take(s);
    let now = s.now() + 1;
    w.fire(now, s);
    s.tick(now, rng, q);
    assert!(s.out.wakes.iter().all(|w| w.at > now));
    w.take(s);
    s.out.effects.drain(..).collect()
}

#[derive(Clone, Debug)]
pub struct NRock {
    pub id: u32,
    pub kind: usize,
    pub hp: u32,
    pub x: i64,
    pub y: i64,
    pub vx: i64,
    pub vy: i64,
}
#[derive(Clone)]
pub struct NCollector {
    pub spec: CollectorSpec,
    pub arms: Vec<Option<(Tick, usize)>>,
}
#[derive(Clone, Default)]
pub struct NNode {
    pub alive: bool,
    /// 0 hub, 1 silo, 2 pad.
    pub kind: u8,
    pub platform: usize,
    pub force: u8,
    pub at: Option<usize>,
    pub open: bool,
    pub gives: bool,
    pub shares: bool,
    pub since: Tick,
    pub have: BTreeMap<Key, u32>,
    pub wants: Vec<Request>,
}
#[derive(Clone)]
pub struct NPod {
    pub from: End,
    pub to: End,
    pub node: Option<usize>,
    pub arrive: Tick,
    pub tag: u32,
    pub cargo: Vec<(Key, u32)>,
}
#[derive(Clone)]
pub struct NPlatform {
    pub alive: bool,
    pub force: u8,
    pub node: usize,
    pub built: bool,
    pub paused: bool,
    pub state: State,
    pub at: Option<usize>,
    pub route: usize,
    pub forward: bool,
    pub pos: i64,
    pub speed: i64,
    pub mass: u64,
    pub records: Vec<Record>,
    pub cur: usize,
    pub standing: bool,
    pub fresh: bool,
    pub thrusting: bool,
    pub since: Tick,
    pub activity: Tick,
    pub damage: u64,
    pub trips: u32,
    pub step: u32,
    pub tiles: BTreeSet<(i32, i32)>,
    pub collectors: Vec<Option<NCollector>>,
    pub rocks: Vec<NRock>,
    pub next_id: u32,
    pub next_spawn: Tick,
    pub shot: Vec<u32>,
}

pub struct Model {
    pub now: Tick,
    pub t: Tuning,
    pub kinds: Vec<Kind>,
    pub places: Vec<LocationSpec>,
    pub routes: Vec<RouteSpec>,
    pub closed: BTreeSet<(usize, u8)>,
    pub loads: BTreeMap<u16, [u32; 2]>,
    pub platforms: Vec<NPlatform>,
    pub nodes: Vec<NNode>,
    pub pods: BTreeMap<u32, NPod>,
    pub free_pods: Vec<u32>,
    pub told: BTreeMap<(usize, u8, Key), u32>,
    pub out: Vec<Effect>,
}

impl Model {
    pub fn new(now: Tick, t: Tuning) -> Model {
        Model {
            now,
            t,
            kinds: vec![],
            places: vec![],
            routes: vec![],
            closed: Default::default(),
            loads: Default::default(),
            platforms: vec![],
            nodes: vec![],
            pods: Default::default(),
            free_pods: vec![],
            told: Default::default(),
            out: vec![],
        }
    }

    pub fn add_platform(&mut self, force: u8, at: usize, mass: u64, node: usize) {
        self.set_node(node, NNode { alive: true, platform: self.platforms.len(), force, at: Some(at), since: self.now, ..Default::default() });
        self.platforms.push(NPlatform {
            alive: true,
            force,
            node,
            built: true,
            paused: false,
            state: State::NoSchedule,
            at: Some(at),
            route: 0,
            forward: true,
            pos: 0,
            speed: 0,
            mass,
            records: vec![],
            cur: 0,
            standing: false,
            fresh: true,
            thrusting: false,
            since: self.now,
            activity: self.now,
            damage: 0,
            trips: 0,
            step: 0,
            tiles: Default::default(),
            collectors: vec![],
            rocks: vec![],
            next_id: 0,
            next_spawn: 0,
            shot: vec![],
        });
        let p = self.platforms.len() - 1;
        self.tell_properties(p, at);
    }
    pub fn set_node(&mut self, i: usize, n: NNode) {
        if self.nodes.len() <= i {
            self.nodes.resize(i + 1, NNode::default());
        }
        self.nodes[i] = n;
    }
    fn tell_properties(&mut self, p: usize, at: usize) {
        for (i, &value) in self.places[at].properties.iter().enumerate() {
            self.out.push(Effect::Property { platform: PlatformId(p as u32), index: i as u32, value });
        }
    }

    pub fn tick(&mut self, rng: &mut Rng, q: &Outside) {
        self.now += 1;
        let landing: Vec<u32> = self.pods.iter().filter(|(_, p)| p.arrive == self.now).map(|(&i, _)| i).collect();
        landing.into_iter().for_each(|i| self.land(i));
        for p in 0..self.platforms.len() {
            if self.platforms[p].alive {
                self.decide(p, q);
            }
        }
        for p in 0..self.platforms.len() {
            if self.platforms[p].alive {
                self.surroundings(p, rng, q);
            }
        }
        self.trade();
    }

    // ---- pods and trade ----

    fn land(&mut self, i: u32) {
        let pod = self.pods.remove(&i).unwrap();
        self.free_pods.push(i);
        let there = pod.node.is_none_or(|n| self.nodes[n].alive);
        self.out.push(Effect::Landed { pod: PodId(i), from: pod.from, to: pod.to, tag: pod.tag, lost: !there });
        for (key, count) in pod.cargo {
            self.out.push(Effect::Unload { pod: PodId(i), from: pod.from, to: pod.to, key, count, lost: !there });
            if let (Some(n), true) = (pod.node, there) {
                *self.nodes[n].have.entry(key).or_default() += count;
            }
        }
        if let (End::Hub(p), true) = (pod.to, there) {
            self.platforms[p.idx()].activity = self.now;
        }
    }

    pub fn start_pod(&mut self, from: End, to: End, node: Option<usize>, cargo: &[(Key, u32)], tag: u32) -> u32 {
        let ticks = match (from, to) {
            (End::Silo(_), _) => self.t.pod_up,
            (End::Hub(_), End::Hub(_)) => self.t.pod_across,
            _ => self.t.pod_down,
        };
        let next = self.pods.len() + self.free_pods.len();
        let i = self.free_pods.pop().unwrap_or(next as u32);
        self.pods.insert(i, NPod { from, to, node, arrive: self.now + ticks as u64, tag, cargo: cargo.to_vec() });
        i
    }
    pub fn inbound(&self, n: usize) -> usize {
        self.pods.values().filter(|p| p.node == Some(n)).count()
    }
    fn have(&self, n: usize, k: Key) -> u32 {
        self.nodes[n].have.get(&k).copied().unwrap_or(0)
    }
    fn local(&self, n: usize, k: Key) -> Vec<Request> {
        let node = &self.nodes[n];
        node.wants.iter().filter(|w| w.key == k && (w.from.is_none() || node.at == Some(w.from.idx()))).copied().collect()
    }
    fn wanted(&self, n: usize, k: Key) -> u32 {
        self.local(n, k).iter().map(|w| w.count).sum()
    }
    fn missing(&self, n: usize, k: Key) -> u32 {
        let coming: u32 = self.pods.values().filter(|p| p.node == Some(n)).flat_map(|p| &p.cargo).filter(|c| c.0 == k).map(|c| c.1).sum();
        self.wanted(n, k).saturating_sub(self.have(n, k) + coming)
    }

    fn trade(&mut self) {
        let forces: BTreeSet<u8> = self.nodes.iter().map(|n| n.force).collect();
        let keys: BTreeSet<Key> = self.nodes.iter().flat_map(|n| n.have.keys().copied().chain(n.wants.iter().map(|w| w.key))).chain(self.told.keys().map(|k| k.2)).collect();
        for l in 0..self.places.len() {
            for &f in &forces {
                for &k in &keys {
                    self.trade_one(l, f, k);
                }
            }
        }
    }

    fn trade_one(&mut self, l: usize, f: u8, k: Key) {
        let here = |n: &NNode| n.alive && n.at == Some(l) && n.force == f;
        let mut asking: Vec<usize> = (0..self.nodes.len()).filter(|&n| here(&self.nodes[n]) && self.nodes[n].kind != 1 && self.wanted(n, k) > 0).collect();
        asking.sort_by_key(|&n| (self.nodes[n].since, n));
        let mut short = 0;
        for d in asking {
            while self.nodes[d].open && self.missing(d, k) > 0 {
                let (missing, wants) = (self.missing(d, k), self.local(d, k));
                let min = wants.iter().map(|w| w.min).max().unwrap();
                let mut best: Option<(u32, usize)> = None;
                for s in 0..self.nodes.len() {
                    let n = &self.nodes[s];
                    if !here(n) || s == d || n.kind == 2 {
                        continue;
                    }
                    let silo = n.kind == 1;
                    let allowed = match (silo, self.nodes[d].kind) {
                        (true, 0) => n.open && wants.iter().any(|w| w.planet),
                        (false, 0) => n.shares && wants.iter().any(|w| w.platforms),
                        (false, 2) => n.gives,
                        _ => false,
                    };
                    let cap = self.loads.get(&k.item().0).map_or(0, |c| c[!silo as usize]);
                    if !allowed || cap == 0 {
                        continue;
                    }
                    let spare = if silo { self.have(s, k) } else { self.have(s, k).saturating_sub(self.wanted(s, k)) };
                    let least = if min > 0 { min.min(cap) } else if silo && self.t.full_rockets { cap } else { 1 };
                    let load = spare.min(cap).min(missing.max(least));
                    if load >= least && best.is_none_or(|b| load > b.0) {
                        best = Some((load, s));
                    }
                }
                let Some((count, s)) = best else { break };
                *self.nodes[s].have.get_mut(&k).unwrap() -= count;
                let from = if self.nodes[s].kind == 1 {
                    self.nodes[s].open = false;
                    End::Silo(SiloId(s as u32))
                } else {
                    let p = self.nodes[s].platform;
                    self.platforms[p].activity = self.now;
                    End::Hub(PlatformId(p as u32))
                };
                let to = if self.nodes[d].kind == 2 { End::Pad(PadId(d as u32)) } else { End::Hub(PlatformId(self.nodes[d].platform as u32)) };
                let pod = PodId(self.start_pod(from, to, Some(d), &[(k, count)], 0));
                self.out.push(Effect::Send { pod, from, to, key: k, count });
            }
            if self.nodes[d].kind == 0 && self.nodes[d].open && self.local(d, k).iter().any(|w| w.planet) {
                short += self.missing(d, k);
            }
        }
        if self.told.get(&(l, f, k)).copied().unwrap_or(0) != short {
            self.told.insert((l, f, k), short);
            self.out.push(Effect::Demand { location: LocationId(l as u16), force: ForceId(f), key: k, missing: short });
        }
    }

    // ---- decisions ----

    /// Distance to `goal` from every place, by relaxation.
    fn distances(&self, goal: usize, f: u8) -> Vec<Option<i128>> {
        let mut d = vec![None; self.places.len()];
        if self.closed.contains(&(goal, f)) {
            return d;
        }
        d[goal] = Some(0);
        for _ in 0..self.places.len() {
            for r in &self.routes {
                for (a, b) in [(r.from.idx(), r.to.idx()), (r.to.idx(), r.from.idx())] {
                    if let (Some(x), false) = (d[a], self.closed.contains(&(a, f))) {
                        let new = x + r.length as i128 * Q32 as i128;
                        d[b] = Some(d[b].map_or(new, |old: i128| old.min(new)));
                    }
                }
            }
        }
        d
    }
    fn route_to(&self, at: usize, goal: usize, f: u8) -> Option<usize> {
        let d = self.distances(goal, f);
        let mut best = None;
        for (i, r) in self.routes.iter().enumerate() {
            let other = if r.from.idx() == at { r.to.idx() } else if r.to.idx() == at { r.from.idx() } else { continue };
            if self.closed.contains(&(other, f)) {
                continue;
            }
            if let Some(x) = d[other] {
                let c = x + r.length as i128 * Q32 as i128;
                if best.is_none_or(|(b, _)| c < b) {
                    best = Some((c, i));
                }
            }
        }
        best.map(|b| b.1)
    }

    fn state(&mut self, p: usize, s: State) {
        if self.platforms[p].state != s {
            self.platforms[p].state = s;
            self.out.push(Effect::State { platform: PlatformId(p as u32), state: s });
        }
        let pl = &self.platforms[p];
        let gives = !pl.standing || pl.records.get(pl.cur).is_none_or(|r| r.unload);
        let n = &mut self.nodes[pl.node];
        n.gives = gives;
        n.open = pl.at.is_some() && s != State::Leaving;
    }

    fn cond(&self, p: usize, c: &Cond, q: &Outside) -> bool {
        let pl = &self.platforms[p];
        let n = &self.nodes[pl.node];
        let got = |w: &Request| self.have(pl.node, w.key);
        let here = |w: &&Request| w.from.is_none() || pl.at == Some(w.from.idx());
        match *c {
            Cond::Time(t) => self.now >= pl.since + t as u64,
            Cond::Inactivity(t) => self.now >= pl.activity + t as u64,
            Cond::Damage(d) => pl.damage >= d as u64,
            Cond::At(l) => pl.at == Some(l.idx()),
            Cond::NotAt(l) => pl.at != Some(l.idx()),
            Cond::AllRequests => !n.wants.iter().filter(here).any(|w| got(w) < w.count),
            Cond::AnyRequestZero => n.wants.iter().filter(here).any(|w| w.count > 0 && got(w) == 0),
            Cond::Request(k) => !n.wants.iter().any(|w| w.key == k && got(w) < w.count),
            _ => q.check(PlatformId(p as u32), c),
        }
    }
    fn holds(&self, p: usize, q: &Outside) -> bool {
        let wait = &self.platforms[p].records[self.platforms[p].cur].wait;
        let mut groups: Vec<Vec<&Cond>> = vec![vec![]];
        for (i, w) in wait.iter().enumerate() {
            if w.or && i > 0 {
                groups.push(vec![]);
            }
            groups.last_mut().unwrap().push(&w.cond);
        }
        groups.iter().any(|g| g.iter().all(|c| self.cond(p, c, q)))
    }

    fn restart(&mut self, p: usize) {
        let now = self.now;
        let pl = &mut self.platforms[p];
        (pl.since, pl.activity, pl.damage) = (now, now, 0);
    }

    fn decide(&mut self, p: usize, q: &Outside) {
        let pl = &mut self.platforms[p];
        pl.thrusting = false;
        if pl.paused {
            return self.state(p, State::Paused);
        }
        if pl.records.is_empty() {
            pl.standing = false;
            return self.state(p, State::NoSchedule);
        }
        let flies = pl.at.is_none() && self.places[pl.records[pl.cur].to.idx()].fly;
        if !pl.fresh && (pl.standing || flies) {
            let done = self.holds(p, q);
            let pl = &mut self.platforms[p];
            if done && (pl.records.len() > 1 || pl.records[0].temporary) {
                if pl.records[pl.cur].temporary {
                    pl.records.remove(pl.cur);
                } else {
                    pl.cur += 1;
                }
                if pl.cur >= pl.records.len() {
                    pl.cur = 0;
                }
                pl.fresh = true;
                if pl.records.is_empty() {
                    pl.standing = false;
                    return self.state(p, State::NoSchedule);
                }
            } else {
                pl.thrusting = flies;
                return self.state(p, if flies { State::OnPath } else { State::Waiting });
            }
        }
        let pl = &self.platforms[p];
        let goal = pl.records[pl.cur].to.idx();
        let Some(at) = pl.at else {
            if pl.fresh {
                let d = self.distances(goal, pl.force);
                let r = &self.routes[pl.route];
                let ahead = d[r.to.idx()].map(|x| x + (r.length as i64 * Q32 - pl.pos) as i128);
                let back = d[r.from.idx()].map(|x| x + pl.pos as i128);
                let forward = match (ahead, back) {
                    (None, None) => return self.state(p, State::NoPath),
                    (Some(a), Some(b)) if a == b => pl.forward,
                    (Some(a), Some(b)) => a < b,
                    (a, _) => a.is_some(),
                };
                let pl = &mut self.platforms[p];
                if pl.forward != forward {
                    pl.speed = 0;
                    pl.forward = forward;
                }
                pl.fresh = false;
                self.restart(p);
            }
            self.platforms[p].thrusting = true;
            return self.state(p, State::OnPath);
        };
        if at == goal {
            self.platforms[p].standing = true;
            self.platforms[p].fresh = false;
            self.restart(p);
            return self.state(p, State::Waiting);
        }
        self.platforms[p].standing = false;
        let pl = &self.platforms[p];
        let Some(route) = self.route_to(at, goal, pl.force) else { return self.state(p, State::NoPath) };
        if self.inbound(pl.node) > 0 {
            return self.state(p, State::Leaving);
        }
        if q.thrust(PlatformId(p as u32)) == 0 {
            return self.state(p, State::NoThrust);
        }
        self.enter(p, route, at, 0);
        let pl = &mut self.platforms[p];
        pl.at = None;
        pl.speed = 0;
        pl.fresh = false;
        pl.thrusting = true;
        self.nodes[pl.node].at = None;
        self.restart(p);
        self.out.push(Effect::Departed { platform: PlatformId(p as u32), from: LocationId(at as u16), route: RouteId(route as u16) });
        self.state(p, State::OnPath);
    }

    fn enter(&mut self, p: usize, route: usize, from: usize, over: i64) {
        let r = &self.routes[route];
        let end = r.length as i64 * Q32;
        let pl = &mut self.platforms[p];
        pl.route = route;
        pl.forward = r.from.idx() == from;
        pl.pos = if pl.forward { over.min(end) } else { end - over.min(end) };
        pl.step = if pl.forward { 0 } else { self.t.property_steps };
    }

    // ---- motion ----

    /// Returns how far the field moves past the platform.
    fn fly(&mut self, p: usize, q: &Outside) -> i64 {
        let id = PlatformId(p as u32);
        let pl = &self.platforms[p];
        let (from, to) = (self.routes[pl.route].from.idx(), self.routes[pl.route].to.idx());
        let length = self.routes[pl.route].length;
        let offered = if pl.thrusting { q.thrust(id) } else { 0 };
        let (m, half) = (pl.mass as i128, self.t.thrust_half_mass as i128);
        let ratio = ((pl.mass as u128) << 32) / self.t.drag_mass_unit as u128;
        let factor = ((math::pow(ratio as u64, self.t.drag_mass_exponent_q16) as u128 * self.t.drag_quadratic_q16 as u128) >> 32) as i128;
        let v = pl.speed as i128;
        let drag = ((((v * v) >> 32) * factor) >> 32) + ((v * self.t.drag_linear_q16 as i128) >> 32) + ((self.t.drag_base as i128) << 16);
        let per = m * self.t.inertia as i128;
        let push = (offered as i128 * 65536) * half / (half + m);
        let mut speed = v + (push - drag) * 65536 / per;
        let mut used = offered;
        if speed > self.t.max_speed as i128 {
            speed = self.t.max_speed as i128;
            let need = ((speed - v) * per / 65536 + drag).max(0) * (half + m) / half;
            used = ((need + 65535) / 65536).min(offered as i128) as u64;
        }
        if offered > 0 {
            self.out.push(Effect::Burn { platform: id, used, offered });
        }
        let pl = &mut self.platforms[p];
        pl.speed = speed.max(0) as i64;
        let f = pl.pos / length as i64;
        let (a, b) = (-self.places[from].pull, self.places[to].pull);
        let drift = a + ((((b - a) as i128) * f as i128) >> 32) as i64;
        let ahead = if pl.forward { pl.speed + drift } else { pl.speed - drift };
        let scroll = (((ahead as i128 * self.t.scroll_q16 as i128) >> 24) as i64).clamp(-T, T);
        let end = length as i64 * Q32;
        let pos = if pl.forward { pl.pos + ahead } else { pl.pos - ahead };
        pl.pos = pos.clamp(0, end);
        let given_up = !pl.thrusting || (offered == 0 && pl.speed == 0);
        let reached = if pos >= end && (pl.forward || given_up) {
            Some((to, from, pos - end, pl.forward))
        } else if pos <= 0 && (!pl.forward || given_up) {
            Some((from, to, -pos, !pl.forward))
        } else {
            None
        };
        let Some((end, start, over, onward)) = reached else {
            let f = pl.pos / length as i64;
            let step = ((f as i128 * self.t.property_steps as i128) >> 32) as u32;
            if step != pl.step {
                pl.step = step;
                for i in 0..self.places[from].properties.len() {
                    let (a, b) = (self.places[from].properties[i], self.places[to].properties[i]);
                    if a != b {
                        let value = a + (((b - a) as i128 * f as i128) >> 32) as i64;
                        self.out.push(Effect::Property { platform: id, index: i as u32, value });
                    }
                }
            }
            return scroll;
        };
        let _ = start;
        let goal = if pl.thrusting { pl.records.get(pl.cur).map(|r| r.to.idx()) } else { None };
        if let (Some(goal), true) = (goal, onward) {
            if goal != end {
                let force = self.platforms[p].force;
                if let Some(next) = self.route_to(end, goal, force) {
                    self.platforms[p].trips += 1;
                    self.out.push(Effect::Passed { platform: id, location: LocationId(end as u16) });
                    self.tell_properties(p, end);
                    self.enter(p, next, end, over);
                    return scroll;
                }
            }
        }
        let now = self.now;
        let pl = &mut self.platforms[p];
        pl.trips += onward as u32;
        (pl.at, pl.pos, pl.speed) = (Some(end), 0, 0);
        pl.standing = goal == Some(end) && !pl.fresh;
        pl.fresh = !pl.standing;
        (self.nodes[pl.node].at, self.nodes[pl.node].since) = (Some(end), now);
        let state = if pl.paused { State::Paused } else { State::Waiting };
        self.restart(p);
        self.out.push(Effect::Arrived { platform: id, location: LocationId(end as u16) });
        self.tell_properties(p, end);
        self.state(p, state);
        scroll
    }

    // ---- asteroids ----

    fn surroundings(&mut self, p: usize, rng: &mut Rng, q: &Outside) {
        let id = PlatformId(p as u32);
        let was_flying = self.platforms[p].at.is_none();
        let scroll = if was_flying { self.fly(p, q) } else { 0 };
        let now = self.now;
        let (kinds, t) = (&self.kinds, &self.t);
        let half = kinds.iter().map(|k| k.half as i64 * 65536).max().unwrap();
        let pl = &mut self.platforms[p];
        for (c, col) in pl.collectors.iter_mut().enumerate() {
            for a in col.iter_mut().flat_map(|c| &mut c.arms) {
                if let Some((_, kind)) = a.filter(|a| a.0 == now) {
                    self.out.push(Effect::Stored { platform: id, collector: CollectorId(c as u32), kind: KindId(kind as u16) });
                    *a = None;
                }
            }
        }
        let xs = || pl.tiles.iter().map(|t| t.0 as i64);
        let ys = || pl.tiles.iter().map(|t| t.1 as i64);
        let deck = [xs().min().unwrap_or(0) * T, ys().min().unwrap_or(0) * T, (xs().max().unwrap_or(0) + 1) * T - 1, (ys().max().unwrap_or(0) + 1) * T - 1];
        let (side, front, rear) = (t.field_side as i64 * T, t.field_ahead as i64 * T, t.field_behind as i64 * T);
        let field = [deck[0] - side, deck[1] - front, deck[2] + side, deck[3] + rear];
        let beyond = t.cull as i64 * T + half;
        let mut keep = vec![];
        for mut r in std::mem::take(&mut pl.rocks) {
            r.x += r.vx;
            r.y += r.vy + scroll;
            let pos = Pos::new((r.x >> 16) as i32, (r.y >> 16) as i32);
            let kind = KindId(r.kind as u16);
            let k = &kinds[r.kind];
            if k.health > 0 && r.hp == 0 {
                keep.push(r);
                continue;
            }
            if k.health == 0 {
                let mut best: Option<(i128, usize, usize)> = None;
                for (c, col) in pl.collectors.iter().enumerate() {
                    let Some(col) = col else { continue };
                    let Some(arm) = col.arms.iter().position(|a| a.is_none()) else { continue };
                    let (dx, dy) = ((r.x - col.spec.centre.x as i64 * 65536) as i128, (r.y - col.spec.centre.y as i64 * 65536) as i128);
                    let (d, reach) = (dx * dx + dy * dy, col.spec.reach as i128 * 65536);
                    if col.spec.accept >> r.kind & 1 != 0 && d <= reach * reach && best.is_none_or(|b| d < b.0) {
                        best = Some((d, c, arm));
                    }
                }
                if let Some((d, c, arm)) = best {
                    let col = pl.collectors[c].as_mut().unwrap();
                    let speed = col.spec.arm_speed as u128;
                    let back = now + (2 * d.isqrt() as u128).div_ceil(speed).max(1) as u64;
                    col.arms[arm] = Some((back, r.kind));
                    self.out.push(Effect::Caught { platform: id, collector: CollectorId(c as u32), arm: arm as u32, kind, pos, back });
                    continue;
                }
            }
            let h = k.half as i64 * 65536;
            let touching = pl.tiles.iter().filter(|&&(x, y)| {
                let (x, y) = (x as i64 * T, y as i64 * T);
                r.x + h >= x && r.x - h < x + T && r.y + h >= y && r.y - h < y + T
            });
            let nearest = touching.min_by_key(|&&(x, y)| {
                let (dx, dy) = (x as i64 * T + T / 2 - r.x, y as i64 * T + T / 2 - r.y);
                (dx * dx + dy * dy, y, x)
            });
            if let Some(&tile) = nearest {
                self.out.push(Effect::Impact { platform: id, kind, health: r.hp, tile, pos });
                continue;
            }
            let vy = r.vy + scroll;
            let gone = (r.x > field[2] + beyond && r.vx >= 0) || (r.x < field[0] - beyond && r.vx <= 0) || (r.y > field[3] + beyond && vy >= 0) || (r.y < field[1] - beyond && vy <= 0);
            if !gone {
                keep.push(r);
            }
        }
        pl.rocks = keep;
        for id_shot in std::mem::take(&mut pl.shot) {
            let Some(i) = pl.rocks.iter().position(|r| r.id == id_shot) else { continue };
            let r = pl.rocks.remove(i);
            let pos = Pos::new((r.x >> 16) as i32, (r.y >> 16) as i32);
            self.out.push(Effect::Broke { platform: id, kind: KindId(r.kind as u16), pos });
            for piece in &kinds[r.kind].pieces {
                let mut off = |v: i32| (v + if piece.spread > 0 { rng.below(2 * piece.spread + 1) as i32 - piece.spread as i32 } else { 0 }) as i64 * 65536;
                let (dx, dy) = (off(piece.offset.x), off(piece.offset.y));
                let push = |v: i64, d: i64| (v + ((d * t.split_push_q16 as i64) >> 16)).clamp(-T, T);
                let k = piece.kind.idx();
                pl.rocks.push(NRock { id: pl.next_id, kind: k, hp: kinds[k].health, x: r.x + dx, y: r.y + dy, vx: push(r.vx, dx), vy: push(r.vy, dy) });
                pl.next_id += 1;
            }
        }
        // Arrivals.
        let width = ((field[2] - field[0]) / T) as u128;
        let scaled = |rate: u64| (rate as u128 * width / t.spawn_width as u128 * t.spawn_scale_q16 as u128) >> 16;
        if let Some(at) = pl.at {
            let table: Vec<(usize, SpawnPoint)> = self.places[at].trickle.iter().map(|s| (s.kind.idx(), s.points[0])).collect();
            let rates: Vec<u128> = table.iter().map(|s| ((s.1.rate as u128 * t.rest_scale_q16 as u128) >> 16) * t.spawn_scale_q16 as u128 >> 16).collect();
            if !was_flying && pl.next_spawn != 0 && pl.next_spawn == now {
                Self::spawn(pl, kinds, t, rng, &table, &rates, 0, field, deck);
            }
            if was_flying || pl.next_spawn == 0 || pl.next_spawn == now {
                let total: u128 = rates.iter().sum();
                pl.next_spawn = if total == 0 { u64::MAX } else { math::gap(rng.next_u32(), total as u64).map_or(u64::MAX, |g| now + g) };
            }
        } else {
            let r = &self.routes[pl.route];
            let f = pl.pos as u64 / r.length as u64;
            let table: Vec<(usize, SpawnPoint)> = r.spawns.iter().map(|s| (s.kind.idx(), along(s, f))).collect();
            let speed = scroll.unsigned_abs() as u128;
            let rates: Vec<u128> = table.iter().map(|s| scaled(s.1.rate) * (s.1.speed as u128 + speed) / s.1.speed as u128).collect();
            let total: u128 = rates.iter().sum();
            if total > 0 {
                let more = (rng.next_u32() as u128) < total % (1 << 32);
                for _ in 0..((total >> 32) + more as u128).min(t.spawns_per_tick as u128) {
                    Self::spawn(pl, kinds, t, rng, &table, &rates, scroll, field, deck);
                }
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn spawn(pl: &mut NPlatform, kinds: &[Kind], t: &Tuning, rng: &mut Rng, table: &[(usize, SpawnPoint)], rates: &[u128], scroll: i64, b: [i64; 4], deck: [i64; 4]) {
        if pl.rocks.len() >= t.max_asteroids as usize {
            return;
        }
        let total: u128 = rates.iter().sum();
        let r = (rng.next_u32() as u128 * total) >> 32;
        let e = (0..rates.len()).find(|&e| r < rates[..=e].iter().sum()).unwrap();
        let (kind, point) = table[e];
        let mut part = |n: i64| ((rng.next_u32() as i128 * n as i128) >> 32) as i64;
        let (w, h) = (b[2] - b[0], b[3] - b[1]);
        let (x, y) = if part(point.speed as i64 + scroll.abs()) < scroll.abs() {
            (b[0] + part(w), if scroll > 0 { b[1] } else { b[3] })
        } else {
            let round = 2 * (w + h);
            let arc = ((round as i128 * point.arc as i128) >> 16) as i64;
            let s = (part(arc) - arc / 2 + w / 2 + round) % round;
            match s {
                _ if s < w => (b[0] + s, b[1]),
                _ if s < w + h => (b[2], b[1] + (s - w)),
                _ if s < 2 * w + h => (b[2] - (s - w - h), b[3]),
                _ => (b[0], b[3] - (s - 2 * w - h)),
            }
        };
        let dx = deck[0] + part(deck[2] - deck[0]) - x;
        let dy = deck[1] + part(deck[3] - deck[1]) - y;
        let len = (dx as i128 * dx as i128 + dy as i128 * dy as i128).isqrt().max(1);
        let v = |d: i64| (d as i128 * point.speed as i128 / len) as i64;
        pl.rocks.push(NRock { id: pl.next_id, kind, hp: kinds[kind].health, x, y, vx: v(dx), vy: v(dy) });
        pl.next_id += 1;
    }
}

fn along(s: &Spawn, f: u64) -> SpawnPoint {
    let p = &s.points;
    if f < p[0].at {
        return p[0];
    }
    let i = p.iter().rposition(|p| p.at <= f).unwrap();
    if i + 1 == p.len() {
        return p[i];
    }
    let (a, b) = (p[i], p[i + 1]);
    let x = ((f - a.at) as i128 * Q32 as i128) / (b.at - a.at) as i128;
    let mix = |a: u64, b: u64| (a as i128 + (((b as i128 - a as i128) * x) >> 32)) as u64;
    SpawnPoint { at: f, rate: mix(a.rate, b.rate), speed: mix(a.speed as u64, b.speed as u64) as u32, arc: mix(a.arc as u64, b.arc as u64) as u32 }
}

pub fn key(i: u16) -> Key {
    Key::new(ItemId(i), QualityId(0))
}
