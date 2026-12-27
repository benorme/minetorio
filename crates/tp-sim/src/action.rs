//! Everything that crosses the sim boundary, with its wire encoding: a `u8` tag
//! per kind followed by little-endian fields, as `Snapshot` writes them.

use crate::proto::{ResourceId, TechId};
use crate::robots::{RequestRules, RequestSection}; // robots
use crate::surface::Day;
use tp_base::*;

/// Which inventory of an entity an action addresses.
pub mod role {
    pub const MAIN: u8 = 0;
    pub const INPUT: u8 = 1;
    pub const OUTPUT: u8 = 2;
    pub const FUEL: u8 = 3;
    pub const MODULES: u8 = 4;
    pub const BURNT: u8 = 5;
    // --- robots ---
    /// Trash of a requester or buffer chest.
    pub const TRASH: u8 = 6;
    /// Robots docked in a roboport, for `PutStack` and `TakeStack` only.
    pub const ROBOTS: u8 = 7;
}
pub type InvRole = u8;

/// Slot value meaning "any slot".
pub const ANY_SLOT: u16 = u16::MAX;

state_enum! {
    #[derive(Clone, Debug, PartialEq)]
    pub enum ActionKind {
        /// Create the surface with the next free id.
        0 => CreateSurface {},
        /// Set all 1024 tiles of a chunk, row by row.
        1 => SetTiles { surface: SurfaceId, cx: i32, cy: i32, tiles: Vec<TileId> },
        /// `pos` is the footprint centre.
        2 => Build {
            surface: SurfaceId, proto: EntityProtoId, pos: Pos, dir: Dir,
            quality: QualityId, force: ForceId
        },
        3 => Mine { entity: EntityId },
        4 => Rotate { entity: EntityId, dir: Dir },
        /// `RecipeId::NONE` clears it.
        5 => SetRecipe { entity: EntityId, recipe: RecipeId, quality: QualityId },
        6 => PutStack { entity: EntityId, role: u8, slot: u16, stack: ItemStack },
        /// `ItemId::NONE` takes the first stack found.
        7 => TakeStack { entity: EntityId, role: u8, slot: u16, item: ItemId, count: u32 },
        8 => SetFilter { entity: EntityId, role: u8, slot: u16, item: ItemId },
        9 => SetBar { entity: EntityId, role: u8, bar: u16 },
        /// Turn an underground entrance into an exit or back, or a loader round.
        10 => Flip { entity: EntityId },
        /// Sides are 0 left, 1 right, 2 none. With a filter item, `out_side` is
        /// where that item goes.
        11 => SetSplitter { entity: EntityId, in_side: u8, out_side: u8, filter: ItemId },
        /// `limit` caps the hand, 0 for no cap. With `leave_listed` the filters
        /// name what not to take. `lanes` is a bit per lane it may take from.
        12 => SetInserter { entity: EntityId, limit: u8, leave_listed: bool, lanes: u8 },
        /// Add or cut the wire between two poles.
        13 => Wire { a: EntityId, b: EntityId, on: bool },
        /// Research now, or after what is queued.
        14 => SetResearch { force: ForceId, tech: TechId, queue: bool },
        15 => SetDay { surface: SurfaceId, day: Day },
        /// Set the ore of tiles: `(x, y)`, kind, amount.
        16 => SetOre { surface: SurfaceId, tiles: Vec<(Pos, (ResourceId, u32))> },
        // --- robots ---
        /// Replace the request sections of a requester or buffer chest. Sections
        /// of the same group elsewhere get the same filters.
        40 => SetRequests { entity: EntityId, sections: Vec<RequestSection> },
        41 => SetRequestRules { entity: EntityId, rules: RequestRules },
        /// What a storage chest accepts from robots. `QualityId::NONE` is any
        /// quality, `ItemId::NONE` anything.
        42 => SetStorageFilter { entity: EntityId, item: ItemId, quality: QualityId },
        /// Plan an entity for robots to build.
        43 => PlaceGhost {
            surface: SurfaceId, proto: EntityProtoId, pos: Pos, dir: Dir,
            quality: QualityId, force: ForceId
        },
        44 => CancelGhost { ghost: u32 },
        /// Have robots take an entity and its contents to storage, or not.
        45 => MarkDeconstruct { entity: EntityId, on: bool },
    }
}

state_struct! {
    #[derive(Clone, Debug, PartialEq)]
    pub struct Action {
        pub tick: Tick,
        pub player: PlayerId,
        pub seq: u32,
        pub kind: ActionKind,
    }
}

/// Why [`crate::World::push_action`] refused an action outright.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum PushError {
    /// Its tick has already run.
    Late,
    /// The same player already used this sequence number for that tick.
    Duplicate,
}

/// Why an action had no effect. Values of `Event::ActionRejected::reason`.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Reject {
    NoSuchEntity = 1,
    NoSuchSurface = 2,
    BadPrototype = 3,
    Blocked = 4,
    NotSupported = 5,
    BadRecipe = 6,
}

state_enum! {
    #[derive(Clone, Debug, PartialEq)]
    pub enum Event {
        0 => SurfaceCreated { surface: SurfaceId },
        1 => TilesChanged { surface: SurfaceId, cx: i32, cy: i32 },
        2 => EntityBuilt {
            entity: EntityId, surface: SurfaceId, proto: EntityProtoId, pos: Pos,
            dir: Dir, quality: QualityId
        },
        3 => EntityRemoved {
            entity: EntityId, surface: SurfaceId, pos: Pos, proto: EntityProtoId,
            dir: Dir, quality: QualityId
        },
        /// Direction, recipe or another setting changed. `old_dir` is the
        /// direction before; it equals the current one unless it was rotated.
        4 => EntityChanged { entity: EntityId, old_dir: Dir },
        /// Items leaving the sim for a player's own inventory.
        5 => GiveItems { player: PlayerId, stack: ItemStack },
        /// The host returns whatever it took for this action.
        6 => ActionRejected { player: PlayerId, seq: u32, reason: u8 },
        /// An item lost its place on a belt that was changed.
        7 => ItemSpilled { surface: SurfaceId, pos: Pos, stack: ItemStack },
        8 => ResearchFinished { force: ForceId, tech: u16, level: u32 },
        /// The ore on a tile (tile coordinates) is used up.
        9 => OreGone { surface: SurfaceId, x: i32, y: i32 },
        // --- robots ---
        40 => GhostPlaced {
            ghost: u32, surface: SurfaceId, proto: EntityProtoId, pos: Pos,
            dir: Dir, quality: QualityId
        },
        /// `built` is the entity it became, or `NONE`.
        41 => GhostRemoved { ghost: u32, built: EntityId },
        42 => DeconstructMarked { entity: EntityId, on: bool },
        /// A robot crashed with its cargo.
        43 => RobotLost { robot: ItemStack, cargo: ItemStack },
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn event_format_is_fixed() {
        let bytes = |e: Event| {
            let mut w = Writer::default();
            e.save(&mut w);
            assert_eq!(Event::load(&mut Reader::new(&w.buf)), Ok(e));
            w.buf
        };
        let e = Event::EntityRemoved {
            entity: EntityId(1), surface: SurfaceId(2), pos: Pos::new(3, -1),
            proto: EntityProtoId(4), dir: Dir::S, quality: QualityId(5),
        };
        assert_eq!(bytes(e), [3, 1, 0, 0, 0, 2, 0, 3, 0, 0, 0, 255, 255, 255, 255, 4, 0, 8, 5]);
        let e = Event::EntityChanged { entity: EntityId(1), old_dir: Dir::W };
        assert_eq!(bytes(e), [4, 1, 0, 0, 0, 12]);
    }

    #[test]
    fn wire_format_is_fixed() {
        let a = Action {
            tick: 5,
            player: PlayerId(2),
            seq: 9,
            kind: ActionKind::Rotate { entity: EntityId(258), dir: Dir::E },
        };
        let mut w = Writer::default();
        a.save(&mut w);
        assert_eq!(w.buf, [5, 0, 0, 0, 0, 0, 0, 0, 2, 0, 9, 0, 0, 0, 4, 2, 1, 0, 0, 4]);
        assert_eq!(Action::load(&mut Reader::new(&w.buf)), Ok(a));
        assert!(Action::load(&mut Reader::new(&w.buf[..19])).is_err());
    }
}
