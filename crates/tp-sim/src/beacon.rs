//! Beacons: modules whose effects reach the machines around.
//!
//! What a machine gets is worked out when a beacon or machine comes or goes,
//! when a beacon's modules change, and when its power comes on or fails.
//! Between those nothing here runs.

use crate::action::role;
use crate::entity::{Class, EntityInfo};
use crate::inventory::InvId;
use crate::job::ClockId;
use crate::proto::*;
use crate::surface::TileRect;
use crate::world::World;
use std::collections::BTreeMap;
use tp_base::*;

/// A beacon counts towards the number on a machine even when it is empty, as an
/// export shows. VERIFY: also when it has no power.
const IDLE_BEACONS_COUNT: bool = true;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct BeaconRow {
        pub id: EntityId,
        pub(crate) clock: ClockId,
        pub(crate) modules: InvId,
        /// It had power when its machines were last told.
        on: bool,
    }
}

state_struct! {
    #[derive(Clone, Debug)]
    struct Reached {
        /// Beacons that reach this machine, by id.
        by: Vec<EntityId>,
        sum: Effects,
    }
}

state_struct! {
    #[derive(Default)]
    pub struct Beacons {
        pub(crate) rows: Vec<BeaconRow>,
        machines: BTreeMap<EntityId, Reached>,
        /// A row was put on another clock since power was last looked at.
        pub(crate) moved: bool,
    }
}

fn takes_effects(c: Class) -> bool {
    matches!(c, Class::Crafter | Class::Drill | Class::Lab)
}

/// Rounds half away from zero.
fn whole(v: f64) -> i32 {
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 }).clamp(i32::MIN as i64, i32::MAX as i64) as i32
}

impl World {
    pub(crate) fn beacon_insert(&mut self, id: EntityId, data: &EntityData) {
        let EntityData::Beacon { module_slots, .. } = data else { return };
        let modules = self.inv.alloc(*module_slots, false);
        self.beacons.rows.push(BeaconRow { id, clock: ClockId::WORLD, modules, on: false });
    }

    pub(crate) fn beacon_remove(&mut self, i: usize, player: PlayerId) {
        let row = self.beacons.rows[i];
        self.give_all(row.modules, player);
        self.inv.release(&mut self.ents, row.modules);
        self.beacons.rows.swap_remove(i);
        if let Some(m) = self.beacons.rows.get(i) {
            self.ents.moved(m.id, i as u32);
        }
    }

    pub(crate) fn beacon_draw(&self, i: usize) -> u64 {
        let info = self.ents.info(self.beacons.rows[i].id).expect("row without entity");
        match &self.protos.entities[info.proto.idx()].data {
            EntityData::Beacon { usage, source, .. } => usage + source.drain,
            _ => 0,
        }
    }

    /// Tiles a beacon covers: so far from its edges.
    fn beacon_area(&self, info: &EntityInfo) -> TileRect {
        let reach = match self.protos.entities[info.proto.idx()].data {
            EntityData::Beacon { supply, .. } => supply / FX,
            _ => 0,
        };
        self.rect(info).grown(reach)
    }

    /// An entity has been put down (or turned): find who reaches whom.
    pub(crate) fn beacon_join(&mut self, id: EntityId) {
        let (Some((class, _)), Some(info)) = (self.ents.locate(id), self.ents.info(id).copied()) else { return };
        if class == Class::Beacon {
            let mut near = vec![];
            self.visit(info.surface, self.beacon_area(&info), |e, c, _| {
                if takes_effects(c) {
                    near.push(e);
                }
            });
            for e in near {
                self.beacon_link(e, id);
                self.beacon_sum(e);
            }
        } else if takes_effects(class) && !self.beacons.rows.is_empty() {
            let r = self.rect(&info);
            let mut near = vec![];
            self.visit(info.surface, r.grown(self.protos.max_beacon_reach()), |e, c, _| {
                if c == Class::Beacon {
                    near.push(e);
                }
            });
            near.retain(|b| {
                let a = self.beacon_area(self.ents.info(*b).expect("just seen"));
                a.x0 < r.x0 + r.w && r.x0 < a.x0 + a.w && a.y0 < r.y0 + r.h && r.y0 < a.y0 + a.h
            });
            if !near.is_empty() {
                near.into_iter().for_each(|b| self.beacon_link(id, b));
                self.beacon_sum(id);
            }
        }
    }
    fn beacon_link(&mut self, machine: EntityId, beacon: EntityId) {
        let m = self.beacons.machines.entry(machine).or_insert(Reached { by: vec![], sum: Effects::default() });
        if let Err(at) = m.by.binary_search(&beacon) {
            m.by.insert(at, beacon);
        }
    }

    /// An entity is about to go.
    pub(crate) fn beacon_leave(&mut self, id: EntityId) {
        self.beacons.machines.remove(&id);
        if let Some((Class::Beacon, _)) = self.ents.locate(id) {
            let mut left = vec![];
            self.beacon_machines(id, &mut left);
            left.sort_unstable();
            for e in left {
                if let Some(m) = self.beacons.machines.get_mut(&e) {
                    m.by.retain(|b| *b != id);
                }
                self.beacon_sum(e);
            }
        }
    }
    /// Add the machines a beacon reaches to `near`.
    fn beacon_machines(&self, id: EntityId, near: &mut Vec<EntityId>) {
        let Some(info) = self.ents.info(id) else { return };
        self.visit(info.surface, self.beacon_area(info), |e, c, _| {
            if takes_effects(c) && self.beacons.machines.get(&e).is_some_and(|m| m.by.binary_search(&id).is_ok()) {
                near.push(e);
            }
        });
    }

    /// Its modules changed.
    pub(crate) fn beacon_changed(&mut self, id: EntityId) {
        self.beacons_changed(&[id]);
    }
    /// Add up anew what the machines around some beacons get. Each does so
    /// once, however many of its beacons are among them.
    fn beacons_changed(&mut self, ids: &[EntityId]) {
        let mut near = vec![];
        ids.iter().for_each(|b| self.beacon_machines(*b, &mut near));
        near.sort_unstable();
        near.dedup();
        near.into_iter().for_each(|e| self.beacon_sum(e));
    }

    /// Clocks started or stopped, or beacons changed clocks.
    pub(crate) fn beacons_power(&mut self) {
        self.beacons.moved = false;
        let mut turned = vec![];
        for b in &mut self.beacons.rows {
            let on = self.clocks.step(b.clock) > 0;
            if std::mem::replace(&mut b.on, on) != on {
                turned.push(b.id);
            }
        }
        self.beacons_changed(&turned);
    }

    /// Add up what one machine gets and tell it if that is news.
    ///
    /// Each beacon gives the sum of its modules, times its efficiency, times the
    /// entry of its profile for the number of beacons there are.
    fn beacon_sum(&mut self, machine: EntityId) {
        let Some(m) = self.beacons.machines.get(&machine) else { return };
        let protos = self.protos.clone();
        let row = |b: EntityId| match self.ents.locate(b) {
            Some((Class::Beacon, i)) => (&self.beacons.rows[i], self.ents.info(b).expect("just located")),
            _ => unreachable!("beacons leave before they go"),
        };
        let counts = |b: EntityId| IDLE_BEACONS_COUNT || {
            let r = row(b).0;
            r.on && self.inv.slots(r.modules).iter().any(|s| s.count > 0)
        };
        let mut total = [0.0; 5];
        for &b in &m.by {
            let (r, info) = row(b);
            let EntityData::Beacon { effectivity, quality_bonus, profile, allowed, .. } = &protos.entities[info.proto.idx()].data else {
                continue;
            };
            if !r.on {
                continue;
            }
            let own_kind = protos.extra.own_kind_beacons.contains(&info.proto);
            let n = m.by.iter().filter(|o| counts(**o) && (!own_kind || row(**o).1.proto == info.proto)).count();
            let share = profile.get(n.clamp(1, profile.len().max(1)) - 1).copied().unwrap_or(1.0);
            let level = protos.qualities[info.quality.idx()].level as f64;
            let times = (effectivity + quality_bonus * level) * share;
            let e = self.module_effects(r.modules).masked(*allowed);
            let parts = [e.speed, e.consumption, e.productivity, e.quality, e.pollution];
            total.iter_mut().zip(parts).for_each(|(t, v)| *t += v as f64 * times);
        }
        let [speed, consumption, productivity, quality, pollution] = total.map(whole);
        let sum = Effects { speed, consumption, productivity, quality, pollution };
        let m = self.beacons.machines.get_mut(&machine).expect("found above");
        if m.sum != sum {
            m.sum = sum;
            self.set_beacon_effects(machine, sum);
        }
    }

    /// For the end of an import: beacons that have modules decide, whatever sums
    /// were given for the machines around them.
    pub(crate) fn beacons_settle(&mut self) {
        self.beacons_power();
        let live = |b: &EntityId| match self.ents.locate(*b) {
            Some((Class::Beacon, i)) => self.inv.slots(self.beacons.rows[i].modules).iter().any(|s| s.count > 0),
            _ => false,
        };
        let all: Vec<(EntityId, Effects)> =
            self.beacons.machines.iter().filter(|(_, m)| m.by.iter().any(live)).map(|(e, m)| (*e, m.sum)).collect();
        all.into_iter().for_each(|(e, sum)| self.set_beacon_effects(e, sum));
    }

    pub(crate) fn beacon_takes_module(&self, i: usize, item: ItemId) -> bool {
        let info = self.ents.info(self.beacons.rows[i].id).expect("row without entity");
        let EntityData::Beacon { allowed, .. } = self.protos.entities[info.proto.idx()].data else { return false };
        self.protos.items.get(item.idx()).is_some_and(|p| p.is_module && p.module.benefits() & !allowed == 0)
    }

    // --- views --------------------------------------------------------------------

    /// Beacons that reach a machine, and what they add up to.
    pub fn beacons_on(&self, machine: EntityId) -> Option<(&[EntityId], Effects)> {
        self.beacons.machines.get(&machine).map(|m| (&m.by[..], m.sum))
    }
    /// Whether a beacon has power, and its modules.
    pub fn beacon_view(&self, id: EntityId) -> Option<(bool, &[crate::Slot])> {
        let Some((Class::Beacon, i)) = self.ents.locate(id) else { return None };
        Some((self.clocks.step(self.beacons.rows[i].clock) > 0, self.slots(id, role::MODULES)?))
    }
}

impl crate::WorldBuilder {
    /// Place a beacon with modules, slot by slot.
    pub fn beacon(&mut self, info: EntityInfo, modules: &[ItemStack]) -> Result<EntityId, crate::Reject> {
        let id = self.entity(info)?;
        for (k, st) in modules.iter().enumerate().filter(|m| m.1.count > 0) {
            self.slot(id, role::MODULES, k as u16, *st);
        }
        Ok(id)
    }
}
