//! How high the land lies. What is below nothing is under water. Lengths are
//! tiles, heights of [`ONE`], and a height means nothing but its sign and that
//! deep water is lower than shallow.

use crate::noise::{hash, hills, pick, root, ONE};
use crate::{Area, Settings, SIDE};

/// Hills of all sizes: how wide, and how high.
const HILLS: [(i32, i32); 8] = [(1300, 40000), (660, 66000), (330, 54000), (165, 33000), (83, 19000), (41, 5000), (20, 4600), (9, 1400)];
/// The land lies this high before there are hills on it.
const DRY: i32 = 12500;
/// Around the start it lies higher, by so much in the middle and nothing so far out.
const START: (i32, i64) = (40000, 700);
/// A pond near the start: how far from it, and how wide it is from its middle.
const POND: (i32, i64) = (62, 20);
pub const DEEP: i32 = -3000;

/// The middle of the pond near the start.
pub fn pond(s: &Settings) -> (i32, i32) {
    let h = hash(s.seed, 220, 0, 0);
    let (x, y) = crate::ore::around(s, 0, POND.0 + pick(h, 32, 8));
    (x, y)
}

/// For each tile of a chunk, row by row.
pub fn heights(s: &Settings, cx: i32, cy: i32) -> [[i32; SIDE]; SIDE] {
    let a = Area::chunk(cx, cy);
    let d = s.water;
    if d.is_none() {
        return [[ONE; SIDE]; SIDE];
    }
    // Twice as many lakes to an area are root two closer.
    let near = |step: i32| (root(step as i64 * step as i64 * 256 / d.frequency as i64) as i32).max(4);
    let mut out = [[DRY - level(d.size); SIDE]; SIDE];
    for (k, (step, high)) in HILLS.into_iter().enumerate() {
        // Shifted, or all of them would have their corners in the same places.
        let off = hash(s.seed, 260 + k as u32, 0, 0);
        let (x, y) = (a.x0 + pick(off, 0, 4096), a.y0 + pick(off, 16, 4096));
        hills(s.seed, 240 + k as u32, x, y, 1, near(step), high, &mut out);
    }
    let (px, py) = pond(s);
    let (x, y) = (0.clamp(a.x0, a.x1 - 1) as i64, 0.clamp(a.y0, a.y1 - 1) as i64);
    if x * x + y * y > START.1 * START.1 {
        return out;
    }
    for (j, line) in out.iter_mut().enumerate() {
        for (i, h) in line.iter_mut().enumerate() {
            let (x, y) = ((a.x0 + i as i32) as i64, (a.y0 + j as i32) as i64);
            let r = root(x * x + y * y);
            if r >= START.1 {
                continue;
            }
            let up = (START.1 - r) * ONE as i64 / START.1;
            let ragged = *h as i64;
            *h += (START.0 as i64 * up >> 16) as i32;
            // Close by nothing is under water but the pond.
            if r < 150 {
                *h = (*h).max(((150 - r) * 200) as i32);
            }
            let (dx, dy) = (x - px as i64, y - py as i64);
            let to = root((dx * dx + dy * dy) * 256);
            let rim = POND.1 * 16 + (ragged >> 9).clamp(-64, 64);
            if to < rim {
                *h = ((to - rim) * 60) as i32 - 1;
            }
        }
    }
    out
}

/// How much higher the water stands with lakes of that size.
fn level(size: u16) -> i32 {
    (root(size as i64 * 256) as i32 - 256) * 60
}
