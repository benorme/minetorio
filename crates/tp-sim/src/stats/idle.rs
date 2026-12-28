//! Which machines stand still, and for want of what. Looked up when somebody asks; the
//! tick does nothing for it.

use super::*;
use crate::crafter::CrafterState;
use crate::drill::DrillState;
use crate::inserter::ArmState;
use crate::job::{ClockId, CLOCK_ONE};
use crate::lab::LabState;
use crate::steam::BoilerState;
use std::collections::BTreeMap;

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
#[repr(u8)]
pub enum Cause {
    /// No recipe chosen, or a furnace that has nothing to choose one by.
    NoRecipe,
    /// An ingredient, a fluid or a science pack is missing.
    Missing,
    OutputFull,
    NoFuel,
    /// On no network that gives it anything.
    NoElectricity,
    NoOre,
    NoResearch,
    /// An arm with nothing to take, or nowhere to put it.
    NothingToTake,
    NoRoom,
}
impl Cause {
    pub const NAMES: [&str; 9] = [
        "no-recipe", "missing", "output-full", "no-fuel", "no-electricity", "no-ore", "no-research", "nothing-to-take", "no-room",
    ];
    pub fn name(self) -> &'static str {
        Cause::NAMES[self as usize]
    }
}

/// What is missing.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub enum Want {
    Nothing,
    Item(ItemId),
    Fluid(FluidId),
}

/// All machines of a kind on a surface.
#[derive(Clone, Debug)]
pub struct Idle {
    pub surface: SurfaceId,
    pub proto: EntityProtoId,
    pub count: u32,
    pub working: u32,
    /// Of those at work, how many do so with too little electricity.
    pub slow: u32,
    /// Cause, what is missing, how many machines, and where one of them stands. A machine
    /// that lacks two things is in two lines.
    pub causes: Vec<(Cause, Want, u32, Pos)>,
}

#[derive(Default)]
struct Found {
    count: u32,
    working: u32,
    slow: u32,
    causes: BTreeMap<(Cause, Want), (u32, Pos)>,
}

impl World {
    pub fn idle(&self, surface: Option<SurfaceId>, force: Option<ForceId>) -> Vec<Idle> {
        let mut all: BTreeMap<(SurfaceId, EntityProtoId), Found> = BTreeMap::new();
        let mut note = |id: EntityId, clock: ClockId, why: Vec<(Cause, Want)>| {
            let Some(info) = self.ents.info(id) else { return };
            if surface.is_some_and(|s| s != info.surface) || force.is_some_and(|f| f != info.force) {
                return;
            }
            let f = all.entry((info.surface, info.proto)).or_default();
            f.count += 1;
            let step = self.clocks.step(clock);
            // Its clock tells what electricity it gets. It is said first, as nothing else
            // helps before that.
            let why = if step == 0 { vec![(Cause::NoElectricity, Want::Nothing)] } else { why };
            if why.is_empty() {
                f.working += 1;
                f.slow += (step < CLOCK_ONE) as u32;
            }
            for w in why {
                f.causes.entry(w).or_insert((0, info.pos)).0 += 1;
            }
        };
        let none = |c: Cause| vec![(c, Want::Nothing)];
        for h in &self.crafters.hot {
            let Some(v) = self.crafter_view(h.id) else { continue };
            let why = match v.state {
                CrafterState::Crafting => vec![],
                CrafterState::NoRecipe => none(Cause::NoRecipe),
                CrafterState::OutputFull => none(Cause::OutputFull),
                CrafterState::NoPower => none(Cause::NoFuel),
                CrafterState::WaitIngredients => self.lacks(h.id, v.recipe, v.quality),
            };
            note(h.id, v.clock, why);
        }
        for h in &self.drills.hot {
            let Some(v) = self.drill_view(h.id) else { continue };
            let fluid = self.protos.resources.get(v.ore.idx()).map_or(Want::Nothing, |r| Want::Fluid(r.fluid));
            let why = match v.state {
                DrillState::Mining => vec![],
                DrillState::NoOre => none(Cause::NoOre),
                DrillState::OutputFull => none(Cause::OutputFull),
                DrillState::NoFuel => none(Cause::NoFuel),
                DrillState::NoFluid => vec![(Cause::Missing, fluid)],
            };
            note(h.id, v.clock, why);
        }
        for h in &self.labs.hot {
            let Some(v) = self.lab_view(h.id) else { continue };
            let why = match v.state {
                LabState::Working => vec![],
                LabState::NoResearch => none(Cause::NoResearch),
                LabState::WaitPacks => {
                    // The one it stopped at may not be the one that is wanted now.
                    let tech = self.ents.info(h.id).and_then(|i| self.force(i.force)).map_or(v.tech, |f| f.current);
                    let packs = self.protos.techs.get(tech.idx()).map_or(&[][..], |t| &t.packs[..]);
                    let there = self.slots(h.id, crate::action::role::INPUT).unwrap_or(&[]);
                    let lacks = packs.iter().filter(|p| !there.iter().any(|s| s.item == p.0 && s.count > 0));
                    or_nothing(lacks.map(|p| Want::Item(p.0)).collect())
                }
            };
            note(h.id, v.clock, why);
        }
        for h in &self.inserters.hot {
            let Some((state, _, _)) = self.arm_brief(h.id) else { continue };
            let why = match state {
                ArmState::AtPickup if !self.arm_hunts(h.id) => none(Cause::NothingToTake),
                ArmState::AtDrop => none(Cause::NoRoom),
                _ => vec![],
            };
            note(h.id, h.job.clock, why);
        }
        for b in &self.pipes.boilers {
            let Some(v) = self.boiler_view(b.id) else { continue };
            let why = match v.state {
                BoilerState::Working => vec![],
                BoilerState::NoInput => vec![(Cause::Missing, Want::Fluid(b.fluid_in))],
                BoilerState::OutputFull => none(Cause::OutputFull),
                BoilerState::NoHeat => none(Cause::NoFuel),
            };
            note(b.id, ClockId::WORLD, why);
        }
        let line = |((surface, proto), f): (_, Found)| {
            let mut causes: Vec<_> = f.causes.into_iter().map(|((c, w), (n, at))| (c, w, n, at)).collect();
            causes.sort_by_key(|c| (std::cmp::Reverse(c.2), c.0, c.1));
            Idle { surface, proto, count: f.count, working: f.working, slow: f.slow, causes }
        };
        all.into_iter().map(line).collect()
    }

    /// What a waiting machine has too little of for one craft.
    fn lacks(&self, id: EntityId, recipe: RecipeId, q: QualityId) -> Vec<(Cause, Want)> {
        let Some(r) = self.protos.recipes.get(recipe.idx()) else { return vec![(Cause::NoRecipe, Want::Nothing)] };
        let there = self.slots(id, crate::action::role::INPUT).unwrap_or(&[]);
        let has = |i: ItemId| there.iter().filter(|s| s.item == i && s.quality == q).map(|s| s.count).sum::<u32>();
        let items = r.ingredients.iter().filter(|g| has(g.item) < g.count).map(|g| Want::Item(g.item));
        let tanks = self.crafter_fluids(id).map_or(&[][..], |f| f.0);
        let fluids = r.fluids_in.iter().enumerate().filter(|(k, f)| tanks.get(*k).is_none_or(|&t| t < f.amount));
        or_nothing(items.chain(fluids.map(|f| Want::Fluid(f.1.fluid))).collect())
    }
}

fn or_nothing(wants: Vec<Want>) -> Vec<(Cause, Want)> {
    let wants = if wants.is_empty() { vec![Want::Nothing] } else { wants };
    wants.into_iter().map(|w| (Cause::Missing, w)).collect()
}
