//! What the renderer and the GUI read of railways. The `visit` calls look only
//! at track and entities in the rectangle and allocate nothing once their
//! scratch space has grown.

use crate::entity::Class;
use crate::proto::stock;
use crate::inserter::polar;
use crate::rail::{between, StockRow, TrackRow};
pub use crate::rail::NO_COLOUR;
use crate::rail_geom::{nearest, Shape, RAISED};
use crate::rail_sched::TrainSchedule;
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;
use tp_rail::{Counters, PieceId, SectionId, SignalState, TrainId, TrainState};

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CarriageView {
    pub entity: EntityId,
    /// Middle of the carriage.
    pub pos: Pos,
    /// Where its own front points, 65536 per turn, north zero.
    pub orientation: u16,
    /// 0 on the ground, 256 on elevated track.
    pub height: u16,
    /// How the track runs under its front and its back joint, clockwise from
    /// `orientation`: what its bogies turn by.
    pub bogies: [i16; 2],
    /// How much its front points up, 65536 per turn.
    pub tilt: i16,
    /// Speed towards its own front, 2^24 per tile per tick.
    pub speed: i32,
    /// A constant of `proto::stock`.
    pub kind: u8,
}

/// Reusable space of [`World::visit_carriages`].
#[derive(Default)]
pub struct TrainScan {
    sections: Vec<SectionId>,
    trains: Vec<TrainId>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct StopView<'a> {
    pub name: &'a str,
    /// `u32::MAX` for none.
    pub limit: u32,
    pub priority: u8,
    pub enabled: bool,
    /// The piece it holds trains on and the end they head for, if any.
    pub rail: Option<(EntityId, u8)>,
    /// Trains here or on their way.
    pub trains: u32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TrainView<'a> {
    pub state: TrainState,
    pub manual: bool,
    /// Towards the first carriage, 2^24 per tile per tick.
    pub speed: i32,
    pub cars: &'a [EntityId],
    /// The active record.
    pub current: u32,
    /// The stop it is at or bound for, or `NONE`.
    pub stop: EntityId,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct RailStats {
    pub pieces: usize,
    pub sections: usize,
    pub blocks: usize,
    /// Signals and stops that have track.
    pub signals: usize,
    pub stops: usize,
    pub trains: usize,
    pub counters: Counters,
}

impl World {
    pub(crate) fn track_of(&self, s: usize, p: PieceId) -> &TrackRow {
        let (_, i) = self.ents.locate(self.rails.nets[s].pieces[p.idx()]).expect("live track");
        &self.rails.tracks[i]
    }

    fn carriage_view(&self, s: usize, t: TrainId, k: usize) -> Option<CarriageView> {
        let net = &self.rails.nets[s];
        let entity = *net.trains.get(t.idx())?.cars.get(k)?;
        let c = &self.rails.stock[self.stock_row(entity)?];
        let [a, b] = self.joints_shown(s, t, k)?;
        let v = net.rail.train_speed(t);
        let (front, back, turn, speed) = if c.forward { (a, b, 0, v) } else { (b, a, 1 << 15, -v) };
        let at = between(&front, &back);
        let bogies = [front, back].map(|j| j.heading.wrapping_add(turn).wrapping_sub(at.heading) as i16);
        let climb = (front.height as i32 - back.height as i32) * RAISED;
        let tilt = if climb == 0 {
            0
        } else {
            let (x, y) = ((front.pos.x - back.pos.x) as f64, (front.pos.y - back.pos.y) as f64);
            polar(Pos::new(climb, -nearest(f64::sqrt(x * x + y * y)))).0 as i16
        };
        Some(CarriageView { entity, pos: at.pos, orientation: at.heading, height: at.height, bogies, tilt, speed, kind: c.kind })
    }

    /// Where a carriage is now, as it is shown.
    pub fn carriage(&self, id: EntityId) -> Option<CarriageView> {
        let (s, t) = self.train_of(id)?;
        let k = self.rails.nets[s].trains[t.idx()].cars.iter().position(|&c| c == id)?;
        self.carriage_view(s, t, k)
    }

    /// Carriages whose middle lies in `r`, each once. Looks at the trains in
    /// the track sections that touch the chunks of `r`.
    pub fn visit_carriages(&self, s: SurfaceId, r: TileRect, scan: &mut TrainScan, mut f: impl FnMut(CarriageView)) {
        let (Some(net), Some(surface)) = (self.rails.nets.get(s.idx()), self.surface(s)) else { return };
        scan.sections.clear();
        scan.trains.clear();
        // The track under a carriage may lie a little outside.
        for (cx, cy) in r.grown(4).chunks() {
            for &e in surface.chunk(cx, cy).map_or(&[][..], |c| &c.overlay) {
                if let Some((Class::Track, i)) = self.ents.locate(e) {
                    let p = self.rails.tracks[i].piece;
                    if p.is_some() && scan.sections.last() != Some(&net.rail.section_of(p)) {
                        scan.sections.push(net.rail.section_of(p));
                    }
                }
            }
        }
        scan.sections.sort_unstable();
        scan.sections.dedup();
        for &sec in &scan.sections {
            scan.trains.extend(net.rail.section_trains(sec));
        }
        scan.trains.sort_unstable();
        scan.trains.dedup();
        for &t in &scan.trains {
            for k in 0..net.trains.get(t.idx()).map_or(0, |t| t.cars.len()) {
                if let Some(v) = self.carriage_view(s.idx(), t, k) {
                    let (x, y) = v.pos.tile();
                    if r.contains(x, y) {
                        f(v);
                    }
                }
            }
        }
    }

    /// `None` for a signal without track.
    pub fn signal_state(&self, id: EntityId) -> Option<SignalState> {
        let (Class::RailSignal, i) = self.ents.locate(id)? else { return None };
        let s = self.ents.info(id)?.surface.idx();
        self.rails.nets.get(s)?.rail.signal_state(self.rails.signals[i].signal)
    }
    /// The block a signal guards: its number, whether a train is in it, and the
    /// first carriage of the train that has claimed it, or `NONE`.
    pub fn signal_block(&self, id: EntityId) -> Option<(u32, bool, EntityId)> {
        let (Class::RailSignal, i) = self.ents.locate(id)? else { return None };
        let net = self.rails.nets.get(self.ents.info(id)?.surface.idx())?;
        let b = net.rail.signal_block(self.rails.signals[i].signal)?;
        let by = net.rail.block_claimant(b);
        let first = net.trains.get(by.idx()).and_then(|t| t.cars.first()).copied();
        Some((b.0, net.rail.is_block_occupied(b), first.filter(|_| by.is_some()).unwrap_or(EntityId::NONE)))
    }
    /// Names of the stops on a surface, sorted, each once.
    pub fn stop_names(&self, s: SurfaceId) -> Vec<String> {
        let here = self.rails.stops.iter().filter(|x| self.ents.info(x.id).is_some_and(|i| i.surface == s));
        let names: std::collections::BTreeSet<&str> = here.map(|x| self.rails.name_of(tp_rail::NameId(x.name))).collect();
        names.into_iter().map(Into::into).collect()
    }
    pub fn visit_signals(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(EntityId, SignalState)) {
        self.visit(s, r, |id, class, _| {
            if class == Class::RailSignal {
                if let Some(state) = self.signal_state(id) {
                    f(id, state);
                }
            }
        });
    }

    pub fn stop_view(&self, id: EntityId) -> Option<StopView<'_>> {
        let (Class::TrainStop, i) = self.ents.locate(id)? else { return None };
        let r = &self.rails.stops[i];
        let net = self.rails.nets.get(self.ents.info(id)?.surface.idx());
        let at = net.and_then(|n| n.rail.stop_spec(r.stop)).map(|s| s.at).filter(|at| at.piece.is_some());
        Some(StopView {
            name: self.rails.name_of(tp_rail::NameId(r.name)),
            limit: r.limit,
            priority: r.priority,
            enabled: r.enabled,
            rail: at.zip(net).map(|(at, n)| (n.pieces[at.piece.idx()], at.dir ^ 1)),
            trains: net.map_or(0, |n| n.rail.stop_trains(r.stop).count() as u32),
        })
    }

    /// The train a carriage is part of.
    pub fn train_view(&self, id: EntityId) -> Option<TrainView<'_>> {
        let (s, t) = self.train_of(id)?;
        let net = &self.rails.nets[s];
        Some(TrainView {
            state: net.rail.train_state(t)?,
            manual: net.rail.is_manual(t),
            speed: net.rail.train_speed(t),
            cars: &net.trains[t.idx()].cars,
            current: net.rail.schedule(t)?.1,
            stop: net.stops.get(net.rail.train_stop(t).idx()).copied().unwrap_or(EntityId::NONE),
        })
    }
    /// What a stop or a carriage was painted, `0xRRGGBB`, or [`NO_COLOUR`].
    pub fn colour(&self, id: EntityId) -> Option<u32> {
        match self.entities().locate(id)? {
            (Class::TrainStop, i) => Some(self.rails.stops[i].colour),
            (Class::Stock, i) => Some(self.rails.stock[i].colour),
            _ => None,
        }
    }
    /// Its schedule, copied. For the GUI.
    pub fn train_schedule(&self, id: EntityId) -> Option<TrainSchedule> {
        let (s, t) = self.train_of(id)?;
        let net = &self.rails.nets[s];
        let entity = |p: PieceId| net.pieces.get(p.idx()).copied().unwrap_or(EntityId::NONE);
        Some(self.rails.extern_schedule(net.rail.schedule(t)?.0, entity))
    }
    /// The joints ahead of a train up to its destination. For debugging.
    pub fn train_path(&self, id: EntityId, out: &mut Vec<Pos>) {
        out.clear();
        let Some((s, t)) = self.train_of(id) else { return };
        let mut way = vec![];
        self.rails.nets[s].rail.route_ahead(t, &mut way);
        out.extend(way.iter().map(|&(p, dir)| self.track_of(s, p).ends[dir as usize ^ 1].pos));
    }

    /// Fluid in a wagon: kind, and amount in 1/65536 unit.
    pub fn wagon_fluid(&self, id: EntityId) -> Option<(FluidId, u64)> {
        self.stock_view(id).filter(|c| c.kind == stock::FLUID).map(|c| (c.fluid, c.amount))
    }
    /// What an engine burns and the heat left of it, micro-joules. `NONE` if it
    /// has no fuel.
    pub fn engine_fuel(&self, id: EntityId) -> Option<(ItemId, u64)> {
        let c = self.stock_view(id).filter(|c| c.kind == stock::ENGINE)?;
        if c.dry {
            return Some((ItemId::NONE, c.heat));
        }
        Some((c.burning, c.heat.saturating_sub(self.heat_spent(self.stock_row(id)?))))
    }
    fn stock_view(&self, id: EntityId) -> Option<&StockRow> {
        self.stock_row(id).map(|i| &self.rails.stock[i])
    }

    /// Every piece of track that may touch `r`, each once. Curves leave their
    /// footprint, so this looks further than the chunks of `r`; a piece may
    /// turn out to pass just beside it.
    pub fn tracks_about(&self, s: SurfaceId, r: TileRect) -> Vec<EntityId> {
        self.tracks_near(s, r.grown(2))
    }

    /// Ends in the world and length of a piece of track; `rail_geom::point_on`
    /// gives the points between.
    pub fn track_ends(&self, id: EntityId) -> Option<Shape> {
        let (Class::Track, i) = self.ents.locate(id)? else { return None };
        let t = &self.rails.tracks[i];
        t.piece.is_some().then_some((t.ends, t.len))
    }

    pub fn rail_stats(&self, s: SurfaceId) -> RailStats {
        let Some(net) = self.rails.nets.get(s.idx()) else { return RailStats::default() };
        let here = |id: EntityId| self.ents.info(id).is_some_and(|i| i.surface == s);
        RailStats {
            pieces: self.rails.tracks.iter().filter(|t| t.piece.is_some() && here(t.id)).count(),
            sections: net.rail.section_count(),
            blocks: net.rail.block_count(),
            signals: self.rails.signals.iter().filter(|x| x.signal.is_some() && here(x.id)).count(),
            stops: self.rails.stops.iter().filter(|x| x.stop.is_some() && here(x.id)).count(),
            trains: net.rail.train_ids().count(),
            counters: net.rail.counters(),
        }
    }
}
