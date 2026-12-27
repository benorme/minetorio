//! Paths over chunks.
//!
//! The path from a chunk is canonical: at every step it goes to the first
//! neighbour (in the order of [`DIRS`]) on a cheapest way to the target. So a
//! path does not depend on how it was found, the rest of a path is itself the
//! path from there, and the cache is not state.

use crate::*;
use std::cmp::Reverse;
use std::collections::BinaryHeap;

/// Straight steps first. Diagonal ones need both corners open.
pub(crate) const DIRS: [(i32, i32); 8] = [(0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1)];
const CACHED: usize = 16;

struct Cached {
    surface: u16,
    cells: Vec<Pos>,
}

/// Buffers for the search and recent results.
#[derive(Default)]
pub(crate) struct Paths {
    /// Cost to the target, where `seen` holds the current search.
    dist: Vec<u32>,
    seen: Vec<u32>,
    /// Walking cost, asked once per search.
    cost: Vec<u8>,
    search: u32,
    open: BinaryHeap<Reverse<(u32, u32)>>,
    cache: Vec<Cached>,
    next: usize,
}

impl Combat {
    /// The answers of [`Query::walk_cost`] have changed somewhere.
    pub fn terrain_changed(&mut self) {
        self.paths.cache.clear();
    }

    /// Fills `out` with the chunks after `from` up to `to`. False if there is
    /// no way within the path radius of the target.
    pub(crate) fn find_path(&mut self, surface: u16, from: Pos, to: Pos, q: &impl Query, out: &mut Vec<Pos>) -> bool {
        out.clear();
        if from == to {
            return true;
        }
        for c in &self.paths.cache {
            if c.surface == surface && c.cells.last() == Some(&to) {
                if let Some(i) = c.cells.iter().position(|&x| x == from) {
                    out.extend_from_slice(&c.cells[i + 1..]);
                    return true;
                }
            }
        }
        self.work.paths_searched += 1;
        let radius = self.tuning.path_radius;
        if !self.paths.search(radius, surface, from, to, q, out) {
            return false;
        }
        let p = &mut self.paths;
        if p.cache.len() < CACHED {
            p.cache.push(Cached { surface, cells: vec![] });
            p.next = p.cache.len() - 1;
        }
        let c = &mut p.cache[p.next];
        c.surface = surface;
        c.cells.clear();
        c.cells.push(from);
        c.cells.extend_from_slice(out);
        p.next = (p.next + 1) % CACHED;
        true
    }
}

impl Paths {
    /// A* from the target back to `from`.
    fn search(&mut self, radius: i32, surface: u16, from: Pos, to: Pos, q: &impl Query, out: &mut Vec<Pos>) -> bool {
        let width = 2 * radius + 1;
        let corner = Pos::new(to.x - radius, to.y - radius);
        let inside = |x: i32, y: i32| x >= 0 && y >= 0 && x < width && y < width;
        let cell = |x: i32, y: i32| (y * width + x) as usize;
        let (sx, sy) = (from.x - corner.x, from.y - corner.y);
        if !inside(sx, sy) {
            return false;
        }
        let size = (width * width) as usize;
        if self.dist.len() != size {
            (self.dist, self.seen, self.cost) = (vec![0; size], vec![0; size], vec![0; size]);
            self.search = 0;
        }
        self.search = self.search.wrapping_add(1);
        if self.search == 0 {
            self.seen.fill(0);
            self.search = 1;
        }
        let now = self.search;
        let Paths { dist, seen, cost, open, .. } = self;
        // Unvisited cells get their cost and an infinite distance.
        let mut visit = |i: usize, x: i32, y: i32, seen: &mut Vec<u32>, dist: &mut Vec<u32>| {
            if seen[i] != now {
                seen[i] = now;
                dist[i] = u32::MAX;
                cost[i] = q.walk_cost(SurfaceId(surface), corner.x + x, corner.y + y);
            }
            cost[i] as u32
        };
        let guess = |x: i32, y: i32| {
            let (dx, dy) = ((x - sx).unsigned_abs(), (y - sy).unsigned_abs());
            10 * dx.max(dy) + 4 * dx.min(dy)
        };
        let (goal, start) = (cell(radius, radius), cell(sx, sy));
        if visit(goal, radius, radius, seen, dist) == 0 {
            return false;
        }
        open.clear();
        dist[goal] = 0;
        open.push(Reverse((guess(radius, radius), goal as u32)));
        let mut best = u32::MAX;
        while let Some(Reverse((f, i))) = open.pop() {
            // Settle ties too: any of them may be on the canonical path.
            if f > best {
                break;
            }
            let i = i as usize;
            let (x, y) = (i as i32 % width, i as i32 / width);
            let d = dist[i];
            if f != d + guess(x, y) {
                continue;
            }
            if i == start {
                best = d;
                continue;
            }
            let here = visit(i, x, y, seen, dist);
            for (k, &(dx, dy)) in DIRS.iter().enumerate() {
                let (nx, ny) = (x + dx, y + dy);
                if !inside(nx, ny) {
                    continue;
                }
                let n = cell(nx, ny);
                // Whoever stands on closed ground can still leave.
                if visit(n, nx, ny, seen, dist) == 0 && n != start
                    || k >= 4
                        && (visit(cell(nx, y), nx, y, seen, dist) == 0 || visit(cell(x, ny), x, ny, seen, dist) == 0)
                {
                    continue;
                }
                let nd = d + here * if k < 4 { 10 } else { 14 };
                if nd < dist[n] {
                    dist[n] = nd;
                    open.push(Reverse((nd + guess(nx, ny), n as u32)));
                }
            }
        }
        if best == u32::MAX {
            return false;
        }
        let (mut x, mut y) = (sx, sy);
        while (x, y) != (radius, radius) {
            let d = dist[cell(x, y)];
            let step = DIRS.iter().enumerate().find(|&(k, &(dx, dy))| {
                let (nx, ny) = (x + dx, y + dy);
                let ok = |x: i32, y: i32| seen[cell(x, y)] == now && cost[cell(x, y)] > 0;
                inside(nx, ny)
                    && ok(nx, ny)
                    && (k < 4 || ok(nx, y) && ok(x, ny))
                    && dist[cell(nx, ny)].checked_add(cost[cell(nx, ny)] as u32 * if k < 4 { 10 } else { 14 }) == Some(d)
            });
            let &(dx, dy) = step.expect("a settled cell has a way on").1;
            (x, y) = (x + dx, y + dy);
            out.push(Pos::new(corner.x + x, corner.y + y));
        }
        true
    }
}
