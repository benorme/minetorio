//! Surfaces: chunked tiles and the occupancy grid.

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
}

impl Default for Chunk {
    fn default() -> Self {
        Chunk { tiles: vec![TileId::NONE; CELLS], cover: vec![EntityId::NONE; CELLS], overlay: vec![] }
    }
}

/// Run-length coding: chunks are mostly long runs of one value.
fn put_runs<T: Snap + Copy + PartialEq>(v: &[T], w: &mut Writer) {
    let mut i = 0;
    while i < v.len() {
        let n = v[i..].iter().take_while(|x| **x == v[i]).count();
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
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Chunk { tiles: get_runs(r)?, cover: get_runs(r)?, overlay: Snap::get(r)? })
    }
    fn feed(&self, h: &mut Hasher64) {
        for t in self.tiles.chunks_exact(4) {
            h.u64(t.iter().fold(0, |a, t| a << 16 | t.0 as u64));
        }
        for c in self.cover.chunks_exact(2) {
            h.u64((c[0].0 as u64) << 32 | c[1].0 as u64);
        }
        self.overlay.feed(h);
    }
}

state_struct! {
    #[derive(Default)]
    pub struct Surface {
        chunks: BTreeMap<(i32, i32), Chunk>,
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
    pub(crate) fn set_tiles(&mut self, cx: i32, cy: i32, tiles: &[TileId]) {
        self.chunks.entry((cx, cy)).or_default().tiles.copy_from_slice(tiles);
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
    fn footprints_snap_across_zero() {
        let r = |x, y, s| TileRect::footprint(Pos::new(x, y), s);
        assert_eq!(r(128, 128, (1, 1)), TileRect { x0: 0, y0: 0, w: 1, h: 1 });
        assert_eq!(r(-128, 384, (3, 3)), TileRect { x0: -2, y0: 0, w: 3, h: 3 });
        assert_eq!(r(0, 128, (2, 1)), TileRect { x0: -1, y0: 0, w: 2, h: 1 });
        assert_eq!(r(-128, 384, (3, 3)).chunks().count(), 2);
    }
}
