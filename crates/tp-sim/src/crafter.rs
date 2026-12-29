//! Crafting machines: chosen, fixed or automatic recipe (DESIGN section 9).
//!
//! A running machine is one timer event. A blocked one is one waiter on the
//! inventory that blocks it. Neither is visited in between.

// --- circuits ---
mod circuit;
mod outlet;
// --- space ---
mod silo;

use crate::entity::{WaitKey, WaitKind};
use crate::inventory::{sleep_on, Inventories, InvId, Slot};
use crate::job::{job_len_up, ClockId, Job, CLOCK_ONE};
use crate::proto::*;
use crate::stats::Count;
use crate::tune;
use crate::world::{next_rng, World};
use tp_base::*;
use tp_fluid::{Given, Stock, TapId};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum CrafterState {
    NoRecipe = 0,
    WaitIngredients = 1,
    Crafting = 2,
    OutputFull = 3,
    /// Out of fuel. An electric machine without power stays `Crafting` on a
    /// clock that stands still.
    NoPower = 4,
}
use CrafterState::*;

/// Picks its recipe from its input.
const AUTO: u8 = 1;
const BURNER: u8 = 2;
/// The working draw is currently reported to the power stage. Measured: the tick in
/// which a craft ends is paid for in full like the others, so it stays on for one
/// more power stage (`World::spent`).
const WORKING: u8 = 4;
/// Stopped in mid-craft because a bonus product does not fit. The job then
/// counts from zero, not from its clock.
const PAUSED: u8 = 64;
/// A craft that takes a whole number of ticks is over in the last of them, and
/// not in the one after; see `ends_early`.
const EARLY: u8 = 128;
const NO_OUTLET: u32 = u32::MAX;

state_struct! {
    /// Everything a craft cycle touches: one cache line per machine.
    #[repr(align(64))]
    #[derive(Clone, Copy, Debug)]
    pub struct Hot {
        /// Its length is the current time per craft, also while idle.
        pub(crate) job: Job,
        pub(crate) id: EntityId,
        pub(crate) input: InvId,
        pub(crate) output: InvId,
        /// Start of the fluid amounts: inputs, then outputs, in recipe order.
        fluids: u32,
        /// Productivity progress when the present craft started, basis points.
        /// Below zero if the bonus cycle was due during the craft.
        bar: i32,
        /// Finished cycles, bonus cycles included.
        cycles: u32,
        /// Productivity and quality effects, basis points.
        bonus: u16,
        quality_chance: u16,
        recipe: RecipeId,
        stat_row: u16,
        state: u8,
        flags: u8,
        recipe_quality: QualityId,
        /// Crafts' worth of ingredients automation keeps in stock.
        overload: u8,
        /// Its row in `Crafters::outlets`, if it puts its results out by itself.
        outlet: u32,
    }
}
const _: () = assert!(size_of::<Hot>() == 64);

state_struct! {
    /// Touched only when modules, beacons, recipe or fuel change.
    #[derive(Clone, Copy, Debug)]
    pub struct Cold {
        /// Electric draw in micro-joules per tick, idle part included.
        draw_working: u64,
        draw_idle: u64,
        /// Heat left in the burner and heat one craft needs, micro-joules.
        fuel_energy: u64,
        craft_energy: u64,
        modules: InvId,
        fuel: InvId,
        burnt: InvId,
        beacon: Effects,
    }
}

state_struct! {
    #[derive(Default)]
    pub struct Crafters {
        pub(crate) hot: Vec<Hot>,
        cold: Vec<Cold>,
        /// Few machines have one. `spare` are rows nobody uses.
        outlets: Vec<crate::outlet::Outlet>,
        spare: Vec<u32>,
    }
}

impl Crafters {
    /// Draws as if at work, but has no craft under way.
    #[inline]
    fn is_spent(&self, i: usize) -> bool {
        let h = &self.hot[i];
        h.flags & WORKING != 0 && h.state != CrafterState::Crafting as u8
    }
    pub(crate) fn heap_bytes(&self) -> usize {
        self.hot.capacity() * size_of::<Hot>() + self.cold.capacity() * size_of::<Cold>()
    }
    /// See `World::preload`. Rows of other classes are `usize::MAX`.
    #[inline]
    pub(crate) fn preload(&self, rows: &[usize], inv: &Inventories) {
        let hot = |i: &usize| self.hot.get(*i);
        let mut sum = 0;
        for h in rows.iter().filter_map(hot) {
            sum ^= h.input.0;
        }
        for h in rows.iter().filter_map(hot) {
            sum ^= inv.start(h.input) ^ inv.start(h.output);
        }
        for h in rows.iter().filter_map(hot) {
            for id in [h.input, h.output] {
                sum ^= inv.slots(id).first().map_or(0, |s| s.count);
            }
        }
        std::hint::black_box(sum);
    }
    /// Fuel, module and burnt-fuel inventories, `NONE` where absent.
    pub(crate) fn side_inventories(&self, i: usize) -> (InvId, InvId, InvId) {
        let c = &self.cold[i];
        (c.fuel, c.modules, c.burnt)
    }
}

/// Read-only summary for GUIs, frames and tests.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CrafterView {
    pub state: CrafterState,
    pub recipe: RecipeId,
    pub quality: QualityId,
    /// Current craft, in 1/65536.
    pub progress: u32,
    /// Towards the next bonus cycle, basis points.
    pub bonus_progress: u32,
    /// What each craft adds to that.
    pub bonus: u32,
    pub cycles: u32,
    /// Time per craft in clock units.
    pub craft_len: u64,
    pub clock: ClockId,
    /// Electric draw at full satisfaction, micro-joules per tick.
    pub draw: u64,
    /// Heat left in the burner, and what one craft needs, micro-joules.
    pub fuel_energy: u64,
    pub craft_energy: u64,
}

/// Slot holding `item`, trying the recipe-order position first.
#[inline]
fn find(slots: &[Slot], hint: usize, item: ItemId, q: QualityId) -> Option<usize> {
    if slots.get(hint).is_some_and(|s| s.holds(item, q)) {
        return Some(hint);
    }
    slots.iter().position(|s| s.holds(item, q))
}

/// Room for a finished craft's products. A product may fill its slot to a stack,
/// or to one craft's worth where that is more. A machine starts whether there is
/// room or not and holds a finished craft until there is.
#[inline]
fn output_ready(r: &RecipeProto, slots: &[Slot], q: QualityId, auto: bool, stack: impl Fn(ItemId) -> u32) -> bool {
    let mut need_empty = 0;
    for (i, p) in r.products.iter().enumerate() {
        match find(slots, i, p.item, q) {
            Some(at) => {
                let most = p.most();
                if slots[at].count + most > stack(p.item).max(most) {
                    return false;
                }
            }
            None => need_empty += 1,
        }
    }
    if need_empty > 0 && slots.iter().filter(|s| s.item.is_none()).count() < need_empty {
        return false;
    }
    // Slots past the recipe's own hold better-quality products.
    auto || slots.iter().skip(r.products.len()).all(|s| s.item.is_none() || s.count < stack(s.item))
}

/// Add to the matching or first free slot; false if there is neither.
#[inline]
fn deposit(slots: &mut [Slot], hint: usize, item: ItemId, quality: QualityId, count: u32) -> bool {
    let at = find(slots, hint, item, quality).or_else(|| slots.iter().position(|s| s.item.is_none()));
    match at {
        Some(i) => {
            slots[i] = Slot { count: slots[i].count + count, item, quality };
            true
        }
        None => false,
    }
}

/// Quality of one product: a first step at `chance`, then further steps at each
/// quality's own chain chance.
pub(crate) fn roll_quality(p: &Table<QualityProto>, rng: &mut Rng, from: QualityId, chance: u16) -> QualityId {
    let q = &p[from.idx()];
    let first = (q.next_chance as u128 * chance as u128 / BP as u128) as u64;
    if q.next.is_none() || rng.next_u32() as u64 >= first {
        return from;
    }
    let mut at = q.next;
    loop {
        let q = &p[at.idx()];
        if q.next.is_none() || rng.next_u32() as u64 >= q.chain_chance {
            return at;
        }
        at = q.next;
    }
}

/// Whether a craft whose time is up exactly at the end of a tick is finished in
/// that tick or the next. The game adds up seconds in floating point, and which
/// it is hangs on how the sum comes out: a craft of 1/2 second at speed 5/4 is
/// finished in its 25th tick, one of 21 seconds at speed 3 in its 420th. Measured
/// on five pairs of time and speed, all as this predicts.
///
/// This follows the sum tick by tick, so ask [`World::ends_early`], which
/// remembers: when power comes back, thousands of machines ask about a few pairs.
fn ends_early(speed: f64, energy: f64) -> bool {
    let step = speed / TICKS_PER_SECOND as f64;
    if step <= 0.0 || energy / step > 100_000.0 {
        return false;
    }
    let mut sum = 0.0;
    let mut crafts = 0;
    while crafts < 8 {
        sum += step;
        if (sum - energy).abs() < 1e-9 * energy {
            return sum >= energy;
        }
        if sum >= energy {
            sum -= energy;
            crafts += 1;
            if step >= energy {
                return false;
            }
        }
    }
    false
}

impl World {
    pub(crate) fn crafter_proto(&self, i: usize) -> (&CrafterProto, QualityId) {
        let info = self.ents.info(self.crafters.hot[i].id).expect("row without entity");
        match &self.protos.entities[info.proto.idx()].data {
            EntityData::Crafter { c } => (c, info.quality),
            _ => unreachable!("crafter row with another prototype"),
        }
    }

    pub(crate) fn crafter_insert(&mut self, id: EntityId, c: &CrafterProto, surface: SurfaceId, force: ForceId) {
        let burner = c.source.kind == source::BURNER;
        let auto = c.auto_recipe;
        let stat_row = self.stats.row(surface, force);
        let (ins, outs) = if auto { (c.input_slots, c.output_slots) } else { (0, 0) };
        let outlet = if c.outlet == Pos::new(0, 0) { NO_OUTLET } else { self.crafters.outlet_new() };
        self.crafters.hot.push(Hot {
            job: Job::idle(ClockId::WORLD, 1),
            id,
            // Allocated together so both headers and both slot runs are adjacent.
            input: self.inv.alloc(ins, !auto),
            output: self.inv.alloc(outs, !auto),
            fluids: 0,
            bar: 0,
            cycles: 0,
            bonus: 0,
            quality_chance: 0,
            recipe: RecipeId::NONE,
            stat_row,
            state: NoRecipe as u8,
            flags: if auto { AUTO } else { 0 } | if burner { BURNER } else { 0 },
            recipe_quality: self.protos.plain(),
            overload: 1,
            outlet,
        });
        let opt = |inv: &mut Inventories, n: u16| if n > 0 { inv.alloc(n, false) } else { InvId::NONE };
        self.crafters.cold.push(Cold {
            draw_working: 0,
            draw_idle: 0,
            fuel_energy: 0,
            craft_energy: 0,
            modules: opt(&mut self.inv, c.module_slots),
            fuel: opt(&mut self.inv, if burner { c.source.fuel_slots.max(1) } else { 0 }),
            burnt: opt(&mut self.inv, if burner { c.source.burnt_slots } else { 0 }),
            beacon: Effects::default(),
        });
        let i = self.crafters.hot.len() - 1;
        if c.fixed_recipe.is_some() {
            self.crafter_assign(i, c.fixed_recipe, self.protos.plain());
        } else {
            self.crafter_refresh(i);
        }
        self.ents.enqueue(id);
    }

    /// Return everything inside to `player` and free the row.
    pub(crate) fn crafter_remove(&mut self, i: usize, player: PlayerId) {
        self.crafter_eject(i, player);
        self.crafter_outlet_gone(i);
        let (h, c) = (self.crafters.hot[i], self.crafters.cold[i]);
        for inv in [c.modules, c.fuel, c.burnt] {
            self.give_all(inv, player);
        }
        for inv in [h.input, h.output, c.modules, c.fuel, c.burnt] {
            self.inv.release(&mut self.ents, inv);
        }
        self.crafters.hot.swap_remove(i);
        self.crafters.cold.swap_remove(i);
        if let Some(m) = self.crafters.hot.get(i) {
            self.ents.moved(m.id, i as u32);
        }
    }

    /// Stop, refund the craft in progress, and hand over inputs and outputs.
    fn crafter_eject(&mut self, i: usize, player: PlayerId) {
        let h = self.crafters.hot[i];
        self.ents.bump_token(h.id);
        if h.recipe.is_some() {
            let protos = self.protos.clone();
            let r = &protos.recipes[h.recipe.idx()];
            if h.state == Crafting as u8 || h.state == OutputFull as u8 {
                for g in &r.ingredients {
                    self.give(player, ItemStack { item: g.item, quality: h.recipe_quality, count: g.count });
                }
            }
            self.fluids.free(h.fluids, 2 * (r.fluids_in.len() + r.fluids_out.len()) as u32);
        }
        self.give_all(h.input, player);
        self.give_all(h.output, player);
        let h = &mut self.crafters.hot[i];
        h.state = NoRecipe as u8;
        h.flags &= !PAUSED;
        h.recipe = RecipeId::NONE;
    }

    /// How far the craft under way is, for the machine that takes this one's place: nobody gets
    /// the ingredients of it back any more.
    pub(crate) fn crafter_leave_craft(&mut self, i: usize) -> Option<f64> {
        let clock = self.crafter_clock(&self.crafters.hot[i]);
        let h = &mut self.crafters.hot[i];
        let done = match h.state {
            s if s == Crafting as u8 => h.job.progress(clock) as f64 / 65536.0,
            s if s == OutputFull as u8 => 1.0,
            _ => return None,
        };
        h.state = WaitIngredients as u8;
        Some(done)
    }

    /// The categories a player chooses a recipe from here. `None` where there is nothing to choose.
    pub(crate) fn crafter_choosable(&self, i: usize) -> Option<u64> {
        let (c, _) = self.crafter_proto(i);
        (!c.auto_recipe && c.fixed_recipe.is_none()).then_some(c.categories)
    }

    /// The recipes to offer for a machine: what it can make of what its force has open, in
    /// id order. `None` if it is no machine, or one that takes its recipe from what is put in.
    pub fn recipe_choices(&self, id: EntityId) -> Option<impl Iterator<Item = RecipeId> + '_> {
        let made = self.crafter_choosable(self.crafter_row(id)?)?;
        let force = self.ents.info(id)?.force;
        let all = self.protos.recipes.iter().enumerate().filter(move |(_, (_, p))| p.categories & made != 0 && !p.hidden);
        Some(all.map(|(r, _)| RecipeId(r as u16)).filter(move |r| self.recipe_open(force, *r)))
    }

    /// Player-chosen recipe. `NONE` clears it. False if it cannot be made here.
    pub(crate) fn crafter_set_recipe(&mut self, i: usize, r: RecipeId, q: QualityId, player: PlayerId) -> bool {
        let Some(made) = self.crafter_choosable(i) else { return false };
        if q.idx() >= self.protos.qualities.len() {
            return false;
        }
        if r.is_some() && self.protos.recipes.get(r.idx()).is_none_or(|p| p.categories & made == 0) {
            return false;
        }
        let id = self.crafters.hot[i].id;
        self.lift(id);
        self.crafter_eject(i, player);
        self.crafter_assign(i, r, q);
        self.plumb(id);
        let h = self.crafters.hot[i];
        self.inv.wake_both(&mut self.ents, h.input);
        self.inv.wake_both(&mut self.ents, h.output);
        self.ents.enqueue(h.id);
        true
    }

    /// As saved: no refunds, and no question whether a player could set it.
    pub(crate) fn crafter_import_recipe(&mut self, i: usize, r: RecipeId, q: QualityId) -> bool {
        if self.protos.recipes.get(r.idx()).is_none() || self.protos.qualities.get(q.idx()).is_none() {
            return false;
        }
        if self.crafters.hot[i].flags & AUTO != 0 {
            let h = &mut self.crafters.hot[i];
            (h.recipe, h.recipe_quality) = (r, q);
            self.crafter_refresh(i);
        } else {
            let id = self.crafters.hot[i].id;
            self.lift(id);
            self.crafter_eject(i, PlayerId::NONE);
            self.crafter_assign(i, r, q);
            self.plumb(id);
        }
        true
    }

    /// Shape the buffers of a non-automatic machine for a recipe.
    fn crafter_assign(&mut self, i: usize, r: RecipeId, q: QualityId) {
        let protos = self.protos.clone();
        let h = &mut self.crafters.hot[i];
        h.recipe = r;
        h.recipe_quality = q;
        h.bar = 0;
        let recipe = if r.is_some() { protos.recipes.get(r.idx()) } else { None };
        let (ings, prods): (&[Ingredient], &[Product]) = match recipe {
            Some(p) => {
                // An amount for each fluid, then a tap for each.
                let n = p.fluids_in.len() + p.fluids_out.len();
                h.fluids = self.fluids.alloc(2 * n as u32, 0);
                self.fluids.data[h.fluids as usize + n..][..n].fill(TapId::NONE.0 as u64);
                (&p.ingredients, &p.products)
            }
            None => (&[], &[]),
        };
        self.inv.reshape(h.input, ings.iter().map(|g| Slot::reserved(g.item, q)));
        self.inv.reshape(h.output, prods.iter().map(|p| Slot::reserved(p.item, q)));
        self.crafter_refresh(i);
    }

    fn ends_early(&mut self, speed: f64, energy: f64) -> bool {
        *self.early.entry((speed.to_bits(), energy.to_bits())).or_insert_with(|| ends_early(speed, energy))
    }

    /// The speed of a machine under these effects. None takes it, or what it draws, below a fifth.
    fn speed_with(&self, i: usize, e: &Effects) -> f64 {
        let (c, quality) = self.crafter_proto(i);
        let power = self.protos.qualities[quality.idx()].power as f64 / BP as f64;
        c.speed * power * ((BP + e.speed).max(BP / 5) as f64 / BP as f64)
    }
    /// How fast a machine is as it stands, with its modules and what beacons give it.
    pub(crate) fn crafter_speed(&self, i: usize) -> f64 {
        let cold = self.crafters.cold[i];
        let (c, _) = self.crafter_proto(i);
        let mut e = self.module_effects(cold.modules);
        e.add(&cold.beacon);
        let mut e = e.masked(c.allowed & self.protos.recipes.get(self.crafters.hot[i].recipe.idx()).map_or(allow::ALL, |r| r.allowed));
        e.add(&c.base);
        self.speed_with(i, &e)
    }

    /// Fold modules, beacons, quality and recipe into the cached numbers, and
    /// rescale the craft in progress if the speed changed.
    pub(crate) fn crafter_refresh(&mut self, i: usize) {
        let h = self.crafters.hot[i];
        let cold = self.crafters.cold[i];
        let (c, _) = self.crafter_proto(i);
        let recipe = h.recipe.is_some().then(|| &self.protos.recipes[h.recipe.idx()]);
        let mut outside = self.module_effects(cold.modules);
        outside.add(&cold.beacon);
        let mut e = outside.masked(c.allowed & recipe.map_or(allow::ALL, |r| r.allowed));
        e.add(&c.base);
        if h.recipe.is_some() {
            let force = self.ents.info(h.id).expect("row without entity").force;
            e.productivity += self.bonuses(force).recipe(h.recipe);
        }

        let speed = self.speed_with(i, &e);
        let mult = |v: i32| (BP + v).max(BP / 5);
        let usage = (c.usage as u128 * mult(e.consumption) as u128 / BP as u128) as u64;
        let ticks = recipe.map_or(0.0, |r| r.energy * TICKS_PER_SECOND as f64 / speed);
        // Rounded so that many crafts in a row stay on the right side.
        let (down, up) = (job_len_up(ticks - 1.0 / CLOCK_ONE as f64), job_len_up(ticks));
        let known = h.job.length() == if h.flags & EARLY != 0 { down } else { up };
        let (energy, limit, source) = (recipe.map_or(0.0, |r| r.energy), recipe.map_or(0, |r| r.max_productivity), c.source);
        let early = if known { h.flags & EARLY != 0 } else { h.recipe.is_some() && self.ends_early(speed, energy) };
        let whole = f2i(ticks + 0.5) as u64 * CLOCK_ONE;
        let len = match early {
            // Whole ticks are whole, whatever the division says.
            _ if whole > 0 && whole.abs_diff(up) <= 1 => whole,
            true => down,
            false => up,
        };
        let electric = source.kind == source::ELECTRIC;
        let (idle, working) = if electric { (source.drain, source.drain + usage) } else { (0, 0) };
        let heat = usage as u128 * len as u128 / CLOCK_ONE as u128 * BP as u128 / source.effectivity.max(1) as u128;

        let t = &self.protos.tuning;
        let per_second = TICKS_PER_SECOND as f64 * CLOCK_ONE as f64 / len as f64;
        let ahead = t.overload_factor * per_second;
        let whole = f2i(ahead);
        let ahead = (whole + (ahead > whole as f64) as i64 + 1).min(255) as u32;
        let overload = ahead.min(t.overload_max).max(t.overload_min).min(255) as u8;
        let bonus = e.productivity.clamp(0, limit.clamp(0, 60_000)) as u16;
        let chance = e.quality.clamp(0, BP) as u16;

        let k = &mut self.crafters.cold[i];
        k.draw_idle = idle;
        k.draw_working = working;
        k.craft_energy = heat.min(u64::MAX as u128) as u64;
        let hot = &mut self.crafters.hot[i];
        hot.overload = overload;
        hot.bonus = bonus;
        hot.quality_chance = chance;
        hot.flags = if early { hot.flags | EARLY } else { hot.flags & !EARLY };
        let draw = self.crafter_draw(i);
        self.grid.set_draw(h.id, draw);
        self.emission_full(h.id, e.consumption, e.pollution); // combat

        if bonus != h.bonus {
            self.crafter_stocks(i);
        }
        if len != h.job.length() || bonus != h.bonus {
            let clock = self.crafter_clock(&h);
            let underway = h.state == Crafting as u8 || h.state == OutputFull as u8;
            let hot = &mut self.crafters.hot[i];
            if underway {
                // The bar goes on from where it stands.
                hot.bar = h.job.bar(clock, h.bar, h.bonus as u32) - h.job.bar(clock, 0, bonus as u32);
            }
            hot.job.rescale(clock, len);
            self.crafter_restart_timer(i);
        }
    }

    /// The deadline of a running craft moved: replace its timer.
    pub(crate) fn crafter_restart_timer(&mut self, i: usize) {
        let h = self.crafters.hot[i];
        if h.state == Crafting as u8 {
            self.ents.bump_token(h.id);
            self.wait_for(h.id, &self.crafter_due(&h));
        }
    }
    pub(crate) fn crafter_shift(&mut self, i: usize, clock: ClockId, delta: i64) {
        let h = &mut self.crafters.hot[i];
        h.job.rehome(clock, if h.flags & PAUSED != 0 { 0 } else { delta });
        self.crafter_restart_timer(i);
    }
    /// What its clock reads, for the job it has.
    fn crafter_clock(&self, h: &Hot) -> u64 {
        if h.flags & PAUSED != 0 { 0 } else { self.clocks.value(h.job.clock) }
    }

    pub(crate) fn crafter_draw(&self, i: usize) -> u64 {
        let c = &self.crafters.cold[i];
        if self.crafters.hot[i].flags & WORKING != 0 {
            c.draw_working
        } else {
            c.draw_idle
        }
    }

    pub(crate) fn crafter_set_beacon(&mut self, i: usize, e: Effects) {
        self.crafters.cold[i].beacon = e;
        self.crafter_refresh(i);
    }

    /// Woken: by its timer, or because it may start or hand over now.
    pub(crate) fn crafter_wake(&mut self, i: usize) {
        self.crafter_pour(i);
        // --- space ---
        if self.crafters.hot[i].flags & silo::SILO != 0 {
            self.silo_wake(self.crafters.hot[i].id);
        }
        let h = self.crafters.hot[i];
        if h.outlet != NO_OUTLET {
            self.crafter_put_out(i);
        }
        if h.flags & circuit::STOPPED != 0 {
            return;
        }
        let clock = self.clocks.value(h.job.clock);
        // The tick it starts in counts already, and a craft is over once more
        // than its time has passed.
        let from = (clock + (h.flags & EARLY == 0) as u64).saturating_sub(self.clocks.step(h.job.clock));
        if h.state == Crafting as u8 {
            if !self.crafter_due(&h).done(clock) {
                return;
            }
        } else if h.state == OutputFull as u8 {
            if !self.crafter_fits(i) {
                return self.crafter_wait_room(i);
            }
            let h = &mut self.crafters.hot[i];
            if h.flags & PAUSED != 0 {
                h.flags &= !PAUSED;
                h.job.rehome(h.job.clock, from as i64);
            } else {
                h.job.begin(from.wrapping_sub(h.job.length()));
            }
            h.state = Crafting as u8;
            self.crafter_working(i, true);
        } else if !self.crafter_start(i, from) {
            return;
        }
        self.crafter_run(i, clock);
    }

    /// The job up to whatever comes next: the end of the craft or a bonus cycle.
    /// Bonus cycles come a tick after their bar is full.
    #[inline]
    fn crafter_due(&self, h: &Hot) -> Job {
        let bonus = h.job.crossing(h.bar, h.bonus as u32, BP as u32).map_or(u64::MAX, |v| v + CLOCK_ONE);
        Job { end: h.job.end.min(bonus), ..h.job }
    }

    /// Hand over what is finished by `clock`, starting craft after craft. A
    /// machine faster than one per tick goes round several times.
    fn crafter_run(&mut self, i: usize, clock: u64) {
        loop {
            let h = self.crafters.hot[i];
            let due = self.crafter_due(&h);
            if !due.done(clock) {
                return self.wait_for(h.id, &due);
            }
            let ends = due.end == h.job.end;
            if !self.crafter_fits(i) {
                let h = &mut self.crafters.hot[i];
                h.state = OutputFull as u8;
                if !ends {
                    h.flags |= PAUSED;
                    h.job.rehome(h.job.clock, (clock as i64).wrapping_neg());
                }
                self.crafter_working(i, false);
                return self.crafter_wait_room(i);
            }
            let had = (h.outlet != NO_OUTLET).then(|| self.crafter_holding(i));
            self.crafter_deliver(i, !ends);
            if let Some(had) = had {
                self.crafter_give(i, had);
            }
            if h.flags & silo::SILO != 0 {
                self.silo_gather(i); // --- space ---
            }
            let h = &mut self.crafters.hot[i];
            if !ends {
                h.bar -= BP;
                continue;
            }
            h.bar += h.bonus as i32;
            let end = h.job.end;
            if !self.crafter_start(i, end) {
                return;
            }
        }
    }

    /// Whether the products of one craft fit, fluids included.
    fn crafter_fits(&self, i: usize) -> bool {
        let h = &self.crafters.hot[i];
        let r = &self.protos.recipes[h.recipe.idx()];
        let out = h.fluids as usize + r.fluids_in.len();
        output_ready(r, self.inv.slots(h.output), h.recipe_quality, h.flags & AUTO != 0, |it| self.inv.stack_size(it))
            && r.fluids_out.iter().enumerate().all(|(k, f)| {
                let tap = TapId(self.fluids.data[out + k + r.fluids_in.len() + r.fluids_out.len()] as u32);
                if self.pipes.net.is_pipe(tap) {
                    return self.pipes.net.room(tap, f.fluid) >= f.amount;
                }
                self.fluids.data[out + k] + f.amount <= self.crafter_holds(i, k)
            })
    }
    /// How much of its `k`-th fluid product a machine can hold: some crafts of
    /// it, bonus included, or what its boxes do if that is more.
    fn crafter_holds(&self, i: usize, k: usize) -> u64 {
        let h = &self.crafters.hot[i];
        let p = &self.protos.recipes[h.recipe.idx()].fluids_out[k];
        let bonus = p.amount.saturating_sub(p.no_bonus) as u128 * h.bonus as u128 / BP as u128;
        ((p.amount + bonus as u64) * tune::FLUID_OUTPUT_CRAFTS).max(self.crafter_output_volume(i, k))
    }
    /// Fluids that found no room are waiting for it in their pipe already, but
    /// for those whose box is a piece of it: they are still in the craft.
    fn crafter_wait_room(&mut self, i: usize) {
        let h = &self.crafters.hot[i];
        let (id, output) = (h.id, h.output);
        let World { protos, pipes, fluids, .. } = self;
        let r = &protos.recipes[h.recipe.idx()];
        for (k, f) in r.fluids_out.iter().enumerate() {
            let tap = TapId(fluids.data[h.fluids as usize + 2 * r.fluids_in.len() + r.fluids_out.len() + k] as u32);
            if pipes.net.is_pipe(tap) {
                pipes.net.wait_put(tap, f.fluid, f.amount);
            }
        }
        self.sleep_link(id, 0, output, WaitKind::InvRemove);
    }
    #[inline]
    fn crafter_working(&mut self, i: usize, on: bool) {
        let h = &mut self.crafters.hot[i];
        if on != (h.flags & WORKING != 0) {
            let id = h.id;
            if !on {
                return self.spent.push(id);
            }
            h.flags |= WORKING;
            let draw = self.crafter_draw(i);
            self.grid.set_draw(id, draw);
            self.combat.emit(&self.ents, id, crate::combat::FULL); // combat
        }
    }
    /// Machines that ended their last craft in the tick before this one, and have not
    /// begun another, go down to their idle draw.
    pub(crate) fn crafters_rest(&mut self) {
        let mut spent = std::mem::take(&mut self.spent);
        // Loaded in the middle of it, they stand in another order.
        spent.sort_unstable();
        for id in spent.drain(..) {
            let Some(i) = self.crafter_row(id).filter(|&i| self.crafters.is_spent(i)) else { continue };
            self.crafters.hot[i].flags &= !WORKING;
            let draw = self.crafter_draw(i);
            self.grid.set_draw(id, draw);
            self.combat.emit(&self.ents, id, 0); // combat
        }
        self.spent = spent;
    }
    pub(crate) fn crafters_loaded(&mut self) {
        self.spent = (0..self.crafters.hot.len()).filter(|&i| self.crafters.is_spent(i)).map(|i| self.crafters.hot[i].id).collect();
    }

    pub(crate) fn crafter_timer(&mut self, i: usize) {
        if self.crafter_outlet_timer(i) {
            return;
        }
        let h = &self.crafters.hot[i];
        let (id, due) = (h.id, self.crafter_due(h));
        if self.job_ready(id, &due) {
            self.ents.enqueue(id);
        }
    }

    /// Deliver one finished craft, or a bonus cycle.
    #[inline]
    fn crafter_deliver(&mut self, i: usize, bonus: bool) {
        let World { protos, crafters, inv, ents, stats, fluids, seed, draws, pipes, .. } = self;
        let h = &mut crafters.hot[i];
        let r = &protos.recipes[h.recipe.idx()];
        h.cycles = h.cycles.wrapping_add(1);
        let (row, output) = (h.stat_row, h.output);
        let mut put = |slot: usize, p: &Product, q: QualityId, n: u32| {
            let quiet = p.no_stats.saturating_sub(if bonus { p.no_bonus } else { 0 });
            stats.add_item(row, Count::Made, p.item, q, n.saturating_sub(quiet) as u64);
            // An ingredient that was to come back and did not is used up after all.
            stats.add_item(row, Count::Used, p.item, q, quiet.saturating_sub(n) as u64);
            if n > 0 && !deposit(inv.slots_mut(output), slot, p.item, q, n) {
                // A quality this machine has not made before: add a slot.
                let new = Slot { count: n, item: p.item, quality: q };
                let grown: Vec<Slot> = inv.slots(output).iter().copied().chain([new]).collect();
                inv.reshape(output, grown.into_iter());
            }
        };
        if h.quality_chance == 0 && r.products.iter().all(Product::is_fixed) {
            for (k, p) in r.products.iter().enumerate() {
                put(k, p, h.recipe_quality, if bonus { p.min.saturating_sub(p.no_bonus) } else { p.min });
            }
        } else {
            let mut rng = next_rng(*seed, draws);
            let shared = rng.next_u32() as u64;
            for (k, p) in r.products.iter().enumerate() {
                let Some(mut n) = p.draw(shared, &mut rng) else {
                    put(k, p, h.recipe_quality, 0);
                    continue;
                };
                if bonus {
                    n = n.saturating_sub(p.no_bonus);
                }
                let mut q = h.recipe_quality;
                if h.quality_chance > 0 {
                    q = roll_quality(&protos.qualities, &mut rng, q, h.quality_chance);
                }
                put(k, p, q, n);
            }
        }
        for (k, p) in r.fluids_out.iter().enumerate() {
            let n = if bonus { p.amount.saturating_sub(p.no_bonus) } else { p.amount };
            let at = h.fluids as usize + r.fluids_in.len() + k;
            let tap = TapId(fluids.data[at + r.fluids_in.len() + r.fluids_out.len()] as u32);
            fluids.data[at] += n;
            let quiet = p.no_stats.saturating_sub(if bonus { p.no_bonus } else { 0 });
            stats.add(row, Count::FluidMade, p.fluid.idx(), n.saturating_sub(quiet));
            stats.add(row, Count::FluidUsed, p.fluid.idx(), quiet.saturating_sub(n));
            stats.aside[p.fluid.idx()] += quiet as i64;
            pipes.pour_out(tap, p.fluid, protos.product_temp(p), &mut fluids.data[at], World::passage_time(h.job.length()));
        }
        inv.wake_add(ents, output);
    }

    /// Begin a craft at clock value `at`, or record why not and go to sleep. The
    /// caller goes on with `crafter_run`.
    #[inline]
    fn crafter_start(&mut self, i: usize, at: u64) -> bool {
        if self.crafters.hot[i].flags & AUTO != 0 {
            self.crafter_pick_recipe(i);
        }
        let World { protos, crafters, inv, ents, stats, fluids, grid, pipes, combat, spent, .. } = self;
        let h = &mut crafters.hot[i];
        let auto = h.flags & AUTO != 0;
        let block = 'check: {
            // --- space ---
            if h.flags & silo::HELD != 0 {
                // `OutputFull` is for a machine with a finished craft inside.
                break 'check Some((WaitIngredients, None));
            }
            if h.recipe.is_none() {
                let key = auto.then(|| WaitKey::new(WaitKind::InvAdd, h.input.0));
                break 'check Some((NoRecipe, key));
            }
            let r = &protos.recipes[h.recipe.idx()];
            let q = h.recipe_quality;
            let slots = inv.slots(h.input);
            let has = |(k, g): (usize, &Ingredient)| find(slots, k, g.item, q).is_some_and(|s| slots[s].count >= g.count);
            if !r.ingredients.iter().enumerate().all(has) {
                break 'check Some((WaitIngredients, Some(WaitKey::new(WaitKind::InvAdd, h.input.0))));
            }
            // The stock of fluids is the machine's own. Below one craft's worth
            // it is filled from the tap, which waits if it cannot be.
            let (fin, fout) = (h.fluids as usize, h.fluids as usize + r.fluids_in.len());
            let taps = fout + r.fluids_out.len();
            let mut short = |(k, f): (usize, &FluidIn)| {
                let tap = TapId(fluids.data[taps + k] as u32);
                if pipes.net.is_pipe(tap) {
                    return !pipes.draw_whole(tap, f, &mut fluids.data[fin + k]);
                }
                let want = f.amount * tune::FLUID_INPUT_CRAFTS.max(h.overload as u64);
                !pipes.draw_in(tap, f, &mut fluids.data[fin + k], f.amount, want, World::passage_time(h.job.length()))
            };
            // All of them, for each of its boxes fills by itself: a machine that
            // is short of two fluids would else stand in line for one of them only.
            if r.fluids_in.iter().enumerate().filter(|&f| short(f)).count() > 0 {
                break 'check Some((WaitIngredients, None));
            }
            if h.flags & BURNER != 0 {
                let c = &mut crafters.cold[i];
                if !inv.burn(ents, protos, (c.fuel, c.burnt), &mut c.fuel_energy, c.craft_energy, (&mut *stats, h.stat_row)) {
                    break 'check Some((NoPower, Some(WaitKey::new(WaitKind::InvAdd, c.fuel.0))));
                }
            }

            let slots = inv.slots_mut(h.input);
            for (k, g) in r.ingredients.iter().enumerate() {
                let at = find(slots, k, g.item, q).expect("checked above");
                slots[at].count -= g.count;
                if auto && slots[at].count == 0 {
                    slots[at] = Slot::EMPTY;
                }
                stats.add_item(h.stat_row, Count::Used, g.item, q, g.count.saturating_sub(g.no_stats) as u64);
            }
            for (k, f) in r.fluids_in.iter().enumerate() {
                fluids.data[fin + k] -= f.amount;
                pipes.net.need_more(TapId(fluids.data[taps + k] as u32), f.amount);
                stats.add(h.stat_row, Count::FluidUsed, f.fluid.idx(), f.amount.saturating_sub(f.no_stats));
                stats.aside[f.fluid.idx()] -= f.no_stats.min(f.amount) as i64;
            }
            inv.wake_remove(ents, h.input);
            None
        };

        let working = block.is_none();
        if working && h.flags & WORKING == 0 {
            h.flags |= WORKING;
            grid.set_draw(h.id, crafters.cold[i].draw_working);
            combat.emit(ents, h.id, crate::combat::FULL); // combat
        } else if !working && h.flags & WORKING != 0 {
            spent.push(h.id);
        }
        match block {
            None => {
                h.state = Crafting as u8;
                h.job.begin(at);
            }
            Some((state, key)) => {
                h.state = state as u8;
                if let Some(key) = key {
                    sleep_on(ents, inv, h.id, 0, key);
                }
            }
        }
        working
    }

    /// Match the recipe of an automatic machine to what is in its input. With an
    /// empty input the last recipe stays selected.
    #[inline]
    fn crafter_pick_recipe(&mut self, i: usize) {
        let h = &self.crafters.hot[i];
        let Some(s) = self.inv.slots(h.input).iter().find(|s| s.count > 0).copied() else { return };
        if h.recipe.is_some()
            && h.recipe_quality == s.quality
            && self.protos.recipes[h.recipe.idx()].ingredients[0].item == s.item
        {
            return;
        }
        let (c, _) = self.crafter_proto(i);
        let r = self.protos.recipe_for_input(c.categories, s.item).unwrap_or(RecipeId::NONE);
        // Not running at this point, so there is no job to rescale.
        let h = &mut self.crafters.hot[i];
        h.state = NoRecipe as u8;
        h.recipe = r;
        h.recipe_quality = s.quality;
        self.crafter_refresh(i);
    }

    // --- fluids ---

    pub(crate) fn crafter_quality(&self, i: usize) -> QualityId {
        self.crafters.hot[i].recipe_quality
    }
    pub(crate) fn crafter_recipe(&self, i: usize) -> RecipeId {
        self.crafters.hot[i].recipe
    }
    /// The taps of a machine's fluids, in the order of their amounts.
    pub(crate) fn crafter_set_taps(&mut self, i: usize, taps: &[TapId]) {
        let (from, n) = self.crafter_tanks(i);
        debug_assert_eq!(taps.len(), n);
        let row = &mut self.fluids.data[from + n..from + 2 * n];
        row.iter_mut().zip(taps).for_each(|(d, t)| *d = t.0 as u64);
        self.crafter_stocks(i);
    }
    /// Tell the pipes what boxes are behind a machine's taps.
    pub(crate) fn crafter_stocks(&mut self, i: usize) {
        let h = &self.crafters.hot[i];
        let Some(r) = self.protos.recipes.get(h.recipe.idx()) else { return };
        let (from, n) = self.crafter_tanks(i);
        for k in 0..n {
            let tap = TapId(self.fluids.data[from + n + k] as u32);
            if tap.is_none() {
                continue;
            }
            let (output, port) = k.checked_sub(r.fluids_in.len()).map_or((false, k), |k| (true, k));
            if self.box_is_pipe(h.id, h.recipe, output, port) {
                self.pipes.net.set_stock(tap, Stock { pipe: true, ..Stock::default() });
                continue;
            }
            let stock = match k.checked_sub(r.fluids_in.len()) {
                // One that insists on a temperature waits for that.
                None if !r.fluids_in[k].any_temp() => Stock::default(),
                None => {
                    let f = &r.fluids_in[k];
                    Stock { size: f.amount * tune::FLUID_INPUT_CRAFTS, fluid: f.fluid, gives: false, ..Stock::default() }
                }
                Some(k) => {
                    let p = &r.fluids_out[k];
                    Stock { size: self.crafter_holds(i, k), fluid: p.fluid, gives: true, temp: self.protos.product_temp(p), ..Stock::default() }
                }
            };
            // Its other openings, where they lead to pipes of their own.
            let more = self.box_twins(h.id, h.recipe, k);
            let ring: Vec<TapId> = std::iter::once(tap).chain(more).collect();
            for (j, &t) in ring.iter().enumerate() {
                let twin = if ring.len() > 1 { ring[(j + 1) % ring.len()] } else { TapId::NONE };
                self.pipes.net.set_stock(t, Stock { twin, ..stock });
            }
        }
    }
    /// Its part in a round of one of its pipes.
    pub(crate) fn crafter_given(&mut self, i: usize, g: Given) {
        let (from, n) = self.crafter_tanks(i);
        let taps = &self.fluids.data[from + n..from + 2 * n];
        let mine = |tap: TapId| taps.iter().position(|&t| t as u32 == tap.0);
        let Some(k) = mine(g.tap).or_else(|| self.pipes.net.others(g.tap).find_map(mine)) else { return };
        if g.gives {
            self.fluids.data[from + k] -= g.amount;
            // It may stand full itself, and arms wait for that as well.
            let output = self.crafters.hot[i].output;
            self.inv.wake_remove(&mut self.ents, output);
        } else {
            let h = &self.crafters.hot[i];
            let one = self.protos.recipes[h.recipe.idx()].fluids_in[k].amount;
            let have = &mut self.fluids.data[from + k];
            // It stays in the rounds for more, but this may be what it waits for.
            let enough = (*have < one) && *have + g.amount >= one;
            *have += g.amount;
            if enough && h.state != Crafting as u8 {
                self.ents.enqueue(h.id);
            }
        }
    }
    /// Move products left in the machine on into the pipes.
    fn crafter_pour(&mut self, i: usize) {
        let h = &self.crafters.hot[i];
        let Some(r) = self.protos.recipes.get(h.recipe.idx()).filter(|r| !r.fluids_out.is_empty()) else { return };
        let n = r.fluids_in.len() + r.fluids_out.len();
        let (output, mut left) = (h.output, false);
        for (k, p) in r.fluids_out.iter().enumerate() {
            let at = h.fluids as usize + r.fluids_in.len() + k;
            let tap = TapId(self.fluids.data[at + n] as u32);
            let had = self.fluids.data[at];
            let ticks = World::passage_time(self.crafters.hot[i].job.length());
            self.pipes.pour_out(tap, p.fluid, self.protos.product_temp(p), &mut self.fluids.data[at], ticks);
            left |= self.fluids.data[at] < had;
        }
        if left {
            // Arms may be waiting for that as they do for solid products.
            self.inv.wake_remove(&mut self.ents, output);
        }
    }

    /// Add to input `port` (recipe order) by hand. Returns how much fitted below
    /// the stock automation keeps.
    pub(crate) fn fluid_put(&mut self, id: EntityId, port: usize, amount: u64) -> u64 {
        let Some(i) = self.crafter_row(id) else { return 0 };
        let h = &self.crafters.hot[i];
        let Some(f) = self.protos.recipes.get(h.recipe.idx()).and_then(|r| r.fluids_in.get(port)) else { return 0 };
        let have = &mut self.fluids.data[h.fluids as usize + port];
        let n = amount.min((f.amount * h.overload.max(2) as u64).saturating_sub(*have));
        *have += n;
        if n > 0 && h.state == WaitIngredients as u8 && *have >= f.amount {
            self.ents.enqueue(id);
        }
        n
    }

    /// Take from output `port` (recipe order) by hand.
    pub(crate) fn fluid_take(&mut self, id: EntityId, port: usize, amount: u64) -> u64 {
        let Some(i) = self.crafter_row(id) else { return 0 };
        let h = &self.crafters.hot[i];
        let Some(r) = self.protos.recipes.get(h.recipe.idx()) else { return 0 };
        if port >= r.fluids_out.len() {
            return 0;
        }
        let have = &mut self.fluids.data[h.fluids as usize + r.fluids_in.len() + port];
        let n = amount.min(*have);
        *have -= n;
        if n > 0 && h.state == OutputFull as u8 {
            self.ents.enqueue(id);
        }
        n
    }

    /// Most of `item` automation should bring, and the hard limit for a slot.
    pub(crate) fn crafter_input_caps(&self, i: usize, item: ItemId, q: QualityId) -> Option<(u32, u32)> {
        let h = &self.crafters.hot[i];
        let stack = self.protos.items.get(item.idx())?.stack_size;
        let need = if h.flags & AUTO != 0 {
            let r = self.protos.recipe_for_input(self.crafter_proto(i).0.categories, item)?;
            self.protos.recipes[r.idx()].ingredients[0].count
        } else {
            let r = self.protos.recipes.get(h.recipe.idx())?;
            if q != h.recipe_quality {
                return None;
            }
            r.ingredients.iter().find(|g| g.item == item)?.count
        };
        let want = need * h.overload as u32;
        Some((want, want.max(stack)))
    }

    /// Whether so much of a product has piled up that automation brings no more
    /// ingredients: as many crafts' worth as it keeps in stock of those. The
    /// machine itself goes on up to a full stack. One that takes whatever comes
    /// is fed until the next craft would not fit. Measured: at a belt too slow for
    /// it a recycler is full at every look, and is brought nothing until it is empty.
    pub(crate) fn crafter_backed_up(&self, i: usize) -> bool {
        let h = &self.crafters.hot[i];
        if h.flags & AUTO != 0 {
            return h.recipe.is_some() && !self.crafter_fits(i);
        }
        let slots = self.inv.slots(h.output);
        self.protos.recipes.get(h.recipe.idx()).is_some_and(|r| {
            let made = h.fluids as usize + r.fluids_in.len();
            let full = |(k, f): (usize, &FluidOut)| self.fluids.data[made + k] >= f.amount.max(1) * h.overload as u64;
            if r.fluids_out.iter().enumerate().any(full) {
                return true;
            }
            let mut of = r.products.iter().map(|p| (p, slots.iter().filter(|s| s.item == p.item).map(|s| s.count).sum::<u32>()));
            of.any(|(p, n)| n >= p.most().max(1) * h.overload as u32)
        })
    }

    /// Whether any solid ingredient is below the stock automation keeps.
    pub(crate) fn crafter_wants_any(&self, i: usize) -> bool {
        if self.crafter_backed_up(i) {
            return false;
        }
        let h = &self.crafters.hot[i];
        let slots = self.inv.slots(h.input);
        if h.flags & AUTO != 0 {
            let low = |s: &Slot| self.crafter_input_caps(i, s.item, s.quality).is_some_and(|c| s.count < c.0);
            return slots.iter().any(|s| s.count == 0 || low(s));
        }
        self.protos.recipes.get(h.recipe.idx()).is_some_and(|r| {
            let mut need = r.ingredients.iter().zip(slots);
            need.any(|(g, s)| s.count < g.count * h.overload as u32)
        })
    }

    /// Resume part way through a craft, before the first tick. Its ingredients
    /// are gone already.
    pub(crate) fn crafter_restore(&mut self, i: usize, done: Option<f64>, bonus: u32, cycles: u32) {
        let h = &mut self.crafters.hot[i];
        h.bar = bonus.min(BP as u32) as i32;
        h.cycles = cycles;
        let (Some(done), true) = (done, h.recipe.is_some()) else { return };
        let len = h.job.length();
        let late = (h.flags & EARLY == 0) as u64;
        // To the unit that keeps a craft in whole ticks on the right side.
        let gone = (f2i(len as f64 * done + 1.0 - late as f64).max(0) as u64).min(len);
        h.bar -= f2i(h.bonus as f64 * done) as i32;
        h.job.begin(self.clocks.value(h.job.clock) + late);
        h.job.start = h.job.start.wrapping_sub(gone);
        h.job.end = h.job.end.wrapping_sub(gone);
        h.state = Crafting as u8;
        h.flags |= WORKING;
        let id = h.id;
        let draw = self.crafter_draw(i);
        self.grid.set_draw(id, draw);
        self.combat.emit(&self.ents, id, crate::combat::FULL); // combat
        self.crafter_restart_timer(i);
    }
    pub(crate) fn crafter_set_fuel(&mut self, i: usize, uj: u64) {
        self.crafters.cold[i].fuel_energy = uj;
    }

    /// Whether `item` burns in this machine.
    pub(crate) fn crafter_burns(&self, i: usize, item: ItemId) -> bool {
        let mask = self.crafter_proto(i).0.source.fuel_mask;
        self.crafters.cold[i].fuel.is_some()
            && self.protos.items.get(item.idx()).is_some_and(|p| p.fuel_mask & mask != 0 && p.fuel_value > 0)
    }

    pub(crate) fn crafter_takes_module(&self, i: usize, item: ItemId) -> bool {
        let allowed = self.crafter_proto(i).0.allowed;
        self.protos.items.get(item.idx()).is_some_and(|p| p.is_module && p.module.benefits() & !allowed == 0)
    }

    /// Start and length of a machine's run of fluid amounts.
    pub(crate) fn crafter_tanks(&self, i: usize) -> (usize, usize) {
        let h = &self.crafters.hot[i];
        let n = self.protos.recipes.get(h.recipe.idx()).map_or(0, |r| r.fluids_in.len() + r.fluids_out.len());
        (h.fluids as usize, n)
    }

    /// Whether so much of its product lies in it that arms bring it nothing.
    pub fn crafter_is_backed_up(&self, id: EntityId) -> bool {
        self.crafter_row(id).is_some_and(|i| self.crafter_backed_up(i))
    }
    pub fn crafter_view(&self, id: EntityId) -> Option<CrafterView> {
        let i = self.crafter_row(id)?;
        let h = &self.crafters.hot[i];
        let state = [NoRecipe, WaitIngredients, Crafting, OutputFull, NoPower][h.state as usize];
        let clock = self.crafter_clock(h);
        let under_way = matches!(state, Crafting | OutputFull);
        // A silo with parts enough shows as full, with nothing in it.
        let state = if !under_way && h.flags & silo::HELD != 0 { OutputFull } else { state };
        Some(CrafterView {
            state,
            recipe: h.recipe,
            quality: h.recipe_quality,
            progress: if under_way { h.job.progress(clock) } else { 0 },
            bonus_progress: if under_way { h.job.bar(clock, h.bar, h.bonus as u32) } else { h.bar }.clamp(0, BP) as u32,
            bonus: h.bonus as u32,
            cycles: h.cycles,
            craft_len: h.job.length(),
            clock: h.job.clock,
            draw: self.crafter_draw(i),
            fuel_energy: self.crafters.cold[i].fuel_energy,
            craft_energy: self.crafters.cold[i].craft_energy,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// They are defined in three files, and a merge does not see two that meet.
    #[test]
    fn no_two_flags_share_a_bit() {
        let all = [AUTO, BURNER, WORKING, PAUSED, EARLY, circuit::STOPPED, silo::SILO, silo::HELD];
        assert!(all.iter().all(|f| f.count_ones() == 1));
        assert_eq!(all.iter().fold(0, |sum: u8, f| sum | f).count_ones() as usize, all.len(), "{all:?}");
    }
}
