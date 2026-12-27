//! Locations and the routes between them.

use crate::math::lerp;
use crate::*;

record! {
    /// One kind of asteroid at one place.
    #[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
    pub struct SpawnPoint {
        /// Q32 fraction of the route. Unused in a location's own table.
        pub at: u64,
        /// Appearances per tick, Q32, for a platform at rest.
        pub rate: u64,
        /// Its own speed in 1/65536 position units per tick, at most a tile.
        pub speed: u32,
        /// Q16 share of the border it may come from at rest, centred ahead.
        pub arc: u32,
    }
}

record! {
    /// Values between the points are interpolated; beyond the outermost ones
    /// they stay the same.
    #[derive(Clone, Debug, PartialEq, Eq, Default)]
    pub struct Spawn {
        pub kind: KindId,
        /// In order of `at`.
        pub points: Vec<SpawnPoint>,
    }
}

impl Spawn {
    pub(crate) fn at(&self, f: u64) -> SpawnPoint {
        let p = &self.points;
        let i = p.partition_point(|p| p.at <= f);
        if i == 0 || i == p.len() {
            return if i == 0 { p[0] } else { p[i - 1] };
        }
        let (a, b) = (p[i - 1], p[i]);
        let t = (((f - a.at) as u128) << 32).checked_div((b.at - a.at) as u128).unwrap_or(0) as u64;
        let mix = |a: u64, b: u64| lerp(a as i64, b as i64, t) as u64;
        SpawnPoint {
            at: f,
            rate: mix(a.rate, b.rate),
            speed: mix(a.speed as u64, b.speed as u64) as u32,
            arc: mix(a.arc as u64, b.arc as u64) as u32,
        }
    }
    fn is_valid(&self, kinds: usize) -> bool {
        self.kind.idx() < kinds
            && !self.points.is_empty()
            && self.points.windows(2).all(|w| w[0].at <= w[1].at)
            && self.points.iter().all(|p| p.at <= 1 << 32 && p.rate <= 1 << 40 && p.speed > 0 && p.speed as i64 <= TILE && p.arc <= 1 << 16)
    }
}

record! {
    #[derive(Clone, Debug, PartialEq, Eq, Default)]
    pub struct LocationSpec {
        /// Draws platforms nearby towards it, Q32 distance units per tick.
        /// Negative values push them away.
        pub pull: i64,
        /// Surface properties of a platform here, in the caller's units and
        /// order. Every location lists the same ones.
        pub properties: Vec<i64>,
        pub trickle: Vec<Spawn>,
        /// Wait conditions apply on the way here, not after arrival: once they
        /// hold, the platform turns to its next destination.
        pub fly: bool,
    }
}

record! {
    #[derive(Clone, Debug, PartialEq, Eq, Default)]
    pub struct RouteSpec {
        pub from: LocationId,
        pub to: LocationId,
        /// Distance units, 1 to 2^28.
        pub length: u32,
        pub spawns: Vec<Spawn>,
    }
}

record! {
    #[derive(Clone, Default)]
    pub(crate) struct Map {
        pub locations: Vec<LocationSpec>,
        pub routes: Vec<RouteSpec>,
        /// Per location, the forces that may not go there, one bit each.
        pub closed: Vec<u64>,
    }
    derived {
        /// Distance to the goal of the last search.
        dist: Vec<u64>,
        done: Vec<bool>,
    }
}

const FAR: u64 = u64::MAX;

impl Map {
    /// Fills `dist` with every location's distance to `goal`.
    fn search(&mut self, goal: LocationId, force: ForceId) {
        self.dist.clear();
        self.dist.resize(self.locations.len(), FAR);
        self.done.clear();
        self.done.resize(self.locations.len(), false);
        let closed = |c: &[u64], l: usize| c[l] >> (force.0 & 63) & 1 != 0;
        if closed(&self.closed, goal.idx()) {
            return;
        }
        self.dist[goal.idx()] = 0;
        loop {
            let open = (0..self.dist.len()).filter(|&l| !self.done[l] && self.dist[l] != FAR);
            let Some(l) = open.min_by_key(|&l| (self.dist[l], l)) else { return };
            self.done[l] = true;
            // One can leave a closed location, but not pass through it.
            if closed(&self.closed, l) {
                continue;
            }
            for r in &self.routes {
                let Some(o) = r.other(LocationId(l as u16)) else { continue };
                self.dist[o.idx()] = self.dist[o.idx()].min(self.dist[l] + r.length as u64);
            }
        }
    }

    /// The route to take from `at` towards `goal`, which is another location.
    pub fn next_route(&mut self, at: LocationId, goal: LocationId, force: ForceId) -> Option<RouteId> {
        self.search(goal, force);
        let mut best = (FAR, 0);
        for (i, r) in self.routes.iter().enumerate() {
            let Some(o) = r.other(at) else { continue };
            if self.closed[o.idx()] >> (force.0 & 63) & 1 == 0 {
                best = best.min((self.dist[o.idx()].saturating_add(r.length as u64), i));
            }
        }
        (best.0 != FAR).then_some(RouteId(best.1 as u16))
    }

    /// Which way to go on `route` at `pos` towards `goal`: true for forward.
    pub fn heading(&mut self, route: RouteId, pos: i64, now: bool, goal: LocationId, force: ForceId) -> Option<bool> {
        self.search(goal, force);
        let r = &self.routes[route.idx()];
        let cost = |l: LocationId, d: i64| match self.dist[l.idx()] {
            FAR => u128::MAX,
            x => ((x as u128) << 32) + d as u128,
        };
        let (on, back) = (cost(r.to, r.end() - pos), cost(r.from, pos));
        (on.min(back) != u128::MAX).then_some(if on == back { now } else { on < back })
    }
}

impl RouteSpec {
    pub(crate) fn other(&self, l: LocationId) -> Option<LocationId> {
        match l {
            l if l == self.from => Some(self.to),
            l if l == self.to => Some(self.from),
            _ => None,
        }
    }
    /// Its length as a position.
    pub(crate) fn end(&self) -> i64 {
        (self.length as i64) << 32
    }
}

impl Space {
    /// Kinds come before locations, and locations before routes.
    pub fn add_kind(&mut self, k: Kind) -> Result<KindId, SpaceError> {
        let next = self.kinds.len();
        let ok = next < 64
            && k.half <= 32 * FX as u32
            && k.pieces.iter().all(|p| p.kind.idx() <= next && p.offset.x.abs().max(p.offset.y.abs()) < 64 * FX && p.spread < 64 * FX as u32);
        if !ok || !self.platforms.is_empty() {
            return Err(SpaceError::Invalid);
        }
        self.half = self.half.max((k.half as i64) << 16);
        self.kinds.push(k);
        Ok(KindId(next as u16))
    }
    pub fn kinds(&self) -> &[Kind] {
        &self.kinds
    }

    pub fn add_location(&mut self, l: LocationSpec) -> Result<LocationId, SpaceError> {
        let ok = l.trickle.iter().all(|s| s.is_valid(self.kinds.len()))
            && l.pull.unsigned_abs() < 1 << 40
            && l.properties.iter().all(|p| p.unsigned_abs() < 1 << 62)
            && self.map.locations.first().is_none_or(|f| f.properties.len() == l.properties.len());
        if !ok || self.map.locations.len() >= u16::MAX as usize {
            return Err(SpaceError::Invalid);
        }
        self.map.locations.push(l);
        self.map.closed.push(0);
        Ok(LocationId(self.map.locations.len() as u16 - 1))
    }

    pub fn add_route(&mut self, r: RouteSpec) -> Result<RouteId, SpaceError> {
        let n = self.map.locations.len();
        let ok = r.from.idx() < n
            && r.to.idx() < n
            && r.from != r.to
            && (1..=1 << 28).contains(&r.length)
            && r.spawns.iter().all(|s| s.is_valid(self.kinds.len()));
        if !ok || self.map.routes.len() >= u16::MAX as usize {
            return Err(SpaceError::Invalid);
        }
        self.map.routes.push(r);
        self.map_changed();
        Ok(RouteId(self.map.routes.len() as u16 - 1))
    }

    /// Lets a force travel to a location or forbids it. All are open at first.
    pub fn set_location_open(&mut self, l: LocationId, force: ForceId, open: bool) -> Result<(), SpaceError> {
        let c = self.map.closed.get_mut(l.idx()).ok_or(SpaceError::Unknown)?;
        let bit = 1 << (force.0 & 63);
        *c = if open { *c & !bit } else { *c | bit };
        self.map_changed();
        Ok(())
    }
    pub fn location(&self, l: LocationId) -> Option<&LocationSpec> {
        self.map.locations.get(l.idx())
    }
    pub fn route(&self, r: RouteId) -> Option<&RouteSpec> {
        self.map.routes.get(r.idx())
    }

    /// Those without a way look again, and those about to leave.
    fn map_changed(&mut self) {
        for p in 0..self.platforms.len() as u32 {
            let state = State::from_u8(self.platforms[p as usize].state);
            if self.platforms[p as usize].alive && matches!(state, Some(State::NoPath | State::NoThrust | State::Leaving)) {
                self.enqueue(p);
            }
        }
    }
}

/// Everything a damaged snapshot could get wrong about the map.
pub(crate) fn map_is_sound(m: &Map, kinds: usize) -> bool {
    let n = m.locations.len();
    let props = m.locations.first().map_or(0, |l| l.properties.len());
    m.closed.len() == n
        && m.locations.iter().all(|l| {
            l.properties.len() == props
                && l.pull.unsigned_abs() < 1 << 40
                && l.properties.iter().all(|p| p.unsigned_abs() < 1 << 62)
                && l.trickle.iter().all(|s| s.is_valid(kinds))
        })
        && m.routes.iter().all(|r| {
            r.from.idx() < n && r.to.idx() < n && r.from != r.to && (1..=1 << 28).contains(&r.length) && r.spawns.iter().all(|s| s.is_valid(kinds))
        })
}
