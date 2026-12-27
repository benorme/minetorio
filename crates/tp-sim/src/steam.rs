//! Boilers, heat exchangers and generators: the machines that work a little in
//! every tick, as much as their fluids and the electric load allow. Each is on
//! a list while it has something to do and asleep on what stops it otherwise.
//!
//! A boiler burns fuel only for the fluid it makes, so its fire is a store of
//! heat drawn down as it goes, not a deadline on a clock.

use crate::entity::{Class, EntityInfo, WaitKind};
use crate::inventory::{InvId, Inventories};
use crate::plumbing::{by_quality, centi};
use crate::proto::*;
use crate::tune;
use crate::world::World;
use tp_base::*;
use tp_fluid::heat::HeatId;
use tp_fluid::{TapId, DEGREE};

state_struct! {
    /// The fuel side of a machine that burns. Without one, `fuel` is `NONE`.
    #[derive(Clone, Copy, Debug)]
    pub struct Fire {
        pub(crate) fuel: InvId,
        pub(crate) burnt: InvId,
        /// Heat left of what was lit, micro-joules before losses.
        pub(crate) store: u64,
        pub(crate) mask: u64,
        /// Useful share, basis points.
        pub(crate) effectivity: u32,
    }
}

impl Fire {
    pub(crate) fn new(inv: &mut Inventories, s: &EnergySource) -> Fire {
        let burner = s.kind == source::BURNER;
        let mut slots = |n: u16| if burner && n > 0 { inv.alloc(n, false) } else { InvId::NONE };
        let (fuel, burnt) = (slots(s.fuel_slots.max(1)), slots(s.burnt_slots));
        Fire { fuel, burnt, store: 0, mask: s.fuel_mask, effectivity: s.effectivity.max(1) }
    }
    /// Fuel energy behind `useful` micro-joules.
    pub(crate) fn cost(&self, useful: u64) -> u64 {
        (useful as u128 * BP as u128).div_ceil(self.effectivity as u128).min(u64::MAX as u128) as u64
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum BoilerState {
    /// Nothing to heat.
    NoInput = 0,
    Working = 1,
    /// Nowhere to put what it makes.
    OutputFull = 2,
    /// Out of fuel, or what heats it is too cold.
    NoHeat = 3,
}

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct BoilerRow {
        pub id: EntityId,
        pub(crate) water: TapId,
        pub(crate) steam: TapId,
        /// `NONE` if it burns fuel.
        pub(crate) heat: HeatId,
        pub(crate) fire: Fire,
        /// Micro-joules per tick.
        rate: u64,
        fluid_in: FluidId,
        fluid_out: FluidId,
        /// Hundredths of a degree: of what it makes, and of its heat source.
        target: i32,
        min_heat: u32,
        /// Heat below one step of output, and input owed, in units of the
        /// input's heat capacity.
        carry: u64,
        owed: u64,
        /// Made in the last tick, 1/65536 unit.
        made: u64,
        state: u8,
        pub(crate) on: bool,
    }
}

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct GeneratorRow {
        pub id: EntityId,
        /// `NONE` if it burns fuel.
        pub(crate) tap: TapId,
        pub(crate) fire: Fire,
        /// Fluid per tick, and its part of the segment if it has a volume.
        rate: u64,
        volume: u64,
        /// Stated output, or zero, and its share of the fluid's heat.
        rating: u64,
        effectivity: u32,
        max_temp: i32,
        /// Output below one step of fluid.
        owed: u64,
        /// What it told the power stage it can give, micro-joules, and what was
        /// taken of that in the last tick.
        offered: u64,
        given: u64,
        pub(crate) on: bool,
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BoilerView {
    pub state: BoilerState,
    /// Made in the last tick, 1/65536 unit.
    pub made: u64,
    /// Heat left of the burning fuel, micro-joules.
    pub fuel_energy: u64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GeneratorView {
    /// Micro-joules in the last tick, and what it could have given.
    pub given: u64,
    pub offered: u64,
    pub fuel_energy: u64,
}

/// Whether a visited machine stays on its list.
type Stay = bool;

impl World {
    pub(crate) fn boiler_insert(&mut self, id: EntityId, info: &EntityInfo, data: &EntityData) {
        let EntityData::Boiler { usage, target_temp, source } = data else { return };
        let protos = self.protos.clone();
        let plan = &protos.plans[info.proto.idx()];
        let filter = |pick: fn(&crate::plumbing::NodePlan) -> bool| plan.iter().find(|b| pick(b)).map_or(FluidId::NONE, |b| b.filter);
        let quality = &protos.qualities[info.quality.idx()];
        let min_heat = protos.plumbing.heat.get(&info.proto).map_or(0, |h| centi(h.min_working).max(0) as u32);
        let row = BoilerRow {
            id,
            water: TapId::NONE,
            steam: TapId::NONE,
            heat: HeatId::NONE,
            fire: Fire::new(&mut self.inv, source),
            rate: if tune::QUALITY_SCALES_HEAT { by_quality(*usage, quality) } else { *usage },
            fluid_in: filter(|b| b.takes),
            fluid_out: filter(|b| b.gives),
            target: centi(*target_temp),
            min_heat,
            carry: 0,
            owed: 0,
            made: 0,
            state: BoilerState::NoInput as u8,
            on: false,
        };
        self.pipes.boilers.push(row);
    }

    pub(crate) fn generator_insert(&mut self, id: EntityId, info: &EntityInfo, data: &EntityData) {
        let EntityData::Generator { fluid_per_tick, max_temp, effectivity, max_output, source } = data else { return };
        let protos = self.protos.clone();
        let quality = &protos.qualities[info.quality.idx()];
        let plan = &protos.plans[info.proto.idx()];
        let scaled = |v: u64| if tune::QUALITY_SCALES_HEAT { by_quality(v, quality) } else { v };
        let row = GeneratorRow {
            id,
            tap: TapId::NONE,
            fire: Fire::new(&mut self.inv, source),
            rate: scaled(*fluid_per_tick),
            volume: plan.iter().find(|b| b.takes).map_or(0, |b| b.capacity),
            rating: scaled(*max_output),
            effectivity: f2i(effectivity * BP as f64 + 0.5).clamp(0, u32::MAX as i64) as u32,
            max_temp: centi(*max_temp),
            owed: 0,
            offered: 0,
            given: 0,
            on: false,
        };
        self.pipes.generators.push(row);
    }

    /// The fire of a boiler, generator or reactor.
    pub(crate) fn fire_of(&self, class: Class, i: usize) -> Option<&Fire> {
        let f = match class {
            Class::Boiler => &self.pipes.boilers[i].fire,
            Class::Generator => &self.pipes.generators[i].fire,
            Class::Reactor => &self.pipes.reactors[i].fire,
            _ => return None,
        };
        f.fuel.is_some().then_some(f)
    }
    pub(crate) fn fire_burns(&self, class: Class, i: usize, item: ItemId) -> bool {
        let proto = self.protos.items.get(item.idx());
        self.fire_of(class, i).is_some_and(|f| proto.is_some_and(|p| p.fuel_mask & f.mask != 0 && p.fuel_value > 0))
    }
    pub(crate) fn fire_set(&mut self, class: Class, i: usize, uj: u64) {
        match class {
            Class::Boiler => self.pipes.boilers[i].fire.store = uj,
            Class::Generator => self.pipes.generators[i].fire.store = uj,
            _ => {}
        }
    }

    // --- boilers ----------------------------------------------------------------

    pub(crate) fn run_boilers(&mut self) {
        let mut list = std::mem::take(&mut self.pipes.boilers_on);
        list.retain(|&id| match self.ents.locate(id) {
            Some((Class::Boiler, i)) => {
                let stay = self.run_boiler(i);
                self.pipes.boilers[i].on = stay;
                stay
            }
            _ => false,
        });
        self.pipes.boilers_on = list;
    }

    fn boiler_stop(&mut self, i: usize, state: BoilerState) -> Stay {
        let b = &mut self.pipes.boilers[i];
        (b.state, b.made, b.carry) = (state as u8, 0, 0);
        false
    }

    fn run_boiler(&mut self, i: usize) -> Stay {
        let b = self.pipes.boilers[i];
        let protos = self.protos.clone();
        let (Some(fin), Some(fout)) = (protos.fluids.get(b.fluid_in.idx()), protos.fluids.get(b.fluid_out.idx())) else {
            return self.boiler_stop(i, BoilerState::NoInput);
        };
        if b.water.is_none() || b.steam.is_none() {
            return self.boiler_stop(i, BoilerState::NoInput);
        }
        let net = &mut self.pipes.net;
        let (cap_in, cap_out) = (fin.heat_capacity.max(1), fout.heat_capacity.max(1));
        let there = net.available(b.water, b.fluid_in);
        let temp = net.tap_segment(b.water).map_or(0, |s| net.info(s).temp);
        // Heat that makes one whole unit of output.
        let unit = (cap_out as u128 * (b.target as i64 - temp as i64).max(0) as u128 / DEGREE as u128).max(1);
        let one = FLUID_ONE as u128;

        let budget = b.rate + b.carry;
        let full = (budget as u128 * one / unit) as u64;
        let room = net.room(b.steam, b.fluid_out);
        if room == 0 {
            // Not for the first trickle: others that are still awake take that.
            let most = net.tap_segment(b.steam).map_or(1, |s| net.info(s).capacity);
            net.wait_put(b.steam, b.fluid_out, full.clamp(1, most));
            return self.boiler_stop(i, BoilerState::OutputFull);
        }
        // The input used is owed in parts too small to take one by one.
        let spare = (there as u128 * cap_in as u128 + cap_in as u128 - 1).saturating_sub(b.owed as u128);
        let fed = (spare / cap_out as u128).min(u64::MAX as u128) as u64;
        if there == 0 || fed == 0 {
            net.wait_take(b.water, b.fluid_in, there + 1);
            return self.boiler_stop(i, BoilerState::NoInput);
        }
        let mut n = full.min(room).min(fed);
        let mut heat = (n as u128 * unit).div_ceil(one) as u64;
        if b.heat.is_some() {
            let got = self.pipes.heat.take(b.heat, heat, b.min_heat);
            if got < heat {
                n = n.min((got as u128 * one / unit) as u64);
                heat = got;
            }
            if n == 0 {
                self.pipes.heat.add(b.heat, got);
                self.pipes.heat.wait_temp(b.heat, b.min_heat + 1);
                return self.boiler_stop(i, BoilerState::NoHeat);
            }
        } else {
            let mut store = b.fire.store;
            let lit = b.fire.fuel.is_some()
                && self.inv.burn(&mut self.ents, &protos, (b.fire.fuel, b.fire.burnt), &mut store, b.fire.cost(heat));
            self.pipes.boilers[i].fire.store = store;
            if !lit {
                if b.fire.fuel.is_some() {
                    self.sleep_link(b.id, 0, b.fire.fuel, WaitKind::InvAdd);
                }
                return self.boiler_stop(i, BoilerState::NoHeat);
            }
        }
        let owed = n as u128 * cap_out as u128 + b.owed as u128;
        let net = &mut self.pipes.net;
        net.take(b.water, (owed / cap_in as u128) as u64);
        net.put(b.steam, b.fluid_out, n, b.target);
        let row = &mut self.pipes.boilers[i];
        row.owed = (owed % cap_in as u128) as u64;
        row.carry = if n == full { budget - heat } else { 0 };
        (row.made, row.state) = (n, BoilerState::Working as u8);
        true
    }

    pub fn boiler_view(&self, id: EntityId) -> Option<BoilerView> {
        use BoilerState::*;
        let Some((Class::Boiler, i)) = self.ents.locate(id) else { return None };
        let b = &self.pipes.boilers[i];
        Some(BoilerView {
            state: [NoInput, Working, OutputFull, NoHeat][b.state as usize & 3],
            made: b.made,
            fuel_energy: b.fire.store,
        })
    }
    /// Part of its full output a boiler made in the last tick, in 1/65536.
    pub(crate) fn boiler_level(&self, i: usize) -> u32 {
        let b = &self.pipes.boilers[i];
        let Some(f) = self.protos.fluids.get(b.fluid_out.idx()) else { return 0 };
        let unit = f.heat_capacity as u128 * (b.target - self.protos.default_temp(b.fluid_out)).max(0) as u128 / DEGREE as u128;
        (b.made as u128 * unit / b.rate.max(1) as u128).min(65536) as u32
    }

    // --- generators ---------------------------------------------------------------

    pub(crate) fn run_generators(&mut self) {
        if self.pipes.generators.is_empty() {
            return;
        }
        // One that is not used stays off the list until its network, or any
        // network after a change to the wiring, draws on generators again.
        let mut wake = std::mem::take(&mut self.pipes.rewired);
        let power = &self.grid.net;
        for n in power.networks() {
            let now = power.flow(n).generated > 0;
            if n.idx() >= self.pipes.lit.len() {
                self.pipes.lit.resize(n.idx() + 1, false);
            }
            wake |= now && !self.pipes.lit[n.idx()];
            self.pipes.lit[n.idx()] = now;
        }
        if wake {
            let mut idle = std::mem::take(&mut self.pipes.generators_idle);
            for id in idle.drain(..) {
                if let Some((Class::Generator, i)) = self.ents.locate(id) {
                    if !self.pipes.generators[i].on {
                        self.pipes.generators[i].on = true;
                        self.pipes.generators_on.push(id);
                    }
                }
            }
            self.pipes.generators_idle = idle;
        }
        let mut list = std::mem::take(&mut self.pipes.generators_on);
        list.retain(|&id| match self.ents.locate(id) {
            Some((Class::Generator, i)) => {
                let stay = self.run_generator(i);
                self.pipes.generators[i].on = stay;
                stay
            }
            _ => false,
        });
        self.pipes.generators_on = list;
    }

    fn generator_offer(&mut self, i: usize, uj: u64, given: u64) {
        let g = &mut self.pipes.generators[i];
        g.given = given;
        if g.offered != uj {
            g.offered = uj;
            let id = g.id;
            self.set_generator_output(id, uj);
        }
    }

    /// Pay for what the power stage took, then offer what the next can have.
    fn run_generator(&mut self, i: usize) -> Stay {
        let g = self.pipes.generators[i];
        let member = self.grid.member_of(g.id);
        let given = if member.is_some() { self.grid.net.produced(member) } else { 0 };
        let full = if g.fire.fuel.is_some() {
            let mut store = g.fire.store;
            let fire = (g.fire.fuel, g.fire.burnt);
            if !self.inv.burn(&mut self.ents, &self.protos, fire, &mut store, g.fire.cost(given)) {
                // The last of it did not quite pay for the tick it was used in.
                store = 0;
            }
            self.pipes.generators[i].fire.store = store;
            let more = self.inv.slots(g.fire.fuel).iter().any(|s| s.count > 0);
            if store == 0 && !more {
                self.generator_offer(i, 0, given);
                self.sleep_link(g.id, 0, g.fire.fuel, WaitKind::InvAdd);
                return false;
            }
            self.generator_offer(i, g.rating, given);
            true
        } else {
            let net = &mut self.pipes.net;
            let Some(seg) = net.tap_segment(g.tap).filter(|_| g.tap.is_some()) else {
                self.generator_offer(i, 0, given);
                return false;
            };
            let s = net.info(seg);
            let one = FLUID_ONE as u128;
            // Output of one whole unit of this fluid.
            let unit = self.protos.fluids.get(s.fluid.idx()).map_or(0, |f| {
                let warm = (s.temp.min(g.max_temp) as i64 - centi(f.default_temp) as i64).max(0) as u128;
                (f.heat_capacity as u128 * warm / DEGREE as u128 + f.fuel_value as u128) * g.effectivity as u128 / BP as u128
            });
            let mut left = s.amount;
            if unit > 0 {
                let owed = given as u128 * one + g.owed as u128;
                self.pipes.generators[i].owed = (owed % unit) as u64;
                left -= net.take(g.tap, (owed / unit).min(u64::MAX as u128) as u64).amount;
            }
            // Its own part of the segment, so that together they never promise
            // more than there is.
            let share = |amount: u64| (amount as u128 * g.volume as u128 / s.capacity as u128) as u64;
            let can = if unit == 0 || s.over_extent() { 0 } else { g.rate.min(share(left)) };
            if can == 0 {
                let least = (s.capacity as u128).div_ceil(g.volume.max(1) as u128) as u64;
                let fluid = if s.filter.is_some() { s.filter } else { s.fluid };
                let asleep = net.wait_take(g.tap, fluid, least.max(left + 1).min(s.capacity));
                self.generator_offer(i, 0, given);
                return !asleep;
            }
            let most = (can as u128 * unit / one) as u64;
            self.generator_offer(i, if g.rating > 0 { most.min(g.rating) } else { most }, given);
            can == g.rate
        };
        if full && given == 0 {
            self.pipes.generators_idle.push(g.id);
            return false;
        }
        true
    }

    pub fn generator_view(&self, id: EntityId) -> Option<GeneratorView> {
        let Some((Class::Generator, i)) = self.ents.locate(id) else { return None };
        let g = &self.pipes.generators[i];
        Some(GeneratorView { given: g.given, offered: g.offered, fuel_energy: g.fire.store })
    }
}
