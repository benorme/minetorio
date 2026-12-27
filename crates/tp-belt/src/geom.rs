//! Every geometric constant of the tile layer, in one place.
//!
//! VERIFY: none of these has been checked against exported data yet. Only the
//! tile builder reads them (plus `DEAD_END_INSET` in the core); imported
//! layouts bring their own lengths and links.

/// VERIFY: straight belt lane.
pub const STRAIGHT_LEN: u16 = 256;
/// VERIFY: inner lane of a curve.
pub const CURVE_INNER_LEN: u16 = 106;
/// VERIFY: outer lane of a curve.
pub const CURVE_OUTER_LEN: u16 = 295;
/// VERIFY: visible part of an underground entrance (tile edge to centre).
pub const UNDERGROUND_IN_LEN: u16 = 128;
/// VERIFY: visible part of an underground exit (tile centre to edge).
pub const UNDERGROUND_OUT_LEN: u16 = 128;
/// VERIFY: hidden part, per tile of distance between the two ends.
pub const UNDERGROUND_LEN_PER_TILE: u16 = 256;
/// VERIFY: splitter input half and output half.
pub const SPLITTER_IN_LEN: u16 = 128;
pub const SPLITTER_OUT_LEN: u16 = 128;
/// VERIFY: where a side-feeding belt's lanes land, measured along the target
/// tile: the lane nearer the target's start, and the one nearer its end.
pub const SIDE_ENTRY_NEAR: u16 = 68;
pub const SIDE_ENTRY_FAR: u16 = 188;
/// VERIFY: distance from the end of a dead-end lane at which its front item stops.
pub const DEAD_END_INSET: i32 = 0;
