//! How high the land lies. What is below nothing is under water. Lengths are
//! tiles, heights of [`ONE`], and a height means nothing but its sign and that
//! deep water is lower than shallow.

use crate::noise::{closer, doublings, hash, layers, pick, points, root, Layer, ONE};
use crate::{Area, Settings, SIDE};

/// Hills of all sizes: how wide, and how high.
const HILLS: [(i32, i32); 8] = [(1300, 40000), (660, 66000), (330, 54000), (165, 33000), (83, 19000), (41, 5000), (20, 4600), (9, 1400)];
/// The land lies this high before there are hills on it.
const DRY: i32 = 12500;
/// The water stands so much higher for lakes of twice the size.
const RISE: i32 = 20480;
/// Around the start it lies higher, by so much in the middle and nothing so far out.
const START: (i32, i64) = (40000, 700);
/// A pond near the start: how far from it, and how wide it is from its middle.
const POND: (i32, i64) = (70, 20);
/// Its bays and headlands: how wide, and how far they reach, in 1/16 tile as heights go.
const BAYS: [(i32, i32); 3] = [(27, 420), (13, 200), (6, 70)];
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
    relief::<SIDE, 5>(s, a.x0, a.y0)
}

/// Of one tile.
pub fn height(s: &Settings, x: i32, y: i32) -> i32 {
    relief::<1, 2>(s, x, y)[0][0]
}

/// `N` by `N` places `apart` tiles from each other, without hills narrower than `least`.
pub(crate) fn corners<const N: usize>(s: &Settings, x0: i32, y0: i32, apart: i32, least: i32) -> [[i32; N]; N] {
    let mut out = [[DRY - level(s.water.size); N]; N];
    points(s.seed, waves(s, least), x0, y0, apart, &mut out);
    start(s, x0, y0, apart, &mut out);
    out
}

/// Hills no narrower than `least`, as wide as they are where lakes are as many as usual.
fn waves(s: &Settings, least: i32) -> impl Iterator<Item = Layer> + '_ {
    let near = move |step: i32| closer(step, s.water.frequency);
    HILLS.into_iter().enumerate().filter(move |(_, l)| l.0 >= least).map(move |(k, (step, high))| {
        // Shifted, or all of them would have their corners in the same places.
        let off = hash(s.seed, 260 + k as u32, 0, 0);
        Layer { salt: 240 + k as u32, shift: (pick(off, 0, 4096), pick(off, 16, 4096)), step: near(step), high }
    })
}

fn relief<const N: usize, const M: usize>(s: &Settings, x0: i32, y0: i32) -> [[i32; N]; N] {
    if s.water.is_none() {
        return [[ONE; N]; N];
    }
    let mut out = [[DRY - level(s.water.size); N]; N];
    layers::<N, M>(s.seed, waves(s, 0), x0, y0, &mut out);
    start(s, x0, y0, 1, &mut out);
    out
}

/// The land around the start, and its pond.
fn start<const N: usize>(s: &Settings, x0: i32, y0: i32, apart: i32, out: &mut [[i32; N]; N]) {
    let to = (N as i32 - 1) * apart;
    let (x, y) = (0.clamp(x0, x0 + to) as i64, 0.clamp(y0, y0 + to) as i64);
    if x * x + y * y > START.1 * START.1 {
        return;
    }
    let (px, py) = pond(s);
    // Its shore is worked out where it can be alone, which few chunks are.
    let mut shore = [[0; N]; N];
    let off = |p: i32, from: i32| (p - p.clamp(from, from + to)).abs() as i64;
    if off(px, x0).max(off(py, y0)) < 3 * POND.1 {
        let bays = BAYS.iter().enumerate().map(|(k, (step, high))| Layer { salt: 230 + k as u32, shift: (0, 0), step: *step, high: *high });
        // Counted from its middle, so that it comes to the same whoever asks.
        points(s.seed, bays, x0 - px, y0 - py, apart, &mut shore);
    }
    for (j, line) in out.iter_mut().enumerate() {
        for (i, h) in line.iter_mut().enumerate() {
            let (x, y) = ((x0 + i as i32 * apart) as i64, (y0 + j as i32 * apart) as i64);
            let r = root(x * x + y * y);
            if r >= START.1 {
                continue;
            }
            let up = (START.1 - r) * ONE as i64 / START.1;
            *h += (START.0 as i64 * up >> 16) as i32;
            // Close by nothing is under water but the pond.
            if r < 150 {
                *h = (*h).max(((150 - r) * 200) as i32);
            }
            let (dx, dy) = (x - px as i64, y - py as i64);
            let to = root((dx * dx + dy * dy) * 256);
            let rim = POND.1 * 16 + shore[j][i] as i64;
            if to < rim {
                *h = ((to - rim) * 60) as i32 - 1;
            }
        }
    }
}

/// How much higher the water stands with lakes of that size.
fn level(size: u16) -> i32 {
    doublings(size) * (RISE / 256)
}
