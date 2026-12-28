//! Typed records of a bundle. Field names follow `exporter/FORMAT.md`, which is
//! the reference for their meaning. Lengths are 1/256 tile, energy joules,
//! ticks absolute; an absent field holds its default.

use crate::de::{json_key, named, record, row, Cx, De, Json, Key, Map, Str, Unset};
use crate::names::*;
use serde::de::Deserializer;
use tp_base::*;

mod combat;
mod space;
pub use combat::*;
pub use space::*;

// --- shared values --------------------------------------------------------------

record! {
    /// A vector with an optional height.
    pub struct Point { x: i32, y: i32, z: Option<i32> }
}
impl Point {
    pub fn pos(&self) -> Pos {
        Pos::new(self.x, self.y)
    }
}
impl<'de> De<'de> for Pos {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        Point::de(d, cx).map(|p| p.pos())
    }
}

/// A reference to an entity.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Ref {
    /// Unit number, unique in the bundle.
    Unit(u64),
    /// An entity without one, by its exact place on the same surface.
    At { proto: EntityProtoId, pos: Pos },
}
impl Default for Ref {
    fn default() -> Self {
        Ref::Unit(0)
    }
}
impl Ref {
    pub fn unit(self) -> Option<u64> {
        match self {
            Ref::Unit(u) => Some(u),
            Ref::At { .. } => None,
        }
    }
}
record! {
    pub struct PlacedRef { name: EntityProtoId, x: i32, y: i32 }
}
impl<'de> De<'de> for Ref {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        struct V<'c, 'n>(&'c Cx<'n>);
        impl<'de> serde::de::Visitor<'de> for V<'_, '_> {
            type Value = Ref;
            fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                f.write_str("an entity reference")
            }
            #[inline]
            fn visit_u64<E>(self, v: u64) -> Result<Ref, E> {
                Ok(Ref::Unit(v))
            }
            fn visit_map<A: serde::de::MapAccess<'de>>(self, m: A) -> Result<Ref, A::Error> {
                let p = PlacedRef::de(serde::de::value::MapAccessDeserializer::new(m), self.0)?;
                Ok(Ref::At { proto: p.name, pos: Pos::new(p.x, p.y) })
            }
        }
        d.deserialize_any(V(cx))
    }
}

record! {
    pub struct Color { r: f64, g: f64, b: f64, a: f64 }
}
record! {
    pub struct ItemKind { name: ItemId, quality: QualityId }
}
record! {
    pub struct RecipeKind { name: RecipeId, quality: QualityId }
}
record! {
    pub struct EntityKind { name: EntityProtoId, quality: QualityId }
}
record! {
    /// `{name, quality, count, extra?}`
    pub struct Stack<'a> { name: ItemId, quality: QualityId, count: u32, extra: Option<Box<Extra<'a>>> }
}
impl Stack<'_> {
    pub fn stack(&self) -> ItemStack {
        ItemStack { item: self.name, quality: self.quality, count: self.count }
    }
}
row! {
    /// `[lead, name, quality, count, extra?]`; `lead` is a 1-based slot or a
    /// position on a belt line.
    pub struct ItemRow<'a> { lead: i32, item: ItemId, quality: QualityId, count: u32; extra: Option<Box<Extra<'a>>> }
}
impl ItemRow<'_> {
    pub fn stack(&self) -> ItemStack {
        ItemStack { item: self.item, quality: self.quality, count: self.count }
    }
}
record! {
    /// A tally in a network. What is available can be negative, when more is
    /// promised than is there.
    pub struct ItemCount { name: ItemId, quality: QualityId, count: i64 }
}
record! {
    /// What a stack has beyond name, quality and count.
    pub struct Extra<'a> {
        spoil_tick: Option<u64>, spoil_percent: Option<f64>, health: Option<f64>, ammo: Option<u32>,
        durability: Option<f64>, grid: Option<Box<Grid>>, tags: Option<Json<'a>>, label: Option<Str<'a>>,
        entity_color: Option<Color>,
    }
}
record! {
    pub struct Grid { width: u32, height: u32, equipment: Vec<Gear> }
}
record! {
    pub struct Gear {
        name: EquipmentId, quality: QualityId, slot_x: u32, slot_y: u32, energy: f64, shield: f64,
        burner: Option<Burner>,
    }
}
record! {
    pub struct Burner { fuel: Option<ItemKind>, remaining: f64, heat: f64 }
}

named! {
    pub enum Comparator: "" {
        Gt = ">", Lt = "<", Eq = "=", Ge = "≥" | ">=", Le = "≤" | "<=", Ne = "≠" | "!=",
    }
}
record! {
    /// Which of the two wires a condition or output looks at.
    pub struct Networks { red: bool, green: bool }
}

/// What a signal stands for.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord)]
pub enum SignalId {
    #[default]
    None,
    Item(ItemId),
    Fluid(FluidId),
    Virtual(VirtualSignalId),
    Recipe(RecipeId),
    Entity(EntityProtoId),
    Quality(QualityId),
    Location(LocationId),
    AsteroidChunk(AsteroidChunkId),
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Signal {
    pub id: SignalId,
    pub quality: Option<QualityId>,
    /// Only on signals used as filters.
    pub comparator: Option<Comparator>,
}
record! {
    pub struct SignalText<'a> {
        kind = "type": Option<Str<'a>>, name: Option<Str<'a>>, quality: Option<QualityId>,
        comparator: Option<Comparator>,
    }
}
impl<'de> De<'de> for Signal {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        let t = SignalText::de(d, cx)?;
        let id = match t.name {
            None => SignalId::None,
            Some(n) => match t.kind.as_deref() {
                None | Some("item") => SignalId::Item(Key::key(&n, cx)),
                Some("fluid") => SignalId::Fluid(Key::key(&n, cx)),
                Some("virtual") => SignalId::Virtual(Key::key(&n, cx)),
                Some("recipe") => SignalId::Recipe(Key::key(&n, cx)),
                Some("entity") => SignalId::Entity(Key::key(&n, cx)),
                Some("quality") => SignalId::Quality(Key::key(&n, cx)),
                Some("space-location") => SignalId::Location(Key::key(&n, cx)),
                Some("asteroid-chunk") => SignalId::AsteroidChunk(Key::key(&n, cx)),
                Some(other) => {
                    cx.unknown_value("signal type", other.into());
                    SignalId::None
                }
            },
        };
        Ok(Signal { id, quality: t.quality, comparator: t.comparator })
    }
}
record! {
    pub struct SignalCount { signal: Signal, count: i64 }
}
named! {
    pub enum Join: "" { And = "and", Or = "or" }
}
record! {
    pub struct Condition {
        first_signal: Option<Signal>, comparator: Option<Comparator>, second_signal: Option<Signal>,
        constant: Option<i64>, fulfilled: bool, first_signal_networks: Option<Networks>,
        second_signal_networks: Option<Networks>, compare_type: Option<Join>,
    }
}

/// `{name, quality?, comparator?}` or a plain name.
#[derive(Clone, Default, Debug)]
pub struct FilterText<'a> {
    pub name: Option<Str<'a>>,
    pub quality: Option<QualityId>,
    pub comparator: Option<Comparator>,
}
impl<'de> De<'de> for FilterText<'de> {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        struct V<'c, 'n>(&'c Cx<'n>);
        impl<'de> serde::de::Visitor<'de> for V<'_, '_> {
            type Value = FilterText<'de>;
            fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                f.write_str("a filter")
            }
            fn visit_borrowed_str<E>(self, v: &'de str) -> Result<Self::Value, E> {
                Ok(FilterText { name: Some(Str(v.into())), ..Default::default() })
            }
            fn visit_str<E>(self, v: &str) -> Result<Self::Value, E> {
                Ok(FilterText { name: Some(Str(v.to_string().into())), ..Default::default() })
            }
            fn visit_map<A: serde::de::MapAccess<'de>>(self, m: A) -> Result<Self::Value, A::Error> {
                let t = SignalText::de(serde::de::value::MapAccessDeserializer::new(m), self.0)?;
                Ok(FilterText { name: t.name, quality: t.quality, comparator: t.comparator })
            }
        }
        d.deserialize_any(V(cx))
    }
}
/// A filter on items. `item` is `NONE` for one that names only a quality.
#[derive(Clone, Copy, Debug, Default)]
pub struct ItemFilter {
    pub item: ItemId,
    pub quality: Option<QualityId>,
    pub comparator: Option<Comparator>,
}
impl<'de> De<'de> for ItemFilter {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        let t = FilterText::de(d, cx)?;
        let item = t.name.map_or(ItemId::NONE, |n| Key::key(&n, cx));
        Ok(ItemFilter { item, quality: t.quality, comparator: t.comparator })
    }
}
row! {
    pub struct SlotItemFilter { slot: u32, filter: ItemFilter }
}
row! {
    pub struct SlotFilterText<'a> { slot: u32, filter: FilterText<'a> }
}
/// What an entity's filter slot names; it depends on the entity.
#[derive(Clone, Copy, Debug)]
pub enum FilterTarget {
    Item(ItemId),
    /// Mining drills filter by ore.
    Ore(EntityProtoId),
    /// Asteroid collectors filter by chunk.
    AsteroidChunk(AsteroidChunkId),
}
#[derive(Clone, Copy, Debug)]
pub struct SlotFilter {
    pub slot: u32,
    pub what: FilterTarget,
    pub quality: Option<QualityId>,
    pub comparator: Option<Comparator>,
}

// --- parts of an entity ---------------------------------------------------------

row! {
    /// A world box; `turn` is its orientation when rotated.
    pub struct Box2 { x0: i32, y0: i32, x1: i32, y1: i32; turn: Option<u16> }
}
row! {
    pub struct Pair { a: i32, b: i32 }
}
row! {
    /// Tiles per tick.
    pub struct Velocity { x: f64, y: f64 }
}
record! {
    pub struct Effects { speed: f64, consumption: f64, productivity: f64, pollution: f64, quality: f64 }
}
record! {
    pub struct Inventory<'a> {
        /// `defines.inventory` number, meaningful for the entity's type only.
        index: u32,
        name: Str<'a>, size: u32, slots: Vec<ItemRow<'a>>,
        /// First blocked slot, 1-based.
        bar: Option<u32>,
        filters: Vec<SlotItemFilter>,
    }
}
row! {
    pub struct FluidLink { to: Ref, index: u32 }
}
named! {
    pub enum PortKind: "" { Normal = "normal", Underground = "underground", Linked = "linked" }
}
named! {
    pub enum PortFlow: "" { Input = "input", Output = "output", Both = "input-output" }
}
record! {
    /// An opening of a fluid box: the tile it is on and the tile it faces.
    pub struct Port {
        kind: Option<PortKind>, flow: Option<PortFlow>, x: i32, y: i32, to_x: i32, to_y: i32, target: Option<Ref>,
        /// Fluid index and 1-based port there.
        target_index: Option<u32>, target_port: Option<u32>,
    }
}
record! {
    pub struct FluidStore {
        index: u32, capacity: f64, name: FluidId, amount: f64, temperature: Option<f64>, filter: FluidId,
        /// The pool this belongs to; when present, the pool holds the truth.
        segment: Option<u64>,
        connections: Vec<FluidLink>, ports: Vec<Port>,
    }
}
named! {
    pub enum Connector: "" {
        PoleCopper = "pole_copper", CircuitRed = "circuit_red", CircuitGreen = "circuit_green",
        InputRed = "combinator_input_red", InputGreen = "combinator_input_green",
        OutputRed = "combinator_output_red", OutputGreen = "combinator_output_green",
        LeftCopper = "power_switch_left_copper", RightCopper = "power_switch_right_copper",
    }
}
named! {
    pub enum WireOrigin: "wire_origin" { Script = "script", Radars = "radars" }
}
row! {
    pub struct WireLink { to: Ref, connector: Connector; origin: Option<WireOrigin> }
}
record! {
    pub struct Wire { connector: Connector, network: Option<u64>, connections: Vec<WireLink> }
}
named! {
    pub enum LogisticMode: "logistic_mode" {
        None = "none", ActiveProvider = "active_provider", Storage = "storage", Requester = "requester",
        PassiveProvider = "passive_provider", Buffer = "buffer",
    }
}
record! {
    /// One slot of a section. All absent in an empty slot.
    pub struct SectionFilter<'a> {
        value: Option<Signal>, min: Option<i64>, max: Option<i64>, minimum_delivery_count: Option<i64>,
        import_from: Option<LocationId>, request_from: Option<Str<'a>>,
    }
}
named! {
    pub enum SectionKind: "logistic_section_type" {
        Manual = "manual", Circuit = "circuit_controlled", Transitional = "transitional_request_controlled",
        MissingMaterials = "request_missing_materials_controlled",
    }
}
record! {
    pub struct Section<'a> {
        index: u32, kind = "type": Option<SectionKind>, group: Option<Str<'a>>, active: bool, multiplier: f64,
        filters: Vec<SectionFilter<'a>>,
    }
}
record! {
    /// A request after adding up the sections.
    pub struct Request<'a> {
        index: u32, name: Option<Str<'a>>, kind = "type": Option<Str<'a>>, quality: Option<QualityId>,
        comparator: Option<Comparator>, count: i64, max_count: Option<i64>, minimum_delivery_count: Option<i64>,
        import_from: Option<LocationId>, request_from: Option<Json<'a>>,
    }
}
record! {
    pub struct LogisticPoint<'a> {
        member: u32, mode: Option<LogisticMode>, enabled: bool, exact: bool, trash_not_requested: bool,
        network: Option<u64>, sections: Vec<Section<'a>>, filters: Vec<Request<'a>>, deliver: Vec<ItemCount>,
        pickup: Vec<ItemCount>,
    }
}
record! {
    pub struct PlanStack { inventory: u32, stack: u32, count: Option<u32> }
}
record! {
    pub struct PlanItems { in_inventory: Vec<PlanStack>, grid_count: Option<u32> }
}
record! {
    pub struct Plan { id: Option<ItemKind>, items: PlanItems }
}

// --- circuit behaviour ----------------------------------------------------------

record! {
    pub struct DeciderOutput {
        signal: Option<Signal>, copy_count_from_input: bool, constant: Option<i64>, networks: Option<Networks>,
    }
}
record! {
    /// Parameters of any combinator; which fields are set depends on its type.
    pub struct CombinatorParams<'a> {
        operation: Option<Str<'a>>,
        // arithmetic
        first_signal: Option<Signal>, second_signal: Option<Signal>, first_constant: Option<i64>,
        second_constant: Option<i64>, output_signal: Option<Signal>, first_signal_networks: Option<Networks>,
        second_signal_networks: Option<Networks>,
        // decider
        conditions: Vec<Condition>, outputs: Vec<DeciderOutput>,
        // selector
        select_max: bool, index_signal: Option<Signal>, index_constant: Option<i64>, count_signal: Option<Signal>,
        random_update_interval: Option<i64>, quality_filter: Option<FilterText<'a>>,
        select_quality_from_signal: bool, quality_source_static: Option<Json<'a>>,
        quality_source_signal: Option<Signal>, quality_destination_signal: Option<Signal>,
    }
}
record! {
    /// Settings of an entity's circuit behaviour under their API names.
    pub struct ControlBehavior<'a> {
        kind = "type": Option<Str<'a>>, input_networks: Option<Networks>, output_networks: Option<Networks>,
        circuit_condition: Option<Condition>, circuit_enable_disable: bool, circuit_condition_enabled: bool,
        connect_to_logistic_network: bool, logistic_condition: Option<Condition>, disabled: bool,
        /// Raw; see `combinator` for the typed form.
        parameters: Option<Json<'a>>,
        signals_last_tick: Vec<SignalCount>, enabled: bool, sections: Vec<Section<'a>>,
        circuit_hand_read_mode: Option<Str<'a>>, circuit_read_hand_contents: bool, circuit_set_filters: bool,
        circuit_set_stack_size: bool, circuit_stack_control_signal: Option<Signal>, circuit_read_contents: bool,
        circuit_read_ingredients: bool, circuit_read_recipe_finished: bool, circuit_read_working: bool,
        circuit_recipe_finished_signal: Option<Signal>, circuit_set_recipe: bool,
        circuit_working_signal: Option<Signal>, include_in_crafting: bool, read_fuel: bool, read_ammo: bool,
        read_contents: bool, read_content: bool, read_contents_mode: Option<Str<'a>>, read_empty_slots: bool,
        empty_slots_signal: Option<Signal>, set_requests: bool, set_filter: bool, include_hands: bool,
        read_charge: bool, output_signal: Option<Signal>, enable_harvesting_condition: bool,
        enable_planting_condition: bool, harvesting_condition: Option<Condition>,
        planting_condition: Option<Condition>, read_temperature: bool, temperature_signal: Option<Signal>,
        circuit_read_resources: bool, resource_read_mode: Option<Str<'a>>, resource_read_targets: Vec<Ref>,
        circuit_read_transfers: bool, color_mode: Option<Str<'a>>, use_colors: bool, color: Option<Color>,
        red_signal: Option<Signal>, green_signal: Option<Signal>, blue_signal: Option<Signal>,
        orange_signal: Option<Signal>, rgb_signal: Option<Signal>, close_signal: bool, read_signal: bool,
        read_items_mode: Option<Str<'a>>, read_logistics: bool, read_robot_stats: bool,
        available_construction_output_signal: Option<Signal>, available_logistic_output_signal: Option<Signal>,
        roboport_count_output_signal: Option<Signal>, total_construction_output_signal: Option<Signal>,
        total_logistic_output_signal: Option<Signal>, read_launched: bool, launched_signal: Option<Signal>,
        read_mode: Option<Str<'a>>, mode: Option<Str<'a>>, universe_channel: Option<Json<'a>>,
        circuit_exclusive_mode_of_operation: Option<Str<'a>>, read_research_cost: bool,
        read_technology_level: bool, research_conditions: Option<Json<'a>>, set_research: bool,
        technology_level_signal: Option<Signal>, records: Option<Json<'a>>, circuit_parameters: Option<Json<'a>>,
        damage_taken_signal: Option<Signal>, read_damage_taken: bool, read_moving_from: bool,
        read_moving_to: bool, read_speed: bool, request_from: Option<Json<'a>>, send_to_platform: bool,
        speed_signal: Option<Signal>, input_left_condition: Option<Condition>,
        input_right_condition: Option<Condition>, output_left_condition: Option<Condition>,
        output_right_condition: Option<Condition>, set_input_side: bool, set_output_side: bool,
        priority_signal: Option<Signal>, read_from_train: bool, read_stopped_train: bool,
        read_trains_count: bool, send_to_train: bool, set_priority: bool, set_trains_limit: bool,
        stopped_train_signal: Option<Signal>, trains_count_signal: Option<Signal>,
        trains_limit_signal: Option<Signal>, ignore_unlisted_targets_condition: Option<Condition>,
        set_ignore_unlisted_targets: bool, set_priority_list: bool, open_gate: bool, read_sensor: bool,
    }
}

// --- parts of single classes ----------------------------------------------------

row! {
    /// A line of a belt piece; `line` is 1-based.
    pub struct LineLink { unit: u64, line: u8 }
}
record! {
    /// One transport line. Position 0 is the exit end.
    pub struct Line<'a> {
        len: i32,
        /// Front to back.
        items: Vec<ItemRow<'a>>,
        /// Links and length of the merged segment this line is part of, not of
        /// the piece.
        input_lines: Vec<LineLink>, output_lines: Vec<LineLink>, seg_len: i32,
    }
}
record! {
    pub struct Neighbours { inputs: Vec<Ref>, outputs: Vec<Ref> }
}
named! {
    pub enum BeltShape: "" { Straight = "straight", Left = "left", Right = "right" }
}
named! {
    pub enum Flow: "" { Input = "input", Output = "output" }
}
named! {
    pub enum Side: "" { Left = "left", None = "none", Right = "right" }
}
named! {
    pub enum FilterMode: "" { Whitelist = "whitelist", Blacklist = "blacklist", None = "none" }
}
named! {
    pub enum SpoilPriority: "" { None = "none", FreshFirst = "fresh-first", SpoiledFirst = "spoiled-first" }
}
row! {
    /// Science left in a lab's top pack.
    pub struct LabPack { pack: ItemId, durability: f64, quality: QualityId }
}
record! {
    pub struct LogisticCell {
        logistic_radius: f64, construction_radius: f64, connection_distance: f64, mobile: bool,
        transmitting: bool, logistic_robots: u32, construction_robots: u32, charging: Vec<Ref>, to_charge: Vec<Ref>,
    }
}
named! {
    pub enum RobotOrderKind: "robot_order_type" {
        Pickup = "pickup", Repair = "repair", Construct = "construct", Deconstruct = "deconstruct",
        DeliverItems = "deliver_items", Upgrade = "upgrade", ExplodeCliff = "explode_cliff", Deliver = "deliver",
        PickupItems = "pickup_items",
    }
}
record! {
    pub struct RobotOrder<'a> {
        kind = "type": Option<RobotOrderKind>, target: Option<Ref>, target_item: Option<ItemKind>,
        target_count: Option<i64>, item_to_place: Option<Stack<'a>>, secondary_target: Option<Ref>,
        secondary_spoil_priority: Option<Str<'a>>,
    }
}
named! {
    pub enum RailEnd: "rail_direction" { Front = "front", Back = "back" }
}
named! {
    pub enum Turn: "rail_connection_direction" { Straight = "straight", Left = "left", Right = "right" }
}
row! {
    pub struct RailLink { end: RailEnd, turn: Turn, to: Ref, to_end: RailEnd }
}
named! {
    pub enum RailLayer: "rail_layer" { Ground = "ground", Elevated = "elevated" }
}
row! {
    /// An end of a rail piece; `dir` points out of the piece.
    pub struct RailPoint { x: i32, y: i32, dir: u8, layer: RailLayer }
}
named! {
    /// Where a signal stands at a rail end. The second pair are positions only
    /// some pieces have.
    pub enum GuardSlot: "" { In = "in", Out = "out", SecondIn = "alternative_in", SecondOut = "alternative_out" }
}
row! {
    pub struct Guard { rail: Ref, end: RailEnd, slot: GuardSlot }
}
record! {
    /// `offset` runs from the piece's front end.
    pub struct StopOn { rail: Option<Ref>, towards: Option<RailEnd>, offset: i32 }
}
record! {
    pub struct SegmentEnd {
        rail: Option<Ref>, rail_end: Option<RailEnd>, in_signal: Option<Ref>, out_signal: Option<Ref>, stop: Option<Ref>,
    }
}
record! {
    /// A run of track without branch, signal or stop. `ends`: front, back.
    pub struct RailSegment { id: u64, length: i64, rails: Vec<Ref>, ends: Vec<SegmentEnd>, overlaps: Vec<u64> }
}
record! {
    /// Two pieces on one layer whose centre lines cross.
    pub struct RailCrossing { a: u64, b: u64, x: i32, y: i32, offset_a: i32, offset_b: i32 }
}
named! {
    pub enum SignalState: "signal_state" {
        Open = "open", Closed = "closed", Reserved = "reserved", ReservedByCircuit = "reserved_by_circuit_network",
    }
}
named! {
    pub enum ChainState: "chain_signal_state" {
        None = "none", AllOpen = "all_open", PartiallyOpen = "partially_open", NoneOpen = "none_open",
    }
}
record! {
    pub struct Coupled { front: Option<Ref>, back: Option<Ref> }
}
record! {
    pub struct WallNeighbours { north: Option<Ref>, east: Option<Ref>, south: Option<Ref>, west: Option<Ref> }
}
record! {
    pub struct Hatch { owner: Option<Ref>, busy: bool, reserved: bool }
}
named! {
    pub enum CargoGoal: "cargo_destination" {
        Invalid = "invalid", Orbit = "orbit", Station = "station", Surface = "surface", Platform = "space_platform",
    }
}
record! {
    pub struct CargoDestination<'a> {
        kind = "type": Option<CargoGoal>, station: Option<Ref>, hatch: Option<Json<'a>>, surface: Option<u32>,
        space_platform: Option<u32>, position: Option<Pos>, land_at_exact_position: bool,
        transform_launch_products: bool,
    }
}

// --- entities -------------------------------------------------------------------

/// A record that can say which of its fields nobody took.
macro_rules! drained_record {
    ($(#[$m:meta])* pub struct $N:ident<'a> { $($f:ident $(= $key:literal)?: $t:ty),* $(,)? }) => {
        record! { $(#[$m])* pub struct $N<'a> { $($f $(= $key)?: $t),* } }
        impl $N<'_> {
            /// Counts fields still set, which the record for `kind` has no
            /// place for.
            fn report_leftovers(&self, kind: &str, cx: &Cx) {
                $(if !self.$f.unset() {
                    cx.uncarried(json_key!($f $($key)?), kind);
                })*
            }
        }
    };
}
drained_record! {
    /// An entity line as written: every field of every type.
    pub struct RawEntity<'a> {
        id: Option<u64>, name: Option<EntityProtoId>, kind = "type": Option<TypeId>, x: Option<i32>, y: Option<i32>,
        dir: u8, quality: Option<QualityId>, force: Option<ForceId>, health: Option<f64>,
        to_be_deconstructed: bool, cliff_orientation: Option<Str<'a>>, tree_stage: Option<u32>, tree_grey: Option<u32>,
        // the shared part of everything but scenery
        orientation: Option<u16>, mirrored: bool, world_box = "box": Option<Box2>, tiles: Option<Pair>,
        status: Option<Str<'a>>, disabled_by_control_behavior: bool, disabled_by_recipe: bool,
        disabled_by_script: bool, frozen: bool, destructible: Option<bool>, minable_flag: Option<bool>,
        operable: Option<bool>, energy: Option<f64>, electric_buffer_size: Option<f64>, electric_networks: Vec<u64>,
        temperature: Option<f64>, speed_bonus: Option<f64>, productivity_bonus: Option<f64>,
        consumption_bonus: Option<f64>, pollution_bonus: Option<f64>, effects: Option<Box<Effects>>,
        beacons_count: Option<u32>, backer_name: Option<Str<'a>>, entity_label: Option<Str<'a>>,
        color: Option<Box<Color>>, tags: Option<Json<'a>>, link_id: Option<u32>, item_requests: Vec<Stack<'a>>,
        insert_plan: Vec<Plan>, removal_plan: Vec<Plan>, item_request_proxy: Option<Ref>,
        upgrade_to: Option<Box<EntityKind>>, inventories: Vec<Inventory<'a>>, fluids: Vec<FluidStore>,
        burner: Option<Box<Burner>>, filters: Vec<SlotFilterText<'a>>, grid: Option<Box<Grid>>, wires: Vec<Wire>,
        control_behavior: Option<Box<ControlBehavior<'a>>>, logistic_points: Vec<LogisticPoint<'a>>,
        logistic_sections: Vec<Section<'a>>, logistic_network: Option<u64>, request_from_buffers: bool,
        time_to_live: Option<u64>,
        // belts
        lines: Vec<Line<'a>>, belt_neighbours: Option<Box<Neighbours>>, belt_shape: Option<BeltShape>,
        belt_to_ground_type: Option<Flow>, underground_belt_neighbour: Option<Ref>, linked_belt_type: Option<Flow>,
        linked_belt_neighbour: Option<Ref>, splitter_filter: Option<Box<ItemFilter>>,
        splitter_input_priority: Option<Side>, splitter_output_priority: Option<Side>, loader_type: Option<Flow>,
        loader_container: Option<Ref>, loader_filter_mode: Option<FilterMode>,
        loader_belt_stack_size_override: Option<u32>,
        // inserters
        pickup_position: Option<Pos>, drop_position: Option<Pos>, pickup_target: Option<Ref>,
        drop_target: Option<Ref>, held_stack: Option<Box<Stack<'a>>>, held_stack_position: Option<Pos>,
        use_filters: bool, inserter_filter_mode: Option<FilterMode>, inserter_stack_size_override: Option<u32>,
        inserter_target_pickup_count: Option<u32>, inserter_spoil_priority: Option<SpoilPriority>,
        pickup_from_left_lane: bool, pickup_from_right_lane: bool,
        // crafting
        recipe: Option<Box<RecipeKind>>, is_crafting: bool, crafting_speed: Option<f64>,
        crafting_progress: Option<f64>, bonus_progress: Option<f64>, products_finished: Option<u64>,
        result_quality: Option<QualityId>, previous_recipe: Option<Box<RecipeKind>>, recipe_locked: bool,
        rocket_parts: Option<u32>, rocket_silo_status: Option<Str<'a>>, rocket: Option<Ref>,
        send_to_orbit_automatically: bool, use_transitional_requests: bool,
        transitional_request_target: Option<Json<'a>>,
        // mining and research
        mining_target: Option<Ref>, mining_progress: Option<f64>, bonus_mining_progress: Option<f64>,
        mining_time: Option<f64>, resources: Map<EntityProtoId, Vec<Pair>>,
        mining_area: Option<Box2>, mining_drill_filter_mode: Option<FilterMode>, lab_packs: Vec<LabPack>,
        // containers
        storage_filter: Option<Box<ItemFilter>>, infinity_container_filters: Option<Json<'a>>,
        remove_unfiltered_items: bool, proxy_target_entity: Option<Ref>, proxy_target_inventory: Option<u32>,
        // power, heat, fluids
        energy_generated_last_tick: Option<f64>, power_production: Option<f64>, power_usage: Option<f64>,
        input_flow_limit: Option<f64>, output_flow_limit: Option<f64>, electric_interface_mode: Option<Str<'a>>,
        heat_neighbours: Vec<Ref>, neighbour_bonus: Option<f64>, neighbour_connectable_connections: Option<Json<'a>>,
        pumped_last_tick: Option<f64>, valve_threshold_override: Option<f64>, pump_input_rail_targets: Vec<Ref>,
        pump_output_rail_targets: Vec<Ref>, beacon_receivers: Vec<Ref>,
        // robots
        logistic_cell: Option<Box<LogisticCell>>, robot_order_queue: Vec<RobotOrder<'a>>,
        // rail
        length: Option<i32>, rail_ends: Vec<RailPoint>, rail_segment: Option<u64>, signal_guards: Vec<Guard>,
        stop_on: Option<StopOn>, rail_length: Option<f64>, rail_links: Vec<RailLink>, inbound_signals: Vec<Ref>, outbound_signals: Vec<Ref>,
        signal_state: Option<SignalState>, chain_signal_state: Option<ChainState>, rail_layer: Option<RailLayer>,
        signal_rails: Vec<Ref>, child_signals: Vec<Ref>, connected_rail: Option<Ref>,
        connected_rail_direction: Option<RailEnd>, trains_limit: Option<u32>, trains_count: Option<u32>,
        train_reservations_count: Option<u32>, train_stop_priority: Option<u32>, train: Option<u64>,
        speed: Option<f64>, coupled: Option<Coupled>, is_headed_to_trains_front: bool,
        copy_color_from_train_stop: bool, enable_logistics_while_moving: bool, allow_dispatching_robots: bool,
        // circuit things
        power_switch_state: bool, always_on: bool, parameters: Option<Json<'a>>, alert_parameters: Option<Json<'a>>,
        combinator_description: Option<Str<'a>>, display_panel_text: Option<Json<'a>>,
        display_panel_icon: Option<Signal>, display_panel_always_show: bool, display_panel_show_in_chart: bool,
        radar_scan_progress: Option<f64>,
        // combat
        kills: Option<u64>, damage_dealt: Option<f64>, shooting_target: Option<Ref>, priority_targets: Option<Json<'a>>,
        ignore_unprioritised_targets: bool, relative_turret_orientation: Option<f64>,
        artillery_auto_targeting: bool, armed: bool, timeout: Option<u64>, is_opened: bool, is_opening: bool,
        is_closing: bool, wall_neighbours: Option<Box<WallNeighbours>>,
        // vehicles, characters, creatures
        torso_orientation: Option<f64>, autopilot_destinations: Vec<Pos>, follow_target: Option<Ref>,
        follow_offset: Option<Pos>, driver_is_gunner: bool, selected_gun_index: Option<u32>,
        vehicle_automatic_targeting_parameters: Option<Json<'a>>, crafting_queue: Option<Json<'a>>,
        crafting_queue_progress: Option<f64>, absorbed_pollution: Option<f64>, spawn_shift: Option<f64>,
        spawning_cooldown: Option<f64>, units: Vec<Ref>, combat_robot_owner: Option<Ref>,
        character_corpse_player_index: Option<u32>, character_corpse_tick_of_death: Option<u64>,
        // farms, platforms, cargo
        crane_destination_3d: Option<Point>, crane_end_position_3d: Option<Point>, owned_plants: Vec<Ref>,
        tick_grown: Option<u64>, cargo_bays: Vec<Ref>, cargo_bay_connection_owner: Option<Ref>,
        cargo_hatches: Vec<Hatch>, attached_cargo_pod: Option<Ref>, cargo_pod_destination: Option<Box<CargoDestination<'a>>>,
        cargo_pod_origin: Option<Ref>, cargo_pod_state: Option<Str<'a>>, procession_tick: Option<i64>,
        request_missing_construction_materials: bool, providing_to_other_platforms: bool,
        // since format 3
        creature: Option<Box<Conduct>>, movement: Option<Velocity>, silo: Option<Box<Silo>>,
        // markers and loose items
        ghost_name: Option<Str<'a>>, ghost_type: Option<Str<'a>>, ghost_unit_number: Option<u64>,
        proxy_target: Option<Ref>, stack: Option<Box<Stack<'a>>>,
    }
}

/// Lists fields of [`RawEntity`] that make up a class, with the code that
/// moves them there and visits their entity references.
macro_rules! classes {
    ($($(#[$m:meta])* pub struct $N:ident $(<$lt:lifetime>)? { $($f:ident: $t:ty),* $(,)? })*) => {$(
        $(#[$m])*
        #[derive(Clone, Default, Debug)]
        pub struct $N $(<$lt>)? { $(pub $f: $t),* }
        impl<'a> Part<'a> for $N $(<$lt>)? {
            fn take(r: &mut RawEntity<'a>) -> Self {
                $N { $($f: std::mem::take(&mut r.$f)),* }
            }
            fn refs(&self, f: &mut dyn FnMut(&'static str, Ref)) {
                $(self.$f.each(&mut |r| f(stringify!($f), r));)*
            }
        }
    )*};
}
trait Part<'a>: Sized {
    fn take(r: &mut RawEntity<'a>) -> Self;
    fn refs(&self, f: &mut dyn FnMut(&'static str, Ref));
}

/// Finds the entity references in a field's value.
trait Refs {
    fn each(&self, _: &mut dyn FnMut(Ref)) {}
}
impl Refs for Ref {
    fn each(&self, f: &mut dyn FnMut(Ref)) {
        f(*self)
    }
}
impl<T: Refs> Refs for Option<T> {
    fn each(&self, f: &mut dyn FnMut(Ref)) {
        if let Some(x) = self {
            x.each(f)
        }
    }
}
impl<T: Refs> Refs for Vec<T> {
    fn each(&self, f: &mut dyn FnMut(Ref)) {
        self.iter().for_each(|x| x.each(f))
    }
}
impl<T: Refs> Refs for Box<T> {
    fn each(&self, f: &mut dyn FnMut(Ref)) {
        (**self).each(f)
    }
}
macro_rules! refs {
    ($($t:ty: $($f:ident),*;)*) => {$(
        impl Refs for $t {
            fn each(&self, f: &mut dyn FnMut(Ref)) {
                $(self.$f.each(f);)*
            }
        }
    )*};
}
refs! {
    Neighbours: inputs, outputs; FluidStore: connections, ports; FluidLink: to; Port: target; Guard: rail; StopOn: rail; Wire: connections; WireLink: to;
    LogisticCell: charging, to_charge; RobotOrder<'_>: target, secondary_target; RailLink: to;
    Coupled: front, back; WallNeighbours: north, east, south, west; Hatch: owner; Silo: pod;
}
macro_rules! no_refs { ($($t:ty),* $(,)?) => { $(impl Refs for $t {})* }; }
no_refs! {
    bool, u16, u32, u64, i64, f64, Str<'_>, Json<'_>, Pos, Point, Pair, Box2, Color, Effects, Burner, Grid, Plan, Stack<'_>,
    EntityKind, RecipeKind, Inventory<'_>, SlotFilterText<'_>, ControlBehavior<'_>, LogisticPoint<'_>, Section<'_>,
    Line<'_>, BeltShape, Flow, Side, FilterMode, SpoilPriority, ItemFilter, QualityId, LabPack, SignalState,
    ChainState, RailLayer, RailEnd, RailPoint, i32, Velocity, Map<EntityProtoId, Vec<Pair>>, Signal, CargoDestination<'_>,
}

classes! {
    /// Fields any entity but scenery can have.
    pub struct Body<'a> {
        orientation: Option<u16>, mirrored: bool, world_box: Option<Box2>, tiles: Option<Pair>, status: Option<Str<'a>>,
        disabled_by_control_behavior: bool, disabled_by_recipe: bool, disabled_by_script: bool, frozen: bool,
        destructible: Option<bool>, minable_flag: Option<bool>, operable: Option<bool>,
        energy: Option<f64>, electric_buffer_size: Option<f64>, electric_networks: Vec<u64>,
        temperature: Option<f64>, speed_bonus: Option<f64>, productivity_bonus: Option<f64>,
        consumption_bonus: Option<f64>, pollution_bonus: Option<f64>, effects: Option<Box<Effects>>,
        beacons_count: Option<u32>, backer_name: Option<Str<'a>>, entity_label: Option<Str<'a>>,
        color: Option<Box<Color>>, tags: Option<Json<'a>>, link_id: Option<u32>, item_requests: Vec<Stack<'a>>,
        insert_plan: Vec<Plan>, removal_plan: Vec<Plan>, item_request_proxy: Option<Ref>,
        upgrade_to: Option<Box<EntityKind>>, inventories: Vec<Inventory<'a>>, fluids: Vec<FluidStore>,
        burner: Option<Box<Burner>>, grid: Option<Box<Grid>>, wires: Vec<Wire>,
        control_behavior: Option<Box<ControlBehavior<'a>>>, logistic_points: Vec<LogisticPoint<'a>>,
        logistic_sections: Vec<Section<'a>>, logistic_network: Option<u64>, request_from_buffers: bool,
        time_to_live: Option<u64>,
    }
    /// Belts, undergrounds, splitters, loaders, linked belts.
    pub struct Belt<'a> {
        lines: Vec<Line<'a>>, belt_neighbours: Option<Box<Neighbours>>, belt_shape: Option<BeltShape>,
        belt_to_ground_type: Option<Flow>, underground_belt_neighbour: Option<Ref>, linked_belt_type: Option<Flow>,
        linked_belt_neighbour: Option<Ref>, splitter_filter: Option<Box<ItemFilter>>,
        splitter_input_priority: Option<Side>, splitter_output_priority: Option<Side>, loader_type: Option<Flow>,
        loader_container: Option<Ref>, loader_filter_mode: Option<FilterMode>,
        loader_belt_stack_size_override: Option<u32>,
    }
    pub struct Inserter<'a> {
        pickup_position: Option<Pos>, drop_position: Option<Pos>, pickup_target: Option<Ref>,
        drop_target: Option<Ref>, held_stack: Option<Box<Stack<'a>>>, held_stack_position: Option<Pos>,
        use_filters: bool, inserter_filter_mode: Option<FilterMode>, inserter_stack_size_override: Option<u32>,
        inserter_target_pickup_count: Option<u32>, inserter_spoil_priority: Option<SpoilPriority>,
        pickup_from_left_lane: bool, pickup_from_right_lane: bool,
    }
    /// Assemblers, furnaces and kin, rocket silos.
    pub struct Crafter<'a> {
        recipe: Option<Box<RecipeKind>>, is_crafting: bool, crafting_speed: Option<f64>,
        crafting_progress: Option<f64>, bonus_progress: Option<f64>, products_finished: Option<u64>,
        result_quality: Option<QualityId>, previous_recipe: Option<Box<RecipeKind>>, recipe_locked: bool,
        drop_position: Option<Pos>, drop_target: Option<Ref>,
        rocket_parts: Option<u32>, rocket_silo_status: Option<Str<'a>>, rocket: Option<Ref>,
        send_to_orbit_automatically: bool, use_transitional_requests: bool,
        transitional_request_target: Option<Json<'a>>, cargo_hatches: Vec<Hatch>, silo: Option<Box<Silo>>,
    }
    /// Progress counts from 0 to `mining_time`, that of the target. `resources`
    /// lists every ore it reaches.
    pub struct Drill {
        mining_target: Option<Ref>, mining_progress: Option<f64>, bonus_mining_progress: Option<f64>,
        mining_time: Option<f64>, resources: Map<EntityProtoId, Vec<Pair>>,
        mining_area: Option<Box2>, mining_drill_filter_mode: Option<FilterMode>, drop_position: Option<Pos>,
        drop_target: Option<Ref>,
    }
    pub struct Lab { lab_packs: Vec<LabPack> }
    pub struct Container<'a> {
        storage_filter: Option<Box<ItemFilter>>, infinity_container_filters: Option<Json<'a>>,
        remove_unfiltered_items: bool, proxy_target_entity: Option<Ref>, proxy_target_inventory: Option<u32>,
    }
    /// Solar panels, accumulators, generators, boilers, reactors, heat pipes.
    pub struct Power<'a> {
        energy_generated_last_tick: Option<f64>, power_production: Option<f64>, power_usage: Option<f64>,
        input_flow_limit: Option<f64>, output_flow_limit: Option<f64>, electric_interface_mode: Option<Str<'a>>,
        heat_neighbours: Vec<Ref>, neighbour_bonus: Option<f64>, neighbour_connectable_connections: Option<Json<'a>>,
    }
    /// Pipes, tanks, pumps, valves.
    pub struct Plumbing {
        pumped_last_tick: Option<f64>, valve_threshold_override: Option<f64>, pump_input_rail_targets: Vec<Ref>,
        pump_output_rail_targets: Vec<Ref>,
    }
    pub struct Beacon { beacon_receivers: Vec<Ref> }
    pub struct Roboport { logistic_cell: Option<Box<LogisticCell>> }
    pub struct Robot<'a> { robot_order_queue: Vec<RobotOrder<'a>> }
    pub struct Rail {
        length: Option<i32>, rail_ends: Vec<RailPoint>, rail_segment: Option<u64>,
        rail_length: Option<f64>, rail_links: Vec<RailLink>, inbound_signals: Vec<Ref>, outbound_signals: Vec<Ref>,
    }
    pub struct RailSignal {
        signal_state: Option<SignalState>, chain_signal_state: Option<ChainState>, rail_layer: Option<RailLayer>,
        signal_rails: Vec<Ref>, child_signals: Vec<Ref>, signal_guards: Vec<Guard>,
    }
    /// The station name is `backer_name` in the shared part.
    pub struct TrainStop {
        stop_on: Option<StopOn>, connected_rail: Option<Ref>, connected_rail_direction: Option<RailEnd>, trains_limit: Option<u32>,
        trains_count: Option<u32>, train_reservations_count: Option<u32>, train_stop_priority: Option<u32>,
    }
    pub struct RollingStock {
        train: Option<u64>, speed: Option<f64>, coupled: Option<Coupled>, is_headed_to_trains_front: bool,
        copy_color_from_train_stop: bool, enable_logistics_while_moving: bool, allow_dispatching_robots: bool,
        artillery_auto_targeting: bool, relative_turret_orientation: Option<f64>, kills: Option<u64>,
        damage_dealt: Option<f64>,
    }
    /// Combinators, lamps, speakers, power switches, display panels, radars.
    pub struct Circuit<'a> {
        power_switch_state: bool, always_on: bool, parameters: Option<Json<'a>>, alert_parameters: Option<Json<'a>>,
        combinator_description: Option<Str<'a>>, display_panel_text: Option<Json<'a>>,
        display_panel_icon: Option<Signal>, display_panel_always_show: bool, display_panel_show_in_chart: bool,
        radar_scan_progress: Option<f64>,
    }
    /// Turrets and land mines.
    pub struct Turret<'a> {
        kills: Option<u64>, damage_dealt: Option<f64>, shooting_target: Option<Ref>, priority_targets: Option<Json<'a>>,
        ignore_unprioritised_targets: bool, relative_turret_orientation: Option<f64>,
        artillery_auto_targeting: bool, armed: bool, timeout: Option<u64>,
    }
    pub struct Wall {
        is_opened: bool, is_opening: bool, is_closing: bool, wall_neighbours: Option<Box<WallNeighbours>>,
    }
    /// Cars, walkers and characters.
    pub struct Vehicle<'a> {
        speed: Option<f64>, logistic_cell: Option<Box<LogisticCell>>, torso_orientation: Option<f64>,
        relative_turret_orientation: Option<f64>, autopilot_destinations: Vec<Pos>, follow_target: Option<Ref>,
        follow_offset: Option<Pos>, driver_is_gunner: bool, selected_gun_index: Option<u32>,
        vehicle_automatic_targeting_parameters: Option<Json<'a>>, crafting_speed: Option<f64>,
        crafting_queue: Option<Json<'a>>, crafting_queue_progress: Option<f64>, enable_logistics_while_moving: bool,
        allow_dispatching_robots: bool, character_corpse_player_index: Option<u32>,
        character_corpse_tick_of_death: Option<u64>,
    }
    /// Units, their nests, and segments of the large ones.
    pub struct Creature {
        speed: Option<f64>, absorbed_pollution: Option<f64>, spawn_shift: Option<f64>, spawning_cooldown: Option<f64>,
        units: Vec<Ref>, combat_robot_owner: Option<Ref>, creature: Option<Box<Conduct>>, movement: Option<Velocity>,
    }
    /// Agricultural towers and plants.
    pub struct Farm {
        crane_destination_3d: Option<Point>, crane_end_position_3d: Option<Point>, owned_plants: Vec<Ref>,
        tick_grown: Option<u64>,
    }
    /// Platform hubs, landing pads, cargo bays and pods, rockets, collectors,
    /// thrusters, asteroids.
    pub struct Space<'a> {
        cargo_bays: Vec<Ref>, cargo_bay_connection_owner: Option<Ref>, cargo_hatches: Vec<Hatch>, rocket: Option<Ref>,
        attached_cargo_pod: Option<Ref>, cargo_pod_destination: Option<Box<CargoDestination<'a>>>,
        cargo_pod_origin: Option<Ref>, cargo_pod_state: Option<Str<'a>>, procession_tick: Option<i64>,
        request_missing_construction_materials: bool, providing_to_other_platforms: bool, speed: Option<f64>,
        movement: Option<Velocity>,
    }
}

/// What a construction marker stands for.
#[derive(Clone, Copy, Debug)]
pub enum GhostOf {
    Entity(EntityProtoId),
    Tile(TileId),
}
#[derive(Clone, Debug, Default)]
pub struct Ghost {
    /// Absent on item request markers.
    pub of: Option<GhostOf>,
    pub ghost_unit_number: Option<u64>,
    pub proxy_target: Option<Ref>,
    /// A crafter's or inserter's settings carried by its marker.
    pub recipe: Option<Box<RecipeKind>>,
    pub drop_position: Option<Pos>,
    pub pickup_position: Option<Pos>,
}

/// The part of an entity its type decides.
#[derive(Clone, Debug)]
pub enum Class<'a> {
    /// Trees, rocks, fish, cliffs, remains: `cliff` is a cliff's shape.
    Scenery { cliff: Option<Str<'a>>, tree_stage: Option<u32>, tree_grey: Option<u32> },
    Belt(Belt<'a>),
    Inserter(Inserter<'a>),
    Crafter(Box<Crafter<'a>>),
    Drill(Drill),
    Lab(Lab),
    Container(Container<'a>),
    Pole,
    Power(Box<Power<'a>>),
    Plumbing(Plumbing),
    Beacon(Beacon),
    Roboport(Roboport),
    Robot(Robot<'a>),
    Rail(Rail),
    RailSignal(RailSignal),
    TrainStop(TrainStop),
    RollingStock(Box<RollingStock>),
    Combinator { circuit: Box<Circuit<'a>>, params: Option<Box<CombinatorParams<'a>>> },
    Circuit(Box<Circuit<'a>>),
    Turret(Box<Turret<'a>>),
    Wall(Wall),
    Vehicle(Box<Vehicle<'a>>),
    Creature(Creature),
    Farm(Box<Farm>),
    Space(Box<Space<'a>>),
    Ghost(Box<Ghost>),
    LooseItem(Option<Box<Stack<'a>>>),
    /// A type without a record of its own.
    Other,
}

#[derive(Clone, Debug)]
pub struct Entity<'a> {
    /// Unit number; absent on scenery and loose items.
    pub id: Option<u64>,
    pub proto: EntityProtoId,
    pub kind: TypeId,
    pub pos: Pos,
    pub dir: Dir,
    pub quality: QualityId,
    pub force: ForceId,
    /// Only when damaged.
    pub health: Option<f64>,
    pub to_be_deconstructed: bool,
    /// Absent on scenery.
    pub body: Option<Box<Body<'a>>>,
    pub filters: Vec<SlotFilter>,
    pub class: Class<'a>,
}

impl<'a> Entity<'a> {
    /// Sort a raw line into its class. `Err` when a field every entity must
    /// have is missing or out of range.
    pub(crate) fn from_raw(mut r: RawEntity<'a>, cx: &Cx) -> Result<Entity<'a>, String> {
        let names = cx.names;
        let missing = |f: &str| format!("entity without {f}");
        let kind = r.kind.take().ok_or_else(|| missing("type"))?;
        let ty = names.types.name(kind.0);
        if r.dir > 15 {
            return Err(format!("direction {} is out of range", r.dir));
        }
        let mut e = Entity {
            id: r.id.take(),
            proto: r.name.take().ok_or_else(|| missing("name"))?,
            kind,
            pos: Pos::new(r.x.take().ok_or_else(|| missing("x"))?, r.y.take().ok_or_else(|| missing("y"))?),
            dir: Dir(std::mem::take(&mut r.dir)),
            quality: r.quality.take().unwrap_or(names.normal),
            force: r.force.take().unwrap_or(names.neutral),
            health: r.health.take(),
            to_be_deconstructed: std::mem::take(&mut r.to_be_deconstructed),
            body: None,
            filters: Vec::new(),
            class: Class::Other,
        };
        if matches!(ty, "tree" | "simple-entity" | "fish" | "cliff" | "corpse") {
            e.class = Class::Scenery { cliff: r.cliff_orientation.take(), tree_stage: r.tree_stage.take(), tree_grey: r.tree_grey.take() };
            r.report_leftovers(ty, cx);
            return Ok(e);
        }
        let body = Body::take(&mut r);
        if let Some(s) = &body.status {
            if names.statuses.find(s).is_none() {
                cx.unknown_value("entity status", s.to_string());
            }
        }
        for i in &body.inventories {
            if !names.defines.has("inventory", &i.name) {
                cx.unknown_value("inventory", i.name.to_string());
            }
        }
        if let Some(k) = body.control_behavior.as_ref().and_then(|b| b.kind.as_ref()) {
            if !names.defines.has("control_behavior.type", k) {
                cx.unknown_value("control behavior type", k.to_string());
            }
        }
        e.filters = std::mem::take(&mut r.filters).into_iter().map(|s| slot_filter(s, ty, cx)).collect();
        e.class = class(&mut r, &body, ty, cx)?;
        e.body = Some(Box::new(body));
        r.report_leftovers(ty, cx);
        Ok(e)
    }

    /// Calls `f` with every entity this one points at, named by field.
    pub fn for_each_ref(&self, f: &mut dyn FnMut(&'static str, Ref)) {
        if let Some(b) = &self.body {
            b.refs(f);
        }
        match &self.class {
            Class::Belt(c) => c.refs(f),
            Class::Inserter(c) => c.refs(f),
            Class::Crafter(c) => c.refs(f),
            Class::Drill(c) => c.refs(f),
            Class::Container(c) => c.refs(f),
            Class::Power(c) => c.refs(f),
            Class::Plumbing(c) => c.refs(f),
            Class::Beacon(c) => c.refs(f),
            Class::Roboport(c) => c.refs(f),
            Class::Robot(c) => c.refs(f),
            Class::Rail(c) => c.refs(f),
            Class::RailSignal(c) => c.refs(f),
            Class::TrainStop(c) => c.refs(f),
            Class::RollingStock(c) => c.refs(f),
            Class::Turret(c) => c.refs(f),
            Class::Wall(c) => c.refs(f),
            Class::Vehicle(c) => c.refs(f),
            Class::Creature(c) => c.refs(f),
            Class::Farm(c) => c.refs(f),
            Class::Space(c) => c.refs(f),
            Class::Ghost(g) => g.proxy_target.each(&mut |r| f("proxy_target", r)),
            Class::Combinator { circuit, .. } | Class::Circuit(circuit) => circuit.refs(f),
            Class::Scenery { .. } | Class::Lab(_) | Class::Pole | Class::LooseItem(_) | Class::Other => {}
        }
    }
}

fn slot_filter(s: SlotFilterText<'_>, ty: &str, cx: &Cx) -> SlotFilter {
    let name = s.filter.name.as_deref();
    let what = match ty {
        "mining-drill" => FilterTarget::Ore(name.map_or(EntityProtoId::NONE, |n| Key::key(n, cx))),
        "asteroid-collector" => FilterTarget::AsteroidChunk(name.map_or(AsteroidChunkId::NONE, |n| Key::key(n, cx))),
        _ => FilterTarget::Item(name.map_or(ItemId::NONE, |n| Key::key(n, cx))),
    };
    SlotFilter { slot: s.slot, what, quality: s.filter.quality, comparator: s.filter.comparator }
}

/// Raw fields to the class for a prototype type.
fn class<'a>(r: &mut RawEntity<'a>, body: &Body<'a>, ty: &str, cx: &Cx) -> Result<Class<'a>, String> {
    Ok(match ty {
        "transport-belt" | "underground-belt" | "splitter" | "lane-splitter" | "loader" | "loader-1x1"
        | "linked-belt" => Class::Belt(Part::take(r)),
        "inserter" => Class::Inserter(Part::take(r)),
        "assembling-machine" | "furnace" | "rocket-silo" => Class::Crafter(Box::new(Part::take(r))),
        "mining-drill" => Class::Drill(Part::take(r)),
        "lab" => Class::Lab(Part::take(r)),
        "container" | "logistic-container" | "infinity-container" | "linked-container" | "temporary-container"
        | "proxy-container" => Class::Container(Part::take(r)),
        "electric-pole" => Class::Pole,
        "solar-panel" | "accumulator" | "generator" | "burner-generator" | "boiler" | "reactor" | "heat-pipe"
        | "heat-interface" | "fusion-generator" | "fusion-reactor" | "electric-energy-interface"
        | "lightning-attractor" => Class::Power(Box::new(Part::take(r))),
        "pipe" | "pipe-to-ground" | "storage-tank" | "infinity-pipe" | "pump" | "offshore-pump" | "valve" => {
            Class::Plumbing(Part::take(r))
        }
        "beacon" => Class::Beacon(Part::take(r)),
        "roboport" => Class::Roboport(Part::take(r)),
        "logistic-robot" | "construction-robot" => Class::Robot(Part::take(r)),
        "straight-rail" | "half-diagonal-rail" | "curved-rail-a" | "curved-rail-b" | "rail-ramp"
        | "elevated-straight-rail" | "elevated-half-diagonal-rail" | "elevated-curved-rail-a"
        | "elevated-curved-rail-b" | "legacy-straight-rail" | "legacy-curved-rail" => Class::Rail(Part::take(r)),
        "rail-signal" | "rail-chain-signal" => Class::RailSignal(Part::take(r)),
        "train-stop" => Class::TrainStop(Part::take(r)),
        "locomotive" | "cargo-wagon" | "fluid-wagon" | "artillery-wagon" | "infinity-cargo-wagon" => {
            Class::RollingStock(Box::new(Part::take(r)))
        }
        "arithmetic-combinator" | "decider-combinator" | "selector-combinator" | "constant-combinator" => {
            let raw = body.control_behavior.as_ref().and_then(|b| b.parameters);
            let params = match raw {
                Some(p) => Some(Box::new(crate::de::from_str(p.0.get(), cx).map_err(|e| e.to_string())?)),
                None => None,
            };
            Class::Combinator { circuit: Box::new(Part::take(r)), params }
        }
        "lamp" | "programmable-speaker" | "power-switch" | "display-panel" | "radar" => {
            Class::Circuit(Box::new(Part::take(r)))
        }
        "turret" | "ammo-turret" | "electric-turret" | "fluid-turret" | "artillery-turret" | "land-mine" => {
            Class::Turret(Box::new(Part::take(r)))
        }
        "wall" | "gate" => Class::Wall(Part::take(r)),
        "car" | "spider-vehicle" | "character" | "character-corpse" => Class::Vehicle(Box::new(Part::take(r))),
        "unit" | "unit-spawner" | "spider-unit" | "segment" | "segmented-unit" | "combat-robot" | "capture-robot" => {
            Class::Creature(Part::take(r))
        }
        "agricultural-tower" | "plant" => Class::Farm(Box::new(Part::take(r))),
        "space-platform-hub" | "cargo-landing-pad" | "cargo-bay" | "cargo-pod" | "asteroid-collector" | "thruster"
        | "asteroid" | "rocket-silo-rocket" | "rocket-silo-rocket-shadow" => Class::Space(Box::new(Part::take(r))),
        "entity-ghost" | "tile-ghost" | "item-request-proxy" => {
            let tile = r.ghost_type.take().is_some_and(|t| *t == *"tile");
            let of = r.ghost_name.take().map(|n| match tile {
                true => GhostOf::Tile(Key::key(&n, cx)),
                false => GhostOf::Entity(Key::key(&n, cx)),
            });
            Class::Ghost(Box::new(Ghost {
                of,
                ghost_unit_number: r.ghost_unit_number.take(),
                proxy_target: r.proxy_target.take(),
                recipe: r.recipe.take(),
                drop_position: r.drop_position.take(),
                pickup_position: r.pickup_position.take(),
            }))
        }
        "item-entity" => Class::LooseItem(r.stack.take()),
        _ => Class::Other,
    })
}

// --- surfaces -------------------------------------------------------------------

record! {
    pub struct DayParameters { dusk: f64, evening: f64, morning: f64, dawn: f64 }
}
record! {
    /// `id` is its unit number while it is awake.
    pub struct BodySegment { id: Option<u64>, name: EntityProtoId, x: i32, y: i32, orientation: u16 }
}
record! {
    /// A long creature. It and its segments are in no entity file.
    pub struct SegmentedUnit {
        id: u64, name: EntityProtoId, force: Option<ForceId>, health: f64, max_health: f64, speed: f64, target_speed: f64,
        /// Head first.
        body: Vec<Pos>,
        segments: Vec<BodySegment>,
    }
}
record! {
    pub struct Territory { chunks: Vec<Pair>, patrol: Vec<Pos>, units: Vec<u64> }
}
record! {
    pub struct Surface<'a> {
        index: u32, name: Str<'a>, planet: Option<LocationId>, platform: Option<u32>, chunks: Vec<Pair>,
        properties: Map<String, f64>, daytime: f64, daytime_parameters: Option<DayParameters>, always_day: bool,
        freeze_daytime: bool, ticks_per_day: Option<u64>, darkness: f64, min_brightness: f64,
        solar_power_multiplier: Option<f64>, wind_speed: f64, wind_orientation: f64, wind_orientation_change: f64,
        peaceful_mode: bool, no_enemies_mode: bool, pollutant_type: Option<Str<'a>>,
        has_global_electric_network: bool, global_electric_network: Option<u64>, global_effect: Option<Effects>,
        ignore_surface_conditions: bool, generate_with_lab_tiles: bool, map_gen_settings: Option<Json<'a>>,
        segmented_units: Vec<SegmentedUnit>, territories: Vec<Territory>,
    }
}

row! {
    pub struct TileAt { index: u16, palette: u16 }
}
record! {
    pub struct RawTiles {
        cx: Option<i32>, cy: Option<i32>, palette: Vec<TileId>, tiles: Vec<u16>, hidden: Vec<TileAt>,
        double_hidden: Vec<TileAt>, pollution: f64,
    }
}
/// One chunk of ground.
#[derive(Clone, Debug)]
pub struct TileChunk {
    pub cx: i32,
    pub cy: i32,
    /// 1024 tiles, row by row from the north-west corner.
    pub tiles: Vec<TileId>,
    /// `(index, tile)` remembered under placed tiles, one and two layers down.
    pub hidden: Vec<(u16, TileId)>,
    pub double_hidden: Vec<(u16, TileId)>,
    pub pollution: f64,
}
/// Tiles in a chunk.
pub const CHUNK_TILES: usize = (CHUNK * CHUNK) as usize;

impl TileChunk {
    pub(crate) fn from_raw(r: RawTiles) -> Result<TileChunk, String> {
        let (Some(cx), Some(cy)) = (r.cx, r.cy) else { return Err("tile chunk without cx or cy".into()) };
        if r.tiles.len() != CHUNK_TILES {
            return Err(format!("{} tiles in a chunk instead of {CHUNK_TILES}", r.tiles.len()));
        }
        let tile = |i: u16| r.palette.get(i as usize).copied().ok_or_else(|| format!("tile {i} is not in the palette"));
        let under = |rows: &[TileAt]| {
            let row = |t: &TileAt| match (t.index as usize) < CHUNK_TILES {
                true => Ok((t.index, tile(t.palette)?)),
                false => Err(format!("hidden tile index {} is out of range", t.index)),
            };
            rows.iter().map(row).collect::<Result<Vec<_>, String>>()
        };
        let mut tiles = Vec::with_capacity(CHUNK_TILES);
        for &i in &r.tiles {
            tiles.push(tile(i)?);
        }
        let (hidden, double_hidden) = (under(&r.hidden)?, under(&r.double_hidden)?);
        Ok(TileChunk { cx, cy, tiles, hidden, double_hidden, pollution: r.pollution })
    }
}

row! {
    /// `initial` is present on endless deposits.
    pub struct Ore { x: i32, y: i32, amount: u64; initial: Option<u64> }
}
record! {
    pub struct OreChunk { cx: i32, cy: i32, resources: Map<EntityProtoId, Vec<Ore>> }
}
record! {
    /// Joined pipes sharing one pool.
    pub struct FluidSegment {
        id: u64, capacity: f64, name: FluidId, amount: f64, temperature: Option<f64>, filter: FluidId,
    }
}

// --- global files ---------------------------------------------------------------

record! {
    pub struct Technology { researched: bool, level: u32, enabled: bool, saved_progress: f64 }
}
record! {
    pub struct Relation { friend: bool, cease_fire: bool }
}
record! {
    pub struct ItemFlow { produced: Map<ItemId, f64>, consumed: Map<ItemId, f64> }
}
record! {
    pub struct FluidFlow { produced: Map<FluidId, f64>, consumed: Map<FluidId, f64> }
}
record! {
    /// The three parts of `evolution` are accumulated amounts, not shares: it is
    /// s / (1 + s) of their sum s. Since format 3.
    pub struct ForceSurface {
        evolution: f64, evolution_by_time: f64, evolution_by_pollution: f64, evolution_by_killing_spawners: f64,
        spawn: Pos, items: ItemFlow, fluids: FluidFlow,
    }
}
record! {
    pub struct LogisticGroup<'a> { name: Str<'a>, kind = "type": Option<Str<'a>>, filters: Vec<SectionFilter<'a>> }
}
record! {
    pub struct Force<'a> {
        name: ForceId, index: u32, technologies: Map<TechId, Technology>, current_research: TechId,
        previous_research: TechId, research_progress: f64, research_queue: Vec<TechId>, enabled_recipes: Vec<RecipeId>,
        recipe_productivity: Map<RecipeId, f64>, ammo_damage_modifiers: Map<AmmoCategoryId, f64>,
        gun_speed_modifiers: Map<AmmoCategoryId, f64>, turret_attack_modifiers: Map<EntityProtoId, f64>,
        qualities: Vec<QualityId>, space_locations: Vec<LocationId>, relations: Map<ForceId, Relation>,
        logistic_groups: Vec<LogisticGroup<'a>>,
        /// By surface index.
        surfaces: Map<u32, ForceSurface>,
        items_launched: Option<Json<'a>>, rockets_launched: f64,
        // bonuses
        inserter_stack_size_bonus: f64, bulk_inserter_capacity_bonus: f64, belt_stack_size_bonus: f64,
        mining_drill_productivity_bonus: f64, laboratory_speed_modifier: f64, laboratory_productivity_bonus: f64,
        worker_robots_speed_modifier: f64, worker_robots_battery_modifier: f64, worker_robots_storage_bonus: f64,
        beacon_distribution_modifier: f64, train_braking_force_bonus: f64, artillery_range_modifier: f64,
        cargo_landing_pad_limit: f64, max_cargo_bay_unloading_distance: f64, manual_crafting_speed_modifier: f64,
        manual_mining_speed_modifier: f64, character_build_distance_bonus: f64, character_health_bonus: f64,
        character_inventory_slots_bonus: f64, character_item_drop_distance_bonus: f64,
        character_item_pickup_distance_bonus: f64, character_loot_pickup_distance_bonus: f64,
        character_reach_distance_bonus: f64, character_resource_reach_distance_bonus: f64,
        character_running_speed_modifier: f64, character_trash_slot_count: f64, maximum_following_robot_count: f64,
        following_robots_lifetime_modifier: f64, deconstruction_time_to_live: f64,
        max_successful_attempts_per_tick_per_construction_queue: f64,
        max_failed_attempts_per_tick_per_construction_queue: f64,
        // unlocks and switches
        research_enabled: bool, mining_with_fluid: bool, circuit_network_enabled: bool,
        cliff_deconstruction_enabled: bool, unlock_logistic_network: bool, unlock_travel_to_space_platforms: bool,
        vehicle_logistics: bool, rail_planner_allow_elevated_rails: bool, rail_support_on_deep_oil_ocean: bool,
        character_logistic_requests: bool, create_ghost_on_entity_death: bool, friendly_fire: bool,
    }
}

record! {
    pub struct WaitCondition<'a> {
        kind = "type": Option<Str<'a>>, compare_type: Option<Join>, ticks: Option<u64>, condition: Option<Condition>,
        station: Option<Str<'a>>, damage: Option<f64>, planet: Option<LocationId>,
    }
}
record! {
    /// A stop: a station name for trains, a place's name for platforms.
    pub struct ScheduleRecord<'a> {
        station: Option<Str<'a>>, rail: Option<Ref>, rail_direction: Option<RailEnd>,
        wait_conditions: Vec<WaitCondition<'a>>, temporary: bool, created_by_interrupt: bool, allows_unloading: bool,
    }
}
record! {
    pub struct Interrupt<'a> {
        name: Option<Str<'a>>, conditions: Vec<WaitCondition<'a>>, targets: Vec<ScheduleRecord<'a>>,
        inside_interrupt: bool,
    }
}
record! {
    pub struct Schedule<'a> {
        /// 1-based.
        current: u32,
        group: Option<Str<'a>>, records: Vec<ScheduleRecord<'a>>, interrupts: Vec<Interrupt<'a>>,
        ticks_in_station: Option<u64>, tick_of_last_activity: Option<u64>, tick_of_last_schedule_change: Option<u64>,
    }
}
named! {
    pub enum TrainState: "train_state" {
        OnThePath = "on_the_path", NoSchedule = "no_schedule", NoPath = "no_path", ArriveSignal = "arrive_signal",
        WaitSignal = "wait_signal", ArriveStation = "arrive_station", WaitStation = "wait_station",
        ManualControlStop = "manual_control_stop", ManualControl = "manual_control",
        DestinationFull = "destination_full",
    }
}
record! {
    pub struct TrainEnd {
        rail: Option<Ref>, rail_direction: Option<RailEnd>, x: i32, y: i32, dir: u8, layer: Option<RailLayer>,
    }
}
record! {
    pub struct Locomotives { front_movers: Vec<Ref>, back_movers: Vec<Ref> }
}
record! {
    pub struct TrainPath {
        /// 1-based.
        current: u32,
        is_front: bool, rails: Vec<Ref>, total_distance: f64, travelled_distance: f64,
    }
}
row! {
    /// A place on a rail, from the piece's front end.
    pub struct OnRail { rail: Ref, offset: i32 }
}
record! {
    /// Joints of a carriage: the one nearer the train's head, and the other.
    pub struct CarriageTrack { id: u64, front: OnRail, back: OnRail, off_track: f64 }
}
record! {
    pub struct Train<'a> {
        id: u64, surface: Option<u32>, force: Option<ForceId>, state: Option<TrainState>, manual_mode: bool, speed: f64,
        weight: f64, group: Option<Str<'a>>, max_forward_speed: f64, max_backward_speed: f64,
        /// Front to back.
        carriages: Vec<Ref>,
        /// In the order of `carriages`.
        carriage_track: Vec<CarriageTrack>,
        /// Every piece under the train, head to tail.
        rails: Vec<Ref>,
        locomotives: Locomotives, front_end: Option<TrainEnd>, back_end: Option<TrainEnd>, station: Option<Ref>,
        signal: Option<Ref>, path_end_stop: Option<Ref>, path: Option<TrainPath>, schedule: Option<Schedule<'a>>,
    }
}
record! {
    pub struct LogisticNetwork<'a> {
        id: u64, force: ForceId, surface: u32, name: Option<Str<'a>>, cells: Vec<Ref>, robot_limit: Option<u64>,
        all_logistic_robots: u64, all_construction_robots: u64, available_logistic_robots: u64,
        available_construction_robots: u64,
        /// Stock minus what robots were sent to collect, and those pickups.
        contents: Vec<ItemCount>,
        reserved: Vec<ItemCount>,
    }
}
named! {
    pub enum WireColor: "wire_type" { Red = "red", Green = "green", Copper = "copper" }
}
row! {
    pub struct Member { entity: Ref, connector: Connector }
}
record! {
    pub struct CircuitNetwork {
        id: u64, surface: u32, wire: Option<WireColor>, signals: Vec<SignalCount>, members: Vec<Member>,
    }
}
record! {
    pub struct PowerFlow {
        accumulator_capacity: f64, accumulator_energy: f64, consumption_satisfaction: f64, lamp_satisfaction: f64,
        maximum_consumption: f64, maximum_production: f64, primary_demand: f64, primary_demand_usage: f64,
        primary_output: f64, primary_output_usage: f64, production_satisfaction: f64, secondary_demand: f64,
        secondary_demand_usage: f64, secondary_output: f64, secondary_output_usage: f64, solar_output: f64,
        solar_output_usage: f64, tertiary_demand: f64, tertiary_demand_usage: f64, tertiary_output: f64,
        tertiary_output_usage: f64, total_transfer: f64,
    }
}
record! {
    pub struct Accumulators { capacity: f64, energy: f64 }
}
record! {
    pub struct ElectricNetwork {
        id: u64, surface: u32,
        /// Lowest id among networks joined through closed switches; `flow` is
        /// for that whole group.
        group: u64,
        flow: Option<PowerFlow>, accumulators: Option<Accumulators>,
    }
}
named! {
    pub enum PlatformState: "space_platform_state" {
        WaitingForStarterPack = "waiting_for_starter_pack", StarterPackRequested = "starter_pack_requested",
        StarterPackOnTheWay = "starter_pack_on_the_way", OnThePath = "on_the_path",
        WaitingForDeparture = "waiting_for_departure", NoSchedule = "no_schedule", NoPath = "no_path",
        WaitingAtStation = "waiting_at_station", Paused = "paused",
    }
}
record! {
    pub struct FloatingChunk { name: AsteroidChunkId, position: Pos, movement: Velocity }
}
record! {
    pub struct EjectedItem {
        item: ItemKind, position: Pos, movement: Velocity, creation_tick: u64, expiration_tick: u64,
        platform_speed_at_creation: f64,
    }
}
record! {
    pub struct DamagedTile { position: Pos, damage: f64 }
}
record! {
    pub struct Platform<'a> {
        index: u32, name: Str<'a>, force: ForceId, surface: Option<u32>, hub: Option<Ref>, state: Option<PlatformState>,
        paused: bool, speed: f64, weight: f64, location: LocationId, connection: RouteId, distance: Option<f64>,
        last_location: LocationId, schedule: Option<Schedule<'a>>, damaged_tiles: Vec<DamagedTile>,
        ejected_items: Vec<EjectedItem>, asteroid_chunks: Vec<FloatingChunk>, completed_trips: u64,
        scheduled_for_deletion: u64,
        /// Since format 3.
        travel: Option<Travel>,
    }
}
record! {
    pub struct Player<'a> {
        index: u32, force: ForceId, surface: u32, x: i32, y: i32, connected: bool, inventories: Vec<Inventory<'a>>,
    }
}
record! {
    /// Chunks of a surface that a force has seen.
    pub struct Charted { surface: u32, force: ForceId, chunks: Vec<Pair> }
}
