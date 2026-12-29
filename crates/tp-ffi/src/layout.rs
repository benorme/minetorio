//! Byte layouts that cross the C ABI. Everything is little-endian and packed;
//! readers must not assume alignment.
//!
//! Actions and events are not laid out here: `tp-sim` owns their encoding and
//! it crosses unchanged. The constants below only name its tags. Tests check
//! them against `tp-sim`, `include/throughput.h` and `mod/.../nat/Layout.java`.

pub const ABI_VERSION: u32 = 83;

// ---- return codes (>= 0 is success, usually a byte count) ----
pub const OK: i32 = 0;
/// Null handle/pointer, bad UTF-8, unknown surface, view or table kind.
pub const E_ARG: i32 = -1;
/// Output buffer too small; nothing was written. Pass `buf = NULL` to size it.
pub const E_SMALL: i32 = -2;
/// No such entity.
pub const E_NOT_FOUND: i32 = -3;
/// File could not be read or written.
pub const E_IO: i32 = -4;
/// Malformed bundle, save or action.
pub const E_FORMAT: i32 = -5;
/// The core panicked, now or earlier. The world only accepts `tp_world_free`.
pub const E_POISONED: i32 = -6;
/// The caller asked for the end of it.
pub const E_STOPPED: i32 = -7;

// ---- render frame ----
// header, FRAME_HEADER bytes:
//    0 tick u64
//    8 records of each kind over all sections, u32[KINDS]
//   56 n_sections u32 (always (2 * near + 1) squared)
//   60 n_changed u32 (sections whose version is this tick's)
//   64 surface u16, 66 near u16, 68 item_radius u16, 70 kinds u16 (KINDS)
// then the directory: n_sections SECTION records, one for every chunk in view,
// north to south and west to east within a row, chunks with nothing included:
//    0 chunk_x i32, 4 chunk_z i32
//    8 version u32 (the newest of those below)
//   12 flags u32 (SECTION_*)
//   16 per kind: version u32, at u32, n u32
// `at` is a byte offset from the start of the frame. The records behind it are
// packed; between sections there may be gaps of any content, and offsets may
// differ from frame to frame for the same section.
//
// A version is the low half of the tick in which records of that kind in that
// chunk last changed, or in which the chunk came into view. Equal surface,
// chunk and version mean equal records. An entity is in the section of the
// chunk that holds its footprint's north-west tile; what flies or rolls is in
// that of its position. A shot is in that of where it was fired from, or if that
// is out of view, in that of where it goes; one whose both ends are out of view
// is not listed.
pub const FRAME_HEADER: usize = 72;
pub const SECTION: usize = 160;
/// Record kinds, in this order everywhere. The last two have no records yet.
pub const KINDS: usize = 12;
pub const KIND_ITEMS: usize = 0;
pub const KIND_ARMS: usize = 1;
pub const KIND_ANIMS: usize = 2;
pub const KIND_ROBOTS: usize = 3;
pub const KIND_CARRIAGES: usize = 4;
pub const KIND_SIGNALS: usize = 5;
/// Belt pieces that stand still; within the item radius, like items.
pub const KIND_STALLS: usize = 6;
pub const KIND_CREATURES: usize = 7;
/// Projectiles in the air.
pub const KIND_SHOTS: usize = 8;
/// Shots that hit at once.
pub const KIND_BEAMS: usize = 9;
pub const KIND_ASTEROIDS: usize = 10;
pub const KIND_EFFECTS: usize = 11;
/// Bit `1 << kind`, for up to sixteen kinds: some record of that kind moves,
/// swings or works, so the next tick will change it. For shots and beams: there
/// are some, and what to draw of them depends on the tick.
pub const SECTION_MOVES: u32 = 65535;
/// It is within the item radius. Without this flag it never lists items. Other
/// facts about a section follow in the bits above.
pub const SECTION_HAS_ITEMS: u32 = 65536;
// x i32, z i32 (1/256 tile), y i16 (1/16 block above ground top), item u16,
// quality u8, count u8, vx i8, vz i8 (movement in the last tick, 1/256 tile).
// The core knows no heights: y is always BELT_ITEM_Y, a nominal belt deck. A
// renderer with a better idea (its model's attach point) uses that instead.
// Items in buried runs are not sent.
pub const BELT_ITEM: usize = 16;
pub const BELT_ITEM_Y: i16 = 5;
// entity u32, x i32, z i32 (pivot), rot u16 (65536/turn, 0 = north,
// clockwise), ext u16 (hand distance, 1/256 tile), item u16 (NO_ITEM = empty),
// quality u8, count u8, state u8 (ARM_*), pad u8[3]
pub const ARM: usize = 24;
// entity u32, state u8 (0 idle, 1 working), progress u8 (phase, 256/cycle),
// status u8 (STATUS_*), power u8 (speed of its power clock, 255 = full)
pub const ANIM: usize = 8;
// robot u32, x i32, z i32, to_x i32, to_z i32 (end of its leg, for the heading;
// equal to x, z while it hovers), vx i16, vz i16 (movement in the last tick,
// 1/256 tile; 0 in the first tick it is seen), robot_item u16 (what it is),
// cargo u16 (NO_ITEM = none), cargo_quality u8, cargo_count u8 (255 = or more),
// kind u8 (ROBOT_*), state u8 (ROBOT_*)
pub const ROBOT: usize = 32;
pub const ROBOT_LOGISTIC: u8 = 0;
pub const ROBOT_CONSTRUCTION: u8 = 1;
pub const ROBOT_FLYING: u8 = 2;
pub const ROBOT_TO_CHARGE: u8 = 3;
pub const ROBOT_WAITING: u8 = 4;
pub const ROBOT_TO_PAD: u8 = 5;
pub const ROBOT_CHARGING: u8 = 6;
pub const ROBOT_TO_DOCK: u8 = 7;
pub const ROBOT_HOVERING: u8 = 8;
pub const ROBOT_STUCK: u8 = 9;
pub const ROBOT_WORKING: u8 = 10;
// entity u32, train u32 (its first carriage), x i32, z i32 (its middle),
// orientation u16 (where its own front points, 65536/turn, 0 = north,
// clockwise), speed i16 (towards its front, 1/256 tile per tick), proto u16,
// height u8 (0 on the ground, 255 on elevated track, between on a ramp),
// quality u8, bogies i16[2] (how the track runs under its front and its back
// joint, clockwise from its orientation), tilt i16 (how much its front points
// up; all 65536/turn), pad u8[2], colour u32 (0xRRGGBB, all ones for none)
pub const CARRIAGE: usize = 36;
// entity u32, state u8 (SIGNAL_*), pad u8[3]
pub const SIGNAL: usize = 8;
pub const SIGNAL_CLOSED: u8 = 0;
/// Held shut by its wires.
pub const SIGNAL_SHUT: u8 = 1;
/// Claimed by a train on its way.
pub const SIGNAL_RESERVED: u8 = 2;
/// Some of the ways out are open.
pub const SIGNAL_PARTIAL: u8 = 3;
pub const SIGNAL_OPEN: u8 = 4;
// entity u32, lanes u8 (bit per lane, as ROLE_LANE counts them), pad u8[3].
// A lane is listed once its items have stood for STALL_TICKS, with the pieces
// from the one it is blocked at back to its last item, and goes when they move.
// One already standing when it comes into view is listed at once.
pub const STALL: usize = 8;
pub const STALL_TICKS: u32 = 30;
// body u32, proto u16, life u8 (another value whenever the body number is used
// again), force u8, x i32, z i32, vx i16, vz i16 (movement in the last tick,
// 1/256 tile), facing u16 (65536/turn, 0 = north, clockwise), state u8
// (CREATURE_*), health u8 (share left, 1..255; one that heals by itself is told
// of every HEAL_TICKS), next u16 (low half of the frame's tick of its next blow,
// which may be put off), pause u16 (ticks from one blow to the next; both 0
// unless its state is CREATURE_STRIKE). Sorted by body.
pub const CREATURE: usize = 28;
/// Asleep, near its nest.
pub const CREATURE_REST: u8 = 0;
pub const CREATURE_MARCH: u8 = 1;
pub const CREATURE_CHASE: u8 = 2;
/// Stands and attacks.
pub const CREATURE_STRIKE: u8 = 3;
pub const CREATURE_HALT: u8 = 4;
pub const CREATURE_RETURN: u8 = 5;
pub const HEAL_TICKS: u32 = 30;
// shot u32 (used again later, never with the same departure), from_x i32,
// from_z i32, to_x i32, to_z i32 (1/256 tile), depart u32, arrive u32 (low half of
// the frame's tick in which it leaves and lands; between them it flies evenly),
// spec u16 (which projectile), force u8, pad u8. Unchanged on its way, unless it
// homes in on something that moves.
pub const SHOT: usize = 32;
// from_x i32, from_z i32, to_x i32, to_z i32 (1/256 tile), tick u32 (low half of
// the frame's tick in which it was fired), spec u16 (which shot), pad u8[2]. In
// the order they were fired. Listed for BEAM_TICKS, so that a reader that skips
// frames sees each: new are those fired after the last frame it read.
pub const BEAM: usize = 24;
pub const BEAM_TICKS: u32 = 15;
pub const NO_ITEM: u16 = u16::MAX;
pub const MAX_VIEWS: usize = 4;
/// Larger radii, in chunks, are cut to this.
pub const MAX_NEAR: u16 = 16;

// ---- what is planned in a chunk ----
// What is to be built there and what is to be taken away: two lists, each a count u32 and its
// records, the first of PLANNED, the second of entity ids u32. A thing is in every chunk it touches.
// PLANNED: an ENTITY whose id is that of the ghost, then item u16 (what builds it), recipe u16
// (what it is to make, or 0xFFFF), force u8. Packed: 23 bytes.
pub const PLANNED: usize = 23;

// ---- chunk query ----
// 1024 tile ids u16, row-major (z * 32 + x); then five lists, each a count u32
// and its records: ENTITY, ORE (in tile order), WIRE, RAIL, COLOUR.
pub const TILE_NONE: u16 = u16::MAX;
pub const CHUNK_TILES_BYTES: usize = 32 * 32 * 2;
// entity u32, proto u16, x i32, z i32 (centre of the footprint as snapped to
// tiles, 1/256 tile), dir u8 (0..15), quality u8, shape u16. Packed: 18 bytes.
// Footprint w/h swap when dir & 7 == 4 (east and west).
// Those of trees and of all that is inert are as built: trees, rocks and the rims
// of craters stand off the grid.
pub const ENTITY: usize = 18;
/// `shape`: 0 plain, 1 a belt fed from its left side only, 2 from its right.
pub const SHAPE_BELT_LEFT: u16 = 1;
pub const SHAPE_BELT_RIGHT: u16 = 2;
/// An underground's way down or up; a loader filling or emptying its store.
pub const SHAPE_ENTRY: u16 = 3;
pub const SHAPE_EXIT: u16 = 4;
/// Pipes, tanks, heat pipes, walls and gates have one bit per joined side
/// instead of the values above.
pub const SHAPE_NORTH: u16 = 1;
pub const SHAPE_EAST: u16 = 2;
pub const SHAPE_SOUTH: u16 = 4;
pub const SHAPE_WEST: u16 = 8;
/// A cliff has a number from 1 to 20 for the way it runs, 0 if none is known: 1
/// north to east, 2 north to south, 3 north to west, 4 north to none, and in the
/// same manner from east 5 to 8, from south 9 to 12, from west 13 to 16 and from
/// none 17 to 20. The sides follow each other as north, east, south, west, none.
pub const SHAPE_CLIFF_WAYS: u16 = 20;
/// Added to it where no other cliff carries on: on the side it comes from, and on
/// the side it goes to. A crater's rim is off the grid and has both.
pub const SHAPE_CLIFF_LOOSE_FROM: u16 = 32;
pub const SHAPE_CLIFF_LOOSE_TO: u16 = 64;
/// Added to a belt's shape while a circuit condition holds it still. Nothing
/// announces a change of it: read the chunk again to see one.
pub const SHAPE_STOPPED: u16 = 0x8000;
// tile u16 (index as above), resource u16, amount u32
pub const ORE: usize = 8;
// a u32, b u32 (entities, a < b), ax i32, az i32, bx i32, bz i32 (centres of
// their footprints, 1/256 tile), a_side u8, b_side u8 (which connector),
// colour u8 (WIRE_*), own u8. A wire between two chunks is listed by both;
// `own` is 1 in exactly one of them, that of a's north-west tile.
pub const WIRE: usize = 28;
pub const WIRE_COPPER: u8 = 0;
pub const WIRE_RED: u8 = 1;
pub const WIRE_GREEN: u8 = 2;
// ---- a wire in hand (tp_query_wiring): where `to` takes a wire of a kind (WIRE_*), and what a
// click there would do, seen from each end of `from`, which NO_ENTITY leaves out.
//    0 to_poles i32, 4 to_rest i32: how far a wire from `from` can go, from its middle to that of
//      a pole and from its edges to those of anything else, 1/256 tile; 0 for not at all
//    8 n_places u32, none if it takes no such wire
// then per place, WIRING_PLACE bytes:
//    0 side u8, 1 from_0 u8, 2 from_1 u8 (WIRING_*, from end 0 and end 1 of `from`), 3 nothing
//    4 x i32, 8 z i32 (north-west corner), 12 w i32, 16 d i32: the part of its tiles it stands for
pub const WIRING_HEADER: usize = 12;
pub const WIRING_PLACE: usize = 20;
pub const NO_ENTITY: u32 = 4294967295;
/// Never one between these two.
pub const WIRING_NO: u8 = 0;
/// None, and it would be too long.
pub const WIRING_FAR: u8 = 1;
/// None yet: a click lays it.
pub const WIRING_FREE: u8 = 2;
/// There is one: a click cuts it.
pub const WIRING_THERE: u8 = 3;
// Every piece of track that touches the chunk, so a long one is in several. A
// few may only pass beside it.
// entity u32, ax i32, az i32, bx i32, bz i32 (its two ends, 1/256 tile), a_dir
// u8, b_dir u8 (0..15, pointing out of the piece), layers u8 (bit 0: end a is
// elevated, bit 1: end b), kind u8 (RAIL_*)
pub const RAIL: usize = 24;
pub const RAIL_STRAIGHT: u8 = 0;
/// A straight at a slope of one in two.
pub const RAIL_SLANT: u8 = 1;
/// From an axis to that slope, and from that slope to a diagonal.
pub const RAIL_CURVE_A: u8 = 2;
pub const RAIL_CURVE_B: u8 = 3;
pub const RAIL_RAMP: u8 = 4;
pub const RAIL_OTHER: u8 = 5;
// What was painted, train stops only; a carriage tells its own in the frame.
// entity u32, colour u32 (0xRRGGBB)
pub const COLOUR: usize = 8;

// ---- tp_query_entity ----
// Three parts: head, inventories, facts. A generic screen can show any class
// from `status`, the inventories and the facts, without knowing the class.
//
// head, DETAIL_HEAD bytes:
//    0 head_len u16 (skip to it: later versions append fields)
//    2 surface u16
//    4 ENTITY record
//   22 class u8 (CLASS_*)
//   23 state u8 (STATE_*, DRILL_*, LAB_*, ARM_* or BOILER_*, by class; else 0)
//   24 progress u16 (of the current craft, swing, ..., 0..65535)
//   26 recipe u16 (65535 = none)
//   28 recipe_quality u8
//   29 energy u8 (ENERGY_*)
//   30 bonus_progress u16 (towards a free extra craft, basis points)
//   32 cycles u32 (finished crafts, wraps)
//   36 clock_rate u16 (speed of its power clock, 0..65535; 65535 = full)
//   38 force u8
//   39 n_inventories u8
//   40 craft_len u64 (time per craft, piece dug or unit researched at full power, 1/2^20 tick)
//   48 draw u64 (electric draw at full power, micro-joules per tick)
//   56 status u8 (STATUS_*), pad u8[3]
// then per inventory an INVENTORY head and `n_slots` SLOT records,
// then n_facts u16 and FACT records, then n_parts u16 and per part tag u16
// (PART_*), len u32 and that many bytes; see `parts.rs`. Skip unknown tags.
pub const DETAIL_HEAD: usize = 60;
// role u8 (ROLE_*), flags u8 (INV_*), bar u16, n_slots u16
pub const INVENTORY: usize = 6;
// item u16 (NO_ITEM = empty; with count 0, reserved for that item), quality u8,
// pad u8, count u32, filter u16 (NO_ITEM = none)
pub const SLOT: usize = 10;
/// Actions may set `filter`, and `bar` unless INV_FILTERS is set too.
pub const INV_SETTINGS: u8 = 1;
/// Only a view: no action puts into or takes from this inventory.
pub const INV_READ_ONLY: u8 = 2;
/// The slots hold no items, only filters.
pub const INV_FILTERS: u8 = 4;

pub const CLASS_INERT: u8 = 0;
pub const CLASS_CHEST: u8 = 1;
pub const CLASS_CRAFTER: u8 = 2;
pub const CLASS_BELT: u8 = 3;
pub const CLASS_LOADER: u8 = 4;
pub const CLASS_INSERTER: u8 = 5;
pub const CLASS_DRILL: u8 = 6;
pub const CLASS_LAB: u8 = 7;
pub const CLASS_POLE: u8 = 8;
pub const CLASS_SOURCE: u8 = 9;
// --- circuits ---
/// Combinators, lamps, power switches, speakers, display panels.
pub const CLASS_DEVICE: u8 = 10;
// --- fluids: the state of all but boilers is 1 while they work ---
/// Pipes, tanks and heat pipes.
pub const CLASS_PIPE: u8 = 11;
/// Pumps and offshore pumps.
pub const CLASS_PUMP: u8 = 12;
/// Boilers and heat exchangers.
pub const CLASS_BOILER: u8 = 13;
/// Generators that use up fluid or fuel.
pub const CLASS_GENERATOR: u8 = 14;
pub const CLASS_REACTOR: u8 = 15;
// --- robots ---
pub const CLASS_ROBOPORT: u8 = 16;
// --- rail ---
pub const CLASS_TRACK: u8 = 17;
pub const CLASS_RAIL_SIGNAL: u8 = 18;
pub const CLASS_TRAIN_STOP: u8 = 19;
pub const CLASS_STOCK: u8 = 20;
// --- world-fix ---
pub const CLASS_BEACON: u8 = 21;
// --- combat ---
pub const CLASS_TURRET: u8 = 22;
pub const CLASS_WALL: u8 = 23;
pub const CLASS_GATE: u8 = 24;
pub const CLASS_RADAR: u8 = 25;
/// What hostile creatures come from.
pub const CLASS_NEST: u8 = 26;
/// `shape` is the damage it has taken, in stages.
pub const CLASS_TREE: u8 = 27;
// --- space ---
/// Adds slots to a hub or landing pad.
pub const CLASS_CARGO_BAY: u8 = 30;
pub const CLASS_THRUSTER: u8 = 31;
/// Of asteroid chunks.
pub const CLASS_COLLECTOR: u8 = 32;

/// What a status lamp shows, for every class.
pub const STATUS_NONE: u8 = 0;
pub const STATUS_WORKING: u8 = 1;
/// Working, but slowed by lack of power.
pub const STATUS_LOW_POWER: u8 = 2;
pub const STATUS_NO_POWER: u8 = 3;
pub const STATUS_NO_FUEL: u8 = 4;
/// Nothing chosen or left to do: no recipe, no research, no ore.
pub const STATUS_NO_TASK: u8 = 5;
pub const STATUS_WAIT_INPUT: u8 = 6;
pub const STATUS_WAIT_OUTPUT: u8 = 7;

pub const STATE_NO_RECIPE: u8 = 0;
pub const STATE_WAITING: u8 = 1;
pub const STATE_WORKING: u8 = 2;
pub const STATE_OUTPUT_FULL: u8 = 3;
pub const STATE_NO_FUEL: u8 = 4;
pub const DRILL_NO_ORE: u8 = 0;
pub const DRILL_MINING: u8 = 1;
pub const DRILL_OUTPUT_FULL: u8 = 2;
pub const DRILL_NO_FUEL: u8 = 3;
/// Its ore needs a fluid that has run out.
pub const DRILL_NO_FLUID: u8 = 4;
pub const BOILER_NO_INPUT: u8 = 0;
pub const BOILER_WORKING: u8 = 1;
pub const BOILER_OUTPUT_FULL: u8 = 2;
pub const BOILER_NO_HEAT: u8 = 3;
pub const LAB_NO_RESEARCH: u8 = 0;
pub const LAB_WAIT_PACKS: u8 = 1;
pub const LAB_WORKING: u8 = 2;
pub const ARM_TO_PICKUP: u8 = 0;
pub const ARM_AT_PICKUP: u8 = 1;
pub const ARM_TO_DROP: u8 = 2;
pub const ARM_AT_DROP: u8 = 3;

pub const ENERGY_VOID: u8 = 0;
pub const ENERGY_ELECTRIC: u8 = 1;
pub const ENERGY_BURNER: u8 = 2;
pub const ENERGY_HEAT: u8 = 3;
pub const ENERGY_FLUID: u8 = 4;

// key u16 (FACT_*), unit u8 (UNIT_*), pad u8, value i64. The unit says how to
// print the value, so an unknown key can still be shown. A key may repeat; ids
// are -1 for none.
pub const FACT: usize = 12;
pub const UNIT_COUNT: u8 = 0;
/// 1/65536
pub const UNIT_FRACTION: u8 = 1;
pub const UNIT_MICROJOULE: u8 = 2;
/// Micro-joules per tick.
pub const UNIT_POWER: u8 = 3;
pub const UNIT_TICKS: u8 = 4;
/// 1/256 tile, a world coordinate.
pub const UNIT_POSITION: u8 = 5;
/// 1/65536 unit of fluid.
pub const UNIT_FLUID_AMOUNT: u8 = 6;
pub const UNIT_ITEM: u8 = 7;
pub const UNIT_FLUID: u8 = 8;
pub const UNIT_ENTITY: u8 = 9;
pub const UNIT_RESOURCE: u8 = 10;
pub const UNIT_TECH: u8 = 11;
pub const UNIT_NETWORK: u8 = 12;
/// 1/100 degree
pub const UNIT_TEMPERATURE: u8 = 13;
/// 1/65536 point of damage or health.
pub const UNIT_DAMAGE: u8 = 14;

/// Where an arm, drill or loader takes from and gives to. The entity is what
/// covers that point now, -1 for bare ground.
pub const FACT_PICKUP_ENTITY: u16 = 1;
pub const FACT_PICKUP_X: u16 = 2;
pub const FACT_PICKUP_Z: u16 = 3;
pub const FACT_DROP_ENTITY: u16 = 4;
pub const FACT_DROP_X: u16 = 5;
pub const FACT_DROP_Z: u16 = 6;
pub const FACT_HAND_SIZE: u16 = 7;
pub const FACT_SWING_TICKS: u16 = 8;
/// What a drill is on, and all that is left in its reach.
pub const FACT_ORE: u16 = 9;
pub const FACT_ORE_LEFT: u16 = 10;
pub const FACT_RESEARCH: u16 = 11;
pub const FACT_RESEARCH_PROGRESS: u16 = 12;
/// Items on the piece, buried ones excluded; lanes are ROLE_LANE inventories.
pub const FACT_BELT_ITEMS: u16 = 13;
pub const FACT_BELT_SPEED: u16 = 14;
pub const FACT_FUEL_ENERGY: u16 = 15;
/// Fuel energy one craft takes.
pub const FACT_CRAFT_ENERGY: u16 = 16;
/// Each fluid in recipe order: which, then how much the machine holds.
pub const FACT_FLUID_IN: u16 = 17;
pub const FACT_FLUID_OUT: u16 = 18;
pub const FACT_FLUID_AMOUNT: u16 = 19;
/// Each electric network it is on: its id, then the five after it.
pub const FACT_NETWORK: u16 = 20;
pub const FACT_NET_SATISFACTION: u16 = 21;
pub const FACT_NET_DEMAND: u16 = 22;
/// Actually produced, accumulators included.
pub const FACT_NET_SUPPLY: u16 = 23;
pub const FACT_NET_STORED: u16 = 24;
pub const FACT_NET_CAPACITY: u16 = 25;
/// Charge of this accumulator, and what it can hold.
pub const FACT_CHARGE: u16 = 26;
pub const FACT_CHARGE_CAPACITY: u16 = 27;
/// Each pole wired to this one.
pub const FACT_WIRE: u16 = 28;
/// An arm's own settings: hand limit (0 = none), whether its filters name what
/// to leave (0 or 1), and the lanes it may take from, a bit each.
pub const FACT_HAND_LIMIT: u16 = 29;
pub const FACT_LEAVE_LISTED: u16 = 30;
pub const FACT_LANES: u16 = 31;
/// A splitter's: sides served first (0 left, 1 right, 2 neither) and its filter.
pub const FACT_IN_SIDE: u16 = 32;
pub const FACT_OUT_SIDE: u16 = 33;
pub const FACT_SPLIT_FILTER: u16 = 34;
/// What a loader fills or empties.
pub const FACT_STORE: u16 = 35;
/// What a generator or solar panel gave in the last tick.
pub const FACT_PRODUCED: u16 = 36;
/// Of a heat buffer.
pub const FACT_TEMPERATURE: u16 = 60;
/// What a pump moves, and a boiler makes, a second.
pub const FACT_PUMP_FLOW: u16 = 61;
pub const FACT_MADE: u16 = 62;
/// What a generator could give.
pub const FACT_OFFERED: u16 = 63;
/// A reactor's fuel, working neighbours and heat given.
pub const FACT_BURNING: u16 = 64;
pub const FACT_NEIGHBOURS: u16 = 65;
pub const FACT_HEAT_OUTPUT: u16 = 66;
/// The one fluid a pump may move. Its pipes may be for one fluid without it.
pub const FACT_PUMP_FILTER: u16 = 67;
/// An arm keeps to its filters.
pub const FACT_FILTERING: u16 = 68;
/// What its hand would hold without a limit.
pub const FACT_HAND_MOST: u16 = 69;
/// For each kind of ore in a drill's reach which it is, and after it how much of it there is.
pub const FACT_ORE_KIND: u16 = 70;
pub const FACT_ORE_KIND_LEFT: u16 = 71;
/// What a craft or a piece dug adds to `bonus_progress`. Left out where it is nothing.
pub const FACT_PRODUCTIVITY: u16 = 72;
/// The tick all this is as of: by the speed and the time since, a picture shows how far
/// a job is between two answers.
pub const FACT_TICK: u16 = 73;
/// What a turret did since it was built: enemies it finished off, and the health
/// it took off enemies.
pub const FACT_KILLS: u16 = 90;
pub const FACT_DAMAGE_DEALT: u16 = 91;

pub const PART_CONTROL: u16 = 1;
pub const PART_COMBINATOR: u16 = 2;
pub const PART_SIGNALS: u16 = 3;
pub const PART_DEVICE: u16 = 4;
pub const PART_FLUIDS: u16 = 5;
pub const PART_LOGISTIC_CHEST: u16 = 6;
pub const PART_ROBOPORT: u16 = 7;
pub const PART_LOGISTIC_NETWORK: u16 = 8;
pub const PART_STOP: u16 = 9;
pub const PART_RAIL_SIGNAL: u16 = 10;
pub const PART_TRAIN: u16 = 11;
pub const PART_STATIONS: u16 = 12;
pub const PART_CARRIAGE: u16 = 13;
pub const PART_RESEARCH: u16 = 14;
pub const PART_BEACON: u16 = 15;
/// n u32, recipe u16 each: what a player may set here. Left out where there is no choice.
pub const PART_RECIPES: u16 = 16;
/// rocket u8 (0 none, 1 being raised, 2 ready), ticks until ready u32, parts u32 of need u32,
/// automatic bool, item u16 and quality u8 it is to bring (`NONE` for nothing), then
/// n u32 platforms it can reach: id u32, name string; then the place it stands at u16 (`NONE` if it is none).
pub const PART_SILO: u16 = 17;
/// rounds u32, has a target bool, is out of ammunition bool, health and full health u64,
/// spares all others bool, n u32 first targets u16, n u32 possible targets u16.
pub const PART_TURRET: u16 = 18;
/// Of a hub or landing pad. is a hub bool, location u16 (`NONE` on the way), sections as in
/// `space::SpaceSection`, then what has arrived and found no room: n u32, item and
/// quality as a `tp_space::Key` u32, count u32.
pub const PART_DOCK: u16 = 19;
/// Of the hub of a platform. id u32, name string, state u8 (`tp_space::State`), paused bool,
/// location u16 (`NONE` on the way), bound for u16, way behind it in 1/2^32 u32, speed i64 in
/// 1/2^32 distance units a tick, mass u64, thrust u64, current record u32, schedule as
/// `space::PlatformSchedule` saves it.
pub const PART_PLATFORM: u16 = 20;
/// arms u32, of them out u32, takes any bool, n u32 chunks it takes u16.
pub const PART_COLLECTOR: u16 = 21;

// ---- events (tp_sim::Event): kind u8, fields. No length field: a reader must
// know every kind, which ABI_VERSION guarantees. ----
/// surface u16
pub const EV_SURFACE_CREATED: u8 = 0;
/// surface u16, cx i32, cz i32
pub const EV_TILES_CHANGED: u8 = 1;
/// entity u32, surface u16, proto u16, x i32, z i32, dir u8, quality u8.
/// x, z are as built, not snapped to tiles.
pub const EV_BUILT: u8 = 2;
/// entity u32, surface u16, x i32, z i32, proto u16, dir u8, quality u8
pub const EV_REMOVED: u8 = 3;
/// entity u32, old_dir u8 (the current one unless it was turned)
pub const EV_CHANGED: u8 = 4;
/// player u16, seq u32 (of the action it answers, 0xFFFFFFFF = none), item u16,
/// quality u8, count u32
pub const EV_GIVE_ITEMS: u8 = 5;
/// player u16, seq u32, reason u8 (REJECT_*)
pub const EV_REJECTED: u8 = 6;
/// surface u16, x i32, z i32 (1/256 tile), item u16, quality u8, count u32
pub const EV_ITEM_SPILLED: u8 = 7;
/// force u8, tech u16, level u32
pub const EV_RESEARCH_FINISHED: u8 = 8;
/// surface u16, x i32, z i32 (tiles)
pub const EV_ORE_GONE: u8 = 9;
// --- circuits ---
/// entity u32, playing u8 (bool), value i32
pub const EV_SPEAKER: u8 = 40;
// --- robots ---
/// ghost u32, surface u16, proto u16, x i32, z i32, dir u8, quality u8
pub const EV_GHOST_PLACED: u8 = 60;
/// ghost u32, built u32 (the entity it became, or NO_ENTITY)
pub const EV_GHOST_REMOVED: u8 = 61;
/// entity u32, on u8 (bool)
pub const EV_DECONSTRUCT_MARKED: u8 = 62;
/// robot, then cargo, each item u16, quality u8, count u32
pub const EV_ROBOT_LOST: u8 = 63;
/// surface u16, cx i32, cz i32: `tp_query_planned` has another answer. Once in a tick at most.
pub const EV_PLANS_CHANGED: u8 = 64;
// --- rail ---
/// entity u32, state u8: 0 closed, 1 shut by its wires, 2 reserved, 3 some ways open, 4 open
pub const EV_SIGNAL_CHANGED: u8 = 70;
/// train u32 (its first carriage), stop u32 (NO_ENTITY at a bare piece of track)
pub const EV_TRAIN_ARRIVED: u8 = 71;
/// train u32, stop u32
pub const EV_TRAIN_DEPARTED: u8 = 72;
/// a u32, b u32 (first carriages of two trains that overlap)
pub const EV_TRAINS_MET: u8 = 73;
// --- combat ---
/// entity u32, surface u16, x i32, y i32: hit for the first time since it was whole
pub const EV_ENTITY_HURT: u8 = 90;
/// entity u32
pub const EV_ENTITY_MENDED: u8 = 91;
/// entity u32, surface u16, proto u16, x i32, y i32, by u8 (force); after its EV_REMOVED
pub const EV_ENTITY_DESTROYED: u8 = 92;
/// surface u16, proto u16, x i32, y i32, by u8 (force)
pub const EV_CREATURE_DIED: u8 = 93;
/// entity u32, open u8 (bool)
pub const EV_GATE_MOVED: u8 = 94;
/// entity u32 (the radar), surface u16, cx i32, cy i32, reach u8 (chunks around it)
pub const EV_CHUNKS_SEEN: u8 = 95;
// --- space ---
/// platform u32, surface u16
pub const EV_PLATFORM_CREATED: u8 = 100;
/// platform u32, state u8 (tp_space::State)
pub const EV_PLATFORM_STATE: u8 = 101;
/// platform u32, location u16
pub const EV_PLATFORM_ARRIVED: u8 = 102;
/// platform u32, location u16
pub const EV_PLATFORM_DEPARTED: u8 = 103;
/// pod u32, from u32 (a silo or hub)
pub const EV_POD_SENT: u8 = 104;
/// pod u32, at u32 (a hub or landing pad, or NO_ENTITY)
pub const EV_POD_LANDED: u8 = 105;
/// platform u32, x i32, z i32 (tile), health u32
pub const EV_ASTEROID_HIT: u8 = 106;
/// platform u32, location u16
pub const EV_PLATFORM_PASSED: u8 = 107;

// --- rail ---
/// No track near enough, or not enough of it.
pub const REJECT_NO_TRACK: u8 = 70;
// --- world-fix ---
/// For a force the player is not in; the recipe is not researched yet.
pub const REJECT_WRONG_FORCE: u8 = 80;
pub const REJECT_LOCKED: u8 = 81;
// --- space ---
pub const REJECT_NO_PLATFORM: u8 = 100;
/// The two ends are not at the same place.
pub const REJECT_NOT_THERE: u8 = 101;
pub const REJECT_NO_ROCKET: u8 = 102;
/// Not on foundation, or without the open space it needs.
pub const REJECT_NO_FOUNDATION: u8 = 103;

pub const REJECT_NO_ENTITY: u8 = 1;
pub const REJECT_NO_SURFACE: u8 = 2;
pub const REJECT_BAD_PROTO: u8 = 3;
pub const REJECT_BLOCKED: u8 = 4;
pub const REJECT_UNSUPPORTED: u8 = 5;
pub const REJECT_BAD_RECIPE: u8 = 6;
/// It would join pipes for different fluids.
pub const REJECT_FLUID_MIX: u8 = 50;
/// Raised here, not in the sim: the stamped tick had already run.
pub const REJECT_LATE: u8 = 240;
/// Raised here: the player already used this sequence number for that tick.
pub const REJECT_DUPLICATE: u8 = 241;

// ---- actions (tp_sim::Action): tick u64, player u16, seq u32, kind u8,
// fields. Through this ABI a tick of 0 means "the next tick to run". ----
pub const ACTION_HEADER: usize = 15;
/// no fields
pub const AC_CREATE_SURFACE: u8 = 0;
/// surface u16, cx i32, cz i32, count u32 (1024), tile u16 each
pub const AC_SET_TILES: u8 = 1;
/// surface u16, proto u16, x i32, z i32 (centre), dir u8, quality u8, force u8
pub const AC_BUILD: u8 = 2;
/// entity u32
pub const AC_MINE: u8 = 3;
/// entity u32, dir u8
pub const AC_ROTATE: u8 = 4;
/// entity u32, recipe u16 (65535 clears), quality u8
pub const AC_SET_RECIPE: u8 = 5;
/// entity u32, role u8, slot u16, item u16, quality u8, count u32
pub const AC_PUT_STACK: u8 = 6;
/// entity u32, role u8, slot u16, item u16 (NO_ITEM = any), count u32
pub const AC_TAKE_STACK: u8 = 7;
/// entity u32, role u8, slot u16, item u16 (NO_ITEM clears)
pub const AC_SET_FILTER: u8 = 8;
/// entity u32, role u8, bar u16
pub const AC_SET_BAR: u8 = 9;
/// entity u32
pub const AC_FLIP: u8 = 10;
/// entity u32, in_side u8, out_side u8 (0 left, 1 right, 2 none), item u16
pub const AC_SET_SPLITTER: u8 = 11;
/// entity u32, limit u8 (0 = none), leave_listed u8 (bool), lanes u8 (bits)
pub const AC_SET_INSERTER: u8 = 12;
/// a u32, b u32, on u8 (bool)
pub const AC_WIRE: u8 = 13;
/// force u8, tech u16 (65535 stops), queue u8 (bool)
pub const AC_SET_RESEARCH: u8 = 14;
/// surface u16, phase u32, length u32, dusk u32, evening u32, morning u32,
/// dawn u32 (of 1/2^24 day, length in ticks), strength u32 (1/65536)
pub const AC_SET_DAY: u8 = 15;
/// surface u16, count u32, then x i32, z i32 (tiles), resource u8, amount u32
pub const AC_SET_ORE: u8 = 16;
/// surface u16, count u32, then x i32, z i32 (tiles), on u8 (bool)
pub const AC_SET_OBSTACLES: u8 = 17;
/// name (u32 length, UTF-8)
pub const AC_OPEN_SURFACE: u8 = 18;
/// name (u32 length, UTF-8) of a new surface, then `LAND_SETTINGS` bytes as `tp_land_*`
/// take them. Its chunks are made up, each when it is first wanted.
pub const AC_OPEN_LAND: u8 = 19;
/// surface u16, count u32 (at most 1024), then cx i32, cz i32
pub const AC_OPEN_CHUNKS: u8 = 20;
/// Chunks to a side of a region of `tp_query_seen`.
pub const SEEN_REGION: usize = 32;
/// surface u16, force u8, cx i32, cz i32 (chunk), reach u8 (chunks around it): only from the host
pub const AC_SEE: u8 = 23;
/// surface u16, item u16, quality u8, turns u8, count u32 (at most FLOORS_AT_ONCE),
/// then x i32, z i32 (tiles). One item each; what does not fit comes back.
pub const AC_LAY_FLOOR: u8 = 21;
/// surface u16, count u32 (at most FLOORS_AT_ONCE), then x i32, z i32 (tiles)
pub const AC_TAKE_FLOOR: u8 = 22;
pub const FLOORS_AT_ONCE: usize = 1024;
/// entity u32, role u8. Full stacks first, in the order of display (TABLE_SIGNALS)
pub const AC_SORT: u8 = 24;
/// The player number of the host itself, for what is so in its world. Such actions run
/// before those of players in the same tick.
pub const HOST: u16 = u16::MAX;
// --- circuits: a wire end is entity u32, side u8; a SIGNAL is u32 ---
/// a wire end, b wire end, green u8 (bool), on u8 (bool)
pub const AC_WIRE_SIGNAL: u8 = 40;
/// a wire end, b wire end, on u8 (bool)
pub const AC_WIRE_COPPER: u8 = 41;
/// entity u32, then `tp_sim::control::Control` as it saves itself
pub const AC_SET_CONTROL: u8 = 42;
/// entity u32, then `tp_circuit::Params`
pub const AC_SET_COMBINATOR: u8 = 43;
/// entity u32, then `tp_sim::control::DeviceSettings`
pub const AC_SET_DEVICE: u8 = 44;
/// entity u32, on u8 (bool)
pub const AC_SET_FILTERING: u8 = 45;
/// from u32, to u32
pub const AC_COPY_SETTINGS: u8 = 46;
// --- fluids ---
/// entity u32, fluid u16 (0xFFFF for any)
pub const AC_SET_PUMP_FILTER: u8 = 50;
/// entity u32, box u8 (as in PART_FLUIDS, or ANY_BOX), all u8 (bool): of all it is
/// joined to
pub const AC_FLUSH: u8 = 51;
/// Every box of the entity.
pub const ANY_BOX: u8 = 255;
// --- robots ---
/// entity u32, count u32, then per section: active u8 (bool), multiplier u32
/// (1/65536), group (u32 length, UTF-8), count u32, then per filter: item u16,
/// quality u8, min u32, max u32 (all ones for no limit)
pub const AC_SET_REQUESTS: u8 = 60;
/// entity u32, from_buffers u8, exact u8, trash_unrequested u8 (bools)
pub const AC_SET_REQUEST_RULES: u8 = 61;
/// entity u32, item u16 (NO_ITEM for anything), quality u8 (255 for any)
pub const AC_SET_STORAGE_FILTER: u8 = 62;
/// surface u16, proto u16, x i32, z i32 (centre), dir u8, quality u8, force u8
pub const AC_PLACE_GHOST: u8 = 63;
/// ghost u32
pub const AC_CANCEL_GHOST: u8 = 64;
/// entity u32, on u8 (bool)
pub const AC_MARK_DECONSTRUCT: u8 = 65;
// --- rail ---
/// entity u32, name str, limit u32 (0xFFFFFFFF none), priority u8, enabled u8 (bool)
pub const AC_SET_STOP: u8 = 70;
/// entity u32 (any carriage), schedule as in `rail_sched.rs`, current u32
pub const AC_SET_SCHEDULE: u8 = 71;
/// entity u32, manual u8 (bool)
pub const AC_SET_TRAIN_MANUAL: u8 = 72;
/// entity u32, record u32
pub const AC_SEND_TRAIN: u8 = 73;
/// entity u32; uncouples behind it
pub const AC_PART_TRAIN: u8 = 74;
/// entity u32
pub const AC_JOIN_TRAIN: u8 = 75;
/// entity u32 (a stop or a carriage), colour u32 (0xRRGGBB; anything above is none)
pub const AC_SET_COLOUR: u8 = 76;
// --- world-fix ---
/// force u8, tech u16. Off the queue, or the research going on, which then
/// gives way to the next in the queue
pub const AC_DROP_RESEARCH: u8 = 80;
pub const AC_HANDMADE: u8 = 81;
/// surface u16, x i32, y i32, reach u32 (1/256 tile): the player gets what lies on belts there
pub const AC_GATHER: u8 = 82;
// --- combat ---
/// entity u32, n u32, n target protos u16, only u8 (bool)
pub const AC_SET_PRIORITY: u8 = 90;
/// force u8, on u8 (bool)
pub const AC_SET_REBUILD: u8 = 91;
/// For the test world: force u8, evolution u32 (1/65536)
pub const AC_DEBUG_HIVE: u8 = 92;
/// Fields of AC_BUILD; builds anything for anyone
pub const AC_DEBUG_BUILD: u8 = 93;
/// surface u16, proto u16, x i32, y i32, count u32, force u8, raid u8 (bool)
pub const AC_DEBUG_CREATURES: u8 = 94;
/// entity u32, damage type u8, amount u32
pub const AC_DEBUG_DAMAGE: u8 = 95;
/// surface u16, cx i32, cy i32, amount u32
pub const AC_DEBUG_POLLUTION: u8 = 96;
// --- space ---
/// force u8, location u16, name str
pub const AC_CREATE_PLATFORM: u8 = 100;
/// surface u16, location u16
pub const AC_SET_PLANET: u8 = 101;
/// platform u32, schedule as `space::PlatformSchedule` saves it, current u32
pub const AC_SET_PLATFORM_SCHEDULE: u8 = 102;
/// platform u32, paused u8 (bool)
pub const AC_SET_PLATFORM_PAUSED: u8 = 103;
/// platform u32, to u16 (location)
pub const AC_SEND_PLATFORM: u8 = 104;
/// silo u32, platform u32
pub const AC_LAUNCH_ROCKET: u8 = 105;
/// entity u32, sections as in `space::SpaceSection`
pub const AC_SET_SPACE_REQUESTS: u8 = 106;
/// entity u32, automatic u8 (bool)
pub const AC_SET_SILO: u8 = 107;
/// entity u32, n u32, n chunk ids u16
pub const AC_SET_COLLECTOR: u8 = 108;
/// hub u32, pad u32 (NO_ENTITY for the open ground), item u16, quality u8, count u32
pub const AC_DROP_CARGO: u8 = 109;

pub const ROLE_MAIN: u8 = 0;
pub const ROLE_INPUT: u8 = 1;
pub const ROLE_OUTPUT: u8 = 2;
pub const ROLE_FUEL: u8 = 3;
pub const ROLE_MODULES: u8 = 4;
pub const ROLE_BURNT: u8 = 5;
// --- robots ---
/// Trash of a requester or buffer chest.
pub const ROLE_TRASH: u8 = 60;
/// Robots docked in a roboport; for putting and taking only.
pub const ROLE_ROBOTS: u8 = 61;
// --- combat ---
/// Magazines in a turret.
pub const ROLE_AMMO: u8 = 90;
// --- space ---
/// What a rocket silo is to send up.
pub const ROLE_CARGO: u8 = 100;
/// Not addressable by actions: what an arm holds, and what lies on each lane
/// of a belt piece (ROLE_LANE + 0 left, + 1 right; a splitter's left half has
/// 0 and 1, its right half 2 and 3), summed by item.
pub const ROLE_HAND: u8 = 16;
pub const ROLE_LANE: u8 = 17;
pub const ANY_SLOT: u16 = u16::MAX;

// ---- land made up from a seed. Lengths are tiles from where a player starts. ----
/// Settings: seed u64, then frequency u16, size u16, richness u16 (each 256 on
/// an ordinary map) for each of the kinds, water, trees, cliffs and nests, then
/// for each kind least u16: how near its patches may have their middle, but
/// for those a player begins with; 0 leaves it to the land. Last generation u16,
/// up to `LAND_NEWEST`: whose numbers the land is made with. A world goes on with
/// its own; without these two bytes it is the first, 0
pub const LAND_SETTINGS: usize = 82;
pub const LAND_NEWEST: u16 = 1;
/// iron-ore, copper-ore, coal, stone, uranium-ore, crude-oil, numbered from 0
pub const LAND_KINDS: usize = 6;
/// id u64, x i32, z i32 (the middle), reach i32, kind u8, first u8 (one of
/// those a player begins with), pad u16
pub const LAND_PATCH: usize = 24;
/// x i32, z i32 (the middle), percent u32 (of a usual yield)
pub const LAND_WELL: usize = 12;

// ---- prototype tables: count u32, then per row: row_len u16 (bytes after this
// field), name_len u16, name, fields. Row index is the id. Skip unknown tails.
/// ground u8 (GROUND_*), mask u64 (layers of collision: nothing that has one of
/// them in its own mask can be built there), item u16 (what one gets for taking
/// it up, NO_ITEM if it is not something laid), base u8 (1 = ground, on which there
/// can be a floor as well), next u16 (the tile that is this one turned)
pub const TABLE_TILES: u32 = 0;
/// stack_size u32, places u16 (entity prototype, 65535 = none), flags u8 (IF_*),
/// lays u16 (tile, 65535 = none), n u16, and n tiles u16 on which it can be laid
/// (65535 = the open space round a platform)
pub const TABLE_ITEMS: u32 = 1;
/// w u8, h u8 (tiles, facing north), height u8 (blocks), flags u8 (PF_*),
/// class u8 (CLASS_*), module_slots u16, categories u64 (recipes it can make),
/// variant u8 (BELT_* for belts, the side of the square a drill works in tiles,
/// PUMP_GROUND for a pump that draws from the ground, RAIL_* for track, LET_GO for a robot, else 0),
/// filter_slots u16, mask u64 (the ground it cannot stand on, see TABLE_TILES),
/// speed u16 (of a belt, 1/256 tile a tick, else 0), points u8 (where an arrow on
/// one that faces north points, in sixteenths; 255 = it has no front),
/// group u16 (things of one group and size are built straight over each other,
/// 0 = it is in none), turns_over u8 (by how many quarters to the right it may be
/// turned by building the same thing over it, a bit for each; bit 0 is never set),
/// gives u16, given u16 (the item, and how many of it, one gets for taking it away;
/// 65535 = none),
/// from_x i16, from_z i16, to_x i16, to_z i16 (1/256 tile from the middle of one
/// that faces north: where an arm takes from and where it puts down, else 0),
/// under u8 (tiles to the other end of what goes on under the ground, at most;
/// 0 = it does not), under_way u8 (which way that is for one that faces north, in
/// sixteenths; of an exit it is the other way), n_areas u8, then per area
/// kind u8 (AREA_*), reach u32 (1/256 tile: half a side of the square round its
/// middle, or for AREA_RANGE the radius), least u32 (what is nearer than this is
/// out of a turret's range, else 0)
pub const TABLE_ENTITIES: u32 = 2;
/// Row index is the surface id. spawn_x i32, spawn_z i32 (tiles), day_phase u32
/// (time of day at tick 0 in 1/2^24, from noon), day_length u32 (ticks, 0 if
/// the sun stands still)
pub const TABLE_SURFACES: u32 = 3;
/// default_temp i32, max_temp i32 (1/1000 degree)
pub const TABLE_FLUIDS: u32 = 4;
/// categories u64, ticks u32 (at speed 1), flags u8 (RF_*), n_in u8, n_out u8,
/// then n_in + n_out RECIPE_PART records
pub const TABLE_RECIPES: u32 = 5;
/// level u32, power i32 (basis points), next u8 (255 = none)
pub const TABLE_QUALITIES: u32 = 6;
/// item u16 (its first product, 65535 = none), flags u8 (1 = never runs out),
/// normal u32 (what is in a tile of one that never runs out and yields 100 %)
pub const TABLE_RESOURCES: u32 = 7;
/// max_level u32, ticks u32 (per unit at lab speed 1), n_packs u8, then per
/// pack item u16, count u32; then first_level u32, n_needs u16 and tech u16 each
pub const TABLE_TECHS: u32 = 8;
// --- world-fix ---
/// Row = force id. flags u8 (1 = players belong to it unless told otherwise)
pub const TABLE_FORCES: u32 = 20;
/// Row = signal id / number of qualities; the remainder is the rank of the
/// quality by level. kind u8 (`SignalKind`), index u16 (in the table of that
/// kind), special u8 (`signals::special`; such a row's ids are not used),
/// colour u32 (0xRRGGBB, all ones for none)
pub const TABLE_SIGNALS: u32 = 21;
/// What a player picks from, in the order it is shown; the names are empty.
/// kind u8 (`SignalKind`), index u16 (in the table of that kind), group u16, row
/// u16 (both counted over the whole list)
pub const TABLE_PLACES: u32 = 23;
/// Row = `spec` of a shot or beam. look u8 (LOOK_*). The names are empty.
pub const TABLE_SHOTS: u32 = 22;
/// A bite or a blow: nothing flies.
pub const LOOK_NONE: u8 = 0;
pub const LOOK_BULLET: u8 = 1;
pub const LOOK_RAY: u8 = 2;
pub const LOOK_LIGHTNING: u8 = 3;
pub const LOOK_SPIT: u8 = 4;
pub const LOOK_FLAME: u8 = 5;
pub const LOOK_SHELL: u8 = 6;
pub const LOOK_ROCKET: u8 = 7;
// kind u8 (0 item, 1 fluid), id u16, min u64, max u64 (fluids in 1/65536 unit),
// chance u16 (65535 = certain)
pub const RECIPE_PART: usize = 21;

pub const GROUND_SOIL: u8 = 0;
pub const GROUND_TURF: u8 = 1;
pub const GROUND_SAND: u8 = 2;
pub const GROUND_ROCK: u8 = 3;
pub const GROUND_PAVED: u8 = 4;
pub const GROUND_WATER: u8 = 5;
/// Laid stone, as opposed to poured paving.
pub const GROUND_PATH: u8 = 6;
pub const GROUND_LAVA: u8 = 7;
/// Nothing underfoot, as around a platform in space.
pub const GROUND_SPACE: u8 = 8;

pub const BELT_PLAIN: u8 = 0;
pub const BELT_UNDERGROUND: u8 = 1;
pub const BELT_SPLITTER: u8 = 2;
pub const BELT_LOADER: u8 = 3;
pub const BELT_LINKED: u8 = 4;
pub const BELT_LANE_SPLITTER: u8 = 5;

/// A pump that draws from the tile before it, not from a pipe.
pub const PUMP_GROUND: u8 = 1;
/// `variant` of a robot: it is built by letting go of it, and then stands nowhere.
pub const LET_GO: u8 = 1;

/// What something does all round it: a pole gives power, a roboport's robots carry and
/// build, a beacon hands on its modules, a turret shoots, a drill digs.
pub const AREA_POWER: u8 = 0;
pub const AREA_CARRY: u8 = 1;
pub const AREA_BUILD: u8 = 2;
pub const AREA_BEACON: u8 = 3;
pub const AREA_RANGE: u8 = 4;
pub const AREA_DIG: u8 = 5;

pub const PF_BELT: u8 = 1;
pub const PF_ARM: u8 = 2;
/// May appear in a frame's `Anim` records.
pub const PF_ANIMATED: u8 = 4;
/// It matters which way it faces: an arm, say, or a machine with a pipe on one side.
pub const PF_FACES: u8 = 8;
/// It has a direction at all. Without this it stands one way only, whichever is asked for.
pub const PF_TURNS: u8 = 16;
/// It belongs in the supply area of a pole: it takes electricity or gives some.
pub const PF_WIRED: u8 = 32;
/// Track that stands on pillars.
pub const PF_HIGH: u8 = 64;

pub const IF_FUEL: u8 = 1;
pub const IF_MODULE: u8 = 2;

pub const RF_ENABLED: u8 = 1;
pub const RF_HIDDEN: u8 = 2;
pub const RF_BY_HAND: u8 = 4;

/// What a technology is given for, after its needs.
pub const TRIGGER_LAB: u8 = 0;
pub const TRIGGER_MAKE: u8 = 1;
pub const TRIGGER_MINE: u8 = 2;
pub const TRIGGER_BUILD: u8 = 3;
pub const TRIGGER_PLATFORM: u8 = 4;
pub const TRIGGER_OTHER: u8 = 5;

// ---- stats ----
// tick u64, entities u32, belt_items u32, last_tick_ns u64, avg_tick_ns u64
// (whole tp_tick call), frame_bytes u32 (written for the last frame, not its
// length), pending_events u32, avg_frame_ns u64
// (frame fill part), then totals since the world was opened: ticks u64,
// timers_fired u64, woken u64, deferred u64, popped u64, n_stages u32, and per
// stage ns u64 in tick order: actions, power, deadlines, belts, wake, fluids,
// circuits, trains, robots, combat, space, statistics.
pub const STATS: usize = 92;

// ---- marks (tp_query_marks, tp_query_marks_of): what the Alt view shows of the entities whose
// north-west tile lies in a chunk, but for trains, which are asked for by id.
//    0 sum u64 over all that follows: the same sum, the same answer
//    8 n_entities u32
//   12 at_text u32, from the start of the answer
// then per entity, only those with something to show, MARKED bytes:
//    0 id u32, 4 x i32, 8 z i32 (the middle of its footprint)
//   12 proto u16, 14 dir u8, 15 quality u8, 16 n_marks u32
// and behind each its marks, MARK bytes:
//    0 place u8 (MARK_MAKES to MARK_JOINT), 1 kind u8 (MARK_ITEM to MARK_SYMBOL)
//    2 quality u8 (255 for the ordinary one), 3 flags u8 (MARK_LEAVE to MARK_GIVES)
//    4 id u32
// A MARK_TEXT is a place behind at_text: length u16 and UTF-8.
pub const MARKS_HEADER: usize = 16;
pub const MARKED: usize = 20;
pub const MARK: usize = 8;
/// Bytes of a text that are sent.
pub const MARK_LETTERS: u32 = 32;
/// The recipe of a machine, what a drill digs, the icon of a panel or speaker.
pub const MARK_MAKES: u8 = 0;
pub const MARK_MODULE: u8 = 1;
pub const MARK_FILTER: u8 = 2;
/// Up to four things in a chest, a wagon, a tank or a constant combinator.
pub const MARK_HOLDS: u8 = 3;
/// Up to four things a chest asks its network for.
pub const MARK_ASKS: u8 = 4;
pub const MARK_AMMO: u8 = 5;
/// The way items go into the ground, and out of it, or through a loader.
pub const MARK_WAY_IN: u8 = 6;
pub const MARK_WAY_OUT: u8 = 7;
/// The way an arm carries: against its direction.
pub const MARK_CARRIES: u8 = 8;
/// The side of a splitter served first; its id is 0 for left, 1 for right.
pub const MARK_SIDE_IN: u8 = 9;
pub const MARK_SIDE_OUT: u8 = 10;
/// A combinator's operands, what it does with them and what it puts out.
pub const MARK_FIRST: u8 = 11;
pub const MARK_SIGN: u8 = 12;
pub const MARK_SECOND: u8 = 13;
pub const MARK_RESULT: u8 = 14;
/// The name of a train stop, the text of a panel.
pub const MARK_SAYS: u8 = 15;
/// Where a pipe can join a machine. The id is the fluid (65535 for none yet) plus,
/// from bit 16 on, four bits each: the tile of its footprint east and south of
/// the north-west one, and the way out of it, in quarter turns.
pub const MARK_JOINT: u8 = 16;
/// The id is a row of the table of that name.
pub const MARK_ITEM: u8 = 0;
pub const MARK_FLUID: u8 = 1;
pub const MARK_RECIPE: u8 = 2;
pub const MARK_RESOURCE: u8 = 3;
/// A signal id, with its quality in it.
pub const MARK_SIGNAL: u8 = 4;
/// A chunk of an asteroid, as in SignalKind::Chunk.
pub const MARK_CHUNK: u8 = 5;
/// An i32.
pub const MARK_NUMBER: u8 = 6;
pub const MARK_TEXT: u8 = 7;
pub const MARK_ARROW: u8 = 8;
/// A SIGN_* plus a number of its own.
pub const MARK_SYMBOL: u8 = 9;
/// A filter names what is left; a combinator is switched off.
pub const MARK_LEAVE: u8 = 1;
/// What a joint does; it can do both.
pub const MARK_TAKES: u8 = 2;
pub const MARK_GIVES: u8 = 4;
/// Operators in the order of `tp_circuit::Op`.
pub const SIGN_OP: u8 = 0;
/// Comparisons in the order of `tp_circuit::Cmp`.
pub const SIGN_CMP: u8 = 16;
/// 0 the most, 1 the least, 2 how many, 3 any, 4 stack size, 5 rocket load,
/// 6 by quality, 7 time.
pub const SIGN_SELECT: u8 = 32;
/// 0 open, 1 closed.
pub const SIGN_SWITCH: u8 = 48;
