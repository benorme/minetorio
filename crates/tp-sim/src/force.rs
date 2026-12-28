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
        // --- combat --- (by ammunition category, and by turret; sorted)
        pub ammo_damage: Vec<(u8, i32)>,
        pub shooting_speed: Vec<(u8, i32)>,
        pub turret_damage: Vec<(EntityProtoId, i32)>,
        pub artillery_range: i32,
        /// See `ActionKind::SetRebuild`; it starts out on with this.
        pub rebuild: bool,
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
            // Follows from the levels; see `World::recipe_open`.
            TechEffect::UnlockRecipe { .. } => {}
            // --- combat ---
            TechEffect::AmmoDamage { category, bp } => add_to(&mut self.ammo_damage, category, bp),
            TechEffect::ShootingSpeed { category, bp } => add_to(&mut self.shooting_speed, category, bp),
            TechEffect::TurretDamage { turret, bp } => add_to(&mut self.turret_damage, turret, bp),
            TechEffect::ArtilleryRange { bp } => self.artillery_range += bp,
            TechEffect::RebuildLosses {} => self.rebuild = true,
        }
    }
}

// --- combat ---
/// Adds to the entry of a sorted list.
fn add_to<K: Ord>(list: &mut Vec<(K, i32)>, key: K, bp: i32) {
    match list.binary_search_by(|e| e.0.cmp(&key)) {
        Ok(i) => list[i].1 += bp,
        Err(i) => list.insert(i, (key, bp)),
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

// --- world-fix ---
state_struct! {
    /// Who is on which side.
    #[derive(Clone, Debug)]
    pub struct Sides {
        pub(crate) default: ForceId,
        pub(crate) players: std::collections::BTreeMap<PlayerId, ForceId>,
    }
}
impl Default for Sides {
    fn default() -> Self {
        Sides { default: ForceId(0), players: Default::default() }
    }
}
impl crate::WorldBuilder {
    /// The force of players that are not assigned to one.
    pub fn default_force(&mut self, f: ForceId) {
        self.w.force_mut(f);
        self.w.sides.default = f;
    }
    pub fn player(&mut self, p: PlayerId, f: ForceId) {
        self.w.force_mut(f);
        self.w.sides.players.insert(p, f);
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
    pub(crate) fn open(&self, t: TechId, techs: &Table<TechProto>) -> bool {
        techs.get(t.idx()).is_some_and(|p| {
            self.levels[t.idx()] < p.max_level.max(1) && p.needs.iter().all(|n| self.levels[n.idx()] > 0)
        })
    }
    /// To one that knows nothing: every technology that opens something, with all
    /// that comes with it.
    pub(crate) fn open_all(&mut self, techs: &Table<TechProto>) {
        for (t, (_, p)) in techs.iter().enumerate().filter(|(_, (_, p))| p.opens()) {
            self.levels[t] = 1;
            p.effects.iter().for_each(|e| self.bonuses.apply(e));
        }
    }
}

impl Force {
    /// Whether labs can work on it now.
    fn for_labs(&self, t: TechId, techs: &Table<TechProto>) -> bool {
        self.open(t, techs) && techs[t.idx()].trigger == Trigger::Lab {}
    }
    /// Go on to the first in the queue that can be researched.
    fn next(&mut self, techs: &Table<TechProto>) {
        self.current = TechId::NONE;
        while self.current.is_none() && !self.queue.is_empty() {
            let next = self.queue.remove(0);
            if self.for_labs(next, techs) {
                self.current = next;
            }
        }
    }
}

impl World {
    /// The row of a force, created with the ones before it on first use.
    pub(crate) fn force_mut(&mut self, f: ForceId) -> &mut Force {
        while self.forces.len() <= f.idx() {
            self.forces.push(Force::new(self.protos.techs.len()));
            self.deeds.changed();
        }
        &mut self.forces[f.idx()]
    }
    pub fn force(&self, f: ForceId) -> Option<&Force> {
        self.forces.get(f.idx())
    }
    pub(crate) fn bonuses(&self, f: ForceId) -> &Bonuses {
        self.force(f).map_or(&self.no_bonuses, |f| &f.bonuses)
    }

    // --- world-fix ---
    /// Whether a force may use a recipe: it is there from the start, or one of
    /// the technologies that unlock it is done. One that nothing unlocks is not
    /// held back.
    pub fn recipe_open(&self, f: ForceId, r: RecipeId) -> bool {
        let Some(p) = self.protos.recipes.get(r.idx()) else { return false };
        let done = |t: TechId| self.force(f).is_some_and(|f| f.levels.get(t.idx()).is_some_and(|l| *l > 0));
        let mut by = self.protos.unlocked_by(r).peekable();
        p.enabled || by.peek().is_none() || by.any(done)
    }
    /// All forces with their names, in id order.
    pub fn forces(&self) -> impl ExactSizeIterator<Item = (ForceId, &str)> {
        self.forces.iter().enumerate().map(|(i, f)| (ForceId(i as u8), f.name.as_str()))
    }
    /// The force a player belongs to: the one it was given, or the default.
    pub fn player_force(&self, p: PlayerId) -> ForceId {
        self.sides.players.get(&p).copied().unwrap_or(self.sides.default)
    }
    pub fn default_force(&self) -> ForceId {
        self.sides.default
    }
    /// The force an action of a player is for. `NONE` means its own.
    pub(crate) fn acting_force(&self, p: PlayerId, f: ForceId) -> Result<ForceId, Reject> {
        let own = self.player_force(p);
        if f.is_none() || f == own { Ok(own) } else { Err(Reject::WrongForce) }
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
        if t.is_some() && !force.for_labs(t, &protos.techs) {
            return Err(Reject::NotSupported);
        }
        force.current = t;
        self.wake_labs(f);
        Ok(())
    }

    pub(crate) fn drop_research(&mut self, f: ForceId, t: TechId) -> Result<(), Reject> {
        let protos = self.protos.clone();
        let force = self.force_mut(f);
        if let Some(at) = force.queue.iter().rposition(|q| *q == t) {
            force.queue.remove(at);
        } else if t.is_some() && force.current == t {
            force.next(&protos.techs);
            self.wake_labs(f);
        } else {
            return Err(Reject::NotSupported);
        }
        Ok(())
    }

    fn wake_labs(&mut self, f: ForceId) {
        for h in &self.labs.hot {
            if self.ents.info(h.id).is_some_and(|i| i.force == f) {
                self.ents.enqueue(h.id);
            }
        }
    }

    /// A lab finished a unit. False if nobody wants it any more.
    pub(crate) fn credit_research(&mut self, f: ForceId, t: TechId, amount: u64) -> bool {
        let protos = self.protos.clone();
        let p = &protos.techs[t.idx()];
        let force = self.force_mut(f);
        // Another lab may have finished the last level meanwhile.
        if !force.open(t, &protos.techs) {
            return false;
        }
        force.done[t.idx()] += amount;
        if force.done[t.idx()] < force.goal(t, p) {
            return true;
        }
        force.done[t.idx()] = 0;
        force.levels[t.idx()] += 1;
        let level = force.levels[t.idx()];
        p.effects.iter().for_each(|e| force.bonuses.apply(e));
        if force.current == t && !force.open(t, &protos.techs) {
            force.next(&protos.techs);
        }
        self.deeds.changed();
        self.events.push(Event::ResearchFinished { force: f, tech: t.0, level });
        if p.effects.iter().any(|e| !matches!(e, TechEffect::Other {} | TechEffect::UnlockRecipe { .. })) {
            self.apply_bonuses(f);
        }
        self.wake_labs(f);
        true
    }

    /// Fold changed bonuses into every machine of a force. Rare.
    pub(crate) fn apply_bonuses(&mut self, f: ForceId) {
        self.robot_bonuses(f);
        self.combat_bonuses(f); // combat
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
