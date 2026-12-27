//! Forces: research and the bonuses it gives.

use crate::action::{Event, Reject};
use crate::proto::*;
use crate::world::World;
use tp_base::*;

/// One research unit in the finest step progress is counted in.
pub const UNIT: u64 = BP as u64;

state_struct! {
    /// What finished research adds up to. Fractions are basis points.
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct Bonuses {
        /// Extra items per hand, for ordinary and for bulk arms.
        pub hand: u32,
        pub bulk_hand: u32,
        /// Extra items stacked in one belt slot.
        pub belt_stack: u32,
        pub mining_productivity: i32,
        pub lab_speed: i32,
        pub lab_productivity: i32,
        // --- robots ---
        pub robot_speed: i32,
        /// Extra items per robot.
        pub robot_cargo: u32,
        /// Sorted by recipe.
        pub recipe_productivity: Vec<(RecipeId, i32)>,
    }
}

impl Bonuses {
    pub fn recipe(&self, r: RecipeId) -> i32 {
        self.recipe_productivity.binary_search_by_key(&r, |e| e.0).map_or(0, |i| self.recipe_productivity[i].1)
    }
    pub fn add_recipe(&mut self, r: RecipeId, bp: i32) {
        match self.recipe_productivity.binary_search_by_key(&r, |e| e.0) {
            Ok(i) => self.recipe_productivity[i].1 += bp,
            Err(i) => self.recipe_productivity.insert(i, (r, bp)),
        }
    }
    fn apply(&mut self, e: &TechEffect) {
        match *e {
            TechEffect::Other {} => {}
            TechEffect::HandSize { add } => self.hand += add,
            TechEffect::BulkHandSize { add } => self.bulk_hand += add,
            TechEffect::BeltStack { add } => self.belt_stack += add,
            TechEffect::MiningProductivity { bp } => self.mining_productivity += bp,
            TechEffect::LabSpeed { bp } => self.lab_speed += bp,
            TechEffect::LabProductivity { bp } => self.lab_productivity += bp,
            TechEffect::RecipeProductivity { recipe, bp } => self.add_recipe(recipe, bp),
            // --- robots ---
            TechEffect::RobotSpeed { bp } => self.robot_speed += bp,
            TechEffect::RobotCargo { add } => self.robot_cargo += add,
        }
    }
}

state_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct Force {
        pub name: String,
        pub bonuses: Bonuses,
        /// Levels finished, by technology.
        pub levels: Vec<u32>,
        /// Progress on the next level, by technology, in 1/`UNIT` units.
        pub done: Vec<u64>,
        /// What labs work on; `NONE` for nothing.
        pub current: TechId,
        /// What follows.
        pub queue: Vec<TechId>,
    }
}

impl Force {
    pub(crate) fn new(techs: usize) -> Force {
        Force { levels: vec![0; techs], done: vec![0; techs], current: TechId::NONE, ..Default::default() }
    }
    /// Units the next level takes, times `UNIT`.
    fn goal(&self, t: TechId, p: &TechProto) -> u64 {
        let k = (self.levels[t.idx()] as usize).min(p.units.len().saturating_sub(1));
        p.units.get(k).copied().unwrap_or(1).max(1).saturating_mul(UNIT)
    }
    fn open(&self, t: TechId, techs: &Table<TechProto>) -> bool {
        techs.get(t.idx()).is_some_and(|p| {
            self.levels[t.idx()] < p.max_level.max(1) && p.needs.iter().all(|n| self.levels[n.idx()] > 0)
        })
    }
}

impl World {
    /// The row of a force, created with the ones before it on first use.
    pub(crate) fn force_mut(&mut self, f: ForceId) -> &mut Force {
        while self.forces.len() <= f.idx() {
            self.forces.push(Force::new(self.protos.techs.len()));
        }
        &mut self.forces[f.idx()]
    }
    pub fn force(&self, f: ForceId) -> Option<&Force> {
        self.forces.get(f.idx())
    }
    pub(crate) fn bonuses(&self, f: ForceId) -> &Bonuses {
        self.force(f).map_or(&self.no_bonuses, |f| &f.bonuses)
    }

    /// Choose what to research; `NONE` stops. Progress on others is kept.
    pub(crate) fn set_research(&mut self, f: ForceId, t: TechId, queue: bool) -> Result<(), Reject> {
        let protos = self.protos.clone();
        let force = self.force_mut(f);
        if queue && force.current.is_some() {
            // Its requirements may be ahead of it in the queue.
            protos.techs.get(t.idx()).ok_or(Reject::BadPrototype)?;
            force.queue.push(t);
            return Ok(());
        }
        if t.is_some() && !force.open(t, &protos.techs) {
            return Err(Reject::NotSupported);
        }
        force.current = t;
        self.wake_labs(f);
        Ok(())
    }

    fn wake_labs(&mut self, f: ForceId) {
        for h in &self.labs.hot {
            if self.ents.info(h.id).is_some_and(|i| i.force == f) {
                self.ents.enqueue(h.id);
            }
        }
    }

    /// A lab finished a unit.
    pub(crate) fn credit_research(&mut self, f: ForceId, t: TechId, amount: u64) {
        let protos = self.protos.clone();
        let p = &protos.techs[t.idx()];
        let force = self.force_mut(f);
        // Another lab may have finished the last level meanwhile.
        if !force.open(t, &protos.techs) {
            return;
        }
        force.done[t.idx()] += amount;
        if force.done[t.idx()] < force.goal(t, p) {
            return;
        }
        force.done[t.idx()] = 0;
        force.levels[t.idx()] += 1;
        let level = force.levels[t.idx()];
        p.effects.iter().for_each(|e| force.bonuses.apply(e));
        if force.current == t && !force.open(t, &protos.techs) {
            force.current = TechId::NONE;
            while force.current.is_none() && !force.queue.is_empty() {
                let next = force.queue.remove(0);
                if force.open(next, &protos.techs) {
                    force.current = next;
                }
            }
        }
        self.events.push(Event::ResearchFinished { force: f, tech: t.0, level });
        if p.effects.iter().any(|e| !matches!(e, TechEffect::Other {})) {
            self.apply_bonuses(f);
        }
        self.wake_labs(f);
    }

    /// Fold changed bonuses into every machine of a force. Rare.
    pub(crate) fn apply_bonuses(&mut self, f: ForceId) {
        self.robot_bonuses(f);
        let of = |w: &World, id: EntityId| w.ents.info(id).is_some_and(|i| i.force == f);
        for i in 0..self.inserters.hot.len() {
            if of(self, self.inserters.hot[i].id) {
                self.inserter_refresh(i);
            }
        }
        for i in 0..self.drills.hot.len() {
            if of(self, self.drills.hot[i].id) {
                self.drill_refresh(i);
            }
        }
        for i in 0..self.labs.hot.len() {
            if of(self, self.labs.hot[i].id) {
                self.lab_refresh(i);
            }
        }
        for i in 0..self.crafters.hot.len() {
            if of(self, self.crafters.hot[i].id) {
                self.crafter_refresh(i);
            }
        }
    }

    /// Progress of the current research, in 1/65536.
    pub fn research_progress(&self, f: ForceId) -> Option<(TechId, u32)> {
        let force = self.force(f).filter(|f| f.current.is_some())?;
        let t = force.current;
        let goal = force.goal(t, &self.protos.techs[t.idx()]);
        Some((t, ((force.done[t.idx()] as u128) << 16).div_euclid(goal as u128) as u32))
    }
}
