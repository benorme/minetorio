//! Cliffs. They run along lines of one height, as on a map, with gaps in them.
//! A piece fills a square of 4 by 4 tiles and joins the next in the middle of a
//! side. Whether a line crosses a side follows from the side alone, so the pieces
//! of two squares, or of two chunks, always meet.

use crate::noise::{closer, doublings, hash, pick, points, Layer};
use crate::water::corners;
use crate::{Settings, SIDE};
use tp_base::{Pos, FX};

/// Tiles along the square of a piece.
pub const PIECE: i32 = 4;
const PIECES: usize = SIDE / PIECE as usize;
/// Corners of these squares along a chunk.
const CORNERS: usize = PIECES + 1;

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub struct Cliff {
    /// The corner in the middle of its square: tiles before it and tiles after it.
    pub x: i32,
    pub y: i32,
    /// By the numbers of [`RUNS`].
    pub run: u8,
}

impl Cliff {
    /// In the units of the core. Half a tile south of the corner: what stands in
    /// the way of others is one tile high, and two wide.
    pub fn at(&self) -> Pos {
        Pos::new(self.x * FX, self.y * FX + FX / 2)
    }
}

/// Where a cliff comes from and where it goes to, north, east, south and west by
/// 0 to 3; at 4 it begins or ends. Low ground is to its right.
pub const RUNS: [(u8, u8); 20] = [
    (0, 1), (0, 2), (0, 3), (0, 4), (1, 0), (1, 2), (1, 3), (1, 4), (2, 0), (2, 1), (2, 3), (2, 4), (3, 0), (3, 1), (3, 2), (3, 4), (4, 0), (4, 1), (4, 2), (4, 3),
];

/// The first line so high above the water, and the next ones so much higher.
const LINES: (i32, i32) = (18000, 38000);
/// Hills narrower than this do not bend them.
const SMOOTH: i32 = 80;
/// Where this field is lower, there is a gap.
const GAPS: [(i32, i32); 3] = [(260, 30000), (70, 50000), (18, 16000)];
const OPEN: i32 = 1500;
/// And so much lower for rows of twice the size.
const LONGER: i32 = 6400;
/// None is nearer to the start.
const CLEAR: i64 = 310;

/// All in a chunk, square by square, row by row.
pub(crate) fn cliffs(s: &Settings, cx: i32, cy: i32) -> Vec<Cliff> {
    let mut out = Vec::new();
    let d = s.cliffs;
    if d.is_none() {
        return out;
    }
    let (x0, y0) = (cx * SIDE as i32, cy * SIDE as i32);
    let far = |v: i32| (v + SIDE as i32).max(-v) as i64;
    if far(x0) * far(x0) + far(y0) * far(y0) < CLEAR * CLEAR {
        return out;
    }
    let high = corners::<CORNERS>(s, x0, y0, PIECE, SMOOTH);
    // Where lakes are closer the land is steeper, and has more steps too.
    let apart = closer(LINES.1, s.water.frequency.max(16)) as i64 * 256 / d.frequency as i64;
    let apart = apart.clamp(400, 1 << 24) as i32;
    // The line below a corner; whether two corners have one between them.
    let line = high.map(|r| r.map(|h| (h - LINES.0).div_euclid(apart).max(-1)));
    if line.iter().flatten().all(|l| *l == line[0][0]) {
        return out;
    }
    let mut whole = [[0; CORNERS]; CORNERS];
    let of = GAPS.iter().enumerate().map(|(k, (step, high))| {
        let off = hash(s.seed, 610 + k as u32, 0, 0);
        Layer { salt: 600 + k as u32, shift: (pick(off, 0, 4096), pick(off, 16, 4096)), step: *step, high: *high }
    });
    points(s.seed, of, x0, y0, PIECE, &mut whole);
    let open = OPEN - doublings(d.size) * (LONGER / 256);
    for j in 0..PIECES {
        for i in 0..PIECES {
            // Clockwise from the north-west; side k lies between corners k and k + 1.
            let at = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)];
            let (mut from, mut to) = (4, 4);
            for k in 0..4 {
                let ((aj, ai), (bj, bi)) = (at[k], at[(k + 1) % 4]);
                let (a, b) = (line[aj][ai], line[bj][bi]);
                if a == b || (whole[aj][ai] + whole[bj][bi]) / 2 < open {
                    continue;
                }
                let end = if a < b { &mut from } else { &mut to };
                if *end == 4 {
                    *end = k as u8;
                }
            }
            if let Some(run) = RUNS.iter().position(|r| *r == (from, to)) {
                let (x, y) = (x0 + i as i32 * PIECE + PIECE / 2, y0 + j as i32 * PIECE + PIECE / 2);
                if x as i64 * x as i64 + y as i64 * y as i64 >= CLEAR * CLEAR {
                    out.push(Cliff { x, y, run: run as u8 });
                }
            }
        }
    }
    out
}
