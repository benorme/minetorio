//! Building a world in a given state, for importing. Everything goes through
//! the code that player actions use; [`WorldBuilder`] then puts saved state on
//! top, so the first tick finds a world like any other.
//!
//! Order of calls: surfaces with tiles and ore, forces, then entities (poles
//! and machines in any order), then their state. `finish` does the rest.

// --- circuits ---
mod circuits;

use crate::action::{InvRole, Reject};
use crate::entity::{Class, EntityInfo};
use crate::force::Force;
use crate::inventory::Slot;
use crate::job::ClockId;
use crate::proto::*;
use crate::stats::Count;
use crate::surface::{Day, Surface};
use crate::world::World;
use std::sync::Arc;
use tp_base::*;
use tp_belt::{Payload, SplitterConfig};

/// Saved state of a crafting machine besides its inventories.
#[derive(Clone, Copy, Debug, Default)]
pub struct CraftProgress {
    /// Finished part (0..1) of the craft under way, whose ingredients are used
    /// up already; `None` if it is not crafting.
    pub done: Option<f64>,
    /// Towards the next bonus cycle, basis points.
    pub bonus: u32,
    pub cycles: u32,
    /// It knows already what is in front of its outlet, see `crafter::outlet`.
    pub looked: bool,
}

/// Saved state of an arm.
#[derive(Clone, Copy, Debug)]
pub struct ArmSetup {
    /// Pickup and drop points relative to the base, if not the prototype's.
    pub aim: Option<(Pos, Pos)>,
    pub held: ItemStack,
    /// The hand, relative to the base. `None`: at the end of its swing.
    pub hand: Option<Pos>,
    /// Hand size limit, zero for none.
    pub limit: u8,
    pub leave_listed: bool,
    /// It filters even if nothing is listed, and then moves nothing.
    pub filtering: bool,
    /// Lanes it may take from, bit per lane; zero for both.
    pub lanes: u8,
}
impl Default for ArmSetup {
    fn default() -> Self {
        ArmSetup { aim: None, held: ItemStack::EMPTY, hand: None, limit: 0, leave_listed: false, filtering: false, lanes: 0 }
    }
}

pub struct WorldBuilder {
    pub(crate) w: World,
    /// Robots, for `finish_robots`.
    pub(crate) robots: crate::robot_build::Pending,
    pub(crate) trains: Vec<crate::rail_build::Restore>, // --- rail ---
    pub(crate) space: crate::space_build::Pending, // --- space ---
    auto_wires: bool,
    lens: Vec<(EntityId, u8, u16)>,
    links: Vec<((EntityId, u8), Option<(EntityId, u8, u16)>)>,
    items: Vec<(EntityId, u8, u16, ItemStack)>,
    splitters: Vec<(EntityId, SplitterConfig)>,
    arms: Vec<(EntityId, ItemStack, Option<Pos>)>,
    crafts: Vec<(EntityId, CraftProgress)>,
    drills: Vec<(EntityId, f64, u32, Option<Pos>)>,
    charges: Vec<(EntityId, u64)>,
    // --- circuits ---
    running: Vec<(EntityId, bool)>,
    // --- fluids ---
    segments: Vec<(EntityId, usize, FluidId, u64, i32)>,
    parts: Vec<(EntityId, usize, FluidId, u64, i32)>,
    fires: Vec<(EntityId, ItemStack, u64)>,
    /// References that named no entity or line of the right kind.
    pub ignored: u32,
}

impl WorldBuilder {
    pub fn new(protos: Arc<Prototypes>, seed: u64) -> WorldBuilder {
        WorldBuilder {
            w: World::new(protos, seed),
            robots: Default::default(),
            trains: vec![],
            space: Default::default(),
            auto_wires: false,
            lens: vec![],
            links: vec![],
            items: vec![],
            splitters: vec![],
            arms: vec![],
            crafts: vec![],
            drills: vec![],
            charges: vec![],
            running: vec![],
            segments: vec![],
            parts: vec![],
            fires: vec![],
            ignored: 0,
        }
    }
    pub fn protos(&self) -> &Arc<Prototypes> {
        self.w.protos()
    }
    pub(crate) fn count(&mut self, ok: bool) {
        self.ignored += !ok as u32;
    }

    // --- ground -----------------------------------------------------------

    pub fn surface(&mut self, name: &str, spawn: Pos, day: Day) -> SurfaceId {
        let mut s = Surface::default();
        (s.name, s.spawn, s.day) = (name.into(), spawn, day);
        self.w.add_surface(s)
    }
    /// How old the world is and what it has made and used so far: the statistics add it to
    /// what they count from here on. Items by [`ItemId`], fluids in 1/65536 unit.
    pub fn counted_before(&mut self, age: Tick, rows: &[(SurfaceId, ForceId, Count, usize, u64)]) {
        let (n, plain) = (self.protos().qualities.len().max(1), self.protos().plain().idx());
        let of_items = |c: Count| matches!(c, Count::Made | Count::Used);
        let key = |c: Count, k: usize| if of_items(c) { k * n + plain } else { k };
        self.w.stats.set_before(age, rows.iter().map(|&(s, f, c, k, amount)| (s, f, c, key(c, k), amount)));
    }
    /// Let electric machines on a surface run without a network.
    pub fn free_power(&mut self, s: SurfaceId) {
        self.w.surfaces[s.idx()].free_power = true;
    }
    /// Nothing that stands on a surface pollutes it. Call it first.
    pub fn no_pollution(&mut self, s: SurfaceId) {
        self.w.surfaces[s.idx()].clean = true;
    }
    /// Put all machines and sources of a surface on one network, as on a surface
    /// that is its own grid. Call it once everything stands.
    pub fn shared_grid(&mut self, s: SurfaceId) {
        self.w.share_grid(s);
    }
    /// All 1024 tiles of a chunk, row by row.
    pub fn tiles(&mut self, s: SurfaceId, cx: i32, cy: i32, tiles: &[TileId]) {
        self.w.surfaces[s.idx()].set_tiles(cx, cy, tiles);
        self.w.survey(s, cx, cy); // combat
    }
    /// What lies under tiles that were laid, by their index in the chunk. After [`Self::tiles`].
    pub fn under(&mut self, s: SurfaceId, cx: i32, cy: i32, under: &[(u16, crate::floors::Under)]) {
        for &(i, u) in under {
            self.w.surfaces[s.idx()].set_under(cx * CHUNK + i as i32 % CHUNK, cy * CHUNK + i as i32 / CHUNK, u);
        }
    }
    /// A force has seen a chunk.
    pub fn seen(&mut self, force: ForceId, s: SurfaceId, cx: i32, cy: i32) {
        self.w.seen.mark(force, s, (cx, cy), 0);
    }
    /// Items on the ground.
    pub fn lay(&mut self, s: SurfaceId, at: Pos, st: ItemStack) {
        self.w.ground_restore(s, at, st);
    }
    pub fn ore(&mut self, s: SurfaceId, x: i32, y: i32, kind: ResourceId, amount: u32) {
        self.ore_worn(s, x, y, kind, amount, amount);
    }
    /// Ore that has been mined; what an infinite one began with sets how far it
    /// can fall.
    pub fn ore_worn(&mut self, s: SurfaceId, x: i32, y: i32, kind: ResourceId, amount: u32, began: u32) {
        self.w.lay_ore(s, Pos::new(x, y), kind, amount, began);
    }

    // --- forces -------------------------------------------------------------

    /// Bonuses, levels, progress and current research, to be filled in.
    pub fn force(&mut self, f: ForceId) -> &mut Force {
        self.w.force_mut(f)
    }

    // --- entities -------------------------------------------------------------

    /// Wire each pole on placement as if a player had built it. Off by default:
    /// an export lists its wires.
    pub fn auto_wires(&mut self, on: bool) {
        self.auto_wires = on;
    }

    /// Place an entity. The ground is not checked; another solid entity in the
    /// way of a solid one is an error.
    pub fn entity(&mut self, info: EntityInfo) -> Result<EntityId, Reject> {
        let protos = self.w.protos.clone();
        let p = protos.entities.get(info.proto.idx()).ok_or(Reject::BadPrototype)?;
        protos.qualities.get(info.quality.idx()).ok_or(Reject::BadPrototype)?;
        let s = self.w.surfaces.get(info.surface.idx()).ok_or(Reject::NoSuchSurface)?;
        let class = protos.class_of(info.proto);
        if self.w.has_ports(info.proto) && !info.dir.is_cardinal() {
            return Err(Reject::NotSupported);
        }
        if p.turns_by_quarters() && !info.dir.is_cardinal() {
            return Err(Reject::NotSupported);
        }
        let taken = p.solid && self.w.rect(&info).tiles().any(|(x, y)| s.at(x, y).is_some());
        if taken {
            return Err(Reject::Blocked);
        }
        Ok(self.w.place(info, class, p.solid, self.auto_wires))
    }

    /// Which way a cliff runs, by its name in [`crate::view::shape::CLIFF`]. False if
    /// there is no such way, or nothing of the kind under this id.
    pub fn cliff(&mut self, id: EntityId, way: &str) -> bool {
        let at = crate::view::shape::CLIFF.iter().position(|w| *w == way);
        let still = matches!(self.w.ents.locate(id), Some((Class::Inert, _)));
        let ok = at.filter(|_| still).map(|i| self.w.cliffs.insert(id, i as u8 + 1)).is_some();
        self.count(ok);
        ok
    }

    /// What was placed under an id.
    pub fn info(&self, id: EntityId) -> Option<&EntityInfo> {
        self.w.ents.info(id)
    }
    /// The machine has no power although its surface has it for free.
    pub fn without_power(&mut self, id: EntityId) {
        if self.w.grid.member_of(id).is_none() {
            self.w.set_clock(id, ClockId::FROZEN);
        }
    }

    /// Fill a slot. Machines need their recipe first. False if there is no such
    /// slot.
    pub fn slot(&mut self, id: EntityId, role: InvRole, slot: u16, st: ItemStack) -> bool {
        let inv = self.w.inventory_of(id, role);
        let ok = inv.is_some_and(|inv| match self.w.inv.slots_mut(inv).get_mut(slot as usize) {
            Some(s) if st.count > 0 => {
                *s = Slot { count: st.count, item: st.item, quality: st.quality };
                true
            }
            s => s.is_some(),
        });
        self.w.modules_changed(id, role);
        self.count(ok);
        ok
    }
    /// First slot automation leaves alone, from zero.
    pub fn bar(&mut self, id: EntityId, role: InvRole, bar: u16) {
        if let Some(inv) = self.w.inventory_of(id, role) {
            self.w.inv.set_bar(&mut self.w.ents, inv, bar);
        }
    }
    /// A slot filter of storage, or of an arm (any role).
    pub fn filter(&mut self, id: EntityId, role: InvRole, slot: u16, item: ItemId, quality: Option<QualityId>) {
        let ok = if let Some(i) = self.w.inserter_row(id) {
            self.w.inserter_set_filter(i, slot, item, quality).is_ok()
        } else if let Some(inv) = self.w.inventory_of(id, role) {
            self.w.inv.set_filter(&mut self.w.ents, inv, slot, item);
            true
        } else {
            false
        };
        self.count(ok);
    }

    /// Set a machine's recipe. For automatic machines the input decides.
    pub fn recipe(&mut self, id: EntityId, recipe: RecipeId, quality: QualityId) -> bool {
        let ok = self.w.crafter_row(id).is_some_and(|i| self.w.crafter_import_recipe(i, recipe, quality));
        self.count(ok);
        ok
    }
    pub fn craft(&mut self, id: EntityId, p: CraftProgress) {
        self.crafts.push((id, p));
    }
    /// Heat left in a burner, micro-joules.
    pub fn burner(&mut self, id: EntityId, uj: u64) {
        match self.w.ents.locate(id) {
            Some((Class::Crafter, i)) => self.w.crafter_set_fuel(i, uj),
            Some((Class::Drill, i)) => self.w.drill_set_fuel(i, uj),
            Some((Class::Inserter, i)) => self.w.arm_heat_set(i, uj),
            Some((c @ (Class::Boiler | Class::Generator), i)) => self.w.fire_set(c, i, uj),
            _ => self.count(false),
        }
    }
    /// Summed beacon effects a machine receives.
    pub fn beacon_effects(&mut self, id: EntityId, e: Effects) {
        self.w.set_beacon_effects(id, e);
    }
    /// Finished part (0..1) of the ore being mined, and bonus progress in basis
    /// points.
    pub fn drill(&mut self, id: EntityId, done: f64, bonus: u32) {
        self.drills.push((id, done, bonus, None));
    }
    /// The ore tile a drill given to `drill` is at.
    pub fn drill_at(&mut self, id: EntityId, at: Pos) {
        if let Some(d) = self.drills.iter_mut().rev().find(|d| d.0 == id) {
            d.3 = Some(at);
        }
    }
    /// What is left of an opened science pack, basis points.
    pub fn lab_pack(&mut self, id: EntityId, slot: u16, left: u32) {
        match self.w.ents.locate(id) {
            Some((Class::Lab, i)) => self.w.lab_set_opened(i, slot as usize, left),
            _ => self.count(false),
        }
    }
    /// Charge of an accumulator, micro-joules. Equal accumulators of a network
    /// share theirs.
    pub fn charge(&mut self, id: EntityId, uj: u64) {
        let ok = self.w.accumulator_charge(id).is_some();
        if ok {
            self.charges.push((id, uj));
        }
        self.count(ok);
    }
    /// A wire between two poles, whatever their distance. Naming it from both
    /// ends is fine.
    pub fn wire(&mut self, a: EntityId, b: EntityId) {
        let ok = self.w.pole_of(a).is_some() && self.w.pole_of(b).is_some();
        self.w.set_wire(a, b, true, false);
        self.count(ok);
    }

    // --- fluids: a box is numbered in the order of the prototype's fluid boxes.
    // A pump has two, 0 behind and 1 in front. Amounts are in 1/65536 unit,
    // temperatures in 1/100 degree. ---

    /// Build a machine as a mirror image. Say so before setting its recipe.
    pub fn mirrored(&mut self, id: EntityId) {
        let ok = self.w.is_mirrored(id) || self.w.mirror(id).is_some_and(|r| r.is_ok());
        self.count(ok);
    }
    /// Contents of the whole segment that box `b` of this entity is part of.
    /// Name each segment once, by any member.
    pub fn segment(&mut self, id: EntityId, b: usize, fluid: FluidId, amount: u64, temp: i32) {
        self.segments.push((id, b, fluid, amount, temp));
    }
    /// What a box holds that is not part of a pooled segment. A crafter keeps
    /// it as its own stock; elsewhere it is added to whatever the box joins.
    pub fn box_contents(&mut self, id: EntityId, b: usize, fluid: FluidId, amount: u64, temp: i32) {
        self.parts.push((id, b, fluid, amount, temp));
    }
    /// The fluid an offshore pump draws, if the ground does not say.
    pub fn pump_source(&mut self, id: EntityId, fluid: FluidId) {
        let ok = self.w.pump_set_source(id, fluid);
        self.count(ok);
    }
    /// The one fluid a pump may move.
    pub fn pump_filter(&mut self, id: EntityId, fluid: FluidId) {
        let ok = self.w.pump_set_filter(id, fluid);
        self.count(ok);
    }
    /// Temperature of a reactor, heat exchanger or heat pipe.
    pub fn heat(&mut self, id: EntityId, temp: u32) {
        let node = self.w.pipes.heat_node(id);
        if let Some(n) = node {
            self.w.pipes.heat.set_temp(n, temp);
        }
        self.count(node.is_some());
    }
    /// The fuel item burning in a reactor and the micro-joules left in it.
    pub fn reactor_fuel(&mut self, id: EntityId, item: ItemId, quality: QualityId, left: u64) {
        self.fires.push((id, ItemStack { item, quality, count: 1 }, left));
    }

    pub fn arm(&mut self, id: EntityId, a: ArmSetup) {
        let Some(i) = self.w.inserter_row(id) else { return self.count(false) };
        if let Some((pickup, drop)) = a.aim {
            self.w.unwatch(id);
            self.w.inserter_aim(i, pickup, drop);
            self.w.watch(id);
        }
        let ok = self.w.inserter_set(id, a.limit, a.leave_listed, a.lanes).is_ok();
        self.count(ok);
        if a.filtering {
            let ok = self.w.inserter_filtering(id, true).is_ok();
            self.count(ok);
        }
        if !a.held.is_empty() || a.hand.is_some() {
            self.arms.push((id, a.held, a.hand));
        }
    }

    // --- belts: `line` counts from 0 in the order of the export --------------

    /// Make an underground end an exit or entrance, or a loader (un)load.
    pub fn exit(&mut self, id: EntityId, exit: bool) {
        if self.w.is_exit(id) != exit {
            let ok = self.w.flip(id).is_ok();
            self.count(ok);
        }
    }
    pub fn line_len(&mut self, id: EntityId, line: u8, len: u16) {
        self.lens.push((id, line, len));
    }
    /// Where a line leads and how far from that line's start it enters. Links
    /// that follow from the layout need not be given.
    pub fn line_link(&mut self, id: EntityId, line: u8, to: Option<(EntityId, u8, u16)>) {
        self.links.push(((id, line), to));
    }
    /// An item at `from_exit` units before the end of its line. Give the items
    /// of a line front first.
    pub fn line_item(&mut self, id: EntityId, line: u8, from_exit: u16, st: ItemStack) {
        self.items.push((id, line, from_exit, st));
    }
    pub fn splitter(&mut self, id: EntityId, cfg: SplitterConfig) {
        self.splitters.push((id, cfg));
    }

    // --- done -------------------------------------------------------------------

    fn line(&self, id: EntityId, k: u8) -> Option<(usize, tp_belt::LineId)> {
        let s = self.w.ents.info(id)?.surface.idx();
        let l = *self.w.belts[s].tiles.lines(id)?.get(k as usize)?;
        l.is_some().then_some((s, l))
    }

    /// Items that found no room on their line are events of the new world.
    pub fn finish(self) -> World {
        self.finish_counted().0
    }
    /// Also returns the final count of `ignored` references.
    pub fn finish_counted(mut self) -> (World, u32) {
        for (id, k, len) in std::mem::take(&mut self.lens) {
            let ok = self.line(id, k).is_some_and(|(s, l)| {
                let net = &mut self.w.belts[s].net;
                let d = net.line_desc(l);
                d.len == len || net.set_line(l, len, d.speed).is_ok()
            });
            self.count(ok);
        }
        for ((id, k), to) in std::mem::take(&mut self.links) {
            let to = to.map(|(t, n, at)| self.line(t, n).map(|(s, l)| (s, l, at)));
            let ok = match (self.line(id, k), to) {
                (Some((s, l)), None) => self.w.belts[s].net.link(l, None).is_ok(),
                (Some((s, l)), Some(Some((t, to, at)))) if s == t => self.w.belts[s].net.link(l, Some((to, at))).is_ok(),
                _ => false,
            };
            self.count(ok);
        }
        for (id, k, from_exit, st) in std::mem::take(&mut self.items) {
            let line = self.line(id, k);
            if let Some((s, l)) = line {
                let pos = self.w.belts[s].net.line_desc(l).len.saturating_sub(from_exit);
                let payload = Payload::new(st.item, st.quality, st.count.min(255) as u8);
                self.w.reseed.push((s as u16, l, pos, payload));
            }
            self.count(line.is_some());
        }
        for (id, cfg) in std::mem::take(&mut self.splitters) {
            let ok = self.w.set_splitter(id, cfg).is_ok();
            self.count(ok);
        }
        // All out before any goes back in: one that leaves takes its share of
        // the charge its network holds by then.
        let charges = std::mem::take(&mut self.charges);
        charges.iter().for_each(|c| self.w.disconnect_member(c.0));
        charges.iter().for_each(|c| self.w.connect_member_charged(c.0, c.1));
        for f in 0..self.w.forces.len() {
            if self.w.forces[f].bonuses != Default::default() {
                self.w.apply_bonuses(ForceId(f as u8));
            }
        }
        self.finish_wires();
        // Nobody saw these entities being changed.
        self.w.events.clear();
        self.w.commit_belts();
        self.w.flush_edits();
        for (id, b, fluid, amount, temp) in std::mem::take(&mut self.segments) {
            let ok = self.w.fill_segment(id, b, fluid, amount, temp);
            self.count(ok);
        }
        for (id, b, fluid, amount, temp) in std::mem::take(&mut self.parts) {
            let ok = self.w.fill_box(id, b, fluid, amount, temp);
            self.count(ok);
        }
        for (id, st, left) in std::mem::take(&mut self.fires) {
            let ok = self.w.reactor_restore(id, st.item, st.quality, left);
            self.count(ok);
        }
        self.finish_rails(); // --- rail ---
        for (id, held, hand) in std::mem::take(&mut self.arms) {
            if let Some(i) = self.w.inserter_row(id) {
                self.w.inserter_restore(i, held, hand);
            }
        }
        for (id, p) in std::mem::take(&mut self.crafts) {
            match self.w.crafter_row(id) {
                Some(i) => {
                    self.w.crafter_outlet_known(i, p.looked);
                    self.w.crafter_restore(i, p.done, p.bonus, p.cycles);
                }
                None => self.count(false),
            }
        }
        for (id, done, bonus, at) in std::mem::take(&mut self.drills) {
            match self.w.ents.locate(id) {
                Some((Class::Drill, i)) => self.w.drill_restore(i, done, bonus, at),
                _ => self.count(false),
            }
        }
        self.finish_running();
        self.finish_robots();
        self.finish_space(); // --- space ---
        self.w.generators_settle();
        self.w.beacons_settle(); // world-fix
        self.finish_combat(); // combat
        // Every machine is on the wake queue since it was placed, so the first
        // tick puts each to work or to sleep.
        (self.w, self.ignored)
    }
}

// --- importer ---------------------------------------------------------------

/// What an importer checks a built world with.
impl World {
    /// The entities under an arm's pickup and drop points, berthed carriages
    /// included; `NONE` for bare ground.
    pub fn arm_targets(&self, id: EntityId) -> Option<[EntityId; 2]> {
        let i = self.inserter_row(id)?;
        let s = self.ents.info(id)?.surface;
        Some(self.inserter_points(i).map(|p| {
            let (x, y) = p.tile();
            self.store_at(s, x, y)
        }))
    }
    /// The entity a drill or a crafter with an outlet puts its goods into.
    pub fn outlet_target(&self, id: EntityId) -> Option<EntityId> {
        let at = match self.ents.locate(id)? {
            (Class::Drill, i) => self.drill_drop_point(i),
            (Class::Crafter, i) => self.crafter_outlet_point(i)?,
            _ => return None,
        };
        let (x, y) = at.tile();
        Some(self.store_at(self.ents.info(id)?.surface, x, y))
    }
    /// Whether an arm takes from bare ground, and whether it lays there.
    pub fn arm_over_ground(&self, id: EntityId) -> Option<[bool; 2]> {
        self.inserter_row(id).map(|i| self.inserters.hot[i].ends().map(|e| crate::ground::pile_of(e).is_some()))
    }
    /// Items that lost their place on a belt, among the undrained events.
    pub fn undrained_spills(&self) -> usize {
        self.events.iter().filter(|e| matches!(e, crate::Event::ItemSpilled { .. })).count()
    }
    /// All fluid there is, by kind, in 1/65536 unit: pipes, tanks, and what
    /// machines keep to themselves.
    pub fn fluid_totals(&self) -> Vec<u64> {
        let mut sum = vec![0; self.protos.fluids.len()];
        let mut add = |f: FluidId, n: u64| {
            if let Some(s) = sum.get_mut(f.idx()) {
                *s += n;
            }
        };
        for s in self.pipes.net.segments() {
            let i = self.pipes.net.info(s);
            add(i.fluid, i.amount);
        }
        for h in &self.crafters.hot {
            let recipe = self.crafter_view(h.id).and_then(|v| self.protos.recipes.get(v.recipe.idx()));
            if let (Some(r), Some((ins, outs))) = (recipe, self.crafter_fluids(h.id)) {
                r.fluids_in.iter().zip(ins).for_each(|(f, n)| add(f.fluid, *n));
                r.fluids_out.iter().zip(outs).for_each(|(f, n)| add(f.fluid, *n));
            }
        }
        // A wagon at a pump is part of the pipes.
        for c in self.rails.stock.iter().filter(|c| c.node.is_none()) {
            add(c.fluid, c.amount);
        }
        for (id, tank) in self.drills.hot.iter().map(|h| h.id).zip(self.drills.cold.iter().map(|c| c.tank)) {
            // One that has not begun stands on what it will mine.
            let info = self.ents.info(id).expect("row without entity");
            let (x, y) = info.pos.tile();
            let under = self.surfaces[info.surface.idx()].ore(x, y).map(|o| o.0);
            let kind = self.drill_view(id).map(|v| v.ore).filter(|o| o.is_some()).or(under);
            if let Some(r) = kind.and_then(|k| self.protos.resources.get(k.idx())) {
                add(r.fluid, tank[0]);
                add(r.fluids_out.first().map_or(FluidId::NONE, |f| f.fluid), tank[1]);
            }
        }
        sum
    }
}
