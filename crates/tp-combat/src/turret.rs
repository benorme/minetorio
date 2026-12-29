//! Turrets. A turret without a target sleeps until a moving enemy could be in
//! range; one with a target sleeps until its next shot is due on its clock.

use crate::*;

/// Never looks by itself.
const NEVER: u64 = u64::MAX;

/// Guns send another shell unless those in the air take off a twentieth of its
/// full health more than a target has left.
const SURE: u64 = 20;

/// Artillery: it has no eyes for creatures, only for what stands.
fn is_gun(a: &Attack) -> bool {
    a.mask & class::CREATURE == 0
}

impl Combat {
    /// `facing` is the direction it was built in (65536 per turn). `clock`
    /// names the clock its rate of fire follows, or [`WORLD_CLOCK`].
    #[allow(clippy::too_many_arguments)]
    pub fn add_turret(
        &mut self,
        spec: TurretSpecId,
        surface: SurfaceId,
        force: ForceId,
        pos: Pos,
        facing: u16,
        clock: u32,
        tag: u32,
    ) -> BodyId {
        BodyId(self.new_turret(spec, surface.0, force.0, pos, facing, clock, tag))
    }
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_turret(&mut self, spec: TurretSpecId, surface: u16, force: u8, pos: Pos, facing: u16, clock: u32, tag: u32) -> u32 {
        let t = self.turrets.add(Turret {
            body: NIL,
            spec,
            clock,
            enabled: true,
            facing,
            aim: facing,
            ammo: AmmoSpecId::NONE,
            rounds: 0,
            asked: false,
            engaged: false,
            target: Ref::NONE,
            ready: 0,
            look: NEVER,
            warm: 0,
            priority: vec![],
            only_priority: false,
            kills: 0,
            dealt: 0,
        });
        let id = self.add_body(Kind::Turret, self.turret_specs[spec.idx()].body, surface, force, pos, tag, t);
        self.turrets[t].body = id;
        self.cover(t, true);
        self.look_soon(t);
        self.stir(id);
        id
    }
    pub(crate) fn drop_turret(&mut self, t: u32) {
        self.cover(t, false);
        self.turrets.remove(t);
    }

    /// The chunks a target's centre can be in: inclusive, from and to.
    fn covered(&self, t: u32) -> (Pos, Pos) {
        let t = &self.turrets[t];
        let half = self.body_spec(&self.bodies[t.body]).half;
        let reach = self.range_of(t) as i32 + half.x.max(half.y) + self.max_half;
        let r = Rect::around(self.bodies[t.body].pos, reach);
        (chunk_of(r.min), chunk_of(r.max))
    }
    /// Enters the turret into, or takes it off, the lists of those chunks.
    pub(crate) fn cover(&mut self, t: u32, on: bool) {
        let (min, max) = self.covered(t);
        let b = self.bodies[self.turrets[t].body];
        let mask = self.turret_specs[self.turrets[t].spec.idx()].attack.mask;
        let entry = Cover { turret: t, force: b.force, mask };
        for y in min.y..=max.y {
            for x in min.x..=max.x {
                let c = self.chunk(b.surface, Pos::new(x, y));
                let list = &mut self.chunks[c as usize].cover;
                // By turret, whenever each of them came: a loaded world builds
                // these lists anew, and wake-ups go out in their order.
                match (list.binary_search_by_key(&t, |e| e.turret), on) {
                    (Err(at), true) => list.insert(at, entry),
                    (Ok(at), false) => {
                        list.remove(at);
                    }
                    _ => {}
                }
            }
        }
    }

    /// Its range with the bonus of its force.
    fn range_of(&self, t: &Turret) -> u32 {
        let bonus = self.forces[self.bodies[t.body].force as usize].range.get(t.spec.idx()).copied().unwrap_or(0);
        q16(self.turret_specs[t.spec.idx()].attack.range as u64, ONE as u64 + bonus as u64) as u32
    }

    fn turret_mut(&mut self, id: BodyId) -> (u32, &mut Turret) {
        let b = &self.bodies[id.0];
        assert!(b.kind == Kind::Turret as u8);
        (b.part, &mut self.turrets[b.part])
    }
    /// Gives a turret `rounds` more shots. Another kind of ammunition replaces
    /// what is left.
    pub fn give_rounds(&mut self, id: BodyId, ammo: AmmoSpecId, rounds: u32) {
        assert!(ammo.idx() < self.ammo_specs.len());
        let (i, t) = self.turret_mut(id);
        t.rounds = if t.ammo == ammo { t.rounds + rounds } else { rounds };
        t.ammo = ammo;
        t.asked = false;
        self.look_soon(i);
    }
    /// It was turned: its arc is around another direction now.
    pub fn set_facing(&mut self, id: BodyId, facing: u16) {
        let (i, t) = self.turret_mut(id);
        t.facing = facing;
        self.look_soon(i);
    }
    /// For imports: where it points.
    pub fn set_aim(&mut self, id: BodyId, aim: u16) {
        self.turret_mut(id).1.aim = aim;
    }
    /// The chunks a target of a turret can be in: from and to, inclusive.
    pub fn turret_reach(&self, id: BodyId) -> (Pos, Pos) {
        self.covered(self.bodies[id.0].part)
    }
    /// Allowed to shoot, for circuit conditions.
    pub fn set_enabled(&mut self, id: BodyId, on: bool) {
        let (i, t) = self.turret_mut(id);
        t.enabled = on;
        self.look_soon(i);
    }
    /// Body groups to shoot at first, best first; `only` spares all others.
    pub fn set_priority(&mut self, id: BodyId, groups: &[u16], only: bool) {
        let (i, t) = self.turret_mut(id);
        t.priority.clear();
        t.priority.extend_from_slice(groups);
        t.only_priority = only;
        self.look_soon(i);
    }
    /// The turret now follows another clock whose value is ahead by `ahead`, or
    /// its clock was set forward by that.
    pub fn set_clock(&mut self, id: BodyId, clock: u32, ahead: i64) {
        let (i, t) = self.turret_mut(id);
        t.clock = clock;
        t.ready = t.ready.saturating_add_signed(ahead);
        if t.engaged {
            self.await_ready(i);
        } else {
            self.look_soon(i);
        }
    }

    /// Looks for a target in the next turret stage, unless it has one.
    pub(crate) fn look_soon(&mut self, t: u32) {
        let now = self.turn();
        let tur = &mut self.turrets[t];
        if !tur.engaged && tur.look > now {
            tur.look = now;
            self.looks.push(t);
        }
    }

    /// A body appeared, set off, or entered another chunk: tells the turrets
    /// that could reach it.
    pub(crate) fn stir(&mut self, id: u32) {
        let b = self.bodies[id];
        let Some(c) = self.find_chunk(b.surface, chunk_of(b.pos)) else { return };
        let class = self.body_spec(&b).class;
        let node = *self.index.node(id);
        for k in 0..self.chunks[c as usize].cover.len() {
            let e = self.chunks[c as usize].cover[k];
            if e.mask & class == 0 || !self.hostile(e.force, b.force) {
                continue;
            }
            let t = &self.turrets[e.turret];
            if t.engaged || t.look <= self.turn() || !self.armed(t) {
                continue;
            }
            let Some(n) = self.steps_away(t, &node) else { continue };
            // Its first step is in this tick.
            let at = self.turn() + n.saturating_sub(1);
            self.look_at(e.turret, at);
        }
    }
    fn look_at(&mut self, t: u32, at: Tick) {
        let tur = &mut self.turrets[t];
        if at >= tur.look {
            return;
        }
        tur.look = at;
        if at <= self.turn() {
            self.looks.push(t);
        } else {
            self.wake(at, T_TURRET, t);
        }
    }
    /// The least number of steps after which a body could be in range: `None`
    /// if it stands still out of range.
    fn steps_away(&self, t: &Turret, n: &Node) -> Option<u64> {
        let b = &self.bodies[t.body];
        let range = self.range_of(t);
        let gap = gap2(b.pos, self.body_spec(b).half, n.pos, n.half);
        if gap <= sq(range) {
            // In range as far as the boxes tell.
            return Some(1);
        }
        if n.pace == 0 {
            return None;
        }
        Some(((isqrt(gap) - range) as u64).div_ceil(n.pace as u64).max(1))
    }

    fn armed(&self, t: &Turret) -> bool {
        t.enabled && (self.turret_specs[t.spec.idx()].supply != Supply::Rounds as u8 || t.rounds > 0)
    }

    pub(crate) fn turret_stage(&mut self, clocks: &[u64]) {
        if self.looks.is_empty() {
            return;
        }
        let mut list = std::mem::take(&mut self.looks);
        list.sort_unstable();
        list.dedup();
        for &t in &list {
            let Some(tur) = self.turrets.get(t) else { continue };
            let clock = self.clock(tur.clock, clocks);
            let due = if tur.engaged { clock.is_some_and(|c| c >= tur.ready) } else { tur.look <= self.now };
            if due {
                self.work.turrets_run += 1;
                self.run_turret(t, clock);
            }
        }
        list.clear();
        // Shots may have set creatures moving, which are looked at next tick.
        list.append(&mut self.looks);
        self.looks = list;
    }
    /// For the end of an import, when all turrets are new: those that would find
    /// nothing in the first tick go to sleep now.
    pub(crate) fn settle_turrets(&mut self, clocks: &[u64]) {
        let mut list = std::mem::take(&mut self.looks);
        list.sort_unstable();
        list.dedup();
        list.retain(|&i| {
            let Some(t) = self.turrets.get(i).filter(|t| !t.engaged) else { return true };
            let ready = self.armed(t) && self.clock(t.clock, clocks).is_some();
            if ready && self.pick(t, &self.turret_specs[t.spec.idx()].attack, &[]).is_some() {
                return true;
            }
            let look = if ready { self.next_look(t) } else { NEVER };
            let busy = look <= self.turn();
            if !busy {
                self.disengage(i, look);
            }
            busy
        });
        list.append(&mut self.looks);
        self.looks = list;
    }
    fn clock(&self, clock: u32, clocks: &[u64]) -> Option<u64> {
        match clock {
            WORLD_CLOCK => Some(self.now * CLOCK_ONE),
            c => clocks.get(c as usize).copied(),
        }
    }

    /// `clock` is `None` for a turret without power: it finds nothing to do.
    fn run_turret(&mut self, i: u32, clock: Option<u64>) {
        let spec = self.turret_specs[self.turrets[i].spec.idx()];
        loop {
            let t = &self.turrets[i];
            let Some(now) = clock.filter(|_| self.armed(t)) else {
                self.disengage(i, NEVER);
                return;
            };
            let falling = self.falling(t, &spec.attack);
            let kept = t.engaged
                && self.deref(t.target).is_some_and(|b| self.eligible(t, &spec.attack, b) && !self.doomed(&falling, t.target.id));
            if !kept {
                let Some(target) = self.pick(t, &spec.attack, &falling) else {
                    let look = if falling.is_empty() { self.next_look(t) } else { self.next_healed(t, &spec.attack, &falling) };
                    self.disengage(i, look);
                    return;
                };
                let aim = heading(self.bodies[t.body].pos, self.bodies[target.id].pos);
                let mut wait = if self.now > t.warm { spec.prepare as u64 * CLOCK_ONE } else { 0 };
                if spec.turn > 0 {
                    wait += turn_between(t.aim, aim) as u64 * CLOCK_ONE / spec.turn as u64;
                }
                let warm = self.now + spec.stay as u64;
                let t = &mut self.turrets[i];
                t.ready = t.ready.max(if wait > 0 { now + wait } else { 0 });
                (t.target, t.aim, t.warm) = (target, aim, t.warm.max(warm));
                if !std::mem::replace(&mut t.engaged, true) {
                    self.draw(i, true);
                }
            }
            if self.turrets[i].ready > now {
                self.await_ready(i);
                return;
            }
            self.shoot(i, &spec, now);
        }
    }

    fn shoot(&mut self, i: u32, spec: &TurretSpec, now: u64) {
        let t = &self.turrets[i];
        let b = self.bodies[t.body];
        let target = t.target;
        let a = &spec.attack;
        let (mut category, mut shot, mut power, mut cooldown) = (a.category, a.shot, a.power as u64, a.cooldown);
        if spec.supply == Supply::Rounds as u8 {
            let ammo = &self.ammo_specs[t.ammo.idx()];
            (category, shot) = (ammo.category, ammo.shot);
            power = q16(power, ammo.power as u64);
            cooldown = q16(cooldown, ammo.cooldown as u64);
        }
        let f = &self.forces[b.force as usize];
        let bonus = |v: &Vec<u32>, i: usize| ONE as u64 + v.get(i).copied().unwrap_or(0) as u64;
        power = q16(q16(power, bonus(&f.damage, category as usize)), bonus(&f.turret, t.spec.idx()));
        cooldown = mul_shift(cooldown, 1 << 16, 0) / bonus(&f.speed, category as usize);

        let aim = heading(b.pos, self.bodies[target.id].pos);
        let warm = self.now + spec.stay as u64;
        let t = &mut self.turrets[i];
        // Overshoot carries over from one shot to the next, but not a rest.
        let base = if now - t.ready < CLOCK_ONE { t.ready } else { now };
        // At most 64 shots per tick.
        t.ready = base + cooldown.max(CLOCK_ONE / 64);
        (t.aim, t.warm) = (aim, warm);
        if spec.supply == Supply::Rounds as u8 {
            t.rounds -= 1;
            if t.rounds <= spec.low && !std::mem::replace(&mut t.asked, true) {
                self.out.effects.push(Effect::NeedRounds { turret: BodyId(t.body), tag: b.tag });
            }
        }
        let body = t.body;
        self.launch(shot, power.min(u32::MAX as u64) as u32, body, target);
    }

    fn await_ready(&mut self, i: u32) {
        let t = &self.turrets[i];
        let (end, token) = (t.ready, T_TURRET << TOKEN_BITS | i);
        match t.clock {
            NO_CLOCK => {}
            WORLD_CLOCK => {
                let at = end.div_ceil(CLOCK_ONE).max(self.now + 1);
                self.wake(at, T_TURRET, i);
            }
            clock => self.out.wakes.push(Wake::Clock { clock, end, token }),
        }
    }
    fn disengage(&mut self, i: u32, look: Tick) {
        let t = &mut self.turrets[i];
        t.target = Ref::NONE;
        t.look = NEVER;
        if std::mem::replace(&mut t.engaged, false) {
            self.draw(i, false);
        }
        if look != NEVER {
            self.turrets[i].look = look;
            self.wake(look, T_TURRET, i);
        }
    }
    fn draw(&mut self, i: u32, on: bool) {
        let t = &self.turrets[i];
        let s = &self.turret_specs[t.spec.idx()];
        if s.supply == Supply::Power as u8 {
            let rate = if on { mul_shift(s.energy, CLOCK_ONE, 0) / s.attack.cooldown.max(1) } else { 0 };
            self.out.effects.push(Effect::Draw { turret: BodyId(t.body), tag: self.bodies[t.body].tag, rate });
        }
    }

    /// Whether turret `t` may shoot at `b` where it stands.
    fn eligible(&self, t: &Turret, a: &Attack, b: &Body) -> bool {
        let own = &self.bodies[t.body];
        b.surface == own.surface
            && self.hostile(own.force, b.force)
            && self.body_spec(b).class & a.mask != 0
            && self.gap(a.mode, own, b) <= sq(self.range_of(t))
            && (a.min_range == 0 || dist2(own.pos, b.pos) >= sq(a.min_range))
            && (a.arc >= ONE || turn_between(heading(own.pos, b.pos), t.facing) <= a.arc / 2)
            && (!t.only_priority || t.priority.contains(&self.body_spec(b).group))
    }

    /// Shells of its side in the air over its surface, for a gun. A nest is ten
    /// seconds away from a gun and dies of one shell, so guns count them.
    fn falling(&self, t: &Turret, a: &Attack) -> Vec<Shot> {
        if !is_gun(a) {
            return vec![];
        }
        let own = &self.bodies[t.body];
        let of_guns = |s: &Shot| !self.shot_specs[s.shot.idx()].homing && self.from_gun(s.source);
        self.shots.iter().map(|(_, s)| *s).filter(|s| (s.surface, s.force) == (own.surface, own.force) && of_guns(s)).collect()
    }
    /// Whether a gun fired it. One that is gone by now counts as a gun.
    pub(crate) fn from_gun(&self, source: Ref) -> bool {
        self.deref(source).is_none_or(|b| b.kind == Kind::Turret as u8 && is_gun(&self.turret_specs[self.turrets[b.part].spec.idx()].attack))
    }
    /// Whether the shells in the air will finish it off, also those meant for its neighbours.
    fn doomed(&self, falling: &[Shot], id: u32) -> bool {
        !falling.is_empty() && self.dealt_by(falling, id) >= self.health_of(&self.bodies[id]) + self.body_spec(&self.bodies[id]).health / SURE
    }
    fn dealt_by(&self, falling: &[Shot], id: u32) -> u64 {
        let b = &self.bodies[id];
        let spec = self.body_spec(b);
        let mut dealt = 0;
        for s in falling {
            let off = gap2(s.to, Pos::default(), b.pos, spec.half);
            for hit in &self.shot_specs[s.shot.idx()].hits {
                let struck = if hit.radius == 0 { s.target.id == id } else { off <= sq(hit.radius) };
                dealt += if struck { self.resisted(spec, hit.kind, q16(hit.amount, s.power as u64)) } else { 0 };
            }
        }
        dealt
    }

    /// The target with the best priority, then the lowest score, then id. A gun
    /// searches the chunks around its own ring by ring, each ring row by row, and
    /// takes the newest in the first chunk that has any.
    fn pick(&self, t: &Turret, a: &Attack, falling: &[Shot]) -> Option<Ref> {
        let own = &self.bodies[t.body];
        let half = self.body_spec(own).half;
        let range = self.range_of(t);
        let area = Rect::around(own.pos, range as i32 + half.x.max(half.y) + self.max_half);
        let mut best: Option<(usize, i64, u32)> = None;
        for plane in (0..class::COUNT).filter(|p| a.mask >> p & 1 != 0) {
            self.index.in_rect(own.surface, plane, area, |id, n| {
                if !self.hostile(own.force, n.force) || gap2(own.pos, half, n.pos, n.half) > sq(range) {
                    return;
                }
                let b = &self.bodies[id];
                if !self.eligible(t, a, b) || self.doomed(falling, id) {
                    return;
                }
                let spec = self.body_spec(b);
                let rank = t.priority.iter().position(|&g| g == spec.group).unwrap_or(usize::MAX);
                if is_gun(a) {
                    let (from, to) = (chunk_of(own.pos), chunk_of(b.pos));
                    let (x, y) = ((to.x - from.x) as i64, (to.y - from.y) as i64);
                    let key = (rank, x.abs().max(y.abs()) << 40 | (y + (1 << 19)) << 20 | (x + (1 << 19)), !id);
                    best = Some(best.map_or(key, |k| k.min(key)));
                    return;
                }
                let mut score = isqrt(dist2(own.pos, b.pos)) as i64;
                if a.health_penalty != 0 {
                    score += (a.health_penalty as i128 * self.health_of(b) as i128 / spec.health as i128) as i64;
                }
                if a.turn_penalty != 0 {
                    score += a.turn_penalty as i64 * turn_between(t.aim, heading(own.pos, b.pos)) as i64 / 32768;
                }
                if b.burns > 0 {
                    score += a.fire_penalty as i64;
                }
                if best.is_none_or(|x| (rank, score, id) < x) {
                    best = Some((rank, score, id));
                }
            });
        }
        best.map(|(_, _, id)| self.make_ref(if is_gun(a) { !id } else { id }))
    }

    /// The first tick in which one that a gun leaves to the shells in the air has
    /// healed so far that they are not enough. When they land it is looked at anyway.
    fn next_healed(&self, t: &Turret, a: &Attack, falling: &[Shot]) -> Tick {
        let own = &self.bodies[t.body];
        let area = Rect::around(own.pos, self.range_of(t) as i32 + self.max_half);
        let mut least = NEVER;
        for plane in (0..class::COUNT).filter(|p| a.mask >> p & 1 != 0) {
            self.index.in_rect(own.surface, plane, area, |id, _| {
                let b = &self.bodies[id];
                let spec = self.body_spec(b);
                if b.hurt == NIL || spec.heal == 0 || !self.eligible(t, a, b) {
                    return;
                }
                let (dealt, sure) = (self.dealt_by(falling, id), spec.health / SURE);
                if dealt < spec.health + sure {
                    // Above this it needs another.
                    let gap = (dealt + 1).saturating_sub(self.health_of(b) + sure);
                    least = least.min(self.now + gap.div_ceil(spec.heal).max(1));
                }
            });
        }
        least
    }

    /// The first tick in which a creature that is moving now, in the chunks
    /// this turret covers, could be in range.
    fn next_look(&self, t: &Turret) -> Tick {
        let own = &self.bodies[t.body];
        let a = &self.turret_specs[t.spec.idx()].attack;
        if a.mask & class::CREATURE == 0 {
            return NEVER;
        }
        let b = self.bodies[t.body].part;
        let (min, max) = self.covered(b);
        let last = Pos::from_tile((max.x + 1) * CHUNK, (max.y + 1) * CHUNK);
        let area = Rect { min: Pos::from_tile(min.x * CHUNK, min.y * CHUNK), max: Pos::new(last.x - 1, last.y - 1) };
        let mut least = None;
        self.index.in_rect(own.surface, class::CREATURE.trailing_zeros() as u8, area, |_, n| {
            if n.pace > 0 && self.hostile(own.force, n.force) {
                let steps = self.steps_away(t, n);
                least = if least.is_none() { steps } else { steps.min(least) };
            }
        });
        least.map_or(NEVER, |n| self.now + n)
    }
}
