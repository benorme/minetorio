//! Prototype tables: plain numbers the sim needs, in dense id-ordered rows.
//!
//! Effects and probabilities are integers so that folding them is exact:
//! effects in basis points (10_000 = 100 %), probabilities in 1/2^32, energy in
//! micro-joules and fluid amounts in 1/65536 unit. The remaining floats (speeds,
//! durations, temperatures) are inputs to cached integers, never sim state.

use crate::older::{Names, Rules, Taking};
use crate::snap::Snap;
use std::collections::BTreeMap;
use tp_base::*;

/// 100 % in effect units.
pub const BP: i32 = 10_000;
/// A certain event in probability units.
pub const CERTAIN: u64 = 1 << 32;

/// One unit of fluid.
pub const FLUID_ONE: u64 = 1 << 16;

/// Rows sorted by name; the row index is the id.
#[derive(Clone, Debug)]
pub struct Table<T> {
    names: Vec<String>,
    rows: Vec<T>,
}
impl<T> Default for Table<T> {
    fn default() -> Self {
        Table { names: Vec::new(), rows: Vec::new() }
    }
}
impl<T> Table<T> {
    /// Sorts by name, which fixes the ids. Names must be unique.
    pub fn new(mut entries: Vec<(String, T)>) -> Result<Self, String> {
        entries.sort_by(|a, b| a.0.cmp(&b.0));
        if let Some(w) = entries.windows(2).find(|w| w[0].0 == w[1].0) {
            return Err(format!("duplicate prototype name: {}", w[0].0));
        }
        let (names, rows) = entries.into_iter().unzip();
        Ok(Table { names, rows })
    }
    pub fn len(&self) -> usize {
        self.rows.len()
    }
    pub fn is_empty(&self) -> bool {
        self.rows.is_empty()
    }
    pub fn find(&self, name: &str) -> Option<usize> {
        self.names.binary_search_by(|n| n.as_str().cmp(name)).ok()
    }
    pub fn name(&self, i: usize) -> &str {
        &self.names[i]
    }
    pub fn get(&self, i: usize) -> Option<&T> {
        self.rows.get(i)
    }
    /// Change a row in place, for whoever fills the table. False if there is
    /// no such name.
    pub fn edit(&mut self, name: &str, change: impl FnOnce(&mut T)) -> bool {
        let row = self.find(name);
        if let Some(i) = row {
            change(&mut self.rows[i]);
        }
        row.is_some()
    }
    /// All rows with their names, to change.
    pub(crate) fn each(&mut self, mut change: impl FnMut(&str, &mut T)) {
        self.names.iter().zip(&mut self.rows).for_each(|(n, row)| change(n, row));
    }
    /// The rows that stay get other numbers.
    pub(crate) fn retain(&mut self, mut stays: impl FnMut(&mut T) -> bool) {
        let all = std::mem::take(&mut self.names).into_iter().zip(std::mem::take(&mut self.rows));
        (self.names, self.rows) = all.filter_map(|(n, mut row)| stays(&mut row).then_some((n, row))).unzip();
    }
    pub fn iter(&self) -> impl Iterator<Item = (&str, &T)> {
        self.names.iter().map(String::as_str).zip(&self.rows)
    }
}
impl<T> std::ops::Index<usize> for Table<T> {
    type Output = T;
    #[inline]
    fn index(&self, i: usize) -> &T {
        &self.rows[i]
    }
}
impl<T: Snap> Snap for Table<T> {
    fn put(&self, w: &mut Writer) {
        self.names.put(w);
        self.rows.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let t = Table { names: Snap::get(r)?, rows: Snap::get(r)? };
        if t.names.len() != t.rows.len() {
            return Err(SnapError::Invalid("table"));
        }
        Ok(t)
    }
    fn feed(&self, h: &mut Hasher64) {
        self.names.feed(h);
        self.rows.feed(h);
    }
}

/// Bits for which effects a machine or recipe accepts.
pub mod allow {
    pub const SPEED: u8 = 1;
    pub const CONSUMPTION: u8 = 2;
    pub const PRODUCTIVITY: u8 = 4;
    pub const QUALITY: u8 = 8;
    pub const POLLUTION: u8 = 16;
    pub const ALL: u8 = 31;
}

rule_struct! {
    /// Effect deltas in basis points.
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct Effects {
        pub speed: i32,
        pub consumption: i32,
        pub productivity: i32,
        pub quality: i32,
        pub pollution: i32,
    }
}
impl Effects {
    pub fn add(&mut self, o: &Effects) {
        self.speed += o.speed;
        self.consumption += o.consumption;
        self.productivity += o.productivity;
        self.quality += o.quality;
        self.pollution += o.pollution;
    }
    /// Keep only the effects in `mask` (see [`allow`]).
    pub fn masked(&self, mask: u8) -> Effects {
        let on = |bit, v| if mask & bit != 0 { v } else { 0 };
        Effects {
            speed: on(allow::SPEED, self.speed),
            consumption: on(allow::CONSUMPTION, self.consumption),
            productivity: on(allow::PRODUCTIVITY, self.productivity),
            quality: on(allow::QUALITY, self.quality),
            pollution: on(allow::POLLUTION, self.pollution),
        }
    }
    /// The effect kinds this helps with; a module is refused where one of these
    /// is not allowed.
    pub fn benefits(&self) -> u8 {
        let on = |c: bool, bit| if c { bit } else { 0 };
        on(self.speed > 0, allow::SPEED)
            | on(self.consumption < 0, allow::CONSUMPTION)
            | on(self.productivity > 0, allow::PRODUCTIVITY)
            | on(self.quality > 0, allow::QUALITY)
    }
    /// A module's effects at a given quality: helpful parts scale and are
    /// rounded down to a whole percent (a tenth for quality).
    pub fn at_quality(&self, power: i32) -> Effects {
        let up = |v: i32, step: i32| v * power / BP / step * step;
        let mut e = *self;
        if e.speed > 0 {
            e.speed = up(e.speed, 100);
        }
        if e.consumption < 0 {
            e.consumption = up(e.consumption, 100);
        }
        if e.productivity > 0 {
            e.productivity = up(e.productivity, 100);
        }
        if e.quality > 0 {
            e.quality = up(e.quality, 10);
        }
        e
    }
}

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct ItemProto {
        pub stack_size: u32,
        /// Micro-joules.
        pub fuel_value: u64,
        /// Bit set of fuel categories.
        pub fuel_mask: u64,
        pub burnt_result: ItemId,
        pub weight: f64,
        /// Zero if it does not spoil.
        pub spoil_ticks: u32,
        pub spoil_result: ItemId,
        pub places: EntityProtoId,
        pub is_module: bool,
        pub module: Effects,
        /// Rounds in one magazine; zero if it is not ammunition.
        pub magazine_size: u32,
        /// Uses of one item; zero if it does not wear out.
        pub durability: f64,
    }
}

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct FluidProto {
        pub default_temp: f64,
        pub max_temp: f64,
        /// Micro-joules per unit per degree, and per unit.
        pub heat_capacity: u64,
        pub fuel_value: u64,
    }
}

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct QualityProto {
        pub level: u32,
        /// Multiplier for machine speed, inventory size and helpful module
        /// effects, in basis points.
        pub power: i32,
        pub next: QualityId,
        /// Weight of the first step up from this quality, in 1/2^32.
        pub next_chance: u64,
        /// Chance of each further step once past this quality, in 1/2^32.
        pub chain_chance: u64,
    }
}

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct TileProto {
        /// Bit set of collision layers.
        pub mask: u64,
        /// Coarse kind of ground, for display: 0 unknown, 1 earth, 2 grass,
        /// 3 sand, 4 stone path, 5 concrete, 6 water, 7 other paving, 8 lava,
        /// 9 empty space.
        pub ground: u8,
        /// What is dropped here is gone: lava, and the space around a platform.
        pub swallows: bool,
        /// Items can lie here.
        pub holds: bool,
    }
}

rule_struct! {
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct Ingredient { pub item: ItemId, pub count: u32, pub no_stats: u32 }
}
rule_struct! {
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct Product {
        pub item: ItemId,
        pub min: u32,
        pub max: u32,
        /// Chance of one more, in 1/2^32.
        pub extra: u64,
        /// Independent chance to appear at all.
        pub chance: u64,
        /// Window on the roll shared by the whole craft: `[lo, hi)`.
        pub shared_lo: u64,
        pub shared_hi: u64,
        /// Part of the amount that productivity does not multiply.
        pub no_bonus: u32,
        pub no_stats: u32,
    }
}
impl Product {
    /// How many there are this time, of one that is not fixed. `shared` is the roll it has in common with the others.
    pub(crate) fn draw(&self, shared: u64, rng: &mut Rng) -> Option<u32> {
        if !(self.shared_lo..self.shared_hi).contains(&shared) || rng.next_u32() as u64 >= self.chance {
            return None;
        }
        let mut n = self.min;
        if self.max > self.min {
            n += rng.below(self.max - self.min + 1);
        }
        Some(n + (self.extra > 0 && (rng.next_u32() as u64) < self.extra) as u32)
    }

    pub fn plain(item: ItemId, count: u32) -> Product {
        Product {
            item,
            min: count,
            max: count,
            extra: 0,
            chance: CERTAIN,
            shared_lo: 0,
            shared_hi: CERTAIN,
            no_bonus: 0,
            no_stats: 0,
        }
    }
    /// True if there is at least one every time.
    pub(crate) fn is_sure(&self) -> bool {
        self.min > 0 && self.chance >= CERTAIN && self.shared_lo == 0 && self.shared_hi >= CERTAIN
    }
    /// True if every craft yields exactly `min`.
    pub fn is_fixed(&self) -> bool {
        self.min == self.max
            && self.extra == 0
            && self.chance >= CERTAIN
            && self.shared_lo == 0
            && self.shared_hi >= CERTAIN
    }
    /// The most one craft can yield, bonus cycles aside.
    pub fn most(&self) -> u32 {
        self.max + (self.extra > 0) as u32
    }
}
rule_struct! {
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct FluidIn { pub fluid: FluidId, pub amount: u64, pub min_temp: f64, pub max_temp: f64, pub no_stats: u64 }
}
impl FluidIn {
    /// Whether it takes the fluid as it comes.
    pub fn any_temp(&self) -> bool {
        self.min_temp < -1e6 && self.max_temp > 1e6
    }
}
rule_struct! {
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct FluidOut { pub fluid: FluidId, pub amount: u64, pub temp: f64, pub no_bonus: u64, pub no_stats: u64 }
}

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct RecipeProto {
        /// Bit set of crafting categories that can make this.
        pub categories: u64,
        /// Seconds at crafting speed 1.
        pub energy: f64,
        pub ingredients: Vec<Ingredient>,
        pub fluids_in: Vec<FluidIn>,
        pub products: Vec<Product>,
        pub fluids_out: Vec<FluidOut>,
        pub allowed: u8,
        /// Cap on the productivity bonus, basis points.
        pub max_productivity: i32,
        pub enabled: bool,
        pub hidden: bool,
        /// A player can make it with nothing but their hands.
        pub by_hand: bool,
        /// Copied onto a chest, it asks for what so many seconds of its work take; 0 for the usual, `tune::ORDER_SECONDS`.
        pub order_seconds: u32 [since form::COPYING, else 0],
    }
}

dense_id!(/// A kind of ore.
    ResourceId, u8);
dense_id!(TechId, u16);
ids!(ResourceId, TechId);

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct ResourceProto {
        /// Bit of its category, as in `EntityData::Drill::categories`.
        pub categories: u64,
        /// Seconds per cycle at mining speed 1.
        pub mining_time: f64,
        /// Item products. Empty if it yields only fluid.
        pub products: Vec<Product>,
        /// Mining it uses up a fluid.
        pub needs_fluid: bool,
        // --- fluids ---
        pub fluid: FluidId,
        /// As its prototype states it; see `tune::MINING_FLUID_SHARE`.
        pub fluid_amount: u64,
        /// Fluid products. Of infinite ones, `amount` is the yield at `normal`.
        pub fluids_out: Vec<FluidOut>,
        pub normal: u32,
        pub infinite: bool,
        /// For infinite ones: the least amount left (see `least`), and the loss
        /// per cycle.
        pub minimum: u32,
        pub depletion: u32,
    }
}

impl ResourceProto {
    /// How far an infinite one can fall that began with so much.
    pub(crate) fn least(&self, began: u32) -> u32 {
        self.minimum.max(began / crate::tune::WELL_FLOOR).max(1)
    }
}

rule_enum! {
    /// What finishing a technology does. Amounts are added per level; those of
    /// `bp` kind are basis points.
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub enum TechEffect {
        /// Opens something the sim holds nobody back from: a planet, a quality, a tool.
        0 => Other {},
        1 => HandSize { add: u32 },
        2 => BulkHandSize { add: u32 },
        3 => BeltStack { add: u32 },
        4 => MiningProductivity { bp: i32 },
        5 => LabSpeed { bp: i32 },
        6 => LabProductivity { bp: i32 },
        7 => RecipeProductivity { recipe: RecipeId, bp: i32 },
        // --- robots ---
        60 => RobotSpeed { bp: i32 },
        61 => RobotCargo { add: u32 },
        // --- world-fix ---
        80 => UnlockRecipe { recipe: RecipeId },
        // --- combat ---
        /// Of an ammunition category as in `AmmoSpec::category`.
        90 => AmmoDamage { category: u8, bp: i32 },
        91 => ShootingSpeed { category: u8, bp: i32 },
        92 => TurretDamage { turret: EntityProtoId, bp: i32 },
        93 => ArtilleryRange { bp: i32 },
        /// What is destroyed is planned anew for robots.
        94 => RebuildLosses {},
    }
}

rule_enum! {
    /// How a technology is come by. See `deeds.rs`.
    #[derive(Clone, Debug, PartialEq)]
    pub enum Trigger {
        /// By packs in labs.
        0 => Lab {},
        /// Once a force has made so many, by hand or in machines.
        1 => Make { item: ItemId, count: u32 },
        /// Once it has mined any of these.
        2 => Mine { ores: Vec<ResourceId>, things: Vec<EntityProtoId> },
        3 => Build { entity: EntityProtoId },
        4 => Platform {},
        /// By something the sim does not know.
        5 => Other {},
    }
}
impl Default for Trigger {
    fn default() -> Self {
        Trigger::Lab {}
    }
}

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct TechProto {
        pub trigger: Trigger,
        /// Packs per unit.
        pub packs: Vec<(ItemId, u32)>,
        /// Seconds per unit at lab speed 1.
        pub time: f64,
        /// Units for the first level, the second, and so on; the last repeats.
        pub units: Vec<u64>,
        /// Number of the first level, for display ("Drills 3").
        pub first_level: u32,
        /// How many levels there are.
        pub max_level: u32,
        pub needs: Vec<TechId>,
        pub effects: Vec<TechEffect>,
    }
}

impl TechProto {
    /// Whether it opens anything, or only makes what there is faster or richer.
    pub fn opens(&self) -> bool {
        self.effects.iter().any(|e| matches!(e, TechEffect::Other {} | TechEffect::UnlockRecipe { .. }))
    }
}

dense_id!(/// What sort of entity a prototype is ("inserter", "tree", ...).
    KindId, u16);
dense_id!(VirtualSignalId, u16);
dense_id!(EquipmentId, u16);
dense_id!(AsteroidChunkId, u16);
dense_id!(/// A planet or another place a platform can stop at.
    LocationId, u16);
dense_id!(/// A connection between two locations.
    RouteId, u16);
dense_id!(AmmoCategoryId, u16);
ids!(KindId, VirtualSignalId, EquipmentId, AsteroidChunkId, LocationId, RouteId, AmmoCategoryId);

/// Row of a table that so far only gives names their ids.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Named;
impl Snap for Named {
    fn put(&self, _: &mut Writer) {}
    fn get(_: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Named)
    }
    fn feed(&self, _: &mut Hasher64) {}
}

/// Values of `EnergySource::kind`.
pub mod source {
    pub const VOID: u8 = 0;
    pub const ELECTRIC: u8 = 1;
    pub const BURNER: u8 = 2;
    pub const HEAT: u8 = 3;
    pub const FLUID: u8 = 4;
}

rule_struct! {
    #[derive(Clone, Copy, Debug, Default, PartialEq)]
    pub struct EnergySource {
        pub kind: u8,
        /// Idle draw, micro-joules per tick.
        pub drain: u64,
        /// Useful share of the fuel's energy, basis points.
        pub effectivity: u32,
        pub fuel_mask: u64,
        pub fuel_slots: u16,
        pub burnt_slots: u16,
        /// Heat a new one comes with, in micro-joules. Arms only.
        pub start: u64,
    }
}

rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct CrafterProto {
        pub categories: u64,
        pub speed: f64,
        /// Working draw before effects, micro-joules per tick, idle draw excluded.
        pub usage: u64,
        pub source: EnergySource,
        pub module_slots: u16,
        pub allowed: u8,
        pub base: Effects,
        /// Picks its recipe from what is put in (furnaces and kin).
        pub auto_recipe: bool,
        pub fixed_recipe: RecipeId,
        /// Slot counts for auto-recipe machines.
        pub input_slots: u16,
        pub output_slots: u16,
        /// Where it puts its results by itself, from its centre. Zero if it does
        /// not, and arms fetch them.
        pub outlet: Pos,
    }
}

// --- robots ---
rule_struct! {
    /// Lengths are in 1/256 tile, power in micro-joules per tick.
    #[derive(Clone, Debug, Default)]
    pub struct RoboportProto {
        /// Half edges of its areas.
        pub logistic_radius: i32,
        /// Roboports connect when these areas touch.
        pub connection_radius: i32,
        pub construction_radius: i32,
        /// Distance at which robots queue for a pad.
        pub approach: u32,
        /// Draw without anyone charging, and power of one pad.
        pub usage: u64,
        pub charge_rate: u64,
        /// Pad positions relative to the centre.
        pub pads: Vec<Pos>,
        /// Stacks of robots and of repair kits.
        pub robot_slots: u16,
        pub material_slots: u16,
        /// Items that go in the material slots.
        pub kits: Vec<ItemId>,
        pub source: EnergySource,
    }
}
rule_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct RobotProto {
        pub construction: bool,
        /// Tiles per tick, and the most that research can make of it (zero for
        /// no limit).
        pub speed: f64,
        pub max_speed: f64,
        /// Micro-joules.
        pub max_energy: u64,
        pub energy_per_tick: u64,
        pub energy_per_tile: u64,
        /// Speed on an empty battery; zero: it crashes.
        pub slow: f64,
        /// Fractions of the battery.
        pub min_to_charge: f64,
        pub max_to_charge: f64,
        pub payload: u32,
        pub max_payload: u32,
    }
}

rule_enum! {
    /// Per-class numbers. Lengths are in 1/256 tile, power in micro-joules per tick.
    #[derive(Clone, Debug)]
    pub enum EntityData {
        0 => Inert {},
        /// `logistic`: 0 plain, then passive, active, storage, buffer, requester.
        1 => Chest { slots: u16, logistic: u8 },
        2 => Crafter { c: CrafterProto },
        /// `kind`: 0 belt, 1 underground, 2 splitter, 3 loader, 4 linked, 5 lane splitter.
        3 => Belt { kind: u8, speed: u32, max_distance: u8 },
        /// Rotation in turns per tick, extension in tiles per tick, and pickup
        /// and drop offsets for a north-facing machine.
        4 => Inserter {
            rotation: f64, extension: f64, pickup: Pos, drop: Pos, filter_slots: u16,
            bulk: bool, waits_full: bool, stack_bonus: u32, belt_stack: u32, move_energy: u64,
            turn_energy: u64, source: EnergySource
        },
        5 => Drill {
            speed: f64, radius: i32, categories: u64, usage: u64, source: EnergySource,
            module_slots: u16, allowed: u8, base: Effects, drop: Pos, drain_percent: u32
        },
        6 => Pole { wire_reach: i32, supply: i32 },
        7 => Solar { output: u64 },
        8 => Accumulator { capacity: u64, input: u64, output: u64 },
        /// `max_output` is zero when it follows from the fluid.
        9 => Generator { fluid_per_tick: u64, max_temp: f64, effectivity: f64, max_output: u64, source: EnergySource },
        10 => Boiler { usage: u64, target_temp: f64, source: EnergySource },
        11 => Reactor { usage: u64, neighbour_bonus: f64, source: EnergySource },
        12 => Lab {
            speed: f64, inputs: Vec<ItemId>, usage: u64, source: EnergySource,
            module_slots: u16, allowed: u8, base: Effects, drain_percent: u32
        },
        13 => Beacon {
            supply: i32, effectivity: f64, quality_bonus: f64, profile: Vec<f64>,
            usage: u64, source: EnergySource, module_slots: u16, allowed: u8
        },
        14 => Pump { rate: u64, usage: u64, source: EnergySource },
        // --- circuits ---
        /// `kind` as in `control::device`; `usage` while it works; `reach` of
        /// its wires.
        40 => Device { kind: u8, usage: u64, source: EnergySource, reach: i32 },
        // --- robots ---
        60 => Roboport { r: RoboportProto },
        /// Never placed; an item that `places` one is that robot.
        61 => Robot { r: RobotProto },
        // --- rail ---
        /// `kind` is a constant of `rail_geom::track`.
        70 => Track { kind: u8, elevated: bool },
        71 => RailSignal { chain: bool },
        72 => TrainStop {},
        73 => Stock { s: StockProto },
        // --- combat --- (`spec` is a place in a list of `CombatProtos`)
        /// `slots` for magazines of the categories in `ammo` (bits), of which
        /// automation keeps `stock`; or a fluid, 1/65536 unit per shot. The
        /// drain of `source` comes on top of what shooting takes.
        90 => Turret { spec: u16, slots: u16, ammo: u64, stock: u32, fluid_per_shot: u64, source: EnergySource },
        91 => Wall {},
        92 => Gate {},
        /// Radii in chunks; `near` is seen at once, a sector further out for
        /// every `sector` micro-joules (zero: none).
        93 => Radar { usage: u64, source: EnergySource, sector: u64, near: u8, far: u8 },
        94 => Nest { spec: u16 },
        /// Never placed: creatures are records of the combat crate.
        95 => Creature { spec: u16 },
        /// Dirty air takes it through so many stages, and `dies` says whether it
        /// is gone after the last or stays bare.
        96 => Tree { stages: u8 },
        // --- space ---
        /// Adds slots to the hub or landing pad it touches. With `unloads` arms
        /// can take from those through it.
        100 => CargoBay { slots: u16, unloads: bool },
        /// Its first two fluid boxes hold what it burns.
        101 => Thruster { low: crate::space_proto::ThrustPoint, high: crate::space_proto::ThrustPoint },
        102 => Collector { c: crate::space_proto::CollectorProto },
    }
}

// --- rail ---
/// Values of `StockProto::kind`.
pub mod stock {
    pub const ENGINE: u8 = 0;
    pub const CARGO: u8 = 1;
    pub const FLUID: u8 = 2;
    pub const ARTILLERY: u8 = 3;
}
rule_struct! {
    /// Rolling stock. Lengths in 1/256 tile, forces in 1/65536 of the
    /// prototype's unit.
    #[derive(Clone, Debug, Default)]
    pub struct StockProto {
        pub kind: u8,
        pub weight: u32,
        /// 1/2^24 tile per tick; zero sets no limit.
        pub max_speed: u32,
        pub braking_q16: u32,
        pub friction_q16: u32,
        pub air_q16: u32,
        pub joint_distance: u32,
        pub connection_distance: u32,
        /// Engines: rated power, micro-joules per tick, and their fuel.
        pub usage: u64,
        pub source: EnergySource,
        /// Cargo slots, and fluid capacity in 1/65536 unit.
        pub slots: u16,
        pub capacity: u64,
    }
}
rule_struct! {
    /// Path penalties in tiles, from the prototype data's utility constants,
    /// and what each fuel does to an engine.
    #[derive(Clone, Debug)]
    pub struct RailProto {
        pub pass_stop: u32,
        pub circuit_signal: u32,
        pub train_manual: u32,
        pub train_at_stop: u32,
        pub train_arriving_stop: u32,
        pub train_arriving_signal: u32,
        pub train_at_signal: u32,
        /// Per tick waited, 1/65536 tile.
        pub train_at_signal_per_tick_q16: u32,
        pub train_no_path: u32,
        pub train_no_schedule: u32,
        /// `(item, (acceleration, top speed))`, multipliers in 1/65536, sorted
        /// by item. Fuels not listed change nothing.
        pub fuels: Vec<(ItemId, (u32, u32))>,
    }
}
impl RailProto {
    pub(crate) fn tuning(&self) -> tp_rail::Tuning {
        tp_rail::Tuning {
            pass_stop: self.pass_stop,
            circuit_signal: self.circuit_signal,
            train_manual: self.train_manual,
            train_at_stop: self.train_at_stop,
            train_arriving_stop: self.train_arriving_stop,
            train_arriving_signal: self.train_arriving_signal,
            train_at_signal: self.train_at_signal,
            train_at_signal_per_tick_q16: self.train_at_signal_per_tick_q16,
            train_no_path: self.train_no_path,
            train_no_schedule: self.train_no_schedule,
            ..Default::default()
        }
    }
}
impl Default for RailProto {
    fn default() -> Self {
        let t = tp_rail::Tuning::default();
        RailProto {
            pass_stop: t.pass_stop,
            circuit_signal: t.circuit_signal,
            train_manual: t.train_manual,
            train_at_stop: t.train_at_stop,
            train_arriving_stop: t.train_arriving_stop,
            train_arriving_signal: t.train_arriving_signal,
            train_at_signal: t.train_at_signal,
            train_at_signal_per_tick_q16: t.train_at_signal_per_tick_q16,
            train_no_path: t.train_no_path,
            train_no_schedule: t.train_no_schedule,
            fuels: vec![],
        }
    }
}

rule_struct! {
    #[derive(Clone, Debug)]
    pub struct PipePort {
        /// Offset from the entity centre when facing north, 1/256 tile.
        pub pos: Pos,
        pub dir: Dir,
        /// Zero for a plain connection, else the reach of an underground one.
        pub underground: u8,
    }
}
rule_struct! {
    #[derive(Clone, Debug)]
    pub struct FluidBox {
        pub volume: u64,
        /// 0 none, 1 input, 2 output, 3 input and output.
        pub role: u8,
        pub filter: FluidId,
        /// A piece of the pipe: fluid passes through from one connection to the
        /// next. Else it only goes in, or only out, at each of them.
        pub through: bool [since form::FLUIDS, else false],
        pub ports: Vec<PipePort>,
    }
}

rule_struct! {
    #[derive(Clone, Debug)]
    pub struct EntityProto {
        /// Footprint in tiles when facing north.
        pub w: u8,
        pub h: u8,
        pub kind: KindId,
        /// The footprint turns with the direction.
        pub turns: bool,
        /// Claims its tiles. Rails and other overlapping things do not.
        pub solid: bool,
        /// Collision layers, compared with the tiles underneath.
        pub mask: u64,
        /// What mining it returns. A rock gives a different number each time.
        // Older worlds go on with the fixed number they had where the rules kept on the
        // computer do not have the thing.
        pub mined: Vec<Product> [was Vec<(ItemId, u32)>, before form::PLACING, |old| old.into_iter().map(|(item, n)| Product::plain(item, n)).collect()],
        pub fluid_boxes: Vec<FluidBox>,
        /// Things of one group may be built straight over each other, see `over.rs`.
        /// Zero is none.
        // Older worlds take it from the rules kept on the computer, by name; what those lack
        // is built over nothing, as it was.
        pub group: u16 [since form::OVER, else 0],
        pub data: EntityData,
    }
}
impl EntityProto {
    // --- rail ---
    pub(crate) fn stock(&self) -> Option<&StockProto> {
        if let EntityData::Stock { s } = &self.data { Some(s) } else { None }
    }
    /// The way it stands when it is to face `dir`. What the original gives no direction, a wall
    /// or a chest, stands one way only; a carriage faces as it rolls.
    pub fn stands(&self, dir: Dir) -> Dir {
        if self.turns || matches!(self.data, EntityData::Stock { .. }) { dir } else { Dir::N }
    }
    /// Belts, and whatever aims at a tile, only turn by quarters.
    pub(crate) fn turns_by_quarters(&self) -> bool {
        match &self.data {
            EntityData::Crafter { c } => c.outlet != Pos::new(0, 0),
            d => {
                use crate::entity::Class::*;
                matches!(crate::entity::Class::of(d), Belt | Loader | Inserter | Drill)
            }
        }
    }
    /// Footprint in tiles for a direction.
    pub fn size(&self, dir: Dir) -> (i32, i32) {
        if self.turns && dir.0 & 7 >= 4 {
            (self.h as i32, self.w as i32)
        } else {
            (self.w as i32, self.h as i32)
        }
    }
    /// By which turns the same thing may be built straight over itself, which only turns the one
    /// that stands there: a bit for each quarter to the right.
    pub fn turns_over(&self) -> u8 {
        let under = |b: &FluidBox| b.ports.iter().any(|p| p.underground != 0);
        match self.data {
            _ if self.group == 0 || !self.turns => 0,
            EntityData::Belt { kind: 1, .. } | EntityData::Track { .. } | EntityData::Chest { .. } => 0,
            // What works at something is turned by hand alone, or for its fluids. The last are
            // those of fusion, which have a way in and a way out.
            EntityData::Crafter { .. } | EntityData::Drill { .. } | EntityData::Reactor { .. } => 0,
            EntityData::Inert {} if self.fluid_boxes.len() > 1 => 0,
            // Turned by half they would be the same: gates, steam engines, tanks.
            EntityData::Gate {} | EntityData::Generator { fluid_per_tick: 1.., .. } => 0b1010,
            EntityData::Inert {} if self.w > 1 && self.points().is_none() => 0b1010,
            _ if self.fluid_boxes.iter().any(under) => 0b0100,
            _ => 0b1110,
        }
    }
    /// Where one that faces north puts things, or lets out its fluids, or the way what
    /// runs on it goes: an arrow on it points there. Nothing for what has no front, or
    /// is the same turned by half.
    pub fn points(&self) -> Option<Dir> {
        let toward = |p: Pos| match (p.x.abs() > p.y.abs(), p.x, p.y) {
            (_, 0, 0) => None,
            (true, x, _) => Some(if x > 0 { Dir::E } else { Dir::W }),
            (false, _, y) => Some(if y > 0 { Dir::S } else { Dir::N }),
        };
        let front = match &self.data {
            EntityData::Inserter { drop, .. } | EntityData::Drill { drop, .. } => toward(*drop),
            EntityData::Crafter { c } => toward(c.outlet),
            // It is seen by the trains it is for, so they go the other way.
            EntityData::RailSignal { .. } => Some(Dir::S),
            EntityData::Belt { .. } | EntityData::TrainStop {} | EntityData::Thruster { .. } | EntityData::Collector { .. } => Some(Dir::N),
            EntityData::Stock { s } => (s.kind == stock::ENGINE).then_some(Dir::N),
            EntityData::Track { kind, .. } => (*kind == crate::rail_geom::track::RAMP).then_some(Dir::N),
            EntityData::Device { .. } | EntityData::Turret { .. } | EntityData::Inert {} => (self.w != self.h).then_some(Dir::N),
            _ => None,
        };
        let open = || self.fluid_boxes.iter().flat_map(|b| b.ports.iter().map(|p| (p.pos, p.dir, b.role, b.filter, p.underground)));
        let mut out = open().filter(|p| p.2 == 2).map(|p| p.1);
        let outlet = out.next().filter(|d| out.all(|o| o == *d));
        let even = open().all(|p| open().any(|q| q == (Pos::new(-p.0.x, -p.0.y), p.1.opposite(), p.2, p.3, p.4)));
        // A pump lets out at its front what it takes in at its back, all in one box.
        let ahead = matches!(self.data, EntityData::Pump { .. }) || !even;
        front.or(outlet).or(ahead.then_some(Dir::N))
    }
}

rule_struct! {
    /// How far ahead automation stocks a machine.
    #[derive(Clone, Debug)]
    pub struct Tuning {
        pub overload_factor: f64,
        pub overload_min: u32,
        pub overload_max: u32,
    }
}
impl Default for Tuning {
    fn default() -> Self {
        Tuning { overload_factor: 1.0, overload_min: 2, overload_max: 100 }
    }
}

#[derive(Clone, Debug, Default)]
pub struct Prototypes {
    pub items: Table<ItemProto>,
    pub fluids: Table<FluidProto>,
    pub recipes: Table<RecipeProto>,
    pub qualities: Table<QualityProto>,
    pub tiles: Table<TileProto>,
    pub entities: Table<EntityProto>,
    pub resources: Table<ResourceProto>,
    pub techs: Table<TechProto>,
    pub kinds: Table<Named>,
    pub virtual_signals: Table<Named>,
    pub equipment: Table<Named>,
    pub asteroid_chunks: Table<Named>,
    pub locations: Table<Named>,
    pub routes: Table<Named>,
    pub ammo_categories: Table<Named>,
    pub tuning: Tuning,
    // --- circuits ---
    pub signals: crate::signals::SignalProtos,
    /// Robots: trash slots of requester and buffer chests, by prototype.
    pub trash_slots: BTreeMap<EntityProtoId, u16>,
    // --- rail ---
    pub rail: RailProto,
    /// `(item, recipe)` for single-ingredient recipes, sorted. Derived.
    by_input: Vec<(ItemId, RecipeId)>,
    /// Derived.
    max_supply: i32,
    /// Most any arm carries before research.
    pub(crate) max_hand: u32,
    // --- fluids ---
    pub plumbing: crate::plumbing::Plumbing,
    // --- world-fix ---
    pub extra: crate::extras::Extras,
    // --- combat ---
    pub combat: crate::combat_protos::CombatProtos,
    // --- space ---
    pub space: crate::space_proto::SpaceProtos,
    /// Which technologies unlock a recipe, sorted. Derived.
    unlocks: Vec<(RecipeId, TechId)>,
    /// Farthest any beacon reaches, in tiles. Derived.
    max_beacon_reach: i32,
    /// Nodes each entity makes. Derived.
    pub(crate) plans: Vec<Vec<crate::plumbing::NodePlan>>,
}

/// The stored tables, in their order. One that came later has a note, as in `tp_base::stored`.
macro_rules! columns {
    ($m:ident!($($to:tt)*)) => {
        $m!(
            ($($to)*)
            items, fluids, recipes, qualities, tiles, entities, resources, techs, kinds, virtual_signals, equipment,
            asteroid_chunks, locations, routes, ammo_categories, tuning, signals, trash_slots, plumbing, rail, extra,
            combat, space
        )
    };
}
impl Snap for Prototypes {
    fn put(&self, w: &mut Writer) {
        columns!(put_columns!(self, w, Snap));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut p = Prototypes { max_hand: 1, ..Default::default() };
        columns!(get_columns!(p, r, Snap));
        p.index();
        Ok(p)
    }
    fn feed(&self, h: &mut Hasher64) {
        columns!(feed_columns!(self, h, Snap));
    }
}
impl Rules for Prototypes {
    const BY_NAME: bool = true;
    fn rename(&mut self, n: &Names) -> bool {
        columns!(rename_columns!(self, n));
        true
    }
    fn take(&mut self, new: &Self, of: &Taking, paired: bool) {
        columns!(take_columns!(self, new, of, paired));
    }
}

impl Prototypes {
    /// Build the derived lookup tables. Call once after filling the rows.
    pub fn index(&mut self) {
        self.by_input.clear();
        self.combat.index(&self.entities); // combat
        self.plans = self.entities.iter().map(|(_, e)| crate::plumbing::plan_nodes(e)).collect();
        for i in 0..self.recipes.len() {
            let r = &self.recipes[i];
            if r.ingredients.len() == 1 && r.fluids_in.is_empty() && r.fluids_out.is_empty() {
                self.by_input.push((r.ingredients[0].item, RecipeId(i as u16)));
            }
        }
        self.by_input.sort_unstable();
        let best = (0..self.qualities.len()).max_by_key(|&q| self.qualities[q].level).map_or(QualityId(0), |q| QualityId(q as u8));
        self.max_supply = self.entities.iter().map(|(_, e)| self.reach_of_pole(&e.data, best).1).max().unwrap_or(0);
        // --- circuits ---
        let s = &self.signals;
        let sizes = [
            s.virtuals.len(), self.items.len(), self.fluids.len(), self.recipes.len(), self.entities.len(),
            self.locations.len(), self.asteroid_chunks.len(), self.qualities.len(),
        ];
        let levels: Vec<u32> = self.qualities.iter().map(|q| q.1.level).collect();
        self.signals.index(sizes, &levels);
        let hand = |e: &EntityProto| if let EntityData::Inserter { stack_bonus, .. } = e.data { 1 + stack_bonus } else { 1 };
        self.max_hand = self.entities.iter().map(|(_, e)| hand(e)).max().unwrap_or(1);
        // --- world-fix ---
        let reach = |e: &EntityProto| if let EntityData::Beacon { supply, .. } = e.data { supply / FX } else { 0 };
        self.max_beacon_reach = self.entities.iter().map(|(_, e)| reach(e)).max().unwrap_or(0);
        self.unlocks.clear();
        for (t, (_, p)) in self.techs.iter().enumerate() {
            for e in &p.effects {
                if let TechEffect::UnlockRecipe { recipe } = e {
                    self.unlocks.push((*recipe, TechId(t as u16)));
                }
            }
        }
        self.unlocks.sort_unstable();
    }
    pub(crate) fn max_beacon_reach(&self) -> i32 {
        self.max_beacon_reach
    }
    /// Technologies that unlock a recipe.
    pub fn unlocked_by(&self, r: RecipeId) -> impl Iterator<Item = TechId> + '_ {
        let from = self.unlocks.partition_point(|u| u.0 < r);
        self.unlocks[from..].iter().take_while(move |u| u.0 == r).map(|u| u.1)
    }

    /// The recipe an auto-recipe machine runs for `item`; lowest id wins.
    pub fn recipe_for_input(&self, categories: u64, item: ItemId) -> Option<RecipeId> {
        let from = self.by_input.partition_point(|e| e.0 < item);
        let mut same = self.by_input[from..].iter().take_while(|e| e.0 == item);
        same.find(|e| self.recipes[e.1.idx()].categories & categories != 0).map(|e| e.1)
    }

    /// How far a pole's wires reach and, from its middle to each side, the square
    /// it supplies. Each level of quality adds two tiles to the one and one tile to
    /// the other. Nothing for what is no pole.
    pub fn pole_reach(&self, proto: EntityProtoId, quality: QualityId) -> (i32, i32) {
        self.entities.get(proto.idx()).map_or((0, 0), |e| self.reach_of_pole(&e.data, quality))
    }
    fn reach_of_pole(&self, data: &EntityData, quality: QualityId) -> (i32, i32) {
        let EntityData::Pole { wire_reach, supply } = *data else { return (0, 0) };
        let level = self.qualities.get(quality.idx()).map_or(0, |q| q.level.min(64) as i32);
        (wire_reach + 2 * level * FX, supply + level * FX)
    }

    /// Largest supply reach of any pole.
    pub(crate) fn max_supply(&self) -> i32 {
        self.max_supply
    }

    /// Identifies a prototype set, for refusing mismatched peers.
    pub fn digest(&self) -> u64 {
        let mut h = Hasher64::default();
        self.feed(&mut h);
        h.finish()
    }

    /// Whether this is a pump that takes from the tile before it, not from a pipe.
    pub fn draws_from_ground(&self, id: EntityProtoId) -> bool {
        matches!(self.entities[id.idx()].data, EntityData::Pump { .. }) && !self.plans[id.idx()].iter().any(|b| b.takes)
    }

    pub fn item(&self, name: &str) -> Option<ItemId> {
        self.items.find(name).map(|i| ItemId(i as u16))
    }
    pub fn recipe(&self, name: &str) -> Option<RecipeId> {
        self.recipes.find(name).map(|i| RecipeId(i as u16))
    }
    pub fn entity(&self, name: &str) -> Option<EntityProtoId> {
        self.entities.find(name).map(|i| EntityProtoId(i as u16))
    }
    /// The plainest.
    pub fn base_quality(&self) -> QualityId {
        (0..self.qualities.len()).min_by_key(|&i| self.qualities[i].level).map_or(QualityId(0), |i| QualityId(i as u8))
    }
    pub fn quality(&self, name: &str) -> Option<QualityId> {
        self.qualities.find(name).map(|i| QualityId(i as u8))
    }
    /// The quality of all that is mined, found and made by itself. Qualities are
    /// numbered by name, so that it is rarely number zero.
    pub fn plain(&self) -> QualityId {
        self.signals.plain()
    }
    pub fn resource(&self, name: &str) -> Option<ResourceId> {
        self.resources.find(name).map(|i| ResourceId(i as u8))
    }
    pub fn tech(&self, name: &str) -> Option<TechId> {
        self.techs.find(name).map(|i| TechId(i as u16))
    }
    pub fn tile(&self, name: &str) -> Option<TileId> {
        self.tiles.find(name).map(|i| TileId(i as u16))
    }
}

/// Parse a power or energy string such as `75kW` or `5MJ`. Energy comes back in
/// micro-joules, power in micro-joules per tick, both rounded.
pub fn parse_energy(s: &str) -> Option<u64> {
    let s = s.trim();
    let (body, div) = match s.as_bytes().last()? {
        b'W' => (&s[..s.len() - 1], TICKS_PER_SECOND as f64),
        b'J' => (&s[..s.len() - 1], 1.0),
        _ => return None,
    };
    let scale = match body.as_bytes().last()? {
        b'k' | b'K' => 1e3,
        b'M' => 1e6,
        b'G' => 1e9,
        b'T' => 1e12,
        b'P' => 1e15,
        b'E' => 1e18,
        b'Z' => 1e21,
        b'Y' => 1e24,
        _ => 1.0,
    };
    let digits = if scale == 1.0 { body } else { &body[..body.len() - 1] };
    digits.trim().parse::<f64>().ok().map(|v| f2i(v * scale * 1e6 / div + 0.5).max(0) as u64)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn energy_strings() {
        assert_eq!(parse_energy("75kW"), Some(1_250_000_000));
        assert_eq!(parse_energy("5MJ"), Some(5_000_000_000_000));
        assert_eq!(parse_energy("60W"), Some(1_000_000));
        assert_eq!(parse_energy("0.4 kW"), Some(6_666_667));
        assert_eq!(parse_energy("12"), None);
        assert_eq!(parse_energy("kW"), None);
        assert_eq!(parse_energy(""), None);
    }

    #[test]
    fn module_quality_scales_only_the_helpful_parts() {
        let e = Effects { speed: 2000, consumption: 5000, quality: -100, ..Default::default() };
        let up = e.at_quality(13_000);
        assert_eq!((up.speed, up.consumption, up.quality), (2600, 5000, -100));
        let p = Effects { productivity: 400, speed: -500, ..Default::default() }.at_quality(13_000);
        assert_eq!((p.productivity, p.speed), (500, -500));
    }
}
