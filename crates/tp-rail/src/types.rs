//! Public value types.

use tp_base::{dense_id, FluidId, ItemId, Pos, QualityId};

dense_id!(/// A track piece. Ids are never reused.
    PieceId, u32);
dense_id!(/// A signal. Ids are never reused.
    SignalId, u32);
dense_id!(/// A train stop. Ids are never reused.
    StopId, u32);
dense_id!(/// A train. Ids are never reused.
    TrainId, u32);
dense_id!(/// A maximal run of pieces. Ids are reused after edits.
    SectionId, u32);
dense_id!(/// Sections not separated by a signal. Ids are reused after edits.
    BlockId, u32);
dense_id!(/// A stop name, interned by the caller.
    NameId, u32);

/// Speed units per tile per tick (Q24): 1/65536 of a position unit.
pub const SPEED_ONE: u32 = 1 << 24;
/// One, in the Q16 inputs.
pub const Q16: u32 = 1 << 16;
/// Fastest allowed train, 8 tiles per tick.
pub const MAX_SPEED: u32 = 8 * SPEED_ONE;
/// A stop without a train limit.
pub const NO_LIMIT: u32 = u32::MAX;

/// Where a piece ends. Ends with the same `joint` meet there; a train
/// arriving on an end of one `side` may continue on every end of the other.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct End {
    pub joint: u64,
    /// 0 or 1.
    pub side: u8,
    /// Used only by the routing heuristic. Must agree for all ends of a joint.
    pub pos: Pos,
}

/// A point on the track, seen in a direction of travel.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct TrackPos {
    pub piece: PieceId,
    /// 0 travels from end 0 to end 1.
    pub dir: u8,
    /// Distance travelled into the piece, `0..=len`.
    pub offset: u32,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum RailError {
    /// Unknown or removed id, or an argument out of range.
    Invalid,
    /// The piece is shorter than the straight line between its ends.
    TooShort,
    /// There is a train on the piece.
    Occupied,
    /// The joint already has a signal for that direction, or no room for
    /// another piece.
    Taken,
    /// The track behind the head is shorter than the train.
    NoRoom,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum SignalKind {
    Normal = 0,
    Chain = 1,
}

/// Derived from the block behind the signal and, for chain signals, from the
/// signals that follow.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum SignalState {
    /// Block occupied, or a chain signal none of whose exits is open.
    Closed = 0,
    /// Held shut by [`crate::Rail::set_signal_closed`].
    ClosedByCircuit = 1,
    /// A train has claimed the block and is on its way.
    Reserved = 2,
    /// Chain only: some exits are open.
    Partial = 3,
    Open = 4,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct StopSpec {
    /// Where the leading end of an arriving train comes to rest.
    pub at: TrackPos,
    pub name: NameId,
    /// Trains that may be inbound or standing here at once.
    pub limit: u32,
    /// Higher is served first.
    pub priority: u8,
    pub enabled: bool,
}

/// What the burning fuel does to a locomotive. `accel == 0` means no fuel.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Fuel {
    pub accel_q16: u32,
    pub top_speed_q16: u32,
}

impl Fuel {
    pub const PLAIN: Fuel = Fuel { accel_q16: Q16, top_speed_q16: Q16 };
    pub const NONE: Fuel = Fuel { accel_q16: 0, top_speed_q16: 0 };
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Loco {
    /// Pull in force units, Q16: rated power in kW divided by 60.
    pub traction_q16: u32,
    /// Pulls towards carriage 0. Only locomotives facing the way the train
    /// travels pull.
    pub faces_front: bool,
    pub fuel: Fuel,
}

/// One vehicle. Lengths are in position units, forces in Q16.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Carriage {
    /// Between its two joints.
    pub joint_distance: u32,
    /// Joint to neighbour's joint; a coupling uses the mean of both sides.
    pub connection_distance: u32,
    /// Body beyond the outer joint, counted at the two ends of the train.
    pub overhang: u32,
    pub weight: u32,
    pub friction_q16: u32,
    pub braking_q16: u32,
    pub air_q16: u32,
    /// Speed units; 0 leaves it out of the average.
    pub max_speed: u32,
    pub loco: Option<Loco>,
}

/// Where a standing carriage is: its two joints, seen facing carriage 0.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct CarriageSpot {
    pub index: u32,
    pub front: TrackPos,
    pub back: TrackPos,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum TrainState {
    OnPath = 0,
    ArriveSignal = 1,
    ArriveStop = 2,
    WaitSignal = 3,
    WaitStop = 4,
    NoPath = 5,
    DestinationFull = 6,
    NoSchedule = 7,
    /// Braking after a switch to manual mode.
    ManualStop = 8,
    Manual = 9,
    NoFuel = 10,
}

impl TrainState {
    pub(crate) const ALL: [TrainState; 11] = [
        TrainState::OnPath,
        TrainState::ArriveSignal,
        TrainState::ArriveStop,
        TrainState::WaitSignal,
        TrainState::WaitStop,
        TrainState::NoPath,
        TrainState::DestinationFull,
        TrainState::NoSchedule,
        TrainState::ManualStop,
        TrainState::Manual,
        TrainState::NoFuel,
    ];
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Cmp {
    Lt = 0,
    Le = 1,
    Eq = 2,
    Ge = 3,
    Gt = 4,
    Ne = 5,
}

impl Cmp {
    pub fn holds(self, a: i64, b: i64) -> bool {
        match self {
            Cmp::Lt => a < b,
            Cmp::Le => a <= b,
            Cmp::Eq => a == b,
            Cmp::Ge => a >= b,
            Cmp::Gt => a > b,
            Cmp::Ne => a != b,
        }
    }
}

/// One wait condition. The first group is answered here, the rest by
/// [`Query::check`].
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum Cond {
    /// Ticks since arrival.
    Time(u32),
    /// Ticks since the last [`crate::Rail::touch`] with activity.
    Inactivity(u32),
    /// The last search for the current record found no free stop or no way.
    FullOrNoPath,
    /// No enabled stop of that name has room, and its opposite.
    StopFull(NameId),
    StopNotFull(NameId),
    /// Standing at a stop of that name, and its opposite.
    AtStop(NameId),
    NotAtStop(NameId),

    Full,
    Empty,
    NotEmpty,
    Items { item: ItemId, quality: QualityId, cmp: Cmp, count: i32 },
    Fluid { fluid: FluidId, cmp: Cmp, count: i32 },
    FuelAll { item: ItemId, quality: QualityId, cmp: Cmp, count: i32 },
    FuelAny { item: ItemId, quality: QualityId, cmp: Cmp, count: i32 },
    FuelFull,
    Passenger,
    NoPassenger,
    RobotsIdle,
    Damage(u32),
    /// A circuit condition the caller keeps under this handle.
    Circuit(u32),
}

/// Answers the conditions that depend on the world outside the rails. Called
/// only when a train arrives, is touched, or one of its timers runs out.
pub trait Query {
    fn check(&self, train: TrainId, cond: &Cond) -> bool;
}

/// Answers no to everything.
pub struct NoQuery;

impl Query for NoQuery {
    fn check(&self, _: TrainId, _: &Cond) -> bool {
        false
    }
}

/// A condition and how it joins the ones before it. `and` binds tighter, so
/// the list is an "or" of "and" groups.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Wait {
    pub or: bool,
    pub cond: Cond,
}

impl Wait {
    pub const fn and(cond: Cond) -> Wait {
        Wait { or: false, cond }
    }
    pub const fn or(cond: Cond) -> Wait {
        Wait { or: true, cond }
    }
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum Target {
    /// Any stop of that name.
    Stop(NameId),
    /// The end of a piece, reached in direction `dir` or, with `None`, either.
    Track { piece: PieceId, dir: Option<u8> },
}

#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Record {
    pub target: Target,
    pub wait: Vec<Wait>,
    /// Dropped once visited.
    pub temporary: bool,
    /// Set on records an interrupt inserted.
    pub by_interrupt: bool,
}

impl Record {
    pub fn stop(name: NameId, wait: &[Wait]) -> Record {
        Record { target: Target::Stop(name), wait: wait.to_vec(), temporary: false, by_interrupt: false }
    }
}

/// Extra records inserted when a train is about to leave a stop, or cannot
/// find a way, and the conditions hold. The first that holds wins.
#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Interrupt {
    pub name: NameId,
    pub when: Vec<Wait>,
    pub targets: Vec<Record>,
    /// May fire while the records of another interrupt are being worked off.
    pub inside_interrupt: bool,
}

#[derive(Clone, PartialEq, Eq, Debug, Default)]
pub struct Schedule {
    pub records: Vec<Record>,
    pub interrupts: Vec<Interrupt>,
}

/// Side effects since the last drain. Not part of the simulation state.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum Event {
    Signal { signal: SignalId, state: SignalState },
    /// `stop` is `NONE` for a bare track target.
    Arrived { train: TrainId, stop: StopId },
    Departed { train: TrainId, stop: StopId },
    /// Its wait at the stop is over, but it finds no way on and stays.
    Through { train: TrainId },
    /// New orders have a train that was through at its stop wait there again.
    Resumed { train: TrainId },
    /// Two trains started to overlap. They pass through each other here.
    Overlap { a: TrainId, b: TrainId },
    /// It came to rest in manual mode.
    Halted { train: TrainId },
    /// It has pulled for as long as [`crate::Rail::set_refuel`] said.
    Refuel { train: TrainId },
    /// An edit took away track or a signal a moving train was relying on, and
    /// it could not stop in time.
    Overrun { train: TrainId },
    /// A piece named with [`crate::Rail::watch_piece`] is now on the way the
    /// train may take. May be repeated. See [`crate::Rail::gap_ahead`].
    Near { train: TrainId, piece: PieceId },
}

/// Work done, for tests and profiling. Not part of the simulation state.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Counters {
    /// Trains advanced by the motion pass.
    pub moved: u64,
    /// Trains whose schedule was looked at.
    pub decisions: u64,
    pub searches: u64,
    /// Nodes expanded by searches.
    pub expanded: u64,
    /// Attempts to claim the blocks ahead.
    pub claims: u64,
    pub signal_updates: u64,
}
