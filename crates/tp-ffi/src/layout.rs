//! Byte layouts that cross the C ABI. Everything is little-endian and packed;
//! readers must not assume alignment. This module is the single source for the
//! real core, `include/throughput.h` and `mod/.../nat/Layout.java`.

pub const ABI_VERSION: u32 = 1;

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
// entity u32, proto u16, x i32, z i32 (footprint centre, 1/256 tile), dir u8,
// quality u8, shape u16. Packed: 18 bytes. Footprint w/h swap for dir E and W.
pub const ENTITY: usize = 18;
/// Belt `shape`: 0 straight, 1 fed from its left side, 2 fed from its right side.
pub const SHAPE_BELT_LEFT: u16 = 1;
pub const SHAPE_BELT_RIGHT: u16 = 2;

// ---- tp_query_entity ----
// surface u16, ENTITY record, state u8, progress u8

// ---- events: kind u8, pad u8, payload_len u16, payload ----
pub const EVENT_HEADER: usize = 4;
/// surface u16, ENTITY record. Removed carries the record as it was.
pub const EV_BUILT: u8 = 1;
pub const EV_REMOVED: u8 = 2;
pub const EV_CHANGED: u8 = 3;
/// player u16, item u16, quality u8, pad u8, count u32
pub const EV_GIVE_ITEMS: u8 = 4;

// ---- actions: tick u64 (0 = next tick), player u16, seq u32, kind u8, payload ----
pub const ACTION_HEADER: usize = 15;
/// surface u16, proto u16, x i32, z i32 (centre), dir u8, quality u8
pub const AC_BUILD: u8 = 1;
/// entity u32
pub const AC_MINE: u8 = 2;
/// entity u32, dir u8
pub const AC_ROTATE: u8 = 3;
/// entity u32, recipe u16
pub const AC_SET_RECIPE: u8 = 4;
/// entity u32, item u16, quality u8, count u32
pub const AC_PUT_STACK: u8 = 5;
pub const AC_TAKE_STACK: u8 = 6;
/// entity u32, slot u8, item u16
pub const AC_SET_FILTER: u8 = 7;

// ---- prototype tables: count u32, then per row: row_len u16 (bytes after this
// field), name_len u16, name, fields. Row index is the id. Skip unknown tails.
/// fields: ground u8 (GROUND_*)
pub const TABLE_TILES: u32 = 0;
/// fields: stack_size u32
pub const TABLE_ITEMS: u32 = 1;
/// fields: w u8, h u8 (tiles, facing north), height u8 (blocks), flags u8 (PF_*)
pub const TABLE_ENTITIES: u32 = 2;
/// fields: spawn_x i32, spawn_z i32 (tiles)
pub const TABLE_SURFACES: u32 = 3;

pub const GROUND_SOIL: u8 = 0;
pub const GROUND_TURF: u8 = 1;
pub const GROUND_SAND: u8 = 2;
pub const GROUND_ROCK: u8 = 3;
pub const GROUND_PAVED: u8 = 4;
pub const GROUND_WATER: u8 = 5;

pub const PF_BELT: u8 = 1;
pub const PF_ARM: u8 = 2;
pub const PF_ANIMATED: u8 = 4;

// ---- stats: tick u64, entities u32, belt_items u32, last_tick_ns u64,
// avg_tick_ns u64, frame_bytes u32, pending_events u32
pub const STATS: usize = 40;
