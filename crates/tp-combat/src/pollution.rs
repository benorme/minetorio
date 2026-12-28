//! Pollution per chunk, and evolution.
//!
//! A chunk is visited once per period of [`PERIOD`] ticks. A visit uses only
//! what was there when the period began: the chunk's own amount, what the
//! neighbours passed on in the previous period, and what was emitted up to its
//! end. So the result of a period does not depend on the order of the visits.

use crate::*;

impl Chunk {
    /// Brings the emission account up to `now`.
    fn settle(&mut self, now: Tick) {
        let start = now / PERIOD * PERIOD;
        if self.since < start {
            self.closed += self.open + self.rate * (start - self.since);
            self.open = 0;
            self.since = start;
        }
        self.open += self.rate * (now - self.since);
        self.since = now;
    }
    /// Takes what was emitted before the period of `now`.
    fn collect(&mut self, now: Tick) -> u64 {
        let start = now / PERIOD * PERIOD;
        if self.since < start {
            self.settle(start);
        }
        std::mem::take(&mut self.closed)
    }
    fn pending(&self, now: Tick) -> u64 {
        self.closed + self.open + self.rate * (now - self.since)
    }
    /// Whether visits have anything to do.
    pub(crate) fn active(&self) -> bool {
        self.amount | self.inbox[0] | self.inbox[1] | self.rate | self.closed | self.open != 0
    }
}

/// The tick within a period in which a chunk is visited. Any run of 64 chunks
/// in a row, or 8 by 8 square, is spread evenly.
fn slot(at: Pos) -> usize {
    (at.x.wrapping_add(at.y.wrapping_mul(8)) as u32 % PERIOD as u32) as usize
}

/// Whether one of the `tender` trees of a chunk suffers in a visit. Measured:
/// about one time in a thousand for each tree, in thin air as in thick, as if
/// each visit looked at one of the chunk's 1024 tiles. Not drawn from the
/// tick's generator, so that the order of the visits does not matter.
pub fn tree_suffers(now: Tick, surface: u16, at: Pos, tender: u32) -> bool {
    let place = place_key(surface, at.x, at.y).wrapping_mul(0x9E37_79B9_7F4A_7C15);
    Rng::new(place ^ now).below(CHUNK_TILES) < tender
}
const CHUNK_TILES: u32 = (CHUNK * CHUNK) as u32;

/// Where all the pollution is. `emitted` is always the sum of the others.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct PollutionTotals {
    pub emitted: u64,
    /// In chunks, or on its way between them.
    pub stored: u64,
    /// By tiles, trees and nests.
    pub absorbed: u64,
}

/// Places in [`Combat::taken`].
pub const TO_TILES: usize = 0;
pub const TO_TREES: usize = 1;
pub const TO_NESTS: usize = 2;

const NEAR: [Pos; 4] = [Pos::new(0, -1), Pos::new(1, 0), Pos::new(0, 1), Pos::new(-1, 0)];

impl Combat {
    pub(crate) fn chunk(&mut self, surface: u16, at: Pos) -> u32 {
        if let Some(c) = self.find_chunk(surface, at) {
            return c;
        }
        let i = self.chunks.len() as u32;
        self.chunk_at.insert(place_key(surface, at.x, at.y), i);
        self.chunks.push(Chunk {
            surface,
            at,
            amount: 0,
            inbox: [0; 2],
            rate: 0,
            since: 0,
            closed: 0,
            open: 0,
            known: false,
            tiles: 0,
            trees: 0,
            per_tree: 0,
            tender: 0,
            listed: false,
            near: [0; 4],
            nests: vec![],
            cover: vec![],
            structures: 0,
        });
        i
    }
    #[inline]
    pub(crate) fn find_chunk(&self, surface: u16, at: Pos) -> Option<u32> {
        self.chunk_at.get(&place_key(surface, at.x, at.y)).copied()
    }

    /// Puts a chunk into the rotation, in its place by surface and position.
    pub(crate) fn enlist(&mut self, i: u32) {
        let c = &mut self.chunks[i as usize];
        if std::mem::replace(&mut c.listed, true) {
            return;
        }
        let key = (c.surface, c.at);
        let list = &mut self.rotation[slot(c.at)];
        let chunks = &self.chunks;
        let at = list.partition_point(|&j| (chunks[j as usize].surface, chunks[j as usize].at) < key);
        list.insert(at, i);
    }

    /// A machine started (positive) or stopped (negative) emitting `change`
    /// per tick, in [`POLLUTION`].
    pub fn change_emission(&mut self, surface: SurfaceId, cx: i32, cy: i32, change: i64) {
        let now = self.turn();
        let i = self.chunk(surface.0, Pos::new(cx, cy));
        let c = &mut self.chunks[i as usize];
        c.settle(now);
        c.rate = c.rate.checked_add_signed(change).expect("emission below zero");
        if c.active() {
            self.enlist(i);
        }
    }
    /// Puts pollution into the air at once: an import, a fire, an explosion.
    pub fn add_pollution(&mut self, surface: SurfaceId, cx: i32, cy: i32, amount: u64) {
        let i = self.chunk(surface.0, Pos::new(cx, cy));
        self.chunks[i as usize].amount += amount;
        self.emitted += amount;
        if amount > 0 {
            self.enlist(i);
        }
    }
    /// Whether [`Query::land`] has been asked about a chunk, so that changes to
    /// it have to be reported.
    pub fn knows_land(&self, surface: SurfaceId, cx: i32, cy: i32) -> bool {
        self.find_chunk(surface.0, Pos::new(cx, cy)).is_some_and(|c| self.chunks[c as usize].known)
    }
    /// Tiles or trees of a chunk have changed.
    pub fn set_land(&mut self, surface: SurfaceId, cx: i32, cy: i32, land: Land) {
        let i = self.chunk(surface.0, Pos::new(cx, cy));
        self.chunks[i as usize].learn(land);
    }

    /// One of the `tender` trees of a chunk has nothing left to lose.
    pub fn tree_spent(&mut self, surface: SurfaceId, cx: i32, cy: i32) {
        if let Some(i) = self.find_chunk(surface.0, Pos::new(cx, cy)) {
            let c = &mut self.chunks[i as usize];
            c.tender = c.tender.saturating_sub(1);
        }
    }

    pub(crate) fn pollution_stage(&mut self, q: &impl Query) {
        let slot = (self.now % PERIOD) as usize;
        if slot == 0 {
            self.evolve();
        }
        if self.rotation[slot].is_empty() {
            return;
        }
        let mut list = std::mem::take(&mut self.rotation[slot]);
        self.work.chunks_visited += list.len() as u64;
        list.retain(|&i| self.visit(i, q));
        // Neighbours and nests never add to the slot that is being visited:
        // diffusion goes one chunk east, west, north or south.
        debug_assert!(self.rotation[slot].is_empty());
        self.rotation[slot] = list;
    }

    /// Returns whether the chunk stays in the rotation.
    fn visit(&mut self, i: u32, q: &impl Query) -> bool {
        let (now, set) = (self.now, self.settings);
        let half = (now / PERIOD) as usize & 1;
        let c = &mut self.chunks[i as usize];
        // Emission may have come and gone since it was listed. A loaded game
        // does not list such a chunk, so nothing may be noted down here.
        if !c.active() {
            c.listed = false;
            return false;
        }
        if !c.known {
            c.learn(q.land(SurfaceId(c.surface), c.at.x, c.at.y));
        }
        let new = c.collect(now);
        let mut amount = c.amount + new + std::mem::take(&mut c.inbox[half]);
        self.emitted += new;
        self.produced += new;
        let mut into = [0; 3];

        for k in 0..self.chunks[i as usize].nests.len() {
            let n = self.chunks[i as usize].nests[k];
            let eaten = self.nest_absorbs(n, amount);
            amount -= eaten;
            into[TO_NESTS] += eaten;
        }

        let c = &mut self.chunks[i as usize];
        let mut hurt = false;
        if c.trees > 0 {
            let eaten = amount.min((c.trees as u64).saturating_mul(c.per_tree).saturating_mul(PERIOD));
            amount -= eaten;
            into[TO_TREES] += eaten;
            hurt = c.tender > 0 && amount >= set.tree_min && tree_suffers(now, c.surface, c.at, c.tender);
            if hurt {
                let eaten = amount.min(set.tree_restores);
                amount -= eaten;
                into[TO_TREES] += eaten;
            }
        }
        let eaten = amount.min(c.tiles.saturating_mul(PERIOD));
        amount -= eaten;
        into[TO_TILES] += eaten;
        let surface = c.surface as usize;
        if hurt {
            let (surface, at) = (SurfaceId(c.surface), c.at);
            self.out.effects.push(Effect::Trees { surface, cx: at.x, cy: at.y });
        }

        let part = if amount >= set.min_to_diffuse { q16(amount, set.diffusion as u64) / 4 } else { 0 };
        if part > 0 {
            for d in 0..4 {
                let n = self.neighbour(i, d);
                self.chunks[n as usize].inbox[half ^ 1] += part;
                self.enlist(n);
            }
            amount -= part * 4;
        }
        if self.taken.len() < (surface + 1) * 3 {
            self.taken.resize((surface + 1) * 3, 0);
        }
        for (sum, eaten) in self.taken[surface * 3..].iter_mut().zip(into) {
            *sum += eaten as u128;
            self.absorbed += eaten;
        }
        let c = &mut self.chunks[i as usize];
        c.amount = amount;
        c.listed = c.active();
        c.listed
    }

    fn neighbour(&mut self, i: u32, d: usize) -> u32 {
        let c = &self.chunks[i as usize];
        if c.near[d] > 0 {
            return c.near[d] - 1;
        }
        let at = Pos::new(c.at.x + NEAR[d].x, c.at.y + NEAR[d].y);
        let n = self.chunk(c.surface, at);
        self.chunks[i as usize].near[d] = n + 1;
        n
    }

    /// Once per period: time and pollution make every hive stronger.
    fn evolve(&mut self) {
        let made = std::mem::take(&mut self.produced);
        let s = self.settings;
        let by = s.evolve_time * PERIOD + mul_shift(s.evolve_pollution, made, 32);
        if by > 0 && self.now > 0 {
            for f in 0..MAX_FORCES {
                self.advance_evolution(f, by);
            }
        }
    }
    pub(crate) fn advance_evolution(&mut self, force: usize, by: u64) {
        let f = &mut self.forces[force];
        if f.hive {
            let left = EVOLUTION_ONE - f.evolution;
            let square = mul_shift(left, left, 48);
            f.evolution = (f.evolution + mul_shift(square, by, 48)).min(EVOLUTION_ONE);
        }
    }
    /// In [`EVOLUTION_ONE`].
    pub fn evolution(&self, force: ForceId) -> u64 {
        self.forces[force.idx()].evolution
    }

    /// In [`POLLUTION`], as of the chunk's last visit.
    pub fn pollution(&self, surface: SurfaceId, cx: i32, cy: i32) -> u64 {
        self.find_chunk(surface.0, Pos::new(cx, cy)).map_or(0, |c| self.chunks[c as usize].amount)
    }
    /// Calls `f(cx, cy, amount)` for each polluted chunk in an inclusive
    /// rectangle of chunks, for the map.
    pub fn pollution_in(&self, surface: SurfaceId, min: (i32, i32), max: (i32, i32), mut f: impl FnMut(i32, i32, u64)) {
        for cy in min.1..=max.1 {
            for cx in min.0..=max.0 {
                match self.pollution(surface, cx, cy) {
                    0 => {}
                    v => f(cx, cy, v),
                }
            }
        }
    }
    /// What tiles, trees and nests of a surface have taken out of the air since the start.
    pub fn taken(&self, surface: SurfaceId) -> [u128; 3] {
        self.taken.get(surface.idx() * 3..surface.idx() * 3 + 3).map_or([0; 3], |t| [t[0], t[1], t[2]])
    }
    /// Adds up all chunks; for tests and statistics.
    pub fn pollution_totals(&self) -> PollutionTotals {
        let (mut stored, mut pending) = (0, 0);
        for c in &self.chunks {
            stored += c.amount + c.inbox[0] + c.inbox[1];
            pending += c.pending(self.turn().max(c.since));
        }
        PollutionTotals { emitted: self.emitted + pending, stored: stored + pending, absorbed: self.absorbed }
    }
}

impl Chunk {
    pub(crate) fn learn(&mut self, l: Land) {
        (self.known, self.tiles, self.trees, self.per_tree, self.tender) = (true, l.tiles, l.trees, l.per_tree, l.tender);
    }
}
