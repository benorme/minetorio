//! Labs. Every kind of pack wears down at its own pace while a lab works, and a
//! new one is opened when it is gone. One job runs until the next pack is used
//! up; the force is credited when it ends.

use crate::action::Event;
use crate::entity::{Class, EntityInfo, WaitKind};
use crate::force::UNIT;
use crate::inventory::{InvId, RangePool, Slot};
use crate::job::{job_len, job_len_up, ClockId, Job, CLOCK_ONE};
use crate::proto::*;
use crate::stats::Count;
use crate::world::World;
use tp_base::*;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum LabState {
    NoResearch = 0,
    WaitPacks = 1,
    Working = 2,
}
use LabState::*;

/// A whole pack, as opened packs are counted.
const PACK: u32 = 1 << 30;

state_struct! {
    #[repr(align(64))]
    #[derive(Clone, Copy, Debug)]
    pub struct Hot {
        pub(crate) job: Job,
        pub(crate) id: EntityId,
        pub(crate) input: InvId,
        /// Clock units per second of research.
        second: u64,
        /// Start of what will be left of the opened pack of each kind when the
        /// job ends, in 1/`PACK`.
        opened: u32,
        /// Productivity on top of each unit, basis points.
        bonus: u32,
        tech: TechId,
        stat_row: u16,
        state: u8,
    }
}
const _: () = assert!(size_of::<Hot>() == 64);

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct Cold {
        draw_working: u64,
        draw_idle: u64,
        pub(crate) modules: InvId,
        beacon: Effects,
    }
}
state_struct! {
    #[derive(Default)]
    pub struct Labs {
        pub(crate) hot: Vec<Hot>,
        pub(crate) cold: Vec<Cold>,
        opened: RangePool<u32>,
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct LabView {
    pub state: LabState,
    pub tech: TechId,
    /// Current unit, in 1/65536.
    pub progress: u32,
    /// Time for a unit in clock units.
    pub unit_len: u64,
    pub clock: ClockId,
    pub draw: u64,
}

impl World {
    fn lab_inputs<'a>(&self, protos: &'a Prototypes, i: usize) -> (&'a [ItemId], u32) {
        let info = self.ents.info(self.labs.hot[i].id).expect("row without entity");
        match &protos.entities[info.proto.idx()].data {
            EntityData::Lab { inputs, drain_percent, .. } => (inputs, *drain_percent),
            _ => (&[], 100),
        }
    }

    pub(crate) fn lab_insert(&mut self, id: EntityId, info: &EntityInfo, data: &EntityData) {
        let EntityData::Lab { inputs, module_slots, .. } = data else { return };
        let input = self.inv.alloc(inputs.len() as u16, false);
        let modules = if *module_slots > 0 { self.inv.alloc(*module_slots, false) } else { InvId::NONE };
        for (k, item) in inputs.iter().enumerate() {
            // Each kind of pack has its own slot.
            self.inv.set_filter(&mut self.ents, input, k as u16, *item);
        }
        let stat_row = self.stats.row(info.surface, info.force);
        self.labs.hot.push(Hot {
            job: Job::idle(ClockId::WORLD, CLOCK_ONE),
            id,
            input,
            second: CLOCK_ONE,
            opened: self.labs.opened.alloc(inputs.len() as u32, 0),
            bonus: 0,
            tech: TechId::NONE,
            stat_row,
            state: NoResearch as u8,
        });
        self.labs.cold.push(Cold { draw_working: 0, draw_idle: 0, modules, beacon: Effects::default() });
        self.lab_refresh(self.labs.hot.len() - 1);
        self.ents.enqueue(id);
    }

    pub(crate) fn lab_remove(&mut self, i: usize, player: PlayerId) {
        let (h, c) = (self.labs.hot[i], self.labs.cold[i]);
        let n = self.inv.slots(h.input).len() as u32;
        for inv in [h.input, c.modules] {
            self.give_all(inv, player);
            self.inv.release(&mut self.ents, inv);
        }
        self.labs.opened.free(h.opened, n);
        self.labs.hot.swap_remove(i);
        self.labs.cold.swap_remove(i);
        if let Some(m) = self.labs.hot.get(i) {
            self.ents.moved(m.id, i as u32);
        }
    }

    pub(crate) fn lab_refresh(&mut self, i: usize) {
        let protos = self.protos.clone();
        let h = self.labs.hot[i];
        let info = *self.ents.info(h.id).expect("row without entity");
        let EntityData::Lab { speed, usage, source, allowed, base, .. } = &protos.entities[info.proto.idx()].data else {
            return;
        };
        let mut e = self.module_effects(self.labs.cold[i].modules);
        e.add(&self.labs.cold[i].beacon);
        let mut e = e.masked(*allowed);
        e.add(base);
        let b = self.bonuses(info.force);
        let (more_speed, more_yield) = (b.lab_speed, b.lab_productivity);
        let frac = |v: i32| v as f64 / BP as f64;
        let power = frac(protos.qualities[info.quality.idx()].power);
        // Research adds to the machine's own speed, modules multiply it.
        let speed = speed * power * (1.0 + frac(more_speed)) * frac((BP + e.speed).max(BP / 5));
        let second = job_len(TICKS_PER_SECOND as f64 / speed);
        let working = (*usage as u128 * (BP + e.consumption).max(BP / 5) as u128 / BP as u128) as u64;
        let electric = source.kind == source::ELECTRIC;
        let c = &mut self.labs.cold[i];
        (c.draw_idle, c.draw_working) = if electric { (source.drain, source.drain + working) } else { (0, 0) };
        self.labs.hot[i].bonus = (e.productivity + more_yield).max(0) as u32;
        if second != h.second {
            self.labs.hot[i].second = second;
            if h.state == Working as u8 {
                let len = (h.job.length() as u128 * second as u128 / h.second as u128).max(1) as u64;
                let job = &mut self.labs.hot[i].job;
                job.rescale(self.clocks.value(job.clock), len);
                self.lab_restart_timer(i);
            }
        }
        let draw = self.lab_draw(i);
        self.grid.set_draw(h.id, draw);
    }

    pub(crate) fn lab_draw(&self, i: usize) -> u64 {
        let c = &self.labs.cold[i];
        if self.labs.hot[i].state == Working as u8 { c.draw_working } else { c.draw_idle }
    }

    pub(crate) fn lab_restart_timer(&mut self, i: usize) {
        let h = self.labs.hot[i];
        if h.state == Working as u8 {
            self.ents.bump_token(h.id);
            self.wait_for(h.id, &h.job);
        }
    }

    pub(crate) fn lab_wake(&mut self, i: usize) {
        let h = self.labs.hot[i];
        let clock = self.clocks.value(h.job.clock);
        let mut on = if h.state == Working as u8 {
            if !h.job.done(clock) {
                return;
            }
            self.lab_finish(i)
        } else {
            // The tick it starts in counts already.
            self.lab_start(i, (clock + 1).saturating_sub(self.clocks.step(h.job.clock)))
        };
        while on && self.labs.hot[i].job.done(clock) {
            on = self.lab_finish(i);
        }
        if on {
            let h = self.labs.hot[i];
            self.wait_for(h.id, &h.job);
        }
    }

    pub(crate) fn lab_timer(&mut self, i: usize) {
        let h = self.labs.hot[i];
        if self.job_ready(h.id, &h.job) {
            self.ents.enqueue(h.id);
        }
    }

    fn lab_finish(&mut self, i: usize) -> bool {
        let h = self.labs.hot[i];
        let force = self.ents.info(h.id).expect("row without entity").force;
        let unit = (h.second as f64 * self.protos.techs[h.tech.idx()].time).max(1.0);
        let done = f2i((UNIT + h.bonus as u64) as f64 * h.job.length() as f64 / unit + 0.5) as u64;
        if self.credit_research(force, h.tech, done) {
            self.stats.add(h.stat_row, Count::Science, h.tech.idx(), (done as u128 * 65536 / UNIT as u128) as u64);
        }
        self.lab_start(i, h.job.end)
    }

    /// Clock units a pack lasts when a unit of research takes `n` of its kind.
    fn pack_life(second: u64, time: f64, n: u32, drain: u32) -> u64 {
        job_len_up(second as f64 / CLOCK_ONE as f64 * time / n.max(1) as f64 * 100.0 / drain.max(1) as f64)
    }

    /// Begin at clock value `at`, or record why not. The caller sets the timer.
    fn lab_start(&mut self, i: usize, at: u64) -> bool {
        let protos = self.protos.clone();
        let h = self.labs.hot[i];
        let force = self.ents.info(h.id).expect("row without entity").force;
        let tech = self.force(force).map_or(TechId::NONE, |f| f.current);
        let was = h.state;
        let (inputs, drain) = self.lab_inputs(&protos, i);
        // Woken by `set_research` when there is something to do.
        let mut state = NoResearch;
        if let Some(t) = protos.techs.get(tech.idx()) {
            let slot_of = |item: ItemId| inputs.iter().position(|x| *x == item);
            let slots = self.inv.slots(h.input);
            let opened = &mut self.labs.opened.data[h.opened as usize..][..inputs.len()];
            let ready = t.packs.iter().all(|&(item, _)| slot_of(item).is_some_and(|k| opened[k] > 0 || slots[k].count > 0));
            if ready {
                state = Working;
                let mut len = u64::MAX;
                let mut used = false;
                for &(item, n) in &t.packs {
                    let k = slot_of(item).expect("checked above");
                    if opened[k] == 0 {
                        opened[k] = PACK;
                        used = true;
                        let s = &mut self.inv.slots_mut(h.input)[k];
                        s.count -= 1;
                        let quality = s.quality;
                        if s.count == 0 {
                            *s = Slot::EMPTY;
                        }
                        self.stats.add_item(h.stat_row, Count::Used, item, quality, 1);
                    }
                    let life = Self::pack_life(h.second, t.time, n, drain);
                    len = len.min((life as u128 * opened[k] as u128).div_ceil(PACK as u128) as u64);
                }
                for &(item, n) in &t.packs {
                    let k = slot_of(item).expect("checked above");
                    let life = Self::pack_life(h.second, t.time, n, drain);
                    opened[k] = opened[k].saturating_sub((len as u128 * PACK as u128 / life as u128) as u32);
                    // Rounding must not leave a sliver.
                    if (life as u128 * opened[k] as u128) < PACK as u128 * 64 {
                        opened[k] = 0;
                    }
                }
                if used {
                    self.inv.wake_remove(&mut self.ents, h.input);
                }
                self.labs.hot[i].job = Job { start: at, end: at + len.max(1), clock: h.job.clock };
                self.labs.hot[i].tech = tech;
            } else {
                state = WaitPacks;
                self.sleep_link(h.id, 0, h.input, WaitKind::InvAdd);
            }
        }
        self.labs.hot[i].state = state as u8;
        if (was == Working as u8) != (state == Working) {
            let draw = self.lab_draw(i);
            self.grid.set_draw(h.id, draw);
        }
        state == Working
    }

    /// Basis points left of the opened pack in each slot; set by the importer.
    pub(crate) fn lab_set_opened(&mut self, i: usize, slot: usize, bp: u32) {
        let h = self.labs.hot[i];
        if slot < self.inv.slots(h.input).len() {
            let left = bp.min(BP as u32) as u64 * PACK as u64 / BP as u64;
            self.labs.opened.data[h.opened as usize + slot] = left as u32;
        }
    }
    /// What is left of the opened pack in a slot, in 1/65536.
    pub fn lab_opened(&self, id: EntityId, slot: usize) -> Option<u32> {
        let Some((Class::Lab, i)) = self.ents.locate(id) else { return None };
        let h = &self.labs.hot[i];
        let item = self.inv.filter(h.input, slot as u16);
        let mut left = *self.labs.opened.data[h.opened as usize..][..self.inv.slots(h.input).len()].get(slot)? as u64;
        let tech = self.protos.techs.get(h.tech.idx()).filter(|_| h.state == Working as u8);
        if let Some((t, &(_, n))) = tech.and_then(|t| Some((t, t.packs.iter().find(|p| p.0 == item)?))) {
            let life = Self::pack_life(h.second, t.time, n, self.lab_inputs(&self.protos, i).1);
            let ahead = h.job.end.saturating_sub(self.clocks.value(h.job.clock)).min(h.job.length());
            left += (ahead as u128 * PACK as u128 / life as u128) as u64;
        }
        Some((left * 65536 / PACK as u64) as u32)
    }

    pub fn lab_view(&self, id: EntityId) -> Option<LabView> {
        let Some((Class::Lab, i)) = self.ents.locate(id) else { return None };
        let h = &self.labs.hot[i];
        let state = [NoResearch, WaitPacks, Working][h.state as usize % 3];
        let clock = h.job.clock;
        let progress = if state == Working { h.job.progress(self.clocks.value(clock)) } else { 0 };
        Some(LabView { state, tech: h.tech, progress, unit_len: h.job.length(), clock, draw: self.lab_draw(i) })
    }

    pub(crate) fn lab_set_beacon(&mut self, i: usize, e: Effects) {
        self.labs.cold[i].beacon = e;
        self.lab_refresh(i);
    }
}

impl Event {
    /// The technology of a `ResearchFinished` event.
    pub fn tech(&self) -> Option<TechId> {
        match self {
            Event::ResearchFinished { tech, .. } => Some(TechId(*tech)),
            _ => None,
        }
    }
}
