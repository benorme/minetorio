//! Asteroids and collectors around one platform.
//!
//! In flight every asteroid is moved and looked at each tick. At rest nothing
//! is: asteroids move in straight lines, so the tick at which each one next
//! matters is known, and the field asks for one wake-up at the earliest. Both
//! ways apply the same test ([`Field::judge`]) at the same integer positions.

use crate::math::{cell_change, first_within, gap, lerp};
use crate::*;

record! {
    /// What an asteroid becomes when destroyed.
    #[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
    pub struct Piece {
        pub kind: KindId,
        /// From the centre, in position units.
        pub offset: Pos,
        /// Random deviation in each direction, up to this much.
        pub spread: u32,
    }
}

record! {
    /// A kind of asteroid.
    #[derive(Clone, Debug, PartialEq, Eq, Default)]
    pub struct Kind {
        /// Zero for chunks: they cannot be shot, and collectors take them.
        pub health: u32,
        /// Half edge of its box, in position units.
        pub half: u32,
        pub pieces: Vec<Piece>,
    }
}

record! {
    /// A collector on a platform.
    #[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
    pub struct CollectorSpec {
        /// Centre of the circle it reaches.
        pub centre: Pos,
        /// Position units.
        pub reach: u32,
        pub arms: u32,
        /// 1/65536 position units per tick, both ways.
        pub arm_speed: u32,
        /// One bit per [`KindId`] it takes at present. Zero when it is full,
        /// unpowered or switched off.
        pub accept: u64,
    }
}

record! {
    #[derive(Clone, Copy, Default)]
    struct Arm {
        /// Tick it returns, or zero when idle.
        back: Tick,
        kind: KindId,
    }
}

record! {
    #[derive(Clone, Default)]
    pub(crate) struct Collector {
        alive: bool,
        spec: CollectorSpec,
        arms: Vec<Arm>,
    }
}

impl Collector {
    fn takes(&self, kind: KindId) -> bool {
        self.alive && self.spec.accept >> kind.0 & 1 != 0
    }
    fn idle_arm(&self) -> Option<usize> {
        self.arms.iter().position(|a| a.back == 0)
    }
    fn centre(&self) -> (i64, i64) {
        (sub(self.spec.centre.x), sub(self.spec.centre.y))
    }
    fn reach(&self) -> i64 {
        (self.spec.reach as i64) << 16
    }
}

/// Position units to 1/65536 of them, the resolution of everything here.
#[inline]
fn sub(v: i32) -> i64 {
    (v as i64) << 16
}

record! {
    /// The tiles of a platform, one bit each over a grown rectangle.
    #[derive(Clone, Default)]
    pub(crate) struct Deck {
        x0: i32,
        y0: i32,
        w: i32,
        h: i32,
        bits: Vec<u64>,
        pub count: u32,
    }
    derived {
        /// Occupied rectangle, `[x0, y0, x1, y1]`, inclusive.
        bounds: [i32; 4],
    }
}

/// Tiles lie within this distance of the origin.
pub const DECK_LIMIT: i32 = 2048;

impl Deck {
    #[inline]
    pub fn get(&self, x: i32, y: i32) -> bool {
        let (x, y) = (x - self.x0, y - self.y0);
        if x < 0 || y < 0 || x >= self.w || y >= self.h {
            return false;
        }
        let i = y as usize * self.w as usize + x as usize;
        self.bits[i >> 6] >> (i & 63) & 1 != 0
    }

    /// Returns whether anything changed.
    fn set(&mut self, x: i32, y: i32, on: bool) -> bool {
        if self.get(x, y) == on {
            return false;
        }
        if on && (x < self.x0 || y < self.y0 || x >= self.x0 + self.w || y >= self.y0 + self.h) {
            self.grow(x, y);
        }
        let i = (y - self.y0) as usize * self.w as usize + (x - self.x0) as usize;
        self.bits[i >> 6] ^= 1 << (i & 63);
        if on {
            self.count += 1;
            let b = &mut self.bounds;
            *b = if self.count == 1 { [x, y, x, y] } else { [b[0].min(x), b[1].min(y), b[2].max(x), b[3].max(y)] };
        } else {
            self.count -= 1;
            let b = self.bounds;
            if x == b[0] || x == b[2] || y == b[1] || y == b[3] {
                self.find_bounds();
            }
        }
        true
    }

    fn grow(&mut self, x: i32, y: i32) {
        let old = self.clone();
        let (mut x0, mut y0, mut x1, mut y1) = (x, y, x + 1, y + 1);
        if old.w > 0 {
            (x0, y0) = (x0.min(old.x0), y0.min(old.y0));
            (x1, y1) = (x1.max(old.x0 + old.w), y1.max(old.y0 + old.h));
        }
        // Room for more, so that building outwards does not copy every time.
        let pad = 16 + (x1 - x0).max(y1 - y0) / 4;
        (self.x0, self.y0) = (x0 - pad, y0 - pad);
        (self.w, self.h) = (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad);
        self.bits = vec![0; (self.w as usize * self.h as usize).div_ceil(64)];
        for (tx, ty) in old.tiles() {
            let i = (ty - self.y0) as usize * self.w as usize + (tx - self.x0) as usize;
            self.bits[i >> 6] |= 1 << (i & 63);
        }
    }

    pub fn tiles(&self) -> impl Iterator<Item = (i32, i32)> + '_ {
        (0..self.h).flat_map(move |y| (0..self.w).map(move |x| (self.x0 + x, self.y0 + y))).filter(|&(x, y)| self.get(x, y))
    }

    fn find_bounds(&mut self) {
        let mut b = [i32::MAX, i32::MAX, i32::MIN, i32::MIN];
        for (x, y) in self.tiles() {
            b = [b[0].min(x), b[1].min(y), b[2].max(x), b[3].max(y)];
        }
        self.bounds = if self.count == 0 { [0; 4] } else { b };
    }

    pub fn is_sound(&self) -> bool {
        let lim = 8 * DECK_LIMIT;
        self.x0.abs() <= lim
            && self.y0.abs() <= lim
            && (0..=2 * lim).contains(&self.w)
            && (0..=2 * lim).contains(&self.h)
            && self.bits.len() == (self.w as usize * self.h as usize).div_ceil(64)
            && self.tiles().count() == self.count as usize
    }
}

/// `[x0, y0, x1, y1]` in 1/65536 position units, inclusive.
type Box4 = [i64; 4];

fn grown(b: Box4, by: i64) -> Box4 {
    [b[0] - by, b[1] - by, b[2] + by, b[3] + by]
}

record! {
    #[derive(Clone, Default)]
    pub(crate) struct Field {
        // One column per property, in order of appearance.
        id: Vec<u32>,
        kind: Vec<KindId>,
        hp: Vec<u32>,
        /// At tick `at`.
        x: Vec<i64>,
        y: Vec<i64>,
        vx: Vec<i32>,
        vy: Vec<i32>,
        /// At rest: no capture before `reach`, no impact or exit before `hit`.
        /// `hit` is zero while both are unknown.
        reach: Vec<Tick>,
        hit: Vec<Tick>,
        at: Tick,
        next_id: u32,
        /// At rest: tick of the next arrival; zero if it is still to be drawn.
        next_spawn: Tick,
        /// Tiles or collectors changed: the two columns above are void.
        stale: bool,
        /// Shot down since the last tick.
        broken: Vec<u32>,
        pub deck: Deck,
        pub collectors: Vec<Collector>,
        pub due: Tick,
        pub armed: Tick,
    }
    derived {
        /// First arm to return.
        arm_back: Tick,
        deck_box: Box4,
        spawn_box: Box4,
        cull_box: Box4,
        /// Outside of it nothing touches a tile or a collector's reach.
        near_box: Box4,
    }
}

enum Verdict {
    Stay,
    Catch(usize),
    Hit((i32, i32)),
    Gone,
}

/// What a field needs to know about the world for one step.
pub(crate) struct Env<'a> {
    pub platform: PlatformId,
    pub kinds: &'a [Kind],
    pub tuning: &'a Tuning,
    pub now: Tick,
    pub work: &'a mut Work,
    pub out: &'a mut Vec<Effect>,
    pub rates: &'a mut Vec<u64>,
}

/// How a field passes a tick.
pub(crate) enum Pass<'a> {
    /// Moving by `scroll`, with the table of the route at fraction `f`.
    Fly { scroll: i64, table: &'a [Spawn], f: u64 },
    /// The tick of arrival: the field still moves, and then comes to rest.
    Stop { scroll: i64, table: &'a [Spawn] },
    Rest { table: &'a [Spawn] },
}

impl Field {
    pub fn new(now: Tick) -> Self {
        Field { at: now, due: Tick::MAX, armed: Tick::MAX, arm_back: Tick::MAX, ..Default::default() }
    }

    // ---- edits ----

    pub fn set_tile(&mut self, x: i32, y: i32, on: bool) -> bool {
        self.deck.set(x, y, on)
    }

    pub fn add_collector(&mut self, spec: CollectorSpec) -> u32 {
        let c = Collector { alive: true, spec, arms: vec![Arm::default(); spec.arms as usize] };
        match self.collectors.iter().position(|c| !c.alive) {
            Some(i) => {
                self.collectors[i] = c;
                i as u32
            }
            None => {
                self.collectors.push(c);
                self.collectors.len() as u32 - 1
            }
        }
    }
    /// What its arms held is lost. False if there is no such collector.
    pub fn remove_collector(&mut self, i: u32) -> bool {
        let ok = self.collectors.get(i as usize).is_some_and(|c| c.alive);
        if ok {
            self.collectors[i as usize] = Collector::default();
            self.find_arm_back();
        }
        ok
    }
    pub fn set_accept(&mut self, i: u32, accept: u64) -> Option<bool> {
        let c = self.collectors.get_mut(i as usize).filter(|c| c.alive)?;
        Some(std::mem::replace(&mut c.spec.accept, accept) != accept)
    }

    /// The boxes follow the tiles and collectors.
    pub fn refresh(&mut self, t: &Tuning, half: i64) {
        let b = self.deck.bounds;
        self.deck_box = [b[0] as i64 * TILE, b[1] as i64 * TILE, (b[2] as i64 + 1) * TILE - 1, (b[3] as i64 + 1) * TILE - 1];
        let (d, m) = (self.deck_box, |tiles: u32| tiles as i64 * TILE);
        self.spawn_box = [d[0] - m(t.field_side), d[1] - m(t.field_ahead), d[2] + m(t.field_side), d[3] + m(t.field_behind)];
        self.cull_box = grown(self.spawn_box, m(t.cull) + half);
        self.near_box = grown(d, half);
        for c in self.collectors.iter().filter(|c| c.alive) {
            let ((x, y), r, n) = (c.centre(), c.reach(), &mut self.near_box);
            *n = [n[0].min(x - r), n[1].min(y - r), n[2].max(x + r), n[3].max(y + r)];
        }
    }
    pub fn after_load(&mut self, t: &Tuning, half: i64) {
        self.deck.find_bounds();
        self.find_arm_back();
        self.refresh(t, half);
    }
    fn find_arm_back(&mut self) {
        let backs = self.collectors.iter().flat_map(|c| &c.arms).map(|a| a.back).filter(|&b| b != 0);
        self.arm_back = backs.min().unwrap_or(Tick::MAX);
    }
    pub fn mark_stale(&mut self) {
        self.stale = true;
    }

    /// `x` and `y` are where it is at `now`.
    #[allow(clippy::too_many_arguments)]
    pub fn push(&mut self, kind: KindId, hp: u32, x: i64, y: i64, vx: i32, vy: i32, now: Tick) -> u32 {
        let dt = (now - self.at) as i64;
        let id = self.next_id;
        self.next_id += 1;
        self.id.push(id);
        self.kind.push(kind);
        self.hp.push(hp);
        self.x.push(x - vx as i64 * dt);
        self.y.push(y - vy as i64 * dt);
        self.vx.push(vx);
        self.vy.push(vy);
        self.reach.push(0);
        self.hit.push(0);
        id
    }

    pub fn find(&self, id: u32) -> Option<usize> {
        self.id.binary_search(&id).ok()
    }

    /// Takes health; true if that destroyed it.
    pub fn hurt(&mut self, i: usize, damage: u32) -> bool {
        if self.hp[i] == 0 {
            return false;
        }
        self.hp[i] = self.hp[i].saturating_sub(damage);
        if self.hp[i] == 0 {
            self.broken.push(self.id[i]);
        }
        self.hp[i] == 0
    }

    // ---- queries ----

    pub fn len(&self) -> usize {
        self.id.len()
    }
    fn pos(&self, i: usize, now: Tick) -> (i64, i64) {
        let dt = (now - self.at) as i64;
        (self.x[i] + self.vx[i] as i64 * dt, self.y[i] + self.vy[i] as i64 * dt)
    }
    pub fn view(&self, i: usize, kinds: &[Kind], now: Tick) -> Option<AsteroidView> {
        let (x, y) = self.pos(i, now);
        let dead = self.hp[i] == 0 && kinds[self.kind[i].idx()].health > 0;
        (!dead).then(|| AsteroidView {
            id: AsteroidId(self.id[i]),
            kind: self.kind[i],
            pos: Pos::new((x >> 16) as i32, (y >> 16) as i32),
            velocity: (self.vx[i], self.vy[i]),
            health: self.hp[i],
        })
    }
    pub fn arms(&self, c: u32) -> impl Iterator<Item = (Tick, KindId)> + '_ {
        let c = self.collectors.get(c as usize);
        c.into_iter().flat_map(|c| &c.arms).filter(|a| a.back != 0).map(|a| (a.back, a.kind))
    }

    // ---- the test ----

    /// What happens to asteroid `i` at `(x, y)`, moving at `(vx, vy)`.
    #[inline]
    fn judge(&self, i: usize, kinds: &[Kind], (x, y): (i64, i64), (vx, vy): (i64, i64)) -> Verdict {
        let n = &self.near_box;
        if x >= n[0] && x <= n[2] && y >= n[1] && y <= n[3] {
            let k = &kinds[self.kind[i].idx()];
            if k.health == 0 {
                if let Some(c) = self.catcher(self.kind[i], x, y) {
                    return Verdict::Catch(c);
                }
            } else if self.hp[i] == 0 {
                return Verdict::Stay;
            }
            if let Some(t) = self.contact(x, y, sub(k.half as i32)) {
                return Verdict::Hit(t);
            }
        }
        let c = &self.cull_box;
        let gone = (x > c[2] && vx >= 0) || (x < c[0] && vx <= 0) || (y > c[3] && vy >= 0) || (y < c[1] && vy <= 0);
        // One that was shot stays until its pieces have replaced it.
        if gone && (self.hp[i] > 0 || kinds[self.kind[i].idx()].health == 0) {
            return Verdict::Gone;
        }
        Verdict::Stay
    }

    /// The nearest collector with a free arm that reaches a chunk.
    fn catcher(&self, kind: KindId, x: i64, y: i64) -> Option<usize> {
        let mut best = None;
        for (i, c) in self.collectors.iter().enumerate() {
            if c.takes(kind) && c.idle_arm().is_some() {
                let d = distance2(c, x, y);
                if d <= c.reach() as i128 * c.reach() as i128 && best.is_none_or(|(b, _)| d < b) {
                    best = Some((d, i));
                }
            }
        }
        best.map(|(_, i)| i)
    }

    /// The tile a box touches, the one nearest to its centre.
    fn contact(&self, x: i64, y: i64, half: i64) -> Option<(i32, i32)> {
        let cell = |v: i64| v.div_euclid(TILE) as i32;
        let b = self.deck.bounds;
        let (x0, x1) = (cell(x - half).max(b[0]), cell(x + half).min(b[2]));
        let (y0, y1) = (cell(y - half).max(b[1]), cell(y + half).min(b[3]));
        let mut best = None;
        for ty in y0..=y1 {
            for tx in x0..=x1 {
                if self.deck.get(tx, ty) {
                    let (dx, dy) = (tx as i64 * TILE + TILE / 2 - x, ty as i64 * TILE + TILE / 2 - y);
                    let d = dx * dx + dy * dy;
                    if best.is_none_or(|(b, _)| d < b) {
                        best = Some((d, (tx, ty)));
                    }
                }
            }
        }
        best.map(|(_, t)| t)
    }

    // ---- at rest ----

    /// First tick from `from` on at which a free arm reaches chunk `i`.
    fn find_reach(&self, i: usize, kinds: &[Kind], from: Tick, only: Option<usize>) -> Tick {
        if kinds[self.kind[i].idx()].health > 0 {
            return Tick::MAX;
        }
        let (x, y) = self.pos(i, from);
        let mut first = Tick::MAX;
        for (j, c) in self.collectors.iter().enumerate() {
            if only.is_some_and(|o| o != j) || !c.takes(self.kind[i]) || c.idle_arm().is_none() {
                continue;
            }
            let (cx, cy) = c.centre();
            if let Some(k) = first_within((x - cx, y - cy), (self.vx[i] as i64, self.vy[i] as i64), c.reach(), 0) {
                first = first.min(from + k as Tick);
            }
        }
        first
    }

    /// First tick from `from` on at which asteroid `i` touches a tile or is out
    /// of sight. The tiles its box covers only change when one of its edges
    /// crosses a tile border, so it goes from crossing to crossing.
    fn find_hit(&self, i: usize, kinds: &[Kind], from: Tick) -> Tick {
        let (x, y) = self.pos(i, from);
        let (vx, vy) = (self.vx[i] as i64, self.vy[i] as i64);
        let c = &self.cull_box;
        let past = |p: i64, v: i64, lo: i64, hi: i64| match v {
            _ if (p > hi && v >= 0) || (p < lo && v <= 0) => 0,
            0 => i64::MAX,
            1.. => (hi - p) / v + 1,
            _ => (p - lo) / -v + 1,
        };
        let end = past(x, vx, c[0], c[2]).min(past(y, vy, c[1], c[3]));
        let half = sub(kinds[self.kind[i].idx()].half as i32);
        let mut k = 0;
        while k < end {
            let (px, py) = (x + vx * k, y + vy * k);
            if self.contact(px, py, half).is_some() {
                return from + k as Tick;
            }
            let step = [(px - half, vx), (px + half, vx), (py - half, vy), (py + half, vy)];
            let step = step.map(|(e, v)| cell_change(e, v, TILE));
            k = k.saturating_add(step[0].min(step[1]).min(step[2]).min(step[3]));
        }
        if end == i64::MAX { Tick::MAX } else { from + end as Tick }
    }

    fn foresee(&mut self, i: usize, kinds: &[Kind], from: Tick) {
        self.reach[i] = self.find_reach(i, kinds, from, None);
        self.hit[i] = self.find_hit(i, kinds, from);
    }

    /// Positions become those of tick `now`.
    pub fn settle(&mut self, now: Tick) {
        for i in 0..self.id.len() {
            (self.x[i], self.y[i]) = self.pos(i, now);
        }
        self.at = now;
    }

    /// Next tick a field at rest has something to do.
    pub fn next_event(&self) -> Tick {
        let first = |v: &[Tick]| v.iter().copied().min().unwrap_or(Tick::MAX);
        self.next_spawn.min(self.arm_back).min(first(&self.reach)).min(first(&self.hit))
    }

    // ---- one tick ----

    pub fn step(&mut self, pass: Pass<'_>, env: &mut Env<'_>, rng: &mut Rng) {
        let now = env.now;
        let (scroll, rest) = match pass {
            Pass::Fly { scroll, .. } | Pass::Stop { scroll, .. } => (scroll, false),
            Pass::Rest { .. } => (0, true),
        };
        if rest && self.stale {
            (0..self.id.len()).for_each(|i| self.foresee(i, env.kinds, now));
        }
        self.stale = false;
        if self.arm_back <= now {
            self.arms_home(rest, env);
        }
        let mut removed = false;
        if rest {
            env.work.field_events += 1;
            for i in 0..self.id.len() {
                if self.reach[i] > now && self.hit[i] > now {
                    continue;
                }
                let v = self.judge(i, env.kinds, self.pos(i, now), (self.vx[i] as i64, self.vy[i] as i64));
                match v {
                    // Someone else took the arm, or it was shot this tick.
                    Verdict::Stay => self.foresee(i, env.kinds, now + 1),
                    v => {
                        self.carry_out(i, v, env);
                        removed = true;
                    }
                }
            }
        } else {
            env.work.asteroids_moved += self.id.len() as u64;
            for (x, &v) in self.x.iter_mut().zip(&self.vx) {
                *x += v as i64;
            }
            for (y, &v) in self.y.iter_mut().zip(&self.vy) {
                *y += v as i64 + scroll;
            }
            self.at = now;
            let (n, c) = (self.near_box, self.cull_box);
            for i in 0..self.id.len() {
                let (x, y) = (self.x[i], self.y[i]);
                let near = x >= n[0] && x <= n[2] && y >= n[1] && y <= n[3];
                let seen = x >= c[0] && x <= c[2] && y >= c[1] && y <= c[3];
                if seen && !near {
                    continue;
                }
                let v = self.judge(i, env.kinds, (x, y), (self.vx[i] as i64, self.vy[i] as i64 + scroll));
                if !matches!(v, Verdict::Stay) {
                    self.carry_out(i, v, env);
                    removed = true;
                }
            }
        }
        if !self.broken.is_empty() {
            self.break_up(env, rng);
            removed = true;
        }
        if removed {
            self.sweep();
        }
        match pass {
            Pass::Fly { scroll, table, f } => return self.spawn_flying(scroll, table, f, env, rng),
            Pass::Rest { table } => self.spawn_resting(table, env, rng),
            Pass::Stop { table, .. } => {
                self.hit.fill(0);
                self.next_spawn = Self::draw_next(table, env, rng);
            }
        }
        // Those that have just come, and at a stop all of them.
        for i in 0..self.id.len() {
            if self.hit[i] == 0 {
                self.foresee(i, env.kinds, now + 1);
            }
        }
    }

    fn carry_out(&mut self, i: usize, v: Verdict, env: &mut Env<'_>) {
        let (platform, kind, now) = (env.platform, self.kind[i], env.now);
        let (x, y) = self.pos(i, now);
        let pos = Pos::new((x >> 16) as i32, (y >> 16) as i32);
        match v {
            Verdict::Catch(j) => {
                let c = &mut self.collectors[j];
                let way = distance2(c, x, y).isqrt() as u64;
                let back = now + (2 * way).div_ceil(c.spec.arm_speed as u64).max(1);
                let arm = c.idle_arm().expect("judged free");
                c.arms[arm] = Arm { back, kind };
                self.arm_back = self.arm_back.min(back);
                let collector = CollectorId(j as u32);
                env.out.push(Effect::Caught { platform, collector, arm: arm as u32, kind, pos, back });
            }
            Verdict::Hit(tile) => env.out.push(Effect::Impact { platform, kind, health: self.hp[i], tile, pos }),
            Verdict::Gone | Verdict::Stay => {}
        }
        self.kind[i] = KindId::NONE;
    }

    /// Drops what `carry_out` and `break_up` marked, keeping the order.
    fn sweep(&mut self) {
        let mut n = 0;
        for i in 0..self.id.len() {
            if self.kind[i].is_none() {
                continue;
            }
            if n != i {
                macro_rules! shift { ($($c:ident)*) => { $(self.$c[n] = self.$c[i];)* } }
                shift!(id kind hp x y vx vy reach hit);
            }
            n += 1;
        }
        macro_rules! cut { ($($c:ident)*) => { $(self.$c.truncate(n);)* } }
        cut!(id kind hp x y vx vy reach hit);
    }

    fn arms_home(&mut self, rest: bool, env: &mut Env<'_>) {
        let now = env.now;
        for j in 0..self.collectors.len() {
            let was_busy = self.collectors[j].idle_arm().is_none();
            let mut freed = false;
            for a in self.collectors[j].arms.iter_mut().filter(|a| a.back != 0 && a.back <= now) {
                env.out.push(Effect::Stored { platform: env.platform, collector: CollectorId(j as u32), kind: a.kind });
                *a = Arm::default();
                freed = true;
            }
            if rest && was_busy && freed {
                for i in 0..self.id.len() {
                    self.reach[i] = self.reach[i].min(self.find_reach(i, env.kinds, now, Some(j)));
                }
            }
        }
        self.find_arm_back();
    }

    fn break_up(&mut self, env: &mut Env<'_>, rng: &mut Rng) {
        for b in 0..self.broken.len() {
            let Some(i) = self.find(self.broken[b]) else { continue };
            let (x, y) = self.pos(i, env.now);
            let (kind, vx, vy) = (self.kind[i], self.vx[i], self.vy[i]);
            let pos = Pos::new((x >> 16) as i32, (y >> 16) as i32);
            env.out.push(Effect::Broke { platform: env.platform, kind, pos });
            for p in &env.kinds[kind.idx()].pieces {
                let mut off = |v: i32| match p.spread {
                    0 => sub(v),
                    s => sub(v + rng.below(2 * s + 1) as i32 - s as i32),
                };
                let (dx, dy) = (off(p.offset.x), off(p.offset.y));
                let push = |v: i32, d: i64| {
                    let v = v as i64 + ((d * env.tuning.split_push_q16 as i64) >> 16);
                    v.clamp(-TILE, TILE) as i32
                };
                let hp = env.kinds[p.kind.idx()].health;
                self.push(p.kind, hp, x + dx, y + dy, push(vx, dx), push(vy, dy), env.now);
            }
            self.kind[i] = KindId::NONE;
        }
        self.broken.clear();
    }

    // ---- arrivals ----

    /// The rate at a location.
    fn resting(rate: u64, t: &Tuning) -> u64 {
        ((rate as u128 * t.rest_scale_q16 as u128 >> 16) * t.spawn_scale_q16 as u128 >> 16).min(1 << 40) as u64
    }
    /// The rate for the present width of the field.
    fn scaled(&self, rate: u64, t: &Tuning) -> u64 {
        let width = ((self.spawn_box[2] - self.spawn_box[0]) / TILE) as u128;
        let r = rate as u128 * width / t.spawn_width.max(1) as u128 * t.spawn_scale_q16 as u128;
        (r >> 16).min(1 << 40) as u64
    }

    fn draw_next(table: &[Spawn], env: &Env<'_>, rng: &mut Rng) -> Tick {
        let total: u64 = table.iter().map(|s| Self::resting(s.at(0).rate, env.tuning)).sum();
        if total == 0 {
            return Tick::MAX;
        }
        gap(rng.next_u32(), total).map_or(Tick::MAX, |g| env.now + g)
    }

    fn spawn_resting(&mut self, table: &[Spawn], env: &mut Env<'_>, rng: &mut Rng) {
        if self.next_spawn > env.now {
            return;
        }
        if self.next_spawn != 0 {
            env.rates.clear();
            env.rates.extend(table.iter().map(|s| Self::resting(s.at(0).rate, env.tuning)));
            self.spawn_one(0, table, 0, env, rng);
        }
        self.next_spawn = Self::draw_next(table, env, rng);
    }

    fn spawn_flying(&mut self, scroll: i64, table: &[Spawn], f: u64, env: &mut Env<'_>, rng: &mut Rng) {
        env.rates.clear();
        for s in table {
            let p = s.at(f);
            // The faster the platform, the more of them it meets.
            let met = p.speed as u128 + scroll.unsigned_abs() as u128;
            env.rates.push((self.scaled(p.rate, env.tuning) as u128 * met / p.speed as u128).min(1 << 48) as u64);
        }
        let total: u64 = env.rates.iter().sum();
        if total == 0 {
            return;
        }
        let n = (total >> 32) + (rng.next_u32() < total as u32) as u64;
        for _ in 0..n.min(env.tuning.spawns_per_tick as u64) {
            self.spawn_one(scroll, table, f, env, rng);
        }
    }

    /// `env.rates` holds the weight of each entry of `table`.
    fn spawn_one(&mut self, scroll: i64, table: &[Spawn], f: u64, env: &mut Env<'_>, rng: &mut Rng) {
        if self.id.len() >= env.tuning.max_asteroids as usize {
            return;
        }
        let total: u64 = env.rates.iter().sum();
        if total == 0 {
            return;
        }
        let mut r = ((rng.next_u32() as u128 * total as u128) >> 32) as u64;
        let mut e = 0;
        while r >= env.rates[e] {
            r -= env.rates[e];
            e += 1;
        }
        let p = table[e].at(f);
        let b = self.spawn_box;
        let (w, h) = (b[2] - b[0], b[3] - b[1]);
        let mut part = |of: i64| ((rng.next_u32() as u128 * of as u128) >> 32) as i64;
        let ahead = scroll.abs();
        let (x, y) = if part(p.speed as i64 + ahead) < ahead {
            (b[0] + part(w), if scroll > 0 { b[1] } else { b[3] })
        } else {
            let arc = lerp(0, 2 * (w + h), (p.arc as u64) << 16);
            border(b, (part(arc) - arc / 2 + w / 2).rem_euclid(2 * (w + h)))
        };
        let d = self.deck_box;
        let (dx, dy) = (d[0] + part(d[2] - d[0]) - x, d[1] + part(d[3] - d[1]) - y);
        let len = ((dx as i128 * dx as i128 + dy as i128 * dy as i128).isqrt() as i64).max(1);
        let along = |v: i64| (v as i128 * p.speed as i128 / len as i128) as i32;
        let kind = table[e].kind;
        self.push(kind, env.kinds[kind.idx()].health, x, y, along(dx), along(dy), env.now);
    }

    pub fn is_sound(&self, kinds: usize, now: Tick) -> bool {
        let n = self.id.len();
        let pos = |v: &i64| v.abs() < 1 << 60;
        let speed = |v: &i32| (*v as i64).abs() <= TILE;
        [self.kind.len(), self.hp.len(), self.x.len(), self.y.len(), self.vx.len(), self.vy.len(), self.reach.len(), self.hit.len()] == [n; 8]
            && self.id.windows(2).all(|w| w[0] < w[1])
            && self.id.last().is_none_or(|&i| i < self.next_id)
            && self.kind.iter().all(|k| k.idx() < kinds)
            && self.x.iter().chain(&self.y).all(pos)
            && self.vx.iter().chain(&self.vy).all(speed)
            && self.at <= now
            && self.deck.is_sound()
            && self.collectors.iter().all(|c| {
                c.arms.len() == c.spec.arms as usize && spec_is_sound(&c.spec) | !c.alive && c.arms.iter().all(|a| a.back == 0 || a.kind.idx() < kinds)
            })
    }
}

pub(crate) fn spec_is_sound(c: &CollectorSpec) -> bool {
    let lim = 2 * DECK_LIMIT * FX;
    c.centre.x.abs() <= lim && c.centre.y.abs() <= lim && c.reach <= 256 * FX as u32 && c.arm_speed > 0 && c.arms <= 1024
}

/// The point `s` along the border, clockwise from the corner on the left ahead.
fn border(b: Box4, s: i64) -> (i64, i64) {
    let (w, h) = (b[2] - b[0], b[3] - b[1]);
    if s < w {
        (b[0] + s, b[1])
    } else if s < w + h {
        (b[2], b[1] + s - w)
    } else if s < 2 * w + h {
        (b[2] - (s - w - h), b[3])
    } else {
        (b[0], b[3] - (s - 2 * w - h))
    }
}

fn distance2(c: &Collector, x: i64, y: i64) -> i128 {
    let (cx, cy) = c.centre();
    let (dx, dy) = ((x - cx) as i128, (y - cy) as i128);
    dx * dx + dy * dy
}
