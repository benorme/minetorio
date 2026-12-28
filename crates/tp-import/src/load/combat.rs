//! Creatures, nests, defences, pollution, evolution and damage. All of it needs
//! the numbers of format 3; from an older bundle it stays what it was, counted
//! as waiting.
//!
//! Creatures are no entities of the world. They are kept back until every nest
//! is placed, and then enter with their nest, or with their group.

use super::*;
use tp_sim::combat_protos::{BodyId, HP};
use tp_sim::TurretSetup;

struct Beast {
    unit: u64,
    info: EntityInfo,
    nest: Option<u64>,
    /// Points.
    health: Option<f64>,
}
struct Party {
    members: Vec<u64>,
    at: Pos,
    goal: Option<(i32, i32)>,
    settle: bool,
}

#[derive(Default)]
pub(super) struct Fights {
    /// The bundle has the numbers for it.
    on: bool,
    /// The entity whose state is arriving is a creature.
    current: bool,
    beasts: Vec<Beast>,
    parties: Vec<Party>,
    /// Orientation of the current entity, and its opened magazine.
    facing: u16,
    opened: Option<(ItemId, u32)>,
}

impl Builder<'_> {
    /// Before the first surface.
    pub(super) fn combat_begin(&mut self) -> Result<(), ImportError> {
        self.fights.on = !self.names.protos.combat.bodies.is_empty();
        if !self.fights.on {
            return Ok(());
        }
        self.b.neutral(self.names.neutral);
        let Some(hive) = self.names.forces.find("enemy").map(|f| ForceId(f as u8)) else { return Ok(()) };
        let mut evolution: f64 = 0.0;
        self.bundle.read_global(Global::Forces, &mut |_: &At<'_>, r: &Record<'_>| {
            if let Record::Force(f) = r {
                if f.name == hive {
                    evolution = f.surfaces.iter().map(|s| s.1.evolution).fold(evolution, f64::max);
                }
            }
            Ok(())
        })?;
        self.b.hive(hive, evolution.min(1.0));
        self.summary.notes.push(format!("evolution is one number per force here: {evolution:.4}, the highest of its surfaces"));
        Ok(())
    }

    /// True if the entity is a creature, which is kept back.
    pub(super) fn combat_place(&mut self, p: &Placement, info: EntityInfo) -> bool {
        self.fights.facing = p.orientation;
        self.fights.opened = None;
        let creature = matches!(self.names.protos.entities[p.proto.idx()].data, EntityData::Creature { .. });
        self.fights.current = creature;
        if creature {
            self.fights.beasts.push(Beast { unit: p.unit, info, nest: None, health: p.health });
        }
        creature
    }
    pub(super) fn combat_creature(&mut self, c: &Conduct) -> bool {
        if self.fights.current {
            let own = self.fights.beasts.last_mut().expect("just placed");
            own.nest = c.nest.and_then(|n| n.unit());
        }
        self.fights.current
    }
    /// Damage of the current entity. False if the world cannot keep it.
    pub(super) fn combat_health(&mut self, points: f64) -> bool {
        let share = points / self.whole(self.cur.proto);
        self.fights.on && self.cur.id.is_some_and(|id| self.b.health(id, share))
    }
    /// Points of health of an undamaged one, at normal quality.
    fn whole(&self, p: EntityProtoId) -> f64 {
        let c = &self.names.protos.combat;
        c.body_of.get(&p).map_or(1.0, |b| c.bodies[b.idx()].health as f64 / HP as f64)
    }
    pub(super) fn combat_pollution(&mut self, c: &TileChunk) -> bool {
        if self.fights.on {
            self.b.pollution(self.surface, c.cx, c.cy, c.pollution);
        }
        self.fights.on
    }
    pub(super) fn combat_tree(&mut self, stage: u32, grey: Option<u32>) {
        if let Some(id) = self.cur.id.filter(|_| self.cur.class == Live::Tree) {
            self.b.tree(id, stage.saturating_sub(1).min(255) as u8, grey.map(|g| g.min(255) as u8));
        }
    }
    /// A magazine that is partly used is in the chamber, not in its slot.
    pub(super) fn combat_magazine(&mut self, row: &ItemRow<'_>) -> u32 {
        let whole = self.names.protos.items[row.item.idx()].magazine_size;
        let left = row.extra.as_ref().and_then(|e| e.ammo).filter(|n| *n < whole);
        self.fights.opened = left.map(|n| (row.item, n));
        row.count - left.is_some() as u32
    }

    /// State of a turret, nest, gate or radar. False if it is something else.
    pub(super) fn combat_state(&mut self, e: &Entity<'_>) -> bool {
        if self.fights.current {
            return true;
        }
        let Some(id) = self.cur.id else { return false };
        match (self.cur.class, &e.class) {
            (Live::Turret, Class::Turret(t)) => {
                let built = e.dir.0 as u16 * 4096;
                // Artillery states it as a part of a turn from the way it was built.
                let turned = t.relative_turret_orientation.map(|v| built.wrapping_add((f2i(v * 65536.0 + 0.5) & 0xFFFF) as u16));
                let aim = turned.or_else(|| (self.fights.facing != built).then_some(self.fights.facing));
                let listed = t.priority_targets.as_ref().map_or("[]", |j| j.0.get());
                let listed: Vec<String> = serde_json::from_str(listed).unwrap_or_default();
                let protos = &self.names.protos;
                let targets: Vec<EntityProtoId> = listed.iter().filter_map(|n| protos.entity(n)).collect();
                let missing = listed.len() - targets.len();
                self.summary.wait_n("turret priorities that name no prototype", missing);
                self.b.turret(id, TurretSetup { loaded: self.fights.opened.take(), aim, targets, only: t.ignore_unprioritised_targets });
            }
            (Live::Nest, Class::Creature(c)) => {
                let next = c.spawning_cooldown.map(|t| f2i(t.max(1.0)).min(u32::MAX as i64) as u32);
                self.b.nest(id, c.absorbed_pollution.unwrap_or(0.0), next);
            }
            (Live::Gate, Class::Wall(w)) if w.is_opened || w.is_opening => self.b.gate_open(id),
            (Live::Wall | Live::Gate, _) => {}
            _ => return false,
        }
        true
    }
    pub(super) fn combat_radar(&mut self, scanned: f64) {
        if let Some(id) = self.cur.id.filter(|_| self.cur.class == Live::Radar) {
            self.b.radar(id, scanned.clamp(0.0, 1.0), 0);
        }
    }

    pub(super) fn combat_party(&mut self, g: &UnitGroup) -> bool {
        if self.fights.on {
            let order = g.command.as_ref();
            // Named with whole tiles; groups travel by chunks.
            let goal = order.and_then(|c| c.destination).map(|d| d.chunk());
            self.fights.parties.push(Party {
                members: g.members.iter().filter_map(|m| m.unit()).collect(),
                at: Pos::new(g.x, g.y),
                goal,
                settle: order.and_then(|c| c.kind) == Some(CommandKind::BuildBase),
            });
        }
        self.fights.on
    }

    /// `units` is sorted by now.
    pub(super) fn finish_fights(&mut self) {
        let f = std::mem::take(&mut self.fights);
        let mut made: Vec<(u64, BodyId)> = vec![];
        for b in &f.beasts {
            let nest = b.nest.and_then(|n| find(&self.units, n));
            if b.nest.is_some() && nest.is_none() {
                self.summary.wait("creatures of a nest that is not there");
            }
            let EntityInfo { proto, surface, force, pos, .. } = b.info;
            match self.b.creature(proto, surface, force, pos, nest) {
                Some(body) => {
                    made.push((b.unit, body));
                    *self.summary.live.entry("Creature".into()).or_default() += 1;
                    if let Some(h) = b.health {
                        self.b.creature_health(body, h / self.whole(proto));
                    }
                }
                None => *self.summary.refused.entry("unit: not a creature".into()).or_default() += 1,
            }
        }
        made.sort_unstable();
        let mut done = std::collections::BTreeSet::new();
        for p in &f.parties {
            // A group inside another names its members again.
            let who = p.members.iter().filter(|u| done.insert(**u));
            let who: Vec<BodyId> = who.filter_map(|u| made.binary_search_by_key(u, |m| m.0).ok().map(|i| made[i].1)).collect();
            self.b.party(&who, p.at, p.goal, p.settle);
        }
    }
}
