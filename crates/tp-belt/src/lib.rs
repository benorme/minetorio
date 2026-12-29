//! Transport lanes. See docs/DESIGN.md section 7.
//!
//! Layers, bottom up:
//! - [`BeltNet`]: segments with gap rings and the per-tick pass (`net`), built
//!   from *lines* and links (`topo`), with item access for machines (`access`).
//! - [`TileBuilder`]: derives lines and links from pieces on a tile grid.
//!
//! Position convention: a position is the distance from the start of a line or
//! segment, in units (256 per tile). An item exactly on the joint between two
//! lines belongs to the upstream one, at `pos == len`.
#![forbid(unsafe_code)]

mod access;
pub mod geom;
mod net;
mod snap;
mod tiles;
mod topo;
mod units;
mod watch;

pub use access::{Hit, LaneItem, WaitKind};
pub use net::{BeltNet, Stats};
pub use tiles::{BeltShape, Lie, Piece, PieceKind, TileBuilder};
pub use topo::{LineDesc, Spill, SplitterConfig, TopoError};

use tp_base::{dense_id, ItemId, QualityId};

/// Minimum distance between two items on a lane, whatever their stack count.
pub const SPACING: i32 = 64;
/// Default segment length cap in units (32 tiles).
pub const SEG_CAP: u32 = 8192;
/// Speeds must stay below `SPACING`, so at most one item leaves a lane per tick.
pub const MAX_SPEED: u8 = 63;

dense_id!(/// A line: one lane of one piece. Slot index, reused after removal.
    LineId, u32);
dense_id!(/// A segment. Valid until the next `commit` that rebuilds it.
    SegId, u32);
dense_id!(SplitterId, u32);
dense_id!(/// A subscription, see [`BeltNet::watch`].
    WatchId, u32);

/// A place on a lane: segment and distance from its start.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Loc {
    pub seg: SegId,
    pub pos: i32,
}

/// What one belt slot carries: item (bits 0..16), quality (16..24), stack count (24..32).
#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Debug, Default)]
pub struct Payload(pub u32);

impl Payload {
    pub const ITEM_MASK: u32 = 0x0000_FFFF;
    pub const ITEM_QUALITY_MASK: u32 = 0x00FF_FFFF;
    pub const fn new(item: ItemId, quality: QualityId, count: u8) -> Self {
        Payload(item.0 as u32 | (quality.0 as u32) << 16 | (count as u32) << 24)
    }
    pub const fn item(self) -> ItemId {
        ItemId(self.0 as u16)
    }
    pub const fn quality(self) -> QualityId {
        QualityId((self.0 >> 16) as u8)
    }
    pub const fn count(self) -> u8 {
        (self.0 >> 24) as u8
    }
}
