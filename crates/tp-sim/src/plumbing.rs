//! Pipes in the world: which boxes of an entity are nodes, what they touch,
//! and the fluid stage (DESIGN section 16).
//!
//! Every fluid box of an entity is a node of one `tp_fluid::Fluids`, and every
//! heat buffer one of `tp_fluid::heat::Heat`. [`World::plumb`] makes an entity's
//! nodes, joins them to what its connection points face and hands taps, pumps
//! and flows to its row; [`World::lift`] undoes that. Building, removing,
//! turning, mirroring and changing a recipe are all made of these two.
//!
//! A crafter's boxes exist only while its recipe uses them. It works from a
//! small stock of its own, filled from and emptied into the segment by its taps,
//! so its nodes hold next to nothing; every other box is part of the segment.
//!
//! A tap's or pump's token is its entity's id: whatever is woken goes on the
//! wake queue and runs in the next tick.

use crate::action::{Reject, ANY_BOX};
use crate::control::read;
use crate::entity::{Class, EntityInfo};
use crate::heat::ReactorRow;
use crate::inserter::turned;
use crate::inventory::RangePool;
use crate::job::{ClockId, CLOCK_ONE};
use crate::proto::*;
use crate::stats::Count;
use crate::snap::Snap;
use crate::steam::{BoilerRow, GeneratorRow};
use crate::surface::TileRect;
use crate::tune;
use crate::world::{InertRow, World};
use std::collections::BTreeMap;
use tp_base::*;
use tp_fluid::heat::{Heat, HeatId, HeatSpec};
use tp_fluid::{FlowId, Fluids, NodeId, NodeSpec, Parcel, PumpId, PumpSpec, TapId, DEGREE};

foreign!(Fluids, Heat);
ids!(NodeId, TapId, PumpId, FlowId, HeatId);

// --- prototypes -------------------------------------------------------------

rule_struct! {
    /// A heat buffer: of a reactor, a heat exchanger or a heat pipe.
    #[derive(Clone, Debug, Default)]
    pub struct HeatProto {
        /// Micro-joules per degree, and most micro-joules per tick through one
        /// connection.
        pub per_degree: u64,
        pub max_transfer: u64,
        pub max_temp: f64,
        /// Differences up to this move nothing.
        pub min_gradient: f64,
        /// A machine heated by it works from this temperature on.
        pub min_working: f64,
        pub ports: Vec<PipePort>,
    }
}

rule_struct! {
    /// What fluids and heat need to know beyond the entity prototypes.
    #[derive(Clone, Debug, Default)]
    pub struct Plumbing {
        /// Longest side of a segment in tiles. Zero for no limit.
        pub max_extent: u32,
        pub heat: BTreeMap<EntityProtoId, HeatProto>,
        /// What an offshore pump draws from a tile.
        pub tile_fluids: BTreeMap<TileId, FluidId>,
        /// Where an offshore pump draws, from its centre when facing north.
        pub intakes: BTreeMap<EntityProtoId, Pos>,
        /// For recipes that say which boxes they use: for each fluid ingredient,
        /// then each fluid product, the number of the input or output box, from
        /// zero. A side that names none is empty: it uses the boxes in order,
        /// and those that are over belong to its first fluid (see
        /// `Prototypes::openings_of`).
        pub recipe_boxes: BTreeMap<RecipeId, (Vec<u8>, Vec<u8>)>,
    }
}

/// One node an entity makes. Derived from its fluid boxes.
#[derive(Clone, Debug)]
pub struct NodePlan {
    pub(crate) capacity: u64,
    pub(crate) filter: FluidId,
    pub(crate) takes: bool,
    pub(crate) gives: bool,
    /// See `FluidBox::through`.
    pub(crate) through: bool,
    pub(crate) ports: Vec<PipePort>,
}

/// The nodes of a prototype, in the order of its fluid boxes. A pump's one box
/// is two nodes: it moves fluid from the points at its back to those in front.
pub(crate) fn plan_nodes(p: &EntityProto) -> Vec<NodePlan> {
    let node = |b: &FluidBox| NodePlan {
        capacity: b.volume,
        filter: b.filter,
        takes: b.role != 2,
        gives: b.role != 1,
        through: b.through,
        ports: b.ports.clone(),
    };
    match (&p.data, &p.fluid_boxes[..]) {
        (EntityData::Pump { .. }, [b]) if b.role == 0 => {
            let half = |front: bool| {
                let ports = b.ports.iter().filter(|c| (c.dir == Dir::N) == front).cloned().collect();
                NodePlan { capacity: b.volume / 2, takes: !front, gives: front, ports, ..node(b) }
            };
            vec![half(false), half(true)]
        }
        (EntityData::Drill { .. }, boxes) => {
            // Its boxes need not say what they are for: fluid for the ore passes
            // through from drill to drill, what it extracts leaves at one point.
            let sided = |b: &FluidBox| match b.role {
                0 => NodePlan { takes: b.ports.len() > 1, gives: b.ports.len() <= 1, ..node(b) },
                _ => node(b),
            };
            boxes.iter().map(sided).collect()
        }
        (_, boxes) => boxes.iter().map(node).collect(),
    }
}

impl Prototypes {
    pub fn fluid(&self, name: &str) -> Option<FluidId> {
        self.fluids.find(name).map(|i| FluidId(i as u16))
    }
    /// Storage class of an entity prototype. Things that only connect others
    /// have no data of their own to tell it by.
    pub fn class_of(&self, id: EntityProtoId) -> Class {
        match Class::of(&self.entities[id.idx()].data) {
            Class::Turret | Class::Nest if !self.combat.knows(&self.entities[id.idx()].data) => Class::Inert, // combat
            Class::Inert if !self.plans[id.idx()].is_empty() || self.plumbing.heat.contains_key(&id) => Class::Pipe,
            c => c,
        }
    }
    /// Which of the `side` boxes on one side of a machine a recipe's `k`-th fluid
    /// ingredient or product uses, counted from zero. Unless the recipe names
    /// them, its first fluid has those that are over as well, and the next ones
    /// move up: measured on 122 pairs of a recipe and a machine.
    pub fn openings_of(&self, r: RecipeId, output: bool, k: usize, side: usize) -> std::ops::Range<usize> {
        let named = self.plumbing.recipe_boxes.get(&r).map(|b| if output { &b.1 } else { &b.0 });
        if let Some(b) = named.filter(|b| !b.is_empty()) {
            return b.get(k).map_or(0..0, |&b| b as usize..b as usize + 1);
        }
        let fluids = self.recipes.get(r.idx()).map_or(0, |p| if output { p.fluids_out.len() } else { p.fluids_in.len() });
        let over = side.saturating_sub(fluids);
        if k == 0 { 0..over + 1 } else { k + over..k + over + 1 }
    }
    /// The boxes that a recipe's `k`-th fluid ingredient or product uses.
    fn recipe_boxes<'a>(&self, plan: &'a [NodePlan], r: RecipeId, output: bool, k: usize) -> impl Iterator<Item = usize> + 'a {
        let on_side = move |b: &NodePlan| if output { b.gives } else { b.takes };
        let which = self.openings_of(r, output, k, plan.iter().filter(|b| on_side(b)).count());
        plan.iter().enumerate().filter(move |(_, b)| on_side(b)).enumerate().filter(move |(i, _)| which.contains(i)).map(|(_, b)| b.0)
    }
    /// The first of them, at which the machine's own stock is.
    fn recipe_box(&self, plan: &[NodePlan], r: RecipeId, output: bool, k: usize) -> Option<usize> {
        self.recipe_boxes(plan, r, output, k).next()
    }
    /// Whose box `b` of a crafter is under a recipe: the side, true for products,
    /// and the number of the fluid on it. `None` if it is unused.
    fn crafter_box(&self, plan: &[NodePlan], r: RecipeId, b: usize) -> Option<(bool, usize)> {
        let p = self.recipes.get(r.idx())?;
        let find = |out: bool, n: usize| (0..n).find(|&k| self.recipe_boxes(plan, r, out, k).any(|a| a == b)).map(|k| (out, k));
        find(false, p.fluids_in.len()).or_else(|| find(true, p.fluids_out.len()))
    }
    /// What it holds.
    fn crafter_fluid(&self, plan: &[NodePlan], r: RecipeId, b: usize) -> Option<FluidId> {
        let p = self.recipes.get(r.idx())?;
        self.crafter_box(plan, r, b).map(|(out, k)| if out { p.fluids_out[k].fluid } else { p.fluids_in[k].fluid })
    }
    pub(crate) fn default_temp(&self, f: FluidId) -> i32 {
        self.fluids.get(f.idx()).map_or(0, |p| centi(p.default_temp))
    }
    pub(crate) fn product_temp(&self, f: &FluidOut) -> i32 {
        // Products without a temperature of their own say so with a huge value.
        if f.temp > -1e6 { centi(f.temp) } else { self.default_temp(f.fluid) }
    }
}

/// Degrees to the hundredths fluids are kept in.
pub(crate) fn centi(t: f64) -> i32 {
    let v = t * DEGREE as f64;
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 }).clamp(i32::MIN as i64, i32::MAX as i64) as i32
}

/// Scale a rate by a quality's power.
pub(crate) fn by_quality(v: u64, q: &QualityProto) -> u64 {
    (v as u128 * q.power.max(0) as u128 / BP as u128) as u64
}

// --- storage ------------------------------------------------------------------

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct PumpRow {
        pub id: EntityId,
        pub(crate) clock: ClockId,
        /// Micro-joules per tick, idle part included.
        draw_working: u64,
        draw_idle: u64,
        rate: u64,
        /// The only fluid it moves; for an offshore pump, what it draws.
        filter: FluidId,
        /// `NONE` for an offshore pump, which has a flow instead.
        link: PumpId,
        flow: FlowId,
        working: bool,
    }
}

/// `Pipes::at` and `Pipes::heat_at` of an entity without nodes.
const NIL: u32 = u32::MAX;

state_struct! {
    /// Everything about fluids and heat.
    #[derive(Default)]
    pub struct Pipes {
        pub(crate) net: Fluids,
        pub(crate) heat: Heat,
        /// Start of each entity's run: a node per box, then a tap per box.
        at: Vec<u32>,
        runs: RangePool<u32>,
        heat_at: Vec<u32>,
        heat_owner: Vec<EntityId>,
        /// Built as a mirror image. Sorted.
        mirrored: Vec<EntityId>,
        /// Class `Pipe`: pipes, tanks and heat pipes, which are only nodes.
        pub(crate) pipes: Vec<InertRow>,
        pub(crate) pumps: Vec<PumpRow>,
        pub(crate) boilers: Vec<BoilerRow>,
        pub(crate) generators: Vec<GeneratorRow>,
        pub(crate) reactors: Vec<ReactorRow>,
        /// Boilers and generators visited every tick, oldest first.
        pub(crate) boilers_on: Vec<EntityId>,
        pub(crate) generators_on: Vec<EntityId>,
        /// Generators at full output in networks that use none of it, and the
        /// networks that used some in the last tick, by id.
        pub(crate) generators_idle: Vec<EntityId>,
        pub(crate) lit: Vec<bool>,
        /// Who is in which electric network has changed.
        pub(crate) rewired: bool,
        /// See `World::open_joints`.
        pub(crate) left_open: u32,
        /// Scratch, empty between stages: tanks to read again.
        levels: Vec<EntityId>,
    }
}

fn entry<T: Copy>(v: &mut Vec<T>, i: usize, fill: T) -> &mut T {
    if v.len() <= i {
        v.resize(i + 1, fill);
    }
    &mut v[i]
}

/// Contents of an entity's nodes while it is lifted out of the network.
#[derive(Default)]
pub(crate) struct Lifted {
    boxes: Vec<(usize, Parcel)>,
    temp: Option<u32>,
}

/// Where a connection point is and which way it looks.
type Point = ((i32, i32), Dir);

impl Pipes {
    fn run(&self, id: EntityId) -> Option<usize> {
        self.at.get(id.idx()).copied().filter(|&r| r != NIL).map(|r| r as usize)
    }
    fn node(&self, id: EntityId, b: usize) -> Option<NodeId> {
        let n = NodeId(self.runs.data[self.run(id)? + b]);
        n.is_some().then_some(n)
    }
    pub(crate) fn heat_node(&self, id: EntityId) -> Option<HeatId> {
        self.heat_at.get(id.idx()).copied().filter(|&n| n != NIL).map(HeatId)
    }
    fn is_mirrored(&self, id: EntityId) -> bool {
        self.mirrored.binary_search(&id).is_ok()
    }
    fn set_mirrored(&mut self, id: EntityId, on: bool) {
        match (self.mirrored.binary_search(&id), on) {
            (Err(at), true) => self.mirrored.insert(at, id),
            (Ok(at), false) => {
                self.mirrored.remove(at);
            }
            _ => {}
        }
    }

    /// Top up a machine's own stock `have` of `fluid` towards `want` with what passed
    /// in `ticks`, the time since it last did. False if it is still below `need`;
    /// the tap then has its part in the pipe's rounds until `want` is there
    /// (`crafter_given`).
    #[inline]
    pub(crate) fn draw_in(&mut self, tap: TapId, f: &FluidIn, have: &mut u64, need: u64, want: u64, ticks: u64) -> bool {
        let full = want.max(need);
        if *have >= full {
            return true;
        }
        if tap.is_none() {
            return *have >= need;
        }
        if !f.any_temp() {
            if *have >= need {
                return true;
            }
            return self.draw_warm(tap, f, have, need, want);
        }
        if self.net.is_sharing(tap) {
            self.net.set_need(tap, full - *have);
            return *have >= need;
        }
        *have += self.net.draw(tap, f.fluid, full - *have, ticks);
        if *have >= need {
            return true;
        }
        self.net.share_take(tap, f.fluid, full - *have);
        false
    }

    /// What one craft takes, for a box that is a piece of the pipe: all of it or
    /// nothing. False if it is not there; the tap then waits until it may be.
    pub(crate) fn draw_whole(&mut self, tap: TapId, f: &FluidIn, have: &mut u64) -> bool {
        if *have >= f.amount {
            return true;
        }
        let need = f.amount - *have;
        if !f.any_temp() {
            return self.draw_warm(tap, f, have, f.amount, f.amount);
        }
        if self.net.available(tap, f.fluid) < need {
            self.net.wait_take(tap, f.fluid, need);
            return false;
        }
        *have += self.net.take(tap, need).amount;
        *have >= f.amount
    }

    /// As `draw_in`, for a fluid that has to have a certain temperature. It has no
    /// part in rounds.
    #[cold]
    fn draw_warm(&mut self, tap: TapId, f: &FluidIn, have: &mut u64, need: u64, want: u64) -> bool {
        let taps: Vec<TapId> = std::iter::once(tap).chain(self.net.others(tap)).collect();
        let fits = |net: &Fluids, t: TapId| {
            let s = net.tap_segment(t).map(|s| net.info(s))?;
            // Only more fluid can bring the temperature into range.
            let off = s.fluid == f.fluid && !(centi(f.min_temp)..=centi(f.max_temp)).contains(&s.temp);
            Some(if off { Err(s.amount + 1) } else { Ok(s.capacity) })
        };
        for &t in &taps {
            if let Some(Ok(_)) = fits(&self.net, t) {
                let there = self.net.available(t, f.fluid);
                *have += self.net.take(t, there.min(want.max(need).saturating_sub(*have))).amount;
            }
        }
        if *have >= need {
            return true;
        }
        for &t in &taps {
            // Wait for what a craft lacks, or as much of it as the pipes can hold.
            match fits(&self.net, t) {
                Some(Ok(most)) => drop(self.net.wait_take(t, f.fluid, (need - *have).min(most))),
                Some(Err(more)) => drop(self.net.wait_take(t, f.fluid, more)),
                None => {}
            }
        }
        false
    }

    /// Empty a machine's stock into its segment, as far as it passes in
    /// `ticks`. What stays goes in the pipe's rounds (`crafter_given`).
    #[inline]
    pub(crate) fn pour_out(&mut self, tap: TapId, fluid: FluidId, temp: i32, have: &mut u64, ticks: u64) {
        if *have == 0 || tap.is_none() {
            return;
        }
        if self.net.is_sharing(tap) {
            return self.net.set_need(tap, *have);
        }
        *have -= self.net.push(tap, fluid, *have, temp, ticks);
        if *have > 0 {
            self.net.share_put(tap, fluid, *have);
        }
    }
}

// --- views --------------------------------------------------------------------

/// Contents of one fluid box as shown to a player.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FluidView {
    /// `NONE` when empty.
    pub fluid: FluidId,
    /// The only fluid allowed, or `NONE`.
    pub filter: FluidId,
    /// Of the whole segment, `0..=65536`. Not zero unless it is empty.
    pub fill: u32,
    /// This box's part, and its volume, in 1/65536 unit.
    pub amount: u64,
    pub capacity: u64,
    /// Of everything it is joined to.
    pub total: u64,
    pub total_capacity: u64,
    /// Hundredths of a degree.
    pub temp: i32,
    /// Too long to work.
    pub over_extent: bool,
}

impl World {
    /// Fluid boxes of an entity, used or not. A pump has two: in and out.
    pub fn fluid_boxes(&self, id: EntityId) -> usize {
        self.ents.info(id).map_or(0, |i| self.protos.plans[i.proto.idx()].len())
    }
    /// A box of a pipe, tank or machine; `None` if its recipe does not use it.
    /// A crafter's own stock is not part of it: see `fluid_amounts`.
    pub fn fluid_view(&self, id: EntityId, b: usize) -> Option<FluidView> {
        if b >= self.fluid_boxes(id) {
            return None;
        }
        let node = self.pipes.node(id, b)?;
        let s = self.pipes.net.info(self.pipes.net.segment(node));
        let capacity = self.box_capacity(id, b);
        Some(FluidView {
            fluid: s.fluid,
            filter: s.filter,
            fill: self.pipes.net.node_fill(node),
            amount: self.pipes.net.node_amount(node),
            capacity,
            total: s.amount,
            total_capacity: s.capacity,
            temp: s.temp,
            over_extent: s.over_extent(),
        })
    }
    /// Where pipes can join a machine above ground: the box, the tile of the
    /// machine, the way out of it, and whether the box takes and gives.
    pub fn openings(&self, id: EntityId, mut each: impl FnMut(usize, (i32, i32), Dir, bool, bool)) {
        let Some(info) = self.ents.info(id) else { return };
        for (b, plan) in self.protos.plans[info.proto.idx()].iter().enumerate() {
            for port in plan.ports.iter().filter(|p| p.underground == 0) {
                let (tile, dir) = self.point(info, self.pipes.is_mirrored(id), port);
                each(b, tile, dir, plan.takes, plan.gives);
            }
        }
    }
    /// Temperature of a heat buffer, hundredths of a degree.
    pub fn heat_temp(&self, id: EntityId) -> Option<u32> {
        self.ents.locate(id)?;
        self.pipes.heat_node(id).map(|n| self.pipes.heat.temp(n))
    }
    /// What a pump or offshore pump moved in the last tick, 1/65536 unit.
    pub fn pump_moved(&self, id: EntityId) -> Option<u64> {
        let Some((Class::Pump, i)) = self.ents.locate(id) else { return None };
        let p = &self.pipes.pumps[i];
        Some(match (p.link.is_some(), p.flow.is_some()) {
            (true, _) => self.pipes.net.pump_moved(p.link),
            (_, true) => self.pipes.net.flow_moved(p.flow),
            _ => 0,
        })
    }
    /// The one fluid a pump may move, `NONE` for any. `None` for all but pumps
    /// between two pipes.
    pub fn pump_filter(&self, id: EntityId) -> Option<FluidId> {
        let Some((Class::Pump, i)) = self.ents.locate(id) else { return None };
        (self.fluid_boxes(id) == 2).then(|| self.pipes.pumps[i].filter)
    }
    pub(crate) fn pump_clock(&self, i: usize) -> ClockId {
        self.pipes.pumps[i].clock
    }
    pub fn is_mirrored(&self, id: EntityId) -> bool {
        self.pipes.is_mirrored(id)
    }
    /// The segments of the world, for statistics.
    pub fn fluid_net(&self) -> &Fluids {
        &self.pipes.net
    }
    pub fn heat_net(&self) -> &Heat {
        &self.pipes.heat
    }
    /// Joints an imported world left open because the two sides are for different
    /// fluids. Not zero means something was placed or set up wrongly, such as a
    /// machine that should have been mirrored. Players' builds are refused instead.
    pub fn open_joints(&self) -> u32 {
        self.pipes.left_open
    }
    /// Things the next fluid stage will visit. Zero when all is quiet.
    pub fn fluid_active(&self) -> u32 {
        let p = &self.pipes;
        p.net.active() + p.heat.active() + (p.boilers_on.len() + p.generators_on.len()) as u32
    }
    /// Which sides of a pipe, tank or heat pipe are joined to something, a bit
    /// each for north, east, south and west. Buried connections do not count.
    pub(crate) fn joined_sides(&self, id: EntityId) -> u16 {
        let Some(info) = self.ents.info(id) else { return 0 };
        let mut mask = 0;
        for (b, plan) in self.protos.plans[info.proto.idx()].iter().enumerate() {
            let Some(node) = self.pipes.node(id, b) else { continue };
            for port in plan.ports.iter().filter(|p| p.underground == 0) {
                let p = self.point(info, self.pipes.is_mirrored(id), port);
                let other = self.facing(info.surface, p, 0, id);
                if other.is_some_and(|o| self.pipes.net.links(node).any(|n| n == o.1)) {
                    mask |= 1 << (p.1 .0 / 4);
                }
            }
        }
        if let Some(h) = self.protos.plumbing.heat.get(&info.proto) {
            for port in &h.ports {
                let p = self.point(info, false, port);
                if self.heat_facing(info.surface, p, id).is_some() {
                    mask |= 1 << (p.1 .0 / 4);
                }
            }
        }
        mask
    }

    // --- geometry -----------------------------------------------------------

    fn box_capacity(&self, id: EntityId, b: usize) -> u64 {
        let (Some(info), Some((class, _))) = (self.ents.info(id), self.ents.locate(id)) else { return 0 };
        let plan = &self.protos.plans[info.proto.idx()][b];
        match class {
            // Their boxes are apart from the pipes, but for those that fluid passes
            // through: what they work from, and what a drill extracts until it
            // leaves, is in a stock of their own.
            Class::Crafter if !plan.through => self.opening_volume(&info, id, b),
            Class::Drill if !plan.takes => self.opening_volume(&info, id, b),
            _ => plan.capacity,
        }
    }

    /// An opening adds nothing to the pipe it is on, or the least a node can. But
    /// between two machines that touch there is nothing else to hold the fluid,
    /// and in the game a craft's worth is across within three ticks: so it holds
    /// that.
    fn opening_volume(&self, info: &EntityInfo, id: EntityId, b: usize) -> u64 {
        let mirrored = self.pipes.is_mirrored(id);
        let plan = &self.protos.plans[info.proto.idx()];
        let touches = plan[b].ports.iter().any(|p| {
            let near = self.facing(info.surface, self.point(info, mirrored, p), p.underground, id);
            let class = near.and_then(|n| self.ents.locate(n.0)).map(|c| c.0);
            matches!(class, Some(Class::Crafter | Class::Drill))
        });
        if !touches {
            return 1;
        }
        let Some((Class::Crafter, i)) = self.ents.locate(id) else { return tune::PORT_VOLUME };
        let recipe = self.crafter_recipe(i);
        let Some(r) = self.protos.recipes.get(recipe.idx()) else { return tune::PORT_VOLUME };
        let craft = match self.protos.crafter_box(plan, recipe, b) {
            Some((true, k)) => r.fluids_out[k].amount,
            Some((false, k)) => r.fluids_in[k].amount,
            None => 0,
        };
        craft.max(tune::PORT_VOLUME)
    }

    /// Volume of the box that takes a crafter's `k`-th fluid product, or of all
    /// that do.
    pub(crate) fn crafter_output_volume(&self, i: usize, k: usize) -> u64 {
        let info = self.ents.info(self.crafters.hot[i].id).expect("row without entity");
        let (plan, recipe) = (&self.protos.plans[info.proto.idx()], self.crafter_recipe(i));
        self.protos.recipe_boxes(plan, recipe, true, k).map(|b| plan[b].capacity).sum()
    }

    /// Whether the box of a crafter's `k`-th fluid product, or ingredient, is a
    /// piece of the pipe it is on.
    pub(crate) fn box_is_pipe(&self, id: EntityId, recipe: RecipeId, output: bool, k: usize) -> bool {
        let Some(info) = self.ents.info(id) else { return false };
        let plan = &self.protos.plans[info.proto.idx()];
        self.protos.recipe_box(plan, recipe, output, k).is_some_and(|b| plan[b].through)
    }

    /// The taps of the openings that a crafter's `k`-th fluid, ingredients before
    /// products, has beside its first, if they lead to pipes of their own.
    pub(crate) fn box_twins(&self, id: EntityId, recipe: RecipeId, k: usize) -> Vec<TapId> {
        let (Some(info), Some(run), Some(r)) = (self.ents.info(id), self.pipes.run(id), self.protos.recipes.get(recipe.idx())) else {
            return vec![];
        };
        let plan = &self.protos.plans[info.proto.idx()];
        let (output, k) = k.checked_sub(r.fluids_in.len()).map_or((false, k), |k| (true, k));
        let boxes = self.protos.recipe_boxes(plan, recipe, output, k).skip(1).filter(|&b| !plan[b].through);
        boxes.map(|b| TapId(self.pipes.runs.data[run + plan.len() + b])).filter(|t| t.is_some()).collect()
    }

    fn point(&self, info: &EntityInfo, mirrored: bool, port: &PipePort) -> Point {
        let (mut p, mut d) = (port.pos, port.dir);
        if mirrored {
            (p.x, d) = (-p.x, Dir((16 - d.0) & 15));
        }
        let (p, r) = (turned(p, info.dir), self.rect(info));
        let at = Pos::new(r.x0 * FX + r.w * FX / 2 + p.x, r.y0 * FX + r.h * FX / 2 + p.y);
        (at.tile(), d.rotated(info.dir.0))
    }

    /// The box on a tile with a connection point looking in `dir`, and its reach.
    fn port_at(&self, s: SurfaceId, tile: (i32, i32), dir: Dir, buried: bool, skip: EntityId) -> Option<(EntityId, NodeId, u8)> {
        let e = self.surfaces[s.idx()].at(tile.0, tile.1);
        if e.is_none() || e == skip {
            return None;
        }
        self.pipes.run(e)?;
        let info = self.ents.info(e)?;
        let mirrored = self.pipes.is_mirrored(e);
        for (b, plan) in self.protos.plans[info.proto.idx()].iter().enumerate() {
            for port in plan.ports.iter().filter(|p| (p.underground > 0) == buried) {
                if self.point(info, mirrored, port) == (tile, dir) {
                    if let Some(n) = self.pipes.node(e, b) {
                        return Some((e, n, port.underground));
                    }
                }
            }
        }
        None
    }

    /// The box a connection point joins: next to it, or for a buried one the
    /// nearest that looks back, with the tile it is on.
    fn facing(&self, s: SurfaceId, (at, dir): Point, reach: u8, skip: EntityId) -> Option<(EntityId, NodeId, (i32, i32))> {
        let (dx, dy) = dir.step();
        for k in 1..=reach.max(1) as i32 {
            let tile = (at.0 + dx * k, at.1 + dy * k);
            if let Some((e, n, r)) = self.port_at(s, tile, dir.opposite(), reach > 0, skip) {
                return (reach == 0 || k <= r as i32).then_some((e, n, tile));
            }
            // Whatever lies behind another that looks the same way is its to join.
            if reach > 0 && self.port_at(s, tile, dir, true, skip).is_some() {
                return None;
            }
        }
        None
    }

    fn heat_facing(&self, s: SurfaceId, (at, dir): Point, skip: EntityId) -> Option<HeatId> {
        let (dx, dy) = dir.step();
        let tile = (at.0 + dx, at.1 + dy);
        let e = self.surfaces[s.idx()].at(tile.0, tile.1);
        if e.is_none() || e == skip {
            return None;
        }
        let (n, info) = (self.pipes.heat_node(e)?, self.ents.info(e)?);
        let h = self.protos.plumbing.heat.get(&info.proto)?;
        h.ports.iter().any(|p| self.point(info, false, p) == (tile, dir.opposite())).then_some(n)
    }

    /// What an offshore pump standing here draws.
    fn intake_fluid(&self, info: &EntityInfo) -> FluidId {
        let plan = &self.protos.plans[info.proto.idx()];
        if let Some(f) = plan.iter().map(|b| b.filter).find(|f| f.is_some()) {
            return f;
        }
        let from = self.protos.plumbing.intakes.get(&info.proto).copied().unwrap_or(tune::OFFSHORE_INTAKE);
        let d = turned(from, info.dir);
        let (x, y) = Pos::new(info.pos.x + d.x, info.pos.y + d.y).tile();
        let tile = self.surfaces[info.surface.idx()].tile(x, y);
        self.protos.plumbing.tile_fluids.get(&tile).copied().unwrap_or_default()
    }

    /// The filter of box `b`, or `None` if it is not in use.
    fn box_filter(&self, info: &EntityInfo, b: usize, recipe: RecipeId, drawn: FluidId) -> Option<FluidId> {
        let plan = &self.protos.plans[info.proto.idx()];
        match &self.protos.entities[info.proto.idx()].data {
            EntityData::Crafter { .. } => self.protos.crafter_fluid(plan, recipe, b),
            EntityData::Pump { .. } if !plan.iter().any(|b| b.takes) => Some(drawn),
            _ => Some(plan[b].filter),
        }
    }

    // --- building -----------------------------------------------------------

    /// Time a machine had for drawing or pouring during its last job. A round's
    /// is the least that is reckoned with.
    pub(crate) fn passage_time(length: u64) -> u64 {
        (length / CLOCK_ONE).clamp(tp_fluid::ROUND, 1 << 16)
    }

    /// Whether an entity can stand here without joining different fluids. Its
    /// own nodes, if it has any, must be lifted out first.
    pub(crate) fn pipes_fit(&self, info: &EntityInfo, mirrored: bool, recipe: RecipeId, id: EntityId) -> Result<(), Reject> {
        let plan = &self.protos.plans[info.proto.idx()];
        let hot = self.protos.plumbing.heat.contains_key(&info.proto);
        if (!plan.is_empty() || hot) && !info.dir.is_cardinal() {
            return Err(Reject::NotSupported);
        }
        let offshore = self.protos.draws_from_ground(info.proto);
        let drawn = if offshore { self.intake_fluid(info) } else { FluidId::NONE };
        if offshore && drawn.is_none() {
            return Err(Reject::Blocked);
        }
        for (b, p) in plan.iter().enumerate() {
            let Some(filter) = self.box_filter(info, b, recipe, drawn) else { continue };
            let near: Vec<NodeId> = p
                .ports
                .iter()
                .filter_map(|c| self.facing(info.surface, self.point(info, mirrored, c), c.underground, id))
                .map(|o| o.1)
                .collect();
            self.pipes.net.can_join(filter, &near).map_err(|_| Reject::FluidMix)?;
        }
        Ok(())
    }

    /// Make the nodes of an entity that stands in its place and join them to
    /// what is around. Joints between different fluids are left open and counted
    /// in `Pipes::left_open`; there are none if `pipes_fit` said yes.
    pub(crate) fn plumb(&mut self, id: EntityId) {
        let protos = self.protos.clone();
        let (Some(info), Some((class, row))) = (self.ents.info(id).copied(), self.ents.locate(id)) else { return };
        self.plumb_heat(id, &info, &protos);
        let plan = &protos.plans[info.proto.idx()];
        if plan.is_empty() {
            return;
        }
        let n = plan.len();
        let run = self.pipes.runs.alloc(2 * n as u32, NIL);
        *entry(&mut self.pipes.at, id.idx(), NIL) = run;
        let run = run as usize;
        let recipe = if class == Class::Crafter { self.crafter_recipe(row) } else { RecipeId::NONE };
        let drawn = if class == Class::Pump { self.pipes.pumps[row].filter } else { FluidId::NONE };
        let r = self.rect(&info);
        let limit = protos.plumbing.max_extent;
        let mirrored = self.pipes.is_mirrored(id);
        for (b, p) in plan.iter().enumerate() {
            let Some(filter) = self.box_filter(&info, b, recipe, drawn) else { continue };
            let node = self.pipes.net.add_node(NodeSpec {
                capacity: self.box_capacity(id, b),
                filter,
                tiles: [r.x0, r.y0, r.x0 + r.w, r.y0 + r.h],
                max_extent: if limit == 0 { u32::MAX } else { limit },
            });
            self.pipes.runs.data[run + b] = node.0;
            if class == Class::Crafter && p.through {
                // The openings of a fluid are one piece of pipe. Where nothing passes
                // through they are apart, and lead to the same stock: `crafter_stocks`.
                let first = protos.crafter_box(plan, recipe, b).and_then(|(out, k)| protos.recipe_box(plan, recipe, out, k));
                if let Some(twin) = first.filter(|&a| a < b).and_then(|a| self.pipes.node(id, a)) {
                    self.pipes.net.connect(node, twin).expect("the same fluid");
                }
            }
            for port in &p.ports {
                let at = self.point(&info, mirrored, port);
                let Some((other, there, tile)) = self.facing(info.surface, at, port.underground, id) else { continue };
                if port.underground > 0 {
                    // It may have come between two that were joined until now.
                    let back = (tile, at.1.opposite());
                    let reach = self.port_at(info.surface, tile, back.1, true, id).map_or(0, |p| p.2);
                    if let Some((_, far, _)) = self.facing(info.surface, back, reach, id) {
                        self.pipes.net.disconnect(there, far);
                    }
                }
                debug_assert!(other != id);
                use tp_fluid::ConnectError::*;
                match self.pipes.net.connect(node, there) {
                    Ok(()) | Err(AlreadyConnected | SameNode) => {}
                    Err(_) => self.pipes.left_open += 1,
                }
            }
            if matches!(class, Class::Crafter | Class::Boiler | Class::Generator | Class::Drill | Class::Turret | Class::Thruster) {
                self.pipes.runs.data[run + n + b] = self.pipes.net.add_tap(node, id.0).0;
            }
        }
        // --- rail ---
        if class == Class::Pump {
            self.pump_meets_wagons(id);
        }
        self.hand_out(id, class, row, plan, recipe);
        self.tank_watch(id);
    }

    // --- rail ---
    /// An entity's boxes that have a node, with the tile each open connection
    /// point of theirs looks at.
    pub(crate) fn open_points(&self, id: EntityId) -> Vec<(NodeId, (i32, i32))> {
        let Some(info) = self.ents.info(id) else { return vec![] };
        let mut out = vec![];
        for (b, plan) in self.protos.plans[info.proto.idx()].iter().enumerate() {
            let Some(node) = self.pipes.node(id, b) else { continue };
            for port in plan.ports.iter().filter(|p| p.underground == 0) {
                let ((x, y), dir) = self.point(info, self.pipes.is_mirrored(id), port);
                let (dx, dy) = dir.step();
                out.push((node, (x + dx, y + dy)));
            }
        }
        out
    }

    /// Give an entity's row its taps, or its pump or flow.
    fn hand_out(&mut self, id: EntityId, class: Class, row: usize, plan: &[NodePlan], recipe: RecipeId) {
        let Some(run) = self.pipes.run(id) else { return };
        let taps: Vec<TapId> = self.pipes.runs.data[run + plan.len()..run + 2 * plan.len()].iter().map(|&t| TapId(t)).collect();
        let first = |pick: fn(&NodePlan) -> bool| plan.iter().position(pick);
        let (into, out) = (first(|b| b.takes), first(|b| b.gives));
        let tap = |b: Option<usize>| b.map_or(TapId::NONE, |b| taps[b]);
        match class {
            Class::Crafter => {
                let protos = self.protos.clone();
                let boxes = |out: bool, n: usize| {
                    let (protos, taps) = (&protos, &taps);
                    (0..n).map(move |k| protos.recipe_box(plan, recipe, out, k).map_or(TapId::NONE, |b| taps[b]))
                };
                if let Some(r) = protos.recipes.get(recipe.idx()) {
                    let all: Vec<TapId> = boxes(false, r.fluids_in.len()).chain(boxes(true, r.fluids_out.len())).collect();
                    self.crafter_set_taps(row, &all);
                }
            }
            Class::Drill => {
                self.drills.cold[row].taps = [tap(into), tap(out)];
                self.drill_stocks(row);
            }
            Class::Boiler => (self.pipes.boilers[row].water, self.pipes.boilers[row].steam) = (tap(into), tap(out)),
            Class::Generator => self.pipes.generators[row].tap = tap(into),
            Class::Turret => self.turret_set_tap(row, tap(into)), // combat
            Class::Thruster => self.space.thrusters[row].taps = [taps[0], taps.get(1).copied().unwrap_or(TapId::NONE)], // space
            // Its circuit condition may forbid it to run.
            Class::Pump if self.circuit_enabled(id) => {
                let node = |b: Option<usize>| b.and_then(|b| self.pipes.node(id, b));
                let p = self.pipes.pumps[row];
                match (node(into), node(out)) {
                    (Some(a), Some(b)) => {
                        let spec = self.pump_spec(row);
                        self.pipes.pumps[row].link = self.pipes.net.add_pump(a, b, spec, id.0);
                    }
                    (None, Some(b)) if p.filter.is_some() => {
                        let temp = self.protos.default_temp(p.filter);
                        self.pipes.pumps[row].flow = self.pipes.net.add_source(b, p.filter, temp, p.rate, id.0);
                    }
                    _ => {}
                }
            }
            _ => {}
        }
        // Whatever it was waiting on is gone.
        self.ents.enqueue(id);
    }

    /// Take an entity's nodes out of the network, with their part of the
    /// contents. It still stands in its place.
    pub(crate) fn lift(&mut self, id: EntityId) -> Lifted {
        let mut out = Lifted { temp: self.lift_heat(id), ..Default::default() };
        let (Some(run), Some(info)) = (self.pipes.run(id), self.ents.info(id).copied()) else { return out };
        let protos = self.protos.clone();
        let plan = &protos.plans[info.proto.idx()];
        let mirrored = self.pipes.is_mirrored(id);
        if let Some((Class::Pump, i)) = self.ents.locate(id) {
            self.pump_halt(i);
        }
        for (b, p) in plan.iter().enumerate() {
            let tap = TapId(self.pipes.runs.data[run + plan.len() + b]);
            if tap.is_some() {
                self.pipes.net.remove_tap(tap);
            }
            let Some(node) = self.pipes.node(id, b) else { continue };
            let mut buried = vec![];
            for port in p.ports.iter().filter(|p| p.underground > 0) {
                let at = self.point(&info, mirrored, port);
                if let Some((_, n, tile)) = self.facing(info.surface, at, port.underground, id) {
                    buried.push((n, tile, at.1.opposite()));
                }
            }
            out.boxes.push((b, self.pipes.net.remove_node(node)));
            self.pipes.runs.data[run + b] = NIL;
            // With it gone, the end it was joined to may reach the next one.
            for (near, tile, dir) in buried {
                let reach = self.port_at(info.surface, tile, dir, true, id).map_or(0, |p| p.2);
                let Some((_, far, at)) = self.facing(info.surface, (tile, dir), reach, id) else { continue };
                let back = self.facing(info.surface, (at, dir.opposite()), reach, id);
                if back.is_some_and(|b| b.1 == near) {
                    // Different fluids stay apart.
                    let _ = self.pipes.net.connect(near, far);
                }
            }
        }
        self.pipes.runs.free(run as u32, 2 * plan.len() as u32);
        self.pipes.at[id.idx()] = NIL;
        out
    }

    /// Put back what `lift` took out, as far as it fits.
    pub(crate) fn refill(&mut self, id: EntityId, held: &Lifted) {
        for (b, p) in &held.boxes {
            self.pour_into_box(id, *b, p.fluid, p.amount, p.temp);
        }
        if let (Some(t), Some(n)) = (held.temp, self.pipes.heat_node(id)) {
            self.pipes.heat.set_temp(n, t);
        }
    }

    pub(crate) fn pour_into_box(&mut self, id: EntityId, b: usize, fluid: FluidId, amount: u64, temp: i32) -> u64 {
        let Some(node) = self.pipes.node(id, b).filter(|_| amount > 0) else { return 0 };
        let tap = self.pipes.net.add_tap(node, id.0);
        let n = Fluids::put(&mut self.pipes.net, tap, fluid, amount, temp);
        self.pipes.net.remove_tap(tap);
        n
    }

    /// Take from whatever a box is joined to. For tests.
    pub(crate) fn drain_box(&mut self, id: EntityId, b: usize, amount: u64) -> u64 {
        let Some(node) = self.pipes.node(id, b) else { return 0 };
        let tap = self.pipes.net.add_tap(node, id.0);
        let got = self.pipes.net.take(tap, amount).amount;
        self.pipes.net.remove_tap(tap);
        got
    }

    /// Throw away what a box holds: its part of what is joined to it, or all of
    /// that, and what a machine keeps behind it. It counts as neither made nor used.
    pub(crate) fn flush(&mut self, id: EntityId, slot: u8, all: bool) -> Result<(), Reject> {
        let (class, i) = self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        // --- rail ---
        if class == Class::Stock {
            return self.wagon_flush(i, slot, all);
        }
        let boxes = match slot {
            ANY_BOX => 0..self.fluid_boxes(id),
            b => b as usize..(b as usize + 1).min(self.fluid_boxes(id)),
        };
        let mut found = false;
        for b in boxes {
            // One its recipe does not use has no node.
            let Some(node) = self.pipes.node(id, b) else { continue };
            found = true;
            self.pipes.net.flush(node, all);
            match class {
                Class::Crafter => self.crafter_flush(i, b),
                Class::Drill => self.drill_flush(i, b),
                _ => {}
            }
        }
        if found { Ok(()) } else { Err(Reject::NotSupported) }
    }
    fn crafter_flush(&mut self, i: usize, b: usize) {
        let (id, protos) = (self.crafters.hot[i].id, self.protos.clone());
        let Some(info) = self.ents.info(id) else { return };
        let (plan, recipe) = (&protos.plans[info.proto.idx()], self.crafter_recipe(i));
        let (Some(r), Some((output, k))) = (protos.recipes.get(recipe.idx()), protos.crafter_box(plan, recipe, b)) else { return };
        let (from, n) = self.crafter_tanks(i);
        let k = if output { r.fluids_in.len() + k } else { k };
        let had = std::mem::take(&mut self.fluids.data[from + k]);
        self.flow_anew(id, TapId(self.fluids.data[from + n + k] as u32), output, had);
        // As when its products leave: arms may wait for that.
        let output = self.crafters.hot[i].output;
        self.inv.wake_remove(&mut self.ents, output);
    }
    fn drill_flush(&mut self, i: usize, b: usize) {
        let id = self.drills.hot[i].id;
        let Some(info) = self.ents.info(id) else { return };
        let gives = !self.protos.plans[info.proto.idx()][b].takes;
        let c = &mut self.drills.cold[i];
        let (tap, had) = (c.taps[gives as usize], std::mem::take(&mut c.tank[gives as usize]));
        self.flow_anew(id, tap, gives, had);
    }
    /// `had` is gone from a machine's own stock. While it has a part in the rounds of
    /// a pipe, it lacks so much more there, or has nothing left to be rid of; and
    /// whatever else it waits for, it looks again.
    fn flow_anew(&mut self, id: EntityId, tap: TapId, gives: bool, had: u64) {
        if gives && tap.is_some() {
            let all: Vec<TapId> = std::iter::once(tap).chain(self.pipes.net.others(tap)).collect();
            all.into_iter().for_each(|t| self.pipes.net.cancel_wait(t));
        } else {
            self.pipes.net.need_more(tap, had);
        }
        self.ents.enqueue(id);
    }

    /// Fill in the whole segment a box is part of.
    pub(crate) fn fill_segment(&mut self, id: EntityId, b: usize, fluid: FluidId, amount: u64, temp: i32) -> bool {
        let Some(node) = (b < self.fluid_boxes(id)).then(|| self.pipes.node(id, b)).flatten() else { return false };
        let seg = self.pipes.net.segment(node);
        self.pipes.net.set_contents(seg, fluid, amount, temp)
    }

    /// Add to one box: a crafter's stock, or whatever else it is joined to.
    pub(crate) fn fill_box(&mut self, id: EntityId, b: usize, fluid: FluidId, amount: u64, temp: i32) -> bool {
        let (Some((class, i)), Some(info)) = (self.ents.locate(id), self.ents.info(id).copied()) else { return false };
        if b >= self.fluid_boxes(id) {
            return false;
        }
        match class {
            Class::Crafter => {
                let protos = self.protos.clone();
                let (plan, recipe) = (&protos.plans[info.proto.idx()], self.crafter_recipe(i));
                let Some(r) = protos.recipes.get(recipe.idx()) else { return false };
                let ins = (0..r.fluids_in.len()).map(|k| (r.fluids_in[k].fluid, protos.recipe_box(plan, recipe, false, k)));
                let outs = (0..r.fluids_out.len()).map(|k| (r.fluids_out[k].fluid, protos.recipe_box(plan, recipe, true, k)));
                let Some(k) = ins.chain(outs).position(|x| x == (fluid, Some(b))) else { return amount == 0 };
                let at = self.crafter_tanks(i).0 + k;
                self.fluids.data[at] = amount;
            }
            Class::Drill => {
                let gives = !self.protos.plans[info.proto.idx()][b].takes;
                self.drills.cold[i].tank[gives as usize] = amount;
            }
            // A pump's one box is two here.
            Class::Pump if self.fluid_boxes(id) == 2 && b == 0 => {
                let n = self.pour_into_box(id, 1, fluid, amount / 2, temp);
                self.pour_into_box(id, 0, fluid, amount - n, temp);
            }
            _ => {
                self.pour_into_box(id, b, fluid, amount, temp);
            }
        }
        true
    }

    /// Lift an entity out to change it, if `new` fits in its place; otherwise
    /// put it back. Callers change it, then call `replumb`.
    pub(crate) fn lift_for(&mut self, id: EntityId, new: &EntityInfo, mirrored: bool, recipe: RecipeId) -> Result<Lifted, Reject> {
        let held = self.lift(id);
        if let Err(why) = self.pipes_fit(new, mirrored, recipe, id) {
            self.replumb(id, &held);
            return Err(why);
        }
        Ok(held)
    }
    pub(crate) fn replumb(&mut self, id: EntityId, held: &Lifted) {
        self.plumb(id);
        self.refill(id, held);
    }

    /// For worlds before `form::FLUIDS`, in which no box of a crafter was a piece of
    /// its pipe, and the openings that are over belonged to nobody, or joined their
    /// pipes: takes the boxes of all machines out for which that makes a difference
    /// and puts them back as they are now. All at once, for an opening that is not
    /// yet as it should be would stay apart from the next one's. What
    /// was in them goes where the same fluid is, and what finds no room in a pipe
    /// stays in the machine, which uses it up or gives it away first.
    pub(crate) fn join_pipes_anew(&mut self) {
        let protos = self.protos.clone();
        let other = |&i: &usize| {
            let (id, r) = (self.crafters.hot[i].id, self.crafter_recipe(i));
            let Some(info) = self.ents.info(id).filter(|_| self.pipes.run(id).is_some()) else { return false };
            let (plan, Some(p)) = (&protos.plans[info.proto.idx()], protos.recipes.get(r.idx())) else { return false };
            let spare = |out: bool, fluids: usize| {
                let side = plan.iter().filter(|b| if out { b.gives } else { b.takes }).count();
                fluids > 0 && protos.openings_of(r, out, 0, side).len() > 1
            };
            plan.iter().any(|b| b.through) || spare(false, p.fluids_in.len()) || spare(true, p.fluids_out.len())
        };
        let mut all: Vec<EntityId> = (0..self.crafters.hot.len()).filter(other).map(|i| self.crafters.hot[i].id).collect();
        all.sort_unstable();
        let held: Vec<Lifted> = all.iter().map(|&id| self.lift(id)).collect();
        all.iter().for_each(|&id| self.plumb(id));
        for (&id, held) in all.iter().zip(&held) {
            let i = self.crafter_row(id).expect("listed above");
            let (from, n) = self.crafter_tanks(i);
            let (mut fluids, mut first_out) = (vec![], 0);
            if let Some(r) = protos.recipes.get(self.crafter_recipe(i).idx()) {
                first_out = r.fluids_in.len();
                fluids.extend(r.fluids_in.iter().map(|f| (f.fluid, 0)).chain(r.fluids_out.iter().map(|f| (f.fluid, protos.product_temp(f)))));
            }
            let tap = |w: &World, k: usize| TapId(w.fluids.data[from + n + k] as u32);
            for p in held.boxes.iter().map(|b| b.1).filter(|p| p.amount > 0) {
                let Some(k) = fluids.iter().position(|f| f.0 == p.fluid) else {
                    debug_assert!(false, "a box held what the recipe has not");
                    continue;
                };
                let to = tap(self, k);
                let went = if to.is_some() { Fluids::put(&mut self.pipes.net, to, p.fluid, p.amount, p.temp) } else { 0 };
                self.fluids.data[from + k] += p.amount - went;
            }
            for (k, &(fluid, temp)) in fluids.iter().enumerate().skip(first_out) {
                let to = tap(self, k);
                if self.pipes.net.is_pipe(to) {
                    let have = self.fluids.data[from + k];
                    self.fluids.data[from + k] -= Fluids::put(&mut self.pipes.net, to, fluid, have, temp);
                }
            }
        }
    }

    /// Whether anything about an entity has to do with fluid or heat.
    pub(crate) fn has_ports(&self, proto: EntityProtoId) -> bool {
        !self.protos.plans[proto.idx()].is_empty() || self.protos.plumbing.heat.contains_key(&proto)
    }

    /// Refuse a recipe whose fluids are not those in the pipes at its boxes.
    pub(crate) fn recipe_fits(&mut self, id: EntityId, recipe: RecipeId) -> Result<(), Reject> {
        let Some(info) = self.ents.info(id).copied().filter(|i| self.has_ports(i.proto)) else { return Ok(()) };
        let held = self.lift_for(id, &info, self.pipes.is_mirrored(id), recipe)?;
        self.replumb(id, &held);
        Ok(())
    }

    /// Mirror a machine with fluid boxes. `None` if it is something else.
    pub(crate) fn mirror(&mut self, id: EntityId) -> Option<Result<(), Reject>> {
        let info = *self.ents.info(id)?;
        let (class, row) = self.ents.locate(id)?;
        if self.protos.plans[info.proto.idx()].is_empty() {
            return None;
        }
        let recipe = if class == Class::Crafter { self.crafter_recipe(row) } else { RecipeId::NONE };
        let to = !self.pipes.is_mirrored(id);
        let around = self.masks_around(info.surface, self.rect(&info));
        Some(self.lift_for(id, &info, to, recipe).map(|held| {
            self.pipes.set_mirrored(id, to);
            self.replumb(id, &held);
            self.changed(id);
            self.masks_changed(around, id);
        }))
    }
    pub(crate) fn set_mirrored(&mut self, id: EntityId, on: bool) {
        self.pipes.set_mirrored(id, on);
    }

    // --- heat ---------------------------------------------------------------

    fn plumb_heat(&mut self, id: EntityId, info: &EntityInfo, protos: &Prototypes) {
        let Some(h) = protos.plumbing.heat.get(&info.proto) else { return };
        let up = |t: f64| centi(t).max(0) as u32;
        let node = self.pipes.heat.add_node(
            HeatSpec {
                per_degree: h.per_degree,
                max_temp: up(h.max_temp),
                conductance: h.max_transfer / tune::HEAT_FULL_GRADIENT,
                max_transfer: h.max_transfer,
                min_gradient: up(h.min_gradient),
            },
            tune::AMBIENT_TEMP,
        );
        *entry(&mut self.pipes.heat_at, id.idx(), NIL) = node.0;
        *entry(&mut self.pipes.heat_owner, node.idx(), EntityId::NONE) = id;
        for port in &h.ports {
            let at = self.point(info, false, port);
            if let Some(other) = self.heat_facing(info.surface, at, id) {
                self.pipes.heat.connect(node, other);
            }
        }
        match self.ents.locate(id) {
            Some((Class::Boiler, i)) => self.pipes.boilers[i].heat = node,
            Some((Class::Reactor, _)) => self.reactors_around(id, EntityId::NONE),
            _ => {}
        }
        self.ents.enqueue(id);
    }

    fn lift_heat(&mut self, id: EntityId) -> Option<u32> {
        let n = self.pipes.heat_node(id)?;
        let temp = self.pipes.heat.temp(n);
        self.pipes.heat.remove_node(n);
        self.pipes.heat_at[id.idx()] = NIL;
        self.pipes.heat_owner[n.idx()] = EntityId::NONE;
        if let Some((Class::Reactor, _)) = self.ents.locate(id) {
            self.reactors_around(id, id);
        }
        Some(temp)
    }

    // --- rows -----------------------------------------------------------------

    /// Make the row of a class kept in [`Pipes`].
    pub(crate) fn fluid_insert(&mut self, class: Class, info: EntityInfo) -> EntityId {
        let protos = self.protos.clone();
        let quality = &protos.qualities[info.quality.idx()];
        let index = match class {
            Class::Pump => self.pipes.pumps.len(),
            Class::Boiler => self.pipes.boilers.len(),
            Class::Generator => self.pipes.generators.len(),
            Class::Reactor => self.pipes.reactors.len(),
            _ => self.pipes.pipes.len(),
        };
        let id = self.ents.add(info, class, index as u32);
        match (class, &protos.entities[info.proto.idx()].data) {
            (Class::Pump, EntityData::Pump { rate, usage, source }) => {
                let electric = source.kind == source::ELECTRIC;
                let offshore = protos.draws_from_ground(info.proto);
                self.pipes.pumps.push(PumpRow {
                    id,
                    clock: ClockId::WORLD,
                    draw_working: if electric { usage + source.drain } else { 0 },
                    draw_idle: if electric { source.drain } else { 0 },
                    rate: if tune::QUALITY_SCALES_PUMPS { by_quality(*rate, quality) } else { *rate },
                    filter: if offshore { self.intake_fluid(&info) } else { FluidId::NONE },
                    link: PumpId::NONE,
                    flow: FlowId::NONE,
                    working: false,
                });
            }
            (Class::Boiler, d) => self.boiler_insert(id, &info, d),
            (Class::Generator, d) => self.generator_insert(id, &info, d),
            (Class::Reactor, d) => self.reactor_insert(id, &info, d),
            _ => self.pipes.pipes.push(InertRow { id }),
        }
        // Not every one has boxes for `plumb` to queue it for.
        self.ents.enqueue(id);
        id
    }

    /// Free the row, handing fuel and ash to `player`. Its nodes are out already.
    pub(crate) fn fluid_remove(&mut self, class: Class, i: usize, player: PlayerId) {
        if let Some(f) = self.fire_of(class, i).copied() {
            for inv in [f.fuel, f.burnt] {
                self.give_all(inv, player);
                self.inv.release(&mut self.ents, inv);
            }
        }
        macro_rules! drop_row { ($rows:ident) => {{
            self.pipes.$rows.swap_remove(i);
            if let Some(m) = self.pipes.$rows.get(i) {
                self.ents.moved(m.id, i as u32);
            }
        }} }
        match class {
            Class::Pump => drop_row!(pumps),
            Class::Boiler => drop_row!(boilers),
            Class::Generator => drop_row!(generators),
            Class::Reactor => drop_row!(reactors),
            _ => drop_row!(pipes),
        }
    }

    pub(crate) fn fluid_wake(&mut self, class: Class, i: usize) {
        match class {
            Class::Boiler if !self.pipes.boilers[i].on => {
                self.pipes.boilers[i].on = true;
                self.pipes.boilers_on.push(self.pipes.boilers[i].id);
                self.boiler_peers(i); // world-fix
            }
            Class::Generator if !self.pipes.generators[i].on => {
                self.pipes.generators[i].on = true;
                self.pipes.generators_on.push(self.pipes.generators[i].id);
            }
            Class::Reactor => self.reactor_wake(i),
            _ => {}
        }
    }

    // --- pumps ------------------------------------------------------------------

    /// At a pipe its own box limits what passes, as a machine's does; a wagon it
    /// empties and fills at full rate.
    fn pump_spec(&self, i: usize) -> PumpSpec {
        let p = &self.pipes.pumps[i];
        let mut sizes = [0; 2];
        for (size, b) in sizes.iter_mut().zip(self.pump_ends(p.id)) {
            // Each end is half of the box.
            *size = b.filter(|&(_, wagon)| !wagon).map_or(0, |(half, _)| 2 * half);
        }
        PumpSpec { rate: p.rate, filter: p.filter, sizes }
    }
    /// Size of the end a pump draws from and of the one it fills, and whether a
    /// wagon stands there.
    fn pump_ends(&self, id: EntityId) -> [Option<(u64, bool)>; 2] {
        let Some(info) = self.ents.info(id) else { return [None; 2] };
        let plan = &self.protos.plans[info.proto.idx()];
        let wagon = |b: usize| {
            let node = self.pipes.node(id, b);
            self.open_points(id).iter().any(|&(n, tile)| Some(n) == node && self.wagon_at(info.surface.idx(), tile).is_some())
        };
        let end = |pick: fn(&NodePlan) -> bool| plan.iter().position(pick).map(|b| (plan[b].capacity, wagon(b)));
        [end(|b| b.takes), end(|b| b.gives)]
    }
    /// A wagon has come to it.
    pub(crate) fn pump_ends_changed(&mut self, id: EntityId) {
        let Some((Class::Pump, i)) = self.ents.locate(id) else { return };
        let link = self.pipes.pumps[i].link;
        if link.is_some() {
            let spec = self.pump_spec(i);
            self.pipes.net.set_pump(link, spec);
        }
    }
    pub(crate) fn pump_draw(&self, i: usize) -> u64 {
        let p = &self.pipes.pumps[i];
        if p.working { p.draw_working } else { p.draw_idle }
    }
    /// Take a pump's link or flow out of the network.
    fn pump_halt(&mut self, i: usize) {
        let p = &mut self.pipes.pumps[i];
        let (link, flow) = (std::mem::take(&mut p.link), std::mem::take(&mut p.flow));
        if link.is_some() {
            self.pipes.net.remove_pump(link);
        }
        if flow.is_some() {
            self.pipes.net.remove_flow(flow);
        }
        self.pump_working(i, false);
    }
    /// Its circuit condition starts or stops a pump. A stopped one has no link,
    /// so it costs nothing.
    pub(crate) fn pump_run(&mut self, i: usize, on: bool) {
        self.pump_halt(i);
        let id = self.pipes.pumps[i].id;
        let protos = self.protos.clone();
        if let (true, Some(info)) = (on, self.ents.info(id).copied()) {
            self.hand_out(id, Class::Pump, i, &protos.plans[info.proto.idx()], RecipeId::NONE);
        }
    }

    // --- tanks on wires ---------------------------------------------------------

    /// What a tank's signals say: its own part of the segment, rounded down, as
    /// the exports show.
    fn tank_level(&mut self, id: EntityId) {
        if self.wagon_level(id) {
            return; // --- rail ---
        }
        if let Some(node) = self.pipes.node(id, 0) {
            let s = self.pipes.net.info(self.pipes.net.segment(node));
            let amount = (self.pipes.net.node_amount(node) / FLUID_ONE).min(i32::MAX as u64) as i32;
            let fluid = if s.amount > 0 { s.fluid } else { FluidId::NONE };
            self.set_tank_reading(id, fluid, amount, s.temp.div_euclid(DEGREE));
        }
    }
    /// Follow a tank's level if its circuit settings read it, else stop.
    pub(crate) fn tank_watch(&mut self, id: EntityId) {
        let Some((Class::Pipe, _)) = self.ents.locate(id) else { return };
        let Some(node) = (self.fluid_boxes(id) > 0).then(|| self.pipes.node(id, 0)).flatten() else { return };
        let read = self.control(id).is_some_and(|c| c.reads & (read::CONTENTS | read::TEMPERATURE) != 0);
        self.pipes.net.watch(node, read.then_some(id.0));
        if read {
            self.tank_level(id);
        }
    }

    fn pump_working(&mut self, i: usize, on: bool) {
        if self.pipes.pumps[i].working != on {
            self.pipes.pumps[i].working = on;
            let draw = self.pump_draw(i);
            self.grid.set_draw(self.pipes.pumps[i].id, draw);
        }
    }
    /// Part of its full rate a pump moved, in 1/65536.
    pub(crate) fn pump_level(&self, i: usize, moved: u64) -> u32 {
        (moved as u128 * 65536 / self.pipes.pumps[i].rate.max(1) as u128).min(65536) as u32
    }
    /// The one fluid a pump may move, or `NONE` for any. False for others.
    pub(crate) fn pump_set_filter(&mut self, id: EntityId, fluid: FluidId) -> bool {
        let Some((Class::Pump, i)) = self.ents.locate(id) else { return false };
        let known = fluid.is_none() || fluid.idx() < self.protos.fluids.len();
        if self.fluid_boxes(id) != 2 || !known {
            return false;
        }
        self.pipes.pumps[i].filter = fluid;
        self.pump_ends_changed(id);
        true
    }
    /// What an offshore pump draws, whatever it stands on. For importing.
    pub(crate) fn pump_set_source(&mut self, id: EntityId, fluid: FluidId) -> bool {
        let Some((Class::Pump, i)) = self.ents.locate(id) else { return false };
        if self.fluid_boxes(id) != 1 || fluid.idx() >= self.protos.fluids.len() {
            return false;
        }
        if self.pipes.pumps[i].filter != fluid {
            self.lift(id);
            self.pipes.pumps[i].filter = fluid;
            self.plumb(id);
        }
        true
    }

    // --- the stage --------------------------------------------------------------

    /// Heat spreads, boilers fill, sources and pumps run, then generators use up
    /// what they gave this tick and say what they can give in the next. All that
    /// was woken since the last stage runs in the next tick.
    pub(crate) fn stage_fluids(&mut self) {
        self.pipes.heat.tick();
        self.run_boilers();
        let World { pipes, ents, clocks, .. } = self;
        let Pipes { net, pumps, .. } = pipes;
        net.tick(|token| match ents.locate(EntityId(token)) {
            Some((Class::Pump, i)) => clocks.step(pumps[i].clock),
            _ => 0,
        });
        for k in 0..self.pipes.net.pump_changes().len() {
            let (token, on) = self.pipes.net.pump_changes()[k];
            if let Some((Class::Pump, i)) = self.ents.locate(EntityId(token)) {
                self.pump_working(i, on);
            }
        }
        self.count_drawn();
        self.run_generators();
        self.fluids_shared();
        let mut levels = std::mem::take(&mut self.pipes.levels);
        self.pipes.net.drain_changed(|t| levels.push(EntityId(t)));
        levels.drain(..).for_each(|id| self.tank_level(id));
        self.pipes.levels = levels;
        let World { pipes, ents, .. } = self;
        pipes.net.drain_woken().for_each(|t| ents.enqueue(EntityId(t)));
        let owner = &pipes.heat_owner;
        pipes.heat.drain_warm().for_each(|n| ents.enqueue(owner[n as usize]));
    }

    /// What offshore pumps drew counts as made, as in the game. Only the ones
    /// that ran report.
    fn count_drawn(&mut self) {
        for k in 0..self.pipes.net.flow_reports().len() {
            let r = self.pipes.net.flow_reports()[k];
            let id = EntityId(r.token);
            if r.moved.amount == 0 || !matches!(self.ents.locate(id), Some((Class::Pump, _))) {
                continue;
            }
            let info = self.ents.info(id).expect("a pump that runs");
            let (surface, force) = (info.surface, info.force);
            let row = self.stats.row(surface, force);
            self.stats.add(row, Count::FluidMade, r.moved.fluid.idx(), r.moved.amount);
        }
    }

    /// The rounds of the pipes that are short of fluid or room.
    fn fluids_shared(&mut self) {
        self.pipes.net.share(self.now);
        for k in 0..self.pipes.net.given().len() {
            let g = self.pipes.net.given()[k];
            match self.ents.locate(EntityId(g.token)) {
                Some((Class::Crafter, i)) => self.crafter_given(i, g),
                Some((Class::Drill, i)) => self.drill_given(i, g),
                _ => debug_assert!(false, "nobody else has a stock"),
            }
        }
    }

    /// What is behind every tap, once a world is loaded: none of it is saved.
    pub(crate) fn restock(&mut self) {
        (0..self.crafters.hot.len()).for_each(|i| self.crafter_stocks(i));
        (0..self.drills.hot.len()).for_each(|i| self.drill_stocks(i));
    }

    /// Where a machine is and how big, for the rule on neighbouring reactors.
    pub(crate) fn rect_of(&self, id: EntityId) -> Option<TileRect> {
        self.ents.info(id).map(|i| self.rect(i))
    }
}
