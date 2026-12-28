//! Mining drills: one job per ore, taken in turn from the tiles they cover,
//! dropped on whatever is in front of them.

// --- circuits ---
mod circuit;

use crate::action::Event;
use crate::belts::{drop_place, token};
use crate::entity::{Class, EntityInfo, WaitKind};
use crate::inventory::InvId;
use crate::inserter::turned;
use crate::job::{job_len, ClockId, Job, CLOCK_ONE};
use crate::proto::*;
use crate::stats::Count;
use crate::surface::TileRect;
use crate::tune;
use crate::world::{next_rng, World};
use tp_base::*;
use tp_belt::Payload;
use tp_fluid::{Given, Stock, TapId};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum DrillState {
    /// Nothing it can mine is left. Woken when ore is set.
    NoOre = 0,
    Mining = 1,
    /// What it mined does not fit in front of it.
    OutputFull = 2,
    NoFuel = 3,
    /// The ore needs a fluid that has run out.
    NoFluid = 4,
}
use DrillState::*;

const DST_LANE: u8 = 1;
/// Something it mined is still in it. It tries to hand that over the tick after,
/// and stands still from then on until it can.
const HOLDS: u8 = 4;
/// Stopped in mid-cycle. The job then counts from zero, not from its clock.
const PAUSED: u8 = 8;
/// Its modules give a chance of better quality, `Cold::quality_chance`.
const BETTER: u8 = 16;
const NOTHING: u32 = u32::MAX;

state_struct! {
    #[repr(align(64))]
    #[derive(Clone, Copy, Debug)]
    pub struct Hot {
        pub(crate) job: Job,
        /// Clock units per second of mining time.
        second: u64,
        pub(crate) id: EntityId,
        pub(crate) output: InvId,
        /// An entity or a line.
        dst: u32,
        /// Productivity progress when the present cycle started, basis points;
        /// below zero by the bonus cycles that came during it.
        bar: i32,
        /// Productivity effect, basis points.
        bonus: u16,
        dst_at: u16,
        /// Tile being mined, counted row by row through the area.
        tile: u16,
        stat_row: u16,
        state: u8,
        flags: u8,
        pub(crate) waits: u8,
        kind: ResourceId,
        /// Hundredths of an ore owed to the tiles.
        owed: u8,
        /// Cycles until it moves on to another tile.
        stay: u8,
    }
}
const _: () = assert!(size_of::<Hot>() == 64);

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct Cold {
        draw_working: u64,
        draw_idle: u64,
        /// Micro-joules per tick at work, for burners.
        usage: u64,
        fuel_energy: u64,
        /// Quality effect, basis points.
        quality_chance: u16,
        pub(crate) modules: InvId,
        pub(crate) fuel: InvId,
        pub(crate) burnt: InvId,
        beacon: Effects,
        // --- fluids ---
        /// Fluid for the ore, and fluid extracted, 1/65536 unit.
        pub(crate) tank: [u64; 2],
        pub(crate) taps: [TapId; 2],
    }
}
state_struct! {
    #[derive(Default)]
    pub struct Drills { pub(crate) hot: Vec<Hot>, pub(crate) cold: Vec<Cold> }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct DrillView {
    pub state: DrillState,
    pub ore: ResourceId,
    pub progress: u32,
    pub bonus_progress: u32,
    pub clock: ClockId,
    pub draw: u64,
}

/// The job up to whatever comes next: the end of the cycle or a bonus cycle.
fn drill_due(h: &Hot) -> Job {
    let bonus = h.job.crossing(h.bar, h.bonus as u32, BP as u32).unwrap_or(u64::MAX);
    Job { end: h.job.end.min(bonus), ..h.job }
}

impl World {
    fn drill_proto<'a>(&self, protos: &'a Prototypes, i: usize) -> (&'a EntityData, EntityInfo) {
        let info = *self.ents.info(self.drills.hot[i].id).expect("row without entity");
        (&protos.entities[info.proto.idx()].data, info)
    }

    pub(crate) fn drill_insert(&mut self, id: EntityId, info: &EntityInfo, data: &EntityData) {
        let EntityData::Drill { source, module_slots, .. } = data else { return };
        let burner = source.kind == source::BURNER;
        let output = self.inv.alloc(2, false);
        let mut side = |n: u16| if n > 0 { self.inv.alloc(n, false) } else { InvId::NONE };
        let cold = Cold {
            draw_working: 0,
            draw_idle: 0,
            usage: 0,
            fuel_energy: 0,
            quality_chance: 0,
            modules: side(*module_slots),
            fuel: side(if burner { source.fuel_slots.max(1) } else { 0 }),
            burnt: side(if burner { source.burnt_slots } else { 0 }),
            beacon: Effects::default(),
            tank: [0; 2],
            taps: [TapId::NONE; 2],
        };
        let stat_row = self.stats.row(info.surface, info.force);
        self.drills.hot.push(Hot {
            job: Job::idle(ClockId::WORLD, CLOCK_ONE),
            second: CLOCK_ONE,
            id,
            output,
            dst: NOTHING,
            bar: 0,
            bonus: 0,
            dst_at: 0,
            tile: 0,
            stat_row,
            state: NoOre as u8,
            flags: 0,
            waits: 0,
            kind: ResourceId::NONE,
            owed: 0,
            stay: 0,
        });
        self.drills.cold.push(cold);
        self.drill_refresh(self.drills.hot.len() - 1);
        self.ents.enqueue(id);
    }

    pub(crate) fn drill_remove(&mut self, i: usize, player: PlayerId) {
        let (h, c) = (self.drills.hot[i], self.drills.cold[i]);
        for inv in [h.output, c.modules, c.fuel, c.burnt] {
            self.give_all(inv, player);
            self.inv.release(&mut self.ents, inv);
        }
        self.drills.hot.swap_remove(i);
        self.drills.cold.swap_remove(i);
        if let Some(m) = self.drills.hot.get(i) {
            self.ents.moved(m.id, i as u32);
        }
    }

    pub(crate) fn drill_refresh(&mut self, i: usize) {
        let protos = self.protos.clone();
        let (h, cold) = (self.drills.hot[i], self.drills.cold[i]);
        let (EntityData::Drill { speed, usage, source, allowed, base, .. }, info) = self.drill_proto(&protos, i) else {
            return;
        };
        let mut e = self.module_effects(cold.modules);
        e.add(&cold.beacon);
        let mut e = e.masked(*allowed);
        e.add(base);
        let bonus = e.productivity + self.bonuses(info.force).mining_productivity;
        // Quality makes a drill thriftier, not faster; see `drill_wear`.
        let speed = speed * ((BP + e.speed).max(BP / 5) as f64 / BP as f64);
        let second = job_len(TICKS_PER_SECOND as f64 / speed);
        let working = (*usage as u128 * (BP + e.consumption).max(BP / 5) as u128 / BP as u128) as u64;
        let electric = source.kind == source::ELECTRIC;
        let c = &mut self.drills.cold[i];
        (c.draw_idle, c.draw_working) = if electric { (source.drain, source.drain + working) } else { (0, 0) };
        c.usage = working;
        c.quality_chance = e.quality.clamp(0, BP) as u16;
        let better = if c.quality_chance > 0 { BETTER } else { 0 };
        let hot = &mut self.drills.hot[i];
        hot.flags = hot.flags & !BETTER | better;
        let bonus = bonus.clamp(0, u16::MAX as i32) as u16;
        if second != h.second || bonus != h.bonus {
            let clock = self.drill_clock(&h);
            let hot = &mut self.drills.hot[i];
            (hot.second, hot.bonus) = (second, bonus);
            if h.state == Mining as u8 || h.flags & PAUSED != 0 {
                hot.bar = h.job.bar(clock, h.bar, h.bonus as u32) - h.job.bar(clock, 0, bonus as u32);
                let len = (h.job.length() as u128 * second as u128 / h.second as u128).max(1) as u64;
                hot.job.rescale(clock, len);
                self.drill_restart_timer(i);
            }
        }
        let draw = self.drill_draw(i);
        self.grid.set_draw(h.id, draw);
        self.emission_full(h.id, e.consumption, e.pollution); // combat
    }

    pub(crate) fn drill_draw(&self, i: usize) -> u64 {
        let c = &self.drills.cold[i];
        let h = &self.drills.hot[i];
        if h.state == Mining as u8 && h.flags & circuit::STOPPED == 0 { c.draw_working } else { c.draw_idle }
    }

    /// The tiles a drill reaches.
    fn drill_area(&self, protos: &Prototypes, i: usize) -> TileRect {
        let (data, info) = self.drill_proto(protos, i);
        let EntityData::Drill { radius, .. } = data else { return self.rect(&info) };
        let lo = Pos::new(info.pos.x - radius, info.pos.y - radius);
        let n = |c: i32| (c + radius - 1).div_euclid(FX) - (c - radius).div_euclid(FX) + 1;
        let (x0, y0) = lo.tile();
        TileRect { x0, y0, w: n(info.pos.x).max(1), h: n(info.pos.y).max(1) }
    }

    pub(crate) fn drill_drop_point(&self, i: usize) -> Pos {
        let (data, info) = self.drill_proto(&self.protos, i);
        let EntityData::Drill { drop, .. } = data else { return info.pos };
        let d = turned(*drop, info.dir);
        Pos::new(info.pos.x + d.x, info.pos.y + d.y)
    }

    pub(crate) fn drill_resolve(&mut self, i: usize) {
        let at = self.drill_drop_point(i);
        let h = self.drills.hot[i];
        let (x, y) = at.tile();
        let e = self.store_at(self.ents.info(h.id).expect("row without entity").surface, x, y); // --- rail ---
        let (mut dst, mut dst_at, mut flags) = (NOTHING, 0, 0);
        if e.is_some() && e != h.id {
            if let Some(l) = self.lane_point(e, at) {
                let k = if l.right == 0 { tune::CENTRE_DROP_LANE } else { (l.right > 0) as usize };
                (dst, dst_at, flags) = (l.lines[k].0, l.drop_at(k), DST_LANE);
            } else {
                dst = e.0;
            }
        }
        let h = &mut self.drills.hot[i];
        if (dst, dst_at) != (h.dst, h.dst_at) {
            h.waits = 0;
        }
        (h.dst, h.dst_at, h.flags) = (dst, dst_at, flags | (h.flags & !DST_LANE));
        self.ents.enqueue(h.id);
    }

    pub(crate) fn drill_restart_timer(&mut self, i: usize) {
        let h = self.drills.hot[i];
        if h.state == Mining as u8 {
            self.ents.bump_token(h.id);
            self.wait_for(h.id, &drill_due(&h));
        }
    }
    pub(crate) fn drill_shift(&mut self, i: usize, clock: ClockId, delta: i64) {
        let h = &mut self.drills.hot[i];
        h.job.rehome(clock, if h.flags & PAUSED != 0 { 0 } else { delta });
        self.drill_restart_timer(i);
    }
    fn drill_clock(&self, h: &Hot) -> u64 {
        if h.flags & PAUSED != 0 { 0 } else { self.clocks.value(h.job.clock) }
    }

    /// Woken: by its timer, to hand over, or because it may start now.
    pub(crate) fn drill_wake(&mut self, i: usize) {
        self.drill_pour(i);
        let h = self.drills.hot[i];
        if h.flags & circuit::STOPPED != 0 {
            return;
        }
        let clock = self.clocks.value(h.job.clock);
        let before = clock.saturating_sub(self.clocks.step(h.job.clock));
        if h.flags & HOLDS != 0 {
            if !self.drill_deliver(i) {
                if h.state == Mining as u8 {
                    // This tick does not count any more.
                    let h = &mut self.drills.hot[i];
                    h.job.rehome(h.job.clock, (before as i64).wrapping_neg());
                    h.flags |= PAUSED;
                    self.ents.bump_token(h.id);
                    self.drill_set_state(i, OutputFull);
                }
                return;
            }
            self.drills.hot[i].flags &= !HOLDS;
        }
        if h.state != Mining as u8 {
            if h.flags & PAUSED != 0 {
                let h = &mut self.drills.hot[i];
                h.flags &= !PAUSED;
                h.job.rehome(h.job.clock, before as i64);
                self.drill_set_state(i, Mining);
            } else if !self.drill_start(i, before) {
                return;
            }
        } else if !drill_due(&h).done(clock) {
            return;
        }
        loop {
            let h = self.drills.hot[i];
            let due = drill_due(&h);
            if !due.done(clock) {
                self.wait_for(h.id, &due);
                break;
            }
            self.drill_complete(i, due.end != h.job.end);
            if due.end != h.job.end {
                self.drills.hot[i].bar -= BP;
                continue;
            }
            self.drills.hot[i].bar += h.bonus as i32;
            if !self.drill_start(i, h.job.end) {
                break;
            }
        }
        let h = &self.drills.hot[i];
        let id = h.id;
        if self.inv.slots(h.output).iter().any(|s| s.count > 0) || self.drill_brims(i) {
            self.drills.hot[i].flags |= HOLDS;
            self.ents.enqueue(id);
        }
    }

    pub(crate) fn drill_timer(&mut self, i: usize) {
        let h = self.drills.hot[i];
        // One that stands was promised another look at its lane.
        if h.state != Mining as u8 || self.job_ready(h.id, &drill_due(&h)) {
            self.ents.enqueue(h.id);
        }
    }

    /// Take a cycle's worth from the ground, or from nowhere for a bonus cycle.
    fn drill_complete(&mut self, i: usize, bonus: bool) {
        let protos = self.protos.clone();
        let area = self.drill_area(&protos, i);
        let (data, info) = self.drill_proto(&protos, i);
        let EntityData::Drill { drain_percent, .. } = data else { return };
        let h = &mut self.drills.hot[i];
        let ore = &protos.resources[h.kind.idx()];
        // Better drills use up less ore for the same yield.
        let wear = if bonus { 0 } else { drain_percent * BP as u32 / protos.qualities[info.quality.idx()].power.max(BP) as u32 };
        h.stay = h.stay.saturating_sub(!bonus as u8);
        let owed = h.owed as u32 + wear;
        h.owed = (owed % 100) as u8;
        let h = *h;
        let (x, y) = (area.x0 + h.tile as i32 % area.w, area.y0 + h.tile as i32 / area.w);
        let s = &mut self.surfaces[info.surface.idx()];
        let there = s.ore(x, y).filter(|o| o.0 == h.kind).map_or(0, |o| o.1);
        // Drills share tiles, so it may be gone already.
        if let (Some((kind, left)), true) = (s.ore(x, y).filter(|o| o.0 == h.kind), !bonus && owed >= 100) {
            let left = match ore.infinite {
                true => left.saturating_sub(ore.depletion).max(ore.least(s.well(x, y).unwrap_or(0))),
                false => left.saturating_sub(owed / 100),
            };
            s.set_ore(x, y, kind, left);
            if left == 0 {
                self.events.push(Event::OreGone { surface: info.surface, x, y });
            }
        }
        self.drill_extract(i, ore, there);
        self.drill_yield(i, ore, true);
    }

    /// Put a cycle's products into the drill.
    fn drill_yield(&mut self, i: usize, ore: &ResourceProto, count: bool) {
        let h = self.drills.hot[i];
        for p in &ore.products {
            let mut n = p.min;
            if !p.is_fixed() {
                let mut rng = next_rng(self.seed, &mut self.draws);
                let shared = rng.next_u32() as u64;
                if !(p.shared_lo..p.shared_hi).contains(&shared) || rng.next_u32() as u64 >= p.chance {
                    continue;
                }
                if p.max > p.min {
                    n += rng.below(p.max - p.min + 1);
                }
                n += (p.extra > 0 && (rng.next_u32() as u64) < p.extra) as u32;
            }
            let mut quality = self.protos.plain();
            if h.flags & BETTER != 0 {
                let chance = self.drills.cold[i].quality_chance;
                let mut rng = next_rng(self.seed, &mut self.draws);
                quality = crate::crafter::roll_quality(&self.protos.qualities, &mut rng, quality, chance);
            }
            let st = ItemStack { item: p.item, quality, count: n };
            self.inv.insert(&mut self.ents, h.output, st, u32::MAX, None);
            self.stats.add_item(h.stat_row, Count::Made, p.item, st.quality, n as u64 * count as u64);
        }
    }

    /// Hand over what was mined. False, and asleep, if some of it is left.
    fn drill_deliver(&mut self, i: usize) -> bool {
        if self.drill_brims(i) {
            // `drill_pour` has left it waiting for room.
            return false;
        }
        loop {
            let h = self.drills.hot[i];
            let Some(st) = self.inv.slots(h.output).iter().find(|s| s.count > 0).map(|s| s.stack()) else {
                return true;
            };
            let mut moved = 0;
            if h.dst == NOTHING {
                // Nothing in front of it; building there wakes it.
            } else if h.flags & DST_LANE == 0 {
                moved = self.port_put(EntityId(h.dst), st);
                if moved == 0 {
                    self.port_wait_room(h.id, 0, EntityId(h.dst), st.item, st.quality);
                }
            } else {
                let s = self.ents.info(h.id).expect("row without entity").surface.idx();
                let net = &mut self.belts[s].net;
                let (l, floor) = drop_place(net, h.dst, h.dst_at);
                if net.drop_near(l.seg, l.pos, floor, Payload::new(st.item, st.quality, 1)) {
                    moved = 1;
                } else if h.waits == 0 {
                    if net.wait(l.seg, tp_belt::WaitKind::Gap { pos: l.pos, floor }, token::new(h.id, token::DROP)) {
                        self.drills.hot[i].waits = 1 << token::DROP;
                    } else {
                        self.wheel.schedule(self.now + 1, h.id, self.ents.token(h.id));
                    }
                }
            }
            if moved == 0 {
                return false;
            }
            self.inv.remove(&mut self.ents, h.output, moved, None, |s| s.holds(st.item, st.quality));
        }
    }

    fn drill_set_state(&mut self, i: usize, state: DrillState) {
        let h = &mut self.drills.hot[i];
        let was = h.state == Mining as u8;
        h.state = state as u8;
        if was != (state == Mining) {
            let (id, draw) = (h.id, self.drill_draw(i));
            self.grid.set_draw(id, draw);
            self.drill_emits(i); // combat
        }
    }

    // --- combat ---
    fn drill_emits(&mut self, i: usize) {
        let h = &self.drills.hot[i];
        let on = h.state == Mining as u8 && h.flags & circuit::STOPPED == 0;
        self.combat.emit(&self.ents, h.id, if on { crate::combat::FULL } else { 0 });
    }

    /// Begin a cycle at clock value `at`, or record why not. The caller sets the
    /// timer.
    fn drill_start(&mut self, i: usize, at: u64) -> bool {
        let protos = self.protos.clone();
        let area = self.drill_area(&protos, i);
        let (data, info) = self.drill_proto(&protos, i);
        let EntityData::Drill { categories, source, .. } = data else { return false };
        let h = self.drills.hot[i];
        let s = &self.surfaces[info.surface.idx()];
        let n = area.w * area.h;
        let piped = self.drills.cold[i].taps[0].is_some();
        let usable = |r: &ResourceProto| {
            r.categories & categories != 0
                && (!r.needs_fluid || r.fluid.is_some() && piped)
                && !(r.products.is_empty() && r.fluids_out.is_empty())
        };
        // It stays on a tile for a while even if others are left.
        let first = (h.stay == 0) as i32;
        let next = (first..=n).map(|k| (h.tile as i32 + k) % n).find_map(|t| {
            let (kind, _) = s.ore(area.x0 + t % area.w, area.y0 + t / area.w)?;
            usable(&protos.resources[kind.idx()]).then_some((t, kind))
        });
        let Some((tile, kind)) = next else {
            self.drill_set_state(i, NoOre);
            return false;
        };
        if kind != h.kind {
            self.drills.hot[i].kind = kind;
            self.drill_stocks(i);
        }
        let Some(fluid) = self.drill_supply(i, &protos.resources[kind.idx()]) else { return false };
        let len = f2i(h.second as f64 * protos.resources[kind.idx()].mining_time + 0.5).max(1) as u64;
        if source.kind == source::BURNER {
            let c = &mut self.drills.cold[i];
            let heat = c.usage as u128 * len as u128 / CLOCK_ONE as u128 * BP as u128 / source.effectivity.max(1) as u128;
            let (fuel, heat) = (c.fuel, heat as u64);
            if !self.inv.burn(&mut self.ents, &protos, (c.fuel, c.burnt), &mut c.fuel_energy, heat, (&mut self.stats, h.stat_row)) {
                self.drill_set_state(i, NoFuel);
                self.sleep_link(h.id, 0, fuel, WaitKind::InvAdd);
                return false;
            }
        }
        let c = &mut self.drills.cold[i];
        c.tank[0] -= fluid;
        self.pipes.net.need_more(c.taps[0], fluid);
        if fluid > 0 {
            self.stats.add(h.stat_row, Count::FluidUsed, protos.resources[kind.idx()].fluid.idx(), fluid);
        }
        let job = Job { start: at, end: at + len, clock: h.job.clock };
        let h = &mut self.drills.hot[i];
        if h.stay == 0 || h.tile != tile as u16 {
            h.stay = tune::DRILL_STAY;
        }
        (h.tile, h.kind, h.job) = (tile as u16, kind, job);
        self.drill_set_state(i, Mining);
        true
    }

    // --- fluids ---

    /// Whether the fluid side lets a cycle on this ore begin, and how much it
    /// uses up. `None` if not; the drill is then asleep.
    fn drill_supply(&mut self, i: usize, ore: &ResourceProto) -> Option<u64> {
        if !ore.needs_fluid {
            return Some(0);
        }
        let need = ore.fluid_amount / tune::MINING_FLUID_SHARE;
        let f = FluidIn { fluid: ore.fluid, amount: need, min_temp: f64::MIN, max_temp: f64::MAX, no_stats: 0 };
        let ticks = World::passage_time(self.drills.hot[i].job.length());
        let c = &mut self.drills.cold[i];
        if self.pipes.draw_in(c.taps[0], &f, &mut c.tank[0], need, need * tune::FLUID_INPUT_CRAFTS, ticks) {
            return Some(need);
        }
        self.drill_set_state(i, NoFluid);
        None
    }
    /// So much fluid has not got away that it stops.
    fn drill_brims(&self, i: usize) -> bool {
        let held = self.drills.cold[i].tank[1];
        held > 0 && held * tune::EXTRACT_STOP >= self.drill_tank_size(i)
    }
    /// Tell the pipes what boxes are behind its taps, for the ore it is at.
    pub(crate) fn drill_stocks(&mut self, i: usize) {
        let taps = self.drills.cold[i].taps;
        if taps.iter().all(|t| t.is_none()) {
            return;
        }
        let info = self.ents.info(self.drills.hot[i].id).expect("row without entity");
        let protos = self.protos.clone();
        let plan = &protos.plans[info.proto.idx()];
        let Some(ore) = protos.resources.get(self.drills.hot[i].kind.idx()) else { return };
        let size = |takes: bool| plan.iter().find(|b| if takes { b.takes } else { b.gives }).map_or(0, |b| b.capacity);
        // Each new ore says it for both, so that nothing is left of the last one.
        if taps[0].is_some() {
            let takes = Stock { size: size(true), fluid: ore.fluid, gives: false, ..Stock::default() };
            self.pipes.net.set_stock(taps[0], if ore.needs_fluid { takes } else { Stock::default() });
        }
        if taps[1].is_some() {
            let gives = |p: &FluidOut| Stock { size: size(false), fluid: p.fluid, gives: true, temp: protos.product_temp(p), ..Stock::default() };
            self.pipes.net.set_stock(taps[1], ore.fluids_out.first().map_or(Stock::default(), gives));
        }
    }
    /// Its part in a round of one of its pipes.
    pub(crate) fn drill_given(&mut self, i: usize, g: Given) {
        let c = &mut self.drills.cold[i];
        if g.gives {
            c.tank[1] -= g.amount;
            self.ents.enqueue(self.drills.hot[i].id);
        } else {
            // It stays in the rounds for more, but this may be what it waits for.
            c.tank[0] += g.amount;
            let h = &self.drills.hot[i];
            if h.state == NoFluid as u8 {
                self.ents.enqueue(h.id);
            }
        }
    }
    fn drill_tank_size(&self, i: usize) -> u64 {
        let info = self.ents.info(self.drills.hot[i].id).expect("row without entity");
        self.protos.plans[info.proto.idx()].iter().find(|b| b.gives).map_or(0, |b| b.capacity)
    }
    /// Fluid products of a cycle on an ore of which `there` was left. An
    /// infinite one yields in proportion to that.
    fn drill_extract(&mut self, i: usize, ore: &ResourceProto, there: u32) {
        let row = self.drills.hot[i].stat_row;
        for p in &ore.fluids_out {
            let one = match ore.infinite && ore.normal > 0 {
                true => (p.amount as u128 * there as u128 / ore.normal as u128) as u64,
                false => p.amount,
            };
            self.drills.cold[i].tank[1] += one;
            self.stats.add(row, Count::FluidMade, p.fluid.idx(), one);
        }
        self.drill_pour(i);
    }
    /// Move extracted fluid on into the pipes.
    fn drill_pour(&mut self, i: usize) {
        let h = &self.drills.hot[i];
        let Some(p) = self.protos.resources.get(h.kind.idx()).and_then(|r| r.fluids_out.first()) else { return };
        let ticks = World::passage_time(h.job.length());
        let c = &mut self.drills.cold[i];
        self.pipes.pour_out(c.taps[1], p.fluid, self.protos.product_temp(p), &mut c.tank[1], ticks);
    }
    /// `None` for a drill without fluid boxes.
    pub(crate) fn drill_tank(&self, i: usize) -> Option<&[u64]> {
        let c = &self.drills.cold[i];
        c.taps.iter().any(|t| t.is_some()).then_some(&c.tank[..])
    }

    /// Resume part way through a cycle on the ore at `at`, before the first tick.
    pub(crate) fn drill_restore(&mut self, i: usize, done: f64, bonus: u32, at: Option<Pos>) {
        let clock = self.clocks.value(self.drills.hot[i].job.clock);
        if let Some(at) = at {
            let area = self.drill_area(&self.protos.clone(), i);
            let (x, y) = at.tile();
            if (0..area.w).contains(&(x - area.x0)) && (0..area.h).contains(&(y - area.y0)) {
                let h = &mut self.drills.hot[i];
                h.tile = ((y - area.y0) * area.w + x - area.x0) as u16;
                h.stay = tune::DRILL_STAY;
            }
        }
        self.drills.hot[i].bar = bonus.min(BP as u32) as i32;
        if done > 0.0 && self.drill_start(i, clock) {
            let h = &mut self.drills.hot[i];
            h.bar -= f2i(h.bonus as f64 * done) as i32;
            let gone = (f2i(h.job.length() as f64 * done) as u64).min(h.job.length());
            h.job.start = h.job.start.wrapping_sub(gone);
            h.job.end = h.job.end.wrapping_sub(gone);
            // Less than a tick after a cycle its yield is still inside, which no
            // export shows.
            let (len, h) = (h.job.length() as f64, *h);
            let fresh = (len * done < CLOCK_ONE as f64) as u32
                + (h.bonus > 0 && len * (bonus as f64) < h.bonus as f64 * CLOCK_ONE as f64) as u32;
            let protos = self.protos.clone();
            (0..fresh).for_each(|_| self.drill_yield(i, &protos.resources[h.kind.idx()], false));
            if fresh > 0 {
                self.drills.hot[i].flags |= HOLDS;
            }
            self.drill_restart_timer(i);
        }
    }

    pub(crate) fn drill_set_fuel(&mut self, i: usize, uj: u64) {
        self.drills.cold[i].fuel_energy = uj;
    }

    pub(crate) fn drill_burns(&self, i: usize, item: ItemId) -> bool {
        let (data, _) = self.drill_proto(&self.protos, i);
        let EntityData::Drill { source, .. } = data else { return false };
        self.drills.cold[i].fuel.is_some()
            && self.protos.items.get(item.idx()).is_some_and(|p| p.fuel_mask & source.fuel_mask != 0 && p.fuel_value > 0)
    }

    pub(crate) fn drill_set_beacon(&mut self, i: usize, e: Effects) {
        self.drills.cold[i].beacon = e;
        self.drill_refresh(i);
    }

    pub fn drill_view(&self, id: EntityId) -> Option<DrillView> {
        let Some((Class::Drill, i)) = self.ents.locate(id) else { return None };
        let h = &self.drills.hot[i];
        let state = [NoOre, Mining, OutputFull, NoFuel, NoFluid][h.state as usize];
        let (clock, now) = (h.job.clock, self.drill_clock(h));
        let under_way = state == Mining || h.flags & PAUSED != 0;
        let progress = if under_way { h.job.progress(now) } else { 0 };
        let bar = if under_way { h.job.bar(now, h.bar, h.bonus as u32) } else { h.bar };
        Some(DrillView { state, ore: h.kind, progress, bonus_progress: bar.clamp(0, BP) as u32, clock, draw: self.drill_draw(i) })
    }

    /// Ore appeared: idle drills around it look again.
    pub(crate) fn wake_drills(&mut self, s: SurfaceId, r: TileRect) {
        let protos = self.protos.clone();
        for i in 0..self.drills.hot.len() {
            let h = self.drills.hot[i];
            let a = self.drill_area(&protos, i);
            let apart = a.x0 >= r.x0 + r.w || r.x0 >= a.x0 + a.w || a.y0 >= r.y0 + r.h || r.y0 >= a.y0 + a.h;
            if h.state == NoOre as u8 && !apart && self.ents.info(h.id).is_some_and(|x| x.surface == s) {
                self.ents.enqueue(h.id);
            }
        }
    }
}
