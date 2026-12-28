//! Ore and wells. The world is cut into squares, a grid for each kind, and a
//! square has one patch or none, so one need only ask the squares around a
//! place. Near the origin lie the patches one begins with, and no others.

use crate::noise::{hash, pick, root, value};
use crate::{Area, Dial, Kind, Settings, TILES};

/// Ore of one kind, or a field of wells.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Patch {
    /// No other patch of a map has it, and [`patch`] finds it again by it.
    pub id: u64,
    pub kind: Kind,
    /// One of those a player begins with.
    pub first: bool,
    /// The tile in its middle.
    pub x: i32,
    pub y: i32,
    /// Nothing of it is further from its middle than so many tiles.
    pub reach: i32,
    /// Where it ends if its rim were a circle, in 1/16 tile.
    radius: i32,
    /// Content of the tile in the middle, or the usual yield of a well.
    peak: u32,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Well {
    /// The tile in its middle.
    pub x: i32,
    pub y: i32,
    /// In percent of a usual one.
    pub percent: u32,
}

/// What lies in the ground of a chunk.
#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Ground {
    /// For each tile what is there: a [`Kind`] plus one, 0 for nothing.
    pub kind: [u8; TILES],
    pub amount: [u32; TILES],
    pub wells: Vec<Well>,
}

/// What makes one kind different from another, on an ordinary map.
struct Rule {
    /// Side of a square, and in how many of 256 of them there is a patch.
    square: i32,
    share: i32,
    /// Of an ordinary patch, in 1/16 tile, and content of its middle.
    radius: i32,
    peak: u32,
    /// Where one begins: the same, or 0 for none.
    first_radius: i32,
    first_peak: u32,
}

const RULES: [Rule; 6] = [
    Rule { square: 300, share: 200, radius: 288, peak: 1600, first_radius: 224, first_peak: 900 },
    Rule { square: 300, share: 200, radius: 272, peak: 1500, first_radius: 200, first_peak: 800 },
    Rule { square: 320, share: 200, radius: 272, peak: 1500, first_radius: 208, first_peak: 800 },
    Rule { square: 360, share: 190, radius: 224, peak: 1200, first_radius: 168, first_peak: 700 },
    Rule { square: 520, share: 170, radius: 144, peak: 900, first_radius: 0, first_peak: 0 },
    Rule { square: 460, share: 170, radius: 192, peak: 100, first_radius: 0, first_peak: 0 },
];
/// Around the origin there is nothing but what one begins with.
const START: i32 = 150;
/// Twice the content after so many tiles.
const RICHER: i64 = 1200;
/// The rim strays from a circle by at most this share of its radius, in 1/256.
const RAGGED: i32 = 96;
/// A patch is from this to this times as wide as an ordinary one, in 1/256.
const SMALLEST: i32 = 192;
const LARGEST: i32 = 320;
/// Wells stand on a grid as wide as this, one or none to a square.
const APART: i32 = 7;
const BY_SQUARE: u64 = 1 << 63;
const HALF: u32 = 28;

fn salt(kind: Kind, what: u32) -> u32 {
    kind as u32 * 16 + what
}

/// The side of a kind's squares with that many places to an area.
fn square(r: &Rule, d: Dial) -> i32 {
    (root(r.square as i64 * r.square as i64 * 256 / d.frequency.max(1) as i64) as i32).clamp(32, 8192)
}

fn scaled(radius: i32, d: Dial) -> i32 {
    (radius as i64 * root(d.size as i64 * 256) / 256) as i32
}

fn bound(radius: i32) -> i32 {
    radius * (256 + RAGGED) / 256 / 16 + 2
}

fn in_square(s: &Settings, kind: Kind, i: i32, j: i32) -> Option<Patch> {
    let (r, d) = (&RULES[kind as usize], s.ores[kind as usize]);
    let h = hash(s.seed, salt(kind, 0), i, j);
    if (h & 255) as i32 >= r.share || d.is_none() {
        return None;
    }
    let side = square(r, d);
    let (x, y) = (i * side + pick(h, 8, side), j * side + pick(h, 24, side));
    let far = root(x as i64 * x as i64 + y as i64 * y as i64);
    let radius = scaled(r.radius * (SMALLEST + pick(h, 40, LARGEST - SMALLEST)) / 256, d);
    if far < (START + bound(radius)) as i64 || radius < 16 {
        return None;
    }
    let peak = r.peak as i64 * d.richness as i64 * (RICHER + far) / RICHER / 256;
    let half = |v: i32| v as u32 as u64 & ((1 << HALF) - 1);
    let id = BY_SQUARE | (kind as u64) << (2 * HALF) | half(j) << HALF | half(i);
    Some(Patch { id, kind, first: false, x, y, reach: bound(radius), radius, peak: peak.min(u32::MAX as i64) as u32 })
}

/// The patches one begins with: a ring of them, in an order the seed chooses.
fn first(s: &Settings, kind: Kind) -> Option<Patch> {
    let (r, d) = (&RULES[kind as usize], s.ores[kind as usize]);
    if r.first_radius == 0 || d.is_none() {
        return None;
    }
    // Eight directions, two to each kind, so that none lies on another.
    const WAYS: [(i32, i32); 8] = [(64, 0), (45, 45), (0, 64), (-45, 45), (-64, 0), (-45, -45), (0, -64), (45, -45)];
    let turn = hash(s.seed, 200, 0, 0);
    let h = hash(s.seed, salt(kind, 1), 0, 0);
    let (wx, wy) = WAYS[(kind as i32 * 2 + pick(turn, 0, 8)) as usize & 7];
    let far = 56 + pick(h, 0, 24);
    let radius = scaled(r.first_radius * (224 + pick(h, 16, 64)) / 256, d).min(START * 8);
    let peak = r.first_peak as i64 * d.richness as i64 / 256;
    Some(Patch { id: kind as u64, kind, first: true, x: wx * far / 64, y: wy * far / 64, reach: bound(radius), radius, peak: peak as u32 })
}

/// The most that [`Patch::reach`] is with these settings, by [`Kind`].
pub fn reach(s: &Settings) -> [i32; 6] {
    std::array::from_fn(|k| {
        let r = &RULES[k];
        bound(scaled(r.radius * LARGEST / 256, s.ores[k])).max(bound(scaled(r.first_radius * 288 / 256, s.ores[k]).min(START * 8)))
    })
}

/// Calls `f` with every patch that may reach into `a`, first those one begins with.
pub fn patches(s: &Settings, a: Area, mut f: impl FnMut(Patch)) {
    let most = reach(s);
    for kind in Kind::ALL {
        let (r, d) = (&RULES[kind as usize], s.ores[kind as usize]);
        if d.is_none() {
            continue;
        }
        let near = |p: &Patch| p.x + p.reach >= a.x0 && p.x - p.reach < a.x1 && p.y + p.reach >= a.y0 && p.y - p.reach < a.y1;
        first(s, kind).filter(near).into_iter().for_each(&mut f);
        let (side, most) = (square(r, d), most[kind as usize]);
        for j in (a.y0 - most).div_euclid(side)..=(a.y1 - 1 + most).div_euclid(side) {
            for i in (a.x0 - most).div_euclid(side)..=(a.x1 - 1 + most).div_euclid(side) {
                in_square(s, kind, i, j).filter(near).into_iter().for_each(&mut f);
            }
        }
    }
}

/// The patch [`patches`] gave this id, with the same settings.
pub fn patch(s: &Settings, id: u64) -> Option<Patch> {
    let kind = *Kind::ALL.get((id >> if id & BY_SQUARE != 0 { 2 * HALF } else { 0 } & 0x7F) as usize)?;
    if id & BY_SQUARE == 0 {
        return first(s, kind).filter(|p| p.id == id);
    }
    let half = |v: u64| (v as u32) << (32 - HALF);
    in_square(s, kind, half(id) as i32 >> (32 - HALF), half(id >> HALF) as i32 >> (32 - HALF)).filter(|p| p.id == id)
}

impl Patch {
    /// What it has on a tile, 0 if it does not cover it.
    fn content(&self, s: &Settings, x: i32, y: i32) -> u32 {
        let (dx, dy) = ((x - self.x) as i64, (y - self.y) as i64);
        let off = dx * dx + dy * dy;
        if off > self.reach as i64 * self.reach as i64 {
            return 0;
        }
        let salt = salt(self.kind, 2);
        let stray = (value(s.seed, salt, x, y, 13) * 2 + value(s.seed, salt + 1, x, y, 5)) / 3;
        let rim = self.radius as i64 * (65536 * 256 + stray as i64 * RAGGED as i64) >> 24;
        let off = root(off * 256);
        if off >= rim {
            return 0;
        }
        (self.peak as i64 * (rim - off) / rim).max(1) as u32
    }

    /// Calls `f` for each tile of `a` it covers, with its place in `a` row by
    /// row and what is there. Nothing if it is a field of wells. What else lies
    /// there does not matter.
    pub fn tiles(&self, s: &Settings, a: Area, mut f: impl FnMut(usize, u32)) {
        if self.kind == Kind::Oil {
            return;
        }
        for y in a.y0.max(self.y - self.reach)..a.y1.min(self.y + self.reach + 1) {
            for x in a.x0.max(self.x - self.reach)..a.x1.min(self.x + self.reach + 1) {
                let n = self.content(s, x, y);
                if n > 0 {
                    f((y - a.y0) as usize * (a.x1 - a.x0) as usize + (x - a.x0) as usize, n);
                }
            }
        }
    }
}

/// Calls `f` with each well of a field whose middle is in `a`.
pub fn wells(s: &Settings, p: &Patch, a: Area, mut f: impl FnMut(Well)) {
    if p.kind != Kind::Oil {
        return;
    }
    let (x0, x1) = (a.x0.max(p.x - p.reach), a.x1.min(p.x + p.reach + 1));
    let (y0, y1) = (a.y0.max(p.y - p.reach), a.y1.min(p.y + p.reach + 1));
    if x0 >= x1 || y0 >= y1 {
        return;
    }
    for j in y0.div_euclid(APART)..=(y1 - 1).div_euclid(APART) {
        for i in x0.div_euclid(APART)..=(x1 - 1).div_euclid(APART) {
            let h = hash(s.seed, salt(p.kind, 4), i, j);
            // It is three tiles wide and keeps clear of the next.
            let (x, y) = (i * APART + 1 + pick(h, 8, APART - 3), j * APART + 1 + pick(h, 24, APART - 3));
            let (dx, dy) = ((x - p.x) as i64, (y - p.y) as i64);
            let inside = (dx * dx + dy * dy) * 256 < p.radius as i64 * p.radius as i64;
            if inside && h & 255 < 72 && x >= x0 && x < x1 && y >= y0 && y < y1 {
                f(Well { x, y, percent: (p.peak as i64 * (128 + pick(h, 40, 256)) as i64 / 256) as u32 });
            }
        }
    }
}

/// The ground of a chunk, all patches together. Where they meet, a tile belongs
/// to the richer.
pub fn chunk(s: &Settings, cx: i32, cy: i32) -> Ground {
    let a = Area::chunk(cx, cy);
    let mut out = Ground { kind: [0; TILES], amount: [0; TILES], wells: Vec::new() };
    patches(s, a, |p| {
        p.tiles(s, a, |at, n| {
            if n > out.amount[at] {
                out.amount[at] = n;
                out.kind[at] = p.kind as u8 + 1;
            }
        });
        wells(s, &p, a, |w| out.wells.push(w));
    });
    out
}
