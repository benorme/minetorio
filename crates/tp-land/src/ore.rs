//! Ore and wells. The world is cut into squares, a grid for each kind, and a
//! square has one patch or none, so one need only ask the squares around a
//! place. Near the origin lie the patches one begins with, and no others.

use crate::noise::{hash, hills, pick, root, way};
use crate::{Area, Dial, Kind, Settings, GENERATIONS, SIDE, TILES};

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
    /// Content of the tile in the middle; for wells, what one there has more
    /// than one at the rim.
    peak: u32,
    /// Percent of a well at the rim.
    least: u32,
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

/// What makes one kind different from another, on an ordinary map. A patch is a
/// cone, and all cones of a kind are equally steep: a wide patch is a rich one.
struct Rule {
    /// Side of a square, and in how many of 256 of them there is a patch; and in
    /// how many of those where its middle would be [`NEAR`] the start.
    square: i32,
    share: i32,
    near: i32,
    /// Its middle keeps this far from the rim of its square, in 1/256 of the
    /// side: patches that must not come close to each other.
    apart: i32,
    /// Of an ordinary patch far out, in 1/16 tile.
    radius: i32,
    /// How much more a tile has than one that is a tile further out. For wells,
    /// percent.
    steep: i32,
    /// How far the rim strays from a circle, in 1/256 of `RAGGED`.
    ragged: i32,
    /// Where one begins: the same, or 0 for none.
    first_radius: i32,
    first_steep: i32,
    first_ragged: i32,
    /// How far off its middle is at least, and how much further it can be.
    first_far: (i32, i32),
    /// None other has its middle nearer than this.
    least: i32,
}

/// By generation, then by kind.
const RULES: [[Rule; 6]; GENERATIONS] = [
    [
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 358, steep: 742, ragged: 350, first_radius: 248, first_steep: 97, first_ragged: 350, first_far: (44, 53), least: 0 },
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 333, steep: 700, ragged: 350, first_radius: 190, first_steep: 177, first_ragged: 350, first_far: (36, 53), least: 0 },
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 296, steep: 935, ragged: 290, first_radius: 157, first_steep: 243, first_ragged: 290, first_far: (42, 53), least: 0 },
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 236, steep: 950, ragged: 240, first_radius: 134, first_steep: 248, first_ragged: 240, first_far: (40, 53), least: 0 },
        Rule { square: 816, share: 176, near: 176, apart: 50, radius: 262, steep: 945, ragged: 240, first_radius: 0, first_steep: 0, first_ragged: 0, first_far: (0, 0), least: 200 },
        Rule { square: 300, share: 57, near: 57, apart: 0, radius: 350, steep: 15, ragged: 0, first_radius: 0, first_steep: 0, first_ragged: 0, first_far: (0, 0), least: 280 },
    ],
    [
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 358, steep: 742, ragged: 350, first_radius: 239, first_steep: 98, first_ragged: 350, first_far: (40, 64), least: 0 },
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 333, steep: 700, ragged: 350, first_radius: 180, first_steep: 185, first_ragged: 230, first_far: (40, 66), least: 0 },
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 308, steep: 935, ragged: 290, first_radius: 164, first_steep: 240, first_ragged: 230, first_far: (40, 56), least: 0 },
        Rule { square: 300, share: 68, near: 68, apart: 0, radius: 246, steep: 950, ragged: 240, first_radius: 127, first_steep: 238, first_ragged: 180, first_far: (40, 76), least: 0 },
        Rule { square: 816, share: 152, near: 256, apart: 16, radius: 250, steep: 945, ragged: 240, first_radius: 0, first_steep: 0, first_ragged: 0, first_far: (0, 0), least: 165 },
        Rule { square: 300, share: 57, near: 75, apart: 0, radius: 350, steep: 15, ragged: 0, first_radius: 0, first_steep: 0, first_ragged: 0, first_far: (0, 0), least: 180 },
    ],
];
/// Around the origin there is nothing but what one begins with.
const START: i32 = 142;
/// Most of what one begins with is not much further off than it must be, and
/// little is far: the nearer of two throws. One throw, and all is as likely.
const NEARER: [bool; GENERATIONS] = [false, true];
/// It has from this to so much more times the usual radius, in 1/256.
const FIRST_WIDE: [(i32, i32); GENERATIONS] = [(222, 68), (230, 52)];
/// A patch so many tiles out is half as wide as those far out.
const NARROW: i64 = 130;
/// And next to the start, nearer than the first, narrower still: nothing would be
/// left of one so far out as the second.
const SCANT: [(i64, i64); GENERATIONS] = [(260, 20), (375, -125)];
/// So far from the start there may be more of a kind than further out, tiles.
const NEAR: i64 = 450;
/// From here on what a patch has grows with its distance.
const RICHER: i64 = 2150;
/// The rim strays from a circle in waves so many tiles wide and, in 1/16 tile, so high.
const RAGGED: [(i32, i32); 3] = [(22, 130), (10, 80), (4, 40)];
/// But by no more than this.
const STRAYS: i32 = 176;
/// A patch has from this to this times the area of an ordinary one, in 1/256.
const SMALLEST: i32 = 87;
const LARGEST: i32 = 448;
/// A pumpjack is so wide, and no two may stand in each other.
const PUMP: i32 = 3;
/// Squares so wide have a well somewhere in them, so many of 1024 of them. As
/// measured, wells are strewn at random but for that.
const SQUARE: i32 = 4;
const WELLS: u64 = 150;
/// Percent of a well at the rim of its field.
const POOREST: i64 = 70;
const BY_SQUARE: u64 = 1 << 63;
const HALF: u32 = 28;

fn rule(s: &Settings, kind: Kind) -> &'static Rule {
    &RULES[s.generation as usize][kind as usize]
}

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
    (radius + STRAYS) / 16 + 2
}

fn in_square(s: &Settings, kind: Kind, i: i32, j: i32) -> Option<Patch> {
    let (r, d) = (rule(s, kind), s.ores[kind as usize]);
    let h = hash(s.seed, salt(kind, 0), i, j);
    if (h & 255) as i32 >= r.share.max(r.near) || d.is_none() {
        return None;
    }
    let side = square(r, d);
    let apart = side * r.apart / 256;
    let (x, y) = (i * side + apart + pick(h, 8, side - 2 * apart), j * side + apart + pick(h, 24, side - 2 * apart));
    let far = root(x as i64 * x as i64 + y as i64 * y as i64);
    if (h & 255) as i32 >= if far < NEAR { r.near } else { r.share } {
        return None;
    }
    let scant = SCANT[s.generation as usize];
    let wide = r.radius as i64 * root((SMALLEST + pick(h, 40, LARGEST - SMALLEST)) as i64 * 256) / 256;
    let wide = wide * far / (far + NARROW) * (far.min(scant.0) - scant.1).max(0) / (scant.0 - scant.1);
    let radius = scaled(wide as i32, d);
    if far < ((START + bound(radius)) as i64).max(r.least as i64).max(s.least[kind as usize] as i64) || radius < 16 {
        return None;
    }
    let peak = peak(r.steep, radius, d, far.max(RICHER));
    let least = (POOREST * d.richness as i64 / 256 * far.max(RICHER) / RICHER).min(u32::MAX as i64) as u32;
    let half = |v: i32| v as u32 as u64 & ((1 << HALF) - 1);
    let id = BY_SQUARE | (kind as u64) << (2 * HALF) | half(j) << HALF | half(i);
    Some(Patch { id, kind, first: false, x, y, reach: bound(radius), radius, peak, least })
}

/// Content of the middle of a patch, `far` out.
fn peak(steep: i32, radius: i32, d: Dial, far: i64) -> u32 {
    (steep as i64 * radius as i64 * d.richness as i64 / 4096 * far / RICHER).min(u32::MAX as i64) as u32
}

/// A place so far from the start, in one of five directions that the seed turns.
/// The pond has the first, and what one begins with the others.
pub fn around(s: &Settings, which: i32, far: i32) -> (i32, i32) {
    let h = hash(s.seed, 200, 0, 0);
    let sway = pick(hash(s.seed, 201, which, 0), 0, 5000) - 2500;
    let (x, y) = way(pick(h, 0, 65536) + which * 65536 / 5 + sway);
    (x * far / 256, y * far / 256)
}

/// The patches one begins with, in an order the seed chooses.
fn first(s: &Settings, kind: Kind) -> Option<Patch> {
    let (r, d) = (rule(s, kind), s.ores[kind as usize]);
    if r.first_radius == 0 || d.is_none() {
        return None;
    }
    let h = hash(s.seed, salt(kind, 1), 0, 0);
    let order = hash(s.seed, 202, 0, 0);
    let mut which = [1, 2, 3, 4];
    for k in (1..4).rev() {
        which.swap(k, pick(order, 16 * k as u32 - 16, k as i32 + 1) as usize);
    }
    let ((least, more), wide) = (r.first_far, FIRST_WIDE[s.generation as usize]);
    let throw = pick(h, 0, more).min(if NEARER[s.generation as usize] { pick(h, 32, more) } else { more });
    let (x, y) = around(s, which[kind as usize], least + throw);
    let radius = scaled(r.first_radius * (wide.0 + pick(h, 16, wide.1)) / 256, d).min(START * 8);
    let peak = peak(r.first_steep, radius, d, RICHER);
    Some(Patch { id: kind as u64, kind, first: true, x, y, reach: bound(radius), radius, peak, least: 0 })
}

/// The most that [`Patch::reach`] is with these settings, by [`Kind`].
pub fn reach(s: &Settings) -> [i32; 6] {
    std::array::from_fn(|k| {
        let (r, d) = (rule(s, Kind::ALL[k]), s.ores[k]);
        let first = FIRST_WIDE[s.generation as usize];
        let wide = r.radius as i64 * root(LARGEST as i64 * 256) / 256;
        bound(scaled(wide as i32, d).max(scaled(r.first_radius * (first.0 + first.1) / 256, d).min(START * 8)))
    })
}

/// Calls `f` with every patch that may reach into `a`, first those one begins with.
pub fn patches(s: &Settings, a: Area, mut f: impl FnMut(Patch)) {
    let most = reach(s);
    for kind in Kind::ALL {
        let (r, d) = (rule(s, kind), s.ores[kind as usize]);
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
    /// What it has on each tile of a square of a chunk's size, 0 where it does not reach.
    fn square(&self, s: &Settings, x0: i32, y0: i32) -> [[u32; SIDE]; SIDE] {
        let (mut rim, mut out) = ([[0; SIDE]; SIDE], [[0; SIDE]; SIDE]);
        let r = rule(s, self.kind);
        let ragged = if self.first { r.first_ragged } else { r.ragged };
        for (k, (step, high)) in RAGGED.into_iter().enumerate() {
            hills(s.seed, salt(self.kind, 2 + k as u32), x0, y0, 1, step, high * ragged / 256, &mut rim);
        }
        for (j, line) in out.iter_mut().enumerate() {
            for (i, to) in line.iter_mut().enumerate() {
                let (dx, dy) = ((x0 + i as i32 - self.x) as i64, (y0 + j as i32 - self.y) as i64);
                let off = dx * dx + dy * dy;
                if off > self.reach as i64 * self.reach as i64 {
                    continue;
                }
                let rim = self.radius as i64 + rim[j][i].clamp(-STRAYS, STRAYS) as i64;
                let off = root(off * 256);
                if off < rim {
                    *to = (self.peak as i64 * (rim - off) / self.radius as i64).max(1) as u32;
                }
            }
        }
        out
    }

    /// Calls `f` for each tile of `a` it covers, with its place in `a` row by
    /// row and what is there. Nothing if it is a field of wells. What else lies
    /// there does not matter.
    pub fn tiles(&self, s: &Settings, a: Area, mut f: impl FnMut(usize, u32)) {
        if self.kind == Kind::Oil {
            return;
        }
        let (x0, x1) = (a.x0.max(self.x - self.reach), a.x1.min(self.x + self.reach + 1));
        let (y0, y1) = (a.y0.max(self.y - self.reach), a.y1.min(self.y + self.reach + 1));
        for y in (y0..y1).step_by(SIDE) {
            for x in (x0..x1).step_by(SIDE) {
                let square = self.square(s, x, y);
                for (j, line) in square.iter().enumerate().take((y1 - y) as usize) {
                    for (i, n) in line.iter().enumerate().take((x1 - x) as usize) {
                        if *n > 0 {
                            f(((y - a.y0) as usize + j) * (a.x1 - a.x0) as usize + (x - a.x0) as usize + i, *n);
                        }
                    }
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
    let well = |i: i32, j: i32| {
        let h = hash(s.seed, salt(p.kind, 4), i, j);
        (h & 1023 < WELLS).then(|| (i * SQUARE + pick(h, 10, SQUARE), j * SQUARE + pick(h, 26, SQUARE), h))
    };
    // Of two that are too near to each other one stays, whoever asks.
    let stays = |i: i32, j: i32, x: i32, y: i32, h: u64| {
        !(0..9).filter(|n| *n != 4).filter_map(|n| well(i + n % 3 - 1, j + n / 3 - 1)).any(|o| (o.0 - x).abs().max((o.1 - y).abs()) < PUMP && o.2 > h)
    };
    for j in y0.div_euclid(SQUARE)..=(y1 - 1).div_euclid(SQUARE) {
        for i in x0.div_euclid(SQUARE)..=(x1 - 1).div_euclid(SQUARE) {
            let Some((x, y, h)) = well(i, j) else { continue };
            let (dx, dy) = ((x - p.x) as i64, (y - p.y) as i64);
            let (off, rim) = (root((dx * dx + dy * dy) * 256), p.radius as i64);
            if off < rim && x >= x0 && x < x1 && y >= y0 && y < y1 && stays(i, j, x, y, h) {
                let poorest = p.least as i64;
                let percent = poorest + p.peak as i64 * (rim - off) / rim;
                f(Well { x, y, percent: (percent * (208 + pick(h, 42, 97)) as i64 / 256).clamp(1, u32::MAX as i64) as u32 });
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
