//! Random scenarios against the reference in `common`, tick by tick.

mod common;
use common::*;
use tp_base::*;
use tp_space::*;

const ITEMS: u32 = 4;
const PLACES: u32 = 5;

struct Pair {
    s: Space,
    m: Model,
    wheel: Wheel,
    q: Outside,
    /// Decides what happens; `rng` belongs to the simulation.
    dice: Rng,
    rng: [Rng; 2],
    collectors: Vec<Vec<CollectorId>>,
    silos: Vec<SiloId>,
    pads: Vec<PadId>,
    seen: [u64; 8],
}

fn point(d: &mut Rng, at: u64) -> SpawnPoint {
    let speed = 200_000 + d.below(400_000);
    SpawnPoint { at, rate: [0, 20_000_000, 90_000_000, 5_000_000][d.below(4) as usize], speed, arc: [0, 20_000, 65_536][d.below(3) as usize] }
}

impl Pair {
    fn new(seed: u64) -> Pair {
        let mut d = Rng::new(seed);
        let t = Tuning {
            drag_mass_exponent_q16: [0, 1 << 15, 52_000, 1 << 16][d.below(4) as usize],
            drag_quadratic_q16: 1 << 20,
            drag_base: 3000,
            max_speed: [6 << 32, 1 << 32][d.below(2) as usize],
            property_steps: 9,
            scroll_q16: 4000 + d.below(9000),
            field_ahead: 20,
            field_side: 9 + d.below(8),
            field_behind: 12,
            cull: 3,
            spawn_width: 30,
            rest_scale_q16: 40_000 + d.below(100_000),
            max_asteroids: 60,
            split_push_q16: 700,
            pod_up: 90,
            pod_down: 40,
            pod_across: 25,
            full_rockets: d.below(2) == 0,
            ..Default::default()
        };
        let start = d.below(1000) as u64;
        let (mut s, mut m) = (Space::new(start), Model::new(start, t));
        s.set_tuning(t);
        let piece = |k: u16, x: i32, spread| Piece { kind: KindId(k), offset: Pos::new(x, -60), spread };
        for k in [
            Kind { health: 0, half: 0, pieces: vec![] },
            Kind { health: 0, half: 40, pieces: vec![] },
            Kind { health: 30, half: 128, pieces: vec![piece(0, -50, 20), piece(1, 50, 20)] },
            Kind { health: 90, half: 400, pieces: vec![piece(2, -300, 60), piece(2, 0, 0), piece(2, 300, 60)] },
        ] {
            s.add_kind(k.clone()).unwrap();
            m.kinds.push(k);
        }
        for l in 0..PLACES {
            let trickle = (0..4).filter(|_| d.below(3) > 0).collect::<Vec<u16>>();
            let trickle = trickle.into_iter().map(|k| Spawn { kind: KindId(k), points: vec![point(&mut d, 0)] }).collect();
            let spec = LocationSpec {
                pull: [Q32 / 6, Q32 / 10, -Q32 / 8][d.below(3) as usize],
                properties: vec![300 + 77 * l as i64, 5, -40 * l as i64],
                trickle,
                fly: l == 4,
            };
            s.add_location(spec.clone()).unwrap();
            m.places.push(spec);
        }
        // A ring with a chord, and a dead end.
        for (a, b) in [(0u16, 1u16), (1, 2), (3, 2), (3, 0), (2, 4), (0, 2)] {
            let spawns = (0..4u16).map(|k| Spawn { kind: KindId(k), points: vec![point(&mut d, 1 << 29), point(&mut d, 1 << 31), point(&mut d, 7 << 29)] });
            let spawns = spawns.collect();
            let r = RouteSpec { from: LocationId(a), to: LocationId(b), length: 150 + d.below(500), spawns };
            s.add_route(r.clone()).unwrap();
            m.routes.push(r);
        }
        for i in 0..ITEMS as u16 {
            let l = [[50, 80], [20, 30], [100, 0], [0, 60]][i as usize];
            s.set_item_loads(ItemId(i), l[0], l[1]);
            m.loads.insert(i, l);
        }
        let q = Outside { thrust: vec![], signals: vec![false; 3] };
        let mut p = Pair { s, m, wheel: Wheel::default(), q, rng: [Rng::new(seed ^ 77), Rng::new(seed ^ 77)], dice: d, collectors: vec![], silos: vec![], pads: vec![], seen: [0; 8] };
        for _ in 0..3 {
            p.add_platform();
        }
        for l in 0..PLACES as u16 {
            for _ in 0..p.dice.below(4) {
                let id = p.s.add_silo(LocationId(l), ForceId(0), 0).unwrap();
                p.m.set_node(id.idx(), NNode { alive: true, kind: 1, at: Some(l as usize), since: p.m.now, ..Default::default() });
                p.silos.push(id);
            }
            if p.dice.below(3) > 0 {
                let id = p.s.add_pad(LocationId(l), ForceId(0), 0).unwrap();
                p.m.set_node(id.idx(), NNode { alive: true, kind: 2, open: true, at: Some(l as usize), since: p.m.now, ..Default::default() });
                p.pads.push(id);
            }
        }
        p
    }

    fn add_platform(&mut self) {
        let d = &mut self.dice;
        let at = d.below(PLACES) as usize;
        let force = (d.below(5) == 0) as u8;
        let mass = 20_000 + d.below(300_000) as u64;
        let spec = PlatformSpec { force: ForceId(force), surface: SurfaceId(9), tag: 1, stage: Stage::Built, place: Place::At(LocationId(at as u16)), mass, paused: false };
        let before = self.s.platforms().count();
        let id = self.s.add_platform(spec).unwrap();
        assert_eq!(self.s.platforms().count(), before + 1);
        // Nothing is removed in these runs, so nodes are numbered in order.
        let node = self.m.nodes.len();
        self.m.add_platform(force, at, mass, node);
        self.q.thrust.push(20_000);
        self.collectors.push(vec![]);
        let w = 3 + self.dice.below(5) as i32;
        for y in 0..w {
            for x in 0..w {
                if self.dice.below(6) > 0 {
                    self.tile(id.idx(), x - 2, y - 2, true);
                }
            }
        }
        self.schedule(id.idx());
    }
    fn tile(&mut self, p: usize, x: i32, y: i32, on: bool) {
        self.s.set_tile(PlatformId(p as u32), x, y, on).unwrap();
        let t = &mut self.m.platforms[p].tiles;
        if on { t.insert((x, y)) } else { t.remove(&(x, y)) };
    }

    fn schedule(&mut self, p: usize) {
        let d = &mut self.dice;
        let mut records = vec![];
        for _ in 0..d.below(5) {
            let mut wait = vec![];
            for _ in 0..d.below(4) {
                let cond = match d.below(10) {
                    0..=2 => Cond::Time(d.below(300)),
                    3 => Cond::Inactivity(d.below(200)),
                    4 => Cond::Damage(1 + d.below(200)),
                    5 => Cond::AllRequests,
                    6 => Cond::AnyRequestZero,
                    7 => Cond::Request(key(d.below(ITEMS) as u16)),
                    8 => Cond::Circuit(d.below(3)),
                    _ => [Cond::At(LocationId(1)), Cond::NotAt(LocationId(2))][d.below(2) as usize],
                };
                wait.push(Wait { or: d.below(2) == 0, cond });
            }
            let r = Record::new(LocationId(d.below(PLACES) as u16), &wait);
            records.push(Record { temporary: d.below(5) == 0, unload: d.below(4) > 0, ..r });
        }
        let cur = if records.is_empty() { 0 } else { d.below(records.len() as u32) };
        self.s.set_schedule(PlatformId(p as u32), Schedule { records: records.clone(), interrupts: vec![] }, cur).unwrap();
        let pl = &mut self.m.platforms[p];
        (pl.records, pl.cur) = (records, cur as usize);
        pl.standing = pl.standing && pl.records.get(pl.cur).is_some_and(|r| Some(r.to.idx()) == pl.at);
        pl.fresh = !pl.standing;
    }

    fn touch_all(&mut self) {
        for p in 0..self.m.platforms.len() {
            if self.m.platforms[p].alive {
                self.s.touch(PlatformId(p as u32), false).unwrap();
            }
        }
    }

    fn requests(&mut self, planet: bool) -> Vec<Request> {
        let d = &mut self.dice;
        (0..d.below(4))
            .map(|_| Request {
                key: key(d.below(ITEMS) as u16),
                count: d.below(200),
                min: [0, 0, 5, 40][d.below(4) as usize],
                from: if planet && d.below(2) == 0 { LocationId(d.below(PLACES) as u16) } else { LocationId::NONE },
                planet: planet && d.below(5) > 0,
                platforms: planet && d.below(3) == 0,
            })
            .collect()
    }

    /// One random thing happens.
    fn act(&mut self) {
        let alive: Vec<usize> = (0..self.m.platforms.len()).filter(|&p| self.m.platforms[p].alive).collect();
        let p = alive[self.dice.below(alive.len() as u32) as usize];
        let id = PlatformId(p as u32);
        let d = &mut self.dice;
        match d.below(28) {
            0 | 1 => {
                self.q.thrust[p] = [0, 4000, 30_000, 200_000][d.below(4) as usize];
                self.s.touch(id, false).unwrap();
            }
            2 => {
                let h = d.below(3) as usize;
                self.q.signals[h] ^= true;
                self.touch_all();
            }
            3 => {
                let n = d.below(90);
                self.s.damaged(id, n).unwrap();
                self.m.platforms[p].damage += n as u64;
            }
            4 => {
                self.s.touch(id, true).unwrap();
                self.m.platforms[p].activity = self.m.now;
            }
            5..=7 => {
                let (k, n) = (key(d.below(ITEMS) as u16), d.below(300));
                let have = self.m.nodes[self.m.platforms[p].node].have.entry(k).or_default();
                assert_eq!(*have, self.s.hub_stock(id, k));
                if *have != n {
                    self.m.platforms[p].activity = self.m.now;
                }
                *have = n;
                self.s.set_hub_stock(id, k, n).unwrap();
            }
            8 => {
                let r = self.requests(true);
                self.s.set_requests(id, &r).unwrap();
                self.m.nodes[self.m.platforms[p].node].wants = r;
            }
            9..=11 if !self.silos.is_empty() => {
                let s = self.silos[d.below(self.silos.len() as u32) as usize];
                let (k, n) = (key(d.below(ITEMS) as u16), d.below(150));
                self.s.set_silo_stock(s, k, n).unwrap();
                self.m.nodes[s.idx()].have.insert(k, n);
            }
            12 | 13 if !self.silos.is_empty() => {
                let s = self.silos[d.below(self.silos.len() as u32) as usize];
                let on = d.below(5) > 0;
                self.s.set_silo_ready(s, on).unwrap();
                self.m.nodes[s.idx()].open = on;
            }
            14 if !self.pads.is_empty() => {
                let s = self.pads[d.below(self.pads.len() as u32) as usize];
                let r = self.requests(false);
                self.s.set_pad_requests(s, &r).unwrap();
                self.m.nodes[s.idx()].wants = r;
            }
            15 if !self.pads.is_empty() => {
                let s = self.pads[d.below(self.pads.len() as u32) as usize];
                let (k, n) = (key(d.below(ITEMS) as u16), d.below(150));
                self.s.set_pad_stock(s, k, n).unwrap();
                self.m.nodes[s.idx()].have.insert(k, n);
            }
            16 => {
                let on = d.below(3) == 0;
                self.s.set_paused(id, on).unwrap();
                self.m.platforms[p].paused = on;
            }
            17 => {
                if d.below(3) == 0 {
                    self.schedule(p);
                } else if !self.m.platforms[p].records.is_empty() {
                    let r = d.below(self.m.platforms[p].records.len() as u32);
                    self.s.go_to(id, r).unwrap();
                    let pl = &mut self.m.platforms[p];
                    (pl.cur, pl.standing, pl.fresh) = (r as usize, false, true);
                }
            }
            18 | 19 => {
                let (x, y, on) = (d.below(12) as i32 - 5, d.below(12) as i32 - 5, d.below(3) > 0);
                self.tile(p, x, y, on);
            }
            20 if self.m.platforms[p].collectors.iter().flatten().count() < 4 => {
                let spec = CollectorSpec {
                    centre: Pos::new(d.below(3000) as i32 - 1500, d.below(3000) as i32 - 1500),
                    reach: d.below(1800),
                    arms: d.below(4),
                    arm_speed: 500_000 + d.below(3_000_000),
                    accept: d.below(4) as u64,
                };
                let c = self.s.add_collector(id, spec).unwrap();
                let pl = &mut self.m.platforms[p];
                if pl.collectors.len() <= c.idx() {
                    pl.collectors.resize(c.idx() + 1, None);
                }
                pl.collectors[c.idx()] = Some(NCollector { spec, arms: vec![None; spec.arms as usize] });
            }
            21 => {
                let live: Vec<usize> = (0..self.m.platforms[p].collectors.len()).filter(|&c| self.m.platforms[p].collectors[c].is_some()).collect();
                if live.is_empty() {
                    return;
                }
                let c = live[d.below(live.len() as u32) as usize];
                if d.below(4) == 0 {
                    self.s.remove_collector(id, CollectorId(c as u32)).unwrap();
                    self.m.platforms[p].collectors[c] = None;
                } else {
                    let a = d.below(4) as u64;
                    self.s.set_collector_accept(id, CollectorId(c as u32), a).unwrap();
                    self.m.platforms[p].collectors[c].as_mut().unwrap().spec.accept = a;
                }
            }
            22 | 23 => {
                for _ in 0..3 {
                    let rocks = &mut self.m.platforms[p].rocks;
                    if rocks.is_empty() {
                        return;
                    }
                    let n = d.below(60);
                    let i = d.below(rocks.len() as u32) as usize;
                    let r = &mut rocks[i];
                    let broke = r.hp > 0 && r.hp <= n;
                    r.hp = r.hp.saturating_sub(n);
                    assert_eq!(self.s.hit_asteroid(id, AsteroidId(r.id), n), Ok(broke));
                    if broke {
                        let i = r.id;
                        self.m.platforms[p].shot.push(i);
                    }
                }
            }
            24 => {
                let k = d.below(4) as usize;
                let hp = self.m.kinds[k].health;
                let pos = Pos::new(d.below(16_000) as i32 - 8000, d.below(16_000) as i32 - 8000);
                let mut v = || d.below(1_600_000) as i32 - 800_000;
                let v = (v(), v());
                let a = self.s.add_asteroid(id, KindId(k as u16), pos, v, hp).unwrap();
                let pl = &mut self.m.platforms[p];
                assert_eq!(a.0, pl.next_id);
                pl.next_id += 1;
                pl.rocks.push(NRock { id: a.0, kind: k, hp, x: (pos.x as i64) << 16, y: (pos.y as i64) << 16, vx: v.0 as i64, vy: v.1 as i64 });
            }
            25 => {
                let (l, f, open) = (d.below(PLACES), d.below(2) as u8, d.below(4) > 0);
                self.s.set_location_open(LocationId(l as u16), ForceId(f), open).unwrap();
                if open { self.m.closed.remove(&(l as usize, f)) } else { self.m.closed.insert((l as usize, f)) };
            }
            26 => {
                let mass = 20_000 + d.below(300_000) as u64;
                self.s.set_mass(id, mass).unwrap();
                self.m.platforms[p].mass = mass;
                let on = d.below(2) == 0;
                self.s.set_sharing(id, on).unwrap();
                self.m.nodes[self.m.platforms[p].node].shares = on;
            }
            27 => self.by_hand(p),
            _ => {}
        }
    }

    /// Launches and drops the caller asks for.
    fn by_hand(&mut self, p: usize) {
        let d = &mut self.dice;
        let id = PlatformId(p as u32);
        let cargo = [(key(d.below(2) as u16), 1 + d.below(50)), (key(2 + d.below(2) as u16), 1 + d.below(50))];
        let node = self.m.platforms[p].node;
        let at = self.m.platforms[p].at;
        if d.below(2) == 0 && !self.silos.is_empty() {
            let s = self.silos[d.below(self.silos.len() as u32) as usize];
            let ok = at.is_some() && at == self.m.nodes[s.idx()].at && self.m.nodes[node].open;
            let got = self.s.launch(s, id, &cargo, 5);
            assert_eq!(got.is_ok(), ok);
            if let Ok(pod) = got {
                self.m.nodes[s.idx()].open = false;
                assert_eq!(pod.0, self.m.start_pod(End::Silo(s), End::Hub(id), Some(node), &cargo, 5));
            }
        } else {
            let (to, n, ok) = match self.pads.is_empty() || d.below(3) == 0 {
                true => {
                    let l = d.below(PLACES) as u16;
                    (End::Ground { location: LocationId(l), pos: Pos::new(3, 4) }, None, at == Some(l as usize))
                }
                false => {
                    let x = self.pads[d.below(self.pads.len() as u32) as usize];
                    (End::Pad(x), Some(x.idx()), at.is_some() && at == self.m.nodes[x.idx()].at)
                }
            };
            let got = self.s.drop_from(id, to, &cargo, 6);
            assert_eq!(got.is_ok(), ok);
            if let Ok(pod) = got {
                self.m.platforms[p].activity = self.m.now;
                assert_eq!(pod.0, self.m.start_pod(End::Hub(id), to, n, &cargo, 6));
            }
        }
    }

    fn compare(&mut self, what: &str) {
        for (i, n) in self.m.platforms.iter().enumerate() {
            let id = PlatformId(i as u32);
            let Some(v) = self.s.platform(id) else {
                assert!(!n.alive, "{what}");
                continue;
            };
            let place = match n.at {
                Some(l) => Place::At(LocationId(l as u16)),
                None => Place::On { route: RouteId(n.route as u16), pos: n.pos, speed: n.speed, forward: n.forward },
            };
            assert_eq!((v.place, v.state, v.current as usize), (place, n.state, n.cur), "{what}: platform {i}");
            assert_eq!((v.since, v.activity, v.damage, v.trips), (n.since, n.activity, n.damage, n.trips), "{what}: platform {i}");
            assert_eq!(v.inbound as usize, self.m.inbound(n.node), "{what}");
            let mine: Vec<_> = self.s.asteroids(id).collect();
            let dead = |r: &&NRock| r.hp > 0 || self.m.kinds[r.kind].health == 0;
            let theirs: Vec<_> = n.rocks.iter().filter(dead).map(|r| AsteroidView {
                id: AsteroidId(r.id),
                kind: KindId(r.kind as u16),
                pos: Pos::new((r.x >> 16) as i32, (r.y >> 16) as i32),
                velocity: (r.vx as i32, r.vy as i32),
                health: r.hp,
            }).collect();
            assert_eq!(mine, theirs, "{what}: platform {i}");
        }
        let mine: Vec<_> = self.s.pods().map(|p| (p.id.0, p.from, p.to, p.arrive, p.tag, self.s.pod_cargo(p.id).to_vec())).collect();
        let theirs: Vec<_> = self.m.pods.iter().map(|(&i, p)| (i, p.from, p.to, p.arrive, p.tag, p.cargo.clone())).collect();
        assert_eq!(mine, theirs, "{what}");
        assert_eq!(self.rng[0], self.rng[1], "{what}: same draws");
    }

    fn tick(&mut self, what: &str) {
        let early: Vec<Effect> = self.s.out.effects.drain(..).collect();
        assert_eq!(early, std::mem::take(&mut self.m.out), "{what}");
        let mine = step(&mut self.s, &mut self.wheel, &mut self.rng[0], &self.q);
        self.m.tick(&mut self.rng[1], &self.q);
        let theirs = std::mem::take(&mut self.m.out);
        assert_eq!(mine, theirs, "{what}");
        for e in mine {
            let i = match e {
                Effect::Arrived { .. } => 0,
                Effect::Passed { .. } => 1,
                Effect::Caught { .. } => 2,
                Effect::Impact { .. } => 3,
                Effect::Broke { .. } => 4,
                Effect::Send { to: End::Hub(_), .. } => 5,
                Effect::Send { .. } => 6,
                Effect::Demand { .. } => 7,
                _ => continue,
            };
            self.seen[i] += 1;
        }
    }
}

fn hash(s: &Space) -> u64 {
    let mut h = Hasher64::default();
    s.state_hash(&mut h);
    h.finish()
}

#[test]
fn equals_the_reference() {
    let mut seen = [0; 8];
    for seed in 0..60 {
        let mut p = Pair::new(seed);
        for n in 0..2500 {
            let what = format!("seed {seed} tick {n}");
            for _ in 0..[0, 0, 1, 0, 3, 0, 0, 1][p.dice.below(8) as usize] {
                p.act();
            }
            if n == 700 {
                p.add_platform();
            }
            p.tick(&what);
            p.compare(&what);
            if n % 500 == 250 {
                // Go on from a copy, with the same timers.
                let mut w = Writer::default();
                p.s.save(&mut w);
                let mut r = Reader::new(&w.buf);
                let back = Space::load(&mut r).unwrap();
                assert!(r.is_done());
                assert_eq!(hash(&back), hash(&p.s), "{what}");
                p.s = back;
            }
        }
        seen.iter_mut().zip(p.seen).for_each(|(a, b)| *a += b);
    }
    eprintln!("arrived, passed, caught, impact, broke, up, down, demand: {seen:?}");
    assert!(seen.iter().all(|&n| n > 100), "{seen:?}");
}

/// Two runs with the same inputs, one of which is saved and loaded over and
/// over, agree in every bit.
#[test]
fn replay_and_round_trip() {
    for seed in 100..110 {
        let (mut a, mut b) = (Pair::new(seed), Pair::new(seed));
        for n in 0..3000 {
            if a.dice.below(3) == 0 {
                a.act();
            }
            if b.dice.below(3) == 0 {
                b.act();
            }
            step(&mut a.s, &mut a.wheel, &mut a.rng[0], &a.q);
            step(&mut b.s, &mut b.wheel, &mut b.rng[0], &b.q);
            // The reference only serves as the record of what exists here.
            a.m.tick(&mut a.rng[1], &a.q);
            b.m.tick(&mut b.rng[1], &b.q);
            if n % 97 == 0 {
                let mut w = Writer::default();
                b.s.save(&mut w);
                b.s = Space::load(&mut Reader::new(&w.buf)).unwrap();
            }
            assert_eq!(hash(&a.s), hash(&b.s), "seed {seed} tick {n}");
        }
        let save = |s: &Space| {
            let mut w = Writer::default();
            s.save(&mut w);
            w.buf
        };
        assert_eq!(save(&a.s), save(&b.s));
    }
}

/// Damaged snapshots are refused or harmless, never a panic while loading.
#[test]
fn damaged_snapshots() {
    let mut p = Pair::new(5);
    for _ in 0..800 {
        p.act();
        p.tick("warm up");
    }
    p.s.out.effects.clear();
    p.wheel.take(&mut p.s);
    let mut w = Writer::default();
    p.s.save(&mut w);
    let mut d = Rng::new(1);
    for n in 0..4000 {
        let mut bad = w.buf.clone();
        if n % 4 == 0 {
            bad.truncate(d.below(bad.len() as u32) as usize);
            assert!(Space::load(&mut Reader::new(&bad)).is_err());
        } else {
            let i = d.below(bad.len() as u32) as usize;
            bad[i] ^= 1 << d.below(8);
            let _ = Space::load(&mut Reader::new(&bad));
        }
    }
}
