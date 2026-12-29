//! Railways. See docs/DESIGN.md section 18.
//!
//! **Track.** Pieces are edges between joints; the crate knows no geometry
//! beyond a length and two joint positions. Maximal runs without a junction or
//! signal form a *section*. A *dart* is a section seen in one direction, and
//! is the node of the routing graph. Sections not separated by a signal form a
//! *block*. Edits are collected and applied together by [`Rail::commit`],
//! which the tick calls first; it rebuilds only the sections at edited joints
//! and the blocks they belong to.
//!
//! **Units.** Positions are 1/256 tile. Speeds are 1/2^24 tile per tick, so a
//! train keeps a 16-bit fraction of a position unit between ticks. Forces are
//! Q16. No float is stored.
//!
//! **Motion.** A train follows a list of darts. Its hot record holds the
//! odometer values at which its head enters the next section, its tail leaves
//! the last one, and its *authority* (the track it has claimed) ends, so an
//! ordinary tick is a few comparisons. It accelerates as long as it could
//! still stop within its authority, claims more when it could not, and
//! otherwise takes the highest speed from which it still can. It therefore
//! stops exactly at the signal or stop.
//!
//! **Claims.** A block may be claimed when it is empty and unclaimed. A normal
//! signal needs the next block; a chain signal needs every block up to and
//! including the one behind the next normal signal on the route. A train may
//! claim a block it is still in only if its tail will be out before its head
//! gets there. A refused train is listed on the refusing block and tried again
//! only when that block is released, longest-waiting train first.
//!
//! **Sleeping.** Trains that are not moving are not visited: they wait on a
//! block, a stop name, a timer, or a call to [`Rail::touch`].
#![forbid(unsafe_code)]

mod graph;
mod motion;
mod route;
mod sched;
mod signal;
mod snap;
mod tuning;
mod types;

pub use route::Found;
pub use tuning::Tuning;
pub use types::*;

use std::collections::{BTreeMap, BTreeSet};
use tp_base::{Pos, Tick};

const NIL: u32 = u32::MAX;
/// `Block::tenant` of a block with several trains.
const MANY: u32 = u32::MAX - 1;

struct Piece {
    alive: bool,
    len: u32,
    joint: [u32; 2],
    side: [u8; 2],
    /// Section, position in its list, distance from its start, and whether
    /// end 1 comes first. `sec` is `NIL` until the next commit.
    sec: u32,
    idx: u32,
    off: u32,
    flip: bool,
    /// Pieces that cross this one without sharing a joint.
    cross: Vec<u32>,
    stops: Vec<u32>,
}

struct Joint {
    key: u64,
    pos: Pos,
    /// `(piece, end)` per side, sorted.
    ends: [Vec<(u32, u8)>; 2],
    /// Signal for trains arriving on that side.
    sig: [u32; 2],
}

#[derive(Default)]
struct Section {
    alive: bool,
    /// Bumped when the id is freed, so stale routes are noticed.
    gen: u32,
    pieces: Vec<u32>,
    block: u32,
    crossed: bool,
    /// `(offset along the dart, stop)`, sorted, per direction.
    stops: [Vec<(u32, u32)>; 2],
    /// One entry per time a train's route passes through while on it.
    trains: Vec<u32>,
}

const INLINE: usize = 3;

/// A dart, with what routing and motion read, in half a cache line.
#[derive(Copy, Clone)]
#[repr(align(32))]
struct Node {
    len: u32,
    /// Signal at the end facing this way.
    end_sig: u32,
    /// Position of the end.
    x: i32,
    y: i32,
    succ: [u32; INLINE],
    /// Number of successors; above `INLINE` they are read from the joint.
    n: u8,
    /// `BUSY` and `SHUT`: whether the penalties for trains and for a closed
    /// signal need a look.
    flags: u8,
    /// Stops facing this way.
    stops: u16,
}

/// There is a train in the section.
const BUSY: u8 = 1;
/// The signal at the end is held shut.
const SHUT: u8 = 2;

const NO_NODE: Node = Node { len: 0, end_sig: NIL, x: 0, y: 0, succ: [NIL; INLINE], n: 0, flags: 0, stops: 0 };

struct Block {
    alive: bool,
    secs: Vec<u32>,
    /// Signals that lead into it.
    entry: Vec<u32>,
    /// Route entries of trains standing on it.
    occ: u32,
    /// The train they all belong to, `MANY`, or `NIL` when empty.
    tenant: u32,
    claimed_by: u32,
    /// Times the claimant's route enters it.
    claims: u32,
    waiters: Vec<u32>,
    dirty: bool,
    freed: bool,
}

struct Signal {
    alive: bool,
    joint: u32,
    side: u8,
    kind: SignalKind,
    closed: bool,
    state: SignalState,
    /// Chain only: signals at the exits of the block.
    next: Vec<u32>,
    /// Chain signals that have this one in `next`.
    deps: Vec<u32>,
}

struct Stop {
    alive: bool,
    /// `piece` is `NONE` once its track is gone.
    at: TrackPos,
    name: u32,
    limit: u32,
    priority: u8,
    enabled: bool,
    inbound: Vec<u32>,
}

#[derive(Default)]
struct Name {
    stops: Vec<u32>,
    /// Trains to look at again when a stop of this name opens, closes, fills
    /// or empties, in order.
    waiters: Vec<u32>,
}

/// A route entry: a dart and the generation of its section.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
struct Hop {
    dart: u32,
    gen: u32,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
struct Goal {
    at: TrackPos,
    stop: u32,
}

/// What a train can do in one direction of travel.
#[derive(Copy, Clone, Default)]
struct Perf {
    accel: u32,
    friction: u32,
    drag_q32: u32,
    vmax: u32,
    brake: u32,
    able: bool,
}

/// What the tick reads for a moving train. Odometers start at the beginning of
/// the first route entry.
#[derive(Copy, Clone)]
struct Motion {
    head: i64,
    /// The head enters the next section beyond this.
    enter: i64,
    /// The tail leaves its section when the head gets here.
    leave: i64,
    /// End of the authority.
    limit: i64,
    /// Distance needed to stop from top speed, in speed units.
    need_max: u64,
    v: u32,
    frac: u32,
    perf: Perf,
    state: TrainState,
    active: bool,
    /// The authority may be extended.
    more: bool,
    /// Stop as soon as possible.
    halt: bool,
    /// Shares a block with another train.
    watch: bool,
}

struct Train {
    alive: bool,
    cars: Vec<Carriage>,
    len: i64,
    perf: [Perf; 2],
    /// Travels towards its last carriage.
    flipped: bool,
    route: Vec<Hop>,
    /// Route entries of the tail, the head and the end of the authority.
    tail: u32,
    front: u32,
    auth: u32,
    tail_start: i64,
    auth_end: i64,
    goal: Option<Goal>,
    /// The stop it has left without its end being off the track there yet. It
    /// still has a place at it. Not stored: `Stop::inbound` tells.
    past: u32,
    /// The route leads all the way to the goal.
    complete: bool,
    /// At rest at its goal, until it departs.
    standing: bool,
    sched: Schedule,
    cur: u32,
    manual: bool,
    need_route: bool,
    /// Keep the present route unless a different one is better.
    soft: bool,
    queued: bool,
    /// State to show when the train comes to rest without a route.
    fail: TrainState,
    /// An interrupt fired since the last departure.
    fired: bool,
    wait_block: u32,
    ticket: u64,
    since: Tick,
    activity: Tick,
    timer: Tick,
    /// Ticks spent pulling towards the first and towards the last carriage,
    /// and the counts at which to report [`Event::Refuel`].
    traction: [u64; 2],
    refuel: [u64; 2],
    /// Speed to start with on the next departure, for restored trains.
    launch: u32,
    watching: Vec<u32>,
}

/// A railway network: track, signals, stops and trains of one surface.
pub struct Rail {
    tuning: Tuning,
    now: Tick,
    pieces: Vec<Piece>,
    joints: Vec<Joint>,
    joint_of: BTreeMap<u64, u32>,
    sections: Vec<Section>,
    nodes: Vec<Node>,
    free_sections: Vec<u32>,
    blocks: Vec<Block>,
    free_blocks: Vec<u32>,
    signals: Vec<Signal>,
    stops: Vec<Stop>,
    names: BTreeMap<u32, Name>,
    trains: Vec<Train>,
    motion: Vec<Motion>,
    /// Active trains by id.
    moving: Vec<u32>,
    /// Trains made active since the last motion pass.
    started: Vec<u32>,
    /// Trains whose schedule needs a look, in order.
    todo: Vec<u32>,
    timers: BTreeSet<(Tick, u32)>,
    freed: Vec<u32>,
    no_path: Vec<u32>,
    /// Pairs that overlap now, sorted.
    overlaps: Vec<(u32, u32)>,
    next_ticket: u64,
    dirty_joints: Vec<u32>,
    dirty_sections: Vec<u32>,

    dirty_blocks: Vec<u32>,
    /// Not saved: the caller names them again.
    watched: Vec<u32>,
    events: Vec<Event>,
    counters: Counters,
    search: route::Search,
    scratch: Vec<u32>,
    closure: Vec<(u32, SignalState)>,
    in_closure: Vec<bool>,
}

impl Default for Rail {
    fn default() -> Rail {
        Rail::new(Tuning::default())
    }
}

impl Rail {
    pub fn new(tuning: Tuning) -> Rail {
        Rail {
            tuning,
            now: 0,
            pieces: Vec::new(),
            joints: Vec::new(),
            joint_of: BTreeMap::new(),
            sections: Vec::new(),
            nodes: Vec::new(),
            free_sections: Vec::new(),
            blocks: Vec::new(),
            free_blocks: Vec::new(),
            signals: Vec::new(),
            stops: Vec::new(),
            names: BTreeMap::new(),
            trains: Vec::new(),
            motion: Vec::new(),
            moving: Vec::new(),
            started: Vec::new(),
            todo: Vec::new(),
            timers: BTreeSet::new(),
            freed: Vec::new(),
            no_path: Vec::new(),
            overlaps: Vec::new(),
            next_ticket: 0,
            dirty_joints: Vec::new(),
            dirty_sections: Vec::new(),
            dirty_blocks: Vec::new(),
            watched: Vec::new(),
            events: Vec::new(),
            counters: Counters::default(),
            search: route::Search::default(),
            scratch: Vec::new(),
            closure: Vec::new(),
            in_closure: Vec::new(),
        }
    }

    /// Advances one tick.
    pub fn tick(&mut self, query: &impl Query) {
        self.commit();
        self.now += 1;
        self.fire_timers();
        self.wake_blocks();
        self.run_todo(query);
        self.move_trains();
        self.refresh_signals();
    }

    /// Sets the time of a railway that has no trains yet, so that restored
    /// trains can have arrived before it.
    pub fn start_at(&mut self, now: Tick) {
        debug_assert!(self.trains.is_empty());
        self.now = now;
    }

    pub fn now(&self) -> Tick {
        self.now
    }

    pub fn tuning(&self) -> &Tuning {
        &self.tuning
    }

    /// Changes the tunables; braking is applied to every train.
    pub fn set_tuning(&mut self, tuning: Tuning) {
        self.tuning = tuning;
        for t in 0..self.trains.len() as u32 {
            if self.trains[t as usize].alive {
                self.refresh_perf(t);
            }
        }
    }

    pub fn events(&self) -> &[Event] {
        &self.events
    }

    /// The caller clears the events once it has read them.
    pub fn clear_events(&mut self) {
        self.events.clear();
    }

    pub fn counters(&self) -> Counters {
        self.counters
    }

    // ---- stops ----

    pub fn add_stop(&mut self, spec: StopSpec) -> Result<StopId, RailError> {
        let p = self.pieces.get(spec.at.piece.idx()).filter(|p| p.alive).ok_or(RailError::Invalid)?;
        if spec.at.dir > 1 || spec.at.offset == 0 || spec.at.offset > p.len || spec.name.is_none() {
            return Err(RailError::Invalid);
        }
        let id = self.stops.len() as u32;
        self.stops.push(Stop {
            alive: true,
            at: spec.at,
            name: spec.name.0,
            limit: spec.limit,
            priority: spec.priority,
            enabled: spec.enabled,
            inbound: Vec::new(),
        });
        self.pieces[spec.at.piece.idx()].stops.push(id);
        self.names.entry(spec.name.0).or_default().stops.push(id);
        self.refresh_stops(spec.at.piece.0);
        self.wake_name(spec.name.0);
        self.wake_no_path();
        Ok(StopId(id))
    }

    pub fn remove_stop(&mut self, stop: StopId) -> Result<(), RailError> {
        self.stop_ref(stop)?;
        let s = &mut self.stops[stop.idx()];
        s.alive = false;
        let (piece, name) = (s.at.piece, s.name);
        if piece.is_some() {
            self.pieces[piece.idx()].stops.retain(|&x| x != stop.0);
            self.refresh_stops(piece.0);
        }
        if let Some(n) = self.names.get_mut(&name) {
            n.stops.retain(|&x| x != stop.0);
        }
        self.abandon_stop(stop.0, true);
        self.wake_name(name);
        Ok(())
    }

    /// Gives a stop another name. Trains bound for it look for a new way; one
    /// that stands there stays.
    pub fn rename_stop(&mut self, stop: StopId, name: NameId) -> Result<(), RailError> {
        let old = self.stop_ref(stop)?.name;
        if name.is_none() {
            return Err(RailError::Invalid);
        }
        if old == name.0 {
            return Ok(());
        }
        self.abandon_stop(stop.0, false);
        if let Some(n) = self.names.get_mut(&old) {
            n.stops.retain(|&x| x != stop.0);
        }
        self.stops[stop.idx()].name = name.0;
        // In id order, as after loading.
        let list = &mut self.names.entry(name.0).or_default().stops;
        let at = list.binary_search(&stop.0).unwrap_or_else(|i| i);
        list.insert(at, stop.0);
        self.wake_name(old);
        self.wake_name(name.0);
        self.wake_no_path();
        Ok(())
    }

    /// Changes the train limit. Trains already on their way keep their place.
    pub fn set_stop_limit(&mut self, stop: StopId, limit: u32) -> Result<(), RailError> {
        self.stop_ref(stop)?;
        let s = &mut self.stops[stop.idx()];
        if s.limit != limit {
            s.limit = limit;
            let name = s.name;
            self.wake_name(name);
        }
        Ok(())
    }

    pub fn set_stop_priority(&mut self, stop: StopId, priority: u8) -> Result<(), RailError> {
        self.stop_ref(stop)?;
        self.stops[stop.idx()].priority = priority;
        Ok(())
    }

    /// Opens or closes a stop. Trains on their way to a closed stop look for
    /// another; a train standing at it stays.
    pub fn set_stop_enabled(&mut self, stop: StopId, enabled: bool) -> Result<(), RailError> {
        self.stop_ref(stop)?;
        let s = &mut self.stops[stop.idx()];
        if s.enabled != enabled {
            s.enabled = enabled;
            let name = s.name;
            if !enabled {
                self.abandon_stop(stop.0, false);
            }
            self.wake_name(name);
        }
        Ok(())
    }

    /// Trains on their way to or standing at a stop, and those whose end has not
    /// left it yet.
    pub fn stop_trains(&self, stop: StopId) -> impl Iterator<Item = TrainId> + '_ {
        self.stops.get(stop.idx()).into_iter().flat_map(|s| s.inbound.iter().map(|&t| TrainId(t)))
    }

    pub fn stop_spec(&self, stop: StopId) -> Option<StopSpec> {
        self.stops.get(stop.idx()).filter(|s| s.alive).map(|s| StopSpec {
            at: s.at,
            name: NameId(s.name),
            limit: s.limit,
            priority: s.priority,
            enabled: s.enabled,
        })
    }

    fn stop_ref(&self, stop: StopId) -> Result<&Stop, RailError> {
        self.stops.get(stop.idx()).filter(|s| s.alive).ok_or(RailError::Invalid)
    }

    /// Sends every train bound for `stop` to look for another one.
    fn abandon_stop(&mut self, stop: u32, gone: bool) {
        for t in self.stops[stop as usize].inbound.clone() {
            if self.trains[t as usize].past == stop {
                if gone {
                    self.give_back(t);
                }
            } else if !self.trains[t as usize].standing {
                self.drop_goal(t);
                self.reroute(t);
            } else if gone {
                self.drop_goal(t);
            }
        }
    }

    // ---- trains ----

    /// Puts a train on the track with its head (carriage 0) at `head`. `trail`
    /// lists the pieces behind the head's piece, nearest first; where it ends,
    /// the first connected piece is taken. Starts without a schedule.
    pub fn add_train(&mut self, cars: &[Carriage], head: TrackPos, trail: &[PieceId]) -> Result<TrainId, RailError> {
        self.commit();
        if cars.is_empty() || cars.iter().any(|c| c.weight == 0 || c.joint_distance == 0 || c.max_speed > MAX_SPEED) {
            return Err(RailError::Invalid);
        }
        let len = sched::train_length(cars);
        let (run, od) = self.trace_back(head, trail, len)?;
        let id = self.trains.len() as u32;
        self.trains.push(Train::new(cars.to_vec(), len));
        self.motion.push(Motion::new());
        self.refresh_perf(id);
        self.lay(id, &run, od);
        self.refresh_signals();
        Ok(TrainId(id))
    }

    pub fn remove_train(&mut self, train: TrainId) -> Result<(), RailError> {
        self.train_ref(train)?;
        let t = train.0;
        self.stop_waiting(t);
        self.unwatch(t);
        self.disarm(t);
        self.drop_goal(t);
        self.give_back(t);
        self.lift_claims(t);
        self.lift_body(t);
        self.no_path.retain(|&x| x != t);
        self.todo.retain(|&x| x != t);
        self.started.retain(|&x| x != t);
        self.moving.retain(|&x| x != t);
        self.overlaps.retain(|&(a, b)| a != t && b != t);
        let tr = &mut self.trains[t as usize];
        tr.alive = false;
        tr.queued = false;
        tr.route.clear();
        tr.sched = Schedule::default();
        self.motion[t as usize] = Motion::new();
        self.refresh_signals();
        Ok(())
    }

    /// Reports what a locomotive burns now. A train out of fuel starts again.
    pub fn set_fuel(&mut self, train: TrainId, carriage: u32, fuel: Fuel) -> Result<(), RailError> {
        self.train_ref(train)?;
        let tr = &mut self.trains[train.idx()];
        let loco = tr.cars.get_mut(carriage as usize).and_then(|c| c.loco.as_mut()).ok_or(RailError::Invalid)?;
        if loco.fuel != fuel {
            loco.fuel = fuel;
            self.refresh_perf(train.0);
            let m = &self.motion[train.idx()];
            if m.state == TrainState::NoFuel && m.perf.accel > 0 {
                self.activate(train.0);
            }
        }
        Ok(())
    }

    /// Changes a carriage's weight (loaded inventories do not count; this is
    /// for swapped or upgraded vehicles) without moving the train.
    pub fn set_weight(&mut self, train: TrainId, carriage: u32, weight: u32) -> Result<(), RailError> {
        self.train_ref(train)?;
        let car = self.trains[train.idx()].cars.get_mut(carriage as usize).ok_or(RailError::Invalid)?;
        if weight == 0 {
            return Err(RailError::Invalid);
        }
        car.weight = weight;
        self.refresh_perf(train.0);
        Ok(())
    }

    fn train_ref(&self, train: TrainId) -> Result<&Train, RailError> {
        self.trains.get(train.idx()).filter(|t| t.alive).ok_or(RailError::Invalid)
    }

    pub fn train_ids(&self) -> impl Iterator<Item = TrainId> + '_ {
        (0..self.trains.len() as u32).filter(|&t| self.trains[t as usize].alive).map(TrainId)
    }

    pub fn train_state(&self, train: TrainId) -> Option<TrainState> {
        self.train_ref(train).ok().map(|_| self.motion[train.idx()].state)
    }

    /// Speed in units of [`SPEED_ONE`], negative when travelling towards the
    /// last carriage.
    pub fn train_speed(&self, train: TrainId) -> i32 {
        match self.train_ref(train) {
            Ok(t) if t.flipped => -(self.motion[train.idx()].v as i32),
            Ok(_) => self.motion[train.idx()].v as i32,
            Err(_) => 0,
        }
    }

    /// Whether it travels towards its last carriage.
    pub fn is_reversed(&self, train: TrainId) -> bool {
        self.train_ref(train).is_ok_and(|t| t.flipped)
    }

    pub fn train_length(&self, train: TrainId) -> u32 {
        self.train_ref(train).map_or(0, |t| t.len as u32)
    }

    pub fn carriages(&self, train: TrainId) -> &[Carriage] {
        self.train_ref(train).map_or(&[], |t| &t.cars)
    }

    /// How long the engines of this train have pulled, for fuel use, in 1/65536
    /// tick at full power: towards its first and towards its last carriage.
    pub fn traction(&self, train: TrainId) -> [u64; 2] {
        self.train_ref(train).map_or([0; 2], |t| t.traction)
    }

    /// Asks for [`Event::Refuel`] once the counts of [`Rail::traction`]
    /// reach these. Each is reported once.
    pub fn set_refuel(&mut self, train: TrainId, at: [u64; 2]) -> Result<(), RailError> {
        self.train_ref(train)?;
        self.trains[train.idx()].refuel = at;
        Ok(())
    }

    /// The leading end in the direction of travel.
    pub fn train_head(&self, train: TrainId) -> Option<TrackPos> {
        self.train_ref(train).ok().map(|_| self.behind(train.0, 0))
    }

    /// The stop a train stands at or is bound for.
    pub fn train_stop(&self, train: TrainId) -> StopId {
        self.train_ref(train).ok().and_then(|t| t.goal).map_or(StopId::NONE, |g| StopId(g.stop))
    }

    /// Carriages with the track positions of their joints, carriage 0 first.
    /// Meant for rendering and, for a train in [`TrainState::WaitStop`], for
    /// exposing the inventories beside the platform.
    pub fn carriage_spots(&self, train: TrainId, out: &mut Vec<CarriageSpot>) {
        out.clear();
        let Ok(tr) = self.train_ref(train) else { return };
        let mut d = tr.cars[0].overhang as i64;
        for (i, c) in tr.cars.iter().enumerate() {
            if i > 0 {
                d += sched::coupling(&tr.cars[i - 1], c);
            }
            let e = d + c.joint_distance as i64;
            out.push(CarriageSpot { index: i as u32, front: self.from_front(train.0, d), back: self.from_front(train.0, e) });
            d = e;
        }
    }

    fn from_front(&self, t: u32, d: i64) -> TrackPos {
        let tr = &self.trains[t as usize];
        if !tr.flipped {
            return self.behind(t, d);
        }
        let p = self.behind(t, tr.len - d);
        TrackPos { piece: p.piece, dir: p.dir ^ 1, offset: self.pieces[p.piece.idx()].len - p.offset }
    }

    /// The track position `distance` behind the outer end of carriage 0, seen
    /// facing that end.
    pub fn train_point(&self, train: TrainId, distance: u32) -> Option<TrackPos> {
        self.train_ref(train).ok().map(|_| self.from_front(train.0, distance as i64))
    }

    /// Trains in the section a piece belongs to. A train may be named twice.
    pub fn section_trains(&self, section: SectionId) -> impl Iterator<Item = TrainId> + '_ {
        self.sections.get(section.idx()).into_iter().flat_map(|s| s.trains.iter().map(|&t| TrainId(t)))
    }

    /// Report trains that are about to use a piece as [`Event::Near`], or stop
    /// doing so. Costs nothing but when a train is given more track. Not part of
    /// the snapshot: say it again after loading.
    pub fn watch_piece(&mut self, piece: PieceId, on: bool) {
        match (self.watched.binary_search(&piece.0), on) {
            (Err(at), true) => self.watched.insert(at, piece.0),
            (Ok(at), false) => {
                self.watched.remove(at);
            }
            _ => {}
        }
    }

    /// Units from the head of a train to the start of a piece that it is about
    /// to use: negative once it is there. `None` if the piece is not on the
    /// track it has been given, or lies behind it.
    pub fn gap_ahead(&self, train: TrainId, piece: PieceId) -> Option<i64> {
        let tr = self.train_ref(train).ok()?;
        let p = self.pieces.get(piece.idx()).filter(|p| p.alive && p.sec != NIL)?;
        let head = self.motion[train.idx()].head;
        let mut at = tr.tail_start;
        let mut best: Option<i64> = None;
        for h in tr.route.get(tr.tail as usize..=tr.auth as usize)? {
            if self.sections[(h.dart >> 1) as usize].gen != h.gen {
                break;
            }
            if h.dart >> 1 == p.sec {
                let from = at + self.offset_in_dart(piece.0, h.dart) as i64;
                if from + p.len as i64 > head - tr.len {
                    best = Some(best.map_or(from - head, |b| b.min(from - head)));
                }
            }
            at += self.nodes[h.dart as usize].len as i64;
        }
        best
    }

    /// Whether a train of this length could be put here without touching
    /// another. Fails where [`Rail::add_train`] would.
    pub fn is_vacant(&mut self, head: TrackPos, length: u32) -> Result<bool, RailError> {
        self.commit();
        let (run, mut left) = self.trace_back(head, &[], length as i64)?;
        let tail = left - length as i64;
        let mut start = 0;
        for &(p, dir) in &run {
            let q = &self.pieces[p as usize];
            let (a, b) = ((tail - start).max(0), left.min(q.len as i64));
            let (a, b) = if dir == 0 { (a, b) } else { (q.len as i64 - b, q.len as i64 - a) };
            // From the start of the section, which may run the other way.
            let (a, b) = if q.flip { (q.len as i64 - b, q.len as i64 - a) } else { (a, b) };
            let (from, to) = (q.off + a.max(0) as u32, q.off + b.max(0) as u32);
            if self.sections[q.sec as usize].trains.iter().any(|&u| self.covers(u, q.sec, from, to)) {
                return Ok(false);
            }
            left -= q.len as i64;
            start += q.len as i64;
        }
        Ok(true)
    }

    /// Pieces under the train, head first, for saving a train elsewhere.
    pub fn train_pieces(&self, train: TrainId, out: &mut Vec<PieceId>) {
        out.clear();
        if self.train_ref(train).is_ok() {
            let (run, _) = self.unroll(train.0, false);
            out.extend(run.iter().rev().map(|&(p, _)| PieceId(p)));
        }
    }

    /// Pieces still ahead on the route up to the goal, for drawing the path.
    pub fn route_ahead(&self, train: TrainId, out: &mut Vec<(PieceId, u8)>) {
        out.clear();
        let Ok(tr) = self.train_ref(train) else { return };
        for h in &tr.route[tr.front as usize..] {
            if self.sections[(h.dart >> 1) as usize].gen != h.gen {
                break;
            }
            self.dart_pieces(h.dart, |p, d| out.push((PieceId(p), d)));
        }
    }
}

impl Train {
    fn new(cars: Vec<Carriage>, len: i64) -> Train {
        Train {
            alive: true,
            cars,
            len,
            perf: [Perf::default(); 2],
            flipped: false,
            route: Vec::new(),
            tail: 0,
            front: 0,
            auth: 0,
            tail_start: 0,
            auth_end: 0,
            goal: None,
            past: NIL,
            complete: false,
            standing: false,
            sched: Schedule::default(),
            cur: 0,
            manual: false,
            need_route: false,
            soft: false,
            queued: false,
            fail: TrainState::NoPath,
            fired: false,
            wait_block: NIL,
            ticket: 0,
            since: 0,
            activity: 0,
            timer: 0,
            traction: [0; 2],
            refuel: [u64::MAX; 2],
            launch: 0,
            watching: Vec::new(),
        }
    }
}

impl Motion {
    fn new() -> Motion {
        Motion {
            head: 0,
            enter: 0,
            leave: 0,
            limit: 0,
            need_max: 0,
            v: 0,
            frac: 0,
            perf: Perf::default(),
            state: TrainState::NoSchedule,
            active: false,
            more: false,
            halt: false,
            watch: false,
        }
    }
}
