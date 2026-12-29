//! Everything that crosses the sim boundary, with its wire encoding: a `u8` tag
//! per kind followed by little-endian fields, as `Snapshot` writes them.

use crate::control::{Control, DeviceSettings, WireEnd}; // --- circuits ---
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
    pub const TRASH: u8 = 60;
    /// Robots docked in a roboport, for `PutStack` and `TakeStack` only.
    pub const ROBOTS: u8 = 61;
    // --- combat ---
    /// Magazines in a turret.
    pub const AMMO: u8 = 90;
    // --- space ---
    /// What a rocket silo is to send up.
    pub const CARGO: u8 = 100;
}
pub type InvRole = u8;

/// `Event::GiveItems::seq` of items no action asked for.
pub const NO_SEQ: u32 = u32::MAX;

/// Slot value meaning "any slot".
pub const ANY_SLOT: u16 = u16::MAX;

/// The same for the fluid boxes of an entity.
pub const ANY_BOX: u8 = u8::MAX;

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
        /// Mirrors a machine with fluid boxes.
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
        /// Tiles, `(x, y)`, on which something the sim knows nothing of stands,
        /// such as a wall of the host's world, or no longer does. Nothing is
        /// built there meanwhile; what stands there already stays.
        17 => SetObstacles { surface: SurfaceId, tiles: Vec<(Pos, bool)> },
        /// Create a surface with this name, unless there is one.
        18 => OpenSurface { name: String },
        /// Create a surface with this name, which there must not be yet, whose land
        /// is made up from these settings; see `land.rs`.
        19 => OpenLand { name: String, land: tp_land::Settings },
        /// Somebody is about to look at these chunks of such a surface.
        20 => OpenChunks { surface: SurfaceId, chunks: Vec<(i32, i32)> },
        /// A force sees the chunks up to `reach` around this one, as one of its
        /// players is there. Only the host says so.
        23 => See { surface: SurfaceId, force: ForceId, cx: i32, cy: i32, reach: u8 },
        /// Lay an item's floor on tiles, `(x, y)`, turned so many times: one item
        /// for each. Where it does not go, the item comes back.
        21 => LayFloor { surface: SurfaceId, item: ItemId, quality: QualityId, turns: u8, tiles: Vec<Pos> },
        /// Take up what was laid on tiles, down to what is under it.
        22 => TakeFloor { surface: SurfaceId, tiles: Vec<Pos> },
        /// Put the contents of a chest or cargo wagon in order: the kinds as they
        /// are displayed, full stacks first. Filters and the bar stay.
        24 => Sort { entity: EntityId, role: u8 },
        // --- circuits ---
        /// Add or cut a red or green wire.
        40 => WireSignal { a: WireEnd, b: WireEnd, green: bool, on: bool },
        /// Add or cut a copper wire with a power switch at an end.
        41 => WireCopper { a: WireEnd, b: WireEnd, on: bool },
        /// Circuit settings of anything but a combinator.
        42 => SetControl { entity: EntityId, control: Control },
        /// A combinator's settings; the kind has to match.
        43 => SetCombinator { entity: EntityId, params: tp_circuit::Params },
        /// Settings of a lamp, speaker, display panel or power switch.
        44 => SetDevice { entity: EntityId, settings: DeviceSettings },
        /// Have an arm filter even while its list is empty, which then lets
        /// nothing through. Off, an empty list is no filter.
        45 => SetFiltering { entity: EntityId, on: bool },
        /// Give an entity what is set on another, as far as it goes over from the
        /// one to the other; see `settings.rs`.
        46 => CopySettings { from: EntityId, to: EntityId },
        // --- fluids ---
        /// The one fluid a pump may move, `FluidId::NONE` for any.
        50 => SetPumpFilter { entity: EntityId, fluid: FluidId },
        /// Throw away the fluid in one fluid box, by its number, or in every one of
        /// the entity's for `ANY_BOX`. With `all`, that of all the pipes and tanks
        /// it is joined to as well.
        51 => Flush { entity: EntityId, slot: u8, all: bool },
        // --- robots ---
        /// Replace the request sections of a requester or buffer chest. Sections
        /// of the same group elsewhere get the same filters.
        60 => SetRequests { entity: EntityId, sections: Vec<RequestSection> },
        61 => SetRequestRules { entity: EntityId, rules: RequestRules },
        /// What a storage chest accepts from robots. `QualityId::NONE` is any
        /// quality, `ItemId::NONE` anything.
        62 => SetStorageFilter { entity: EntityId, item: ItemId, quality: QualityId },
        /// Plan an entity for robots to build.
        63 => PlaceGhost {
            surface: SurfaceId, proto: EntityProtoId, pos: Pos, dir: Dir,
            quality: QualityId, force: ForceId
        },
        64 => CancelGhost { ghost: u32 },
        /// Have robots take an entity and its contents to storage, or not.
        65 => MarkDeconstruct { entity: EntityId, on: bool },
        // --- rail --- (a train is named by any of its carriages)
        /// `limit` of `u32::MAX` for none.
        70 => SetStop { entity: EntityId, name: String, limit: u32, priority: u8, enabled: bool },
        71 => SetSchedule { entity: EntityId, schedule: crate::rail_sched::TrainSchedule, current: u32 },
        72 => SetTrainManual { entity: EntityId, manual: bool },
        /// Leave for a record now.
        73 => SendTrain { entity: EntityId, record: u32 },
        /// Uncouple behind a carriage, and couple with what touches the ends.
        74 => PartTrain { entity: EntityId },
        75 => JoinTrain { entity: EntityId },
        /// Paint a train stop or a carriage, `0xRRGGBB`; anything above that takes
        /// the paint off.
        76 => SetColour { entity: EntityId, colour: u32 },
        // --- world-fix ---
        /// Take a technology off a force's queue: its last entry, or if it has
        /// none the research going on, which gives way to the next in the queue.
        /// Named by technology and not by place, as others may change the queue
        /// meanwhile. What needed it stays queued and is skipped if still closed.
        80 => DropResearch { force: ForceId, tech: TechId },
        /// A player has made something `times` over with their hands, out of what
        /// they carry. Nothing moves in here: it is counted, and may be what a
        /// technology waits for. `surface` is where they stand, or `NONE`.
        81 => Handmade { surface: SurfaceId, recipe: RecipeId, quality: QualityId, times: u32 },
        /// Hand the player all that lies on belts within `reach`, in 1/256 tile, of
        /// a place, which is where they stand. Only the host says so.
        82 => Gather { surface: SurfaceId, pos: Pos, reach: u32 },
        // --- combat ---
        /// Targets a turret shoots at first, best first, by prototype; with
        /// `only` it spares all others.
        90 => SetPriority { entity: EntityId, targets: Vec<EntityProtoId>, only: bool },
        /// Whether what a force loses in a fight is planned anew for robots.
        91 => SetRebuild { force: ForceId, on: bool },
        // The rest is for tests and the mod's test world.
        /// The force's creatures attack every other force from now on. `evolution`
        /// in 1/65536. Say so before the force has any entities.
        92 => DebugHive { force: ForceId, evolution: u32 },
        /// Build anything for anyone, nests included.
        93 => DebugBuild {
            surface: SurfaceId, proto: EntityProtoId, pos: Pos, dir: Dir,
            quality: QualityId, force: ForceId
        },
        /// Creatures in a block around `pos`, at rest or (`raid`) on the attack.
        94 => DebugCreatures {
            surface: SurfaceId, proto: EntityProtoId, pos: Pos, count: u32, force: ForceId, raid: bool
        },
        /// Hurt an entity: whole points of damage of a type.
        95 => DebugDamage { entity: EntityId, kind: u8, amount: u32 },
        /// Whole units of pollution into the air of a chunk.
        96 => DebugPollution { surface: SurfaceId, cx: i32, cy: i32, amount: u32 },
        // --- space --- (platforms are numbered by the space crate)
        /// Plan a platform over a location. It gets its surface at once, and its
        /// hub when a rocket brings a starter pack.
        100 => CreatePlatform { force: ForceId, location: tp_space::LocationId, name: String },
        /// Say which place a surface on the ground is.
        101 => SetPlanet { surface: SurfaceId, location: tp_space::LocationId },
        102 => SetPlatformSchedule { platform: u32, schedule: crate::space::PlatformSchedule, current: u32 },
        103 => SetPlatformPaused { platform: u32, paused: bool },
        /// Leave for a location now. Unless the schedule goes there, a passing
        /// stop is added.
        104 => SendPlatform { platform: u32, to: tp_space::LocationId },
        /// Send up all the cargo a silo's rocket lifts.
        105 => LaunchRocket { silo: EntityId, platform: u32 },
        /// Replace what a hub or landing pad asks for.
        106 => SetSpaceRequests { entity: EntityId, sections: Vec<crate::space::SpaceSection> },
        /// Have a silo ask for what platforms overhead lack. Off, arms fill it
        /// with whatever they bring.
        107 => SetSilo { entity: EntityId, automatic: bool },
        /// The chunks a collector takes; an empty list is any.
        108 => SetCollector { entity: EntityId, chunks: Vec<crate::proto::AsteroidChunkId> },
        /// Drop items from a hub to a landing pad. With `NONE` it is the pad of
        /// the place below; without one nothing is dropped.
        109 => DropCargo { hub: EntityId, pad: EntityId, item: ItemId, quality: QualityId, count: u32 },
    }
}

/// Who acts when no player does: the host, telling what is so in its world. Within a tick
/// this comes before what players do, who have seen it already.
pub const HOST: PlayerId = PlayerId(u16::MAX);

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
    // --- fluids ---
    /// It would join pipes that hold or are meant for different fluids.
    FluidMix = 50,
    // --- rail ---
    /// It needs track, and there is none near enough or not enough of it.
    NoTrack = 70,
    // --- world-fix ---
    /// It is for a force the player is not in.
    WrongForce = 80,
    /// The recipe has not been researched.
    Locked = 81,
    // --- space ---
    NoSuchPlatform = 100,
    /// The two ends are not at the same place.
    NotThere = 101,
    /// No rocket stands ready.
    NoRocket = 102,
    /// It has to stand on a platform's foundation, with open space where it
    /// needs that.
    NoFoundation = 103,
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
        /// `seq` is that of the action they answer, or `NO_SEQ` if none does.
        5 => GiveItems { player: PlayerId, seq: u32, stack: ItemStack },
        /// The host returns whatever it took for this action.
        6 => ActionRejected { player: PlayerId, seq: u32, reason: u8 },
        /// An item lost its place on a belt that was changed.
        7 => ItemSpilled { surface: SurfaceId, pos: Pos, stack: ItemStack },
        8 => ResearchFinished { force: ForceId, tech: u16, level: u32 },
        /// The ore on a tile (tile coordinates) is used up; which it was, nobody can ask any more.
        9 => OreGone { surface: SurfaceId, x: i32, y: i32, kind: ResourceId },
        // --- circuits ---
        /// A speaker starts or stops. `value` is the signal its condition
        /// looks at. What to play or show is in its settings.
        40 => Speaker { entity: EntityId, playing: bool, value: i32 },
        // --- robots ---
        60 => GhostPlaced {
            ghost: u32, surface: SurfaceId, proto: EntityProtoId, pos: Pos,
            dir: Dir, quality: QualityId
        },
        /// `built` is the entity it became, or `NONE`.
        61 => GhostRemoved { ghost: u32, built: EntityId },
        62 => DeconstructMarked { entity: EntityId, on: bool },
        /// A robot crashed with its cargo.
        63 => RobotLost { robot: ItemStack, cargo: ItemStack },
        /// What is to be built or taken away in a chunk is something else. Once in a tick for each, however much it is.
        64 => PlansChanged { surface: SurfaceId, cx: i32, cy: i32 },
        // --- rail --- (a train is named by its first carriage)
        /// `state` is a `tp_rail::SignalState`.
        70 => SignalChanged { entity: EntityId, state: u8 },
        /// `stop` is `NONE` where it went to a piece of track.
        71 => TrainArrived { train: EntityId, stop: EntityId },
        72 => TrainDeparted { train: EntityId, stop: EntityId },
        /// Two trains started to overlap.
        73 => TrainsMet { a: EntityId, b: EntityId },
        // --- combat ---
        /// An entity at full health was hit. Not repeated until it is whole
        /// again. Its health is a view: `World::health`.
        90 => EntityHurt { entity: EntityId, surface: SurfaceId, pos: Pos },
        /// It is at full health again.
        91 => EntityMended { entity: EntityId },
        /// It was destroyed by a force. Comes after its `EntityRemoved`.
        92 => EntityDestroyed { entity: EntityId, surface: SurfaceId, proto: EntityProtoId, pos: Pos, by: ForceId },
        /// `body` and `life` are what the frame called it, `facing` where it looked.
        93 => CreatureDied { surface: SurfaceId, proto: EntityProtoId, pos: Pos, by: ForceId, body: u32, life: u8, facing: u16 },
        94 => GateMoved { entity: EntityId, open: bool },
        /// A radar sees the chunks up to `reach` around this one.
        95 => ChunksSeen { entity: EntityId, surface: SurfaceId, cx: i32, cy: i32, reach: u8 },
        // --- space ---
        100 => PlatformCreated { platform: u32, surface: SurfaceId },
        /// `state` is a `tp_space::State`.
        101 => PlatformState { platform: u32, state: u8 },
        102 => PlatformArrived { platform: u32, location: tp_space::LocationId },
        103 => PlatformDeparted { platform: u32, location: tp_space::LocationId },
        /// A rocket left a silo, or a pod a hub.
        104 => PodSent { pod: u32, from: EntityId },
        /// `at` is a hub or landing pad, or `NONE`.
        105 => PodLanded { pod: u32, at: EntityId },
        /// `(x, y)` is the tile, `health` what the asteroid had left.
        106 => AsteroidHit { platform: u32, x: i32, y: i32, health: u32 },
        /// It went through without stopping.
        107 => PlatformPassed { platform: u32, location: tp_space::LocationId },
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
