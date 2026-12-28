//! Spatial hash of dense ids. Not state: every consumer takes the minimum of a
//! total order or sorts, so the order of chains never shows, and a loaded
//! snapshot simply rebuilds it.
//!
//! Most of the ground is empty, and some look for something over a thousand
//! tiles. So 8 by 8 cells make a *block*, which knows in one word which of them
//! hold anything: a search costs one probe per block and per cell in use.

use crate::math::mix;
use crate::{KeyHasher, NIL};
use std::collections::HashMap;
use std::hash::BuildHasherDefault;
use tp_base::Pos;

const OFF: u32 = NIL - 1;

/// What a look at a candidate needs, so that it costs one cache miss.
#[derive(Clone, Copy, Default, Debug)]
pub struct Node {
    pub pos: Pos,
    pub half: Pos,
    pub force: u8,
    pub plane: u8,
    pub surface: u16,
    /// Most units it can move in one tick; zero while it stands.
    pub pace: u16,
}

#[derive(Clone, Copy, Default)]
struct Entry {
    key: u64,
    next: u32,
    /// `NIL` at the head of a bucket, `OFF` when not filed.
    prev: u32,
    node: Node,
}

pub struct Index {
    /// A cell is `1 << shift` units wide.
    shift: u32,
    heads: Vec<u32>,
    entries: Vec<Entry>,
    count: usize,
    /// Cells in use, a bit each, by block. Only looked up, never walked.
    blocks: HashMap<u64, u64, BuildHasherDefault<KeyHasher>>,
}

/// Inclusive rectangle in position units.
#[derive(Clone, Copy, Debug)]
pub struct Rect {
    pub min: Pos,
    pub max: Pos,
}

impl Rect {
    pub fn around(p: Pos, r: i32) -> Rect {
        Rect { min: Pos::new(p.x.saturating_sub(r), p.y.saturating_sub(r)), max: Pos::new(p.x.saturating_add(r), p.y.saturating_add(r)) }
    }
    pub fn contains(&self, p: Pos) -> bool {
        p.x >= self.min.x && p.x <= self.max.x && p.y >= self.min.y && p.y <= self.max.y
    }
}

const M: u64 = (1 << 22) - 1;
fn key(surface: u16, plane: u8, cx: i32, cy: i32) -> u64 {
    (surface as u64) << 48 | (plane as u64) << 44 | (cx as u64 & M) << 22 | (cy as u64 & M)
}
/// The block of a cell, and the bit that stands for it.
#[inline]
fn block_of(key: u64) -> (u64, u64) {
    let (cx, cy) = (key >> 22 & M, key & M);
    (key >> 44 << 44 | (cx >> 3) << 22 | cy >> 3, 1 << ((cy & 7) << 3 | (cx & 7)))
}
fn block_key(surface: u16, plane: u8, bx: i32, by: i32) -> u64 {
    const N: u64 = M >> 3;
    (surface as u64) << 48 | (plane as u64) << 44 | (bx as u64 & N) << 22 | (by as u64 & N)
}
/// The bits of the cells `x0..=x1` by `y0..=y1` within block `(bx, by)`.
#[inline]
fn window(bx: i32, by: i32, x0: i32, y0: i32, x1: i32, y1: i32) -> u64 {
    let within = |b: i32, lo: i32, hi: i32| ((lo - b * 8).max(0) as u32, (hi - b * 8).min(7) as u32);
    let ((a, b), (c, d)) = (within(bx, x0, x1), within(by, y0, y1));
    let columns = (0xFFu64 >> (7 - (b - a))) << a;
    let rows = (u64::MAX >> (8 * (7 - (d - c)))) << (8 * c);
    columns * 0x0101_0101_0101_0101 & rows
}

impl Index {
    pub fn new(shift: u32) -> Self {
        assert!(shift >= 11);
        Index { shift, heads: vec![NIL; 64], entries: Vec::new(), count: 0, blocks: HashMap::default() }
    }
    fn bucket(&self, key: u64) -> usize {
        mix(key) as usize & (self.heads.len() - 1)
    }
    fn key_of(&self, n: &Node) -> u64 {
        key(n.surface, n.plane, n.pos.x >> self.shift, n.pos.y >> self.shift)
    }
    fn link(&mut self, id: u32, key: u64) {
        let b = self.bucket(key);
        let next = self.heads[b];
        let e = &mut self.entries[id as usize];
        (e.key, e.next, e.prev) = (key, next, NIL);
        if next != NIL {
            self.entries[next as usize].prev = id;
        }
        self.heads[b] = id;
        let (block, bit) = block_of(key);
        *self.blocks.entry(block).or_insert(0) |= bit;
    }
    fn unlink(&mut self, id: u32) {
        let Entry { key, next, prev, .. } = self.entries[id as usize];
        if prev == NIL {
            let b = self.bucket(key);
            self.heads[b] = next;
        } else {
            self.entries[prev as usize].next = next;
        }
        if next != NIL {
            self.entries[next as usize].prev = prev;
        }
        let mut i = self.heads[self.bucket(key)];
        while i != NIL {
            let e = &self.entries[i as usize];
            if e.key == key {
                return;
            }
            i = e.next;
        }
        let (block, bit) = block_of(key);
        let cells = self.blocks.get_mut(&block).expect("a cell in use");
        *cells &= !bit;
        if *cells == 0 {
            self.blocks.remove(&block);
        }
    }
    pub fn insert(&mut self, id: u32, node: Node) {
        let i = id as usize;
        if i >= self.entries.len() {
            self.entries.resize(i + 1, Entry { prev: OFF, ..Default::default() });
        }
        debug_assert!(self.entries[i].prev == OFF);
        self.entries[i].node = node;
        self.count += 1;
        if self.count > self.heads.len() {
            let n = self.heads.len() * 4;
            self.heads.clear();
            self.heads.resize(n, NIL);
            for j in 0..self.entries.len() {
                if self.entries[j].prev != OFF {
                    self.link(j as u32, self.entries[j].key);
                }
            }
        }
        self.link(id, self.key_of(&node));
    }
    pub fn remove(&mut self, id: u32) {
        self.unlink(id);
        self.entries[id as usize].prev = OFF;
        self.count -= 1;
    }
    #[inline]
    pub fn moved(&mut self, id: u32, pos: Pos) {
        self.entries[id as usize].node.pos = pos;
        let k = self.key_of(&self.entries[id as usize].node);
        if k != self.entries[id as usize].key {
            self.unlink(id);
            self.link(id, k);
        }
    }
    pub fn set_pace(&mut self, id: u32, pace: u16) {
        self.entries[id as usize].node.pace = pace;
    }
    #[inline]
    pub fn node(&self, id: u32) -> &Node {
        &self.entries[id as usize].node
    }
    #[inline]
    fn cell(&self, k: u64, f: &mut impl FnMut(u32, &Node)) {
        let mut i = self.heads[self.bucket(k)];
        while i != NIL {
            let e = &self.entries[i as usize];
            if e.key == k {
                f(i, &e.node);
            }
            i = e.next;
        }
    }
    /// Everything filed at a position in `r`, in no particular order.
    pub fn in_rect(&self, surface: u16, plane: u8, r: Rect, mut f: impl FnMut(u32, &Node)) {
        let s = self.shift;
        let (x0, y0, x1, y1) = (r.min.x >> s, r.min.y >> s, r.max.x >> s, r.max.y >> s);
        if x1 < x0 || y1 < y0 {
            return;
        }
        let (bx0, by0, bx1, by1) = (x0 >> 3, y0 >> 3, x1 >> 3, y1 >> 3);
        let blocks = (bx1 as i64 - bx0 as i64 + 1) * (by1 as i64 - by0 as i64 + 1);
        let mut f = |i: u32, n: &Node| {
            if r.contains(n.pos) {
                f(i, n)
            }
        };
        if blocks > self.entries.len() as i64 {
            for (i, e) in self.entries.iter().enumerate() {
                if e.prev != OFF && e.node.surface == surface && e.node.plane == plane {
                    f(i as u32, &e.node);
                }
            }
            return;
        }
        for by in by0..=by1 {
            for bx in bx0..=bx1 {
                let Some(cells) = self.blocks.get(&block_key(surface, plane, bx, by)) else { continue };
                let mut cells = cells & window(bx, by, x0, y0, x1, y1);
                while cells != 0 {
                    let k = cells.trailing_zeros() as i32;
                    cells &= cells - 1;
                    self.cell(key(surface, plane, bx * 8 + (k & 7), by * 8 + (k >> 3)), &mut f);
                }
            }
        }
    }
    /// The filed id with the least `(score, id)`, where `score` is a squared
    /// distance that is at least `(distance of centres per axis - slack)^2`,
    /// or `None` for ids that do not qualify. Searches rings outwards, no
    /// farther than `best`, the least of an earlier search.
    pub fn nearest(
        &self,
        surface: u16,
        plane: u8,
        p: Pos,
        reach: u32,
        slack: u32,
        mut best: Option<(u64, u32)>,
        mut score: impl FnMut(u32, &Node) -> Option<u64>,
    ) -> Option<(u64, u32)> {
        let s = self.shift;
        let (cx, cy) = (p.x >> s, p.y >> s);
        let rings = ((reach + slack) >> s) as i32 + 1;
        // Which cells hold anything, for all blocks the rings touch.
        let (bx, by) = ((cx - rings) >> 3, (cy - rings) >> 3);
        let (w, h) = (((cx + rings) >> 3) - bx + 1, ((cy + rings) >> 3) - by + 1);
        let (mut few, mut many) = ([0; 36], vec![]);
        let used: &mut [u64] = if w * h <= 36 {
            &mut few
        } else {
            many.resize((w * h) as usize, 0);
            &mut many
        };
        let mut any = 0;
        for y in 0..h {
            for x in 0..w {
                let cells = self.blocks.get(&block_key(surface, plane, bx + x, by + y)).copied().unwrap_or(0);
                used[(y * w + x) as usize] = cells;
                any |= cells;
            }
        }
        if any == 0 {
            return best;
        }
        for r in 0..=rings {
            let near = ((r as u64 - (r > 0) as u64) << s).saturating_sub(slack as u64);
            if best.is_some_and(|b| near * near > b.0) {
                break;
            }
            let mut look = |x: i32, y: i32| {
                let cells = used[(((y >> 3) - by) * w + (x >> 3) - bx) as usize];
                if cells >> ((y & 7) << 3 | (x & 7)) & 1 == 0 {
                    return;
                }
                self.cell(key(surface, plane, x, y), &mut |i, n| {
                    if let Some(d) = score(i, n) {
                        if best.is_none_or(|b| (d, i) < b) {
                            best = Some((d, i));
                        }
                    }
                })
            };
            for x in cx - r..=cx + r {
                look(x, cy - r);
                if r > 0 {
                    look(x, cy + r);
                }
            }
            for y in cy - r + 1..cy + r {
                look(cx - r, y);
                look(cx + r, y);
            }
        }
        best
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::math::dist2;
    use tp_base::Rng;

    /// Against looking at everything, while things come, move and go.
    #[test]
    fn searches_find_what_a_full_scan_finds() {
        let mut g = Rng::new(5);
        let mut index = Index::new(11);
        let mut all: Vec<Option<Node>> = vec![None; 400];
        let spot = |g: &mut Rng, far: u32| Pos::new(g.below(2 * far) as i32 - far as i32, g.below(2 * far) as i32 - far as i32);
        for round in 0..4000 {
            let id = g.below(400);
            let far = [3_000, 60_000, 2_000_000][round % 3];
            let pos = spot(&mut g, far);
            match all[id as usize] {
                None => {
                    let n = Node { pos, plane: g.below(3) as u8, surface: g.below(2) as u16, ..Default::default() };
                    index.insert(id, n);
                    all[id as usize] = Some(n);
                }
                Some(_) if g.below(3) == 0 => {
                    index.remove(id);
                    all[id as usize] = None;
                }
                Some(ref mut n) => {
                    index.moved(id, pos);
                    n.pos = pos;
                }
            }
            let (surface, plane, at) = (g.below(2) as u16, g.below(3) as u8, spot(&mut g, far));
            let r = Rect::around(at, g.below(far) as i32);
            let here = |f: &dyn Fn(&Node) -> bool| -> Vec<u32> {
                let ok = |n: &Option<Node>| n.is_some_and(|n| (n.surface, n.plane) == (surface, plane) && f(&n));
                (0..400).filter(|i| ok(&all[*i as usize])).collect()
            };
            let mut found = vec![];
            index.in_rect(surface, plane, r, |i, _| found.push(i));
            found.sort_unstable();
            assert_eq!(found, here(&|n| r.contains(n.pos)));
            let reach = g.below(40_000);
            let near = index.nearest(surface, plane, at, reach, 700, None, |_, n| {
                let d = dist2(at, n.pos);
                (d <= reach as u64 * reach as u64).then_some(d)
            });
            let near_all = here(&|n| dist2(at, n.pos) <= reach as u64 * reach as u64);
            assert_eq!(near, near_all.into_iter().map(|i| (dist2(at, all[i as usize].unwrap().pos), i)).min());
        }
        (0..400).filter(|i| all[*i as usize].is_some()).for_each(|i| index.remove(i));
        assert!(index.blocks.is_empty());
    }
}
