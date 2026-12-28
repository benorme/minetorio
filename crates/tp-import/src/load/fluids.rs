//! Fluids, heat and what they burn, onto the builder.

use super::*;

/// What a surface's pools need until their contents arrive.
#[derive(Default)]
pub(super) struct Pools {
    /// A storage that is part of each pool, by pool id.
    member: BTreeMap<u64, (EntityId, usize)>,
    /// Part of a pool that is some machine's own stock here.
    apart: BTreeMap<u64, u64>,
}

/// Hundredths of a degree.
fn centi(t: f64) -> i32 {
    f2i(t * 100.0 + if t < 0.0 { -0.5 } else { 0.5 }).clamp(i32::MIN as i64, i32::MAX as i64) as i32
}

impl Builder<'_> {
    pub(super) fn has_boxes(&self) -> bool {
        !self.names.protos.entities[self.cur.proto.idx()].fluid_boxes.is_empty()
    }

    /// Box of the prototype for a storage of the source, which counts from one
    /// and, in a crafter, only the boxes its recipe uses.
    fn fluid_box(&self, index: u32) -> Option<usize> {
        let k = index.checked_sub(1)? as usize;
        let protos = &self.names.protos;
        if self.cur.class != Live::Crafter {
            return Some(k);
        }
        let boxes = &protos.entities[self.cur.proto.idx()].fluid_boxes;
        let recipe = protos.recipes.get(self.cur.recipe.idx())?;
        let named = protos.plumbing.recipe_boxes.get(&self.cur.recipe);
        let side = |output: bool, n: usize| {
            let of_side = boxes.iter().enumerate().filter(move |(_, b)| if output { b.role != 1 } else { b.role != 2 });
            let of_side: Vec<usize> = of_side.map(|b| b.0).collect();
            let boxes = named.map(|b| if output { &b.1 } else { &b.0 }).filter(|b| !b.is_empty());
            let at = move |k: usize| boxes.map_or(Some(k), |b| b.get(k).map(|b| *b as usize));
            (0..n).filter_map(move |k| of_side.get(at(k)?).copied()).collect::<Vec<_>>()
        };
        let mut used = side(false, recipe.fluids_in.len());
        used.extend(side(true, recipe.fluids_out.len()));
        used.sort_unstable();
        used.get(k).copied()
    }

    /// The current entity and box, or a note that there is none.
    fn storage(&mut self, index: u32) -> Option<(EntityId, usize)> {
        let live = !matches!(self.cur.class, Live::Inert);
        let at = self.cur.id.filter(|_| live).zip(self.fluid_box(index));
        if at.is_none() {
            let what = format!("fluid storages: {}", self.kind());
            self.summary.wait(what);
        }
        at
    }

    pub(super) fn put_fluid(&mut self, index: u32, f: FluidFill) -> Take {
        if let Some((id, b)) = self.storage(index) {
            self.b.box_contents(id, b, f.fluid, f.amount, centi(f.temperature));
        }
        Ok(())
    }
    pub(super) fn join_pool(&mut self, index: u32, pool: u64, share: FluidFill) -> Take {
        let Some((id, b)) = self.storage(index) else { return Ok(()) };
        if self.cur.class == Live::Crafter {
            // A crafter works from a stock of its own, apart from the pipes.
            if share.fluid.is_some() {
                self.b.box_contents(id, b, share.fluid, share.amount, centi(share.temperature));
                *self.pools.apart.entry(pool).or_default() += share.amount;
            }
            // Its opening is still part of the pool, if nothing else is.
            self.pools.member.entry(pool).or_insert((id, b));
        } else {
            self.pools.member.insert(pool, (id, b));
        }
        Ok(())
    }
    pub(super) fn fill_pool(&mut self, pool: u64, f: FluidFill) -> Take {
        let apart = self.pools.apart.get(&pool).copied().unwrap_or(0);
        match self.pools.member.get(&pool) {
            Some(&(id, b)) if f.fluid.is_some() => {
                self.b.segment(id, b, f.fluid, f.amount.saturating_sub(apart), centi(f.temperature));
            }
            Some(_) => {}
            None => self.summary.wait("fluid pools without a storage"),
        }
        Ok(())
    }
    pub(super) fn only_fluid(&mut self, fluid: FluidId) -> Take {
        // Everything else is told by its prototype or its recipe.
        let Some(id) = self.cur.id.filter(|_| self.cur.class == Live::Pump) else { return Ok(()) };
        if self.names.protos.entities[self.cur.proto.idx()].fluid_boxes.iter().any(|b| b.role == 2) {
            self.b.pump_source(id, fluid);
        } else {
            self.b.pump_filter(id, fluid);
        }
        Ok(())
    }

    pub(super) fn set_heat(&mut self, degrees: f64) -> Take {
        match self.cur.id.filter(|_| self.names.protos.plumbing.heat.contains_key(&self.cur.proto)) {
            Some(id) => self.b.heat(id, centi(degrees).max(0) as u32),
            None => self.summary.wait(format!("heat: {}", self.kind())),
        }
        Ok(())
    }
    pub(super) fn set_fire(&mut self, item: ItemId, quality: QualityId, left: u64) -> Take {
        use Live::*;
        match self.cur.id.filter(|_| matches!(self.cur.class, Crafter | Drill | Inserter | Boiler | Generator | Reactor)) {
            Some(id) if self.cur.class == Reactor => self.b.reactor_fuel(id, item, quality, left),
            Some(id) => self.b.burner(id, left),
            None => self.summary.wait(format!("burning fuel: {}", self.kind())),
        }
        Ok(())
    }
}

/// How a surface is powered here.
#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Supply {
    /// By what stands on it, through poles.
    Poles,
    /// By what stands on it, everywhere at once.
    Shared,
    /// Not modelled: machines simply run.
    Free,
}

/// Sources the world simulates, and those it does not.
const SOURCES: &[&str] = &["generator", "burner-generator", "solar-panel"];
const UNKNOWN_SOURCES: &[&str] = &["lightning-attractor", "fusion-generator", "electric-energy-interface"];

/// Decided from the counts in the manifest, because it has to be known before
/// the first machine is placed.
pub(super) fn supply(bundle: &Bundle, index: u32, shared: bool) -> Supply {
    let surfaces = bundle.manifest["surfaces"].as_array().into_iter().flatten();
    let counts = surfaces.filter(|s| s["index"].as_u64() == Some(index as u64)).map(|s| &s["by_type"]).next();
    let any = |kinds: &[&str]| kinds.iter().any(|k| counts.is_some_and(|c| c[*k].as_u64().unwrap_or(0) > 0));
    match (any(SOURCES), shared) {
        _ if any(UNKNOWN_SOURCES) => Supply::Free,
        // A platform without a source has no power, as in the source.
        (_, true) => Supply::Shared,
        (true, false) => Supply::Poles,
        (false, false) => Supply::Free,
    }
}
