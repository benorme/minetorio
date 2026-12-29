//! From a bundle on disk to a running world.

// --- circuits ---
pub(crate) mod circuits;
// --- fluids ---
mod fluids;
// --- robots ---
mod robots;
// --- rail ---
mod rail;
// --- space ---
pub(crate) mod space;
// --- combat ---
mod combat;

use crate::bundle::*;
use crate::model::*;
use crate::names::{Names, TypeId};
use crate::sink::*;
use std::collections::BTreeMap;
use std::fmt;
use std::path::Path;
use tp_base::*;
use tp_belt::{Payload, SplitterConfig};
use tp_sim::action::role;
use tp_sim::build::{ArmSetup, CraftProgress, WorldBuilder};
use tp_sim::entity::EntityInfo;
use tp_sim::force::UNIT;
use tp_sim::proto::{EntityData, BP, CERTAIN};
use tp_sim::stats::Count;
use tp_sim::surface::{Day, DAY_ONE};
use tp_sim::{proto, Class as Live, InvRole, World};

/// A world built from a bundle.
pub struct Imported {
    pub world: World,
    pub summary: ImportSummary,
    /// Unit number to entity, sorted.
    pub units: Vec<(u64, EntityId)>,
    /// Bundle surface index to surface.
    pub surfaces: Vec<(u32, SurfaceId)>,
    /// Unit number of a marker to the ghost it became, sorted.
    pub ghosts: Vec<(u64, u32)>,
}
impl Imported {
    pub fn entity(&self, unit: u64) -> Option<EntityId> {
        find(&self.units, unit)
    }
}
fn find(units: &[(u64, EntityId)], unit: u64) -> Option<EntityId> {
    units.binary_search_by_key(&unit, |u| u.0).ok().map(|i| units[i].1)
}

/// What became of everything in the bundle.
#[derive(Clone, Default, Debug)]
pub struct ImportSummary {
    /// Entities by storage class of the world, and the inert ones by sort.
    pub live: BTreeMap<String, u64>,
    pub inert: BTreeMap<String, u64>,
    /// Entities the builder would not take: `sort: reason`.
    pub refused: BTreeMap<String, u64>,
    /// State that is in the bundle but has no place in the world yet.
    pub waiting: BTreeMap<String, u64>,
    /// Items by where they went: belts, inventories, hands, and those that are
    /// waiting, by holder.
    pub items: BTreeMap<&'static str, u64>,
    pub items_waiting: BTreeMap<String, u64>,
    pub pole_wires: u64,
    /// Entities with circuit settings.
    pub placed_controls: u64,
    /// Fluid connections left open; see `World::open_joints`.
    pub open_joints: u32,
    /// References the builder could not use.
    pub ignored: u32,
    /// Belt items that found no room.
    pub spilled: u64,
    /// Deliberate differences from the source.
    pub notes: Vec<String>,
}
impl ImportSummary {
    fn wait(&mut self, what: impl Into<String>) {
        *self.waiting.entry(what.into()).or_default() += 1;
    }
    fn wait_n(&mut self, what: &str, n: usize) {
        if n > 0 {
            *self.waiting.entry(what.into()).or_default() += n as u64;
        }
    }
    fn wait_items(&mut self, holder: impl Into<String>, n: u32) {
        *self.items_waiting.entry(holder.into()).or_default() += n as u64;
    }
    fn items(&mut self, place: &'static str, n: u32) {
        *self.items.entry(place).or_default() += n as u64;
    }
    pub fn live_total(&self) -> u64 {
        self.live.values().sum()
    }
    pub fn inert_total(&self) -> u64 {
        self.inert.values().sum()
    }
}
impl fmt::Display for ImportSummary {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fn part<K: fmt::Display>(f: &mut fmt::Formatter<'_>, title: &str, rows: &BTreeMap<K, u64>) -> fmt::Result {
            writeln!(f, "{title}: {}", rows.values().sum::<u64>())?;
            rows.iter().try_for_each(|(k, n)| writeln!(f, "  {n:>9}  {k}"))
        }
        part(f, "live entities", &self.live)?;
        part(f, "inert entities", &self.inert)?;
        part(f, "refused entities", &self.refused)?;
        part(f, "items placed", &self.items)?;
        part(f, "items waiting for their holder", &self.items_waiting)?;
        part(f, "state waiting for its subsystem", &self.waiting)?;
        writeln!(f, "pole wires: {}", self.pole_wires)?;
        writeln!(f, "circuit settings: {}", self.placed_controls)?;
        writeln!(f, "open fluid joints: {}", self.open_joints)?;
        writeln!(f, "belt items spilled: {}", self.spilled)?;
        writeln!(f, "references ignored: {}", self.ignored)?;
        self.notes.iter().try_for_each(|n| writeln!(f, "note: {n}"))
    }
}

/// Read a bundle and build its world.
pub fn load_bundle(path: impl AsRef<Path>) -> Result<World, ImportError> {
    build(&Bundle::open(path)?).map(|i| i.world)
}

/// Build the world of an opened bundle. Drop entries of `bundle.surfaces` first
/// to import only some of them.
pub fn build(bundle: &Bundle) -> Result<Imported, ImportError> {
    let names = &bundle.names;
    // The builder wants a surface's spawn point with the surface, and that is
    // kept per force: take the first player's. Number zero is not theirs: the
    // forces are numbered by name, and that one is the enemy.
    let mut home = names.forces.find("player").map_or(ForceId::NONE, |i| ForceId(i as u8));
    bundle.read_global(Global::Players, &mut |_: &At<'_>, r: &Record<'_>| {
        if let Record::Player(p) = r {
            if p.index == 1 {
                home = p.force;
            }
        }
        Ok(())
    })?;
    let mut spawns = BTreeMap::new();
    bundle.read_global(Global::Forces, &mut |_: &At<'_>, r: &Record<'_>| {
        if let Record::Force(f) = r {
            if f.name == home {
                spawns.extend(f.surfaces.iter().map(|(i, s)| (*i, s.spawn)));
            }
        }
        Ok(())
    })?;
    // --- fluids: what a platform's panels get depends on where it is ---
    let mut orbits = BTreeMap::new();
    bundle.read_global(Global::Platforms, &mut |_: &At<'_>, r: &Record<'_>| {
        if let Record::Platform(p) = r {
            let at = if p.location.is_some() { p.location } else { p.last_location };
            orbits.extend(p.surface.zip(names.orbit_sun.get(at.idx()).copied()));
        }
        Ok(())
    })?;
    let mut b = Builder {
        orbits,
        bundle,
        names,
        b: WorldBuilder::new(names.protos.clone(), bundle.tick),
        spawns,
        units: Vec::new(),
        surfaces: Vec::new(),
        surface: SurfaceId::NONE,
        cur: Current::default(),
        wires: Vec::new(),
        empty_lists: 0,
        circuit_wires: Default::default(),
        pools: Default::default(),
        shared_grids: Vec::new(),
        robots: Default::default(),
        rail: rail::Railway::default(),
        space: Default::default(),
        fights: Default::default(), // combat
        saw_all: if bundle.has_charted() { ForceId::NONE } else { home },
        counted: Vec::new(),
        summary: ImportSummary::default(),
    };
    b.rail.tick = bundle.tick;
    // --- space ---
    bundle.read_global(Global::Platforms, &mut |_: &At<'_>, r: &Record<'_>| {
        if let Record::Platform(p) = r {
            b.space_ahead(p);
        }
        Ok(())
    })?;
    // Players who join later are on the side of the one who built all this.
    b.b.default_force(home);
    b.combat_begin()?;
    bundle.read(OnBadLine::Stop, &mut Mapper(&mut b))?;
    Ok(b.finish())
}

/// The entity whose state is arriving.
#[derive(Clone, Copy)]
struct Current {
    id: Option<EntityId>,
    kind: TypeId,
    class: Live,
    proto: EntityProtoId,
    pos: Pos,
    recipe: RecipeId,
    recipe_quality: QualityId,
    /// Sum over its modules.
    modules: proto::Effects,
    filters: u32,
    /// An underground end without a partner.
    open_end: bool,
}
impl Default for Current {
    fn default() -> Self {
        Current {
            id: None,
            kind: TypeId::NONE,
            class: Live::Inert,
            proto: EntityProtoId::NONE,
            pos: Pos::default(),
            recipe: RecipeId::NONE,
            recipe_quality: QualityId::NONE,
            modules: Default::default(),
            filters: 0,
            open_end: false,
        }
    }
}

/// [`Sink`] over the world crate's builder.
struct Builder<'n> {
    bundle: &'n Bundle,
    /// Solar power on the surfaces of platforms, percent.
    orbits: BTreeMap<u32, f64>,
    names: &'n Names,
    b: WorldBuilder,
    spawns: BTreeMap<u32, Pos>,
    units: Vec<(u64, EntityId)>,
    surfaces: Vec<(u32, SurfaceId)>,
    surface: SurfaceId,
    cur: Current,
    /// Pole to pole, by unit number, each once.
    wires: Vec<(u64, u64)>,
    /// Arms told to filter by a list with nothing on it.
    empty_lists: u64,
    // --- circuits ---
    circuit_wires: circuits::Wires,
    // --- fluids ---
    pools: fluids::Pools,
    /// Surfaces whose machines and sources are all on one network.
    shared_grids: Vec<SurfaceId>,
    // --- robots ---
    robots: robots::Robots,
    // --- rail ---
    rail: rail::Railway,
    // --- space ---
    space: space::Travels,
    // --- combat ---
    fights: combat::Fights,
    /// Who has seen all there is, as the bundle does not say what was seen; or none.
    saw_all: ForceId,
    /// What was made and used before, by the index of its surface.
    counted: Vec<(u32, ForceId, Count, usize, u64)>,
    summary: ImportSummary,
}

/// A share in 1/2^32 to basis points.
fn to_bp(share: u64) -> u32 {
    (share as u128 * BP as u128 / CERTAIN as u128) as u32
}
fn part(share: u64) -> f64 {
    share as f64 / CERTAIN as f64
}
fn effect_bp(v: f64) -> i32 {
    f2i(v * BP as f64 + if v < 0.0 { -0.5 } else { 0.5 }) as i32
}

/// The game's 0 to 1 of a day in the core's parts.
pub(crate) fn part_of_day(v: f64) -> u32 {
    f2i(v * DAY_ONE as f64 + 0.5).clamp(0, DAY_ONE as i64) as u32
}
/// `orbit` is the sun out there, for a platform.
fn day(s: &Surface<'_>, orbit: Option<f64>) -> Day {
    let at = part_of_day;
    let d = Day::default();
    let (dusk, evening, morning, dawn) = match &s.daytime_parameters {
        Some(p) => (at(p.dusk), at(p.evening), at(p.morning), at(p.dawn)),
        None => (d.dusk, d.evening, d.morning, d.dawn),
    };
    let solar = orbit.unwrap_or_else(|| s.properties.iter().find(|p| p.0 == "solar-power").map_or(100.0, |p| p.1));
    let strength = solar / 100.0 * s.solar_power_multiplier.unwrap_or(1.0);
    Day {
        phase: if s.always_day { 0 } else { at(s.daytime) },
        length: if s.always_day || s.freeze_daytime { 0 } else { s.ticks_per_day.unwrap_or(0) as u32 },
        dusk,
        evening,
        morning,
        dawn,
        strength: f2i(strength * 65536.0 + 0.5).max(0) as u32,
    }
}

impl Builder<'_> {
    fn kind(&self) -> &str {
        self.names.types.name(self.cur.kind.0)
    }
    /// State of the current entity that nothing takes yet.
    fn wait(&mut self, what: &str) -> Take {
        self.summary.wait(what);
        Ok(())
    }

    /// Which inventory of the world this one is, if it has it.
    fn role(&self, name: &str) -> Option<InvRole> {
        // --- robots ---
        match (self.cur.class, name) {
            (Live::Chest, "logistic_container_trash") => return Some(role::TRASH),
            (Live::Roboport, "roboport_material") => return Some(role::MAIN),
            (Live::Inserter, "fuel") => return Some(role::FUEL),
            (Live::Turret, "turret_ammo" | "artillery_turret_ammo") => return Some(role::AMMO), // combat
            _ => {}
        }
        use Live::*;
        if !matches!(self.cur.class, Chest | Crafter | Drill | Lab | Boiler | Generator | Reactor | Beacon) {
            return None;
        }
        Some(match name {
            "chest" => role::MAIN,
            "crafter_input" | "lab_input" => role::INPUT,
            "crafter_output" => role::OUTPUT,
            "fuel" => role::FUEL,
            "burnt_result" => role::BURNT,
            n if n.ends_with("_modules") => role::MODULES,
            _ => return None,
        })
    }

    /// Slot of the world's inventory for a stack. Machines keep theirs in the
    /// order of the recipe, labs in that of their packs.
    fn slot(&self, r: InvRole, row: &ItemRow<'_>) -> Option<u16> {
        let as_is = u16::try_from(row.lead - 1).ok();
        let protos = &self.names.protos;
        match (&protos.entities[self.cur.proto.idx()].data, r) {
            (EntityData::Crafter { c }, role::INPUT | role::OUTPUT) if !c.auto_recipe => {
                let recipe = protos.recipes.get(self.cur.recipe.idx())?;
                let at = match r {
                    role::INPUT => recipe.ingredients.iter().position(|i| i.item == row.item),
                    _ => recipe.products.iter().position(|p| p.item == row.item),
                };
                at.filter(|_| row.quality == self.cur.recipe_quality).map(|i| i as u16)
            }
            (EntityData::Lab { inputs, .. }, role::INPUT) => {
                inputs.iter().position(|i| *i == row.item).map(|i| i as u16)
            }
            _ => as_is,
        }
    }

    fn finish(mut self) -> Imported {
        self.finish_rail(); // rail
        let ghosts = self.finish_ghosts(); // robots
        self.units.sort_unstable();
        self.finish_space(); // space
        self.finish_flying(&ghosts); // robots
        self.finish_fights(); // combat
        for (a, b) in std::mem::take(&mut self.wires) {
            if let (Some(a), Some(b)) = (find(&self.units, a), find(&self.units, b)) {
                self.b.wire(a, b);
                self.summary.pole_wires += 1;
            } else {
                self.summary.wait("pole wires to a missing pole");
            }
        }
        if self.empty_lists > 0 {
            self.summary.notes.push(format!(
                "{} arms filter by an empty list and stand idle, as in the source",
                self.empty_lists
            ));
        }
        self.finish_circuits();
        std::mem::take(&mut self.shared_grids).into_iter().for_each(|s| self.b.shared_grid(s));
        let place = |i: u32| self.surfaces.iter().find(|s| s.0 == i).map(|s| s.1);
        let before = self.counted.iter().filter_map(|&(s, f, c, k, n)| Some((place(s)?, f, c, k, n)));
        let before: Vec<_> = before.collect();
        self.b.counted_before(self.bundle.tick, &before);
        let Builder { b, mut summary, units, surfaces, .. } = self;
        let (world, ignored) = b.finish_counted();
        summary.ignored = ignored;
        summary.open_joints = world.open_joints();
        summary.spilled = world.undrained_spills() as u64;
        Imported { world, summary, units, surfaces, ghosts }
    }
}

impl Sink for Builder<'_> {
    fn surface(&mut self, s: &Surface<'_>) -> Take {
        let spawn = self.spawns.get(&s.index).copied().unwrap_or_default();
        self.surface = self.b.surface(&s.name, spawn, day(s, self.orbits.get(&s.index).copied()));
        if s.pollutant_type.is_none() {
            self.b.no_pollution(self.surface);
        }
        self.space_surface(s); // space
        // Has to be known before the first machine is placed.
        self.pools = Default::default();
        match fluids::supply(self.bundle, s.index, s.has_global_electric_network) {
            fluids::Supply::Poles => {}
            fluids::Supply::Shared => self.shared_grids.push(self.surface),
            fluids::Supply::Free => {
                self.b.free_power(self.surface);
                self.summary.notes.push(format!("{}: machines run without a network; what powers it is not simulated", &*s.name));
            }
        }
        self.surfaces.push((s.index, self.surface));
        s.segmented_units.iter().for_each(|_| self.summary.wait("segmented creatures"));
        s.territories.iter().for_each(|_| self.summary.wait("creature territories"));
        Ok(())
    }
    fn ground(&mut self, c: &TileChunk) -> Take {
        self.b.tiles(self.surface, c.cx, c.cy, &c.tiles);
        if self.saw_all != ForceId::NONE {
            self.b.seen(self.saw_all, self.surface, c.cx, c.cy);
        }
        if c.pollution > 0.0 && !self.combat_pollution(c) {
            self.summary.wait("polluted chunks");
        }
        let deeper = |i: u16| c.double_hidden.iter().find(|d| d.0 == i).map_or(TileId::NONE, |d| d.1);
        let under: Vec<_> = c.hidden.iter().map(|&(i, t)| (i, (t, deeper(i)))).collect();
        self.b.under(self.surface, c.cx, c.cy, &under);
        Ok(())
    }
    fn ore(&mut self, p: EntityProtoId, o: &Ore) -> Take {
        let kind = self.names.deposits[p.idx()];
        let (x, y) = Pos::new(o.x, o.y).tile();
        let [left, began] = [o.amount, o.initial.unwrap_or(o.amount)].map(|n| u32::try_from(n).unwrap_or(u32::MAX));
        self.b.ore_worn(self.surface, x, y, kind, left, began);
        Ok(())
    }

    fn place(&mut self, p: &Placement) -> Take {
        let protos = &self.names.protos;
        let Some(e) = protos.entities.get(p.proto.idx()) else {
            return Err("an entity without a prototype".into());
        };
        self.cur = Current { kind: e.kind, proto: p.proto, pos: p.pos, ..Default::default() };
        let class = protos.class_of(p.proto);
        let info = EntityInfo {
            pos: p.pos,
            proto: p.proto,
            surface: self.surface,
            dir: p.dir,
            quality: p.quality,
            force: p.force,
        };
        // --- circuits ---
        if self.kind() == "entity-ghost" {
            self.circuit_wires.markers.push(p.unit);
        }
        if self.combat_place(p, info) || self.robots_place(p, info) || self.rail_place(p, info, class) || self.space_place_entity(p) {
            return Ok(());
        }
        match self.b.entity(info) {
            Ok(id) => {
                self.cur.id = Some(id);
                self.cur.class = class;
                // A new arm comes with something lit; what a save's has burning is said of it.
                if class == Live::Inserter {
                    self.b.burner(id, 0);
                }
                // A new roboport has something in its store; one without power has nothing, and
                // then nothing is said of it.
                if class == Live::Roboport {
                    self.b.roboport_energy(id, 0);
                }
                if p.unit != 0 {
                    self.units.push((p.unit, id));
                }
                let kind = self.names.types.name(e.kind.0).to_string();
                let (rows, name) =
                    if class == Live::Inert { (&mut self.summary.inert, kind) } else { (&mut self.summary.live, format!("{class:?}")) };
                *rows.entry(name).or_default() += 1;
            }
            Err(why) => {
                let what = format!("{}: {why:?}", self.names.types.name(e.kind.0));
                *self.summary.refused.entry(what).or_default() += 1;
            }
        }
        if p.health.is_some_and(|h| !self.combat_health(h)) {
            self.summary.wait("damage");
        }
        if p.to_be_deconstructed {
            self.robots_mark();
        }
        // Only fluid connections are affected; an arm's aim says it all.
        if let Some(id) = self.cur.id.filter(|_| p.mirrored && self.has_boxes()) {
            self.b.mirrored(id);
        }
        if p.orientation != p.dir.0 as u16 * 4096 && class != Live::Turret {
            self.summary.wait("odd-angle orientations");
        }
        Ok(())
    }

    fn inventory(&mut self, unit: u64, inv: &Inventory<'_>) -> Take {
        if self.rail_inventory(unit, inv) || self.space_inventory(inv) {
            return Ok(());
        }
        let (Some(id), Some(r)) = (self.cur.id, self.role(&inv.name)) else { return Ok(()) };
        if let Some(bar) = inv.bar {
            self.b.bar(id, r, (bar - 1).min(u16::MAX as u32) as u16);
        }
        for f in &inv.filters {
            self.b.filter(id, r, (f.slot - 1) as u16, f.filter.item, f.filter.quality);
        }
        Ok(())
    }
    fn stack(&mut self, unit: u64, inv: &Inventory<'_>, row: &ItemRow<'_>) -> Take {
        if self.robots_stack(&inv.name, row.stack()) || self.rail_stack(unit, inv, row) || self.space_stack(inv, row) {
            return Ok(());
        }
        let place = self.cur.id.zip(self.role(&inv.name));
        let place = place.and_then(|(id, r)| Some((id, r, self.slot(r, row)?)));
        // --- combat ---
        let mut stack = row.stack();
        if place.is_some_and(|p| p.1 == role::AMMO) {
            stack.count = self.combat_magazine(row);
        }
        let ok = place.is_some_and(|(id, r, slot)| self.b.slot(id, r, slot, stack));
        if !ok {
            let holder = format!("{}: {}", self.kind(), &*inv.name);
            self.summary.wait_items(holder, row.count);
            return Ok(());
        }
        self.summary.items("inventories", row.count);
        if place.is_some_and(|p| p.1 == role::MODULES) {
            let p = &self.names.protos;
            let power = p.qualities[row.quality.idx()].power;
            self.cur.modules.add(&p.items[row.item.idx()].module.at_quality(power));
        }
        if row.extra.is_some() && self.cur.class != Live::Turret {
            self.summary.wait("stack details (wear, partial magazines, contents)");
        }
        Ok(())
    }
    fn effects(&mut self, _: u64, total: &Effects, beacons: u32) -> Take {
        let Some(id) = self.cur.id.filter(|_| beacons > 0) else { return Ok(()) };
        let base = match &self.names.protos.entities[self.cur.proto.idx()].data {
            EntityData::Crafter { c } => c.base,
            EntityData::Drill { base, .. } | EntityData::Lab { base, .. } => *base,
            _ => return Ok(()),
        };
        // What the beacons add is what neither the machine nor its modules
        // explain.
        let mut inside = self.cur.modules;
        inside.add(&base);
        self.b.beacon_effects(id, proto::Effects {
            speed: effect_bp(total.speed) - inside.speed,
            consumption: effect_bp(total.consumption) - inside.consumption,
            productivity: effect_bp(total.productivity) - inside.productivity,
            quality: effect_bp(total.quality) - inside.quality,
            pollution: effect_bp(total.pollution) - inside.pollution,
        });
        Ok(())
    }

    // --- fluids ---
    fn fluid(&mut self, unit: u64, index: u32, f: FluidFill) -> Take {
        if self.rail_fluid(unit, f) {
            return Ok(());
        }
        self.put_fluid(index, f)
    }
    fn fluid_member(&mut self, _: u64, index: u32, pool: u64, share: FluidFill) -> Take {
        self.join_pool(index, pool, share)
    }
    fn fluid_filter(&mut self, _: u64, _: u32, fluid: FluidId) -> Take {
        self.only_fluid(fluid)
    }
    fn fluid_pool(&mut self, pool: u64, f: FluidFill) -> Take {
        self.fill_pool(pool, f)
    }
    fn rail_segment(&mut self, _: &RailSegment) -> Take {
        // Follows from the track, signals and stops.
        Ok(())
    }
    fn rail_crossing(&mut self, c: &RailCrossing) -> Take {
        self.rail_cross(c);
        Ok(())
    }
    fn energy(&mut self, _: u64, stored: u64) -> Take {
        if self.robots_energy(stored) {
            return Ok(());
        }
        if let Some(id) = self.cur.id.filter(|_| self.cur.class == Live::Roboport) {
            self.b.roboport_energy(id, stored);
            return Ok(());
        }
        let accumulator = matches!(self.names.protos.entities[self.cur.proto.idx()].data, EntityData::Accumulator { .. });
        if let Some(id) = self.cur.id.filter(|_| accumulator) {
            self.b.charge(id, stored);
        } else {
            self.summary.wait("electric buffers of machines (the world has none)");
        }
        Ok(())
    }
    fn heat(&mut self, _: u64, degrees: f64) -> Take {
        self.set_heat(degrees)
    }
    fn burning(&mut self, unit: u64, item: ItemId, quality: QualityId, left: u64) -> Take {
        if self.rail_burning(unit, item, left) {
            return Ok(());
        }
        self.set_fire(item, quality, left)
    }
    fn filters(&mut self, _: u64, filters: &[SlotFilter]) -> Take {
        if self.robots_filters(filters) || self.space_filters(filters) {
            return Ok(());
        }
        let Some(id) = self.cur.id.filter(|_| self.cur.class == Live::Inserter) else {
            self.summary.wait(format!("filters: {}", self.kind()));
            return Ok(());
        };
        for f in filters {
            if let FilterTarget::Item(item) = f.what {
                let quality = f.quality.filter(|_| matches!(f.comparator, None | Some(Comparator::Eq)));
                if f.quality.is_some() && quality.is_none() {
                    self.summary.wait("filters comparing quality");
                }
                self.b.filter(id, role::MAIN, (f.slot - 1) as u16, item, quality);
                self.cur.filters += 1;
            }
        }
        Ok(())
    }
    // --- circuits ---
    fn wire(&mut self, from: WireEnd, to: WireEnd) -> Take {
        self.add_wire(from, to)
    }
    fn control(&mut self, _: u64, b: &ControlBehavior<'_>) -> Take {
        self.set_control(b)
    }
    fn logistic_point(&mut self, _: u64, p: &LogisticPoint<'_>, from_buffers: bool) -> Take {
        if !self.space_point(p) {
            self.robots_point(p, from_buffers);
        }
        Ok(())
    }

    fn belt(&mut self, _: u64, p: &Belt<'_>) -> Take {
        let Some(id) = self.cur.id else { return Ok(()) };
        if let Some(end) = p.belt_to_ground_type.or(p.loader_type) {
            self.b.exit(id, end == Flow::Output);
        }
        self.cur.open_end = p.belt_to_ground_type.is_some() && p.underground_belt_neighbour.is_none();
        if p.linked_belt_neighbour.is_some() {
            self.summary.wait("linked belt pairs");
        }
        let side = |s: Option<Side>| match s {
            Some(Side::Left) => Some(0),
            Some(Side::Right) => Some(1),
            _ => None,
        };
        let filter = p.splitter_filter.as_ref().map(|f| {
            let exact = f.quality.filter(|_| matches!(f.comparator, None | Some(Comparator::Eq)));
            match exact {
                Some(q) => (Payload::new(f.item, q, 0).0, Payload::ITEM_QUALITY_MASK),
                None => (f.item.0 as u32, Payload::ITEM_MASK),
            }
        });
        let cfg = SplitterConfig {
            in_prio: side(p.splitter_input_priority),
            out_prio: side(p.splitter_output_priority),
            filter,
        };
        if cfg != SplitterConfig::NONE {
            self.b.splitter(id, cfg);
        }
        Ok(())
    }
    fn belt_line(&mut self, _: u64, line: u8, len: i32) -> Take {
        // The run of an end without a partner is not there.
        if let Some(id) = self.cur.id.filter(|_| line <= 2 || !self.cur.open_end) {
            self.b.line_len(id, line - 1, len.clamp(1, u16::MAX as i32) as u16);
        }
        Ok(())
    }
    fn belt_item(&mut self, _: u64, line: u8, at: i32, stack: ItemStack) -> Take {
        match self.cur.id.filter(|_| line <= 2 || !self.cur.open_end) {
            Some(id) => {
                self.b.line_item(id, line - 1, at.clamp(0, u16::MAX as i32) as u16, stack);
                self.summary.items("belts", stack.count);
            }
            None => self.summary.wait_items("belts that are not there", stack.count),
        }
        Ok(())
    }

    fn inserter(&mut self, _: u64, s: &Inserter<'_>) -> Take {
        let Some(id) = self.cur.id else { return Ok(()) };
        let base = self.cur.pos;
        let local = |p: Option<Pos>| p.map(|p| Pos::new(p.x - base.x, p.y - base.y));
        let held = s.held_stack.as_ref().map_or(ItemStack::EMPTY, |h| h.stack());
        self.summary.items("hands", held.count);
        let list = s.inserter_filter_mode;
        if s.use_filters && self.cur.filters == 0 && list != Some(FilterMode::Blacklist) {
            self.empty_lists += 1;
        }
        if s.inserter_spoil_priority.is_some_and(|p| p != SpoilPriority::None) {
            self.summary.wait("arms that pick by freshness");
        }
        self.b.arm(id, ArmSetup {
            aim: local(s.pickup_position).zip(local(s.drop_position)),
            held,
            hand: local(s.held_stack_position),
            limit: s.inserter_stack_size_override.unwrap_or(0).min(255) as u8,
            leave_listed: list == Some(FilterMode::Blacklist),
            filtering: s.use_filters,
            lanes: s.pickup_from_left_lane as u8 | (s.pickup_from_right_lane as u8) << 1,
        });
        Ok(())
    }
    fn crafter(&mut self, _: u64, s: &CraftState) -> Take {
        let Some(id) = self.cur.id else { return Ok(()) };
        (self.cur.recipe, self.cur.recipe_quality) = (s.recipe, s.recipe_quality);
        if s.recipe.is_some() {
            self.b.recipe(id, s.recipe, s.recipe_quality);
        }
        self.b.craft(id, CraftProgress {
            done: s.crafting.then(|| part(s.progress)),
            bonus: to_bp(s.bonus),
            cycles: s.finished.min(u32::MAX as u64) as u32,
            looked: s.looked,
        });
        self.space_crafter(id, s); // space
        Ok(())
    }
    fn drill(&mut self, _: u64, d: &Drill, progress: u64, bonus: u64) -> Take {
        let Some(id) = self.cur.id else { return Ok(()) };
        self.b.drill(id, part(progress), to_bp(bonus));
        if let Some(Ref::At { pos, .. }) = d.mining_target {
            self.b.drill_at(id, pos);
        }
        Ok(())
    }
    fn lab_pack(&mut self, _: u64, pack: ItemId, _: QualityId, left: u64) -> Take {
        let Some(id) = self.cur.id else { return Ok(()) };
        if let EntityData::Lab { inputs, .. } = &self.names.protos.entities[self.cur.proto.idx()].data {
            if let Some(slot) = inputs.iter().position(|i| *i == pack) {
                self.b.lab_pack(id, slot as u16, to_bp(left));
            }
        }
        Ok(())
    }

    fn roboport(&mut self, _: u64, cell: &LogisticCell) -> Take {
        self.robots_port(cell);
        Ok(())
    }
    fn robot(&mut self, _: u64, orders: &[RobotOrder<'_>]) -> Take {
        self.robots_orders(orders);
        Ok(())
    }
    fn rail(&mut self, unit: u64, r: &Rail) -> Take {
        self.rail_piece(unit, r);
        Ok(())
    }
    fn rail_signal(&mut self, unit: u64, s: &RailSignal) -> Take {
        self.rail_post(unit, s);
        Ok(())
    }
    fn train_stop(&mut self, unit: u64, name: &str, s: &TrainStop) -> Take {
        self.rail_halt(unit, name, s);
        Ok(())
    }
    fn rolling_stock(&mut self, unit: u64, s: &RollingStock) -> Take {
        self.rail_car(unit, s);
        Ok(())
    }
    fn combinator(&mut self, _: u64, p: Option<&CombinatorParams<'_>>, b: Option<&ControlBehavior<'_>>) -> Take {
        self.set_combinator(p, b)
    }
    fn loose_item(&mut self, pos: Pos, stack: ItemStack) -> Take {
        self.b.lay(self.surface, pos, stack);
        Ok(())
    }
    fn special(&mut self, _: u64, e: &Entity<'_>) -> Take {
        if let Class::Circuit(d) = &e.class {
            if self.cur.class == Live::Radar {
                self.combat_radar(d.radar_scan_progress.unwrap_or(0.0)); // combat
                return Ok(());
            }
            return self.set_device(e, d);
        }
        if self.robots_ghost(e) || self.space_special(e) || self.combat_state(e) {
            return Ok(());
        }
        self.summary.wait(format!("state: {}", self.kind()));
        Ok(())
    }

    fn force(&mut self, f: &Force<'_>) -> Take {
        let names = self.names;
        let protos = &names.protos;
        let whole = |v: f64| f2i(v + 0.5).max(0) as u32;
        self.rail_braking(f.train_braking_force_bonus); // rail
        let to = self.b.force(f.name);
        to.name = names.forces.name(f.name.0 as u16).into();
        to.bonuses = tp_sim::force::Bonuses {
            hand: whole(f.inserter_stack_size_bonus),
            bulk_hand: whole(f.bulk_inserter_capacity_bonus),
            belt_stack: whole(f.belt_stack_size_bonus),
            mining_productivity: effect_bp(f.mining_drill_productivity_bonus),
            lab_speed: effect_bp(f.laboratory_speed_modifier),
            lab_productivity: effect_bp(f.laboratory_productivity_bonus),
            robot_speed: effect_bp(f.worker_robots_speed_modifier),
            robot_cargo: whole(f.worker_robots_storage_bonus),
            recipe_productivity: f.recipe_productivity.iter().map(|(r, v)| (*r, effect_bp(*v))).collect(),
            // --- combat ---
            ammo_damage: f.ammo_damage_modifiers.iter().map(|(c, v)| (c.0 as u8, effect_bp(*v))).collect(),
            shooting_speed: f.gun_speed_modifiers.iter().map(|(c, v)| (c.0 as u8, effect_bp(*v))).collect(),
            turret_damage: f.turret_attack_modifiers.iter().map(|(t, v)| (*t, effect_bp(*v))).collect(),
            artillery_range: effect_bp(f.artillery_range_modifier),
            rebuild: f.create_ghost_on_entity_death,
        };
        for (t, state) in f.technologies.iter().filter(|t| t.0.is_some()) {
            let p = &protos.techs[t.idx()];
            // `level` is the next one to research, counted from the first
            // level this technology stands for.
            let done = if state.researched { p.max_level } else { state.level.saturating_sub(p.first_level) };
            to.levels[t.idx()] = done;
            let progress = if *t == f.current_research { f.research_progress } else { state.saved_progress };
            let price = p.units.get((done as usize).min(p.units.len().saturating_sub(1))).copied().unwrap_or(1);
            to.done[t.idx()] = f2i(progress * price as f64 * UNIT as f64).max(0) as u64;
        }
        to.current = f.current_research;
        to.queue = f.research_queue.iter().copied().filter(|t| *t != f.current_research).collect();
        for (at, s) in f.surfaces.iter() {
            let whole = |v: f64, unit: f64| f2i(v * unit + 0.5).max(0) as u64;
            for (c, list) in [(Count::Made, &s.items.produced), (Count::Used, &s.items.consumed)] {
                self.counted.extend(list.iter().filter(|x| x.0.is_some()).map(|(i, n)| (*at, f.name, c, i.idx(), whole(*n, 1.0))));
            }
            for (c, list) in [(Count::FluidMade, &s.fluids.produced), (Count::FluidUsed, &s.fluids.consumed)] {
                self.counted.extend(list.iter().filter(|x| x.0.is_some()).map(|(i, n)| (*at, f.name, c, i.idx(), whole(*n, 65536.0))));
            }
        }
        let evolved = f.surfaces.iter().filter(|s| s.1.evolution > 0.0).count();
        if protos.combat.bodies.is_empty() {
            self.summary.wait_n("surfaces with evolution, per force", evolved);
        }
        Ok(())
    }
    fn train(&mut self, t: &Train<'_>) -> Take {
        self.rail_train(t);
        Ok(())
    }
    fn logistic_network(&mut self, _: &LogisticNetwork<'_>) -> Take {
        // Follows from the roboports and their power.
        Ok(())
    }
    fn circuit_network(&mut self, _: &CircuitNetwork) -> Take {
        // Follows from the wires; `verify` compares.
        Ok(())
    }
    fn electric_network(&mut self, _: &ElectricNetwork) -> Take {
        // Follows from the poles and their wires.
        Ok(())
    }
    fn platform(&mut self, _: &Platform<'_>) -> Take {
        // Read ahead; see `space_ahead`.
        Ok(())
    }

    // --- combat: counted until it is here ---
    fn creature(&mut self, _: u64, c: &Conduct) -> Take {
        if self.combat_creature(c) {
            return Ok(());
        }
        self.wait(match (c.group, c.nest) {
            (Some(_), _) => "creatures in a group",
            (None, Some(_)) => "creatures at their nest",
            (None, None) => "creatures on their own",
        })
    }
    fn unit_group(&mut self, g: &UnitGroup) -> Take {
        if self.combat_party(g) { Ok(()) } else { self.wait("creature groups") }
    }
    fn tree(&mut self, stage: u32, grey: Option<u32>) -> Take {
        self.combat_tree(stage, grey);
        Ok(())
    }
    fn cliff(&mut self, way: &str) -> Take {
        if self.cur.id.is_some_and(|id| self.b.cliff(id, way)) {
            return Ok(());
        }
        self.wait("cliffs that run a way unknown here")
    }
    // --- space ---
    fn movement(&mut self, _: u64, v: Velocity) -> Take {
        if self.space_movement(&v) {
            return Ok(());
        }
        self.wait("velocities of combat robots")
    }
    fn silo(&mut self, _: u64, _: &Silo) -> Take {
        // `crafter` has said it all; `verify` compares.
        Ok(())
    }
    fn travel(&mut self, _: u32, _: &Travel) -> Take {
        Ok(())
    }
    fn pod(&mut self, p: &Pod<'_>) -> Take {
        self.space_pod(p);
        Ok(())
    }
    fn location_requests(&mut self, _: &LocationRequests<'_>) -> Take {
        // Follows from the sections of hubs and landing pads; `verify` compares.
        Ok(())
    }
    fn combat(&mut self, _: &Combat<'_>) -> Take {
        // In the prototypes since the bundle was opened, like the map rules.
        Ok(())
    }
    fn space(&mut self, _: &SpaceMap<'_>) -> Take {
        // The prototypes have it too; `verify` compares.
        Ok(())
    }
    fn rules(&mut self, r: &Rules) -> Take {
        self.space_rules(r); // space
        if self.names.protos.combat.bodies.is_empty() {
            return self.wait("map rules (pollution, evolution, expansion, groups)");
        }
        Ok(())
    }

    fn charted(&mut self, c: &Charted) -> Take {
        // An import may leave surfaces out.
        if let Some(s) = self.surfaces.iter().find(|s| s.0 == c.surface).map(|s| s.1) {
            c.chunks.iter().for_each(|at| self.b.seen(c.force, s, at.a, at.b));
        }
        Ok(())
    }

    fn player(&mut self, p: &Player<'_>) -> Take {
        // The host counts its players from zero.
        self.b.player(PlayerId(p.index.saturating_sub(1).min(u16::MAX as u32 - 1) as u16), p.force);
        let n = p.inventories.iter().flat_map(|i| &i.slots).map(|s| s.count).sum();
        self.summary.wait_items("players", n);
        self.wait("players")
    }
}
