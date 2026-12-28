//! The classes of fighting: turrets, gates and radars.
//!
//! A turret's aiming and shooting is the combat crate's. Here it has its
//! magazines or its tap, from which it is loaded when the crate asks for
//! rounds, and its place on a power clock. Without anything to load it sleeps
//! on what would bring some.

use crate::action::Event;
use crate::circuits::Attach;
use crate::combat::{crate_clock, RadarRow};
use crate::entity::{Class, WaitKind};
use crate::inventory::InvId;
use crate::job::{job_len, ClockId, Job};
use crate::proto::*;
use crate::stats::Count;
use crate::world::World;
use tp_base::*;
use tp_fluid::TapId;

/// Shots' worth of fluid taken from the pipes at a time.
const FLUID_BATCH: u64 = 30;

impl World {
    pub(crate) fn turret_row(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Turret, i) => Some(i),
            _ => None,
        }
    }
    fn turret_data(&self, i: usize) -> &EntityData {
        let info = self.ents.info(self.combat.turrets[i].id).expect("row without entity");
        &self.protos.entities[info.proto.idx()].data
    }
    pub(crate) fn turret_draw(&self, i: usize) -> u64 {
        match self.turret_data(i) {
            EntityData::Turret { source, .. } => source.drain + self.combat.turrets[i].rate,
            _ => 0,
        }
    }
    /// It is on another clock. Without any it cannot shoot at all.
    pub(crate) fn turret_shift(&mut self, i: usize, clock: ClockId, delta: i64) {
        let row = &mut self.combat.turrets[i];
        row.clock = clock;
        self.combat.core.set_clock(row.body, crate_clock(clock), delta);
    }
    pub(crate) fn turret_set_tap(&mut self, i: usize, tap: TapId) {
        self.combat.turrets[i].tap = tap;
    }

    /// Give the crate rounds if it wants some, or sleep until there are any.
    pub(crate) fn turret_load(&mut self, i: usize) {
        let t = self.combat.turrets[i];
        if !t.wants {
            return;
        }
        let protos = self.protos.clone();
        if t.ammo.is_some() {
            let next = self.inv.slots(t.ammo).iter().find(|s| s.count > 0 && self.turret_eats(i, s.item)).copied();
            let Some(s) = next else { return self.sleep_link(t.id, 0, t.ammo, WaitKind::InvAdd) };
            self.inv.remove(&mut self.ents, t.ammo, 1, None, |x| x.holds(s.item, s.quality));
            self.count_item(t.id, Count::Used, ItemStack { count: 1, ..s.stack() });
            let rounds = protos.items[s.item.idx()].magazine_size.max(1);
            self.combat.turrets[i].wants = false;
            self.combat.core.give_rounds(t.body, protos.combat.ammo_of[&s.item], rounds);
        } else if t.tap.is_some() {
            let EntityData::Turret { fluid_per_shot, .. } = *self.turret_data(i) else { return };
            let per = fluid_per_shot.max(1);
            let Some(seg) = self.pipes.net.tap_segment(t.tap) else { return };
            let fluid = self.pipes.net.info(seg).fluid;
            let (Some(&first), known) = (protos.combat.fluid_ammo.keys().next(), protos.combat.fluid_ammo.get(&fluid)) else { return };
            let shots = known.map_or(0, |_| (self.pipes.net.available(t.tap, fluid) / per).min(FLUID_BATCH));
            match known.filter(|_| shots > 0) {
                Some(&ammo) => {
                    let used = self.pipes.net.take(t.tap, shots * per).amount;
                    self.count_fluid(t.id, fluid, 0, used);
                    self.combat.turrets[i].wants = false;
                    self.combat.core.give_rounds(t.body, ammo, shots as u32);
                }
                None => drop(self.pipes.net.wait_take(t.tap, if known.is_some() { fluid } else { first }, per)),
            }
        }
    }

    /// Whether an item is ammunition for this turret.
    pub(crate) fn turret_eats(&self, i: usize, item: ItemId) -> bool {
        let EntityData::Turret { ammo, .. } = self.turret_data(i) else { return false };
        let p = &self.protos.combat;
        let spec = p.ammo_of.get(&item).and_then(|a| p.ammo.get(a.idx()));
        spec.is_some_and(|a| a.category < 64 && ammo >> a.category & 1 != 0)
    }
    /// For `port_target`: magazines automation brings, up to a small stock.
    pub(crate) fn turret_port(&self, i: usize, item: ItemId, q: QualityId) -> Option<(InvId, u32, u32)> {
        let inv = self.combat.turrets[i].ammo;
        let EntityData::Turret { stock, .. } = *self.turret_data(i) else { return None };
        (inv.is_some() && self.turret_eats(i, item)).then(|| {
            let have: u32 = self.inv.slots(inv).iter().map(|s| s.count).sum();
            let stack = self.inv.stack_size(item);
            (inv, self.inv.space_for(inv, item, q, stack, stock.saturating_sub(have)), stack)
        })
    }
    pub(crate) fn turret_wants_any(&self, i: usize) -> bool {
        let inv = self.combat.turrets[i].ammo;
        let EntityData::Turret { stock, .. } = *self.turret_data(i) else { return false };
        inv.is_some() && self.inv.slots(inv).iter().map(|s| s.count).sum::<u32>() < stock
    }

    // --- circuits -----------------------------------------------------------------

    /// The condition of a turret or gate was looked at. A turret shoots only
    /// while it holds; a gate stays open while it does.
    pub(crate) fn combat_told(&mut self, id: EntityId) {
        let on = |a: &Attach| (!(a.wired && a.control.gated) || a.on, a.wired && a.control.gated && a.on);
        let (enabled, forced) = self.circ.row(id).map_or((true, false), on);
        let Some(&body) = self.combat.bodies.get(&id) else { return };
        match self.ents.locate(id) {
            Some((Class::Turret, _)) => self.combat.core.set_enabled(body, enabled),
            Some((Class::Gate, i)) if self.combat.gates[i].held != forced => {
                self.combat.gates[i].held = forced;
                self.combat.core.hold_gate(body, forced);
            }
            _ => {}
        }
    }

    // --- radars -------------------------------------------------------------------

    fn radar_data(&self, r: &RadarRow) -> (u64, u64, i32, i32) {
        let info = self.ents.info(r.id).expect("row without entity");
        match self.protos.entities[info.proto.idx()].data {
            EntityData::Radar { usage, sector, near, far, .. } => (usage, sector, near as i32, far as i32),
            _ => (0, 0, 0, 0),
        }
    }
    pub(crate) fn radar_draw(&self, i: usize) -> u64 {
        let info = self.ents.info(self.combat.radars[i].id).expect("row without entity");
        match &self.protos.entities[info.proto.idx()].data {
            EntityData::Radar { usage, source, .. } => usage + source.drain,
            _ => 0,
        }
    }
    pub(crate) fn radar_shift(&mut self, i: usize, clock: ClockId, delta: i64) {
        self.combat.radars[i].job.rehome(clock, delta);
        self.radar_restart(i);
    }
    fn radar_restart(&mut self, i: usize) {
        let r = self.combat.radars[i];
        if r.on {
            self.ents.bump_token(r.id);
            self.wait_for(r.id, &r.job);
        }
    }
    pub(crate) fn radar_wake(&mut self, i: usize) {
        let r = &self.combat.radars[i];
        if !r.on {
            let at = self.clocks.value(r.job.clock);
            self.radar_start(i, at);
        }
    }
    /// What is near takes a tick, every sector beyond its share of energy.
    fn radar_start(&mut self, i: usize, at: u64) {
        let r = self.combat.radars[i];
        let (usage, sector, near, far) = self.radar_data(&r);
        let len = match r.near {
            false => job_len(1.0),
            true if sector == 0 || usage == 0 || far <= near => {
                self.combat.radars[i].on = false;
                return;
            }
            true => job_len(sector as f64 / usage as f64),
        };
        let job = Job { start: at, end: at + len, clock: r.job.clock };
        let row = &mut self.combat.radars[i];
        (row.job, row.on) = (job, true);
        self.wait_for(r.id, &job);
    }
    pub(crate) fn radar_timer(&mut self, i: usize) {
        let r = self.combat.radars[i];
        if !r.on || !self.job_ready(r.id, &r.job) {
            return;
        }
        let (_, _, near, far) = self.radar_data(&r);
        let info = *self.ents.info(r.id).expect("row without entity");
        let (cx, cy) = info.pos.chunk();
        let mut see = |x: i32, y: i32, reach: i32| {
            self.seen.mark(info.force, info.surface, (x, y), reach as u8);
            self.events.push(Event::ChunksSeen { entity: r.id, surface: info.surface, cx: x, cy: y, reach: reach as u8 });
            let all = (-reach..=reach).flat_map(|j| (-reach..=reach).map(move |i| (x + i, y + j)));
            all.for_each(|c| self.want_chunk(info.surface, c));
        };
        if !r.near {
            see(cx, cy, near);
            self.combat.radars[i].near = true;
        } else {
            let edge = 2 * far + 1;
            let mut k = r.next as i32 % (edge * edge);
            let at = |k: i32| (k % edge - far, k / edge - far);
            while at(k).0.abs().max(at(k).1.abs()) <= near {
                k = (k + 1) % (edge * edge);
            }
            see(cx + at(k).0, cy + at(k).1, 0);
            self.combat.radars[i].next = ((k + 1) % (edge * edge)) as u32;
        }
        self.radar_start(i, r.job.end);
    }
    /// Resume part way through a sector, before the first tick.
    pub(crate) fn radar_restore(&mut self, i: usize, done: f64, next: u32) {
        let row = &mut self.combat.radars[i];
        (row.near, row.next) = (true, next);
        let at = self.clocks.value(row.job.clock);
        self.radar_start(i, at);
        let row = &mut self.combat.radars[i];
        if row.on {
            let gone = (f2i(row.job.length() as f64 * done).max(0) as u64).min(row.job.length());
            row.job.start = row.job.start.wrapping_sub(gone);
            row.job.end = row.job.end.wrapping_sub(gone);
            self.radar_restart(i);
        }
    }
}
