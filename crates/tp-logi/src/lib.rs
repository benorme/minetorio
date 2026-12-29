//! Logistic networks and robots. See docs/DESIGN.md section 19.
//!
//! **Cost.** A robot is a record. Whatever it does (fly, charge, work) ends at
//! a time known in advance, so the crate asks the caller for one wake-up per
//! activity and never visits a robot in between. [`Logi::tick`] costs
//! O(robots finishing something now + assignments made now).
//!
//! **Contract with the caller.**
//! - The crate owns no timing wheel. It pushes [`Wake`]s; the caller hands the
//!   token back through [`Logi::on_timer`] when the tick or clock value is
//!   reached. Tokens are never cancelled: one that no longer matters is ignored.
//! - The crate touches no inventory. It pushes [`Effect`]s, which must be
//!   applied before the next call that reports contents. It updates its own
//!   counts at the same moment, and [`Logi::set_contents`] is absolute, so
//!   reporting a chest again after applying an effect changes nothing.
//! - All other calls take effect at the time of the last tick.
//!
//! **Order.** Within a tick: due robots by id, hovering robots that may have
//! somewhere to go by id, then networks by id assigning work. Every choice is
//! the minimum of a total order ending in an id, so the result does not depend
//! on the order of wake-ups, list positions or hash buckets.
#![forbid(unsafe_code)]

#[macro_use]
mod record;
mod audit;
mod dispatch;
mod host;
mod math;
mod near;
mod network;
mod query;
mod robot;
pub mod rules;
mod snap;
mod stock;

pub use host::Errand;
pub use math::{isqrt, Flight};
pub use query::{ItemTotals, NetCounts, RobotView};
pub use rules::Tuning;
pub use stock::{compile_sections, PointSpec, Section};

use near::{Grid, Legs, Near};
use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};
use tp_base::{dense_id, form, ForceId, ItemId, Pos, QualityId, SurfaceId, Tick};

dense_id!(/// A robot port: docks robots, charges them, spans the network.
    PortId, u32);
dense_id!(/// A place the network takes items from or brings them to.
    PointId, u32);
dense_id!(RobotId, u32);
dense_id!(/// A construction order.
    JobId, u32);
dense_id!(NetId, u32);
dense_id!(RobotSpecId, u16);
dense_id!(PortSpecId, u16);

pub(crate) const NIL: u32 = u32::MAX;
/// Clock units per tick at full satisfaction (Q20).
pub const CLOCK_ONE: u64 = 1 << 20;
/// Set in tokens of clock wake-ups. The rest is the robot id.
const CLOCK_BIT: u32 = 1 << 31;
/// `free_stacks` of a point that never runs out of room.
pub const UNLIMITED: u32 = u32::MAX;

/// An item with its quality.
#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Debug)]
pub struct Key(pub u32);

impl Key {
    pub const NONE: Key = Key(u32::MAX);
    pub const fn new(item: ItemId, quality: QualityId) -> Key {
        Key((quality.0 as u32) << 16 | item.0 as u32)
    }
    /// Every quality of an item; only for storage filters.
    pub const fn any_quality(item: ItemId) -> Key {
        Key::new(item, QualityId(0xFE))
    }
    pub const fn item(self) -> ItemId {
        ItemId(self.0 as u16)
    }
    pub const fn quality(self) -> QualityId {
        QualityId((self.0 >> 16) as u8)
    }
    pub const fn is_some(self) -> bool {
        self.0 != u32::MAX
    }
}
impl Default for Key {
    fn default() -> Self {
        Key::NONE
    }
}

int_enum! {
    /// What a point does for its network. The first four supply items.
    pub enum Mode {
        /// Pushes everything out, to storage if nobody asks. Also used for the
        /// trash inventories of requesters and players, as their own points.
        Active = 0,
        Storage = 1,
        /// Requests, and supplies construction and those who allow buffers.
        Buffer = 2,
        Passive = 3,
        Requester = 4,
    }
}

int_enum! {
    pub enum RobotKind {
        Logistic = 0,
        Construction = 1,
    }
}

int_enum! {
    /// What a robot is physically doing.
    pub enum State {
        Dead = 0,
        Docked = 1,
        /// Towards its task's source or destination.
        Flying = 2,
        ToCharge = 3,
        /// In a port's charging queue.
        Waiting = 4,
        ToPad = 5,
        Charging = 6,
        ToDock = 7,
        /// Nowhere to dock.
        Hover = 8,
        /// Holding cargo that no storage accepts.
        Stuck = 9,
        Working = 10,
    }
}

int_enum! {
    /// Where a robot is in its task, whatever it is doing about its battery.
    pub(crate) enum Phase {
        Idle = 0,
        Fetch = 1,
        Carry = 2,
    }
}

record! {
    #[derive(Clone, Copy, Debug)]
    pub struct RobotSpec {
        /// [`RobotKind`] as a number.
        pub kind: u8,
        /// 1/65536 position units (1/256 tile) per tick: tiles per tick << 24.
        pub speed: u64,
        /// Upper limit of the boosted speed; zero for none.
        pub max_speed: u64,
        /// Speed on an empty battery in 1/65536 of `speed`; zero: it is lost.
        pub slow_ratio: u32,
        /// Microjoules.
        pub max_energy: u64,
        pub energy_per_tick: u64,
        pub energy_per_tile: u64,
        /// Battery fractions in 1/65536.
        pub min_to_charge: u32,
        pub max_to_charge: u32,
        pub payload: u32,
        /// Upper limit of the boosted payload; zero for none.
        pub max_payload: u32,
    }
}

record! {
    #[derive(Clone, Debug)]
    pub struct PortSpec {
        /// Half edge of the square areas, in position units.
        pub logistic_radius: i32,
        /// Two ports connect when these areas touch.
        pub connection_radius: i32,
        pub construction_radius: i32,
        /// Distance at which robots queue for a pad.
        pub approach: u32,
        /// Microjoules per tick and pad.
        pub charge_rate: u64,
        /// Pad positions relative to the port.
        pub pads: Vec<Pos>,
        /// Robots it can dock.
        pub robot_slots: u32,
    }
}

record! {
    /// Research bonuses of a force.
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct Bonus {
        /// Extra speed in 1/65536 of the base speed.
        pub speed: u32,
        pub payload: u32,
    }
}

/// Something the caller must do.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Effect {
    /// Remove items from a point.
    Take { robot: RobotId, point: PointId, key: Key, count: u32 },
    /// Add items to a point. They fit if contents were reported truthfully.
    Put { robot: RobotId, point: PointId, key: Key, count: u32 },
    /// The robot is now an idle inhabitant of `port`.
    Docked { robot: RobotId, port: PortId },
    /// Items reached a construction site.
    Delivered { job: JobId, tag: u32, key: Key, count: u32 },
    /// The site has everything and the work is done: build, repair, upgrade or
    /// remove the entity. The id is free again.
    JobDone { job: JobId, tag: u32, robot: RobotId },
    /// A port that had no room for another robot has some now.
    Room { port: PortId },
    /// The charging pads of `port` now draw `rate` microjoules per tick.
    Draw { port: PortId, rate: u64 },
    /// The robot crashed or lost its port. The cargo is gone from the crate.
    Lost { robot: RobotId, tag: u32, key: Key, count: u32 },
}

/// A request for `on_timer(token)`.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Wake {
    /// In the robot stage of tick `at`, which is always after the last tick.
    At { at: Tick, token: u32 },
    /// In the first tick in which clock `clock` has reached `end`.
    Clock { clock: u32, end: u64, token: u32 },
}

/// Output of the crate. The caller drains it after every call.
#[derive(Default, Debug)]
pub struct Outbox {
    pub effects: Vec<Effect>,
    pub wakes: Vec<Wake>,
}

/// A construction order: bring `needs`, work, carry `gives` to storage.
///
/// Building a ghost needs an item; repair needs a kit and `work`; removal only
/// gives; an upgrade does both. `gives` should fit one robot's payload; post
/// one job per load for more.
#[derive(Clone, Copy, Debug)]
pub struct JobSpec {
    pub surface: SurfaceId,
    pub force: ForceId,
    pub pos: Pos,
    pub needs: Option<(Key, u32)>,
    pub gives: Option<(Key, u32)>,
    /// Ticks at the site once everything is there.
    pub work: u32,
    pub tag: u32,
}

record! {
    #[derive(Clone)]
    struct Port {
        alive: bool,
        /// Switched on: part of a network whenever it is alive.
        active: bool,
        surface: u16,
        force: u8,
        spec: u16,
        pos: Pos,
        tag: u32,
        clock: u32,
        net: u32,
        /// Docked robots per kind.
        docked: [u32; 2],
        /// Robots on their way to dock.
        inbound: u32,
        /// Robots charging, waiting or on their way to charge.
        claims: u32,
        /// Heads and tails of the FIFOs: docked per kind, then the pad queue.
        first: [u32; 3],
        last: [u32; 3],
        /// Occupant of each pad.
        pads: Vec<u32>,
        /// When the door is, or was, open for the last who asked, and when it
        /// begins to close. Zero: nobody ever asked.
        door_open: u64 [since form::DOORS, else 0],
        door_shut: u64 [since form::DOORS, else 0],
    }
    derived {
        /// Entries in `Net::dock_lists`.
        dock_node: [u32; 2],
        port_node: u32,
    }
}

record! {
    #[derive(Clone, Copy)]
    struct Net {
        alive: bool,
        surface: u16,
        force: u8,
    }
    derived {
        ports: u32,
        /// First of [`NET_LISTS`] lists.
        lists: u32,
        /// First of two ready heaps, one per robot kind.
        ready: u32,
        hot: bool,
        /// Room to dock or store appeared: look at `Logi::stuck` again.
        retry: bool,
        /// Robots per kind and state.
        count: [[u32; 11]; 2],
    }
}

// Lists of a network, relative to `Net::lists`.
const PORTS: u32 = 0;
const DOCKS: u32 = 1; // per kind: ports with a docked robot
const FREE: u32 = 3; // per kind: robots that will be free where their leg ends
const ANY_STORE: u32 = 5; // unfiltered storage with a free stack
const NET_LISTS: usize = 6;

record! {
    #[derive(Clone, Copy)]
    struct Point {
        alive: bool,
        mode: u8,
        /// Never deliver more than requested.
        exact: bool,
        /// Requests may be served from buffers.
        from_buffers: bool,
        moving: bool,
        surface: u16,
        force: u8,
        pos: Pos,
        tag: u32,
        net: u32,
        /// Empty stacks, or `UNLIMITED`.
        free: u32,
        /// Storage filter.
        filter: Key,
        head: u32,
    }
    derived {
        /// Stacks that incoming items will open.
        reserved: u32,
        /// `free` compared with `reserved` when last looked at.
        open: i8,
        node: u32,
    }
}

record! {
    /// One item at one point.
    #[derive(Clone, Copy)]
    struct Slot {
        /// `NIL` when free.
        point: u32,
        key: Key,
        next: u32,
        have: u32,
        /// Booked by robots coming to take, a full load each: may be more than
        /// `have`, and then nothing here is free to fetch.
        out: u32,
        /// On its way here.
        inc: u32,
        want: u32,
        /// Age of its order (a request or a push), or zero for none.
        seq: u64,
    }
    derived {
        row: u32,
        supply_node: u32,
        has_node: u32,
        /// Where the order is queued.
        heap: u32,
        at: u32,
        /// What this slot added to its row's totals.
        counted: [u32; 2],
    }
}

record! {
    #[derive(Clone, Copy)]
    struct Job {
        alive: bool,
        surface: u16,
        force: u8,
        pos: Pos,
        tag: u32,
        /// `NONE`: a robot is needed, but no item; `need` is then one visit.
        key: Key,
        need: u32,
        inc: u32,
        done: u32,
        gives: Key,
        gives_n: u32,
        work: u32,
        seq: u64,
    }
    derived {
        /// Chain of `JobOrder`s, one per network that covers the site.
        orders: u32,
    }
}

/// A job as queued in one network.
#[derive(Clone, Copy)]
struct JobOrder {
    job: u32,
    net: u32,
    next: u32,
    heap: u32,
    at: u32,
}

record! {
    /// `kind` 0: none; 1: from slot `src` to slot `dst`; 2: from `src` to `job`.
    #[derive(Clone, Copy, PartialEq, Eq, Debug)]
    struct Task {
        kind: u8,
        src: u32,
        dst: u32,
        job: u32,
        n: u32,
    }
}

impl Task {
    const NONE: Task = Task { kind: 0, src: NIL, dst: NIL, job: NIL, n: 0 };
    fn is_some(&self) -> bool {
        self.kind != 0
    }
}
impl Default for Task {
    fn default() -> Self {
        Task::NONE
    }
}

record! {
    #[derive(Clone, Copy)]
    struct Robot {
        state: u8,
        phase: u8,
        /// The leg ends in mid-air, to look for a pad.
        divert: bool,
        spec: u16,
        force: u8,
        surface: u16,
        net: u32,
        /// Docked in, charging at or heading for.
        port: u32,
        /// Next in the port's FIFO.
        next: u32,
        tag: u32,
        from: Pos,
        to: Pos,
        dist: u32,
        depart: u64,
        /// End of the leg or work, or the clock value at which it is charged.
        end: u64,
        /// Next wake-up; before `end` only when chasing a moving target.
        wake: u64,
        /// At `depart`.
        energy: u64,
        key: Key,
        n: u32,
        /// Grows with each robot that comes out of a port, and zero inside: who
        /// is out longest is asked first.
        out: u64 [since form::DOORS, else 0],
    }
    derived {
        free_node: u32,
        in_stuck: bool,
    }
}

/// Per network and item.
#[derive(Clone, Copy)]
struct Row {
    net: u32,
    key: Key,
    /// First of [`ROW_LISTS`] lists: supply per class, storage that holds the
    /// item, storage filtered to it.
    lists: u32,
    /// First of [`ROW_HEAPS`] heaps of orders waiting for something.
    heaps: u32,
    supply: u64,
    demand: u64,
}

const HAS: u32 = 4;
const FILTER: u32 = 5;
const ROW_LISTS: usize = 6;

// Heaps of a row.
const WAIT_NO_BUFFER: u32 = 0;
const WAIT_BUFFER: u32 = 1;
const WAIT_JOB: u32 = 2;
const WAIT_STORE_PUSH: u32 = 3;
const WAIT_STORE_JOB: u32 = 4;
const ROW_HEAPS: usize = 5;

/// Work done, for tests and profiling. Not state.
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
pub struct Work {
    pub robots_visited: u64,
    pub networks_visited: u64,
    pub assignments: u64,
    pub attempts: u64,
}

#[derive(Default)]
struct KeyHasher(u64);
impl Hasher for KeyHasher {
    fn write(&mut self, _: &[u8]) {
        unreachable!("only u64 keys")
    }
    fn write_u64(&mut self, v: u64) {
        self.0 = math::mix(v);
    }
    fn finish(&self) -> u64 {
        self.0
    }
}

/// All logistic networks of a world.
#[derive(Default)]
pub struct Logi {
    now: Tick,
    next_seq: u64,
    tuning: Tuning,
    robot_specs: Vec<RobotSpec>,
    port_specs: Vec<PortSpec>,
    forces: Vec<Bonus>,
    /// Stack size per item id.
    stacks: Vec<u32>,
    ports: Vec<Port>,
    free_ports: Vec<u32>,
    /// A dead network's id is reused, lowest first.
    nets: Vec<Net>,
    points: Vec<Point>,
    free_points: Vec<u32>,
    slots: Vec<Slot>,
    free_slots: Vec<u32>,
    jobs: Vec<Job>,
    free_jobs: Vec<u32>,
    robots: Vec<Robot>,
    tasks: Vec<[Task; 2]>,
    free_robots: Vec<u32>,

    // Derived.
    /// Per surface the first of those that are one land to its robots, see [`Logi::set_kin`].
    kin: Vec<u16>,
    /// Per force, then per robot spec.
    flights: Vec<Vec<Flight>>,
    near: Near,
    legs: Legs,
    port_grid: Grid,
    point_grid: Grid,
    /// Largest `[logistic, construction]` radius of any port so far.
    reach: [i32; 2],
    rows: Vec<Row>,
    free_rows: Vec<u32>,
    row_of: HashMap<u64, u32, BuildHasherDefault<KeyHasher>>,
    net_rows: Vec<Vec<u32>>,
    heaps: Vec<Vec<(u64, u32)>>,
    job_orders: Vec<JobOrder>,
    free_job_orders: Vec<u32>,
    hot: Vec<u32>,
    /// Robots hovering or stuck, in no order, stale entries included.
    stuck: Vec<u32>,
    due: Vec<u32>,
    scratch: Vec<u32>,
    /// Networks whose supply changed since the last `drain_changed`, and whether
    /// a port changed network. The caller drains them within the tick.
    news: Vec<u32>,
    regrouped: bool,
    work: Work,
    /// Drained by the caller.
    pub out: Outbox,
}

impl Logi {
    pub fn new() -> Self {
        Self::default()
    }

    /// Takes effect for decisions made from now on.
    pub fn set_tuning(&mut self, t: Tuning) {
        self.tuning = t;
    }
    pub fn tuning(&self) -> Tuning {
        self.tuning
    }
    pub fn work(&self) -> Work {
        self.work
    }

    /// Items without a stack size stack to one.
    pub fn set_stack_size(&mut self, item: ItemId, size: u32) {
        assert!(size > 0 && self.points.is_empty(), "stack sizes come first");
        if self.stacks.len() <= item.idx() {
            self.stacks.resize(item.idx() + 1, 1);
        }
        self.stacks[item.idx()] = size;
    }
    pub fn add_robot_spec(&mut self, s: RobotSpec) -> RobotSpecId {
        assert!(s.speed > 0 && s.kind < 2 && s.max_energy > 0);
        self.robot_specs.push(s);
        self.refresh_flights();
        RobotSpecId(self.robot_specs.len() as u16 - 1)
    }
    pub fn add_port_spec(&mut self, s: PortSpec) -> PortSpecId {
        assert!(s.pads.is_empty() || s.charge_rate > 0);
        self.port_specs.push(s);
        PortSpecId(self.port_specs.len() as u16 - 1)
    }

    /// Changes a force's bonuses. Its robots in flight continue from where they
    /// are at the new speed.
    pub fn set_bonus(&mut self, force: ForceId, b: Bonus) {
        self.need_force(force);
        if self.forces[force.idx()] == b {
            return;
        }
        // Positions so far follow the old speed. At a door no speed counts.
        let n = 0..self.robots.len() as u32;
        let flying: Vec<u32> = n
            .filter(|&r| self.robots[r as usize].force == force.0 && self.in_motion(r) && !self.lingers(r))
            .collect();
        flying.iter().for_each(|&r| self.settle(r));
        self.forces[force.idx()] = b;
        self.refresh_flights();
        flying.iter().for_each(|&r| self.resume(r));
    }

    fn need_force(&mut self, f: ForceId) {
        if self.forces.len() <= f.idx() {
            self.forces.resize(f.idx() + 1, Bonus::default());
            self.refresh_flights();
        }
    }

    fn refresh_flights(&mut self) {
        let flight = |s: &RobotSpec, b: &Bonus| {
            let q16 = |v: u64, r: u64| ((v as u128 * r as u128) >> 16) as u64;
            let cap = |v: u64, max: u64| if max == 0 { v } else { v.min(max) };
            let speed = cap(q16(s.speed, 65536 + b.speed as u64), s.max_speed);
            Flight {
                speed,
                slow: q16(speed, s.slow_ratio as u64),
                drain: s.energy_per_tick + ((s.energy_per_tile as u128 * speed as u128) >> 24) as u64,
                max: s.max_energy,
                low: q16(s.max_energy, s.min_to_charge as u64),
                high: q16(s.max_energy, s.max_to_charge as u64),
                payload: cap((s.payload + b.payload) as u64, s.max_payload as u64) as u32,
            }
        };
        let per_force = |b: &Bonus| self.robot_specs.iter().map(|s| flight(s, b)).collect();
        self.flights = self.forces.iter().map(per_force).collect();
    }

    #[inline]
    fn flight(&self, r: u32) -> Flight {
        let r = &self.robots[r as usize];
        self.flights[r.force as usize][r.spec as usize]
    }

    #[inline]
    fn kind(&self, r: u32) -> usize {
        self.robot_specs[self.robots[r as usize].spec as usize].kind as usize
    }

    /// The activity behind `token` is due. Processed by the next [`Logi::tick`]
    /// in robot order, however the calls are ordered.
    #[inline]
    pub fn on_timer(&mut self, token: u32) {
        self.due.push(token);
    }

    /// The robot stage of tick `now`. `clocks` holds the current value of every
    /// clock named in [`Logi::set_port_clock`].
    pub fn tick(&mut self, now: Tick, clocks: &[u64]) {
        debug_assert!(now >= self.now);
        self.now = now;
        if !self.due.is_empty() {
            let mut due = std::mem::take(&mut self.due);
            due.sort_unstable_by_key(|t| (t & !CLOCK_BIT, *t));
            due.dedup();
            for &t in &due {
                self.fire(t & !CLOCK_BIT, t & CLOCK_BIT != 0, clocks);
            }
            due.clear();
            self.due = due;
        }
        if !self.hot.is_empty() {
            self.run_hot();
        }
    }
}

/// Takes an index from the free list or grows the column.
fn alloc<T>(v: &mut Vec<T>, free: &mut Vec<u32>, x: T) -> u32 {
    match free.pop() {
        Some(i) => {
            v[i as usize] = x;
            i
        }
        None => {
            v.push(x);
            v.len() as u32 - 1
        }
    }
}
