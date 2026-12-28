//! Views for the renderer and the GUI. Rectangle queries cost what is in the
//! rectangle; the order of the results is not defined.

use crate::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CreatureView {
    pub body: BodyId,
    pub spec: CreatureSpecId,
    pub force: ForceId,
    pub pos: Pos,
    /// Movement in the last tick, to interpolate and to turn it.
    pub vel: Pos,
    pub state: State,
    pub health: u64,
    /// What it is after, if that still lives.
    pub target: Option<BodyId>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ShotView {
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
        CreatureView {
            body: BodyId(id),
            spec: c.spec,
            force: ForceId(b.force),
            pos: b.pos,
            vel: c.vel,
            state: State::from_u8(c.state).unwrap(),
            health: self.health_of(b),
            target: self.deref(c.target).map(|_| BodyId(c.target.id)),
        }
    }
    pub fn creature(&self, id: BodyId) -> Option<CreatureView> {
        self.bodies.get(id.0).filter(|b| b.kind == Kind::Creature as u8).map(|_| self.creature_view(id.0))
    }
    /// Creatures whose centre is in a rectangle.
    pub fn creatures_in(&self, surface: SurfaceId, r: Rect, mut f: impl FnMut(CreatureView)) {
        self.index.in_rect(surface.0, class::CREATURE.trailing_zeros() as u8, r, |id, _| f(self.creature_view(id)));
    }
    /// Projectiles whose flight may cross a rectangle.
    pub fn shots_in(&self, surface: SurfaceId, r: Rect, mut f: impl FnMut(ShotView)) {
        let mut show = |i: u32| {
            let s = &self.shots[i];
            let homing = self.shot_specs[s.shot.idx()].homing;
            let to = self.deref(s.target).filter(|_| homing).map_or(s.to, |t| t.pos);
            let (lo, hi) = (Pos::new(s.from.x.min(to.x), s.from.y.min(to.y)), Pos::new(s.from.x.max(to.x), s.from.y.max(to.y)));
            if lo.x <= r.max.x && hi.x >= r.min.x && lo.y <= r.max.y && hi.y >= r.min.y {
                f(ShotView { shot: s.shot, from: s.from, to, depart: s.depart, arrive: s.arrive });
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
