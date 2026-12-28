//! Spatial hash of dense ids. Not state: every consumer takes the minimum of a
//! total order or sorts, so the order of chains never shows, and a loaded
//! snapshot simply rebuilds it.

use crate::math::mix;
use crate::NIL;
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

fn key(surface: u16, plane: u8, cx: i32, cy: i32) -> u64 {
    const M: u64 = (1 << 22) - 1;
    (surface as u64) << 48 | (plane as u64) << 44 | (cx as u64 & M) << 22 | (cy as u64 & M)
}

impl Index {
    pub fn new(shift: u32) -> Self {
        assert!(shift >= 11);
        Index { shift, heads: vec![NIL; 64], entries: Vec::new(), count: 0 }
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
        let cells = (x1 as i64 - x0 as i64 + 1) * (y1 as i64 - y0 as i64 + 1);
        let mut f = |i: u32, n: &Node| {
            if r.contains(n.pos) {
                f(i, n)
            }
        };
        if cells > self.entries.len() as i64 {
            for (i, e) in self.entries.iter().enumerate() {
                if e.prev != OFF && e.node.surface == surface && e.node.plane == plane {
                    f(i as u32, &e.node);
                }
            }
            return;
        }
        for cy in y0..=y1 {
            for cx in x0..=x1 {
                self.cell(key(surface, plane, cx, cy), &mut f);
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
        for r in 0..=rings {
            let near = ((r as u64 - (r > 0) as u64) << s).saturating_sub(slack as u64);
            if best.is_some_and(|b| near * near > b.0) {
                break;
            }
            let mut look = |x: i32, y: i32| {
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
