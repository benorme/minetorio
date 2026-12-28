//! `WorldBuilder` methods for railways. Order: all track, then crossings,
//! signals and stops, then trains, then what is in them.

use crate::action::Reject;
use crate::build::WorldBuilder;
use crate::entity::{Class, EntityInfo};
use crate::proto::*;
use crate::rail::{rule, TrainRow};
use crate::rail_geom::Shape;
use crate::rail_sched::TrainSchedule;
use tp_base::*;
use tp_rail::{Carriage, PieceId, TrackPos, TrainId};

#[derive(Clone, Debug)]
pub struct StopSetup {
    pub name: String,
    /// `u32::MAX` for none.
    pub limit: u32,
    pub priority: u8,
    pub enabled: bool,
}

/// The end of a piece of track that a signal guards.
#[derive(Clone, Copy, Debug)]
pub struct Guard {
    pub rail: EntityId,
    /// 0 front, 1 back.
    pub end: u8,
    /// For trains leaving the piece by that end; else for those entering it.
    pub leaving: bool,
}

#[derive(Clone, Copy, Debug)]
pub struct CarSetup {
    /// `pos` is the middle of the carriage; `dir` is not used.
    pub info: EntityInfo,
    /// Its own front points towards the first carriage.
    pub forward: bool,
}

#[derive(Clone, Debug, Default)]
pub struct TrainSetup {
    /// Front to back.
    pub cars: Vec<CarSetup>,
    /// The leading joint of the first carriage: a piece and the distance from
    /// its front end. Without it the carriages' positions decide.
    pub joint: Option<(EntityId, u32)>,
    /// The track under the train, head to tail. May be empty; the way under the
    /// carriages is then found.
    pub rails: Vec<EntityId>,
    pub schedule: TrainSchedule,
    pub current: u32,
    pub manual: bool,
    /// Tiles per tick; negative towards the last carriage.
    pub speed: f64,
    /// The stop it stands at, ticks since it arrived, and since cargo moved.
    pub at_stop: Option<(EntityId, u64, u64)>,
    /// Its wait there is over; it only finds no way on, and its wagons are closed.
    pub through: bool,
    /// The stop it has a place at while on its way.
    pub bound_for: Option<EntityId>,
}

/// What is left to do for a train once its fuel is in.
pub(crate) struct Restore {
    surface: usize,
    train: TrainId,
    speed: f64,
    at_stop: Option<(EntityId, u64, u64)>,
    through: bool,
    bound_for: Option<EntityId>,
}

/// How far off the found track a carriage may lie, squared units.
const OFF_TRACK: i64 = 256 * 256;

impl WorldBuilder {
    /// A piece of track. With `shape` its ends (in the world, front first) and
    /// length are taken as given and no table is consulted; crossings are then
    /// declared with `crossing` or `find_crossings`.
    pub fn track(&mut self, info: EntityInfo, shape: Option<Shape>) -> Result<EntityId, Reject> {
        let Some((ends, len)) = shape else { return self.entity(info) };
        let id = self.rail_entity(info, Class::Track)?;
        // Up where rounding made it shorter than a straight line.
        let (dx, dy) = ((ends[0].pos.x - ends[1].pos.x) as i64, (ends[0].pos.y - ends[1].pos.y) as i64);
        let d = dx * dx + dy * dy;
        let chord = d.isqrt() + (d.isqrt() * d.isqrt() < d) as i64;
        match self.w.lay_track(id, ends, len.max(chord as u32)) {
            true => Ok(id),
            false => Err(Reject::NotSupported),
        }
    }

    pub fn crossing(&mut self, a: EntityId, b: EntityId) {
        let find = |e| self.w.ents.info(e).and_then(|i| Some((i.surface, self.piece(i.surface, e)?)));
        let ok = match (find(a), find(b)) {
            (Some((s, a)), Some((t, b))) if s == t => self.w.rails.nets[s.idx()].rail.add_crossing(a, b).is_ok(),
            _ => false,
        };
        self.count(ok);
    }
    /// Declare every crossing at grade by looking at the track. Returns how many.
    pub fn find_crossings(&mut self) -> u32 {
        let ids: Vec<_> = self.w.rails.tracks.iter().filter(|t| t.piece.is_some()).map(|t| t.id).collect();
        ids.into_iter().map(|id| self.w.cross_neighbours(id, true)).sum()
    }

    /// A signal and what it guards. With `None` it is connected to nothing and
    /// does nothing; use `entity` to have its position decide.
    pub fn signal(&mut self, info: EntityInfo, at: Option<Guard>) -> Result<EntityId, Reject> {
        let id = self.rail_entity(info, Class::RailSignal)?;
        if let Some(g) = at {
            let place = self.piece(info.surface, g.rail).filter(|_| g.end < 2).and_then(|p| {
                if g.leaving {
                    return Some((p, g.end));
                }
                // Trains that enter here leave a piece on the other side.
                let j = self.w.track_of(info.surface.idx(), p).ends[g.end as usize].joint()?;
                self.w.rails.nets[info.surface.idx()].rail.ends_at(j.joint, j.side ^ 1).next()
            });
            let ok = place.is_some_and(|(p, e)| self.w.bind_signal(id, p, e));
            self.count(ok);
        }
        Ok(id)
    }

    /// A stop, and the piece and the end that trains arriving at it head for.
    /// With `None` it is connected to nothing until track is built beside it.
    pub fn stop(&mut self, info: EntityInfo, at: Option<(EntityId, u8)>, set: &StopSetup) -> Result<EntityId, Reject> {
        let id = self.rail_entity(info, Class::TrainStop)?;
        if let Some((rail, end)) = at {
            let ok = end < 2 && self.piece(info.surface, rail).is_some_and(|p| self.w.bind_stop(id, p, end));
            self.count(ok);
        }
        self.w.stop_set(id, &set.name, set.limit, set.priority, set.enabled);
        Ok(id)
    }

    /// Settings of a stop that was placed with `entity`.
    pub fn stop_settings(&mut self, id: EntityId, set: &StopSetup) {
        let ok = self.w.stop_set(id, &set.name, set.limit, set.priority, set.enabled);
        self.count(ok);
    }

    /// A whole train; returns its carriages in order. Fill them with `slot`,
    /// `bar`, `filter`, `wagon_fluid` and `engine_heat`.
    pub fn train(&mut self, t: &TrainSetup) -> Result<Vec<EntityId>, Reject> {
        let surface = t.cars.first().ok_or(Reject::NotSupported)?.info.surface;
        let s = surface.idx();
        self.w.surfaces.get(s).ok_or(Reject::NoSuchSurface)?;
        let mut parts = vec![];
        for c in &t.cars {
            self.w.protos.entities.get(c.info.proto.idx()).ok_or(Reject::BadPrototype)?;
            self.w.protos.qualities.get(c.info.quality.idx()).ok_or(Reject::BadPrototype)?;
            parts.push(self.w.carriage_from(&c.info, c.forward).ok_or(Reject::BadPrototype)?);
        }
        self.w.rails.nets.get(s).ok_or(Reject::Blocked)?;
        let rails: Vec<PieceId> = t.rails.iter().filter_map(|&e| self.piece(surface, e)).collect();
        let joint = t.joint.and_then(|(e, o)| Some((self.piece(surface, e)?, o)));
        let (head, trail) = self.find_way(t, &parts, joint, &rails).ok_or(Reject::Blocked)?;
        let train = self.w.rails.nets[s].rail.add_train(&parts, head, &trail).map_err(|_| Reject::Blocked)?;
        let mut cars = vec![];
        for c in &t.cars {
            let id = self.rail_entity(c.info, Class::Stock).expect("checked above");
            let i = self.w.stock_row(id).expect("just placed");
            (self.w.rails.stock[i].train, self.w.rails.stock[i].forward) = (train, c.forward);
            cars.push(id);
        }
        let net = &mut self.w.rails.nets[s];
        net.trains.resize_with(train.idx() + 1, TrainRow::default);
        net.trains[train.idx()].cars = cars.clone();
        let sched = self.w.schedule_set(s, train, &t.schedule, t.current);
        self.count(sched.is_ok());
        self.w.manual_set(s, train, t.manual);
        self.trains.push(Restore { surface: s, train, speed: t.speed, at_stop: t.at_stop, through: t.through, bound_for: t.bound_for });
        Ok(cars)
    }

    /// Fluid in a wagon, 1/65536 unit, and its temperature in degrees.
    pub fn wagon_fluid(&mut self, id: EntityId, fluid: FluidId, amount: u64, temp: f64) {
        let row = self.w.stock_row(id).filter(|&i| self.w.rails.stock[i].kind == stock::FLUID);
        if let Some(i) = row {
            self.w.wagon_fill(i, fluid, amount, crate::plumbing::centi(temp));
        }
        self.count(row.is_some());
    }
    /// Heat left of the item an engine is burning, micro-joules.
    pub fn engine_heat(&mut self, id: EntityId, burning: ItemId, uj: u64) {
        let row = self.w.stock_row(id).filter(|&i| self.w.rails.stock[i].kind == stock::ENGINE);
        if let Some(i) = row {
            let c = &mut self.w.rails.stock[i];
            (c.burning, c.heat) = (burning, uj);
        }
        self.count(row.is_some());
    }
    /// Orders for the train a carriage is in, for trains made with `entity`.
    pub fn train_orders(&mut self, id: EntityId, schedule: &TrainSchedule, current: u32, manual: bool) {
        let ok = self.w.train_of(id).is_some_and(|(s, t)| {
            let ok = self.w.schedule_set(s, t, schedule, current).is_ok();
            self.w.manual_set(s, t, manual);
            ok
        });
        self.count(ok);
    }
    /// Researched braking bonus, 1 for +100 %.
    pub fn train_braking(&mut self, bonus: f64) {
        self.w.set_braking(f2i(bonus * BP as f64 + 0.5) as i32);
    }

    fn piece(&self, s: SurfaceId, e: EntityId) -> Option<PieceId> {
        match self.w.ents.locate(e)? {
            (Class::Track, i) if self.w.ents.info(e)?.surface == s => {
                Some(self.w.rails.tracks[i].piece).filter(|p| p.is_some())
            }
            _ => None,
        }
    }

    /// Place an entity whose place on the network the caller decides.
    fn rail_entity(&mut self, info: EntityInfo, want: Class) -> Result<EntityId, Reject> {
        let p = self.w.protos.entities.get(info.proto.idx()).ok_or(Reject::BadPrototype)?;
        self.w.protos.qualities.get(info.quality.idx()).ok_or(Reject::BadPrototype)?;
        let (class, solid) = (Class::of(&p.data), p.solid);
        if class != want {
            return Err(Reject::BadPrototype);
        }
        let s = self.w.surfaces.get(info.surface.idx()).ok_or(Reject::NoSuchSurface)?;
        if solid && self.w.rect(&info).tiles().any(|(x, y)| s.at(x, y).is_some()) {
            return Err(Reject::Blocked);
        }
        Ok(self.w.place_unlinked(info, class, solid))
    }

    // --- where a train is ---------------------------------------------------

    /// The head of a train and the track behind it.
    fn find_way(
        &self, t: &TrainSetup, parts: &[Carriage], joint: Option<(PieceId, u32)>, rails: &[PieceId],
    ) -> Option<(TrackPos, Vec<PieceId>)> {
        let front = t.cars[0].info;
        let s = front.surface.idx();
        let half = parts[0].joint_distance / 2;
        // Distance of the middle of each carriage behind the starting point,
        // which is the leading joint or the middle of the first carriage.
        let mut at = vec![if joint.is_some() { half } else { 0 }];
        for w in parts.windows(2) {
            let gap = (w[0].connection_distance + w[1].connection_distance) / 2;
            at.push(at[at.len() - 1] + (w[0].joint_distance + w[1].joint_distance) / 2 + gap);
        }
        let ahead = if joint.is_some() { 0 } else { half } + rule::OVERHANG;
        let start = match joint {
            Some((piece, offset)) => TrackPos { piece, dir: 0, offset },
            None => self.w.nearest_track(&front)?,
        };
        let len = self.w.rails.nets[s].rail.piece_length(start.piece);
        if start.offset > len {
            return None;
        }
        let need = at[at.len() - 1] + parts[parts.len() - 1].joint_distance / 2 + rule::OVERHANG;
        let mut best: Option<(i64, TrackPos, Vec<PieceId>)> = None;
        // Which way it faces shows in where the carriages are.
        for from in [start, TrackPos { dir: start.dir ^ 1, offset: len - start.offset, ..start }] {
            let Some((off, trail)) = self.follow(s, from, &at, need, &t.cars, rails) else { continue };
            for (head, via, miss) in self.heads(s, from, ahead, rails) {
                if best.as_ref().is_none_or(|b| off + miss < b.0) {
                    best = Some((off + miss, head, via.iter().rev().chain(&trail).copied().collect()));
                }
            }
        }
        best.map(|b| (b.1, b.2))
    }

    /// Walk back from a point, at forks the way that keeps every carriage on
    /// the track. Returns how far off they are in all, and the pieces behind
    /// the first.
    fn follow(
        &self, s: usize, start: TrackPos, at: &[u32], need: u32, cars: &[CarSetup], rails: &[PieceId],
    ) -> Option<(i64, Vec<PieceId>)> {
        struct Step {
            piece: PieceId,
            /// Travel direction towards the head.
            dir: u8,
            /// Distance behind the start at which it is entered.
            from: u32,
            off: i64,
            depth: usize,
        }
        let net = &self.w.rails.nets[s];
        let mut stack = vec![Step { piece: start.piece, dir: start.dir, from: 0, off: 0, depth: 0 }];
        let mut path: Vec<PieceId> = vec![];
        let mut found: Option<(i64, Vec<PieceId>)> = None;
        for _ in 0..20_000 {
            let Some(Step { piece, dir, from, mut off, depth }) = stack.pop() else { break };
            path.truncate(depth);
            path.push(piece);
            let enter = if depth == 0 { start.offset } else { net.rail.piece_length(piece) };
            let end = from + enter;
            let mut lost = false;
            for (&d, c) in at.iter().zip(cars) {
                if d < from || d > end || (d == from && depth > 0) {
                    continue;
                }
                let q = self.w.track_spot(s, TrackPos { piece, dir, offset: enter - (d - from) })?.pos;
                let (dx, dy) = ((q.x - c.info.pos.x) as i64, (q.y - c.info.pos.y) as i64);
                let d = dx * dx + dy * dy;
                lost |= d > OFF_TRACK;
                off += d;
            }
            if lost || found.as_ref().is_some_and(|f| off >= f.0) {
                continue;
            }
            if end >= need {
                found = Some((off, path[1..].to_vec()));
                continue;
            }
            let Some(j) = self.w.track_of(s, piece).ends[dir as usize].joint() else { continue };
            let mut next: Vec<_> = net.rail.ends_at(j.joint, j.side ^ 1).collect();
            // Last in, first out: what the caller named goes last.
            next.sort_by_key(|n| (rails.contains(&n.0), std::cmp::Reverse(n.0)));
            stack.extend(next.into_iter().map(|(q, e)| Step { piece: q, dir: e ^ 1, from: end, off, depth: depth + 1 }));
        }
        found
    }

    /// Places `d` ahead of a point: the head, the pieces before the head's own
    /// from the start on, and a penalty if they were not named.
    fn heads(&self, s: usize, start: TrackPos, d: u32, rails: &[PieceId]) -> Vec<(TrackPos, Vec<PieceId>, i64)> {
        let net = &self.w.rails.nets[s];
        let mut open = vec![(TrackPos { offset: start.offset + d, ..start }, vec![], 0)];
        let mut out = vec![];
        while let Some((p, mut via, miss)) = open.pop() {
            let len = net.rail.piece_length(p.piece);
            if p.offset <= len {
                out.push((p, via, miss));
                continue;
            }
            via.push(p.piece);
            let Some(j) = self.w.track_of(s, p.piece).ends[p.dir as usize ^ 1].joint() else { continue };
            for (q, e) in net.rail.ends_at(j.joint, j.side ^ 1) {
                // A stop on one of the branches says more than anything.
                let aim = net.rail.piece_length(q) == p.offset - len;
                let miss = miss + !(rails.is_empty() || rails.contains(&q)) as i64 + !aim as i64;
                open.push((TrackPos { piece: q, dir: e, offset: p.offset - len }, via.clone(), miss));
            }
        }
        // The track may end before the overhang does; the train then ends
        // where the track does.
        out
    }

    /// Called by `finish` once fuel and cargo are in.
    pub(crate) fn finish_rails(&mut self) {
        let stop = |w: &crate::World, e: EntityId| match w.ents.locate(e) {
            Some((Class::TrainStop, i)) => Some(w.rails.stops[i].stop).filter(|s| s.is_some()),
            _ => None,
        };
        for r in std::mem::take(&mut self.trains) {
            let (s, t) = (r.surface, r.train);
            self.w.refuel(s, t);
            if let Some((e, waited, idle)) = r.at_stop {
                let ok = stop(&self.w, e).is_some_and(|x| self.w.rails.nets[s].rail.dock(t, x, waited, idle).is_ok());
                if ok {
                    if r.through {
                        self.w.rails.nets[s].rail.set_through(t).expect("just put there");
                    } else {
                        self.w.berth(s, t);
                    }
                    self.w.train_listen(s, t);
                }
                self.count(ok);
            } else if let Some(e) = r.bound_for {
                let ok = stop(&self.w, e).is_some_and(|x| self.w.rails.nets[s].rail.book(t, x).is_ok());
                self.count(ok);
            }
            if r.speed != 0.0 {
                let v = f2i(r.speed.abs() * tp_rail::SPEED_ONE as f64 + 0.5) as u32;
                self.w.rails.nets[s].rail.set_launch_speed(t, v).expect("just added");
            }
        }
        // Engines placed one by one look at the fuel they were given.
        for i in 0..self.w.rails.stock.len() {
            let c = self.w.rails.stock[i];
            if c.dry && self.w.inv.slots(c.main).iter().any(|s| s.count > 0) {
                self.w.inv.wake_add(&mut self.w.ents, c.main);
            }
        }
        for n in &mut self.w.rails.nets {
            n.rail.commit();
            n.rail.clear_events();
        }
    }
}
