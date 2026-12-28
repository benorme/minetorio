//! Nests: absorbing pollution, breeding, calling for help, settling new land.

use crate::*;

/// Weight of a choice at an evolution in 1/65536: linear between points, zero
/// before the first, constant after the last.
fn weight(points: &[[u32; 2]], e: u32) -> u32 {
    let Some(i) = points.iter().rposition(|p| p[0] <= e) else { return 0 };
    let [e0, w0] = points[i];
    match points.get(i + 1) {
        None => w0,
        Some(&[e1, w1]) => {
            let (t, span) = ((e - e0) as i64, (e1 - e0) as i64);
            (w0 as i64 + (w1 as i64 - w0 as i64) * t / span) as u32
        }
    }
}

/// Picks one by weight; `None` if all weigh nothing.
fn choose(choices: &[Choice], e: u32, rng: &mut Rng) -> Option<(bool, u16)> {
    let total: u32 = choices.iter().map(|c| weight(&c.weights, e)).sum();
    if total == 0 {
        return None;
    }
    let mut x = rng.below(total);
    for c in choices {
        let w = weight(&c.weights, e);
        if x < w {
            return Some((c.turret, c.spec));
        }
        x -= w;
    }
    None
}

/// From `a` at evolution zero to `b` at one.
fn between(a: u32, b: u32, e: u32) -> u32 {
    (a as i64 + (b as i64 - a as i64) * e as i64 / ONE as i64) as u32
}

impl Combat {
    /// Evolution of a force in 1/65536.
    fn stage(&self, force: u8) -> u32 {
        (self.forces[force as usize].evolution >> 32) as u32
    }

    /// Adds a nest. It breeds until it has its creatures; add existing ones
    /// with [`Combat::add_creature`] in the same tick.
    pub fn add_nest(&mut self, spec: NestSpecId, surface: SurfaceId, force: ForceId, pos: Pos, tag: u32) -> BodyId {
        BodyId(self.new_nest(spec, surface.0, force.0, pos, tag))
    }
    fn new_nest(&mut self, spec: NestSpecId, surface: u16, force: u8, pos: Pos, tag: u32) -> u32 {
        let part = self.nests.add(Nest { body: NIL, spec, owned: vec![], store: 0, spawn: 0, calm: 0 });
        let id = self.add_body(Kind::Nest, self.nest_specs[spec.idx()].body, surface, force, pos, tag, part);
        self.nests[part].body = id;
        self.file_nest(part);
        self.breed(part);
        self.stir(id);
        id
    }
    pub(crate) fn file_nest(&mut self, n: u32) {
        let b = self.bodies[self.nests[n].body];
        let c = self.chunk(b.surface, chunk_of(b.pos));
        sorted_insert(&mut self.chunks[c as usize].nests, n);
    }
    pub(crate) fn drop_nest(&mut self, n: u32) {
        let b = self.bodies[self.nests[n].body];
        let c = self.chunk(b.surface, chunk_of(b.pos));
        sorted_remove(&mut self.chunks[c as usize].nests, n);
        for c in std::mem::take(&mut self.nests[n].owned) {
            self.creatures[c].nest = NIL;
        }
        self.nests.remove(n);
    }

    /// Schedules the next spawn if there is room and none is coming.
    pub(crate) fn breed(&mut self, n: u32) {
        let nest = &self.nests[n];
        let s = &self.nest_specs[nest.spec.idx()];
        if nest.spawn == 0 && nest.owned.len() < s.capacity as usize && !s.units.is_empty() {
            let e = self.stage(self.bodies[nest.body].force);
            let at = self.now + 1 + between(s.cooldown[0], s.cooldown[1], e).max(1) as u64;
            self.nests[n].spawn = at;
            self.wake(at, T_NEST, n);
        }
    }
    pub(crate) fn nest_timer(&mut self, n: u32, rng: &mut Rng) {
        let Some(nest) = self.nests.get(n) else { return };
        if nest.spawn == 0 || nest.spawn > self.now {
            return;
        }
        let b = self.bodies[nest.body];
        let spec = &self.nest_specs[nest.spec.idx()];
        let full = nest.owned.len() >= spec.capacity as usize;
        let half = self.body_spec(&b).half;
        let (rx, ry) = (half.x + spec.radius as i32, half.y + spec.radius as i32);
        self.nests[n].spawn = 0;
        if full {
            return;
        }
        if let Some((_, unit)) = choose(&spec.units, self.stage(b.force), rng) {
            // Somewhere on the edge of the box around the nest.
            let along = |r: i32, rng: &mut Rng| rng.below(2 * r as u32 + 1) as i32 - r;
            let at = match rng.below(4) {
                0 => (along(rx, rng), -ry),
                1 => (rx, along(ry, rng)),
                2 => (along(rx, rng), ry),
                _ => (-rx, along(ry, rng)),
            };
            let pos = Pos::new(b.pos.x + at.0, b.pos.y + at.1);
            self.new_creature(CreatureSpecId(unit), b.surface, b.force, pos, n);
        }
        self.breed(n);
    }

    /// Returns how much of `amount` nest `n` takes, and spends its store on
    /// sending creatures.
    pub(crate) fn nest_absorbs(&mut self, n: u32, amount: u64) -> u64 {
        let nest = &self.nests[n];
        let s = &self.nest_specs[nest.spec.idx()];
        let hold = s.absorb.saturating_mul(self.tuning.nest_hold as u64);
        if amount == 0 || nest.store >= hold {
            return 0;
        }
        let eaten = amount.min(s.absorb + q16(amount, s.absorb_share as u64)).min(hold - nest.store);
        self.nests[n].store += eaten;
        let mut k = 0;
        while let Some(&c) = self.nests[n].owned.get(k) {
            let cr = &self.creatures[c];
            let cost = self.creature_specs[cr.spec.idx()].cost;
            if cr.state != State::Rest as u8 || cost > self.nests[n].store {
                k += 1;
                continue;
            }
            let Some(g) = self.muster(n) else { break };
            self.nests[n].store -= cost;
            self.join(c, g);
        }
        eaten
    }

    /// The raid gathering nearest to a nest, or a new one.
    fn muster(&mut self, n: u32) -> Option<u32> {
        let b = self.bodies[self.nests[n].body];
        let (mut best, mut gathering) = (None, 0);
        for (i, g) in self.groups.iter() {
            if g.phase != Phase::Gather as u8 || g.purpose != Purpose::Raid as u8 || g.force != b.force {
                continue;
            }
            gathering += 1;
            let d = dist2(g.rally, b.pos);
            let room = g.members.len() < self.settings.group_max as usize;
            if g.surface == b.surface && room && d <= sq(self.tuning.gather_radius) && best.is_none_or(|b| (d, i) < b) {
                best = Some((d, i));
            }
        }
        match best {
            Some((_, i)) => Some(i),
            None if gathering < self.settings.gathering_max => {
                // Set on the first group step, where the RNG is at hand.
                Some(self.new_group(b.surface, b.force, Purpose::Raid, b.pos, crate::group::ANYWHERE, 0))
            }
            None => None,
        }
    }

    /// The resting creatures of a nest go for `enemy`, unless they were just
    /// called.
    pub(crate) fn alert(&mut self, n: u32, enemy: Ref) {
        let now = self.turn();
        if self.nests[n].calm > now {
            return;
        }
        self.nests[n].calm = now + self.tuning.alert_ticks as u64;
        for k in 0..self.nests[n].owned.len() {
            let c = self.nests[n].owned[k];
            if self.creatures[c].state == State::Rest as u8 {
                self.chase(c, enemy);
            }
        }
    }
    /// A body that moves by itself wakes the nests that see it.
    pub(crate) fn noticed(&mut self, id: u32) {
        let (b, who) = (self.bodies[id], self.make_ref(id));
        let at = chunk_of(b.pos);
        let r = self.tuning.nest_sight.div_ceil((CHUNK * FX) as u32) as i32;
        for y in at.y - r..=at.y + r {
            for x in at.x - r..=at.x + r {
                let Some(c) = self.find_chunk(b.surface, Pos::new(x, y)) else { continue };
                for k in 0..self.chunks[c as usize].nests.len() {
                    let n = self.chunks[c as usize].nests[k];
                    let nb = self.bodies[self.nests[n].body];
                    if self.hostile(nb.force, b.force) && dist2(nb.pos, b.pos) <= sq(self.tuning.nest_sight) {
                        self.alert(n, who);
                    }
                }
            }
        }
    }

    /// For imports: pollution a nest has stored, and the ticks until its next
    /// creature hatches if it has room for one.
    pub fn restore_nest(&mut self, id: BodyId, store: u64, spawn_in: Option<u32>) {
        let n = self.bodies[id.0].part;
        self.nests[n].store = store;
        if let Some(t) = spawn_in.filter(|_| self.nests[n].spawn != 0) {
            let at = self.now + 1 + t.max(1) as u64;
            self.nests[n].spawn = at;
            self.wake(at, T_NEST, n);
        }
    }

    /// Starts sending settling parties. Call once per hive, after its nests.
    pub fn start_expansion(&mut self, force: ForceId, rng: &mut Rng) {
        self.next_expansion(force.0 as u32, rng);
    }
    fn next_expansion(&mut self, f: u32, rng: &mut Rng) {
        let [lo, hi] = self.settings.expand;
        if hi == 0 {
            self.forces[f as usize].expand = 0;
            return;
        }
        let hi = between(hi, lo, self.stage(f as u8)).max(lo);
        let at = self.now + 1 + lo as u64 + rng.below(hi - lo + 1) as u64;
        self.forces[f as usize].expand = at;
        self.wake(at, T_FORCE, f);
    }
    pub(crate) fn expansion_timer(&mut self, f: u32, rng: &mut Rng, q: &impl Query) {
        let at = self.forces[f as usize].expand;
        if at == 0 || at > self.now {
            return;
        }
        self.expand(f as u8, rng, q);
        self.next_expansion(f, rng);
    }

    /// Sends a party from a random nest to the least disturbed chunk around it.
    fn expand(&mut self, force: u8, rng: &mut Rng, q: &impl Query) {
        let ours = |c: &Combat, n: &Nest| c.bodies[n.body].force == force;
        let count = self.nests.iter().filter(|(_, n)| ours(self, n)).count() as u32;
        if count == 0 {
            return;
        }
        let pick = rng.below(count) as usize;
        let origin = self.nests.iter().filter(|(_, n)| ours(self, n)).nth(pick).unwrap().1.body;
        let origin = self.bodies[origin];
        let Some(goal) = self.new_site(origin.surface, chunk_of(origin.pos), q) else { return };

        let s = &self.settings;
        let size = between(s.settlers[0], s.settlers[1], self.stage(force)) as usize;
        // Nearest nests first.
        let mut near: Vec<(u64, u32)> = vec![];
        for (i, n) in self.nests.iter() {
            let b = &self.bodies[n.body];
            let d = dist2(b.pos, origin.pos);
            if b.force == force && b.surface == origin.surface && d <= sq(self.tuning.gather_radius) {
                near.push((d, i));
            }
        }
        near.sort_unstable();
        let resting = |c: &&u32| self.creatures[**c].state == State::Rest as u8;
        let party: Vec<u32> =
            near.iter().flat_map(|&(_, n)| self.nests[n].owned.iter().filter(resting)).take(size).copied().collect();
        if party.len() < size.max(1) {
            return;
        }
        let depart = self.now + self.tuning.settle_gather as u64;
        let g = self.new_group(origin.surface, force, Purpose::Settle, origin.pos, goal, depart);
        party.into_iter().for_each(|c| self.join(c, g));
    }
    fn new_site(&self, surface: u16, from: Pos, q: &impl Query) -> Option<Pos> {
        let s = &self.settings;
        let [near, far] = s.expand_dist;
        let mut best: Option<(u64, Pos)> = None;
        for y in from.y - far..=from.y + far {
            for x in from.x - far..=from.x + far {
                if (x - from.x).abs().max((y - from.y).abs()) < near || !q.can_settle(SurfaceId(surface), x, y) {
                    continue;
                }
                let r = s.influence[0].max(s.influence[1]);
                let mut score = 0;
                let mut taken = false;
                for cy in y - r..=y + r {
                    for cx in x - r..=x + r {
                        let Some(c) = self.find_chunk(surface, Pos::new(cx, cy)) else { continue };
                        let c = &self.chunks[c as usize];
                        let d = (cx - x).abs().max((cy - y).abs());
                        taken |= d == 0 && (c.structures > 0 || !c.nests.is_empty());
                        // Falls off linearly with distance.
                        for (k, there) in [c.structures > 0, !c.nests.is_empty()].into_iter().enumerate() {
                            if there && d <= s.influence[k] {
                                score += s.influence_weight[k] as u64 * (s.influence[k] - d + 1) as u64;
                            }
                        }
                    }
                }
                let key = (score, Pos::new(x, y));
                if !taken && best.is_none_or(|b| key < b) {
                    best = Some(key);
                }
            }
        }
        best.map(|b| b.1)
    }

    /// Every settler that finds room turns into a building; the others stay.
    pub(crate) fn found(&mut self, g: u32, rng: &mut Rng, q: &impl Query) {
        let group = &self.groups[g];
        let (surface, force, centre) = (group.surface, group.force, chunk_centre(group.goal));
        let members = group.members.clone();
        for (k, c) in members.into_iter().enumerate() {
            let e = self.stage(force);
            let spec = self.creatures[c].spec;
            let Some((turret, what)) = choose(&self.creature_specs[spec.idx()].builds, e, rng) else { continue };
            let body = if turret { self.turret_specs[what as usize].body } else { self.nest_specs[what as usize].body };
            let (pos, half) = (offset(centre, k as u32, self.tuning.site_spacing), self.body_specs[body.idx()].half);
            if self.occupied(surface, pos, half) || !q.can_build(SurfaceId(surface), pos, half) {
                continue;
            }
            self.drop_body(self.creatures[c].body);
            let (kind, id) = if turret {
                let facing = rng.below(65536) as u16;
                (Kind::Turret, self.new_turret(TurretSpecId(what), surface, force, pos, facing, WORLD_CLOCK, 0))
            } else {
                (Kind::Nest, self.new_nest(NestSpecId(what), surface, force, pos, 0))
            };
            let (body, surface, force) = (BodyId(id), SurfaceId(surface), ForceId(force));
            self.out.effects.push(Effect::Founded { body, kind, spec: what, surface, pos, force });
        }
    }
    /// Whether anything but creatures stands within a box.
    fn occupied(&self, surface: u16, pos: Pos, half: Pos) -> bool {
        let reach = half.x.max(half.y) + self.max_half;
        (1..4).any(|plane| {
            let mut hit = false;
            self.index.in_rect(surface, plane, Rect::around(pos, reach), |_, n| hit |= gap2(pos, half, n.pos, n.half) == 0);
            hit
        })
    }
}
