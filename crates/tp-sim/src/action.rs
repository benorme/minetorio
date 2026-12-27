//! Everything that crosses the sim boundary, with its wire encoding: a `u8` tag
//! per kind followed by little-endian fields, as `Snapshot` writes them.

use tp_base::*;

/// Which inventory of an entity an action addresses.
pub mod role {
    pub const MAIN: u8 = 0;
    pub const INPUT: u8 = 1;
    pub const OUTPUT: u8 = 2;
    pub const FUEL: u8 = 3;
    pub const MODULES: u8 = 4;
    pub const BURNT: u8 = 5;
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
        3 => EntityRemoved { entity: EntityId, surface: SurfaceId, pos: Pos },
        /// Direction, recipe or another setting changed.
        4 => EntityChanged { entity: EntityId },
        /// Items leaving the sim for a player's own inventory.
        5 => GiveItems { player: PlayerId, stack: ItemStack },
        /// The host returns whatever it took for this action.
        6 => ActionRejected { player: PlayerId, seq: u32, reason: u8 },
    }
}

#[cfg(test)]
mod tests {
    use super::*;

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
