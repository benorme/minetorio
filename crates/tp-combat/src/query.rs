//! Views for the renderer and the GUI. Rectangle queries cost what is in the
//! rectangle; the order of the results is not defined.

use crate::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CreatureView {
    pub body: BodyId,
    /// Goes up by one whenever `body` is given to a new creature; wraps.
    pub life: u8,
    pub spec: CreatureSpecId,
    pub force: ForceId,
    pub pos: Pos,
    /// Movement in the last tick, to interpolate and to turn it.
    pub vel: Pos,
    /// 65536 per turn, clockwise from north: where it walks, or what it is after
    /// while it stands. At rest each looks some way of its own.
    pub facing: u16,
    pub state: State,
    /// In [`State::Strike`]: the turn of its next blow, and the ticks from one to the next.
    pub strike: u64,
    pub pause: u32,
    pub health: u64,
    /// What it is after, if that still lives.
    pub target: Option<BodyId>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ShotView {
    /// Its number while it flies; used again later, never with the same `depart`.
    pub id: u32,
    pub force: ForceId,
    pub shot: ShotSpecId,
    pub from: Pos,
    /// Where it lands; the target itself if it is homing and lives.
    pub to: Pos,
    pub depart: Tick,
    pub arrive: Tick,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct TurretView {
    pub aim: u16,
    pub target: Option<BodyId>,
    pub ammo: AmmoSpecId,
    pub rounds: u32,
    /// Clock value of the next shot, if it has a target.
    pub ready: Option<u64>,
    pub unfolded: bool,
    /// Enemies it finished off, and what it took off them, in [`HP`].
    pub kills: u32,
    pub dealt: u64,
}

/// Where creatures looked different in the last tick, for a renderer that keeps
/// what it drew. A view: it is in no snapshot and changes nothing.
#[derive(Clone, Default)]
pub(crate) struct Sight {
    /// Only what is in one of these is noted.
    eyes: Vec<(u16, Rect)>,
    seen: Vec<(SurfaceId, (i32, i32))>,
}

impl Sight {
    #[inline]
    pub fn open(&self) -> bool {
        !self.eyes.is_empty()
    }
    #[inline]
    pub fn note(&mut self, surface: u16, pos: Pos) {
        if self.eyes.iter().any(|(s, r)| *s == surface && r.contains(pos)) {
            let at = (SurfaceId(surface), pos.chunk());
            if self.seen.last() != Some(&at) {
                self.seen.push(at);
            }
        }
    }
}

/// How many there are of everything.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Counts {
    pub bodies: usize,
    pub damaged: usize,
    pub creatures: usize,
    pub moving: usize,
    pub groups: usize,
    pub nests: usize,
    pub turrets: usize,
    pub shots: usize,
    pub patches: usize,
    pub polluted_chunks: usize,
}

impl Combat {
    fn creature_view(&self, id: u32) -> CreatureView {
        let b = &self.bodies[id];
        let c = &self.creatures[b.part];
        let target = self.deref(c.target);
        let facing = if c.vel != Pos::default() {
            heading(Pos::default(), c.vel)
        } else if let Some(t) = target {
            heading(b.pos, t.pos)
        } else {
            (id.wrapping_mul(0x9E37_79B9) >> 16) as u16
        };
        CreatureView {
            body: BodyId(id),
            life: b.gen as u8,
            facing,
            spec: c.spec,
            force: ForceId(b.force),
            pos: b.pos,
            vel: c.vel,
            state: State::from_u8(c.state).unwrap(),
            strike: c.strike,
            pause: self.pause(c.spec, b.force).div_ceil(CLOCK_ONE) as u32,
            health: self.health_of(b),
            target: target.map(|_| BodyId(c.target.id)),
        }
    }
    pub fn creature(&self, id: BodyId) -> Option<CreatureView> {
        self.bodies.get(id.0).filter(|b| b.kind == Kind::Creature as u8).map(|_| self.creature_view(id.0))
    }
    /// From now on, notes where creatures inside `eyes` look different, and
    /// forgets what it noted before.
    pub fn watch(&mut self, eyes: impl Iterator<Item = (SurfaceId, Rect)>) {
        self.sight.seen.clear();
        self.sight.eyes.clear();
        self.sight.eyes.extend(eyes.map(|(s, r)| (s.0, r)));
    }
    /// Chunks in which a creature came, went, moved or changed since then; some
    /// more than once. One that heals by itself is not told of.
    pub fn seen(&self) -> &[(SurfaceId, (i32, i32))] {
        &self.sight.seen
    }
    /// Creatures whose centre is in a rectangle.
    pub fn creatures_in(&self, surface: SurfaceId, r: Rect, mut f: impl FnMut(CreatureView)) {
        self.index.in_rect(surface.0, class::CREATURE.trailing_zeros() as u8, r, |id, _| f(self.creature_view(id)));
    }
    pub fn shot_count(&self) -> usize {
        self.shots.len()
    }
    /// Projectiles whose flight may cross a rectangle.
    pub fn shots_in(&self, surface: SurfaceId, r: Rect, mut f: impl FnMut(ShotView)) {
        let mut show = |i: u32| {
            let s = &self.shots[i];
            let homing = self.shot_specs[s.shot.idx()].homing;
            let to = self.deref(s.target).filter(|_| homing).map_or(s.to, |t| t.pos);
            let (lo, hi) = (Pos::new(s.from.x.min(to.x), s.from.y.min(to.y)), Pos::new(s.from.x.max(to.x), s.from.y.max(to.y)));
            if lo.x <= r.max.x && hi.x >= r.min.x && lo.y <= r.max.y && hi.y >= r.min.y {
                f(ShotView { id: i, force: ForceId(s.force), shot: s.shot, from: s.from, to, depart: s.depart, arrive: s.arrive });
            }
        };
        let m = 32 * FX;
        let wide = Rect { min: Pos::new(r.min.x - m, r.min.y - m), max: Pos::new(r.max.x + m, r.max.y + m) };
        self.shot_index.in_rect(surface.0, 0, wide, |i, _| show(i));
        self.long_shots.iter().filter(|&&i| self.shots[i].surface == surface.0).for_each(|&i| show(i));
    }
    pub fn turret(&self, id: BodyId) -> Option<TurretView> {
        let b = self.bodies.get(id.0).filter(|b| b.kind == Kind::Turret as u8)?;
        let t = &self.turrets[b.part];
        Some(TurretView {
            aim: t.aim,
            target: self.deref(t.target).map(|_| BodyId(t.target.id)),
            ammo: t.ammo,
            rounds: t.rounds,
            ready: t.engaged.then_some(t.ready),
            unfolded: self.now <= t.warm,
            kills: t.kills,
            dealt: t.dealt,
        })
    }
    /// Position, force and tag of any living body.
    pub fn body(&self, id: BodyId) -> Option<(Pos, ForceId, u32)> {
        self.bodies.get(id.0).map(|b| (b.pos, ForceId(b.force), b.tag))
    }
    /// Pollution a nest has saved up, and its creatures.
    pub fn nest(&self, id: BodyId) -> Option<(u64, usize)> {
        let b = self.bodies.get(id.0).filter(|b| b.kind == Kind::Nest as u8)?;
        let n = &self.nests[b.part];
        Some((n.store, n.owned.len()))
    }
    /// Every creature, for statistics and checks.
    pub fn creatures(&self) -> impl Iterator<Item = CreatureView> + '_ {
        self.creatures.iter().map(|(_, c)| self.creature_view(c.body))
    }
    pub fn gate_open(&self, id: BodyId) -> bool {
        self.bodies.get(id.0).is_some_and(|b| b.part != NIL && self.gates[b.part].state == GateState::Open as u8)
    }
    pub fn counts(&self) -> Counts {
        Counts {
            bodies: self.bodies.len(),
            damaged: self.hurts.len(),
            creatures: self.creatures.len(),
            moving: self.movers.len(),
            groups: self.groups.len(),
            nests: self.nests.len(),
            turrets: self.turrets.len(),
            shots: self.shots.len(),
            patches: self.patches.len(),
            polluted_chunks: self.rotation.iter().map(Vec::len).sum(),
        }
    }
}
