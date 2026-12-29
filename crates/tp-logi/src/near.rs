//! Spatial indexes. None of this is state: every answer is the minimum of a
//! total order, so the internal order of lists and buckets never shows, and a
//! loaded snapshot simply rebuilds them.

use crate::math::mix;
use crate::NIL;
use tp_base::{Pos, FX};

const OFF: u32 = NIL - 1;

#[derive(Clone, Copy, Default)]
struct Entry<T> {
    key: u64,
    next: u32,
    /// `NIL` at the head of a bucket, `OFF` when not in the grid.
    prev: u32,
    /// Here so that looking at a candidate costs one cache miss.
    data: T,
}

/// A spatial hash of dense ids: intrusive chains, so moving never allocates.
pub struct Grid<T = ()> {
    heads: Vec<u32>,
    entries: Vec<Entry<T>>,
    count: usize,
}

impl<T> Default for Grid<T> {
    fn default() -> Self {
        Grid { heads: vec![NIL; 64], entries: Vec::new(), count: 0 }
    }
}

impl<T: Copy + Default> Grid<T> {
    #[inline]
    fn bucket(&self, key: u64) -> usize {
        key as usize & (self.heads.len() - 1)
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
    }
    /// Adds `id`, or moves it if its key changed.
    pub fn insert(&mut self, id: u32, key: u64) {
        let i = id as usize;
        if i >= self.entries.len() {
            self.entries.resize(i + 1, Entry { prev: OFF, ..Default::default() });
        }
        if self.entries[i].prev != OFF {
            if self.entries[i].key == key {
                return;
            }
            self.remove(id);
        }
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
        self.link(id, key);
    }
    pub fn remove(&mut self, id: u32) {
        let Some(&Entry { key, next, prev, .. }) = self.entries.get(id as usize) else { return };
        if prev == OFF {
            return;
        }
        if prev == NIL {
            let b = self.bucket(key);
            self.heads[b] = next;
        } else {
            self.entries[prev as usize].next = next;
        }
        if next != NIL {
            self.entries[next as usize].prev = prev;
        }
        self.entries[id as usize].prev = OFF;
        self.count -= 1;
    }
    #[inline]
    pub fn for_each(&self, key: u64, mut f: impl FnMut(u32)) {
        self.for_each_data(key, |i, _| f(i));
    }
    #[inline]
    fn for_each_data(&self, key: u64, mut f: impl FnMut(u32, &T)) {
        let mut i = self.heads[self.bucket(key)];
        while i != NIL {
            let e = &self.entries[i as usize];
            if e.key == key {
                f(i, &e.data);
            }
            i = e.next;
        }
    }
    #[cfg(test)]
    fn len(&self) -> usize {
        self.count
    }
}

/// Bucket key of cell `(cx, cy)` in plane `plane`.
#[inline]
pub fn cell_key(plane: u64, cx: i32, cy: i32) -> u64 {
    mix(mix(plane).wrapping_add((cx as u32 as u64) << 32 | cy as u32 as u64))
}

/// Cell edge of the point indexes: 32 tiles.
pub const CELL: i32 = 32 * FX;

/// Lists this short are scanned instead of searched ring by ring.
const SCAN: usize = 24;

/// What is filed: `owner` at `pos`, with `tie` to break ties. One that flies
/// there is at most `reach` units away from it.
#[derive(Clone, Copy, PartialEq, Eq, Default, Debug)]
pub struct Item {
    pub owner: u32,
    pub tie: u32,
    pub pos: Pos,
    pub reach: u32,
}

#[derive(Clone, Copy, Default)]
struct Node {
    item: Item,
    list: u32,
    at: u32,
}

/// Many small sets of positioned owners, each answering "which is best for
/// this position".
#[derive(Default)]
pub struct Near {
    /// Items with their nodes.
    lists: Vec<Vec<(Item, u32)>>,
    /// The longest `reach` in each list since it was last empty.
    far: Vec<u32>,
    nodes: u32,
    free: Vec<u32>,
    grid: Grid<Node>,
}

impl Near {
    /// Appends `n` empty lists and returns the first index.
    pub fn add_lists(&mut self, n: usize) -> u32 {
        self.lists.resize_with(self.lists.len() + n, Vec::new);
        self.far.resize(self.lists.len(), 0);
        (self.lists.len() - n) as u32
    }
    #[inline]
    pub fn len(&self, list: u32) -> usize {
        self.lists[list as usize].len()
    }
    pub fn owners(&self, list: u32) -> impl Iterator<Item = u32> + '_ {
        self.lists[list as usize].iter().map(|i| i.0.owner)
    }
    #[inline]
    fn key(list: u32, pos: Pos) -> u64 {
        cell_key(list as u64, pos.x.div_euclid(CELL), pos.y.div_euclid(CELL))
    }

    pub fn insert(&mut self, list: u32, item: Item) -> u32 {
        let node = self.free.pop().unwrap_or_else(|| {
            self.nodes += 1;
            self.nodes - 1
        });
        let (l, far) = (&mut self.lists[list as usize], &mut self.far[list as usize]);
        *far = if l.is_empty() { item.reach } else { item.reach.max(*far) };
        l.push((item, node));
        let at = l.len() as u32 - 1;
        self.grid.insert(node, Self::key(list, item.pos));
        self.grid.entries[node as usize].data = Node { item, list, at };
        node
    }

    pub fn remove(&mut self, node: u32) {
        let n = self.grid.entries[node as usize].data;
        let l = &mut self.lists[n.list as usize];
        l.swap_remove(n.at as usize);
        if let Some(moved) = l.get(n.at as usize) {
            self.grid.entries[moved.1 as usize].data.at = n.at;
        }
        self.grid.remove(node);
        self.free.push(node);
    }

    /// Whether `node` is already filed like this.
    pub fn is_at(&self, node: u32, list: u32, item: Item) -> bool {
        let n = &self.grid.entries[node as usize].data;
        n.list == list && n.item == item
    }

    /// The owner with the least `cost`, if below `limit`. `cost(item,
    /// limit)` may refuse an item; `floor(d)` must not exceed the cost of
    /// anything at least `d` units away.
    ///
    /// Never costs more than about twice a scan of the list.
    pub fn best<K: Ord + Copy>(
        &self,
        list: u32,
        from: Pos,
        limit: Option<K>,
        floor: impl Fn(u64) -> K,
        mut cost: impl FnMut(&Item, Option<K>) -> Option<K>,
    ) -> Option<(K, u32)> {
        let items = &self.lists[list as usize];
        let far = self.far[list as usize] as u64;
        let floor = |d: u64| floor(d.saturating_sub(far));
        let (mut limit, mut found) = (limit, None);
        let mut consider = |limit: &mut Option<K>, i: &Item| {
            if let Some(k) = cost(i, *limit) {
                if limit.is_none_or(|l| k < l) {
                    *limit = Some(k);
                    found = Some((k, i.owner));
                }
            }
        };
        if items.len() > SCAN {
            let (cx, cy) = (from.x.div_euclid(CELL), from.y.div_euclid(CELL));
            let (ox, oy) = (from.x.rem_euclid(CELL), from.y.rem_euclid(CELL));
            let edge = ox.min(oy).min(CELL - ox).min(CELL - oy) as u64;
            let (mut seen, mut probed) = (0, 0);
            // Distance to a cell `i` columns (or rows) away, from `o` in ours.
            let gap = |i: i32, o: i32| match i {
                0 => 0,
                1.. => i as i64 * CELL as i64 - o as i64,
                _ => o as i64 - (i as i64 + 1) * CELL as i64,
            };
            let mut visit = |limit: &mut Option<K>, i: i32, j: i32| {
                if limit.is_some_and(|l| l < floor(gap(i, ox).max(gap(j, oy)) as u64)) {
                    return false;
                }
                let (x, y) = (cx + i, cy + j);
                self.grid.for_each_data(cell_key(list as u64, x, y), |_, n| {
                    if n.list == list {
                        seen += 1;
                        consider(limit, &n.item);
                    }
                });
                seen >= items.len()
            };
            let mut r = 0;
            loop {
                if r > 0 {
                    let d = (r as u64 - 1) * CELL as u64 + edge;
                    if limit.is_some_and(|l| l < floor(d)) {
                        return found;
                    }
                }
                probed += if r == 0 { 1 } else { 8 * r as usize };
                if probed > items.len() {
                    break;
                }
                let mut all = false;
                if r == 0 {
                    all = visit(&mut limit, 0, 0);
                } else {
                    for i in -r..r {
                        // One cell on each side, turning clockwise.
                        for (x, y) in [(i, -r), (r, i), (-i, r), (-r, -i)] {
                            all |= visit(&mut limit, x, y);
                        }
                    }
                }
                if all {
                    return found;
                }
                r += 1;
            }
        }
        items.iter().for_each(|i| consider(&mut limit, &i.0));
        found
    }
}

/// Grid of legs for the renderer. A leg sits in one cell, at the first level
/// whose cells are at least as large as the leg, under its midpoint; it then
/// reaches at most half a cell beyond that cell.
#[derive(Default)]
pub struct Legs {
    grid: Grid,
    /// Level of each robot, or `u8::MAX`.
    level: Vec<u8>,
    count: [u32; 20],
}

const LEG_SHIFT: u32 = 12;

impl Legs {
    pub fn insert(&mut self, id: u32, surface: u16, a: Pos, b: Pos) {
        self.drop_level(id);
        if self.level.len() <= id as usize {
            self.level.resize(id as usize + 1, u8::MAX);
        }
        let extent = a.x.abs_diff(b.x).max(a.y.abs_diff(b.y)).max(1);
        let level = (32 - (extent - 1).leading_zeros()).saturating_sub(LEG_SHIFT);
        let mid = |p: i32, q: i32| ((p as i64 + q as i64) >> 1) as i32 >> (LEG_SHIFT + level);
        self.level[id as usize] = level as u8;
        self.count[level as usize] += 1;
        self.grid.insert(id, cell_key(plane(surface, level), mid(a.x, b.x), mid(a.y, b.y)));
    }
    fn drop_level(&mut self, id: u32) {
        if let Some(l) = self.level.get_mut(id as usize) {
            if *l != u8::MAX {
                self.count[*l as usize] -= 1;
                *l = u8::MAX;
            }
        }
    }
    pub fn remove(&mut self, id: u32) {
        self.drop_level(id);
        self.grid.remove(id);
    }
    /// Every robot whose leg could touch the rectangle, plus some neighbours.
    pub fn for_each(&self, surface: u16, min: Pos, max: Pos, mut f: impl FnMut(u32)) {
        for (level, _) in self.count.iter().enumerate().filter(|(_, &n)| n > 0) {
            let shift = LEG_SHIFT + level as u32;
            let half = 1i64 << (shift - 1);
            let cell = |v: i64| (v >> shift) as i32;
            for y in cell(min.y as i64 - half)..=cell(max.y as i64 + half) {
                for x in cell(min.x as i64 - half)..=cell(max.x as i64 + half) {
                    self.grid.for_each(cell_key(plane(surface, level as u32), x, y), &mut f);
                }
            }
        }
    }
}

fn plane(surface: u16, level: u32) -> u64 {
    (surface as u64) << 8 | level as u64
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::math::dist2;
    use tp_base::Rng;

    #[test]
    fn best_matches_a_scan() {
        let mut rng = Rng::new(5);
        for round in 0..60 {
            let mut n = Near::default();
            let lists = n.add_lists(3);
            let span = [300_000, 3_000_000][round % 2];
            let p = |rng: &mut Rng| {
                let v = Pos::new(rng.below(span) as i32 - 90_000, rng.below(span) as i32 - 90_000);
                // Coarse positions make ties common.
                Pos::new(v.x & !0x3FFF, v.y & !0x3FFF)
            };
            let mut live: Vec<(u32, u32, Pos, u32)> = vec![];
            for id in 0..600 {
                let (l, at) = (lists + rng.below(3), p(&mut rng));
                live.push((l, id, at, n.insert(l, Item { owner: id, tie: id, pos: at, reach: 0 })));
                if rng.below(3) == 0 {
                    let dead = live.swap_remove(rng.below(live.len() as u32) as usize);
                    n.remove(dead.3);
                }
            }
            for _ in 0..200 {
                let (l, at) = (lists + rng.below(3), p(&mut rng));
                let odd = rng.below(4) == 0;
                let cost = |o: u32, t: u32, q: Pos| (!odd || o.is_multiple_of(7)).then(|| (dist2(at, q), t));
                let want = live.iter().filter(|e| e.0 == l).filter_map(|e| cost(e.1, e.1, e.2)).min();
                let got = n.best(l, at, None, |d| (d * d, 0), |i, _| cost(i.owner, i.tie, i.pos));
                assert_eq!(got.map(|g| g.0), want);
            }
            assert_eq!(n.grid.len(), live.len());
        }
    }
}
