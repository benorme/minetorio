//! Labs. One job is one research unit: its packs are used up when it starts and
//! the force is credited when it ends.

use crate::action::Event;
use crate::entity::{Class, EntityInfo, WaitKind};
use crate::force::UNIT;
use crate::inventory::{InvId, RangePool, Slot};
use crate::job::{job_len, ClockId, Job, CLOCK_ONE};
use crate::proto::*;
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

state_struct! {
    #[repr(align(64))]
    #[derive(Clone, Copy, Debug)]
    pub struct Hot {
        pub(crate) job: Job,
        pub(crate) id: EntityId,
        pub(crate) input: InvId,
        /// Clock units per second of research.
        second: u64,
        /// Start of what is left of the opened pack of each kind, basis points.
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
        let stat_row = self.stats.row(info.surface, info.force, self.protos.items.len(), self.protos.fluids.len());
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
        if h.state != Working as u8 {
            self.lab_start(i, self.clocks.value(h.job.clock));
        }
    }

    pub(crate) fn lab_timer(&mut self, i: usize) {
        let h = self.labs.hot[i];
        if !self.job_ready(h.id, &h.job) {
            return;
        }
        let force = self.ents.info(h.id).expect("row without entity").force;
        self.credit_research(force, h.tech, UNIT + h.bonus as u64);
        self.lab_start(i, h.job.end);
    }

    fn lab_start(&mut self, i: usize, at: u64) {
        let protos = self.protos.clone();
        let h = self.labs.hot[i];
        let force = self.ents.info(h.id).expect("row without entity").force;
        let tech = self.force(force).map_or(TechId::NONE, |f| f.current);
        let was = h.state;
        let (inputs, drain) = self.lab_inputs(&protos, i);
        // Woken by `set_research` when there is something to do.
        let mut state = NoResearch;
        if let Some(t) = protos.techs.get(tech.idx()) {
            let need = |n: u32| n * drain * (BP as u32 / 100);
            let slot_of = |item: ItemId| inputs.iter().position(|x| *x == item);
            let slots = self.inv.slots(h.input);
            let ready = t.packs.iter().all(|&(item, n)| {
                slot_of(item).is_some_and(|k| {
                    let open = self.labs.opened.data[h.opened as usize + k];
                    slots[k].count as u64 * BP as u64 + open as u64 >= need(n) as u64
                })
            });
            if ready {
                state = Working;
                for &(item, n) in &t.packs {
                    let k = slot_of(item).expect("checked above");
                    let open = &mut self.labs.opened.data[h.opened as usize + k];
                    let mut used = 0;
                    while *open < need(n) {
                        *open += BP as u32;
                        used += 1;
                    }
                    *open -= need(n);
                    let s = &mut self.inv.slots_mut(h.input)[k];
                    s.count -= used;
                    if s.count == 0 {
                        *s = Slot::EMPTY;
                    }
                    self.stats.rows[h.stat_row as usize].used[item.idx()] += used as u64;
                }
                self.inv.wake_remove(&mut self.ents, h.input);
                let len = f2i(h.second as f64 * t.time + 0.5).max(1) as u64;
                let job = Job { start: at, end: at + len, clock: h.job.clock };
                self.labs.hot[i].job = job;
                self.labs.hot[i].tech = tech;
                self.wait_for(h.id, &job);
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
    }

    /// Basis points left of the opened pack in each slot; set by the importer.
    pub(crate) fn lab_set_opened(&mut self, i: usize, slot: usize, bp: u32) {
        let h = self.labs.hot[i];
        if slot < self.inv.slots(h.input).len() {
            self.labs.opened.data[h.opened as usize + slot] = bp.min(BP as u32 - 1);
        }
    }

    pub fn lab_view(&self, id: EntityId) -> Option<LabView> {
        let Some((Class::Lab, i)) = self.ents.locate(id) else { return None };
        let h = &self.labs.hot[i];
        let state = [NoResearch, WaitPacks, Working][h.state as usize % 3];
        let clock = h.job.clock;
        let progress = if state == Working { h.job.progress(self.clocks.value(clock)) } else { 0 };
        Some(LabView { state, tech: h.tech, progress, clock, draw: self.lab_draw(i) })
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
