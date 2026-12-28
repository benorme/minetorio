//! `WorldBuilder` methods for pollution, creatures and defences.
//!
//! Order: `hive` and `neutral` before any entity, for whoever is hostile
//! decides what is watched. Then place turrets, walls, gates, radars, nests and
//! trees with `WorldBuilder::entity` like any others; what is here comes on top.
//! Creatures come after their nest. Magazines go into `role::AMMO` with
//! `WorldBuilder::slot`, turret conditions through `WorldBuilder::control`.
//!
//! The specs behind all this are `Prototypes::combat`; see `combat_protos.rs`.

use crate::action::role;
use crate::build::WorldBuilder;
use crate::combat_protos::*;
use crate::entity::Class;
use crate::proto::EntityData;
use crate::tune;
use tp_base::*;

/// Saved state of a turret besides its magazines.
#[derive(Clone, Debug, Default)]
pub struct TurretSetup {
    /// The magazine it is shooting from, or its fluid, and rounds left in it.
    /// Not to be counted in its slots as well.
    pub loaded: Option<(ItemId, u32)>,
    /// Where it points, 65536 per turn, if not the way it was built.
    pub aim: Option<u16>,
    /// Targets it prefers, best first, and whether it spares all others.
    pub targets: Vec<EntityProtoId>,
    pub only: bool,
}

/// A fraction in the units of evolution or pollution.
fn units(v: f64, one: u64) -> u64 {
    f2i(v.max(0.0) * one as f64 + 0.5).max(0) as u64
}

impl WorldBuilder {
    /// A force whose creatures attack all others. `evolution` is 0..1.
    pub fn hive(&mut self, f: ForceId, evolution: f64) {
        let ok = f.idx() < MAX_FORCES;
        self.count(ok);
        if ok {
            self.w.make_hive(f, units(evolution, EVOLUTION_ONE));
        }
    }
    /// A force that nobody attacks: that of trees and rocks.
    pub fn neutral(&mut self, f: ForceId) {
        self.w.make_neutral(f);
    }
    /// Whether what a force loses is planned anew for its robots.
    pub fn rebuild(&mut self, f: ForceId, on: bool) {
        let b = if f.idx() < MAX_FORCES { 1 << f.0 } else { 0 };
        self.w.combat.rebuild = if on { self.w.combat.rebuild | b } else { self.w.combat.rebuild & !b };
    }
    /// Pollution in the air of a chunk, in the game's units.
    pub fn pollution(&mut self, s: SurfaceId, cx: i32, cy: i32, amount: f64) {
        self.w.combat.core.add_pollution(s, cx, cy, units(amount, POLLUTION));
    }
    /// State of a nest: pollution it has absorbed and not spent, and the ticks
    /// until it hatches another creature if it has room.
    pub fn nest(&mut self, id: EntityId, absorbed: f64, next: Option<u32>) {
        let body = match self.w.ents.locate(id) {
            Some((Class::Nest, _)) => self.w.combat.bodies.get(&id).copied(),
            _ => None,
        };
        if let Some(b) = body {
            self.w.combat.core.restore_nest(b, units(absorbed, POLLUTION), next);
        }
        self.count(body.is_some());
    }
    /// A resting creature, and the nest that keeps it. `None` if the prototype
    /// is not a creature.
    pub fn creature(&mut self, proto: EntityProtoId, s: SurfaceId, f: ForceId, pos: Pos, nest: Option<EntityId>) -> Option<BodyId> {
        let known = |e: &EntityId| matches!(self.w.ents.locate(*e), Some((Class::Nest, _)));
        let home = nest.filter(known).map(|e| self.w.combat.bodies[&e]);
        let ok = s.idx() < self.w.surfaces.len() && f.idx() < MAX_FORCES && home.is_some() == nest.is_some();
        let made = ok.then(|| self.w.add_creature(proto, s, f, pos, home)).flatten();
        self.count(made.is_some());
        made
    }
    /// Creatures without a nest that make one party: gathering around `at`, or on
    /// their way to a chunk to attack or (`settle`) to build a nest there.
    pub fn party(&mut self, members: &[BodyId], at: Pos, goal: Option<(i32, i32)>, settle: bool) {
        self.w.combat.core.restore_group(members, at, goal.map(|(x, y)| Pos::new(x, y)), settle);
    }
    /// Health a creature has left, 0..1.
    pub fn creature_health(&mut self, body: BodyId, share: f64) {
        let full = self.w.combat.core.max_health(body);
        self.w.combat.core.set_health(body, units(share.min(1.0), full).min(full));
    }
    pub fn turret(&mut self, id: EntityId, t: TurretSetup) {
        let Some(i) = self.w.turret_row(id) else { return self.count(false) };
        let body = self.w.combat.turrets[i].body;
        if let Some((item, rounds)) = t.loaded.filter(|l| l.1 > 0) {
            let ok = self.w.turret_eats(i, item);
            if ok {
                self.w.combat.core.give_rounds(body, self.w.protos.combat.ammo_of[&item], rounds);
                self.w.combat.turrets[i].wants = false;
            }
            self.count(ok);
        }
        if let Some(aim) = t.aim {
            self.w.combat.core.set_aim(body, aim);
        }
        if !t.targets.is_empty() || t.only {
            let ok = self.w.set_priority(id, t.targets, t.only).is_ok();
            self.count(ok);
        }
    }
    /// Health that is left of a damaged entity, 0..1. `finish`
    /// asks for its repair. False if nothing can hurt such an entity.
    pub fn health(&mut self, id: EntityId, share: f64) -> bool {
        let body = self.w.enter_body(id);
        if let Some(b) = body {
            let full = self.w.combat.core.max_health(b);
            self.w.combat.core.set_health(b, units(share.min(1.0), full).min(full));
            if share < 1.0 {
                self.w.hurt(id);
            }
        }
        body.is_some()
    }
    /// A gate that stands open. It closes by itself.
    pub fn gate_open(&mut self, id: EntityId) {
        let is = matches!(self.w.ents.locate(id), Some((Class::Gate, _)));
        let body = self.w.combat.bodies.get(&id).copied().filter(|_| is);
        if let Some(b) = body {
            self.w.combat.core.set_gate_open(b);
        }
        self.count(body.is_some());
    }
    /// Finished part (0..1) of the sector a radar is scanning, and which one
    /// that is, row by row through its square (zero if not known).
    pub fn radar(&mut self, id: EntityId, done: f64, sector: u32) {
        match self.w.ents.locate(id) {
            Some((Class::Radar, i)) => self.w.radar_restore(i, done, sector),
            _ => self.count(false),
        }
    }
    /// The leaves a tree has lost, in stages, and how grey it is. An export
    /// that does not tell the latter is given the greatest where all trees
    /// were, by the air read so far.
    pub fn tree(&mut self, id: EntityId, stage: u8, grey: Option<u8>) {
        let i = match self.w.ents.locate(id) {
            Some((Class::Tree, i)) => i,
            _ => return self.count(false),
        };
        let EntityData::Tree { stages } = self.w.protos.entities[self.w.ents.info(id).expect("located").proto.idx()].data else { return };
        let info = self.w.ents.info(id).expect("located");
        let (cx, cy) = info.pos.chunk();
        let row = &mut self.w.combat.trees[i];
        row.stage = stage.min(stages.saturating_sub(1));
        let grey = grey.unwrap_or_else(|| {
            let thick = self.w.combat.core.pollution(info.surface, cx, cy) >= tune::TREE_SPENT_AIR;
            if thick && row.stage > 0 { tune::TREE_GREY } else { 0 }
        });
        row.grey = grey.min(tune::TREE_GREY);
        self.w.combat.groves.remove(&(info.surface.0, (cx, cy)));
    }
    /// The slot role of magazines, for `WorldBuilder::slot`.
    pub const AMMO: u8 = role::AMMO;

    /// Near the end of `finish`: robots are in place.
    pub(crate) fn finish_combat(&mut self) {
        self.w.combat.look = false;
        self.w.post_repairs();
        self.w.combat_settle();
        self.w.events.clear();
        self.w.file_wakes(false);
    }
}
