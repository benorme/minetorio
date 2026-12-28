//! Technologies that no lab works on. They are given for something done: making the
//! first lab, or having mined some ore.
//!
//! What is made is counted anyway, so once a second the counters are asked for the few
//! technologies that are open; making things costs no more for it. What is built or
//! mined is rare and says so itself.

use crate::force::UNIT;
use crate::proto::*;
use crate::stats::Count;
use crate::world::World;
use tp_base::*;

/// Ticks from one look at the counters to the next.
const LOOK: Tick = 60;

/// What of it is told rather than counted.
#[derive(Clone, Copy)]
pub(crate) enum Deed {
    Built(EntityProtoId),
    Mined(EntityProtoId),
    Platform,
}

/// The open ones, by force and technology. Follows from what is researched and is
/// worked out again when that changes, so it is no state.
#[derive(Clone, Debug, Default)]
pub(crate) struct Open {
    list: Vec<(ForceId, TechId)>,
    known: bool,
}
impl Open {
    pub(crate) fn changed(&mut self) {
        self.known = false;
    }
}

impl World {
    fn open_deeds(&mut self) {
        if self.deeds.known {
            return;
        }
        let protos = &self.protos.techs;
        self.deeds.list.clear();
        for (f, force) in self.forces.iter().enumerate() {
            for (t, (_, p)) in protos.iter().enumerate() {
                let t = TechId(t as u16);
                if !matches!(p.trigger, Trigger::Lab {} | Trigger::Other {}) && force.open(t, protos) {
                    self.deeds.list.push((ForceId(f as u8), t));
                }
            }
        }
        self.deeds.known = true;
    }

    /// At the end of a tick.
    pub(crate) fn count_deeds(&mut self) {
        if self.now % LOOK != 0 {
            return;
        }
        self.open_deeds();
        let protos = self.protos.clone();
        // One that is done may open others, which are looked at a second later.
        for (f, t) in self.deeds.list.clone() {
            let have = match &protos.techs[t.idx()].trigger {
                Trigger::Make { item, .. } => self.stats.made_by(f, *item),
                Trigger::Mine { ores, .. } => ores.iter().map(|o| self.mined(f, &protos.resources[o.idx()])).sum(),
                _ => 0,
            };
            let done = self.forces[f.idx()].done[t.idx()];
            let now = have.saturating_mul(UNIT);
            if now > done {
                self.credit_research(f, t, now - done);
            }
        }
    }

    /// Something of what an ore yields. VERIFY: a machine may make the same.
    fn mined(&self, f: ForceId, ore: &ResourceProto) -> u64 {
        let items: u64 = ore.products.iter().map(|p| self.stats.made_by(f, p.item)).sum();
        let fluids: u64 = ore.fluids_out.iter().map(|p| self.stats.fluid_made_by(f, p.fluid).div_ceil(1 << 16)).sum();
        items + fluids
    }

    pub(crate) fn did(&mut self, f: ForceId, deed: Deed) {
        self.open_deeds();
        let protos = self.protos.clone();
        let given = |t: TechId| match (&protos.techs[t.idx()].trigger, deed) {
            (Trigger::Build { entity }, Deed::Built(e)) => *entity == e,
            (Trigger::Mine { things, .. }, Deed::Mined(e)) => things.contains(&e),
            (Trigger::Platform {}, Deed::Platform) => true,
            _ => false,
        };
        let done: Vec<_> = self.deeds.list.iter().filter(|(of, t)| *of == f && given(*t)).map(|d| d.1).collect();
        for t in done {
            self.credit_research(f, t, UNIT);
        }
    }

    /// See `ActionKind::Handmade`.
    pub(crate) fn handmade(&mut self, player: PlayerId, surface: SurfaceId, recipe: RecipeId, quality: QualityId, times: u32) -> Result<(), crate::action::Reject> {
        use crate::action::Reject;
        let protos = self.protos.clone();
        let r = protos.recipes.get(recipe.idx()).filter(|r| r.by_hand && quality.idx() < protos.qualities.len()).ok_or(Reject::BadRecipe)?;
        let force = self.player_force(player);
        if !self.recipe_open(force, recipe) {
            return Err(Reject::Locked);
        }
        let surface = if surface.idx() < self.surfaces.len() { surface } else { SurfaceId::NONE };
        let row = self.stats.row(surface, force);
        for g in &r.ingredients {
            self.stats.add_item(row, Count::Used, g.item, quality, g.count.saturating_sub(g.no_stats) as u64 * times as u64);
        }
        for p in &r.products {
            self.stats.add_item(row, Count::Made, p.item, quality, p.min.saturating_sub(p.no_stats) as u64 * times as u64);
        }
        Ok(())
    }
}
