//! Camps of creatures. A camp is a round of land; what stands in it stands on a
//! grid that all camps share, a nest and a worm at most to a square, so nothing
//! ever stands in something else, not even where two camps meet.

use crate::noise::{hash, pick, root};
use crate::water::height;
use crate::{Area, Settings};

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
#[repr(u8)]
pub enum Dweller {
    Biters,
    Spitters,
    SmallWorm,
    MediumWorm,
    BigWorm,
    HugeWorm,
}

impl Dweller {
    /// By the numbers these have elsewhere.
    pub const ALL: [Dweller; 6] =
        [Dweller::Biters, Dweller::Spitters, Dweller::SmallWorm, Dweller::MediumWorm, Dweller::BigWorm, Dweller::HugeWorm];

    /// As the prototypes call it.
    pub fn name(self) -> &'static str {
        ["biter-spawner", "spitter-spawner", "small-worm-turret", "medium-worm-turret", "big-worm-turret", "behemoth-worm-turret"][self as usize]
    }
}

/// A nest or a worm, by the tile in its middle.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub struct Nest {
    pub x: i32,
    pub y: i32,
    pub what: Dweller,
}

/// No nest is nearer to the start.
const CLEAR: i64 = 150;
/// A camp or none in each square so wide; in so many of 256 of them close to the
/// start, and in so many from `FULL` tiles on.
const SQUARE: i64 = 200;
const SHARE: (i64, i64) = (112, 242);
const FULL: i64 = 1000;
/// Nests of an ordinary camp a kilotile out: so many, and so many more that grow
/// with the square of the distance. No farther out than this does it grow.
const NESTS: (i64, i64) = (4, 7);
const LARGEST: i64 = 2900;
/// A nest is so wide, and so much is kept free for a worm.
const NEST_WIDE: i32 = 5;
const WORM_WIDE: i32 = 3;
/// The squares what is in a camp stands on, and in how many of 256 is a nest.
/// Both go into one, side by side.
const STEP: i32 = NEST_WIDE + WORM_WIDE;
const NEST: i32 = 160;
/// From here on, on average, worms are of the next kind.
const WORMS: [i64; 3] = [750, 1900, 2800];

/// The middle of a camp and the square of its radius, in tiles.
struct Camp {
    x: i32,
    y: i32,
    round: i64,
}

fn camp(s: &Settings, side: i32, i: i32, j: i32) -> Option<Camp> {
    let h = hash(s.seed, 300, i, j);
    let (x, y) = (i * side + pick(h, 16, side), j * side + pick(h, 32, side));
    let far = away(x, y);
    let share = SHARE.0 + (SHARE.1 - SHARE.0) * far.min(FULL) / FULL;
    if (h & 255) as i64 >= share || far < CLEAR {
        return None;
    }
    let r = far.min(LARGEST);
    // In 1/256 of a nest; from a tenth to nearly twice the usual.
    let nests = (128 + (NESTS.0 * r + NESTS.1 * r * r / 1000) * 256 / 1000) * (26 + pick(h, 48, 461)) as i64 / 256;
    let tiles = nests * (STEP * STEP) as i64 / NEST as i64 * s.nests.size as i64 / 256;
    Some(Camp { x, y, round: (tiles * 81 / 256).max(16) })
}

fn away(x: i32, y: i32) -> i64 {
    root(x as i64 * x as i64 + y as i64 * y as i64)
}

/// Calls `f` with all that stands with its middle in `a`.
pub fn nests(s: &Settings, a: Area, mut f: impl FnMut(Nest)) {
    let d = s.nests;
    if d.is_none() {
        return;
    }
    let side = (root(SQUARE * SQUARE * 256 / d.frequency as i64) as i32).max(32);
    let most = NESTS.0 * LARGEST + NESTS.1 * LARGEST * LARGEST / 1000;
    let most = most / 1000 * 2 * (STEP * STEP) as i64 * d.size as i64 / 256 * 81 / NEST as i64;
    let reach = root(most) as i32 * 5 / 4 + STEP;
    let mut camps = Vec::new();
    for j in (a.y0 - reach).div_euclid(side)..=(a.y1 - 1 + reach).div_euclid(side) {
        for i in (a.x0 - reach).div_euclid(side)..=(a.x1 - 1 + reach).div_euclid(side) {
            camps.extend(camp(s, side, i, j).filter(|c| {
                let (dx, dy) = ((c.x - c.x.clamp(a.x0, a.x1)) as i64, (c.y - c.y.clamp(a.y0, a.y1)) as i64);
                let near = root(c.round) * 5 / 4 + STEP as i64;
                dx * dx + dy * dy <= near * near
            }));
        }
    }
    if camps.is_empty() {
        return;
    }
    for j in a.y0.div_euclid(STEP)..=(a.y1 - 1).div_euclid(STEP) {
        // Each row begins elsewhere, or one would see the squares.
        let shift = pick(hash(s.seed, 303, j, 0), 0, STEP);
        for i in (a.x0 - shift).div_euclid(STEP)..=(a.x1 - 1 - shift).div_euclid(STEP) {
            let h = hash(s.seed, 301, i, j);
            // The rim is ragged: a square counts as nearer or further than it is.
            let blur = 176 + pick(h, 48, 161) as i64;
            let (x, y) = (i * STEP + shift, j * STEP);
            let (mx, my) = (x + STEP / 2, y + STEP / 2);
            if camps.iter().any(|c| ((mx - c.x) as i64).pow(2) + ((my - c.y) as i64).pow(2) < c.round * blur / 256) {
                square(s, x, y, h, |n| if a.has(n.x, n.y) { f(n) });
            }
        }
    }
}

/// What stands on one square of a camp.
fn square(s: &Settings, x0: i32, y0: i32, h: u64, mut f: impl FnMut(Nest)) {
    let far = away(x0 + STEP / 2, y0 + STEP / 2);
    // The nest goes into a corner; along one side of it the worm has room.
    let corner = |bit: u32| if h >> bit & 1 == 0 { 0 } else { STEP - NEST_WIDE };
    let (u, v) = (corner(0), corner(1));
    if (h >> 32 & 255) < NEST as u64 {
        let what = if h >> 40 & 1 == 0 { Dweller::Biters } else { Dweller::Spitters };
        stand(s, Nest { x: x0 + u + NEST_WIDE / 2, y: y0 + v + NEST_WIDE / 2, what }, NEST_WIDE, far, &mut f);
    }
    // One to a nest from 1200 tiles on, about half as many at the start.
    let more = hash(s.seed, 302, x0, y0);
    if ((more & 255) as i64) < NEST as i64 * (1500 + far.min(1200)) / 2700 {
        let other = |at: i32| if at == 0 { NEST_WIDE } else { 0 };
        let along = pick(more, 24, STEP - WORM_WIDE + 1);
        let (x, y) = if h >> 41 & 1 == 0 { (other(u), along) } else { (along, other(v)) };
        // Some worms live further in than they should, some further out.
        let seems = far * (216 + pick(more, 48, 81)) as i64 / 256;
        let what = Dweller::ALL[2 + WORMS.iter().filter(|w| seems >= **w).count()];
        stand(s, Nest { x: x0 + x + WORM_WIDE / 2, y: y0 + y + WORM_WIDE / 2, what }, WORM_WIDE, far, &mut f);
    }
}

/// Unless its feet would get wet, or it would be too near.
fn stand(s: &Settings, n: Nest, wide: i32, far: i64, f: &mut impl FnMut(Nest)) {
    let r = wide / 2;
    if far >= CLEAR && [(-r, -r), (r, -r), (-r, r), (r, r)].iter().all(|(x, y)| height(s, n.x + x, n.y + y) >= 0) {
        f(n);
    }
}
