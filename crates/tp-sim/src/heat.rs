//! Reactors: a fuel item is one job on the world clock, and while it burns the
//! reactor is a steady source of heat. Its output changes only when it or a
//! neighbour starts or stops, so nothing here runs per tick.

use crate::entity::{Class, EntityInfo, WaitKind};
use crate::job::{job_len, ClockId, Job};
use crate::plumbing::by_quality;
use crate::proto::*;
use crate::stats::Count;
use crate::steam::Fire;
use crate::surface::TileRect;
use crate::tune;
use crate::world::World;
use tp_base::*;
use tp_fluid::heat::source_output;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct ReactorRow {
        pub id: EntityId,
        pub(crate) job: Job,
        pub(crate) fire: Fire,
        /// Micro-joules of heat per tick without neighbours.
        rate: u64,
        /// More for each neighbour, thousandths.
        bonus: u32,
        /// What is burning, or `NONE`, and the neighbours that count.
        burning: ItemId,
        quality: QualityId,
        neighbours: u32,
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ReactorView {
    /// What is burning, or `NONE`.
    pub burning: ItemId,
    /// Used up part of it, in 1/65536.
    pub progress: u32,
    pub neighbours: u32,
    /// Heat it gives per tick now, micro-joules.
    pub output: u64,
    /// Hundredths of a degree.
    pub temp: u32,
}

impl World {
    pub(crate) fn reactor_insert(&mut self, id: EntityId, info: &EntityInfo, data: &EntityData) {
        let EntityData::Reactor { usage, neighbour_bonus, source } = data else { return };
        let quality = &self.protos.qualities[info.quality.idx()];
        let rate = if tune::QUALITY_SCALES_HEAT { by_quality(*usage, quality) } else { *usage };
        let row = ReactorRow {
            id,
            job: Job::idle(ClockId::WORLD, 1),
            fire: Fire::new(&mut self.inv, source),
            rate,
            bonus: f2i(neighbour_bonus * 1000.0 + 0.5).clamp(0, u32::MAX as i64) as u32,
            burning: ItemId::NONE,
            quality: QualityId(0),
            neighbours: 0,
        };
        self.pipes.reactors.push(row);
    }

    /// Reactors of the same kind that stand flush against this one.
    fn reactor_neighbours(&self, id: EntityId, skip: EntityId) -> impl Iterator<Item = usize> + '_ {
        let (info, r) = (self.ents.info(id).copied(), self.rect_of(id));
        [(0, -1), (1, 0), (0, 1), (-1, 0)].into_iter().filter_map(move |(dx, dy)| {
            let (info, r) = (info?, r?);
            let want = TileRect { x0: r.x0 + dx * r.w, y0: r.y0 + dy * r.h, ..r };
            let e = self.surfaces[info.surface.idx()].at(want.x0, want.y0);
            if e.is_none() || e == skip || self.ents.info(e)?.proto != info.proto || self.rect_of(e)? != want {
                return None;
            }
            match self.ents.locate(e)? {
                (Class::Reactor, i) if self.pipes.heat_node(e).is_some() => Some(i),
                _ => None,
            }
        })
    }

    /// Set the output of a reactor and those next to it, as if `skip` were gone.
    pub(crate) fn reactors_around(&mut self, id: EntityId, skip: EntityId) {
        let Some((Class::Reactor, own)) = self.ents.locate(id) else { return };
        let mut all = [usize::MAX; 5];
        let near = self.reactor_neighbours(id, skip).chain((id != skip).then_some(own));
        all.iter_mut().zip(near).for_each(|(a, i)| *a = i);
        for i in all.into_iter().filter(|&i| i != usize::MAX) {
            let r = self.pipes.reactors[i];
            let counts = |k: &usize| !tune::REACTOR_NEIGHBOURS_MUST_BURN || self.pipes.reactors[*k].burning.is_some();
            let n = self.reactor_neighbours(r.id, skip).filter(counts).count() as u32;
            self.pipes.reactors[i].neighbours = n;
            if let Some(node) = self.pipes.heat_node(r.id) {
                self.pipes.heat.set_source(node, self.reactor_output(i));
            }
        }
    }

    fn reactor_output(&self, i: usize) -> u64 {
        let r = &self.pipes.reactors[i];
        if r.burning.is_some() { source_output(r.rate, r.bonus, r.neighbours) } else { 0 }
    }

    pub(crate) fn reactor_wake(&mut self, i: usize) {
        if self.pipes.reactors[i].burning.is_none() {
            let at = self.clocks.value(ClockId::WORLD);
            if self.reactor_light(i, at) {
                self.reactors_around(self.pipes.reactors[i].id, EntityId::NONE);
            }
        }
    }

    pub(crate) fn reactor_timer(&mut self, i: usize) {
        let r = self.pipes.reactors[i];
        if r.burning.is_none() || !self.job_ready(r.id, &r.job) {
            return;
        }
        let ash = self.protos.items[r.burning.idx()].burnt_result;
        if ash.is_some() && r.fire.burnt.is_some() {
            let st = ItemStack { item: ash, quality: r.quality, count: 1 };
            self.count_item(r.id, Count::Made, st);
            self.inv.insert(&mut self.ents, r.fire.burnt, st, u32::MAX, None);
        }
        self.pipes.reactors[i].burning = ItemId::NONE;
        if !self.reactor_light(i, r.job.end) {
            self.reactors_around(r.id, EntityId::NONE);
        }
    }

    fn reactor_light(&mut self, i: usize, at: u64) -> bool {
        let r = self.pipes.reactors[i];
        if r.fire.fuel.is_none() {
            return false;
        }
        let one = self.inv.remove(&mut self.ents, r.fire.fuel, 1, None, |_| true);
        if one.is_empty() {
            self.sleep_link(r.id, 0, r.fire.fuel, WaitKind::InvAdd);
            return false;
        }
        self.count_item(r.id, Count::Used, one);
        self.reactor_burn(i, one, at);
        true
    }

    /// Start on a fuel item that is out of its slot already.
    fn reactor_burn(&mut self, i: usize, one: ItemStack, at: u64) {
        let row = &mut self.pipes.reactors[i];
        let useful = self.protos.items[one.item.idx()].fuel_value as f64 * row.fire.effectivity as f64 / BP as f64;
        let len = job_len(useful / row.rate.max(1) as f64);
        row.job = Job { start: at, end: at + len, clock: ClockId::WORLD };
        (row.burning, row.quality) = (one.item, one.quality);
        let (id, job) = (row.id, row.job);
        self.ents.bump_token(id);
        self.wait_for(id, &job);
    }

    /// Resume part way through a fuel item with `left` micro-joules in it.
    pub(crate) fn reactor_restore(&mut self, id: EntityId, item: ItemId, quality: QualityId, left: u64) -> bool {
        let Some((Class::Reactor, i)) = self.ents.locate(id) else { return false };
        let Some(whole) = self.protos.items.get(item.idx()).map(|p| p.fuel_value).filter(|v| *v > 0) else { return false };
        let at = self.clocks.value(ClockId::WORLD);
        self.reactor_burn(i, ItemStack { item, quality, count: 1 }, at);
        let job = &mut self.pipes.reactors[i].job;
        let gone = (job.length() as u128 * (whole - left.min(whole)) as u128 / whole as u128) as u64;
        job.start = job.start.wrapping_sub(gone);
        job.end = job.end.wrapping_sub(gone);
        let job = *job;
        self.ents.bump_token(id);
        self.wait_for(id, &job);
        self.reactors_around(id, EntityId::NONE);
        true
    }

    pub fn reactor_view(&self, id: EntityId) -> Option<ReactorView> {
        let Some((Class::Reactor, i)) = self.ents.locate(id) else { return None };
        let r = &self.pipes.reactors[i];
        let progress = if r.burning.is_some() { r.job.progress(self.clocks.value(r.job.clock)) } else { 0 };
        Some(ReactorView {
            burning: r.burning,
            progress,
            neighbours: r.neighbours,
            output: self.reactor_output(i),
            temp: self.heat_temp(id).unwrap_or(0),
        })
    }
}
