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
use crate::stats::Count;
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
        pub(crate) fluid_in: FluidId,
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

// --- world-fix ---
/// What one boiler may take and give this tick. Boilers on one pipe run are
/// given equal parts for equal needs before any of them runs, so that their
/// order does not matter.
#[derive(Clone, Copy, Default)]
pub(crate) struct Load {
    water: u32,
    steam: u32,
    /// Output it could make, 1/65536 unit.
    want: u64,
    room: u64,
    there: u64,
}

/// What the boilers of one segment want together, and how many they are.
type Wants = (u128, u32);

/// Working memory of the stage. Between ticks all of it is empty.
#[derive(Default)]
pub(crate) struct Steam {
    /// One for each boiler on the list.
    loads: Vec<Option<Load>>,
    /// By segment, of the water and of the steam side.
    wants: [Vec<Wants>; 2],
}

fn want_more(all: &mut Vec<Wants>, seg: u32, want: u64) {
    if all.len() <= seg as usize {
        all.resize(seg as usize + 1, (0, 0));
    }
    let w = &mut all[seg as usize];
    *w = (w.0 + want as u128, w.1 + 1);
}

/// The part of `all` for a boiler that wants `want`.
fn part_of(all: u64, want: u64, (sum, n): Wants) -> u64 {
    if sum > 0 && n > 1 { ratio(all, want, sum) } else { all }
}

/// `a * b / c`, rounded down. The narrow path covers what a machine moves in a
/// tick and is several times cheaper.
#[inline]
fn ratio(a: u64, b: u64, c: u128) -> u64 {
    quotient(a as u128 * b as u128, c).0 as u64
}
/// Quotient and rest.
#[inline]
fn quotient(a: u128, b: u128) -> (u128, u128) {
    match (u64::try_from(a), u64::try_from(b)) {
        (Ok(a), Ok(b)) => ((a / b) as u128, (a % b) as u128),
        _ => (a / b, a % b),
    }
}

/// Answers of the machine before, which the next in a bank mostly shares.
#[derive(Default)]
struct Bank {
    /// Generators: what the power stage took from one of this source.
    source: Option<(u32, u16, u64)>,
    given: u64,
    /// Micro-joules in one whole unit of a fluid.
    fluid: Option<(FluidId, i32, i32, u32)>,
    unit: u128,
    /// `given` in units of the fluid, and what is left over.
    draw: Option<(u64, u128)>,
    whole: u128,
    rest: u128,
    /// Row in the statistics.
    owner: Option<(SurfaceId, ForceId)>,
    row: u16,
}

impl Bank {
    /// What `given` micro-joules and `owed` cost in units of `unit`, and what
    /// is owed after that. One division for a bank: each machine owes less than
    /// a unit, unless the fluid just changed.
    fn due(&mut self, given: u64, owed: u64, unit: u128) -> (u128, u64) {
        if self.draw != Some((given, unit)) {
            self.draw = Some((given, unit));
            (self.whole, self.rest) = quotient(given as u128 * FLUID_ONE as u128, unit);
        }
        let owed = self.rest + owed as u128;
        match owed {
            _ if owed < unit => (self.whole, owed as u64),
            _ if owed < 2 * unit => (self.whole + 1, (owed - unit) as u64),
            _ => (self.whole + owed / unit, (owed % unit) as u64),
        }
    }
}

#[test]
fn a_bank_pays_what_each_machine_would_by_itself() {
    let (mut rng, mut bank) = (Rng::new(5), Bank::default());
    let any = |rng: &mut Rng| (((rng.next_u32() as u64) << 32 | rng.next_u32() as u64) >> rng.below(64)).max(1);
    let (mut given, mut unit) = (1, 1);
    for k in 0..200_000 {
        if k % 3 == 0 {
            (given, unit) = (any(&mut rng), any(&mut rng));
        }
        let owed = if k % 2 == 0 { any(&mut rng) } else { any(&mut rng) % unit };
        let all = given as u128 * FLUID_ONE as u128 + owed as u128;
        let (due, left) = bank.due(given, owed, unit as u128);
        assert_eq!((due, left as u128), (all / unit as u128, all % unit as u128));
        assert_eq!(quotient(all, given as u128), (all / given as u128, all % given as u128));
    }
}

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
        if self.pipes.boilers_on.is_empty() {
            return;
        }
        let mut list = std::mem::take(&mut self.pipes.boilers_on);
        // --- world-fix ---
        let mut steam = std::mem::take(&mut self.steam);
        for &id in &list {
            let load = self.boiler_load(id);
            if let Some(l) = load {
                want_more(&mut steam.wants[0], l.water, l.want);
                want_more(&mut steam.wants[1], l.steam, l.want);
            }
            steam.loads.push(load);
        }
        let (protos, mut bank) = (self.protos.clone(), Bank::default());
        let mut k = 0;
        list.retain(|&id| {
            let load = steam.loads[k].unwrap_or_default();
            k += 1;
            let Some((Class::Boiler, i)) = self.ents.locate(id) else { return false };
            let own = |all, seg: u32, side: usize| {
                part_of(all, load.want, steam.wants[side].get(seg as usize).copied().unwrap_or_default())
            };
            let (room, there) = (own(load.room, load.steam, 1), own(load.there, load.water, 0));
            let stay = self.run_boiler(i, (room, there), &protos, &mut bank);
            self.pipes.boilers[i].on = stay;
            self.boiler_emits(i); // combat
            stay
        });
        for l in steam.loads.drain(..).flatten() {
            steam.wants[0][l.water as usize] = (0, 0);
            steam.wants[1][l.steam as usize] = (0, 0);
        }
        self.steam = steam;
        self.pipes.boilers_on = list;
    }

    // --- combat ---
    /// In proportion to what it made, in eighths rounded up.
    fn boiler_emits(&mut self, i: usize) {
        if !self.protos.combat.emission.is_empty() {
            let level = (self.boiler_level(i) as u64 * crate::combat::FULL).div_ceil(65536);
            self.combat.emit(&self.ents, self.pipes.boilers[i].id, level);
        }
    }

    fn boiler_load(&self, id: EntityId) -> Option<Load> {
        let Some((Class::Boiler, i)) = self.ents.locate(id) else { return None };
        let (b, net) = (&self.pipes.boilers[i], &self.pipes.net);
        if b.water.is_none() || b.steam.is_none() {
            return None;
        }
        let (water, steam) = (net.level(b.water)?, net.tap_segment(b.steam)?);
        let unit = self.boiler_unit(b, water.temp);
        let want = ratio(b.rate + b.carry, FLUID_ONE, unit);
        let (room, there) = (net.room(b.steam, b.fluid_out), net.available(b.water, b.fluid_in));
        Some(Load { water: water.seg.0, steam: steam.0, want, room, there })
    }
    /// Heat that makes one whole unit of output from input at `temp`.
    fn boiler_unit(&self, b: &BoilerRow, temp: i32) -> u128 {
        let cap = self.protos.fluids.get(b.fluid_out.idx()).map_or(1, |f| f.heat_capacity.max(1));
        ratio(cap, (b.target as i64 - temp as i64).max(0) as u64, DEGREE as u128).max(1) as u128
    }
    /// A boiler starts: those on its pipe that slept for want of room join in,
    /// or it would take every trickle and leave them asleep.
    pub(crate) fn boiler_peers(&mut self, i: usize) {
        let steam = |w: &World, k: usize| {
            let t = w.pipes.boilers[k].steam;
            if t.is_some() { w.pipes.net.tap_segment(t) } else { None }
        };
        let Some(own) = steam(self, i) else { return };
        for k in 0..self.pipes.boilers.len() {
            let b = &self.pipes.boilers[k];
            if !b.on && b.state == BoilerState::OutputFull as u8 && steam(self, k) == Some(own) {
                self.pipes.boilers[k].on = true;
                self.pipes.boilers_on.push(self.pipes.boilers[k].id);
            }
        }
    }

    fn boiler_stop(&mut self, i: usize, state: BoilerState) -> Stay {
        let b = &mut self.pipes.boilers[i];
        (b.state, b.made, b.carry) = (state as u8, 0, 0);
        false
    }

    /// `room` and `there` are its parts of the room for steam and of the water.
    fn run_boiler(&mut self, i: usize, (room, there): (u64, u64), protos: &Prototypes, bank: &mut Bank) -> Stay {
        let b = self.pipes.boilers[i];
        let (Some(fin), Some(fout)) = (protos.fluids.get(b.fluid_in.idx()), protos.fluids.get(b.fluid_out.idx())) else {
            return self.boiler_stop(i, BoilerState::NoInput);
        };
        if b.water.is_none() || b.steam.is_none() {
            return self.boiler_stop(i, BoilerState::NoInput);
        }
        let temp = self.pipes.net.level(b.water).map_or(0, |s| s.temp);
        let unit = self.boiler_unit(&b, temp);
        let net = &mut self.pipes.net;
        let (cap_in, cap_out) = (fin.heat_capacity.max(1), fout.heat_capacity.max(1));
        let one = FLUID_ONE as u128;

        let budget = b.rate + b.carry;
        let full = ratio(budget, FLUID_ONE, unit);
        if room == 0 {
            // Not for the first trickle, or it would be up again every tick.
            let most = net.level(b.steam).map_or(1, |s| s.capacity);
            let asleep = net.wait_put(b.steam, b.fluid_out, full.clamp(1, most));
            return self.boiler_stop(i, BoilerState::OutputFull) || !asleep;
        }
        // The input used is owed in parts too small to take one by one.
        let spare = (there as u128 * cap_in as u128 + cap_in as u128 - 1).saturating_sub(b.owed as u128);
        let fed = quotient(spare, cap_out as u128).0.min(u64::MAX as u128) as u64;
        if there == 0 || fed == 0 {
            // More than there is for all of them together.
            let all = net.available(b.water, b.fluid_in);
            let asleep = net.wait_take(b.water, b.fluid_in, all + 1);
            return self.boiler_stop(i, BoilerState::NoInput) || !asleep && all > 0;
        }
        let mut n = full.min(room).min(fed);
        let mut heat = (n as u128 * unit).div_ceil(one) as u64;
        if b.heat.is_some() {
            let got = self.pipes.heat.take(b.heat, heat, b.min_heat);
            if got < heat {
                n = n.min(ratio(got, FLUID_ONE, unit));
                heat = got;
            }
            if n == 0 {
                self.pipes.heat.add(b.heat, got);
                self.pipes.heat.wait_temp(b.heat, b.min_heat + 1);
                return self.boiler_stop(i, BoilerState::NoHeat);
            }
        } else {
            let (mut store, row) = (b.fire.store, self.stats_row(b.id, bank));
            let lit = b.fire.fuel.is_some()
                && self.inv.burn(&mut self.ents, protos, (b.fire.fuel, b.fire.burnt), &mut store, b.fire.cost(heat), (&mut self.stats, row));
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
        let (due, rest) = quotient(owed, cap_in as u128);
        let used = net.take(b.water, due as u64).amount;
        net.put(b.steam, b.fluid_out, n, b.target);
        let row = self.stats_row(b.id, bank);
        self.stats.add(row, Count::FluidUsed, b.fluid_in.idx(), used);
        self.stats.add(row, Count::FluidMade, b.fluid_out.idx(), n);
        let row = &mut self.pipes.boilers[i];
        row.owed = rest as u64;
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
        let unit = ratio(f.heat_capacity, (b.target - self.protos.default_temp(b.fluid_out)).max(0) as u64, DEGREE as u128);
        quotient(b.made as u128 * unit as u128, b.rate.max(1) as u128).0.min(65536) as u32
    }

    /// Enter what a boiler, generator or turret made and used in the statistics.
    pub(crate) fn count_fluid(&mut self, id: EntityId, f: FluidId, made: u64, used: u64) {
        if made + used > 0 {
            let info = self.ents.info(id).expect("row without entity");
            let row = self.stats.row(info.surface, info.force);
            self.stats.add(row, Count::FluidMade, f.idx(), made);
            self.stats.add(row, Count::FluidUsed, f.idx(), used);
        }
    }

    fn stats_row(&mut self, id: EntityId, bank: &mut Bank) -> u16 {
        let info = self.ents.info(id).expect("row without entity");
        if bank.owner != Some((info.surface, info.force)) {
            bank.owner = Some((info.surface, info.force));
            bank.row = self.stats.row(info.surface, info.force);
        }
        bank.row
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
        let (mut list, mut bank) = (std::mem::take(&mut self.pipes.generators_on), Bank::default());
        list.retain(|&id| match self.ents.locate(id) {
            Some((Class::Generator, i)) => {
                let stay = self.run_generator(i, &mut bank);
                self.pipes.generators[i].on = stay;
                stay
            }
            _ => false,
        });
        self.pipes.generators_on = list;
    }

    /// For the end of an import: say what generators can give in the first tick.
    /// Otherwise that is not known before its fluid stage, and the blackout until
    /// then costs every machine around a beacon the work of several ticks.
    pub(crate) fn generators_settle(&mut self) {
        let all = self.pipes.generators.iter_mut().filter(|g| !g.on);
        let all = all.map(|g| {
            g.on = true;
            g.id
        });
        self.pipes.generators_on.extend(all);
        self.run_generators();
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
    fn run_generator(&mut self, i: usize, bank: &mut Bank) -> Stay {
        let g = self.pipes.generators[i];
        let member = self.grid.member_of(g.id);
        let given = if member.is_none() {
            0
        } else {
            let source = self.grid.net.source(member);
            if source.is_none() || source != bank.source {
                (bank.source, bank.given) = (source, self.grid.net.produced(member));
            }
            bank.given
        };
        let full = if g.fire.fuel.is_some() {
            let (mut store, row) = (g.fire.store, self.stats_row(g.id, bank));
            let fire = (g.fire.fuel, g.fire.burnt);
            if !self.inv.burn(&mut self.ents, &self.protos, fire, &mut store, g.fire.cost(given), (&mut self.stats, row)) {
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
            let Some(s) = (if g.tap.is_some() { net.level(g.tap) } else { None }) else {
                self.generator_offer(i, 0, given);
                return false;
            };
            // Output of one whole unit of this fluid.
            let fluid = Some((s.fluid, s.temp, g.max_temp, g.effectivity));
            if fluid != bank.fluid {
                (bank.fluid, bank.draw) = (fluid, None);
                bank.unit = self.protos.fluids.get(s.fluid.idx()).map_or(0, |f| {
                    let warm = (s.temp.min(g.max_temp) as i64 - centi(f.default_temp) as i64).max(0) as u128;
                    (f.heat_capacity as u128 * warm / DEGREE as u128 + f.fuel_value as u128) * g.effectivity as u128 / BP as u128
                });
            }
            let (unit, mut left) = (bank.unit, s.amount);
            if unit > 0 {
                let (due, owed) = bank.due(given, g.owed, unit);
                self.pipes.generators[i].owed = owed;
                let used = net.take(g.tap, due.min(u64::MAX as u128) as u64).amount;
                left -= used;
                if used > 0 {
                    let row = self.stats_row(g.id, bank);
                    self.stats.add(row, Count::FluidUsed, s.fluid.idx(), used);
                }
            }
            let net = &mut self.pipes.net;
            // Its own part of the segment, so that together they never promise
            // more than there is.
            let part = left as u128 * g.volume as u128;
            let can = if unit == 0 || s.blocked {
                0
            } else if part >= g.rate as u128 * s.capacity as u128 {
                g.rate
            } else {
                quotient(part, s.capacity as u128).0 as u64
            };
            if can == 0 {
                let least = (s.capacity as u128).div_ceil(g.volume.max(1) as u128) as u64;
                let fluid = if s.filter.is_some() { s.filter } else { s.fluid };
                let asleep = net.wait_take(g.tap, fluid, least.max(left + 1).min(s.capacity));
                self.generator_offer(i, 0, given);
                return !asleep;
            }
            let most = (can as u128 * unit / FLUID_ONE as u128) as u64;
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
