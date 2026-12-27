//! Every geometric constant of the tile layer, in one place.
//!
//! Measured on an exported factory of 180,709 belt pieces (tests/topology.rs
//! checks all of them again when the export is there). Counts are pieces that
//! confirm the value; none contradicts it. Only the tile builder reads these
//! (plus `DEAD_END_INSET` and `SPLITTER_ENTRY` in the core); imported layouts bring their own
//! lengths and links.

/// Straight belt lane. 154,791 pieces.
pub const STRAIGHT_LEN: u16 = 256;
/// Inner lane of a curve. 7,574 pieces.
pub const CURVE_INNER_LEN: u16 = 106;
/// Outer lane of a curve. 7,574 pieces.
pub const CURVE_OUTER_LEN: u16 = 295;
/// Visible part of an underground entrance (tile edge to centre). 7,711 pieces.
pub const UNDERGROUND_IN_LEN: u16 = 128;
/// Visible part of an underground exit (tile centre to edge). 7,810 pieces.
pub const UNDERGROUND_OUT_LEN: u16 = 128;
/// Hidden part, per tile of distance between the two ends. 7,669 pairs, at
/// distances 1 to 11.
pub const UNDERGROUND_LEN_PER_TILE: u16 = 256;
/// Hidden part of an entrance without an exit. 42 pieces.
pub const UNDERGROUND_STUB_LEN: u16 = 256;
/// Splitter input half: reaches past the middle. 2,823 pieces.
pub const SPLITTER_IN_LEN: u16 = 179;
/// Splitter output half. 2,823 pieces.
pub const SPLITTER_OUT_LEN: u16 = 128;
/// Where an item enters a splitter's output half: the input half reaches this
/// far into it. From recorded motion: an item crossing with `x` units of its
/// step left appears at `51 + x` on a free lane (5,000 crossings, none else).
pub const SPLITTER_ENTRY: i32 = (SPLITTER_IN_LEN + SPLITTER_OUT_LEN) as i32 - 256;
/// Where a side-feeding belt's lanes land, measured along the target tile: the
/// lane nearer the target's start, and the one nearer its end. From recorded
/// motion: an item that crosses with `x` units of its step left appears at
/// `entry + x` on a free lane (several hundred entries at three speeds).
pub const SIDE_ENTRY_NEAR: u16 = 68;
pub const SIDE_ENTRY_FAR: u16 = 189;
/// Distance from the end of a dead-end lane at which its front item stops.
pub const DEAD_END_INSET: i32 = 0;
