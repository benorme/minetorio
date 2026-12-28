//! The boundary between a bundle and whatever builds a world from it.
//!
//! [`Mapper`] turns records into calls on a [`Sink`], one function per record
//! class. It converts units to the sim's (micro-joules, 1/65536 fluid, shares
//! in 1/2^32) and drops what the format says to ignore; it holds no state and
//! makes no decisions about the world.
//!
//! Order of calls: per surface `surface`, `ground`, `ore`, then for each entity
//! `place` followed directly by its state calls (a machine's `crafter` before
//! its inventories), then `fluid_pool`; then the surface's unit groups;
//! at the end the global records. Entities may refer to units placed later, so a builder
//! resolves [`Ref`]s after the surface (or everything) is in.

use crate::bundle::{At, Record, Visitor};
use crate::model::*;
use tp_base::*;
use tp_sim::proto::{CERTAIN, FLUID_ONE};

/// Whether the builder took something. The error stops the import.
pub type Take = Result<(), String>;

/// What every entity has. `unit` is its unit number, or 0 for the scenery and
/// loose items that have none; those get no further calls except `loose_item`.
#[derive(Clone, Copy, Debug)]
pub struct Placement {
    pub unit: u64,
    pub proto: EntityProtoId,
    pub pos: Pos,
    pub dir: Dir,
    /// 65536 per turn; `dir` as an orientation unless it stands at an angle.
    pub orientation: u16,
    pub mirrored: bool,
    pub quality: QualityId,
    pub force: ForceId,
    /// Points of health left, when damaged.
    pub health: Option<f64>,
    pub to_be_deconstructed: bool,
}

/// Progress of a machine that turns inputs into outputs.
#[derive(Clone, Copy, Debug)]
pub struct CraftState {
    pub recipe: RecipeId,
    pub recipe_quality: QualityId,
    /// A craft is under way: its ingredients are already taken.
    pub crafting: bool,
    /// Shares of the current craft and of the bonus craft, 1/2^32.
    pub progress: u64,
    pub bonus: u64,
    pub finished: u64,
    /// The game has looked up already what is in front of its outlet.
    pub looked: bool,
    /// Finished parts of the rocket, for silos.
    pub rocket_parts: u32,
    /// A silo's rocket stands ready, or is on its way out of the ground; and
    /// the silo asks for what platforms lack.
    pub rocket_up: bool,
    pub automatic: bool,
}

/// One end of a wire.
#[derive(Clone, Copy, Debug)]
pub struct WireEnd {
    pub entity: Ref,
    pub connector: Connector,
}

/// Contents of one fluid storage.
#[derive(Clone, Copy, Debug)]
pub struct FluidFill {
    /// `NONE` when empty.
    pub fluid: FluidId,
    /// 1/65536 unit.
    pub amount: u64,
    pub temperature: f64,
}

/// What a world builder must accept. No method has a default, so a builder
/// that leaves something out says so in its own code.
pub trait Sink {
    // --- a surface ---
    fn surface(&mut self, s: &Surface<'_>) -> Take;
    fn ground(&mut self, chunk: &TileChunk) -> Take;
    fn ore(&mut self, proto: EntityProtoId, ore: &Ore) -> Take;

    // --- any entity ---
    /// Put an entity down without any state.
    fn place(&mut self, p: &Placement) -> Take;
    /// Declare an inventory; `bar` is the first blocked slot, 1-based.
    fn inventory(&mut self, unit: u64, inv: &Inventory<'_>) -> Take;
    /// Fill one slot (1-based) of a declared inventory.
    fn stack(&mut self, unit: u64, inv: &Inventory<'_>, row: &ItemRow<'_>) -> Take;
    /// Set a storage that is not part of a pool; pools come as `fluid_pool`.
    fn fluid(&mut self, unit: u64, index: u32, fill: FluidFill) -> Take;
    /// This entity's storage `index` belongs to pool `segment`.
    /// `share` is what the source counts as this storage's part of the pool.
    fn fluid_member(&mut self, unit: u64, index: u32, segment: u64, share: FluidFill) -> Take;
    /// The only fluid storage `index` accepts. Comes before its contents.
    fn fluid_filter(&mut self, unit: u64, index: u32, fluid: FluidId) -> Take;
    /// Stored electric energy, micro-joules.
    fn energy(&mut self, unit: u64, stored: u64) -> Take;
    /// Heat buffer temperature, degrees.
    fn heat(&mut self, unit: u64, temperature: f64) -> Take;
    /// The fuel item burning now and its micro-joules left.
    fn burning(&mut self, unit: u64, fuel: ItemId, quality: QualityId, left: u64) -> Take;
    /// Filter slots of inserters, loaders, drills, collectors, storage chests.
    fn filters(&mut self, unit: u64, filters: &[SlotFilter]) -> Take;
    /// Every wire arrives twice, once from each end.
    fn wire(&mut self, from: WireEnd, to: WireEnd) -> Take;
    fn control(&mut self, unit: u64, behavior: &ControlBehavior<'_>) -> Take;
    /// `from_buffers`: whether buffer chests may serve this entity's requests.
    fn logistic_point(&mut self, unit: u64, point: &LogisticPoint<'_>, from_buffers: bool) -> Take;

    // --- by class ---
    /// Everything about a belt piece but its lines.
    fn belt(&mut self, unit: u64, piece: &Belt<'_>) -> Take;
    /// Declare a line (1-based) and its length.
    fn belt_line(&mut self, unit: u64, line: u8, len: i32) -> Take;
    /// Put a stack on a declared line, front to back; `at` counts from the exit.
    fn belt_item(&mut self, unit: u64, line: u8, at: i32, stack: ItemStack) -> Take;
    fn inserter(&mut self, unit: u64, state: &Inserter<'_>) -> Take;
    fn crafter(&mut self, unit: u64, state: &CraftState) -> Take;
    /// Effects a machine works under, from its own bonus, its modules and
    /// `beacons` beacons together. Comes after its inventories.
    fn effects(&mut self, unit: u64, total: &Effects, beacons: u32) -> Take;
    /// Finished shares of the current ore and of the bonus ore, 1/2^32.
    fn drill(&mut self, unit: u64, state: &Drill, progress: u64, bonus: u64) -> Take;
    /// What is left of the top pack of one kind, 1/2^32 of a pack.
    fn lab_pack(&mut self, unit: u64, pack: ItemId, quality: QualityId, left: u64) -> Take;
    fn roboport(&mut self, unit: u64, cell: &LogisticCell) -> Take;
    fn robot(&mut self, unit: u64, orders: &[RobotOrder<'_>]) -> Take;
    fn rail(&mut self, unit: u64, rail: &Rail) -> Take;
    fn rail_signal(&mut self, unit: u64, signal: &RailSignal) -> Take;
    fn train_stop(&mut self, unit: u64, name: &str, stop: &TrainStop) -> Take;
    fn rolling_stock(&mut self, unit: u64, stock: &RollingStock) -> Take;
    /// Constant combinators keep all of it in `behavior`, others the last
    /// output only.
    fn combinator(&mut self, unit: u64, params: Option<&CombinatorParams<'_>>, behavior: Option<&ControlBehavior<'_>>) -> Take;
    fn loose_item(&mut self, pos: Pos, stack: ItemStack) -> Take;
    /// What the air has done to a tree: its leaves, 1 for all of them, and how
    /// grey it is, which older exports do not tell. Trees have no unit number.
    fn tree(&mut self, stage: u32, grey: Option<u32>) -> Take;
    /// Which way a cliff runs, such as "north-to-east". They have no unit number.
    fn cliff(&mut self, way: &str) -> Take;
    /// Classes the sim has no design for yet, whole: turrets, gates, vehicles,
    /// creatures, farms, platform parts, markers, lamps and speakers.
    fn special(&mut self, unit: u64, entity: &Entity<'_>) -> Take;
    /// Nest, group and orders of a creature. Comes before its `special`, and
    /// only from format 3 on, like the two after it.
    fn creature(&mut self, unit: u64, conduct: &Conduct) -> Take;
    /// Velocity of an asteroid or a combat robot. Comes before its `special`.
    fn movement(&mut self, unit: u64, per_tick: Velocity) -> Take;
    /// Comes after the silo's `crafter`.
    fn silo(&mut self, unit: u64, silo: &Silo) -> Take;

    // --- joined things ---
    fn fluid_pool(&mut self, segment: u64, fill: FluidFill) -> Take;
    /// Both per surface, after its entities.
    fn rail_segment(&mut self, s: &RailSegment) -> Take;
    fn rail_crossing(&mut self, c: &RailCrossing) -> Take;
    fn force(&mut self, f: &Force<'_>) -> Take;
    fn train(&mut self, t: &Train<'_>) -> Take;
    fn logistic_network(&mut self, n: &LogisticNetwork<'_>) -> Take;
    fn circuit_network(&mut self, n: &CircuitNetwork) -> Take;
    fn electric_network(&mut self, n: &ElectricNetwork) -> Take;
    fn platform(&mut self, p: &Platform<'_>) -> Take;
    /// Where a platform is going; follows its `platform`. Since format 3.
    fn travel(&mut self, platform: u32, t: &Travel) -> Take;
    fn player(&mut self, p: &Player<'_>) -> Take;
    fn charted(&mut self, c: &Charted) -> Take;
    /// How the map treats pollution, evolution, expansion and groups. Pollution
    /// itself comes with `ground`, evolution with `force`.
    fn rules(&mut self, r: &Rules) -> Take;

    // --- since format 3 ---
    /// Per surface, after its entities.
    fn unit_group(&mut self, g: &UnitGroup) -> Take;
    fn pod(&mut self, p: &Pod<'_>) -> Take;
    fn location_requests(&mut self, r: &LocationRequests<'_>) -> Take;
    fn combat(&mut self, c: &Combat<'_>) -> Take;
    fn space(&mut self, m: &SpaceMap<'_>) -> Take;
}

/// A non-negative amount times a scale, to the nearest whole number.
fn scaled(v: f64, by: f64) -> u64 {
    f2i(v * by + 0.5).max(0) as u64
}
/// Joules to micro-joules.
pub fn micro(joules: f64) -> u64 {
    scaled(joules, 1e6)
}
/// To 1/2^32 parts.
pub fn share(v: f64) -> u64 {
    scaled(v, CERTAIN as f64)
}
pub fn fill(fluid: FluidId, amount: f64, temperature: Option<f64>) -> FluidFill {
    FluidFill { fluid, amount: scaled(amount, FLUID_ONE as f64), temperature: temperature.unwrap_or(0.0) }
}

/// Feeds the records of a read to a sink.
pub struct Mapper<'s, S: Sink>(pub &'s mut S);

impl<S: Sink> Visitor for Mapper<'_, S> {
    fn record(&mut self, _: &At<'_>, record: &Record<'_>) -> Take {
        let s = &mut *self.0;
        match record {
            Record::Surface(r) => s.surface(r),
            Record::Tiles(r) => s.ground(r),
            Record::Ore(r) => ore(r, s),
            Record::Entity(r) => entity(r, s),
            Record::FluidSegment(r) => s.fluid_pool(r.id, fill(r.name, r.amount, r.temperature)),
            Record::RailSegment(r) => s.rail_segment(r),
            Record::RailCrossing(r) => s.rail_crossing(r),
            Record::Force(r) => s.force(r),
            Record::Train(r) => s.train(r),
            Record::LogisticNetwork(r) => s.logistic_network(r),
            Record::CircuitNetwork(r) => s.circuit_network(r),
            Record::ElectricNetwork(r) => s.electric_network(r),
            Record::Platform(r) => {
                s.platform(r)?;
                r.travel.iter().try_for_each(|t| s.travel(r.index, t))
            }
            Record::Player(r) => s.player(r),
            Record::Charted(r) => s.charted(r),
            Record::UnitGroup(r) => s.unit_group(r),
            Record::Pod(r) => s.pod(r),
            Record::Requests(r) => s.location_requests(r),
            Record::Combat(r) => s.combat(r),
            Record::Space(r) => s.space(r),
            Record::Rules(r) => s.rules(r),
        }
    }
}

fn ore(chunk: &OreChunk, s: &mut impl Sink) -> Take {
    chunk.resources.iter().flat_map(|(proto, rows)| rows.iter().map(|r| (*proto, r))).try_for_each(|(p, r)| s.ore(p, r))
}

fn entity(e: &Entity<'_>, s: &mut impl Sink) -> Take {
    let unit = e.id.unwrap_or(0);
    let body = e.body.as_deref();
    s.place(&Placement {
        unit,
        proto: e.proto,
        pos: e.pos,
        dir: e.dir,
        orientation: body.and_then(|b| b.orientation).unwrap_or(e.dir.0 as u16 * 4096),
        mirrored: body.is_some_and(|b| b.mirrored),
        quality: e.quality,
        force: e.force,
        health: e.health,
        to_be_deconstructed: e.to_be_deconstructed,
    })?;
    if let Class::LooseItem(Some(stack)) = &e.class {
        return s.loose_item(e.pos, stack.stack());
    }
    if let Class::Scenery { tree_stage: Some(stage), tree_grey, .. } = &e.class {
        return s.tree(*stage, *tree_grey);
    }
    if let Class::Scenery { cliff: Some(way), .. } = &e.class {
        return s.cliff(way);
    }
    if unit == 0 {
        return Ok(());
    }
    // A machine's recipe shapes the inventories that follow.
    if let Class::Crafter(c) = &e.class {
        crafter(unit, c, e.quality, s)?;
    }
    if let Some(b) = body {
        shared(unit, b, s)?;
    }
    if !e.filters.is_empty() {
        s.filters(unit, &e.filters)?;
    }
    let (conduct, movement) = match &e.class {
        Class::Creature(c) => (c.creature.as_deref(), c.movement.as_ref()),
        Class::Space(c) => (None, c.movement.as_ref()),
        _ => (None, None),
    };
    conduct.into_iter().try_for_each(|c| s.creature(unit, c))?;
    movement.into_iter().try_for_each(|m| s.movement(unit, m.clone()))?;
    match &e.class {
        Class::Belt(c) => belt(unit, c, s),
        Class::Inserter(c) => s.inserter(unit, c),
        Class::Drill(c) => drill(unit, c, s),
        Class::Lab(c) => lab(unit, c, s),
        Class::Roboport(c) => c.logistic_cell.iter().try_for_each(|c| s.roboport(unit, c)),
        Class::Robot(c) => s.robot(unit, &c.robot_order_queue),
        Class::Rail(c) => s.rail(unit, c),
        Class::RailSignal(c) => s.rail_signal(unit, c),
        Class::TrainStop(c) => {
            let name = body.and_then(|b| b.backer_name.as_deref()).unwrap_or("");
            s.train_stop(unit, name, c)
        }
        Class::RollingStock(c) => s.rolling_stock(unit, c),
        Class::Combinator { params, .. } => {
            s.combinator(unit, params.as_deref(), body.and_then(|b| b.control_behavior.as_deref()))
        }
        // The shared part says it all.
        Class::Scenery { .. } | Class::Container(_) | Class::Pole | Class::Power(_) | Class::Plumbing(_)
        | Class::Beacon(_) | Class::LooseItem(_) | Class::Other => Ok(()),
        Class::Crafter(c) => c.silo.iter().try_for_each(|c| s.silo(unit, c)),
        Class::Circuit(_) | Class::Turret(_) | Class::Wall(_) | Class::Vehicle(_) | Class::Creature(_)
        | Class::Farm(_) | Class::Space(_) | Class::Ghost(_) => s.special(unit, e),
    }
}

fn shared(unit: u64, b: &Body<'_>, s: &mut impl Sink) -> Take {
    for inv in &b.inventories {
        s.inventory(unit, inv)?;
        inv.slots.iter().try_for_each(|row| s.stack(unit, inv, row))?;
    }
    if let Some(e) = &b.effects {
        s.effects(unit, e, b.beacons_count.unwrap_or(0))?;
    }
    for f in &b.fluids {
        if f.filter.is_some() {
            s.fluid_filter(unit, f.index, f.filter)?;
        }
        match f.segment {
            Some(pool) => s.fluid_member(unit, f.index, pool, fill(f.name, f.amount, f.temperature))?,
            None if f.name.is_some() => s.fluid(unit, f.index, fill(f.name, f.amount, f.temperature))?,
            None => {}
        }
    }
    if let Some(j) = b.energy {
        s.energy(unit, micro(j))?;
    }
    if let Some(t) = b.temperature {
        s.heat(unit, t)?;
    }
    if let Some((burner, fuel)) = b.burner.as_ref().and_then(|b| Some((b, b.fuel.as_ref()?))) {
        s.burning(unit, fuel.name, fuel.quality, micro(burner.remaining))?;
    }
    for w in &b.wires {
        let from = WireEnd { entity: Ref::Unit(unit), connector: w.connector };
        w.connections.iter().try_for_each(|c| s.wire(from, WireEnd { entity: c.to, connector: c.connector }))?;
    }
    if let Some(c) = &b.control_behavior {
        s.control(unit, c)?;
    }
    b.logistic_points.iter().try_for_each(|p| s.logistic_point(unit, p, b.request_from_buffers))
}

fn belt(unit: u64, b: &Belt<'_>, s: &mut impl Sink) -> Take {
    s.belt(unit, b)?;
    // The exit piece of an underground repeats the buried run without content.
    let own = if b.belt_to_ground_type == Some(Flow::Output) { 2 } else { b.lines.len() };
    for (line, n) in b.lines.iter().take(own).zip(1..) {
        s.belt_line(unit, n, line.len)?;
        line.items.iter().try_for_each(|row| s.belt_item(unit, n, row.lead, row.stack()))?;
    }
    Ok(())
}

fn crafter(unit: u64, c: &Crafter<'_>, own: QualityId, s: &mut impl Sink) -> Take {
    let recipe = c.recipe.as_deref();
    s.crafter(unit, &CraftState {
        recipe: recipe.map_or(RecipeId::NONE, |r| r.name),
        recipe_quality: recipe.map_or(own, |r| r.quality),
        crafting: c.is_crafting,
        progress: share(c.crafting_progress.unwrap_or(0.0)),
        bonus: share(c.bonus_progress.unwrap_or(0.0)),
        finished: c.products_finished.unwrap_or(0),
        looked: c.drop_target.is_some(),
        rocket_parts: c.rocket_parts.unwrap_or(0),
        rocket_up: matches!(
            c.rocket_silo_status.as_deref(),
            Some("create_rocket" | "lights_blinking_open" | "doors_opening" | "doors_opened" | "rocket_rising" | "arms_advance" | "rocket_ready")
        ),
        automatic: c.use_transitional_requests,
    })
}

fn drill(unit: u64, d: &Drill, s: &mut impl Sink) -> Take {
    // Without a target there is no ore the progress could be on.
    let of = |v: Option<f64>| match (v, d.mining_time) {
        (Some(v), Some(whole)) if whole > 0.0 => share((v / whole).min(1.0)),
        _ => 0,
    };
    s.drill(unit, d, of(d.mining_progress), of(d.bonus_mining_progress))
}

fn lab(unit: u64, l: &Lab, s: &mut impl Sink) -> Take {
    l.lab_packs.iter().try_for_each(|p| s.lab_pack(unit, p.pack, p.quality, share(p.durability)))
}

/// A sink that accepts everything and keeps nothing.
#[derive(Default, Debug)]
pub struct Discard {
    pub placed: u64,
    pub calls: u64,
    /// When set, every call is written down: its name, then its arguments.
    pub trace: Option<Vec<String>>,
}

macro_rules! discard {
    ($($name:ident($($arg:ident: $t:ty),*);)*) => {$(
        fn $name(&mut self, $($arg: $t),*) -> Take {
            self.calls += 1;
            if let Some(t) = &mut self.trace {
                t.push([stringify!($name).to_string(), $(format!("{:?}", $arg)),*].join(" "));
            }
            Ok(())
        }
    )*};
}
impl Sink for Discard {
    fn place(&mut self, _: &Placement) -> Take {
        self.placed += 1;
        Ok(())
    }
    discard! {
        surface(s: &Surface<'_>);
        ground(c: &TileChunk);
        ore(p: EntityProtoId, o: &Ore);
        inventory(u: u64, i: &Inventory<'_>);
        stack(u: u64, i: &Inventory<'_>, r: &ItemRow<'_>);
        fluid(u: u64, i: u32, f: FluidFill);
        fluid_member(u: u64, i: u32, s: u64, f: FluidFill);
        fluid_filter(u: u64, i: u32, f: FluidId);
        energy(u: u64, e: u64);
        heat(u: u64, t: f64);
        burning(u: u64, f: ItemId, q: QualityId, l: u64);
        filters(u: u64, f: &[SlotFilter]);
        wire(a: WireEnd, b: WireEnd);
        control(u: u64, c: &ControlBehavior<'_>);
        logistic_point(u: u64, p: &LogisticPoint<'_>, b: bool);
        belt(u: u64, b: &Belt<'_>);
        belt_line(u: u64, n: u8, l: i32);
        belt_item(u: u64, n: u8, a: i32, s: ItemStack);
        inserter(u: u64, i: &Inserter<'_>);
        crafter(u: u64, c: &CraftState);
        effects(u: u64, t: &Effects, b: u32);
        drill(u: u64, d: &Drill, p: u64, b: u64);
        lab_pack(u: u64, p: ItemId, q: QualityId, l: u64);
        roboport(u: u64, c: &LogisticCell);
        robot(u: u64, o: &[RobotOrder<'_>]);
        rail(u: u64, r: &Rail);
        rail_signal(u: u64, s: &RailSignal);
        train_stop(u: u64, n: &str, s: &TrainStop);
        rolling_stock(u: u64, s: &RollingStock);
        combinator(u: u64, p: Option<&CombinatorParams<'_>>, b: Option<&ControlBehavior<'_>>);
        loose_item(p: Pos, s: ItemStack);
        tree(s: u32, g: Option<u32>);
        cliff(w: &str);
        special(u: u64, e: &Entity<'_>);
        creature(u: u64, c: &Conduct);
        movement(u: u64, v: Velocity);
        silo(u: u64, s: &Silo);
        fluid_pool(s: u64, f: FluidFill);
        rail_segment(s: &RailSegment);
        rail_crossing(c: &RailCrossing);
        force(f: &Force<'_>);
        train(t: &Train<'_>);
        logistic_network(n: &LogisticNetwork<'_>);
        circuit_network(n: &CircuitNetwork);
        electric_network(n: &ElectricNetwork);
        platform(p: &Platform<'_>);
        travel(p: u32, t: &Travel);
        player(p: &Player<'_>);
        charted(c: &Charted);
        rules(r: &Rules);
        unit_group(g: &UnitGroup);
        pod(p: &Pod<'_>);
        location_requests(r: &LocationRequests<'_>);
        combat(c: &Combat<'_>);
        space(m: &SpaceMap<'_>);
    }
}
