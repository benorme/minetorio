//! Surfaces: chunked tiles and the occupancy grid.

use crate::floors::{Under, NOTHING_UNDER};
use crate::proto::ResourceId;
use crate::snap::Snap;
use std::collections::BTreeMap;
use tp_base::*;

const CELLS: usize = (CHUNK * CHUNK) as usize;

pub struct Chunk {
    pub tiles: Vec<TileId>,
    /// The solid entity covering each tile.
    pub cover: Vec<EntityId>,
    /// Entities that overlap the chunk without claiming tiles, in build order.
    pub overlay: Vec<EntityId>,
    /// Kind and amount of ore per tile. Both empty in a chunk without ore.
    pub ore: Vec<ResourceId>,
    pub ore_left: Vec<u32>,
    /// Poles centred here, in build order.
    pub(crate) poles: Vec<EntityId>,
    /// `(tile, entity)`, sorted: who picks from or drops to a tile and has to
    /// look again when something appears or disappears there.
    pub(crate) watch: Vec<(u16, EntityId)>,
    /// `(tile, number)`, sorted: the piles of `ground.rs`.
    pub(crate) piles: Vec<(u16, u32)>,
    /// `(tile, amount)`, sorted: what each infinite ore began with.
    pub(crate) wells: Vec<(u16, u32)>,
    /// `(tile, what lies under it)`, sorted: where something was laid. See `floors.rs`.
    // Empty in what comes from an older world, for nobody wrote down what was there: its
    // floors and filled lakes stay and can be built and laid upon, but do not come up again,
    // as `take_floor` leaves alone what it knows nothing under.
    pub(crate) under: Vec<(u16, Under)>,
    // --- combat ---
    /// How hard it is for creatures to cross, zero if they cannot. Follows from
    /// the tiles; see `World::survey`.
    pub(crate) walk: u8,
}

impl Default for Chunk {
    fn default() -> Self {
        Chunk {
            tiles: vec![TileId::NONE; CELLS],
            cover: vec![EntityId::NONE; CELLS],
            overlay: vec![],
            ore: vec![],
            ore_left: vec![],
            poles: vec![],
            watch: vec![],
            piles: vec![],
            wells: vec![],
            under: vec![],
            walk: 1, // combat
        }
    }
}

/// What a list sorted by tile says of one, and changing that.
fn find(list: &[(u16, u32)], tile: usize) -> Option<u32> {
    list.binary_search_by_key(&(tile as u16), |e| e.0).ok().map(|at| list[at].1)
}
fn note(list: &mut Vec<(u16, u32)>, tile: usize, what: Option<u32>) {
    match (list.binary_search_by_key(&(tile as u16), |e| e.0), what) {
        (Err(at), Some(n)) => list.insert(at, (tile as u16, n)),
        (Ok(at), Some(n)) => list[at].1 = n,
        (Ok(at), None) => {
            list.remove(at);
        }
        (Err(_), None) => {}
    }
}

/// Run-length coding: chunks are mostly long runs of one value.
fn put_runs<T: Snap + Copy + PartialEq>(v: &[T], w: &mut Writer) {
    let mut i = 0;
    while i < v.len() {
        let x = v[i];
        // Eight at a time: a save looks at every tile there is.
        let alike = |c: &&[T]| c.iter().fold(true, |all, y| all & (*y == x));
        let mut n = v[i..].chunks_exact(8).take_while(alike).count() * 8;
        n += v[i + n..].iter().take_while(|y| **y == x).count();
        w.u16(n as u16);
        v[i].put(w);
        i += n;
    }
}
fn get_runs<T: Snap + Copy>(r: &mut Reader<'_>) -> Result<Vec<T>, SnapError> {
    let mut v = Vec::with_capacity(CELLS);
    while v.len() < CELLS {
        let n = r.u16()? as usize;
        let x = T::get(r)?;
        if n == 0 || v.len() + n > CELLS {
            return Err(SnapError::Invalid("chunk run"));
        }
        v.resize(v.len() + n, x);
    }
    Ok(v)
}

impl Snap for Chunk {
    fn put(&self, w: &mut Writer) {
        put_runs(&self.tiles, w);
        put_runs(&self.cover, w);
        self.overlay.put(w);
        w.bool(!self.ore.is_empty());
        if !self.ore.is_empty() {
            put_runs(&self.ore, w);
            put_runs(&self.ore_left, w);
        }
        self.poles.put(w);
        self.watch.put(w);
        self.piles.put(w);
        self.wells.put(w);
        self.under.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let (tiles, cover, overlay) = (get_runs(r)?, get_runs(r)?, Snap::get(r)?);
        let (ore, ore_left) = if r.bool()? { (get_runs(r)?, get_runs(r)?) } else { (vec![], vec![]) };
        let (poles, watch, piles) = (Snap::get(r)?, Snap::get(r)?, Snap::get(r)?);
        let wells = Snap::get(r)?;
        let under = if r.form() < form::FLOORS { vec![] } else { Snap::get(r)? };
        Ok(Chunk { tiles, cover, overlay, ore, ore_left, poles, watch, piles, wells, under, walk: 1 })
    }
    fn feed(&self, h: &mut Hasher64) {
        for t in self.tiles.chunks_exact(4) {
            h.u64(t.iter().fold(0, |a, t| a << 16 | t.0 as u64));
        }
        for c in self.cover.chunks_exact(2) {
            h.u64((c[0].0 as u64) << 32 | c[1].0 as u64);
        }
        self.overlay.feed(h);
        self.ore.feed(h);
        self.ore_left.feed(h);
        self.poles.feed(h);
        self.watch.feed(h);
        self.piles.feed(h);
        self.wells.feed(h);
        self.under.feed(h);
    }
}

/// `Day::phase` and its marks count in 1/2^24 day.
pub const DAY_ONE: u32 = 1 << 24;

rule_struct! {
    /// The sun. Full from the start of the day to `dusk`, fading to nothing at
    /// `evening`, dark until `morning`, and full again from `dawn`.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Day {
        /// Time of day at tick 0.
        pub phase: u32,
        /// Ticks per day. Zero stops the sun at `phase`.
        pub length: u32,
        pub dusk: u32,
        pub evening: u32,
        pub morning: u32,
        pub dawn: u32,
        /// Solar power at full sun, in 1/65536.
        pub strength: u32,
    }
}
impl Default for Day {
    /// Always noon. When it gets dark, if somebody lets it and does not say, is
    /// our own: a long day, a seventh of it night, 70 % of full sun on average.
    fn default() -> Self {
        let at = |percent: u32| DAY_ONE / 100 * percent;
        Day { phase: 0, length: 0, dusk: at(27), evening: at(43), morning: at(57), dawn: at(73), strength: 1 << 16 }
    }
}
impl Day {
    pub fn time(&self, now: Tick) -> u32 {
        match self.length as u64 {
            0 => self.phase % DAY_ONE,
            n => ((self.phase as u64 + now % n * DAY_ONE as u64 / n) % DAY_ONE as u64) as u32,
        }
    }
    /// Solar multiplier in 1/2^32.
    pub fn sun(&self, now: Tick) -> u64 {
        let t = self.time(now);
        let part = |over: u32, whole: u32| ((over as u64) << 16) / whole.max(1) as u64;
        let light = if t <= self.dusk || t >= self.dawn {
            1 << 16
        } else if t < self.evening {
            part(self.evening - t, self.evening - self.dusk)
        } else if t <= self.morning {
            0
        } else {
            part(t - self.morning, self.dawn - self.morning)
        };
        light * self.strength as u64
    }
}

state_struct! {
    #[derive(Default)]
    pub struct Surface {
        pub(crate) day: Day,
        /// Electric machines run without a network. For tests and showcases.
        pub(crate) free_power: bool,
        /// Nothing pollutes it: a platform, or a planet without air to dirty.
        pub(crate) clean: bool,
        pub(crate) name: String,
        pub(crate) spawn: Pos,
        chunks: BTreeMap<(i32, i32), Chunk>,
        /// Tiles taken by things that are not the sim's, by chunk: a bit per
        /// tile, a word per row. A chunk without any is left out.
        obstacles: BTreeMap<(i32, i32), [u32; CHUNK as usize]>,
    }
}

/// Rectangle of tiles, `x0..x0 + w` by `y0..y0 + h`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct TileRect {
    pub x0: i32,
    pub y0: i32,
    pub w: i32,
    pub h: i32,
}

impl TileRect {
    /// Footprint of a `w` x `h` entity centred on `pos`, snapped to the grid.
    pub fn footprint(pos: Pos, (w, h): (i32, i32)) -> TileRect {
        let edge = |c: i32, n: i32| (c - n * FX / 2 + FX / 2).div_euclid(FX);
        TileRect { x0: edge(pos.x, w), y0: edge(pos.y, h), w, h }
    }
    pub fn tiles(self) -> impl Iterator<Item = (i32, i32)> {
        (self.y0..self.y0 + self.h).flat_map(move |y| (self.x0..self.x0 + self.w).map(move |x| (x, y)))
    }
    pub fn chunks(self) -> impl Iterator<Item = (i32, i32)> {
        let c = |v: i32| v.div_euclid(CHUNK);
        (c(self.y0)..=c(self.y0 + self.h - 1))
            .flat_map(move |y| (c(self.x0)..=c(self.x0 + self.w - 1)).map(move |x| (x, y)))
    }
}

impl TileRect {
    pub fn grown(self, n: i32) -> TileRect {
        TileRect { x0: self.x0 - n, y0: self.y0 - n, w: self.w + 2 * n, h: self.h + 2 * n }
    }
    pub fn contains(self, x: i32, y: i32) -> bool {
        (self.x0..self.x0 + self.w).contains(&x) && (self.y0..self.y0 + self.h).contains(&y)
    }
    fn tile_of(chunk: (i32, i32), i: usize) -> (i32, i32) {
        (chunk.0 * CHUNK + i as i32 % CHUNK, chunk.1 * CHUNK + i as i32 / CHUNK)
    }
}

fn split(x: i32, y: i32) -> ((i32, i32), usize) {
    let c = (x.div_euclid(CHUNK), y.div_euclid(CHUNK));
    (c, (y.rem_euclid(CHUNK) * CHUNK + x.rem_euclid(CHUNK)) as usize)
}

impl Surface {
    pub fn chunk(&self, cx: i32, cy: i32) -> Option<&Chunk> {
        self.chunks.get(&(cx, cy))
    }
    pub fn chunk_coords(&self) -> impl Iterator<Item = (i32, i32)> + '_ {
        self.chunks.keys().copied()
    }
    pub fn tile(&self, x: i32, y: i32) -> TileId {
        let (c, i) = split(x, y);
        self.chunks.get(&c).map_or(TileId::NONE, |c| c.tiles[i])
    }
    /// Solid entity on a tile.
    pub fn at(&self, x: i32, y: i32) -> EntityId {
        let (c, i) = split(x, y);
        self.chunks.get(&c).map_or(EntityId::NONE, |c| c.cover[i])
    }
    pub fn obstacle(&self, x: i32, y: i32) -> bool {
        if self.obstacles.is_empty() {
            return false;
        }
        let (c, i) = split(x, y);
        self.obstacles.get(&c).is_some_and(|rows| rows[i / CHUNK as usize] >> (i % CHUNK as usize) & 1 != 0)
    }
    /// Whether that changed anything.
    pub(crate) fn set_obstacle(&mut self, x: i32, y: i32, on: bool) -> bool {
        if self.obstacle(x, y) == on {
            return false;
        }
        let (c, i) = split(x, y);
        let rows = self.obstacles.entry(c).or_insert([0; CHUNK as usize]);
        rows[i / CHUNK as usize] ^= 1 << (i % CHUNK as usize);
        if rows.iter().all(|r| *r == 0) {
            self.obstacles.remove(&c);
        }
        true
    }
    pub(crate) fn set_tiles(&mut self, cx: i32, cy: i32, tiles: &[TileId]) {
        self.chunks.entry((cx, cy)).or_default().tiles.copy_from_slice(tiles);
    }
    /// A tile and what lies under it.
    pub fn floor(&self, x: i32, y: i32) -> (TileId, Under) {
        let (c, i) = split(x, y);
        self.chunks.get(&c).map_or((TileId::NONE, NOTHING_UNDER), |c| {
            let under = c.under.binary_search_by_key(&(i as u16), |u| u.0);
            (c.tiles[i], under.map_or(NOTHING_UNDER, |at| c.under[at].1))
        })
    }
    /// Kept only where there is something.
    pub(crate) fn set_under(&mut self, x: i32, y: i32, under: Under) {
        let (c, i) = split(x, y);
        let list = &mut self.chunks.entry(c).or_default().under;
        match list.binary_search_by_key(&(i as u16), |u| u.0) {
            Ok(at) if under == NOTHING_UNDER => {
                list.remove(at);
            }
            Ok(at) => list[at].1 = under,
            Err(_) if under == NOTHING_UNDER => {}
            Err(at) => list.insert(at, (i as u16, under)),
        }
    }
    /// The tiles of a chunk are about to be these: where one is another than
    /// before, nobody knows what lies under it.
    pub(crate) fn forget_under(&mut self, cx: i32, cy: i32, tiles: &[TileId]) {
        if let Some(c) = self.chunks.get_mut(&(cx, cy)) {
            c.under.retain(|u| c.tiles[u.0 as usize] == tiles[u.0 as usize]);
        }
    }
    // --- combat ---
    pub(crate) fn chunk_mut(&mut self, cx: i32, cy: i32) -> Option<&mut Chunk> {
        self.chunks.get_mut(&(cx, cy))
    }
    pub(crate) fn cover(&mut self, r: TileRect, id: EntityId) {
        for (x, y) in r.tiles() {
            let (c, i) = split(x, y);
            self.chunks.entry(c).or_default().cover[i] = id;
        }
    }
    pub(crate) fn add_overlay(&mut self, r: TileRect, id: EntityId) {
        for c in r.chunks() {
            self.chunks.entry(c).or_default().overlay.push(id);
        }
    }
    pub(crate) fn drop_overlay(&mut self, r: TileRect, id: EntityId) {
        for c in r.chunks() {
            if let Some(c) = self.chunks.get_mut(&c) {
                c.overlay.retain(|e| *e != id);
            }
        }
    }

    pub fn day(&self) -> &Day {
        &self.day
    }
    /// Kind and amount of ore on a tile.
    pub fn ore(&self, x: i32, y: i32) -> Option<(ResourceId, u32)> {
        let (c, i) = split(x, y);
        let c = self.chunks.get(&c)?;
        let kind = *c.ore.get(i)?;
        kind.is_some().then(|| (kind, c.ore_left[i]))
    }
    /// An amount of zero clears the tile.
    pub(crate) fn set_ore(&mut self, x: i32, y: i32, kind: ResourceId, left: u32) {
        let (c, i) = split(x, y);
        let c = self.chunks.entry(c).or_default();
        if c.ore.is_empty() {
            c.ore = vec![ResourceId::NONE; CELLS];
            c.ore_left = vec![0; CELLS];
        }
        c.ore[i] = if left > 0 { kind } else { ResourceId::NONE };
        c.ore_left[i] = left;
    }

    /// What an infinite ore began with.
    pub fn well(&self, x: i32, y: i32) -> Option<u32> {
        let (c, i) = split(x, y);
        find(&self.chunks.get(&c)?.wells, i)
    }
    pub(crate) fn set_well(&mut self, x: i32, y: i32, began: Option<u32>) {
        let (c, i) = split(x, y);
        if let Some(c) = self.chunks.get_mut(&c) {
            note(&mut c.wells, i, began);
        }
    }

    /// Number of the pile on a tile.
    pub(crate) fn pile(&self, x: i32, y: i32) -> Option<u32> {
        let (c, i) = split(x, y);
        find(&self.chunks.get(&c)?.piles, i)
    }
    pub(crate) fn set_pile(&mut self, x: i32, y: i32, pile: Option<u32>) {
        let (c, i) = split(x, y);
        note(&mut self.chunks.entry(c).or_default().piles, i, pile);
    }
    pub(crate) fn piles_in(&self, r: TileRect) -> Vec<u32> {
        let mut found = vec![];
        for (cx, cy) in r.chunks() {
            let list = self.chunks.get(&(cx, cy)).map_or(&[][..], |c| &c.piles);
            let place = |i: u16| (cx * CHUNK + i as i32 % CHUNK, cy * CHUNK + i as i32 / CHUNK);
            found.extend(list.iter().filter(|p| r.contains(place(p.0).0, place(p.0).1)).map(|p| p.1));
        }
        found
    }

    pub(crate) fn set_watch(&mut self, (x, y): (i32, i32), id: EntityId, on: bool) {
        let (c, i) = split(x, y);
        let list = &mut self.chunks.entry(c).or_default().watch;
        match (list.binary_search(&(i as u16, id)), on) {
            (Err(at), true) => list.insert(at, (i as u16, id)),
            (Ok(at), false) => {
                list.remove(at);
            }
            _ => {}
        }
    }
    pub(crate) fn watchers(&self, r: TileRect, out: &mut Vec<EntityId>) {
        for c in r.chunks() {
            let Some(chunk) = self.chunks.get(&c) else { continue };
            let inside = |e: &&(u16, EntityId)| {
                let (x, y) = TileRect::tile_of(c, e.0 as usize);
                r.contains(x, y)
            };
            out.extend(chunk.watch.iter().filter(inside).map(|e| e.1));
        }
    }

    pub(crate) fn set_pole(&mut self, pos: Pos, id: EntityId, on: bool) {
        let list = &mut self.chunks.entry(pos.chunk()).or_default().poles;
        list.retain(|e| *e != id);
        if on {
            list.push(id);
        }
    }
    /// Poles in the chunks a rectangle touches.
    pub(crate) fn poles_near(&self, r: TileRect) -> Vec<EntityId> {
        let mut v: Vec<_> = r.chunks().filter_map(|c| self.chunks.get(&c)).flat_map(|c| &c.poles).copied().collect();
        v.sort_unstable();
        v
    }

    /// Visits every solid entity touching `r` once, chunk by chunk. `corner`
    /// gives the north-west tile of an entity's footprint.
    pub(crate) fn visit(&self, r: TileRect, corner: impl Fn(EntityId) -> (i32, i32), mut f: impl FnMut(EntityId)) {
        for (cx, cy) in r.chunks() {
            let Some(c) = self.chunks.get(&(cx, cy)) else { continue };
            let (ox, oy) = (cx * CHUNK, cy * CHUNK);
            for y in r.y0.max(oy)..(r.y0 + r.h).min(oy + CHUNK) {
                for x in r.x0.max(ox)..(r.x0 + r.w).min(ox + CHUNK) {
                    let id = c.cover[((y - oy) * CHUNK + x - ox) as usize];
                    if id.is_some() {
                        // Only at its first tile inside the rectangle.
                        let (ex, ey) = corner(id);
                        if x == ex.max(r.x0) && y == ey.max(r.y0) {
                            f(id);
                        }
                    }
                }
            }
        }
    }

    /// Every entity overlapping a chunk, in id order.
    pub fn entities_in(&self, cx: i32, cy: i32) -> Vec<EntityId> {
        let Some(c) = self.chunk(cx, cy) else { return vec![] };
        let mut v: Vec<_> = c.cover.iter().chain(&c.overlay).copied().filter(|e| e.is_some()).collect();
        v.sort_unstable();
        v.dedup();
        v
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn runs_are_as_long_as_they_can_be() {
        let mut rng = Rng::new(3);
        for longest in [1, 3, 9, 40, 2000] {
            let mut v = vec![];
            while v.len() < CELLS {
                let n = 1 + rng.below(longest) as usize;
                v.resize((v.len() + n).min(CELLS), TileId(rng.below(3) as u16));
            }
            let mut plain = Writer::default();
            for run in v.chunk_by(|a, b| a == b) {
                plain.u16(run.len() as u16);
                run[0].put(&mut plain);
            }
            let mut w = Writer::default();
            put_runs(&v, &mut w);
            assert_eq!(w.buf, plain.buf);
            assert_eq!(get_runs::<TileId>(&mut Reader::new(&w.buf)).unwrap(), v);
        }
    }

    #[test]
    fn the_sun_goes_down_and_comes_back() {
        let d = Day { length: 1000, strength: 2 << 16, ..Day::default() };
        let full = 2u64 << 32;
        assert_eq!([0, 200, 800, 1000].map(|t| d.sun(t)), [full; 4]);
        assert_eq!([460, 500, 540].map(|t| d.sun(t)), [0; 3]);
        assert!(d.sun(300) > d.sun(400) && d.sun(400) > 0);
        assert!(d.sun(600) < d.sun(700) && d.sun(600) > 0);
        assert_eq!(Day::default().sun(12345), 1 << 32);
    }

    #[test]
    fn footprints_snap_across_zero() {
        let r = |x, y, s| TileRect::footprint(Pos::new(x, y), s);
        assert_eq!(r(128, 128, (1, 1)), TileRect { x0: 0, y0: 0, w: 1, h: 1 });
        assert_eq!(r(-128, 384, (3, 3)), TileRect { x0: -2, y0: 0, w: 3, h: 3 });
        assert_eq!(r(0, 128, (2, 1)), TileRect { x0: -1, y0: 0, w: 2, h: 1 });
        assert_eq!(r(-128, 384, (3, 3)).chunks().count(), 2);
    }
}
