//! What the renderer and the GUI read about fighting. Rectangle calls cost what
//! is in the rectangle and allocate nothing; their order is not defined.

use crate::combat::Beam;
use crate::combat_protos::*;
use crate::entity::Class;
use crate::job::CLOCK_ONE;
use crate::proto::EntityData;
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;

/// A creature as of the last tick.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CreatureSeen {
    /// Its number while it lives; used again later.
    pub body: BodyId,
    /// Goes up by one whenever `body` is used again; wraps.
    pub life: u8,
    pub proto: EntityProtoId,
    pub force: ForceId,
    pub pos: Pos,
    /// Units moved in the last tick.
    pub vel: Pos,
    /// 65536 per turn, clockwise from north.
    pub facing: u16,
    pub state: State,
    /// Share of its health, `0..=65536`.
    pub health: u32,
    /// In `State::Strike`: `World::now` when it strikes next, and the ticks from
    /// one blow to the next.
    pub strike: Tick,
    pub pause: u32,
}

/// A projectile in the air.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Flight {
    /// Used again later, never with the same `depart`.
    pub id: u32,
    pub force: ForceId,
    pub shot: ShotSpecId,
    /// `World::now` when it left and when it lands.
    pub depart: Tick,
    pub arrive: Tick,
    pub from: Pos,
    pub to: Pos,
    /// Now, on the straight line between them.
    pub pos: Pos,
    /// Done part of the way, `0..=65536`.
    pub progress: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct TurretSeen {
    /// 65536 per turn, clockwise from north.
    pub facing: u16,
    pub target: Option<Pos>,
    /// Rounds in the chamber, besides its magazines.
    pub rounds: u32,
    pub unfolded: bool,
    /// Speed of its clock in the last tick, `0..=CLOCK_ONE`; full for those
    /// that need no electricity.
    pub power: u32,
    /// Drawn now, micro-joules per tick.
    pub draw: u64,
    /// Asked for ammunition and got none.
    pub empty: bool,
    /// What it finished off since it was built, friend or foe, and all the damage it
    /// did, in [`HP`](crate::combat_protos::HP).
    pub kills: u32,
    pub dealt: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct NestSeen {
    /// In [`POLLUTION`].
    pub absorbed: u64,
    pub creatures: u32,
}

fn area(r: TileRect) -> Rect {
    Rect { min: Pos::new(r.x0 * FX, r.y0 * FX), max: Pos::new((r.x0 + r.w) * FX - 1, (r.y0 + r.h) * FX - 1) }
}

impl World {
    pub fn visit_creatures(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(CreatureSeen)) {
        self.combat.core.creatures_in(s, area(r), |c| f(self.creature_seen(&c)));
    }
    pub fn creature(&self, id: BodyId) -> Option<CreatureSeen> {
        self.combat.core.creature(id).map(|c| self.creature_seen(&c))
    }
    fn creature_seen(&self, c: &CreatureView) -> CreatureSeen {
        let p = &self.protos.combat;
        let spec = &p.creatures[c.spec.idx()];
        CreatureSeen {
            body: c.body,
            life: c.life,
            proto: p.creature_protos[c.spec.idx()],
            force: c.force,
            pos: c.pos,
            vel: c.vel,
            facing: c.facing,
            state: c.state,
            health: share(c.health, p.bodies[spec.body.idx()].health),
            strike: c.strike,
            pause: c.pause,
        }
    }
    /// Before a tick: `creature_changes` then tells of creatures inside `eyes`.
    /// Changes nothing about the world.
    pub fn watch_creatures(&mut self, eyes: impl Iterator<Item = (SurfaceId, TileRect)>) {
        self.combat.core.watch(eyes.map(|(s, r)| (s, area(r))));
    }
    /// Chunks in which a creature looks different since then, some more than
    /// once; see `Combat::seen`.
    pub fn creature_changes(&self) -> &[(SurfaceId, (i32, i32))] {
        self.combat.core.seen()
    }
    /// Projectiles in the air, on all surfaces.
    pub fn shot_count(&self) -> usize {
        self.combat.core.shot_count()
    }
    /// Projectiles whose way crosses `r`.
    pub fn visit_shots(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(Flight)) {
        self.combat.core.shots_in(s, area(r), |v| {
            // The crate's clock is that of the last tick run, plus one.
            let (gone, whole) = (self.now.saturating_sub(v.depart), (v.arrive - v.depart).max(1));
            let progress = (gone.min(whole) * 65536 / whole) as u32;
            let on = |a: i32, b: i32| a + ((b - a) as i64 * progress as i64 / 65536) as i32;
            let pos = Pos::new(on(v.from.x, v.to.x), on(v.from.y, v.to.y));
            let ShotView { id, force, shot, depart, arrive, from, to } = v;
            f(Flight { id, force, shot, depart, arrive, from, to, pos, progress });
        });
    }
    /// Shots of the last tick that hit at once and touch `r`.
    pub fn visit_beams(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(&Beam)) {
        let a = area(r);
        let over = |p: i32, q: i32, lo: i32, hi: i32| p.min(q) <= hi && p.max(q) >= lo;
        for b in self.combat.beams.iter().filter(|b| b.surface == s) {
            if over(b.from.x, b.to.x, a.min.x, a.max.x) && over(b.from.y, b.to.y, a.min.y, a.max.y) {
                f(b);
            }
        }
    }

    /// Pollution of a chunk in [`POLLUTION`], as of its last visit.
    pub fn pollution_at(&self, s: SurfaceId, cx: i32, cy: i32) -> u64 {
        self.combat.core.pollution(s, cx, cy)
    }
    /// Polluted chunks in an inclusive rectangle of chunks.
    pub fn visit_pollution(&self, s: SurfaceId, min: (i32, i32), max: (i32, i32), f: impl FnMut(i32, i32, u64)) {
        self.combat.core.pollution_in(s, min, max, f);
    }
    /// Given off by a machine now, per tick in [`POLLUTION`].
    pub fn emission(&self, id: EntityId) -> u64 {
        self.combat.emits(id)
    }
    /// 0..1.
    pub fn evolution(&self, f: ForceId) -> f64 {
        if f.idx() < MAX_FORCES { self.combat.core.evolution(f) as f64 / EVOLUTION_ONE as f64 } else { 0.0 }
    }
    pub fn is_hive(&self, f: ForceId) -> bool {
        self.combat.is_hive(f)
    }

    /// Health and full health of an entity, in [`HP`]; `None` if nothing can
    /// hurt it.
    pub fn health(&self, id: EntityId) -> Option<(u64, u64)> {
        if let Some(&b) = self.combat.bodies.get(&id) {
            return Some((self.combat.core.health(b), self.combat.core.max_health(b)));
        }
        let p = &self.protos.combat;
        let full = p.bodies.get(p.body_of.get(&self.ents.info(id)?.proto)?.idx())?.health;
        Some((full, full))
    }
    /// Damaged entities in `r` with the share of health they have left,
    /// `0..=65536`.
    pub fn visit_damaged(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(EntityId, u32)) {
        if self.combat.mends.is_empty() {
            return;
        }
        self.visit(s, r, |id, _, _| {
            if self.combat.mends.contains_key(&id) {
                let (health, full) = self.health(id).expect("it was hurt");
                f(id, share(health, full));
            }
        });
    }

    /// The crate's name for a turret, for `World::combat`.
    pub fn turret_body(&self, id: EntityId) -> Option<BodyId> {
        self.turret_row(id).map(|i| self.combat.turrets[i].body)
    }
    pub fn turret_view(&self, id: EntityId) -> Option<TurretSeen> {
        let i = self.turret_row(id)?;
        let row = &self.combat.turrets[i];
        let v = self.combat.core.turret(row.body)?;
        let electric = matches!(&self.protos.entities[self.ents.info(id)?.proto.idx()].data,
            EntityData::Turret { source, .. } if source.kind == crate::proto::source::ELECTRIC);
        Some(TurretSeen {
            facing: v.aim,
            target: v.target.and_then(|t| self.combat.core.body(t)).map(|t| t.0),
            rounds: v.rounds,
            unfolded: v.unfolded,
            power: if electric { self.clocks.step(row.clock) } else { CLOCK_ONE } as u32,
            draw: self.turret_draw(i),
            empty: row.wants && (row.ammo.is_some() || row.tap.is_some()),
            kills: v.kills,
            dealt: v.dealt,
        })
    }
    /// Targets a turret was told to prefer, and whether it spares the rest.
    pub fn turret_priority(&self, id: EntityId) -> Option<(&[EntityProtoId], bool)> {
        self.combat.priorities.get(&id).map(|p| (&p.0[..], p.1))
    }
    pub fn gate_is_open(&self, id: EntityId) -> bool {
        self.combat.bodies.get(&id).is_some_and(|b| self.combat.core.gate_open(*b))
    }
    pub fn nest_view(&self, id: EntityId) -> Option<NestSeen> {
        let (absorbed, n) = self.combat.core.nest(*self.combat.bodies.get(&id)?)?;
        Some(NestSeen { absorbed, creatures: n as u32 })
    }
    /// Part of the present sector a radar has scanned, in 1/65536; `None` if it
    /// scans nothing.
    pub fn radar_progress(&self, id: EntityId) -> Option<u32> {
        let Some((Class::Radar, i)) = self.ents.locate(id) else { return None };
        let r = &self.combat.radars[i];
        (r.on && r.near).then(|| r.job.progress(self.clocks.value(r.job.clock)))
    }
    pub fn tree_stage(&self, id: EntityId) -> Option<u8> {
        match self.ents.locate(id)? {
            (Class::Tree, i) => Some(self.combat.trees[i].stage),
            _ => None,
        }
    }
    /// How grey dirty air has turned a tree, from 0 to `tune::TREE_GREY`.
    pub fn tree_grey(&self, id: EntityId) -> Option<u8> {
        match self.ents.locate(id)? {
            (Class::Tree, i) => Some(self.combat.trees[i].grey),
            _ => None,
        }
    }
    /// The crate itself, for tests and tools.
    pub fn combat(&self) -> &Combat {
        &self.combat.core
    }
}

fn share(part: u64, whole: u64) -> u32 {
    (part as u128 * 65536 / whole.max(1) as u128).min(65536) as u32
}
