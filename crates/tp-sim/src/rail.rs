//! Railways in the world (DESIGN section 18): track, signals, stops and rolling
//! stock as entities, one `tp_rail::Rail` per surface.
//!
//! Track is an entity whose ends make an edge of the rail graph. A train is a
//! list of carriage entities; where it is, only the rail crate knows. A
//! carriage's `EntityInfo::pos` is where it was placed or last stood at a
//! platform; ask [`World::carriage`] for the present one.
//!
//! **Platforms.** While a train stands at a stop, or at rest in manual mode, its
//! carriages are *berthed*: their tiles name them, so arms, drills and loaders
//! resolve them like chests. Each berthed carriage sleeps on its own inventory,
//! which is how a schedule learns of a transfer. Nothing polls.
//!
//! **Fuel.** The rail crate counts the ticks a train pulls, per direction. That
//! count is the clock of the fuel burning in its engines: it reports when the
//! first of them needs its next item. An engine that has none sleeps on its
//! fuel inventory.

use crate::action::{role, ActionKind, Event, Reject};
use crate::entity::{Class, EntityInfo, WaitKind};
use crate::inventory::{cancel_link, cancel_waits, InvId, Inventories};
use crate::proto::*;
use crate::stats::Count;
use crate::rail_geom::{self as geom, nearest, point_on, RailEnd, Spot};
use crate::snap::Snap;
use crate::surface::TileRect;
use crate::world::World;
use std::collections::BTreeMap;
use tp_base::*;
use tp_rail as tr;
use tp_rail::{Carriage, Cond, Fuel, Loco, NameId, PieceId, Rail, Schedule, StopId, TrackPos, TrainId, TrainState};

/// Behavioural choices of ours. VERIFY: all but the overhang are to be checked
/// against recorded traces.
pub mod rule {
    /// Track an outer joint keeps free ahead of it, in units. Measured: at each
    /// of 73 platforms and every signal looked at, the leading joint rests this
    /// far from the end of the stop's rail or the signal's joint. (So it rests
    /// on the end by which it entered the stop's rail.)
    pub const OVERHANG: u32 = 512;
    /// Body beyond a joint, for the tiles a carriage covers at a platform.
    pub const BODY: i32 = 256;
    /// Half the width of a carriage at a platform.
    pub const HALF_WIDTH: i32 = 256;
    /// How far from track a carriage may be put down.
    pub const SNAP: i32 = 384;
    /// Carriages couple if their joints are this close to the right distance.
    pub const COUPLE: i32 = 256;
    /// Arms serve trains at rest in manual mode, not only at stops.
    pub const SERVE_MANUAL: bool = true;
    /// Fuel put into or used by an engine restarts the inactivity timer.
    pub const FUEL_IS_ACTIVITY: bool = false;
    /// A train without any wagon counts as both full and empty.
    pub const NO_WAGONS: bool = true;
    /// Track blocks tiles whose centre is this close to its centre line.
    pub const TRACK_HALF_WIDTH: i32 = 243;
    /// The room track takes to either side in regard to a ramp, and what a ramp takes to either side and along. On the ground any
    /// track may cross any other, but none may run into the bank of a ramp. Measured: every kind, direction and distance.
    pub const BED: i32 = 179;
    pub const RAMP_SIDE: i32 = 409;
    pub const RAMP_LONG: i32 = 1945;
    /// What a machine leaves free of its outer tiles beside track, on each side. Measured with twelve kinds beside every kind of
    /// track: exact beside straight track and ramps, and one place in two hundred is judged otherwise beside bends.
    pub const BESIDE: i32 = 38;
    /// Rail time at tick 0, so restored trains can have waited since before.
    pub const EPOCH: u64 = 1 << 32;
}

/// The colour of a stop or carriage nobody has painted.
pub const NO_COLOUR: u32 = u32::MAX;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct TrackRow {
        pub id: EntityId,
        pub(crate) piece: PieceId,
        pub(crate) ends: [RailEnd; 2],
        pub(crate) len: u32,
    }
}
state_struct! {
    /// `NONE` while there is no track where it stands.
    #[derive(Clone, Copy, Debug)]
    pub struct SignalRow { pub id: EntityId, pub(crate) signal: tr::SignalId }
}
state_struct! {
    #[derive(Clone, Debug)]
    pub struct StopRow {
        pub id: EntityId,
        pub(crate) stop: StopId,
        pub(crate) name: u32,
        pub(crate) limit: u32,
        pub(crate) priority: u8,
        pub(crate) enabled: bool,
        /// `0xRRGGBB` or [`NO_COLOUR`].
        pub(crate) colour: u32 [since form::BUTTONS, else NO_COLOUR],
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct StockRow {
        pub id: EntityId,
        /// Cargo, or an engine's fuel.
        pub(crate) main: InvId,
        pub(crate) burnt: InvId,
        pub(crate) surface: SurfaceId,
        pub(crate) kind: u8,
        /// Its front points towards carriage 0.
        pub(crate) forward: bool,
        pub(crate) berthed: bool,
        /// Out of fuel and asleep on its fuel inventory.
        pub(crate) dry: bool,
        pub(crate) train: TrainId,
        /// Fluid held, 1/65536 unit, and its temperature. While berthed it is in
        /// `node`, and these follow; see `rail_links.rs`.
        pub(crate) fluid: FluidId,
        pub(crate) amount: u64,
        pub(crate) temp: i32,
        pub(crate) node: tp_fluid::NodeId,
        /// Heat left when the train had pulled for `since` (`Rail::traction`), micro-joules.
        pub(crate) heat: u64,
        pub(crate) since: u64,
        pub(crate) burning: ItemId,
        /// As that of a stop.
        pub(crate) colour: u32 [since form::BUTTONS, else NO_COLOUR],
    }
}
state_struct! {
    #[derive(Default)]
    pub struct TrainRow {
        /// Carriage 0 first. Empty once the train is gone.
        pub(crate) cars: Vec<EntityId>,
        pub(crate) berthed: bool,
        /// Circuit conditions it waits for, by index, while at a stop.
        pub(crate) readers: Vec<(u32, tp_circuit::ReaderId)>,
    }
}

state_struct! {
    pub struct SurfaceRail {
        pub(crate) rail: Rail,
        /// By `TrainId`, `PieceId`, `SignalId` and `StopId`.
        pub(crate) trains: Vec<TrainRow>,
        pub(crate) pieces: Vec<EntityId>,
        signals: Vec<EntityId>,
        pub(crate) stops: Vec<EntityId>,
        /// Tiles covered by carriages at platforms.
        pub(crate) berths: BTreeMap<(i32, i32), EntityId>,
    }
}

/// All railways of the world.
#[derive(Default)]
pub struct Rails {
    /// By surface; created when a surface gets its first track.
    pub(crate) nets: Vec<SurfaceRail>,
    pub(crate) tracks: Vec<TrackRow>,
    pub(crate) signals: Vec<SignalRow>,
    pub(crate) stops: Vec<StopRow>,
    pub(crate) stock: Vec<StockRow>,
    names: Vec<String>,
    /// Circuit conditions that schedules name, by `Cond::Circuit`.
    pub(crate) conditions: Vec<tp_circuit::Condition>,
    /// Added to every braking force, basis points.
    pub(crate) braking: i32,
    /// Derived from `names`.
    by_name: BTreeMap<String, u32>,
    /// Scratch, empty between ticks.
    heard: Vec<tr::Event>,
    who: Vec<EntityId>,
}

macro_rules! rails_state {
    ($m:ident!($($to:tt)*)) => {
        $m!(($($to)*) nets, tracks, signals, stops, stock, names, conditions, braking)
    };
}
impl Snap for Rails {
    fn put(&self, w: &mut Writer) {
        rails_state!(put_columns!(self, w, Snap));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut a = Rails::default();
        rails_state!(get_columns!(a, r, Snap));
        a.by_name = a.names.iter().enumerate().map(|(i, n)| (n.clone(), i as u32)).collect();
        Ok(a)
    }
    fn feed(&self, h: &mut Hasher64) {
        rails_state!(feed_columns!(self, h, Snap));
    }
}

impl Rails {
    pub(crate) fn name(&mut self, n: &str) -> NameId {
        if let Some(&i) = self.by_name.get(n) {
            return NameId(i);
        }
        let i = self.names.len() as u32;
        self.names.push(n.into());
        self.by_name.insert(n.into(), i);
        NameId(i)
    }
    pub(crate) fn name_of(&self, n: NameId) -> &str {
        self.names.get(n.idx()).map_or("", String::as_str)
    }
}

fn set_at<T: Copy>(v: &mut Vec<T>, i: usize, x: T, none: T) {
    if v.len() <= i {
        v.resize(i + 1, none);
    }
    v[i] = x;
}

fn far(a: Pos, b: Pos) -> i64 {
    let (dx, dy) = ((a.x - b.x) as i64, (a.y - b.y) as i64);
    dx * dx + dy * dy
}

/// Distance of each carriage's front joint from the front of the train.
fn joint_offset(parts: &[Carriage], k: usize) -> u32 {
    let gap = |i: usize| (parts[i - 1].connection_distance + parts[i].connection_distance) / 2;
    parts[0].overhang + (1..=k).map(|i| parts[i - 1].joint_distance + gap(i)).sum::<u32>()
}

/// A train off the track.
#[derive(Clone)]
struct Consist {
    cars: Vec<EntityId>,
    parts: Vec<Carriage>,
    /// Outer end of carriage 0 facing out, and of the last one facing out.
    head: TrackPos,
    tail: TrackPos,
    /// Pieces under it from the head on.
    pieces: Vec<PieceId>,
    schedule: Schedule,
    record: u32,
    manual: bool,
}

// --- conditions -----------------------------------------------------------------

struct Conditions<'a> {
    trains: &'a [TrainRow],
    ents: &'a crate::entity::Entities,
    stock: &'a [StockRow],
    inv: &'a Inventories,
    protos: &'a Prototypes,
    wires: &'a tp_circuit::Circuits,
}

impl Conditions<'_> {
    fn cars(&self, t: TrainId) -> impl Iterator<Item = &StockRow> + '_ {
        let cars = self.trains.get(t.idx()).map_or(&[][..], |t| &t.cars);
        cars.iter().filter_map(|&c| self.ents.locate(c)).map(|(_, i)| &self.stock[i])
    }
    fn wagons(&self, t: TrainId) -> impl Iterator<Item = &StockRow> + '_ {
        self.cars(t).filter(|c| matches!(c.kind, stock::CARGO | stock::FLUID))
    }
    fn capacity(&self, c: &StockRow) -> u64 {
        self.ents.info(c.id).map_or(0, |i| self.protos.entities[i.proto.idx()].stock().map_or(0, |s| s.capacity))
    }
    fn is_full(&self, c: &StockRow) -> bool {
        if c.kind == stock::FLUID {
            return c.amount >= self.capacity(c);
        }
        self.packed(c.main)
    }
    fn packed(&self, inv: InvId) -> bool {
        let open = &self.inv.slots(inv)[..self.inv.bar(inv) as usize];
        open.iter().all(|s| s.count > 0 && s.count >= self.inv.stack_size(s.item))
    }
    fn is_empty(&self, c: &StockRow) -> bool {
        c.amount == 0 && (c.kind == stock::FLUID || self.inv.slots(c.main).iter().all(|s| s.count == 0))
    }
    fn count(&self, inv: InvId, item: ItemId, q: QualityId) -> i64 {
        self.inv.slots(inv).iter().filter(|s| s.holds(item, q)).map(|s| s.count as i64).sum()
    }
    fn engines(&self, t: TrainId) -> impl Iterator<Item = &StockRow> + '_ {
        self.cars(t).filter(|c| c.kind == stock::ENGINE)
    }
}

impl tr::Query for Conditions<'_> {
    fn check(&self, t: TrainId, cond: &Cond) -> bool {
        let some = self.wagons(t).next().is_some() || rule::NO_WAGONS;
        match *cond {
            Cond::Full => some && self.wagons(t).all(|c| self.is_full(c)),
            Cond::Empty => some && self.wagons(t).all(|c| self.is_empty(c)),
            Cond::NotEmpty => self.wagons(t).any(|c| !self.is_empty(c)),
            Cond::Items { item, quality, cmp, count } => {
                let wagons = self.wagons(t).filter(|c| c.kind == stock::CARGO);
                cmp.holds(wagons.map(|c| self.count(c.main, item, quality)).sum(), count as i64)
            }
            Cond::Fluid { fluid, cmp, count } => {
                let held = self.wagons(t).filter(|c| c.fluid == fluid).map(|c| c.amount).sum::<u64>();
                cmp.holds((held / FLUID_ONE) as i64, count as i64)
            }
            Cond::FuelAll { item, quality, cmp, count } => {
                self.engines(t).all(|c| cmp.holds(self.count(c.main, item, quality), count as i64))
            }
            Cond::FuelAny { item, quality, cmp, count } => {
                self.engines(t).any(|c| cmp.holds(self.count(c.main, item, quality), count as i64))
            }
            Cond::FuelFull => self.engines(t).all(|c| self.packed(c.main)),
            // Nobody rides yet, and no robot serves a train.
            Cond::Passenger => false,
            Cond::NoPassenger | Cond::RobotsIdle => true,
            Cond::Damage(_) => false,
            Cond::Circuit(h) => {
                let row = self.trains.get(t.idx());
                row.is_some_and(|r| r.readers.iter().any(|x| x.0 == h && self.wires.is_true(x.1)))
            }
            // Answered by the rail crate itself.
            _ => false,
        }
    }
}

impl World {
    // --- the tick -----------------------------------------------------------------

    pub(crate) fn stage_rail(&mut self) {
        for s in 0..self.rails.nets.len() {
            let World { rails, ents, inv, protos, circ, .. } = self;
            let Rails { nets, stock, heard, .. } = rails;
            let SurfaceRail { rail, trains, .. } = &mut nets[s];
            rail.tick(&Conditions { trains, ents, stock, inv, protos, wires: &circ.net });
            if rail.events().is_empty() {
                continue;
            }
            heard.extend_from_slice(rail.events());
            rail.clear_events();
            let mut heard = std::mem::take(&mut self.rails.heard);
            heard.drain(..).for_each(|e| self.rail_event(s, e));
            self.rails.heard = heard;
        }
    }

    fn rail_event(&mut self, s: usize, e: tr::Event) {
        let net = &self.rails.nets[s];
        let front = |t: TrainId| net.trains.get(t.idx()).and_then(|t| t.cars.first()).copied().unwrap_or(EntityId::NONE);
        let stop_of = |x: StopId| net.stops.get(x.idx()).copied().unwrap_or(EntityId::NONE);
        match e {
            tr::Event::Signal { signal, state } => {
                let entity = net.signals[signal.idx()];
                if self.ents.locate(entity).is_some() {
                    self.events.push(Event::SignalChanged { entity, state: state as u8 });
                }
            }
            tr::Event::Arrived { train, stop } => {
                self.events.push(Event::TrainArrived { train: front(train), stop: stop_of(stop) });
                self.berth(s, train);
                self.train_listen(s, train);
            }
            tr::Event::Departed { train, stop } => {
                self.events.push(Event::TrainDeparted { train: front(train), stop: stop_of(stop) });
                self.unberth(s, train);
                self.train_unlisten(s, train);
            }
            // Recorded: a train that is through at its stop but cannot leave,
            // because the next is full, is closed to arms and pumps.
            tr::Event::Through { train } => self.unberth(s, train),
            tr::Event::Resumed { train } => self.berth(s, train),
            tr::Event::Overlap { a, b } => self.events.push(Event::TrainsMet { a: front(a), b: front(b) }),
            tr::Event::Halted { train } => {
                if rule::SERVE_MANUAL {
                    self.berth(s, train);
                }
            }
            tr::Event::Refuel { train } => self.refuel(s, train),
            tr::Event::Overrun { .. } => {}
            tr::Event::Near { train, piece } => self.train_near(s, train, piece), // --- combat ---
        }
    }

    pub(crate) fn stock_wake(&mut self, i: usize) {
        let c = self.rails.stock[i];
        let s = c.surface.idx();
        if c.dry {
            self.refuel(s, c.train);
        }
        if c.berthed {
            let activity = c.kind != stock::ENGINE || rule::FUEL_IS_ACTIVITY;
            self.rails.nets[s].rail.touch(c.train, activity);
            self.listen(i);
        }
    }

    /// The contents of a wagon were put in order. Arms may find room now, and it may
    /// count as full, but its train has waited no less for that.
    pub(crate) fn stock_sorted(&mut self, i: usize) {
        let c = self.rails.stock[i];
        if c.berthed {
            cancel_link(&mut self.ents, &mut self.inv, c.id, 1);
        }
        self.inv.wake_remove(&mut self.ents, c.main);
        if c.berthed {
            self.listen(i);
            self.rails.nets[c.surface.idx()].rail.touch(c.train, false);
        }
    }

    /// Sleep on both sides of a berthed carriage's inventory.
    fn listen(&mut self, i: usize) {
        let c = self.rails.stock[i];
        if c.main.is_some() {
            self.sleep_link(c.id, 0, c.main, WaitKind::InvAdd);
            self.sleep_link(c.id, 1, c.main, WaitKind::InvRemove);
        }
    }

    // --- platforms ------------------------------------------------------------------

    /// The solid entity or berthed carriage on a tile, for whatever takes from
    /// or gives to it.
    #[inline]
    pub(crate) fn store_at(&self, s: SurfaceId, x: i32, y: i32) -> EntityId {
        let e = self.surfaces[s.idx()].at(x, y);
        if e.is_some() {
            return e;
        }
        let net = self.rails.nets.get(s.idx()).filter(|n| !n.berths.is_empty());
        net.and_then(|n| n.berths.get(&(x, y))).copied().unwrap_or(EntityId::NONE)
    }

    pub(crate) fn berth(&mut self, s: usize, t: TrainId) {
        if std::mem::replace(&mut self.rails.nets[s].trains[t.idx()].berthed, true) {
            return;
        }
        for k in 0..self.rails.nets[s].trains[t.idx()].cars.len() {
            let id = self.rails.nets[s].trains[t.idx()].cars[k];
            let Some(at) = self.carriage_spot(s, t, k) else { continue };
            let i = self.stock_row(id).expect("a carriage");
            let half = self.carriage_part(s, t, k).joint_distance as i32 / 2 + rule::BODY;
            self.rails.stock[i].berthed = true;
            let info = self.ents.info_mut(id);
            info.pos = at.pos;
            info.dir = Dir((at.heading.wrapping_add(2048) >> 12) as u8);
            self.listen(i);
            if at.height > 0 {
                continue;
            }
            let berths = &mut self.rails.nets[s].berths;
            for tile in body_tiles(&at, half) {
                berths.entry(tile).or_insert(id);
            }
            self.look_again(s, around(at.pos, half));
            self.wagon_join(i, &at, around(at.pos, half));
        }
    }

    fn unberth(&mut self, s: usize, t: TrainId) {
        if !std::mem::replace(&mut self.rails.nets[s].trains[t.idx()].berthed, false) {
            return;
        }
        for k in 0..self.rails.nets[s].trains[t.idx()].cars.len() {
            let id = self.rails.nets[s].trains[t.idx()].cars[k];
            self.unberth_car(s, id, self.carriage_part(s, t, k).joint_distance as i32 / 2 + rule::BODY);
        }
    }

    fn unberth_car(&mut self, s: usize, id: EntityId, half: i32) {
        let i = self.stock_row(id).expect("a carriage");
        self.rails.stock[i].berthed = false;
        self.wagon_part(i);
        cancel_waits(&mut self.ents, &mut self.inv, id);
        if self.rails.stock[i].dry {
            self.sleep_link(id, 0, self.rails.stock[i].main, WaitKind::InvAdd);
        }
        let r = around(self.ents.info(id).expect("a carriage").pos, half);
        let berths = &mut self.rails.nets[s].berths;
        let mut any = false;
        for tile in r.tiles() {
            if berths.get(&tile) == Some(&id) {
                berths.remove(&tile);
                any = true;
            }
        }
        if any {
            self.look_again(s, r);
        }
    }

    /// Have the machines that reach into `r` find their targets anew.
    fn look_again(&mut self, s: usize, r: TileRect) {
        let mut who = std::mem::take(&mut self.rails.who);
        self.surfaces[s].watchers(r, &mut who);
        who.sort_unstable();
        who.dedup();
        who.drain(..).for_each(|id| self.resolve(id));
        self.rails.who = who;
    }

    fn carriage_part(&self, s: usize, t: TrainId, k: usize) -> Carriage {
        self.rails.nets[s].rail.carriages(t)[k]
    }

    /// The piece at a place on the track, and how far that is from its first end.
    fn piece_at(&self, s: usize, p: TrackPos) -> Option<(&TrackRow, u32)> {
        let (_, i) = self.ents.locate(*self.rails.nets[s].pieces.get(p.piece.idx())?)?;
        let r = &self.rails.tracks[i];
        Some((r, if p.dir == 0 { p.offset } else { r.len - p.offset }))
    }

    pub(crate) fn track_spot(&self, s: usize, p: TrackPos) -> Option<Spot> {
        let (r, offset) = self.piece_at(s, p)?;
        let mut at = point_on(&r.ends, r.len, offset);
        at.heading = at.heading.wrapping_add((p.dir as u16) << 15);
        Some(at)
    }

    /// The two joints of a carriage, the one towards carriage 0 first.
    fn joints(&self, s: usize, t: TrainId, k: usize) -> Option<[TrackPos; 2]> {
        let rail = &self.rails.nets[s].rail;
        let parts = rail.carriages(t);
        let d = joint_offset(parts, k);
        Some([rail.train_point(t, d)?, rail.train_point(t, d + parts[k].joint_distance)?])
    }

    /// Middle of a carriage, heading towards carriage 0.
    pub(crate) fn carriage_spot(&self, s: usize, t: TrainId, k: usize) -> Option<Spot> {
        let [front, back] = self.joints(s, t, k)?;
        Some(between(&self.track_spot(s, front)?, &self.track_spot(s, back)?))
    }

    /// Its two joints as they are shown, on the line the track is drawn along,
    /// both heading towards carriage 0. For views alone: see [`geom::shown_on`].
    pub(crate) fn joints_shown(&self, s: usize, t: TrainId, k: usize) -> Option<[Spot; 2]> {
        let at = |p: TrackPos| {
            let (r, offset) = self.piece_at(s, p)?;
            let mut at = geom::shown_on(&r.ends, r.len, offset);
            at.heading = at.heading.wrapping_add((p.dir as u16) << 15);
            Some(at)
        };
        let [front, back] = self.joints(s, t, k)?;
        Some([at(front)?, at(back)?])
    }

    // --- fuel ---------------------------------------------------------------------

    pub(crate) fn stock_row(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Stock, i) => Some(i),
            _ => None,
        }
    }
    pub(crate) fn stock_proto(&self, i: usize) -> &StockProto {
        let info = self.ents.info(self.rails.stock[i].id).expect("row without entity");
        self.protos.entities[info.proto.idx()].stock().expect("stock row with another prototype")
    }
    pub(crate) fn engine_burns(&self, i: usize, item: ItemId) -> bool {
        let source = &self.stock_proto(i).source;
        self.rails.stock[i].kind == stock::ENGINE
            && self.protos.items.get(item.idx()).is_some_and(|p| p.fuel_mask & source.fuel_mask != 0 && p.fuel_value > 0)
    }

    fn fuel_of(&self, i: usize) -> Fuel {
        let c = &self.rails.stock[i];
        if c.dry {
            return Fuel::NONE;
        }
        let fuels = &self.protos.rail.fuels;
        match fuels.binary_search_by_key(&c.burning, |f| f.0) {
            Ok(k) => Fuel { accel_q16: fuels[k].1 .0.max(1), top_speed_q16: fuels[k].1 .1 },
            Err(_) => Fuel::PLAIN,
        }
    }

    /// What an engine has used of its heat since it was last charged.
    pub(crate) fn heat_spent(&self, i: usize) -> u64 {
        let c = &self.rails.stock[i];
        let Some(s) = self.ents.info(c.id).map(|e| e.surface.idx()) else { return 0 };
        let pulled = self.rails.nets[s].rail.traction(c.train)[!c.forward as usize];
        let spent = (pulled.saturating_sub(c.since) as u128 * self.stock_proto(i).usage.max(1) as u128) >> 16;
        spent.min(u64::MAX as u128) as u64
    }

    /// Charge the engines of a train for what they pulled, light what they need
    /// next, and have the rail crate report when that is used up.
    pub(crate) fn refuel(&mut self, s: usize, t: TrainId) {
        let pulled = self.rails.nets[s].rail.traction(t);
        let mut next = [u64::MAX; 2];
        for k in 0..self.rails.nets[s].trains[t.idx()].cars.len() {
            let i = self.stock_row(self.rails.nets[s].trains[t.idx()].cars[k]).expect("a carriage");
            let mut c = self.rails.stock[i];
            if c.kind != stock::ENGINE {
                continue;
            }
            let p = self.stock_proto(i);
            let (usage, share) = (p.usage.max(1), p.source.effectivity as u64);
            let way = !c.forward as usize;
            if !c.dry {
                c.heat = c.heat.saturating_sub(self.heat_spent(i));
            }
            c.since = pulled[way];
            while c.heat < usage {
                let one = self.inv.remove(&mut self.ents, c.main, 1, None, |f| self.protos.items[f.item.idx()].fuel_value > 0);
                if one.is_empty() {
                    break;
                }
                self.count_item(c.id, Count::Used, one);
                let ItemProto { fuel_value, burnt_result, .. } = self.protos.items[one.item.idx()];
                c.heat += (fuel_value as u128 * share as u128 / BP as u128).max(1) as u64;
                c.burning = one.item;
                if burnt_result.is_some() && c.burnt.is_some() {
                    let ash = ItemStack { item: burnt_result, quality: one.quality, count: 1 };
                    self.count_item(c.id, Count::Made, ash);
                    self.inv.insert(&mut self.ents, c.burnt, ash, u32::MAX, None);
                }
            }
            c.dry = c.heat < usage;
            self.rails.stock[i] = c;
            if c.dry {
                self.sleep_link(c.id, 0, c.main, WaitKind::InvAdd);
            } else {
                if !c.berthed {
                    cancel_waits(&mut self.ents, &mut self.inv, c.id);
                }
                // Told in the tick after which less than a tick at full power is left.
                let left = ((c.heat - usage) as u128) << 16;
                next[way] = next[way].min(pulled[way] + (left / usage as u128) as u64 + 1);
            }
            let fuel = self.fuel_of(i);
            self.rails.nets[s].rail.set_fuel(t, k as u32, fuel).expect("an engine");
        }
        self.rails.nets[s].rail.set_refuel(t, next).expect("a live train");
    }

    // --- rows ---------------------------------------------------------------------

    pub(crate) fn rail_row_insert(&mut self, class: Class, info: EntityInfo) -> EntityId {
        let protos = self.protos.clone();
        let p = &protos.entities[info.proto.idx()];
        match class {
            Class::Track => {
                let id = self.ents.add(info, class, self.rails.tracks.len() as u32);
                self.rails.tracks.push(TrackRow { id, piece: PieceId::NONE, ends: Default::default(), len: 0 });
                id
            }
            Class::RailSignal => {
                let id = self.ents.add(info, class, self.rails.signals.len() as u32);
                self.rails.signals.push(SignalRow { id, signal: tr::SignalId::NONE });
                id
            }
            Class::TrainStop => {
                let id = self.ents.add(info, class, self.rails.stops.len() as u32);
                let name = self.rails.name("").0;
                let row = StopRow { id, stop: StopId::NONE, name, limit: tr::NO_LIMIT, priority: 50, enabled: true, colour: NO_COLOUR };
                self.rails.stops.push(row);
                id
            }
            _ => {
                let id = self.ents.add(info, class, self.rails.stock.len() as u32);
                let q = protos.qualities[info.quality.idx()].power as i64;
                let k = p.stock().expect("rolling stock");
                let (slots, burnt) = match k.kind {
                    stock::ENGINE => (k.source.fuel_slots, k.source.burnt_slots),
                    _ => ((k.slots as i64 * q / BP as i64).clamp(0, u16::MAX as i64) as u16, 0),
                };
                let mut alloc = |n: u16| if n > 0 { self.inv.alloc(n, false) } else { InvId::NONE };
                let (main, burnt) = (alloc(slots), alloc(burnt));
                self.rails.stock.push(StockRow {
                    id,
                    main,
                    burnt,
                    surface: info.surface,
                    kind: k.kind,
                    forward: true,
                    berthed: false,
                    dry: k.kind == stock::ENGINE,
                    train: TrainId::NONE,
                    fluid: FluidId::NONE,
                    amount: 0,
                    temp: 0,
                    node: tp_fluid::NodeId::NONE,
                    heat: 0,
                    since: 0,
                    burning: ItemId::NONE,
                    colour: NO_COLOUR,
                });
                id
            }
        }
    }

    /// Free a row that `rail_detach` took off the network.
    pub(crate) fn rail_row_remove(&mut self, class: Class, i: usize, player: PlayerId) {
        macro_rules! drop_row { ($rows:ident) => {{
            self.rails.$rows.swap_remove(i);
            if let Some(m) = self.rails.$rows.get(i) {
                self.ents.moved(m.id, i as u32);
            }
        }} }
        match class {
            Class::Track => drop_row!(tracks),
            Class::RailSignal => drop_row!(signals),
            Class::TrainStop => drop_row!(stops),
            _ => {
                let c = self.rails.stock[i];
                for inv in [c.main, c.burnt] {
                    self.give_all(inv, player);
                    self.inv.release(&mut self.ents, inv);
                }
                drop_row!(stock)
            }
        }
    }

    /// Before an entity is mined: off the network with it, or say why not.
    pub(crate) fn rail_detach(&mut self, id: EntityId) -> Result<(), Reject> {
        let Some((class, i)) = self.ents.locate(id) else { return Ok(()) };
        let s = self.ents.info(id).expect("located").surface.idx();
        match class {
            Class::Track => {
                let piece = self.rails.tracks[i].piece;
                self.rails.nets[s].rail.remove_piece(piece).map_err(|_| Reject::Blocked)
            }
            Class::RailSignal => {
                let x = self.rails.signals[i].signal;
                if x.is_some() {
                    self.rails.nets[s].rail.remove_signal(x).expect("a live signal");
                }
                Ok(())
            }
            Class::TrainStop => {
                let x = self.rails.stops[i].stop;
                self.stop_rewired(id, true);
                if x.is_some() {
                    self.rails.nets[s].rail.remove_stop(x).expect("a live stop");
                }
                Ok(())
            }
            Class::Stock => {
                let t = self.rails.stock[i].train;
                let k = self.rails.nets[s].trains[t.idx()].cars.iter().position(|&c| c == id).expect("in its train");
                self.cut_train(s, t, k, k + 1);
                Ok(())
            }
            _ => Ok(()),
        }
    }

    // --- building -------------------------------------------------------------------

    /// The surface's railway, made if it has none.
    pub(crate) fn net_mut(&mut self, s: SurfaceId) -> &mut SurfaceRail {
        while self.rails.nets.len() <= s.idx() {
            let mut rail = Rail::new(self.rail_tuning());
            rail.start_at(self.now + rule::EPOCH);
            self.rails.nets.push(SurfaceRail {
                rail,
                trains: vec![],
                pieces: vec![],
                signals: vec![],
                stops: vec![],
                berths: BTreeMap::new(),
            });
        }
        &mut self.rails.nets[s.idx()]
    }

    fn rail_tuning(&self) -> tr::Tuning {
        let braking = (BP + self.rails.braking).max(0) as u64 * tr::Q16 as u64 / BP as u64;
        tr::Tuning { braking_q16: braking as u32, ..self.protos.rail.tuning() }
    }

    /// Researched braking bonus, basis points, for every train of the world.
    pub(crate) fn set_braking(&mut self, bp: i32) {
        self.rails.braking = bp;
        let t = self.rail_tuning();
        self.rails.nets.iter_mut().for_each(|n| n.rail.set_tuning(t));
    }

    /// The ends of a piece built at `info`, in the world.
    pub(crate) fn track_shape(&self, info: &EntityInfo) -> Option<geom::Shape> {
        let EntityData::Track { kind, elevated } = self.protos.entities[info.proto.idx()].data else { return None };
        let (ends, len) = geom::shape(kind, elevated, info.dir)?;
        Some((ends.map(|e| e.moved(info.pos)), len))
    }

    /// Whether a rail entity may be built by a player here.
    pub(crate) fn rail_check(&mut self, info: &EntityInfo, class: Class) -> Result<(), Reject> {
        match class {
            Class::Track => self.track_fits(info),
            Class::RailSignal => {
                let (p, e) = self.signal_place(info).ok_or(Reject::NoTrack)?;
                match self.rails.nets[info.surface.idx()].rail.has_signal(p, e) {
                    true => Err(Reject::Blocked),
                    false => Ok(()),
                }
            }
            Class::TrainStop => self.stop_place(info).map(|_| ()).ok_or(Reject::NoTrack),
            Class::Stock => {
                // By its joints alone: the margin of a neighbour it is to couple
                // with reaches over it.
                let (part, head) = self.stock_place(info, 0).ok_or(Reject::NoTrack)?;
                let rail = &mut self.rails.nets[info.surface.idx()].rail;
                match rail.is_vacant(head, part.joint_distance) {
                    Ok(true) => Ok(()),
                    _ => Err(Reject::Blocked),
                }
            }
            _ => Ok(()),
        }
    }

    /// Whether a piece of track may lie here, by the rules of track alone.
    pub(crate) fn track_fits(&self, info: &EntityInfo) -> Result<(), Reject> {
        let EntityData::Track { kind, .. } = self.protos.entities[info.proto.idx()].data else { return Err(Reject::NotSupported) };
        let (ends, len) = self.track_shape(info).ok_or(Reject::NotSupported)?;
        if !geom::grid(kind, info.dir).is_some_and(|odd| geom::on_grid(info.pos, odd)) {
            return Err(Reject::NotSupported);
        }
        let [a, b] = ends.map(|e| e.joint());
        let (Some(a), Some(_)) = (a, b) else { return Err(Reject::NotSupported) };
        if let Some(net) = self.rails.nets.get(info.surface.idx()) {
            let same = |p: PieceId| {
                let r = self.piece_row(net, p);
                r.ends == ends || r.ends == [ends[1], ends[0]]
            };
            if net.rail.ends_at(a.joint, a.side).any(|(p, _)| same(p)) {
                return Err(Reject::Blocked);
            }
        }
        if self.meets_a_ramp(info.surface, &ends, len) {
            return Err(Reject::Blocked);
        }
        let on_ground = ends.iter().any(|e| e.layer == 0);
        if on_ground && self.bed_is_taken(info.surface, &ends, len) {
            return Err(Reject::Blocked);
        }
        Ok(())
    }

    /// Whether a new piece would run into the bank of a ramp, or is a ramp and would stand on other track.
    fn meets_a_ramp(&self, s: SurfaceId, ends: &[RailEnd; 2], len: u32) -> bool {
        self.tracks_near(s, extent(ends).grown(3)).into_iter().any(|e| {
            let (_, i) = self.ents.locate(e).expect("live track");
            let t = &self.rails.tracks[i];
            is_ramp(ends) && runs_into(&t.ends, t.len, ends) || is_ramp(&t.ends) && runs_into(ends, len, &t.ends)
        })
    }

    /// Whether a machine stands where a new piece would lie. A gate may.
    fn bed_is_taken(&self, s: SurfaceId, ends: &[RailEnd; 2], len: u32) -> bool {
        let mut last = EntityId::NONE;
        extent(ends).grown(2).tiles().any(|(x, y)| {
            let e = self.surfaces[s.idx()].at(x, y);
            if e.is_none() || e == last || self.is_gate(e) {
                return false;
            }
            last = e;
            self.ents.info(e).is_some_and(|i| bed_meets(ends, len, self.rect(i)))
        })
    }

    /// Whether a machine on these tiles would stand on track or in the bank of a ramp.
    pub(crate) fn on_track(&self, s: SurfaceId, r: TileRect) -> bool {
        self.rails.nets.get(s.idx()).is_some() && self.tracks_near(s, r.grown(2)).into_iter().any(|e| {
            let (_, i) = self.ents.locate(e).expect("live track");
            let t = &self.rails.tracks[i];
            t.ends.iter().any(|e| e.layer == 0) && bed_meets(&t.ends, t.len, r)
        })
    }

    fn piece_row(&self, net: &SurfaceRail, p: PieceId) -> &TrackRow {
        let (_, i) = self.ents.locate(net.pieces[p.idx()]).expect("live track");
        &self.rails.tracks[i]
    }

    fn any_tile_under(&self, ends: &[RailEnd; 2], len: u32, mut f: impl FnMut(i32, i32) -> bool) -> bool {
        (0..=len / 64).any(|i| {
            let at = point_on(ends, len, i * 64);
            at.height == 0 && {
                let (x, y) = at.pos.tile();
                let near = |x: i32, y: i32| {
                    let c = Pos::new(x * FX + FX / 2, y * FX + FX / 2);
                    far(c, at.pos) < (rule::TRACK_HALF_WIDTH as i64).pow(2)
                };
                (y - 1..=y + 1).any(|y| (x - 1..=x + 1).any(|x| near(x, y) && f(x, y)))
            }
        })
    }

    /// Track that overlaps some chunk a rectangle touches.
    pub(crate) fn tracks_near(&self, s: SurfaceId, r: TileRect) -> Vec<EntityId> {
        let Some(surface) = self.surface(s) else { return vec![] };
        let chunks = r.chunks().filter_map(|(x, y)| surface.chunk(x, y));
        let is_track = |e: &EntityId| matches!(self.ents.locate(*e), Some((Class::Track, _)));
        let mut v: Vec<_> = chunks.flat_map(|c| c.overlay.iter().copied()).filter(is_track).collect();
        v.sort_unstable();
        v.dedup();
        v
    }

    /// Whether track on the ground runs over a tile of `r`.
    pub(crate) fn track_in(&self, s: SurfaceId, r: TileRect) -> bool {
        if self.rails.nets.get(s.idx()).is_none() {
            return false;
        }
        // Curves reach at most two tiles out of their footprint.
        self.tracks_near(s, r.grown(2)).into_iter().any(|e| {
            let (_, i) = self.ents.locate(e).expect("live track");
            let t = &self.rails.tracks[i];
            self.any_tile_under(&t.ends, t.len, |x, y| r.contains(x, y))
        })
    }

    // --- combat ---
    /// Pieces on the ground that run over a tile of `r`.
    pub(crate) fn pieces_over(&self, s: SurfaceId, r: TileRect) -> Vec<PieceId> {
        let tracks = self.tracks_near(s, r.grown(2)).into_iter().map(|e| {
            let (_, i) = self.ents.locate(e).expect("live track");
            &self.rails.tracks[i]
        });
        let over = tracks.filter(|t| t.piece.is_some() && self.any_tile_under(&t.ends, t.len, |x, y| r.contains(x, y)));
        over.map(|t| t.piece).collect()
    }
    fn is_gate(&self, e: EntityId) -> bool {
        matches!(self.ents.locate(e), Some((Class::Gate, _)))
    }

    /// The piece end a signal belongs to: what trains it is for leave by.
    fn signal_place(&self, info: &EntityInfo) -> Option<(PieceId, u8)> {
        let (spots, way) = geom::signal_joints(info.dir);
        let rail = &self.rails.nets.get(info.surface.idx())?.rail;
        let find = |d: Pos, layer: u8| {
            let pos = Pos::new(info.pos.x + d.x, info.pos.y + d.y);
            let j = RailEnd { pos, dir: way, layer }.joint()?;
            rail.ends_at(j.joint, j.side).next()
        };
        (0..2).find_map(|layer| spots.iter().flatten().find_map(|&d| find(d, layer)))
    }

    fn stop_place(&self, info: &EntityInfo) -> Option<(PieceId, u8)> {
        if !info.dir.is_cardinal() {
            return None;
        }
        let d = geom::stop_joint(info.dir);
        let rail = &self.rails.nets.get(info.surface.idx())?.rail;
        (0..2).find_map(|layer| {
            let j = RailEnd { pos: Pos::new(info.pos.x + d.x, info.pos.y + d.y), dir: info.dir, layer }.joint()?;
            // It stands beside one straight piece, not at a curve.
            rail.ends_at(j.joint, j.side).find(|&(p, _)| rail.piece_length(p) == 2 * FX as u32)
        })
    }

    pub(crate) fn carriage_from(&self, info: &EntityInfo, forward: bool) -> Option<Carriage> {
        let p = self.protos.entities[info.proto.idx()].stock()?;
        // Rated kilowatts over 60 is a thousandth of the joules per tick.
        let pull = (p.usage as u128 * tr::Q16 as u128 / 1_000_000_000).min(u32::MAX as u128) as u32;
        Some(Carriage {
            joint_distance: p.joint_distance,
            connection_distance: p.connection_distance,
            overhang: rule::OVERHANG,
            weight: p.weight,
            friction_q16: p.friction_q16,
            braking_q16: p.braking_q16,
            air_q16: p.air_q16,
            max_speed: p.max_speed,
            loco: (p.kind == stock::ENGINE).then_some(Loco { traction_q16: pull, faces_front: forward, fuel: Fuel::NONE }),
        })
    }

    /// Nearest point of track to where a carriage is put, facing as it does.
    pub(crate) fn nearest_track(&self, info: &EntityInfo) -> Option<TrackPos> {
        let (x, y) = info.pos.tile();
        let mut best: Option<(i64, PieceId, u32, u16)> = None;
        for e in self.tracks_near(info.surface, TileRect { x0: x, y0: y, w: 1, h: 1 }.grown(5)) {
            let (_, i) = self.ents.locate(e).expect("live track");
            let t = &self.rails.tracks[i];
            for k in 0..=t.len / 8 {
                let at = point_on(&t.ends, t.len, k * 8);
                let key = (far(at.pos, info.pos), t.piece);
                if best.is_none_or(|b| key < (b.0, b.1)) {
                    best = Some((key.0, t.piece, k * 8, at.heading));
                }
            }
        }
        let (d, piece, offset, heading) = best?;
        if d > (rule::SNAP as i64).pow(2) {
            return None;
        }
        let with = (((info.dir.0 as u16) << 12).wrapping_sub(heading) as i16).unsigned_abs() <= 1 << 14;
        let len = self.rails.nets[info.surface.idx()].rail.piece_length(piece);
        Some(TrackPos { piece, dir: !with as u8, offset: if with { offset } else { len - offset } })
    }

    /// `d` further along the track, straight on at junctions as far as listed
    /// first. `None` past the end.
    fn along(&self, s: usize, mut p: TrackPos, d: u32) -> Option<TrackPos> {
        let net = &self.rails.nets[s];
        p.offset += d;
        loop {
            let r = self.piece_row(net, p.piece);
            if p.offset <= r.len {
                return Some(p);
            }
            let j = r.ends[p.dir as usize ^ 1].joint()?;
            let (next, e) = net.rail.ends_at(j.joint, j.side ^ 1).next()?;
            p = TrackPos { piece: next, dir: e, offset: p.offset - r.len };
        }
    }

    fn stock_place(&self, info: &EntityInfo, overhang: u32) -> Option<(Carriage, TrackPos)> {
        self.rails.nets.get(info.surface.idx())?;
        let part = Carriage { overhang, ..self.carriage_from(info, true)? };
        let head = self.along(info.surface.idx(), self.nearest_track(info)?, part.joint_distance / 2 + part.overhang)?;
        Some((part, head))
    }

    /// Put a new entity on its network. One that has no place stays off it.
    pub(crate) fn connect_rail(&mut self, id: EntityId, class: Class) {
        let info = *self.ents.info(id).expect("just placed");
        match class {
            Class::Track => {
                if let Some((ends, len)) = self.track_shape(&info) {
                    self.lay_track(id, ends, len);
                    self.cross_neighbours(id, false);
                }
            }
            Class::RailSignal => {
                if let Some((p, e)) = self.signal_place(&info) {
                    self.bind_signal(id, p, e);
                }
            }
            Class::TrainStop => {
                if let Some((p, e)) = self.stop_place(&info) {
                    self.bind_stop(id, p, e);
                }
            }
            _ => {
                let Some((part, head)) = self.stock_place(&info, rule::OVERHANG) else { return };
                let alone = Consist {
                    cars: vec![id],
                    parts: vec![part],
                    head,
                    tail: head,
                    pieces: vec![head.piece],
                    schedule: Schedule::default(),
                    record: 0,
                    manual: true,
                };
                if let Some(t) = self.lay_train(info.surface.idx(), &alone) {
                    self.couple_near(info.surface.idx(), t);
                }
            }
        }
    }

    pub(crate) fn lay_track(&mut self, id: EntityId, ends: [RailEnd; 2], len: u32) -> bool {
        let (_, i) = self.ents.locate(id).expect("just placed");
        let surface = self.ents.info(id).expect("just placed").surface;
        let [Some(a), Some(b)] = ends.map(|e| e.joint()) else { return false };
        let net = self.net_mut(surface);
        let Ok(piece) = net.rail.add_piece(len, [a, b]) else { return false };
        set_at(&mut net.pieces, piece.idx(), id, EntityId::NONE);
        self.rails.tracks[i] = TrackRow { id, piece, ends, len };
        // A stop whose track was taken away gets it back with this piece.
        for k in 0..self.rails.stops.len() {
            let r = &self.rails.stops[k];
            let (stop, info) = (r.stop, *self.ents.info(r.id).expect("row without entity"));
            let lost = |w: &World| {
                stop.is_none() || w.rails.nets[surface.idx()].rail.stop_spec(stop).is_none_or(|s| s.at.piece.is_none())
            };
            if info.surface == surface && lost(self) {
                if let Some((p, e)) = self.stop_place(&info).filter(|x| x.0 == piece) {
                    if stop.is_some() {
                        self.rails.nets[surface.idx()].rail.remove_stop(stop).expect("a live stop");
                    }
                    self.bind_stop(self.rails.stops[k].id, p, e);
                }
            }
        }
        true
    }

    pub(crate) fn bind_signal(&mut self, id: EntityId, p: PieceId, end: u8) -> bool {
        let (_, i) = self.ents.locate(id).expect("just placed");
        let info = *self.ents.info(id).expect("just placed");
        let EntityData::RailSignal { chain } = self.protos.entities[info.proto.idx()].data else { return false };
        let net = self.net_mut(info.surface);
        let kind = if chain { tr::SignalKind::Chain } else { tr::SignalKind::Normal };
        let Ok(signal) = net.rail.add_signal(p, end, kind) else { return false };
        set_at(&mut net.signals, signal.idx(), id, EntityId::NONE);
        self.rails.signals[i].signal = signal;
        self.rail_run(id, self.circuit_enabled(id));
        true
    }

    /// Trains stop where they leave `p` through `end`.
    pub(crate) fn bind_stop(&mut self, id: EntityId, p: PieceId, end: u8) -> bool {
        let (_, i) = self.ents.locate(id).expect("just placed");
        let surface = self.ents.info(id).expect("just placed").surface;
        let r = &self.rails.stops[i];
        let (name, limit, priority, enabled) = (NameId(r.name), r.limit, r.priority, r.enabled);
        let net = self.net_mut(surface);
        let at = TrackPos { piece: p, dir: end ^ 1, offset: net.rail.piece_length(p) };
        let Ok(stop) = net.rail.add_stop(tr::StopSpec { at, name, limit, priority, enabled }) else { return false };
        set_at(&mut net.stops, stop.idx(), id, EntityId::NONE);
        self.rails.stops[i].stop = stop;
        self.rail_run(id, self.circuit_enabled(id));
        true
    }

    // --- crossings --------------------------------------------------------------------

    /// Only true crossings join blocks. The game also lists track that merely
    /// comes close, but over a whole real layout both rules give the same blocks
    /// and signal states.
    ///
    /// Declare the pieces that cross this one at grade; with `later`, only
    /// those with a higher id.
    pub(crate) fn cross_neighbours(&mut self, id: EntityId, later: bool) -> u32 {
        let info = *self.ents.info(id).expect("live track");
        let (_, i) = self.ents.locate(id).expect("live track");
        let me = self.rails.tracks[i];
        let (x, y) = info.pos.tile();
        let mut n = 0;
        for e in self.tracks_near(info.surface, TileRect { x0: x, y0: y, w: 1, h: 1 }.grown(6)) {
            let (_, k) = self.ents.locate(e).expect("live track");
            let o = self.rails.tracks[k];
            if e == id || (later && e < id) || o.piece.is_none() || !crosses(&me, &o) {
                continue;
            }
            n += 1;
            self.rails.nets[info.surface.idx()].rail.add_crossing(me.piece, o.piece).expect("two live pieces");
        }
        n
    }

    // --- making up trains ----------------------------------------------------------------

    fn exit_into(&self, s: usize, p: PieceId, next: PieceId, next_dir: u8) -> Option<u8> {
        let net = &self.rails.nets[s];
        let j = self.piece_row(net, next).ends[next_dir as usize].joint()?;
        net.rail.ends_at(j.joint, j.side ^ 1).find(|x| x.0 == p).map(|x| x.1 ^ 1)
    }

    /// A train end must be a little way into its piece.
    fn settle_end(&self, s: usize, mut at: TrackPos, pieces: &[PieceId]) -> TrackPos {
        if at.offset == 0 {
            if let Some(&p) = pieces.iter().find(|&&p| p != at.piece) {
                if let Some(dir) = self.exit_into(s, p, at.piece, at.dir) {
                    at = TrackPos { piece: p, dir, offset: self.piece_row(&self.rails.nets[s], p).len };
                }
            }
        }
        at
    }

    /// Take a train off the track, its fuel accounts closed.
    fn lift_train(&mut self, s: usize, t: TrainId) -> Consist {
        self.unberth(s, t);
        self.train_unlisten(s, t);
        self.refuel(s, t);
        let rail = &self.rails.nets[s].rail;
        let mut pieces = vec![];
        rail.train_pieces(t, &mut pieces);
        if rail.is_reversed(t) {
            pieces.reverse();
        }
        let head = rail.train_point(t, 0).expect("a live train");
        let back = rail.train_point(t, rail.train_length(t)).expect("a live train");
        let len = rail.piece_length(back.piece);
        let tail = TrackPos { piece: back.piece, dir: back.dir ^ 1, offset: len - back.offset };
        let (schedule, record) = rail.schedule(t).map(|(s, r)| (s.clone(), r)).expect("a live train");
        let (parts, manual) = (rail.carriages(t).to_vec(), rail.is_manual(t));
        let head = self.settle_end(s, head, &pieces);
        let backwards: Vec<_> = pieces.iter().rev().copied().collect();
        let tail = self.settle_end(s, tail, &backwards);
        self.rails.nets[s].rail.remove_train(t).expect("a live train");
        let cars = std::mem::take(&mut self.rails.nets[s].trains[t.idx()].cars);
        Consist { cars, parts, head, tail, pieces, schedule, record, manual }
    }

    fn turned_round(&self, mut c: Consist) -> Consist {
        c.cars.reverse();
        c.parts.reverse();
        c.pieces.reverse();
        std::mem::swap(&mut c.head, &mut c.tail);
        c.parts.iter_mut().filter_map(|p| p.loco.as_mut()).for_each(|l| l.faces_front ^= true);
        c
    }

    fn lay_train(&mut self, s: usize, c: &Consist) -> Option<TrainId> {
        let from = c.pieces.iter().position(|&p| p == c.head.piece).map_or(0, |i| i + 1);
        let rail = &mut self.rails.nets[s].rail;
        let t = rail.add_train(&c.parts, c.head, &c.pieces[from.min(c.pieces.len())..]).ok()?;
        rail.set_schedule(t, c.schedule.clone(), c.record).expect("as it was");
        rail.set_manual(t, c.manual).expect("a live train");
        let trains = &mut self.rails.nets[s].trains;
        while trains.len() <= t.idx() {
            trains.push(TrainRow::default());
        }
        trains[t.idx()] = TrainRow { cars: c.cars.clone(), ..Default::default() };
        for (&id, p) in c.cars.iter().zip(&c.parts) {
            let i = self.stock_row(id).expect("a carriage");
            let r = &mut self.rails.stock[i];
            (r.train, r.since) = (t, 0);
            if let Some(l) = p.loco {
                r.forward = l.faces_front;
            }
        }
        self.refuel(s, t);
        if c.manual && rule::SERVE_MANUAL {
            self.berth(s, t);
        }
        Some(t)
    }

    /// Take carriages `from..to` out of a train; what is left before and behind
    /// them are trains of their own. With `from == to` it is only parted.
    fn cut_train(&mut self, s: usize, t: TrainId, from: usize, to: usize) {
        let rail = &self.rails.nets[s].rail;
        let parts = rail.carriages(t).to_vec();
        let second = (to < parts.len()).then(|| {
            let d = joint_offset(&parts, to) - parts[to].overhang;
            rail.train_point(t, d).expect("a live train")
        });
        let whole = self.lift_train(s, t);
        if from > 0 {
            let front = Consist { cars: whole.cars[..from].to_vec(), parts: whole.parts[..from].to_vec(), ..whole.clone() };
            self.lay_train(s, &front);
        }
        if let Some(head) = second {
            let head = self.settle_end(s, head, {
                let i = whole.pieces.iter().position(|&p| p == head.piece).unwrap_or(0);
                &whole.pieces[i..]
            });
            let back = Consist { cars: whole.cars[to..].to_vec(), parts: whole.parts[to..].to_vec(), head, ..whole };
            self.lay_train(s, &back);
        }
    }

    /// Outer joint of a train's front or back.
    fn outer_joint(&self, s: usize, t: TrainId, back: bool) -> Option<Spot> {
        let rail = &self.rails.nets[s].rail;
        let parts = rail.carriages(t);
        let d = if back { rail.train_length(t) - parts.last()?.overhang } else { parts.first()?.overhang };
        self.track_spot(s, rail.train_point(t, d)?)
    }

    /// Couple a train at rest with those at rest that touch its ends.
    fn couple_near(&mut self, s: usize, t: TrainId) -> bool {
        let mut t = t;
        let mut any = false;
        // One at each end.
        for _ in 0..2 {
            let rail = &self.rails.nets[s].rail;
            let mut best: Option<(i64, TrainId, bool, bool)> = None;
            for o in rail.train_ids().filter(|&o| o != t && rail.train_speed(o) == 0) {
                for (ob, mb) in [(true, false), (true, true), (false, false), (false, true)] {
                    let (Some(a), Some(b)) = (self.outer_joint(s, o, ob), self.outer_joint(s, t, mb)) else { continue };
                    let gap = |t: TrainId, back: bool| {
                        let p = rail.carriages(t);
                        p[if back { p.len() - 1 } else { 0 }].connection_distance as i64
                    };
                    let want = (gap(o, ob) + gap(t, mb)) / 2;
                    let off = (far(a.pos, b.pos).isqrt() - want).abs();
                    if a.height == b.height && off <= rule::COUPLE as i64 && best.is_none_or(|b| (off, o) < (b.0, b.1)) {
                        best = Some((off, o, ob, mb));
                    }
                }
            }
            let Some((_, o, o_back, my_back)) = best else { break };
            // The standing train keeps its place, order and orders.
            let (a, b) = (self.lift_train(s, o), self.lift_train(s, t));
            let (first, last) = (if o_back { a.clone() } else { self.turned_round(a.clone()) }, if my_back { self.turned_round(b.clone()) } else { b.clone() });
            let mut pieces = first.pieces.clone();
            // They overlap by their overhangs.
            let shared = last.pieces.iter().take_while(|p| pieces.contains(p)).count();
            pieces.extend(&last.pieces[shared..]);
            let whole = Consist {
                cars: [first.cars.clone(), last.cars].concat(),
                parts: [first.parts.clone(), last.parts].concat(),
                pieces,
                ..first
            };
            match self.lay_train(s, &whole) {
                Some(n) => (t, any) = (n, true),
                None => {
                    // No room for the fit: as they were.
                    self.lay_train(s, &a);
                    self.lay_train(s, &b);
                    break;
                }
            }
        }
        any
    }

    // --- actions ------------------------------------------------------------------------

    pub(crate) fn train_of(&self, id: EntityId) -> Option<(usize, TrainId)> {
        let c = &self.rails.stock[self.stock_row(id)?];
        c.train.is_some().then_some((c.surface.idx(), c.train))
    }

    pub(crate) fn rail_action(&mut self, kind: ActionKind) -> Result<(), Reject> {
        let train = |w: &World, e: EntityId| {
            w.ents.locate(e).ok_or(Reject::NoSuchEntity)?;
            w.train_of(e).ok_or(Reject::NotSupported)
        };
        match kind {
            ActionKind::SetStop { entity, name, limit, priority, enabled } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                if !self.stop_set(entity, &name, limit, priority, enabled) {
                    return Err(Reject::NotSupported);
                }
                self.changed(entity);
            }
            ActionKind::SetSchedule { entity, schedule, current } => {
                let (s, t) = train(self, entity)?;
                self.schedule_set(s, t, &schedule, current)?;
                self.changed(entity);
            }
            ActionKind::SetTrainManual { entity, manual } => {
                let (s, t) = train(self, entity)?;
                self.manual_set(s, t, manual);
                self.changed(entity);
            }
            ActionKind::SendTrain { entity, record } => {
                let (s, t) = train(self, entity)?;
                self.rails.nets[s].rail.go_to(t, record).map_err(|_| Reject::NotSupported)?;
                self.changed(entity);
            }
            ActionKind::PartTrain { entity } => {
                let (s, t) = train(self, entity)?;
                let cars = &self.rails.nets[s].trains[t.idx()].cars;
                let k = cars.iter().position(|&c| c == entity).expect("in its train") + 1;
                if k == cars.len() || self.rails.nets[s].rail.train_speed(t) != 0 {
                    return Err(Reject::NotSupported);
                }
                self.cut_train(s, t, k, k);
                self.changed(entity);
            }
            ActionKind::JoinTrain { entity } => {
                let (s, t) = train(self, entity)?;
                if self.rails.nets[s].rail.train_speed(t) != 0 || !self.couple_near(s, t) {
                    return Err(Reject::NotSupported);
                }
                self.changed(entity);
            }
            ActionKind::SetColour { entity, colour } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                if !self.set_colour(entity, colour) {
                    return Err(Reject::NotSupported);
                }
                self.changed(entity);
            }
            _ => return Err(Reject::NotSupported),
        }
        Ok(())
    }

    /// Paint a stop or a carriage. False for anything else.
    fn set_colour(&mut self, id: EntityId, colour: u32) -> bool {
        let row = match self.ents.locate(id) {
            Some((Class::TrainStop, i)) => &mut self.rails.stops[i].colour,
            Some((Class::Stock, i)) => &mut self.rails.stock[i].colour,
            _ => return false,
        };
        *row = if colour > 0xFF_FFFF { NO_COLOUR } else { colour };
        true
    }

    pub(crate) fn stop_set(&mut self, id: EntityId, name: &str, limit: u32, priority: u8, enabled: bool) -> bool {
        let Some((Class::TrainStop, i)) = self.ents.locate(id) else { return false };
        let s = self.ents.info(id).expect("located").surface.idx();
        let name = self.rails.name(name);
        let r = &mut self.rails.stops[i];
        (r.name, r.limit, r.priority, r.enabled) = (name.0, limit, priority, enabled);
        let stop = r.stop;
        let enabled = enabled && self.circuit_enabled(id);
        if stop.is_some() {
            let rail = &mut self.rails.nets[s].rail;
            let set = [
                rail.set_stop_limit(stop, limit),
                rail.set_stop_priority(stop, priority),
                rail.set_stop_enabled(stop, enabled),
                rail.rename_stop(stop, name),
            ];
            debug_assert!(set.iter().all(Result::is_ok));
        }
        true
    }

    pub(crate) fn schedule_set(&mut self, s: usize, t: TrainId, schedule: &crate::rail_sched::TrainSchedule, current: u32) -> Result<(), Reject> {
        let all = schedule.records.iter().chain(schedule.interrupts.iter().flat_map(|i| &i.targets)).flat_map(|r| &r.wait);
        for w in all.chain(schedule.interrupts.iter().flat_map(|i| &i.when)) {
            if let crate::rail_sched::WaitCond::Circuit { when } = &w.cond {
                if !crate::rail_links::condition_signals(when).iter().all(|x| self.protos.signals.is_known(*x)) {
                    return Err(Reject::BadPrototype);
                }
            }
        }
        let World { rails, ents, .. } = self;
        let tracks: BTreeMap<EntityId, PieceId> = schedule_rails(schedule)
            .filter_map(|e| match ents.locate(e)? {
                (Class::Track, i) if ents.info(e)?.surface.idx() == s => Some((e, rails.tracks[i].piece)),
                _ => None,
            })
            .collect();
        let sched = rails.intern(schedule, |e| tracks.get(&e).copied()).ok_or(Reject::NotSupported)?;
        rails.nets[s].rail.set_schedule(t, sched, current).map_err(|_| Reject::NotSupported)?;
        self.train_listen(s, t);
        Ok(())
    }

    pub(crate) fn manual_set(&mut self, s: usize, t: TrainId, manual: bool) {
        let rail = &mut self.rails.nets[s].rail;
        rail.set_manual(t, manual).expect("a live train");
        if manual {
            if rule::SERVE_MANUAL && rail.train_state(t) == Some(TrainState::Manual) {
                self.berth(s, t);
            }
        } else if !rail.is_standing(t) {
            self.unberth(s, t);
        }
    }
}

fn schedule_rails(s: &crate::rail_sched::TrainSchedule) -> impl Iterator<Item = EntityId> + '_ {
    let more = s.interrupts.iter().flat_map(|i| &i.targets);
    s.records.iter().chain(more).map(|r| r.rail).filter(|e| e.is_some())
}

/// The middle of a carriage from its two joints.
pub(crate) fn between(front: &Spot, back: &Spot) -> Spot {
    let mid = |a: i32, b: i32| a + (b - a) / 2;
    let (a, b) = (front.pos, back.pos);
    Spot {
        pos: Pos::new(mid(a.x, b.x), mid(a.y, b.y)),
        heading: crate::inserter::polar(Pos::new(a.x - b.x, a.y - b.y)).0,
        height: ((front.height as u32 + back.height as u32) / 2) as u16,
    }
}

/// Tiles that may touch a carriage standing with its middle at `at`.
fn around(at: Pos, half: i32) -> TileRect {
    let (x, y) = at.tile();
    TileRect { x0: x, y0: y, w: 1, h: 1 }.grown((half + rule::HALF_WIDTH) / FX + 1)
}

/// Tiles whose centre is under a carriage.
fn body_tiles(at: &Spot, half: i32) -> impl Iterator<Item = (i32, i32)> {
    let (sin, cos) = direction(at.heading);
    let pos = at.pos;
    around(pos, half).tiles().filter(move |&(x, y)| {
        let (dx, dy) = ((x * FX + FX / 2 - pos.x) as f64, (y * FX + FX / 2 - pos.y) as f64);
        let (along, across) = (nearest(dx * sin - dy * cos), nearest(dx * cos + dy * sin));
        along.abs() < half && across.abs() < rule::HALF_WIDTH
    })
}

/// Sine and cosine of a heading by a series; the same on every machine.
fn direction(h: u16) -> (f64, f64) {
    // Within a quarter turn either side of a multiple of one.
    let quarter = (h.wrapping_add(1 << 13)) >> 14;
    let a = (h.wrapping_sub(quarter << 14) as i16) as f64 / 65536.0 * std::f64::consts::TAU;
    let q = a * a;
    let sin = a * (1.0 - q / 6.0 * (1.0 - q / 20.0 * (1.0 - q / 42.0)));
    let cos = 1.0 - q / 2.0 * (1.0 - q / 12.0 * (1.0 - q / 30.0 * (1.0 - q / 56.0)));
    match quarter {
        0 => (sin, cos),
        1 => (cos, -sin),
        2 => (-sin, -cos),
        _ => (-cos, sin),
    }
}

/// Whether two pieces that do not meet cross on one level.
fn crosses(a: &TrackRow, b: &TrackRow) -> bool {
    let meet = a.ends.iter().any(|e| b.ends.iter().any(|f| e.pos == f.pos && e.layer == f.layer && (e.dir.0 ^ f.dir.0) & 7 == 0));
    let level = |t: &TrackRow, l: u8| t.ends.iter().any(|e| e.layer == l);
    if meet || !(0..2).any(|l| level(a, l) && level(b, l)) {
        return false;
    }
    const N: u32 = 8;
    let line = |t: &TrackRow, i: u32| point_on(&t.ends, t.len, t.len * i / N).pos;
    let side = |p: Pos, q: Pos, r: Pos| {
        ((q.x - p.x) as i64 * (r.y - p.y) as i64 - (q.y - p.y) as i64 * (r.x - p.x) as i64).signum()
    };
    (0..N).any(|i| {
        let (p, q) = (line(a, i), line(a, i + 1));
        (0..N).any(|k| {
            let (r, s) = (line(b, k), line(b, k + 1));
            side(p, q, r) * side(p, q, s) <= 0 && side(r, s, p) * side(r, s, q) <= 0 && {
                // On one line they only touch if their spans do.
                let span = |a: i32, b: i32, c: i32, d: i32| a.min(b) <= c.max(d) && c.min(d) <= a.max(b);
                span(p.x, q.x, r.x, s.x) && span(p.y, q.y, r.y, s.y)
            }
        })
    })
}

fn is_ramp(ends: &[RailEnd; 2]) -> bool {
    ends[0].layer != ends[1].layer
}

/// The tiles between both ends.
fn extent(ends: &[RailEnd; 2]) -> TileRect {
    let [a, b] = ends.map(|e| e.pos);
    let ((x0, y0), (x1, y1)) = (Pos::new(a.x.min(b.x), a.y.min(b.y)).tile(), Pos::new(a.x.max(b.x), a.y.max(b.y)).tile());
    TileRect { x0, y0, w: x1 - x0 + 1, h: y1 - y0 + 1 }
}

/// Whether the bed of a piece touches the bank of a ramp.
fn runs_into(ends: &[RailEnd; 2], len: u32, ramp: &[RailEnd; 2]) -> bool {
    let [p, q] = ramp.map(|e| e.pos);
    // A ramp climbs along an axis.
    let (w, h) = if p.x == q.x { (rule::RAMP_SIDE, rule::RAMP_LONG) } else { (rule::RAMP_LONG, rule::RAMP_SIDE) };
    bed_in(ends, len, (p.x + q.x, p.y + q.y), (2 * w, 2 * h))
}

/// Whether the bed of a piece touches a machine on these tiles.
fn bed_meets(ends: &[RailEnd; 2], len: u32, r: TileRect) -> bool {
    bed_in(ends, len, ((2 * r.x0 + r.w) * FX, (2 * r.y0 + r.h) * FX), (r.w * FX - 2 * rule::BESIDE, r.h * FX - 2 * rule::BESIDE))
}

/// Whether some of the bed of a piece, cut off square at its ends, lies in a box, given by twice its middle and by its size.
fn bed_in(ends: &[RailEnd; 2], len: u32, twice: (i32, i32), size: (i32, i32)) -> bool {
    let inside = |x: i32, y: i32| (2 * x - twice.0).abs() < size.0 && (2 * y - twice.1).abs() < size.1;
    let wide: &[i32] = if is_ramp(ends) { &[rule::RAMP_SIDE, 256, 100, 0] } else { &[rule::BED, 90, 0] };
    let steps = len.div_ceil(32).max(1);
    let at = |i: u32| point_on(ends, len, i * len / steps).pos;
    (0..=steps).any(|i| {
        let (here, from, to) = (at(i), at(i.saturating_sub(1)), at((i + 1).min(steps)));
        let (dx, dy) = ((to.x - from.x) as i64, (to.y - from.y) as i64);
        let l = ((dx * dx + dy * dy) as u64).isqrt().max(1) as i64;
        wide.iter().any(|&w| {
            let (ax, ay) = ((-dy * w as i64 / l) as i32, (dx * w as i64 / l) as i32);
            inside(here.x + ax, here.y + ay) || inside(here.x - ax, here.y - ay)
        })
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn headings_become_vectors() {
        for h in (0..65536u32).step_by(97) {
            let (sin, cos) = direction(h as u16);
            let a = h as f64 / 65536.0 * std::f64::consts::TAU;
            assert!((sin - a.sin()).abs() < 1e-3 && (cos - a.cos()).abs() < 1e-3, "{h}");
        }
    }

    #[test]
    fn a_carriage_covers_two_by_six_tiles() {
        let at = |x, y, heading| Spot { pos: Pos::new(x, y), heading, height: 0 };
        assert_eq!(body_tiles(&at(256, 0, 0), 768).count(), 12);
        assert_eq!(body_tiles(&at(256, 0, 16384), 768).count(), 12);
        assert!(body_tiles(&at(256, 0, 0), 768).all(|(x, y)| (0..2).contains(&x) && (-3..3).contains(&y)));
    }
}

// Roles of a carriage's inventories, see `World::inventory_of`.
pub(crate) fn stock_inventory(c: &StockRow, r: u8) -> InvId {
    match (r, c.kind) {
        (role::FUEL, stock::ENGINE) => c.main,
        (role::BURNT, stock::ENGINE) => c.burnt,
        (role::MAIN, stock::CARGO | stock::ARTILLERY) => c.main,
        _ => InvId::NONE,
    }
}
