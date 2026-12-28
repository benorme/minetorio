//! Single creatures: walking, chasing, attacking.

use crate::*;

/// What research adds to a kind of ammunition, as a factor in 1/65536.
fn bonus(of: &[u32], category: u8) -> u32 {
    ONE + of.get(category as usize).copied().unwrap_or(0)
}

impl Combat {
    /// Adds a resting creature, kept by `nest` if it is given and has room. The
    /// tag of a creature is its spec.
    pub fn add_creature(&mut self, spec: CreatureSpecId, surface: SurfaceId, force: ForceId, pos: Pos, nest: Option<BodyId>) -> BodyId {
        let n = nest.map_or(NIL, |id| {
            let b = &self.bodies[id.0];
            assert!(b.kind == Kind::Nest as u8);
            b.part
        });
        BodyId(self.new_creature(spec, surface.0, force.0, pos, n))
    }
    pub(crate) fn new_creature(&mut self, spec: CreatureSpecId, surface: u16, force: u8, pos: Pos, nest: u32) -> u32 {
        let c = self.creatures.add(Creature {
            body: NIL,
            spec,
            state: State::Rest as u8,
            nest,
            group: NIL,
            seat: Pos::default(),
            target: Ref::NONE,
            home: pos,
            vel: Pos::default(),
            frac: 0,
            since: 0,
            origin: pos,
            strike: 0,
            at_wall: false,
            wall: pos,
            listed: false,
        });
        let id = self.add_body(Kind::Creature, self.creature_specs[spec.idx()].body, surface, force, pos, spec.0 as u32, c);
        self.sight.note(surface, pos);
        self.creatures[c].body = id;
        if nest != NIL {
            sorted_insert(&mut self.nests[nest].owned, c);
        }
        self.stir(id);
        id
    }
    pub(crate) fn drop_creature(&mut self, c: u32) {
        self.leave_group(c);
        self.leave_nest(c);
        if self.creatures[c].listed {
            self.movers.retain(|&m| m != c);
        }
        self.creatures.remove(c);
    }

    /// It looks different from now on.
    #[inline]
    pub(crate) fn show(&mut self, c: u32) {
        if self.sight.open() {
            let b = &self.bodies[self.creatures[c].body];
            self.sight.note(b.surface, b.pos);
        }
    }

    /// How long a creature waits from one blow to the next, but for its deviation.
    pub(crate) fn pause(&self, spec: CreatureSpecId, force: u8) -> u64 {
        let a = &self.creature_specs[spec.idx()].attack;
        (a.cooldown << 16) / bonus(&self.forces[force as usize].speed, a.category) as u64
    }

    /// Upper bound of the units a creature can move in one tick.
    pub(crate) fn pace(&self, spec: CreatureSpecId) -> u16 {
        let speed = self.creature_specs[spec.idx()].speed as u64 * self.tuning.catch_up as u64;
        ((speed >> 16) + 2).min(u16::MAX as u64) as u16
    }

    pub(crate) fn set_state(&mut self, c: u32, s: State) {
        let old = State::from_u8(self.creatures[c].state).unwrap();
        if old == s {
            return;
        }
        self.count_in_group(c, -1);
        self.creatures[c].state = s as u8;
        self.show(c);
        self.count_in_group(c, 1);
        if old.moving() == s.moving() {
            return;
        }
        let Creature { body, spec, listed, .. } = self.creatures[c];
        if s.moving() {
            self.index.set_pace(body, self.pace(spec));
            if !listed {
                self.creatures[c].listed = true;
                self.movers.push(c);
                self.movers_new = true;
            }
            self.stir(body);
            self.enters(body);
        } else {
            self.index.set_pace(body, 0);
            self.creatures[c].vel = Pos::default();
        }
    }

    pub(crate) fn chase(&mut self, c: u32, target: Ref) {
        let now = self.turn();
        let at = self.bodies[self.creatures[c].body].pos;
        let wall = self.is_wall(target);
        let cr = &mut self.creatures[c];
        (cr.target, cr.since, cr.origin) = (target, now, at);
        cr.at_wall &= wall;
        self.set_state(c, State::Chase);
    }
    /// Stands still and attacks when it is ready.
    fn attack(&mut self, c: u32, target: Ref) {
        let warmup = self.creature_specs[self.creatures[c].spec.idx()].attack.warmup.max(1) as u64;
        let cr = &mut self.creatures[c];
        cr.target = target;
        cr.strike = cr.strike.max(self.now + warmup);
        let at = cr.strike;
        self.show(c);
        self.set_state(c, State::Strike);
        self.wake(at, T_CREATURE, c);
    }

    /// What to do when there is no target (any more).
    pub(crate) fn resume(&mut self, c: u32) {
        self.creatures[c].target = Ref::NONE;
        let g = self.creatures[c].group;
        if self.creatures[c].at_wall && g != NIL && self.groups[g].purpose != Purpose::Home as u8 {
            if let Some(t) = self.behind_the_wall(c).or_else(|| self.next_wall(c)) {
                self.chase(c, t);
                return;
            }
        }
        self.creatures[c].at_wall = false;
        if g == NIL {
            let away = self.bodies[self.creatures[c].body].pos != self.creatures[c].home;
            self.set_state(c, if away { State::Return } else { State::Rest });
        } else if self.groups[g].phase == Phase::Hunt as u8 {
            // What can shoot comes first: whoever has broken a wall goes on
            // through the gap and leaves the rest of it alone. Nor does anyone
            // turn on it when nothing else is left.
            let s = &self.creature_specs[self.creatures[c].spec.idx()];
            let (mask, vision) = (s.attack.mask, s.vision);
            let armed = self.nearest_enemy(c, mask & class::MILITARY, vision);
            match armed.or_else(|| self.nearest_enemy(c, mask, self.tuning.hunt_radius)) {
                Some(t) => self.chase(c, t),
                None => self.set_state(c, State::Halt),
            }
        } else {
            self.set_state(c, State::March);
        }
    }

    fn is_wall(&self, r: Ref) -> bool {
        self.deref(r).is_some_and(|b| self.body_spec(b).class == class::BARRIER)
    }
    fn behind_the_wall(&self, c: u32) -> Option<Ref> {
        let mask = self.creature_specs[self.creatures[c].spec.idx()].attack.mask;
        self.nearest_enemy(c, mask & class::MILITARY, self.tuning.armed_near)
    }
    /// The nearest piece of wall that is not too far from where it came to it.
    fn next_wall(&self, c: u32) -> Option<Ref> {
        let (b, first) = (&self.bodies[self.creatures[c].body], self.creatures[c].wall);
        let half = self.body_spec(b).half;
        let (slack, along) = ((self.max_half + half.x.max(half.y)) as u32, self.tuning.along_wall);
        let plane = class::BARRIER.trailing_zeros() as u8;
        let best = self.index.nearest(b.surface, plane, b.pos, 2 * along, slack, None, |_, n| {
            let d = gap2(b.pos, half, n.pos, n.half);
            let near = d <= sq(2 * along) && gap2(first, Pos::default(), n.pos, n.half) <= sq(along);
            (near && self.hostile(b.force, n.force)).then_some(d)
        });
        best.map(|(_, id)| self.make_ref(id))
    }

    fn nearest_enemy(&self, c: u32, mask: u8, reach: u32) -> Option<Ref> {
        let b = &self.bodies[self.creatures[c].body];
        let half = self.body_spec(b).half;
        let slack = (self.max_half + half.x.max(half.y)) as u32;
        let near = |best: Option<(u64, u32)>, plane: u8| {
            self.index.nearest(b.surface, plane, b.pos, reach, slack, best, |_, n| {
                let d = gap2(b.pos, half, n.pos, n.half);
                (d <= sq(reach) && self.hostile(b.force, n.force)).then_some(d)
            })
        };
        // Structures are the most common, and other creatures mostly friends.
        let best = (0..class::COUNT).rev().filter(|p| mask >> p & 1 != 0).fold(None, near);
        best.map(|(_, id)| self.make_ref(id))
    }

    /// Whether it can hit the target from where it stands. That is also where it
    /// stops on its way: nobody goes nearer than he has to.
    fn reaches(&self, c: u32, t: &Body) -> bool {
        let cr = &self.creatures[c];
        let b = &self.bodies[cr.body];
        let a = &self.creature_specs[cr.spec.idx()].attack;
        self.gap(a.mode, b, t) <= sq(a.range.max(self.tuning.touch)) && b.surface == t.surface
    }
    /// Squared distance as an attack measures it.
    pub(crate) fn gap(&self, mode: u8, from: &Body, to: &Body) -> u64 {
        let none = Pos::default();
        let half = |b: &Body| self.body_spec(b).half;
        match RangeMode::from_u8(mode) {
            Some(RangeMode::Centres) => dist2(from.pos, to.pos),
            Some(RangeMode::CentreToBox) => gap2(from.pos, none, to.pos, half(to)),
            _ => gap2(from.pos, half(from), to.pos, half(to)),
        }
    }

    /// Time to strike.
    pub(crate) fn creature_timer(&mut self, c: u32, rng: &mut Rng) {
        let Some(&cr) = self.creatures.get(c) else { return };
        if cr.state != State::Strike as u8 || cr.strike > self.now {
            return;
        }
        let Some(&t) = self.deref(cr.target) else {
            self.resume(c);
            return;
        };
        if !self.reaches(c, &t) {
            self.chase(c, cr.target);
            return;
        }
        let a = self.creature_specs[cr.spec.idx()].attack;
        let b = self.bodies[cr.body];
        let power = q16(a.power as u64, bonus(&self.forces[b.force as usize].damage, a.category) as u64) as u32;
        let mut wait = self.pause(cr.spec, b.force);
        if a.deviation > 0 {
            let part = ONE - a.deviation + rng.below(2 * a.deviation + 1);
            wait = q16(wait, part as u64);
        }
        let at = self.now + wait.div_ceil(CLOCK_ONE).max(1);
        self.creatures[c].strike = at;
        self.show(c);
        self.wake(at, T_CREATURE, c);
        self.launch(a.shot, power, cr.body, cr.target);
    }

    /// Advances everything that walks, in order of index.
    pub(crate) fn move_creatures(&mut self) {
        if self.movers.is_empty() {
            return;
        }
        if std::mem::take(&mut self.movers_new) {
            self.movers.sort_unstable();
        }
        let mut kept = 0;
        // Moving creatures never set others in motion.
        for k in 0..self.movers.len() {
            let c = self.movers[k];
            if State::from_u8(self.creatures[c].state).unwrap().moving() {
                self.move_creature(c);
            }
            if State::from_u8(self.creatures[c].state).unwrap().moving() {
                self.movers[kept] = c;
                kept += 1;
            } else {
                self.creatures[c].listed = false;
            }
        }
        self.movers.truncate(kept);
    }

    /// Whom a creature would run into with a step to `to`. It stops where its box
    /// meets the other's. Only the tiles are known here, not the boxes in them:
    /// these begin a little inside their tiles, by `tuning.inset`, so its own box
    /// is taken as smaller by as much. Costs nothing until it enters a tile.
    #[inline]
    fn in_the_way(&self, b: &Body, to: Pos) -> Option<u32> {
        let (half, inset) = (self.body_spec(b).half, self.tuning.inset);
        let (hx, hy) = ((half.x - inset).max(0), (half.y - inset).max(0));
        let span = |v: i32, h: i32| ((v - h).div_euclid(FX), (v + h).div_euclid(FX));
        let (x, y, x0, y0) = (span(to.x, hx), span(to.y, hy), span(b.pos.x, hx), span(b.pos.y, hy));
        let within = |a: (i32, i32), b: (i32, i32)| a.0 >= b.0 && a.1 <= b.1;
        let (mid, mid0) = (to.tile(), b.pos.tile());
        if within(x, x0) && within(y, y0) && mid == mid0 {
            return None;
        }
        let mut best = None;
        for ty in y.0..=y.1 {
            for tx in x.0..=x.1 {
                // What was built around it does not hold it.
                let known = within((tx, tx), x0) && within((ty, ty), y0);
                if known && ((tx, ty) != mid || mid == mid0) {
                    continue;
                }
                if let Some(id) = self.blocker(b.surface, (tx, ty), b.force) {
                    let far = dist2(to, Pos::new(tx * FX + FX / 2, ty * FX + FX / 2));
                    if best.is_none_or(|(d, _)| far < d) {
                        best = Some((far, id));
                    }
                }
            }
        }
        best.map(|(_, id)| id)
    }

    fn move_creature(&mut self, c: u32) {
        self.work.creatures_moved += 1;
        let cr = self.creatures[c];
        let b = self.bodies[cr.body];
        let speed = self.creature_specs[cr.spec.idx()].speed;
        let (to, speed) = match State::from_u8(cr.state) {
            Some(State::March) => {
                let g = &self.groups[cr.group];
                let marching = g.phase == Phase::Travel as u8 && g.purpose != Purpose::Home as u8;
                if marching && (self.now + c as u64).is_multiple_of(self.tuning.look_ticks as u64) {
                    let s = &self.creature_specs[cr.spec.idx()];
                    let (mask, vision) = (s.attack.mask & class::MILITARY, s.vision);
                    if let Some(t) = self.nearest_enemy(c, mask, vision) {
                        self.chase(c, t);
                        return;
                    }
                }
                let g = &self.groups[cr.group];
                let place = Pos::new(g.anchor.x + cr.seat.x, g.anchor.y + cr.seat.y);
                if place == b.pos && g.phase == Phase::Gather as u8 {
                    self.set_state(c, State::Halt);
                    return;
                }
                // Keeps up with the group, and hurries when it is behind.
                let behind = g.phase == Phase::Travel as u8 && dist2(b.pos, place) > sq(self.tuning.lag);
                (place, if behind { (speed * self.tuning.catch_up) >> 8 } else { speed })
            }
            Some(State::Chase) => {
                let Some(&t) = self.deref(cr.target) else {
                    self.resume(c);
                    return;
                };
                if self.reaches(c, &t) {
                    self.attack(c, cr.target);
                    return;
                }
                let s = &self.creature_specs[cr.spec.idx()];
                let hunting = cr.group != NIL && self.groups[cr.group].phase == Phase::Hunt as u8;
                let tired = self.now - cr.since > s.pursue_ticks as u64 && dist2(b.pos, cr.origin) > sq(s.pursue_dist);
                if t.surface != b.surface || tired && !hunting {
                    self.resume(c);
                    return;
                }
                // Not everyone heads for the same spot.
                let half = self.body_spec(&t).half;
                let r = mix(c as u64);
                let spread = |h: i32, r: u64| (r % (2 * h as u64 + 1)) as i32 - h;
                (Pos::new(t.pos.x + spread(half.x, r & 0xFFFF_FFFF), t.pos.y + spread(half.y, r >> 32)), speed)
            }
            _ => {
                if b.pos == cr.home {
                    self.set_state(c, State::Rest);
                    return;
                }
                (cr.home, speed)
            }
        };
        let sum = cr.frac + speed;
        let mut pos = step(b.pos, to, sum >> 8);
        let met = self.in_the_way(&b, pos).map(|id| self.make_ref(id));
        if met.is_some() {
            // Right up to it.
            let (mut free, mut len) = (0, sum >> 8);
            while len - free > 1 {
                let half = (free + len) / 2;
                match self.in_the_way(&b, step(b.pos, to, half)) {
                    Some(_) => len = half,
                    None => free = half,
                }
            }
            pos = step(b.pos, to, free);
        }
        let cr = &mut self.creatures[c];
        cr.frac = sum & 255;
        cr.vel = Pos::new(pos.x - b.pos.x, pos.y - b.pos.y);
        self.bodies[cr.body].pos = pos;
        let id = cr.body;
        self.index.moved(id, pos);
        self.sight.note(b.surface, pos);
        if pos.chunk() != b.pos.chunk() {
            self.sight.note(b.surface, b.pos);
            self.stir(id);
            self.enters(id);
        }
        if let Some(target) = met {
            let (wall, along) = (self.is_wall(target), self.tuning.along_wall);
            let cr = &mut self.creatures[c];
            // Not at the end of the stretch it has just taken down.
            if wall && !cr.at_wall && dist2(cr.wall, pos) > sq(2 * along) {
                cr.wall = pos;
            }
            cr.at_wall = wall;
            self.attack(c, target);
        }
    }
}
