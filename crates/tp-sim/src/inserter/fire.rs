//! Arms that burn fuel.
//!
//! Measured on 13 small scenes and tick by tick: only movement costs anything,
//! by the same law as for electric arms, so waiting is free. An arm whose fuel
//! slot is empty (what still burns does not count) brings itself the first fuel
//! it comes by, before anything else from a chest: the hand goes in to its own
//! base and out again. It takes a hand full and goes for more only when all of
//! it is lit. With nothing left to burn it stops where it is, in mid-swing, and
//! goes on from there when somebody gives it fuel.
//!
//! A swing is paid for when it starts, so the last piece may be lit a few ticks
//! early.

use super::*;
use crate::inventory::InvId;

/// Kept in the upper bits of `Hot::lanes`: it has a row in `Inserters::fires`.
pub(super) const BURNS: u8 = 1 << 6;
pub(super) const NO_FIRE: u32 = u32::MAX;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct Fire {
        pub(super) fuel: InvId,
        burnt: InvId,
        /// Kinds of fuel it burns.
        mask: u64,
        /// Whose statistics the fuel counts in.
        row: u16,
        /// Heat left of what is lit, in microjoules.
        heat: u64,
        /// What the present swing takes per tick, and how many ticks of it are
        /// not paid for: it stops before those.
        rate: u64,
        short: u32,
        /// The timer on the wheel is for that stop.
        stops: bool,
        /// It stands still for want of fuel, on the frozen clock.
        dry: bool,
        /// The hand is on its way to its own base or back from there.
        pub(super) own: bool,
        /// Where such a trip turns round.
        pub(super) centre: (u32, i32),
    }
}

impl Inserters {
    #[inline]
    pub(super) fn fire(&self, i: usize) -> Option<&Fire> {
        if self.hot[i].lanes & BURNS == 0 { None } else { self.fires.get(self.cold[i].fire as usize) }
    }
    fn fire_mut(&mut self, i: usize) -> &mut Fire {
        &mut self.fires[self.cold[i].fire as usize]
    }
    pub(crate) fn fuel_of(&self, i: usize) -> InvId {
        self.fire(i).map_or(InvId::NONE, |f| f.fuel)
    }
    pub(super) fn is_own(&self, i: usize) -> bool {
        self.fire(i).is_some_and(|f| f.own)
    }
}

impl World {
    pub(super) fn fire_new(&mut self, s: &EnergySource, info: &crate::entity::EntityInfo) -> u32 {
        if s.kind != source::BURNER {
            return NO_FIRE;
        }
        let f = Fire {
            fuel: self.inv.alloc(s.fuel_slots.max(1), false),
            burnt: if s.burnt_slots > 0 { self.inv.alloc(s.burnt_slots, false) } else { InvId::NONE },
            mask: s.fuel_mask,
            row: self.stats.row(info.surface, info.force),
            heat: s.start,
            rate: 0,
            short: 0,
            stops: false,
            dry: false,
            own: false,
            centre: (0, 0),
        };
        let u = &mut self.inserters;
        match u.spare.pop() {
            Some(k) => {
                u.fires[k as usize] = f;
                k
            }
            None => {
                u.fires.push(f);
                u.fires.len() as u32 - 1
            }
        }
    }
    pub(super) fn fire_gone(&mut self, i: usize, player: PlayerId) {
        let Some(&f) = self.inserters.fire(i) else { return };
        for inv in [f.fuel, f.burnt].into_iter().filter(|i| i.is_some()) {
            self.give_all(inv, player);
            self.inv.release(&mut self.ents, inv);
        }
        self.inserters.spare.push(self.inserters.cold[i].fire);
    }
    /// Heat of what it has lit, for the importer and hosts.
    pub(crate) fn arm_heat_set(&mut self, i: usize, uj: u64) {
        if self.inserters.fire(i).is_some() {
            self.inserters.fire_mut(i).heat = uj;
        }
    }
    pub fn arm_heat(&self, id: EntityId) -> Option<u64> {
        self.inserters.fire(self.inserter_row(id)?).map(|f| f.heat)
    }
    /// The way out of a new one.
    pub(super) fn fire_paid(&mut self, i: usize, effort: u64) {
        if self.inserters.fire(i).is_some() {
            let f = self.inserters.fire_mut(i);
            f.heat = f.heat.saturating_sub(effort);
        }
    }
    /// Whether it has stopped for want of fuel.
    pub fn arm_is_dry(&self, id: EntityId) -> bool {
        self.inserter_row(id).and_then(|i| self.inserters.fire(i)).is_some_and(|f| f.dry)
    }

    pub(crate) fn arm_burns(&self, i: usize, item: ItemId) -> bool {
        self.inserters.fire(i).is_some_and(|f| self.protos.items.get(item.idx()).is_some_and(|p| p.fuel_mask & f.mask != 0 && p.fuel_value > 0))
    }
    /// Its fuel slot is empty.
    pub(super) fn arm_hungers(&self, i: usize) -> bool {
        self.inserters.fire(i).is_some_and(|f| self.inv.slots(f.fuel).iter().all(|s| s.count == 0))
    }
    /// It would bring this to itself now.
    #[inline]
    pub(super) fn arm_craves(&self, h: &Hot, item: ItemId) -> bool {
        h.lanes & BURNS != 0 && self.inserter_row(h.id).is_some_and(|i| self.arm_hungers(i) && self.arm_burns(i, item))
    }

    /// An arm that burns fuel sets off. Works out where to, pays, and returns the
    /// ticks of the swing.
    pub(super) fn fire_swing(&mut self, i: usize, to: ArmState, ticks: u32, draw: u64) -> u32 {
        let protos = self.protos.clone();
        let (mut ticks, mut draw) = (ticks, draw);
        if to == ToDrop {
            self.inserters.fire_mut(i).own = false;
        } else if self.inserters.is_own(i) {
            // Out again: as long a way as in.
            let (c, f) = (&self.inserters.cold[i], self.inserters.fire(i).expect("has one"));
            let out = hunt::aim(c.pickup);
            ticks = hunt::swing_ticks(f.centre, out, c);
            draw = hunt::effort(f.centre, out, ticks, c) / ticks as u64;
        }
        loop {
            let h = self.inserters.hot[i];
            if to == ToDrop && !self.inserters.is_own(i) && self.arm_craves(&h, h.item) {
                (ticks, draw) = self.fire_inwards(i);
            }
            let f = &mut self.inserters.fires[self.inserters.cold[i].fire as usize];
            let need = draw * ticks as u64;
            f.rate = draw;
            f.short = 0;
            // The next piece is lit as soon as the reserve is touched. Recorded: 2,560 J
            // for an arm that takes 2,400 a tick at the most.
            let c = &self.inserters.cold[i];
            let keep = ((c.turn_step as u64 * c.turn_cost as u64 >> 16) + c.reach_step as u64 * c.reach_cost as u64) * 16 / 15;
            if self.inv.burn(&mut self.ents, &protos, (f.fuel, f.burnt), &mut f.heat, need + keep, (&mut self.stats, f.row)) {
                f.heat += keep;
            } else if f.heat >= need {
                f.heat -= need;
            } else {
                let go = if draw == 0 { ticks } else { (f.heat / draw).min(ticks as u64) as u32 };
                f.heat -= draw * go as u64;
                f.short = ticks - go;
                return ticks;
            }
            // Lighting the last piece may have left it wanting what it carries.
            let h = self.inserters.hot[i];
            if to != ToDrop || self.inserters.is_own(i) || !self.arm_craves(&h, h.item) {
                return ticks;
            }
            self.inserters.fire_mut(i).heat += need;
        }
    }
    /// The hand goes in to its own base: how long that takes and what per tick.
    /// Measured: 28 ticks for a tile, turning all the while.
    fn fire_inwards(&mut self, i: usize) -> (u32, u64) {
        let c = self.inserters.cold[i];
        let from = self.arm_start(i);
        let to = (hunt::aim(c.drop).0, 0);
        let ticks = hunt::swing_ticks((0, from.1), (0, 0), &c);
        let u = &mut self.inserters.hunts[i];
        let centre = hunt::moved(from, to, u.clockwise, (ticks as u64) << 16, &c);
        let f = self.inserters.fire_mut(i);
        (f.own, f.centre) = (true, (centre.0, 0));
        (ticks, hunt::effort(from, to, ticks, &c) / ticks as u64)
    }
    /// The swing is under way. If it is not paid for to its end, it stops before.
    pub(super) fn fire_lit(&mut self, i: usize) -> bool {
        let f = *self.inserters.fire(i).expect("has one");
        if f.short == 0 {
            return false;
        }
        let h = self.inserters.hot[i];
        let go = (h.job.length() / CLOCK_ONE) as u32 - f.short;
        self.inserters.fire_mut(i).stops = true;
        self.wheel.schedule(self.now + go.max(1) as u64, h.id, self.ents.token(h.id));
        true
    }
    /// A timer has come. True if it was for running dry.
    pub(super) fn fire_timer(&mut self, i: usize) -> bool {
        if self.inserters.fire(i).is_none_or(|f| !f.stops) {
            return false;
        }
        let f = self.inserters.fire_mut(i);
        (f.stops, f.dry) = (false, true);
        let id = self.inserters.hot[i].id;
        self.set_clock(id, ClockId::FROZEN);
        self.ents.enqueue(id);
        true
    }
    /// Woken while dry. True if there is nothing more to do for it now.
    pub(super) fn fire_wake(&mut self, i: usize) -> bool {
        let Some(&f) = self.inserters.fire(i).filter(|f| f.dry) else { return false };
        let id = self.inserters.hot[i].id;
        if self.arm_hungers(i) && f.heat < f.rate {
            self.inserter_working(i, false);
            self.sleep_link(id, 0, f.fuel, WaitKind::InvAdd);
            return true;
        }
        let protos = self.protos.clone();
        let g = &mut self.inserters.fires[self.inserters.cold[i].fire as usize];
        let need = f.rate * f.short as u64;
        g.dry = false;
        if self.inv.burn(&mut self.ents, &protos, (f.fuel, f.burnt), &mut g.heat, need, (&mut self.stats, f.row)) {
            g.short = 0;
        } else {
            let go = (g.heat / f.rate.max(1)).min(f.short as u64) as u32;
            g.heat -= f.rate * go as u64;
            g.short = f.short - go;
        }
        let short = g.short;
        self.inserter_working(i, true);
        self.set_clock(id, ClockId::WORLD);
        if short > 0 {
            self.ents.bump_token(id);
            self.inserters.fire_mut(i).stops = true;
            let left = ((self.inserters.hot[i].job.end - self.clocks.value(ClockId::WORLD)) / CLOCK_ONE) as u32;
            self.wheel.schedule(self.now + left.saturating_sub(short).max(1) as u64, id, self.ents.token(id));
        }
        true
    }

    /// Over its own base with fuel in the hand.
    pub(super) fn fire_feed(&mut self, i: usize, at: u64) {
        let h = self.inserters.hot[i];
        let fuel = self.inserters.fuel_of(i);
        let stack = self.inv.stack_size(h.item);
        let got = self.inv.insert(&mut self.ents, fuel, ItemStack { item: h.item, quality: h.quality, count: h.count as u32 }, stack, None);
        self.inserters.hot[i].count -= got as u8;
        if h.count as u32 == got {
            return self.inserter_swing(i, ToPickup, at);
        }
        self.inserter_working(i, false);
        self.sleep_link(h.id, 1, fuel, WaitKind::InvRemove);
    }

    /// Fuel for itself out of a chest, the last there is.
    pub(super) fn fire_fetch(&mut self, i: usize, inv: InvId) -> bool {
        if !self.arm_hungers(i) {
            return false;
        }
        let Some(s) = self.inv.slots(inv).iter().rev().find(|s| s.count > 0 && self.arm_burns(i, s.item)).copied() else { return false };
        let n = self.inserters.hot[i].size as u32;
        let got = self.inv.remove_last(&mut self.ents, inv, n, s.item, s.quality);
        let h = &mut self.inserters.hot[i];
        (h.item, h.quality, h.count) = (s.item, s.quality, got as u8);
        true
    }
}
