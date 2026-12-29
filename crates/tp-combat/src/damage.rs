//! Shots, fire and acid, damage, health and death.

use crate::*;

/// Flights longer than this are listed instead of indexed.
const LONG: u32 = 64 * FX as u32;

impl Patch {
    /// One patch per spec and force on a body or a tile.
    pub(crate) fn key(&self) -> (u64, u64) {
        let who = (self.force as u64) << 16 | self.spec.0 as u64;
        if self.host.id != NIL {
            return (1 << 63 | who, (self.host.id as u64) << 32 | self.host.gen as u64);
        }
        let (x, y) = self.pos.tile();
        ((self.surface as u64) << 32 | who, (x as u32 as u64) << 32 | y as u32 as u64)
    }
}

impl Combat {
    /// Fires from one body at another.
    pub(crate) fn launch(&mut self, shot: ShotSpecId, power: u32, source: u32, target: Ref) {
        let (b, t) = (self.bodies[source], self.bodies[target.id]);
        let who = self.make_ref(source);
        let s = &self.shot_specs[shot.idx()];
        if s.speed == 0 {
            self.out.effects.push(Effect::Beam { shot, surface: SurfaceId(b.surface), from: b.pos, to: t.pos });
            self.impact(shot, power, b.surface, b.force, who, target, b.pos, t.pos);
            return;
        }
        let ticks = |to: Pos| ((isqrt(dist2(b.pos, to)) as u64) << 8).div_ceil(s.speed as u64).max(1);
        let mut to = t.pos;
        if s.lead && t.kind == Kind::Creature as u8 {
            let v = self.creatures[t.part].vel;
            let n = ticks(to) as i32;
            to = Pos::new(to.x + v.x * n, to.y + v.y * n);
        }
        let arrive = self.now + ticks(to);
        let (surface, force, from) = (b.surface, b.force, b.pos);
        let i = self.shots.add(Shot { shot, surface, force, source: who, target, from, to, power, depart: self.now, arrive });
        self.file_shot(i);
        self.wake(arrive, T_SHOT, i);
    }
    /// Files a projectile for the renderer by the middle of its flight.
    pub(crate) fn file_shot(&mut self, i: u32) {
        let s = &self.shots[i];
        if dist2(s.from, s.to) > sq(LONG) {
            sorted_insert(&mut self.long_shots, i);
        } else {
            let pos = Pos::new(s.from.x + (s.to.x - s.from.x) / 2, s.from.y + (s.to.y - s.from.y) / 2);
            self.shot_index.insert(i, Node { pos, surface: s.surface, ..Default::default() });
        }
    }
    pub(crate) fn shot_arrives(&mut self, i: u32) {
        let Some(&s) = self.shots.get(i) else { return };
        if s.arrive > self.now {
            return;
        }
        if dist2(s.from, s.to) > sq(LONG) {
            sorted_remove(&mut self.long_shots, i);
        } else {
            self.shot_index.remove(i);
        }
        self.shots.remove(i);
        let spec = &self.shot_specs[s.shot.idx()];
        let (target, to) = match self.deref(s.target) {
            Some(t) if spec.homing => (s.target, t.pos),
            // It hits whom it was meant for only if he is still there.
            Some(t) if gap2(s.to, Pos::default(), t.pos, self.body_spec(t).half) == 0 => (s.target, s.to),
            _ => (Ref::NONE, s.to),
        };
        let (guns, blast) = (!spec.homing && self.from_gun(s.source), spec.hits.iter().map(|h| h.radius).max().unwrap_or(0));
        self.impact(s.shot, s.power, s.surface, s.force, s.source, target, s.from, to);
        if guns {
            // Guns left alone what this was to finish off. What still stands is a target again.
            let mut left = std::mem::take(&mut self.scratch);
            self.around(s.surface, to, blast, s.force, false, &mut left);
            left.iter().for_each(|&id| self.stir(id));
            left.clear();
            self.scratch = left;
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn impact(&mut self, shot: ShotSpecId, power: u32, surface: u16, force: u8, source: Ref, target: Ref, from: Pos, at: Pos) {
        let spec = &self.shot_specs[shot.idx()];
        let (line, width, patch, sticker, hits) = (spec.line, spec.width, spec.patch, spec.sticker, spec.hits.len());
        let stick = |c: &mut Combat, r: Ref| {
            if sticker.is_some() && c.deref(r).is_some() {
                let pos = c.bodies[r.id].pos;
                c.lay(Patch { spec: sticker, surface, force, source, host: r, pos, power, left: 0, at: 0 });
            }
        };
        let mut far = at;
        if line > 0 {
            let d = isqrt(dist2(from, at)).max(1) as i64;
            let reach = |a: i32, b: i32| a + ((b as i64 - a as i64) * line as i64 / d) as i32;
            far = Pos::new(reach(from.x, at.x), reach(from.y, at.y));
        }
        for k in 0..hits {
            let hit = self.shot_specs[shot.idx()].hits[k];
            if hit.radius == 0 && line == 0 {
                self.hurt(target, hit, power, source, force);
                stick(self, target);
                continue;
            }
            let mut victims = std::mem::take(&mut self.scratch);
            if line > 0 {
                self.along(surface, from, far, width, force, hit.reckless, source, &mut victims);
            } else {
                self.around(surface, at, hit.radius, force, hit.reckless, &mut victims);
            }
            for &id in &victims {
                let r = self.make_ref(id);
                self.hurt(r, hit, power, source, force);
                stick(self, r);
            }
            victims.clear();
            self.scratch = victims;
        }
        if patch.is_some() {
            self.lay(Patch { spec: patch, surface, force, source, host: Ref::NONE, pos: at, power, left: 0, at: 0 });
        }
    }

    /// Bodies whose box is within `radius` of a point, by id.
    fn around(&self, surface: u16, at: Pos, radius: u32, force: u8, reckless: bool, out: &mut Vec<u32>) {
        let area = Rect::around(at, radius as i32 + self.max_half);
        for plane in 0..class::COUNT {
            self.index.in_rect(surface, plane, area, |id, n| {
                let near = gap2(at, Pos::default(), n.pos, n.half) <= sq(radius);
                if near && (reckless || self.hostile(force, n.force)) {
                    out.push(id);
                }
            });
        }
        out.sort_unstable();
    }
    /// Bodies whose centre is within `width` plus their half extent of a line.
    #[allow(clippy::too_many_arguments)]
    fn along(&self, surface: u16, a: Pos, b: Pos, width: u32, force: u8, reckless: bool, source: Ref, out: &mut Vec<u32>) {
        let r = width as i32 + self.max_half;
        let area = Rect {
            min: Pos::new(a.x.min(b.x) - r, a.y.min(b.y) - r),
            max: Pos::new(a.x.max(b.x) + r, a.y.max(b.y) + r),
        };
        let len2 = dist2(a, b).max(1) as i128;
        let (dx, dy) = ((b.x - a.x) as i128, (b.y - a.y) as i128);
        for plane in 0..class::COUNT {
            self.index.in_rect(surface, plane, area, |id, n| {
                let (px, py) = ((n.pos.x - a.x) as i128, (n.pos.y - a.y) as i128);
                let (along, off) = (px * dx + py * dy, px * dy - py * dx);
                let wide = (width as i32 + n.half.x.max(n.half.y)) as i128;
                let near = along >= 0 && along <= len2 && off * off <= wide * wide * len2;
                if near && id != source.id && (reckless || self.hostile(force, n.force)) {
                    out.push(id);
                }
            });
        }
        out.sort_unstable();
    }

    /// Starts a patch, or renews the one that is there.
    fn lay(&mut self, mut p: Patch) {
        let s = self.patch_specs[p.spec.idx()];
        p.left = s.pulses;
        if let Some(&i) = self.patch_at.get(&p.key()) {
            let old = &mut self.patches[i];
            (old.left, old.source, old.power) = (p.left, p.source, p.power);
            return;
        }
        p.at = self.now + s.interval as u64;
        let i = self.patches.add(p);
        self.patch_at.insert(p.key(), i);
        if p.host.id != NIL {
            self.bodies[p.host.id].burns += 1;
        }
        self.wake(p.at, T_PATCH, i);
    }
    pub(crate) fn patch_pulse(&mut self, i: u32) {
        let Some(&p) = self.patches.get(i) else { return };
        if p.at > self.now {
            return;
        }
        let s = self.patch_specs[p.spec.idx()];
        let on_body = p.host.id != NIL;
        if on_body {
            self.hurt(p.host, s.hit, p.power, p.source, p.force);
        } else {
            let mut victims = std::mem::take(&mut self.scratch);
            self.around(p.surface, p.pos, s.hit.radius, p.force, s.hit.reckless, &mut victims);
            for &id in &victims {
                let r = self.make_ref(id);
                self.hurt(r, s.hit, p.power, p.source, p.force);
            }
            victims.clear();
            self.scratch = victims;
        }
        let gone = on_body && self.deref(p.host).is_none();
        if p.left <= 1 || gone {
            self.patch_at.remove(&p.key());
            self.patches.remove(i);
            if on_body && !gone {
                self.bodies[p.host.id].burns -= 1;
            }
            return;
        }
        let at = self.now + s.interval as u64;
        (self.patches[i].left, self.patches[i].at) = (p.left - 1, at);
        self.wake(at, T_PATCH, i);
    }

    /// Damage that gets through to a body.
    pub(crate) fn resisted(&self, spec: &BodySpec, kind: u8, amount: u64) -> u64 {
        let Some(r) = spec.resists.iter().find(|r| r.kind == kind) else { return amount };
        let mut left = amount;
        if r.flat > 0 {
            left = if amount >= r.flat + HP {
                amount - r.flat
            } else {
                // Meets the other branch at one point of damage.
                (HP * HP / (r.flat + 2 * HP - amount)).min(amount)
            };
        }
        q16(left, r.pass as u64)
    }

    fn hurt(&mut self, victim: Ref, hit: Hit, power: u32, source: Ref, force: u8) {
        let Some(&b) = self.deref(victim) else { return };
        let spec = self.body_spec(&b);
        let amount = self.resisted(spec, hit.kind, q16(hit.amount, power as u64));
        if amount == 0 {
            return;
        }
        let health = self.health_of(&b);
        self.credit(source, b.force, amount.min(health), amount >= health);
        if amount >= health {
            self.die(victim.id, force);
            return;
        }
        self.write_health(victim.id, health - amount);
        if b.kind == Kind::Creature as u8 {
            self.struck_creature(b.part, source);
        } else {
            self.out.effects.push(Effect::Damaged { body: BodyId(victim.id), tag: b.tag, health: health - amount });
            if b.kind == Kind::Nest as u8 && self.deref(source).is_some_and(|s| self.hostile(b.force, s.force)) {
                self.alert(b.part, source);
            }
        }
    }
    /// Notes with a turret, if it still stands, what it did to an enemy.
    fn credit(&mut self, source: Ref, victim: u8, dealt: u64, killed: bool) {
        let Some(s) = self.deref(source).filter(|s| s.kind == Kind::Turret as u8) else { return };
        let (t, enemy) = (s.part, self.hostile(s.force, victim));
        if enemy {
            let t = &mut self.turrets[t];
            t.dealt = t.dealt.saturating_add(dealt);
            t.kills = t.kills.saturating_add(killed as u32);
        }
    }
    /// An idle creature that is hit goes for whoever did it, with its nest.
    fn struck_creature(&mut self, c: u32, source: Ref) {
        let cr = self.creatures[c];
        let force = self.bodies[cr.body].force;
        if self.deref(source).is_none_or(|s| !self.hostile(force, s.force)) {
            return;
        }
        let state = State::from_u8(cr.state).unwrap();
        if matches!(state, State::Rest | State::Halt | State::Return) {
            self.chase(c, source);
        }
        if state == State::Rest && cr.nest != NIL {
            self.alert(cr.nest, source);
        }
    }
    fn die(&mut self, id: u32, by: u8) {
        let b = self.bodies[id];
        let kind = Kind::from_u8(b.kind).unwrap();
        let (mut life, mut facing) = (0, 0);
        if kind == Kind::Creature {
            let c = self.creature(BodyId(id)).expect("it still stands");
            (life, facing) = (c.life, c.facing);
            self.sight.note(b.surface, b.pos);
        }
        self.out.effects.push(Effect::Died {
            body: BodyId(id),
            tag: b.tag,
            kind,
            surface: SurfaceId(b.surface),
            pos: b.pos,
            leaves: self.body_spec(&b).leaves,
            by: ForceId(by),
            life,
            facing,
        });
        self.drop_body(id);
        if kind == Kind::Nest {
            self.advance_evolution(b.force as usize, self.settings.evolve_nest);
        }
    }

    // Health.

    #[inline]
    pub(crate) fn health_of(&self, b: &Body) -> u64 {
        let s = self.body_spec(b);
        if b.hurt == NIL {
            return s.health;
        }
        let h = &self.hurts[b.hurt];
        (h.health + s.heal * (self.now - h.at)).min(s.health)
    }
    fn write_health(&mut self, id: u32, health: u64) {
        let b = self.bodies[id];
        if b.kind == Kind::Creature as u8 {
            self.sight.note(b.surface, b.pos);
        }
        let full = health >= self.body_spec(&b).health;
        let h = Hurt { health, at: self.now };
        match (b.hurt, full) {
            (NIL, true) => {}
            (NIL, false) => self.bodies[id].hurt = self.hurts.add(h),
            (i, false) => self.hurts[i] = h,
            (i, true) => {
                self.hurts.remove(i);
                self.bodies[id].hurt = NIL;
            }
        }
    }
    /// In [`HP`].
    pub fn health(&self, id: BodyId) -> u64 {
        self.health_of(&self.bodies[id.0])
    }
    pub fn max_health(&self, id: BodyId) -> u64 {
        self.body_spec(&self.bodies[id.0]).health
    }
    /// For imports.
    pub fn set_health(&mut self, id: BodyId, health: u64) {
        self.write_health(id.0, health.max(1));
    }
    /// Mends up to `amount`; returns what is still missing.
    pub fn repair(&mut self, id: BodyId, amount: u64) -> u64 {
        let (now, max) = (self.health(id), self.max_health(id));
        let health = (now + amount).min(max);
        self.write_health(id.0, health);
        max - health
    }
    /// Damage from outside the crate: a vehicle, a collapse, an explosion.
    pub fn damage(&mut self, id: BodyId, kind: u8, amount: u64, by: ForceId, source: Option<BodyId>) {
        let (victim, source) = (self.make_ref(id.0), source.map_or(Ref::NONE, |s| self.make_ref(s.0)));
        self.hurt(victim, Hit { kind, amount, radius: 0, reckless: true }, ONE, source, by.0);
    }
}
