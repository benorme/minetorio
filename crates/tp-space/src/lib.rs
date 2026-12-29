//! Space platforms, routes, asteroids, rockets and cargo pods. See
//! docs/DESIGN.md section 21.
//!
//! **Cost.** Only platforms under way are visited every tick, with the
//! asteroids around them. A platform at a location sleeps: its wait conditions
//! are timers and [`Space::touch`]es, and the asteroids that drift by it are
//! straight lines whose next event is known. Silos, pads and pods cost nothing
//! between events.
//!
//! **Contract with the caller.**
//! - [`Space::tick`] is called once for every tick, in order.
//! - The crate owns no timing wheel. It pushes [`Wake`]s; the caller hands the
//!   token back through [`Space::on_timer`] before the tick named. Tokens are
//!   never cancelled: one that no longer matters is ignored.
//! - The crate touches no inventory, fluid, power network or surface. It pushes
//!   [`Effect`]s, which must be applied before the next call that reports
//!   stock. It updates its own counts at the same moment, and stock reports are
//!   absolute, so repeating one after applying an effect changes nothing.
//! - All other calls take effect at the time of the last tick.
//!
//! **Order.** Within a tick: pods landing by id, decisions by platform id,
//! motion and asteroids by platform id, then trade by location, force and item.
//! The order of wake-ups and reports does not matter.
#![forbid(unsafe_code)]

#[macro_use]
mod record;
mod cargo;
mod field;
mod map;
mod math;
mod motion;
pub mod rules;
mod sched;
mod snap;

pub use cargo::Request;
pub use field::{CollectorSpec, Kind, Piece, DECK_LIMIT};
pub use map::{LocationSpec, RouteSpec, Spawn, SpawnPoint};
pub use rules::Tuning;

use cargo::{Entry, Node, NodeKind, Pod, Trade};
use field::{Env, Field, Pass};
use map::Map;
use motion::Moved;
use std::collections::BTreeMap;
use tp_base::{dense_id, FluidId, ForceId, ItemId, Pos, QualityId, Rng, SurfaceId, Tick, FX};

dense_id!(/// A place platforms can stop at.
    LocationId, u16);
dense_id!(RouteId, u16);
dense_id!(/// Never reused.
    PlatformId, u32);
dense_id!(/// A kind of asteroid; at most 64.
    KindId, u16);
dense_id!(/// An asteroid of one platform; never reused there.
    AsteroidId, u32);
dense_id!(/// A collector of one platform.
    CollectorId, u32);
dense_id!(SiloId, u32);
dense_id!(/// A landing pad.
    PadId, u32);
dense_id!(PodId, u32);

/// 1/65536 position units per tile.
const TILE: i64 = (FX as i64) << 16;

// Tokens: two bits of kind, then an index.
const PLATFORM: u32 = 0;
const FIELD: u32 = 1;
const POD: u32 = 2;
fn token(kind: u32, i: u32) -> u32 {
    debug_assert!(i < 1 << 30);
    kind << 30 | i
}

/// An item with its quality.
#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Debug)]
pub struct Key(pub u32);

impl Key {
    pub const NONE: Key = Key(u32::MAX);
    pub const fn new(item: ItemId, quality: QualityId) -> Key {
        Key((quality.0 as u32) << 16 | item.0 as u32)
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
    pub const fn is_none(self) -> bool {
        self.0 == u32::MAX
    }
}
impl Default for Key {
    fn default() -> Self {
        Key::NONE
    }
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum SpaceError {
    /// No such thing, or no longer.
    Unknown,
    /// Out of range or inconsistent.
    Invalid,
    /// The two ends are not at the same location, or the receiver is about to
    /// leave.
    NotThere,
}

int_enum! {
    /// What a platform is doing.
    pub enum State {
        /// At a location, until its wait conditions hold.
        Waiting = 0,
        /// Ready to go, but pods are still on their way here. Takes no new ones.
        Leaving = 1,
        OnPath = 2,
        Paused = 3,
        NoSchedule = 4,
        NoPath = 5,
        /// Would leave, but no thruster can run. Touch it when one can.
        NoThrust = 6,
        /// Not built yet.
        StarterWanted = 7,
        StarterRequested = 8,
        StarterOnWay = 9,
    }
}

int_enum! {
    /// How far a platform is from existing.
    pub enum Stage {
        Wanted = 0,
        Requested = 1,
        OnTheWay = 2,
        Built = 3,
    }
}

int_enum! {
    pub enum Cmp {
        Lt = 0,
        Le = 1,
        Eq = 2,
        Ge = 3,
        Gt = 4,
        Ne = 5,
    }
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
    /// Ticks since arrival, or departure to a `fly` location.
    Time(u32),
    /// Ticks since the last activity.
    Inactivity(u32),
    /// Damage since arrival, or departure to a `fly` location.
    Damage(u32),
    /// There is no way to the current destination. For interrupts.
    NoPath,
    At(LocationId),
    NotAt(LocationId),
    /// The hub holds what it requests of this item, and its opposite.
    Request(Key),
    NoRequest(Key),
    /// The next three look at requests that apply at the present location.
    AllRequests,
    AnyRequestShort,
    /// Something requested is entirely absent.
    AnyRequestZero,
    /// Something requested from that location, or with `NONE` from the present
    /// one, is entirely absent.
    AnyImportZero(LocationId),

    Full,
    Empty,
    NotEmpty,
    Items { key: Key, cmp: Cmp, count: i32 },
    Fluid { fluid: FluidId, cmp: Cmp, count: i32 },
    Passenger,
    NoPassenger,
    RobotsIdle,
    /// A circuit condition the caller keeps under this handle.
    Circuit(u32),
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

record! {
    #[derive(Clone, PartialEq, Eq, Debug)]
    pub struct Record {
        pub to: LocationId,
        pub wait: Vec<Wait>,
        /// Dropped once visited.
        pub temporary: bool,
        /// Set on records an interrupt inserted.
        pub by_interrupt: bool,
        /// Pads may take from the hub while it waits here.
        pub unload: bool,
    }
}

impl Record {
    pub fn new(to: LocationId, wait: &[Wait]) -> Record {
        Record { to, wait: wait.to_vec(), temporary: false, by_interrupt: false, unload: true }
    }
}

record! {
    /// Extra records inserted when a platform is about to leave, or has no way,
    /// and the conditions hold. The first that holds wins.
    #[derive(Clone, PartialEq, Eq, Debug)]
    pub struct Interrupt {
        /// The caller's name for it.
        pub tag: u32,
        pub when: Vec<Wait>,
        pub targets: Vec<Record>,
        /// May fire while the records of another interrupt are being worked off.
        pub inside_interrupt: bool,
    }
}

record! {
    #[derive(Clone, PartialEq, Eq, Debug, Default)]
    pub struct Schedule {
        pub records: Vec<Record>,
        pub interrupts: Vec<Interrupt>,
    }
}

/// Answers what depends on the world outside. `check` is only called when a
/// platform arrives, is touched, or one of its timers runs out.
pub trait Query {
    /// The thrust all thrusters of `p` could give this tick from the fluids
    /// they hold, in the caller's unit. Asked once a tick on the way, and once
    /// before leaving.
    fn thrust(&self, p: PlatformId) -> u64;
    fn check(&self, p: PlatformId, cond: &Cond) -> bool;
}

/// One end of a pod's way.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum End {
    Silo(SiloId),
    Hub(PlatformId),
    Pad(PadId),
    /// Without a pad.
    Ground { location: LocationId, pos: Pos },
}

/// Something the caller must do or show.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum Effect {
    State { platform: PlatformId, state: State },
    Departed { platform: PlatformId, from: LocationId, route: RouteId },
    /// Went through without stopping.
    Passed { platform: PlatformId, location: LocationId },
    Arrived { platform: PlatformId, location: LocationId },
    /// Burn fuel for `used` of the `offered` thrust. Every tick on the way.
    Burn { platform: PlatformId, used: u64, offered: u64 },
    /// Surface property `index` of the platform now has this value.
    Property { platform: PlatformId, index: u32, value: i64 },

    /// An arm set out for a chunk at `pos` and returns at `back`. The chunk is
    /// gone from the field.
    Caught { platform: PlatformId, collector: CollectorId, arm: u32, kind: KindId, pos: Pos, back: Tick },
    /// Put the chunk's item into the collector.
    Stored { platform: PlatformId, collector: CollectorId, kind: KindId },
    /// An asteroid with this health left struck a tile and is gone.
    Impact { platform: PlatformId, kind: KindId, health: u32, tile: (i32, i32), pos: Pos },
    /// Shot to pieces, which are in the field already.
    Broke { platform: PlatformId, kind: KindId, pos: Pos },

    /// Take `count` of `key` from `from` and launch or drop them: a match the
    /// crate made.
    Send { pod: PodId, from: End, to: End, key: Key, count: u32 },
    /// `lost`: the receiver no longer exists. One `Unload` per item follows.
    Landed { pod: PodId, from: End, to: End, tag: u32, lost: bool },
    /// Add to `to`. Report the stock again if not all of it fits.
    Unload { pod: PodId, from: End, to: End, key: Key, count: u32, lost: bool },
    /// Platforms at `location` ask for this many more than any silo can send
    /// at present: have it brought to one.
    Demand { location: LocationId, force: ForceId, key: Key, missing: u32 },
}

/// A request for `on_timer(token)` before tick `at`, which is always after the
/// last tick.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Wake {
    pub at: Tick,
    pub token: u32,
}

/// Output of the crate. The caller drains it after every call.
#[derive(Default, Debug)]
pub struct Outbox {
    pub effects: Vec<Effect>,
    pub wakes: Vec<Wake>,
}

/// Where a new platform is.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum Place {
    At(LocationId),
    /// `pos` and `speed` are Q32 distance units (per tick), `pos` from the
    /// `from` end of the route.
    On { route: RouteId, pos: i64, speed: i64, forward: bool },
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct PlatformSpec {
    pub force: ForceId,
    pub surface: SurfaceId,
    pub tag: u32,
    pub stage: Stage,
    pub place: Place,
    /// In the caller's unit of mass.
    pub mass: u64,
    pub paused: bool,
}

/// What an imported platform has been through.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct History {
    pub last: LocationId,
    pub trips: u32,
    /// Ticks spent waiting here, and since the last activity.
    pub waited: u64,
    pub quiet: u64,
    pub damage: u64,
    /// Its conditions were met before: it is about to leave for the current
    /// record.
    pub leaving: bool,
}

record! {
    #[derive(Clone, Default)]
    struct Platform {
        alive: bool,
        force: u8,
        surface: u16,
        tag: u32,
        stage: u8,
        state: u8,
        paused: bool,
        mass: u64,
        /// Its hub in the market.
        node: u32,
        /// `NONE` on the way.
        at: LocationId,
        last: LocationId,
        /// `NONE` at a location.
        route: RouteId,
        /// Heading for the `to` end.
        forward: bool,
        /// Thrusters run: it has somewhere to go.
        thrusting: bool,
        /// Q32 from the `from` end, and per tick.
        pos: i64,
        speed: i64,
        property_step: u32,
        sched: Schedule,
        cur: u32,
        /// Waiting where the current record leads.
        standing: bool,
        /// The current record is new and no way was chosen.
        need_route: bool,
        /// An interrupt was tried for the present lack of a way.
        fired: bool,
        queued: bool,
        since: Tick,
        activity: Tick,
        damage: u64,
        trips: u32,
        /// When it wants to be woken, and the earliest wake-up asked for.
        due: Tick,
        armed: Tick,
    }
    derived {
        drag: u64,
    }
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct PlatformView {
    pub id: PlatformId,
    pub force: ForceId,
    pub surface: SurfaceId,
    pub tag: u32,
    pub state: State,
    pub place: Place,
    /// Where it stopped or went through last.
    pub last: LocationId,
    pub mass: u64,
    pub paused: bool,
    pub current: u32,
    pub since: Tick,
    pub activity: Tick,
    pub damage: u64,
    pub trips: u32,
    pub inbound: u32,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct AsteroidView {
    pub id: AsteroidId,
    pub kind: KindId,
    pub pos: Pos,
    /// Its own, without the platform's; 1/65536 position units per tick.
    pub velocity: (i32, i32),
    pub health: u32,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct PodView {
    pub id: PodId,
    pub from: End,
    pub to: End,
    pub depart: Tick,
    pub arrive: Tick,
    pub tag: u32,
}

/// Work done, for tests and profiling. Not state.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Work {
    pub platforms_moved: u64,
    pub asteroids_moved: u64,
    /// Ticks on which the field of a platform at rest was looked at.
    pub field_events: u64,
    pub decisions: u64,
    pub trades: u64,
    pub pods_landed: u64,
}

/// All platforms, silos, pads and pods of a world.
#[derive(Default)]
pub struct Space {
    now: Tick,
    tuning: Tuning,
    kinds: Vec<Kind>,
    map: Map,
    /// Per item: how many fit a rocket and a pod.
    loads: Vec<[u32; 2]>,
    platforms: Vec<Platform>,
    fields: Vec<Field>,
    nodes: Vec<Node>,
    free_nodes: Vec<u32>,
    pods: Vec<Pod>,
    free_pods: Vec<u32>,
    /// Platforms to decide about, and fields to look at, in the next tick.
    todo: Vec<u32>,
    stirred: Vec<u32>,
    /// Entries to match in the next tick.
    trades: Vec<Trade>,

    // Derived, but for `Entry::told`.
    market: BTreeMap<Trade, Entry>,
    /// Platforms on the way, by id.
    flying: Vec<u32>,
    /// Largest `Kind::half`.
    half: i64,
    due: Vec<u32>,
    scratch: Vec<u32>,
    /// Empty; they swap places with `todo` and `trades`.
    todo_done: Vec<u32>,
    trades_done: Vec<Trade>,
    rates: Vec<u64>,
    work: Work,
    /// Drained by the caller.
    pub out: Outbox,
}

impl Space {
    /// `now` is the last tick that is over; the first [`Space::tick`] is
    /// `now + 1`.
    pub fn new(now: Tick) -> Self {
        Space { now, ..Self::default() }
    }

    pub fn now(&self) -> Tick {
        self.now
    }
    pub fn work(&self) -> Work {
        self.work
    }
    pub fn tuning(&self) -> Tuning {
        self.tuning
    }
    pub fn set_tuning(&mut self, t: Tuning) {
        self.tuning = t;
        for p in 0..self.platforms.len() as u32 {
            if self.platforms[p as usize].alive {
                self.platforms[p as usize].drag = Self::drag_factor(&t, self.platforms[p as usize].mass);
                self.field_changed(p, true);
            }
        }
        self.requeue_all();
    }

    fn check(&self, p: PlatformId) -> Result<(), SpaceError> {
        self.platforms.get(p.idx()).filter(|p| p.alive).map(|_| ()).ok_or(SpaceError::Unknown)
    }

    // ---- platforms ----

    pub fn add_platform(&mut self, s: PlatformSpec) -> Result<PlatformId, SpaceError> {
        let id = self.platforms.len() as u32;
        let mut pl = Platform {
            alive: true,
            force: s.force.0,
            surface: s.surface.0,
            tag: s.tag,
            stage: s.stage as u8,
            state: if s.paused { State::Paused } else { State::NoSchedule } as u8,
            paused: s.paused,
            mass: s.mass,
            need_route: true,
            since: self.now,
            activity: self.now,
            due: Tick::MAX,
            armed: Tick::MAX,
            drag: Self::drag_factor(&self.tuning, s.mass),
            ..Default::default()
        };
        match s.place {
            Place::At(l) => {
                self.location(l).ok_or(SpaceError::Unknown)?;
                (pl.at, pl.last) = (l, l);
            }
            Place::On { route, pos, speed, forward } => {
                let r = self.route(route).ok_or(SpaceError::Unknown)?;
                let ok = (0..=r.end()).contains(&pos) && (0..1 << 40).contains(&speed) && s.stage == Stage::Built;
                if !ok {
                    return Err(SpaceError::Invalid);
                }
                (pl.route, pl.pos, pl.speed, pl.forward) = (route, pos, speed, forward);
                pl.last = if forward { r.from } else { r.to };
                pl.property_step = u32::MAX;
                self.flying.push(id);
            }
        }
        let hub = Node { alive: true, kind: NodeKind::Hub as u8, owner: id, force: s.force.0, at: pl.at, since: self.now, ..Default::default() };
        pl.node = self.add_node(hub);
        let at = pl.at;
        self.platforms.push(pl);
        self.fields.push(Field::new(self.now));
        self.field_changed(id, true);
        if at.is_some() {
            self.report_local(id, at);
        } else {
            self.report_local(id, self.platforms[id as usize].last);
            self.report_properties(id);
        }
        self.enqueue(id);
        Ok(PlatformId(id))
    }

    /// The platform is gone, with its field. Pods on their way to it will
    /// report their cargo lost.
    pub fn remove_platform(&mut self, p: PlatformId) -> Result<(), SpaceError> {
        self.check(p)?;
        self.remove_node(self.platforms[p.idx()].node);
        self.platforms[p.idx()] = Platform { node: self.platforms[p.idx()].node, ..Default::default() };
        self.fields[p.idx()] = Field::default();
        self.flying.retain(|&x| x != p.0);
        self.todo.retain(|&x| x != p.0);
        self.stirred.retain(|&x| x != p.0);
        Ok(())
    }

    /// Continues what an imported platform was in the middle of. Call it after
    /// [`Space::set_schedule`].
    pub fn set_history(&mut self, p: PlatformId, h: History) -> Result<(), SpaceError> {
        self.check(p)?;
        if h.last.is_some() && h.last.idx() >= self.map.locations.len() {
            return Err(SpaceError::Unknown);
        }
        let now = self.now;
        let pl = &mut self.platforms[p.idx()];
        if h.last.is_some() {
            pl.last = h.last;
        }
        (pl.trips, pl.damage) = (h.trips, h.damage);
        (pl.since, pl.activity) = (now.saturating_sub(h.waited), now.saturating_sub(h.quiet));
        let here = pl.sched.records.get(pl.cur as usize).is_some_and(|r| r.to == pl.at);
        pl.standing = here && !h.leaving;
        pl.need_route = !pl.standing;
        Ok(())
    }

    /// Progress towards being built, up to the launch of the starter pack.
    pub fn set_stage(&mut self, p: PlatformId, stage: Stage) -> Result<(), SpaceError> {
        self.check(p)?;
        self.platforms[p.idx()].stage = stage as u8;
        self.enqueue(p.0);
        Ok(())
    }

    /// Tiles, buildings or contents changed.
    pub fn set_mass(&mut self, p: PlatformId, mass: u64) -> Result<(), SpaceError> {
        self.check(p)?;
        let pl = &mut self.platforms[p.idx()];
        if pl.mass != mass {
            pl.mass = mass;
            pl.drag = Self::drag_factor(&self.tuning, mass);
        }
        Ok(())
    }

    // ---- fields ----

    /// The tiles or collectors of a platform changed.
    fn field_changed(&mut self, p: u32, boxes: bool) {
        let f = &mut self.fields[p as usize];
        if boxes {
            f.refresh(&self.tuning, self.half);
        }
        f.mark_stale();
        self.stirred.push(p);
    }

    /// Within [`DECK_LIMIT`] of the origin.
    pub fn set_tile(&mut self, p: PlatformId, x: i32, y: i32, on: bool) -> Result<(), SpaceError> {
        self.check(p)?;
        if x.max(y) >= DECK_LIMIT || x.min(y) < -DECK_LIMIT {
            return Err(SpaceError::Invalid);
        }
        if self.fields[p.idx()].set_tile(x, y, on) {
            self.field_changed(p.0, true);
        }
        Ok(())
    }
    pub fn has_tile(&self, p: PlatformId, x: i32, y: i32) -> bool {
        self.fields.get(p.idx()).is_some_and(|f| f.deck.get(x, y))
    }

    pub fn add_collector(&mut self, p: PlatformId, c: CollectorSpec) -> Result<CollectorId, SpaceError> {
        self.check(p)?;
        if !field::spec_is_sound(&c) {
            return Err(SpaceError::Invalid);
        }
        let id = self.fields[p.idx()].add_collector(c);
        self.field_changed(p.0, true);
        Ok(CollectorId(id))
    }
    /// What its arms were carrying is lost.
    pub fn remove_collector(&mut self, p: PlatformId, c: CollectorId) -> Result<(), SpaceError> {
        self.check(p)?;
        if !self.fields[p.idx()].remove_collector(c.0) {
            return Err(SpaceError::Unknown);
        }
        self.field_changed(p.0, true);
        Ok(())
    }
    /// Which kinds a collector takes from now on: its filter, or none when it
    /// is full. Chunks its arms already hold still arrive.
    pub fn set_collector_accept(&mut self, p: PlatformId, c: CollectorId, kinds: u64) -> Result<(), SpaceError> {
        self.check(p)?;
        if self.fields[p.idx()].set_accept(c.0, kinds).ok_or(SpaceError::Unknown)? {
            self.field_changed(p.0, false);
        }
        Ok(())
    }

    /// Puts an asteroid into the field. `velocity` is its own, in 1/65536
    /// position units per tick, at most a tile.
    pub fn add_asteroid(&mut self, p: PlatformId, kind: KindId, pos: Pos, velocity: (i32, i32), health: u32) -> Result<AsteroidId, SpaceError> {
        self.check(p)?;
        let lim = 2 * DECK_LIMIT * FX;
        let k = self.kinds.get(kind.idx()).ok_or(SpaceError::Unknown)?;
        let slow = |v: i32| (v as i64).abs() <= TILE;
        let ok = pos.x.abs() <= lim && pos.y.abs() <= lim && slow(velocity.0) && slow(velocity.1) && health <= k.health && (health > 0 || k.health == 0);
        if !ok {
            return Err(SpaceError::Invalid);
        }
        let id = self.fields[p.idx()].push(kind, health, (pos.x as i64) << 16, (pos.y as i64) << 16, velocity.0, velocity.1, self.now);
        self.field_changed(p.0, false);
        Ok(AsteroidId(id))
    }

    /// Takes health off an asteroid, after resistances. Returns whether that
    /// destroyed it; its pieces appear in the next tick.
    pub fn hit_asteroid(&mut self, p: PlatformId, a: AsteroidId, damage: u32) -> Result<bool, SpaceError> {
        self.check(p)?;
        let f = &mut self.fields[p.idx()];
        let i = f.find(a.0).ok_or(SpaceError::Unknown)?;
        let broke = f.hurt(i, damage);
        if broke {
            self.stirred.push(p.0);
        }
        Ok(broke)
    }

    // ---- queries ----

    pub fn platform(&self, p: PlatformId) -> Option<PlatformView> {
        self.check(p).ok()?;
        let pl = &self.platforms[p.idx()];
        let place = match pl.at.is_some() {
            true => Place::At(pl.at),
            false => Place::On { route: pl.route, pos: pl.pos, speed: pl.speed, forward: pl.forward },
        };
        Some(PlatformView {
            id: p,
            force: ForceId(pl.force),
            surface: SurfaceId(pl.surface),
            tag: pl.tag,
            state: State::from_u8(pl.state).expect("a valid state"),
            place,
            last: pl.last,
            mass: pl.mass,
            paused: pl.paused,
            current: pl.cur,
            since: pl.since,
            activity: pl.activity,
            damage: pl.damage,
            trips: pl.trips,
            inbound: self.nodes[pl.node as usize].inbound,
        })
    }
    pub fn platforms(&self) -> impl Iterator<Item = PlatformView> + '_ {
        (0..self.platforms.len() as u32).filter_map(|p| self.platform(PlatformId(p)))
    }
    pub fn schedule(&self, p: PlatformId) -> Option<&Schedule> {
        self.check(p).ok().map(|_| &self.platforms[p.idx()].sched)
    }
    pub fn requests(&self, p: PlatformId) -> &[Request] {
        self.check(p).map_or(&[], |_| &self.nodes[self.platforms[p.idx()].node as usize].wants)
    }
    /// What the crate believes a hub holds.
    pub fn hub_stock(&self, p: PlatformId, key: Key) -> u32 {
        self.check(p).map_or(0, |_| self.nodes[self.platforms[p.idx()].node as usize].have(key))
    }

    /// Asteroids of a platform, in order of appearance, where they are after
    /// the last tick.
    pub fn asteroids(&self, p: PlatformId) -> impl Iterator<Item = AsteroidView> + '_ {
        let f = self.fields.get(p.idx());
        f.into_iter().flat_map(|f| (0..f.len()).filter_map(|i| f.view(i, &self.kinds, self.now)))
    }
    pub fn asteroid(&self, p: PlatformId, a: AsteroidId) -> Option<AsteroidView> {
        let f = self.fields.get(p.idx())?;
        f.view(f.find(a.0)?, &self.kinds, self.now)
    }
    /// Those whose box touches the rectangle from `a` to `b`.
    pub fn asteroids_in(&self, p: PlatformId, a: Pos, b: Pos) -> impl Iterator<Item = AsteroidView> + '_ {
        self.asteroids(p).filter(move |v| {
            let h = self.kinds[v.kind.idx()].half as i32;
            v.pos.x + h >= a.x && v.pos.x - h <= b.x && v.pos.y + h >= a.y && v.pos.y - h <= b.y
        })
    }
    /// Arms of a collector that are out: when they return, and with what.
    pub fn arms_out(&self, p: PlatformId, c: CollectorId) -> impl Iterator<Item = (Tick, KindId)> + '_ {
        self.fields.get(p.idx()).into_iter().flat_map(move |f| f.arms(c.0))
    }

    pub fn pods(&self) -> impl Iterator<Item = PodView> + '_ {
        let live = self.pods.iter().enumerate().filter(|(_, p)| p.alive);
        live.map(|(i, p)| PodView { id: PodId(i as u32), from: p.from, to: p.to, depart: p.depart, arrive: p.arrive, tag: p.tag })
    }
    pub fn pod_cargo(&self, p: PodId) -> &[(Key, u32)] {
        self.pods.get(p.idx()).map_or(&[], |p| &p.cargo)
    }
    /// The present [`Effect::Demand`]s, by location, force and item.
    pub fn demands(&self) -> impl Iterator<Item = (LocationId, ForceId, Key, u32)> + '_ {
        self.market.iter().filter(|(_, e)| e.told > 0).map(|(t, e)| (LocationId(t.0), ForceId(t.1), Key(t.2), e.told))
    }

    // ---- the tick ----

    /// What was asked for under `token` is due in the next tick.
    pub fn on_timer(&mut self, token: u32) {
        self.due.push(token);
    }

    /// Whether the next tick has nothing to do.
    pub fn is_quiet(&self) -> bool {
        self.due.is_empty() && self.todo.is_empty() && self.stirred.is_empty() && self.flying.is_empty() && self.trades.is_empty()
    }
    /// Stands in for [`Space::tick`] if that has nothing to do; else false.
    pub fn rest(&mut self, now: Tick) -> bool {
        let quiet = self.is_quiet();
        if quiet {
            assert_eq!(now, self.now + 1, "every tick, in order");
            self.now = now;
        }
        quiet
    }

    pub fn tick(&mut self, now: Tick, rng: &mut Rng, query: &impl Query) {
        assert_eq!(now, self.now + 1, "every tick, in order");
        self.now = now;
        let mut fields = std::mem::take(&mut self.scratch);
        fields.clear();
        if !self.due.is_empty() {
            let mut due = std::mem::take(&mut self.due);
            due.sort_unstable();
            for &t in &due {
                let i = t & (u32::MAX >> 2);
                match t >> 30 {
                    PLATFORM => self.platform_timer(i),
                    FIELD => fields.push(i),
                    POD => self.land(i),
                    _ => {}
                }
            }
            due.clear();
            self.due = due;
        }
        if !self.todo.is_empty() {
            // What a decision queues again is for the next tick.
            let mut todo = std::mem::replace(&mut self.todo, std::mem::take(&mut self.todo_done));
            todo.sort_unstable();
            for &p in &todo {
                self.decide(p, query);
            }
            todo.clear();
            self.todo_done = todo;
        }
        fields.append(&mut self.stirred);
        fields.extend_from_slice(&self.flying);
        if !fields.is_empty() {
            fields.sort_unstable();
            fields.dedup();
            for &p in &fields {
                self.advance_field(p, rng, query);
            }
        }
        self.scratch = fields;
        self.trade();
    }

    fn advance_field(&mut self, p: u32, rng: &mut Rng, query: &impl Query) {
        let Some(pl) = self.platforms.get(p as usize).filter(|p| p.alive) else { return };
        let f = &mut self.fields[p as usize];
        if f.armed == self.now {
            f.armed = Tick::MAX;
        }
        let scroll = pl.route.is_some().then(|| match self.fly(p, query) {
            Moved::Along { scroll } => {
                self.report_properties(p);
                scroll
            }
            Moved::To { scroll, end, over } => {
                self.reach_end(p, end, over);
                scroll
            }
        });
        self.step_field(p, scroll, rng);
    }

    /// `scroll` is `None` at rest.
    fn step_field(&mut self, p: u32, scroll: Option<i64>, rng: &mut Rng) {
        let pl = &self.platforms[p as usize];
        let route = pl.route;
        let pass = match (route.is_some(), scroll) {
            (true, scroll) => {
                let r = &self.map.routes[route.idx()];
                Pass::Fly { scroll: scroll.unwrap_or(0), table: &r.spawns, f: pl.pos as u64 / r.length as u64 }
            }
            (false, Some(scroll)) => Pass::Stop { scroll, table: &self.map.locations[pl.at.idx()].trickle },
            (false, None) => Pass::Rest { table: &self.map.locations[pl.at.idx()].trickle },
        };
        let mut env = Env {
            platform: PlatformId(p),
            kinds: &self.kinds,
            tuning: &self.tuning,
            now: self.now,
            work: &mut self.work,
            out: &mut self.out.effects,
            rates: &mut self.rates,
        };
        let f = &mut self.fields[p as usize];
        f.step(pass, &mut env, rng);
        if route.is_none() {
            f.due = f.next_event();
            if f.due < f.armed {
                f.armed = f.due;
                self.out.wakes.push(Wake { at: f.due, token: token(FIELD, p) });
            }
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
