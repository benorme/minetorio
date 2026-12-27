//! Byte layouts that cross the C ABI. Everything is little-endian and packed;
//! readers must not assume alignment.
//!
//! Actions and events are not laid out here: `tp-sim` owns their encoding and
//! it crosses unchanged. The constants below only name its tags. Tests check
//! them against `tp-sim`, `include/throughput.h` and `mod/.../nat/Layout.java`.

pub const ABI_VERSION: u32 = 2;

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

// ---- render frame ----
// header: tick u64, n_items u32, n_arms u32, n_anims u32, reserved u32
pub const FRAME_HEADER: usize = 24;
// x i32, z i32 (1/256 tile), y i16 (1/16 block above ground top), item u16,
// quality u8, count u8, vx i8, vz i8 (units per tick)
pub const BELT_ITEM: usize = 16;
// entity u32, x i32, z i32 (pivot), rot u16 (65536/turn, 0 = north,
// clockwise), ext u16 (hand distance, 1/256 tile), item u16 (NO_ITEM = empty),
// quality u8, count u8, pad u32
pub const ARM: usize = 24;
// entity u32, state u8 (0 idle, 1 working), progress u8 (phase, 256/cycle), pad u16
pub const ANIM: usize = 8;
pub const NO_ITEM: u16 = u16::MAX;
pub const MAX_VIEWS: usize = 4;

// ---- chunk query ----
// 1024 tile ids u16, row-major (z * 32 + x); count u32; ENTITY records.
pub const TILE_NONE: u16 = u16::MAX;
pub const CHUNK_TILES_BYTES: usize = 32 * 32 * 2;
// entity u32, proto u16, x i32, z i32 (centre of the footprint as snapped to
// tiles, 1/256 tile), dir u8 (0..15), quality u8, shape u16. Packed: 18 bytes.
// Footprint w/h swap when dir & 7 == 4 (east and west).
pub const ENTITY: usize = 18;
/// Belt `shape`: 0 straight, 1 fed from its left side, 2 fed from its right side.
pub const SHAPE_BELT_LEFT: u16 = 1;
pub const SHAPE_BELT_RIGHT: u16 = 2;

// ---- tp_query_entity ----
// head, DETAIL_HEAD bytes:
//    0 head_len u16 (skip to it: later versions append fields)
//    2 surface u16
//    4 ENTITY record
//   22 class u8 (CLASS_*)
//   23 state u8 (STATE_*)
//   24 progress u16 (of the current job, 0..65535)
//   26 recipe u16 (65535 = none)
//   28 recipe_quality u8
//   29 energy u8 (ENERGY_*)
//   30 bonus_progress u16 (towards a free extra craft, basis points)
//   32 cycles u32 (finished crafts, wraps)
//   36 clock_rate u16 (speed of its power clock, 0..65535; 65535 = full)
//   38 force u8
//   39 n_inventories u8
//   40 craft_len u64 (time per craft at full power, 1/2^20 tick)
//   48 draw u64 (electric draw at full power, micro-joules per tick)
// then per inventory an INVENTORY head and `n_slots` SLOT records. Trailing
// bytes after the last inventory belong to later versions; ignore them.
pub const DETAIL_HEAD: usize = 56;
// role u8 (ROLE_*), flags u8 (INV_*), bar u16, n_slots u16
pub const INVENTORY: usize = 6;
// item u16 (NO_ITEM = empty; with count 0, reserved for that item), quality u8,
// pad u8, count u32, filter u16 (NO_ITEM = none)
pub const SLOT: usize = 10;
/// `bar` and `filter` are real. Without it the core did not report them.
pub const INV_SETTINGS: u8 = 1;

pub const CLASS_INERT: u8 = 0;
pub const CLASS_CHEST: u8 = 1;
pub const CLASS_CRAFTER: u8 = 2;

pub const STATE_NO_RECIPE: u8 = 0;
pub const STATE_WAITING: u8 = 1;
pub const STATE_WORKING: u8 = 2;
pub const STATE_OUTPUT_FULL: u8 = 3;
pub const STATE_NO_FUEL: u8 = 4;

pub const ENERGY_VOID: u8 = 0;
pub const ENERGY_ELECTRIC: u8 = 1;
pub const ENERGY_BURNER: u8 = 2;
pub const ENERGY_HEAT: u8 = 3;
pub const ENERGY_FLUID: u8 = 4;

// ---- events (tp_sim::Event): kind u8, fields. No length field: a reader must
// know every kind, which ABI_VERSION guarantees. ----
/// surface u16
pub const EV_SURFACE_CREATED: u8 = 0;
/// surface u16, cx i32, cz i32
pub const EV_TILES_CHANGED: u8 = 1;
/// entity u32, surface u16, proto u16, x i32, z i32, dir u8, quality u8.
/// x, z are as built, not snapped to tiles.
pub const EV_BUILT: u8 = 2;
/// entity u32, surface u16, x i32, z i32
pub const EV_REMOVED: u8 = 3;
/// entity u32
pub const EV_CHANGED: u8 = 4;
/// player u16, item u16, quality u8, count u32
pub const EV_GIVE_ITEMS: u8 = 5;
/// player u16, seq u32, reason u8 (REJECT_*)
pub const EV_REJECTED: u8 = 6;

pub const REJECT_NO_ENTITY: u8 = 1;
pub const REJECT_NO_SURFACE: u8 = 2;
pub const REJECT_BAD_PROTO: u8 = 3;
pub const REJECT_BLOCKED: u8 = 4;
pub const REJECT_UNSUPPORTED: u8 = 5;
pub const REJECT_BAD_RECIPE: u8 = 6;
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

pub const ROLE_MAIN: u8 = 0;
pub const ROLE_INPUT: u8 = 1;
pub const ROLE_OUTPUT: u8 = 2;
pub const ROLE_FUEL: u8 = 3;
pub const ROLE_MODULES: u8 = 4;
pub const ROLE_BURNT: u8 = 5;
pub const ANY_SLOT: u16 = u16::MAX;

// ---- prototype tables: count u32, then per row: row_len u16 (bytes after this
// field), name_len u16, name, fields. Row index is the id. Skip unknown tails.
/// ground u8 (GROUND_*)
pub const TABLE_TILES: u32 = 0;
/// stack_size u32, places u16 (entity prototype, 65535 = none), flags u8 (IF_*)
pub const TABLE_ITEMS: u32 = 1;
/// w u8, h u8 (tiles, facing north), height u8 (blocks), flags u8 (PF_*),
/// class u8 (CLASS_*), module_slots u16, categories u64 (recipes it can make)
pub const TABLE_ENTITIES: u32 = 2;
/// spawn_x i32, spawn_z i32 (tiles)
pub const TABLE_SURFACES: u32 = 3;
/// default_temp i32, max_temp i32 (1/1000 degree)
pub const TABLE_FLUIDS: u32 = 4;
/// categories u64, ticks u32 (at speed 1), flags u8 (RF_*), n_in u8, n_out u8,
/// then n_in + n_out RECIPE_PART records
pub const TABLE_RECIPES: u32 = 5;
/// level u32, power i32 (basis points), next u8 (255 = none)
pub const TABLE_QUALITIES: u32 = 6;
// kind u8 (0 item, 1 fluid), id u16, min u64, max u64 (fluids in 1/65536 unit),
// chance u16 (65535 = certain)
pub const RECIPE_PART: usize = 21;

pub const GROUND_SOIL: u8 = 0;
pub const GROUND_TURF: u8 = 1;
pub const GROUND_SAND: u8 = 2;
pub const GROUND_ROCK: u8 = 3;
pub const GROUND_PAVED: u8 = 4;
pub const GROUND_WATER: u8 = 5;

pub const PF_BELT: u8 = 1;
pub const PF_ARM: u8 = 2;
/// May appear in a frame's `Anim` records.
pub const PF_ANIMATED: u8 = 4;

pub const IF_FUEL: u8 = 1;
pub const IF_MODULE: u8 = 2;

pub const RF_ENABLED: u8 = 1;
pub const RF_HIDDEN: u8 = 2;

// ---- stats ----
// tick u64, entities u32, belt_items u32, last_tick_ns u64, avg_tick_ns u64
// (whole tp_tick call), frame_bytes u32, pending_events u32, avg_frame_ns u64
// (frame fill part), then totals since the world was opened: ticks u64,
// timers_fired u64, woken u64, deferred u64, popped u64, n_stages u32, and per
// stage ns u64 in tick order: actions, power, deadlines, belts, wake, fluids,
// circuits, trains, robots.
pub const STATS: usize = 92;
