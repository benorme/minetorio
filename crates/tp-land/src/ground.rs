//! What the ground is, and what grows on it. Two broad fields say how wet the
//! land is and which way it dries out, to red desert or to sand.

use crate::noise::{self, closer, doublings, hash, pick, root, Layer};
use tp_base::{Pos, FX};
use crate::cliffs::{cliffs, Cliff, PIECE};
use crate::nests::nests;
use crate::water::{heights, DEEP};
use crate::{Area, Settings, GENERATIONS, SIDE};

/// By the numbers of [`Land::ground`]; as the prototypes call them.
pub const GROUNDS: [&str; 21] = [
    "deepwater", "water", "grass-1", "grass-2", "grass-3", "grass-4", "dirt-1", "dirt-2", "dirt-3", "dirt-4", "dirt-5", "dirt-6", "dirt-7", "dry-dirt",
    "sand-1", "sand-2", "sand-3", "red-desert-0", "red-desert-1", "red-desert-2", "red-desert-3",
];
/// By the numbers of [`Tree::kind`]: first what lives, from the wettest place to
/// the driest, then what is dead.
pub const TREES: [&str; 20] = [
    "tree-04", "tree-05", "tree-01", "tree-07", "tree-03", "tree-02", "tree-08", "tree-09", "tree-02-red", "tree-08-brown", "tree-09-brown",
    "tree-06", "tree-06-brown", "tree-08-red", "tree-09-red", "dead-grey-trunk", "dead-tree-desert", "dead-dry-hairy-tree", "dry-tree", "dry-hairy-tree",
];
const LIVING: i32 = 15;
const WATER: u8 = 1;
const SAND: u8 = 14;
/// Land no higher than this above the water is a beach, where it is not red.
const BEACH: i32 = 900;

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub struct Tree {
    pub x: i32,
    pub y: i32,
    pub kind: u8,
    /// Where on its tile it stands, in 1/256 of one: trees do not grow in rows.
    pub off: (u8, u8),
}

impl Tree {
    /// In the units of the core.
    pub fn at(&self) -> Pos {
        on_tile(self.x, self.y, self.off)
    }
}

fn on_tile(x: i32, y: i32, off: (u8, u8)) -> Pos {
    Pos::new(x * FX + off.0 as i32, y * FX + off.1 as i32)
}

/// By the numbers of [`Rock::kind`]: two of green land, one of dry land.
pub const ROCKS: [&str; 3] = ["big-rock", "huge-rock", "big-sand-rock"];

/// Has 3 by 3 tiles to itself, and no more than that of them are under it
/// wherever on the middle one it stands.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub struct Rock {
    /// The tile in its middle.
    pub x: i32,
    pub y: i32,
    pub kind: u8,
    /// Where on that tile, in 1/256 of one.
    pub off: (u8, u8),
}

impl Rock {
    /// In the units of the core.
    pub fn at(&self) -> Pos {
        on_tile(self.x, self.y, self.off)
    }
}

/// The top of a chunk.
#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Land {
    /// Row by row, a number of [`GROUNDS`].
    pub ground: [[u8; SIDE]; SIDE],
    pub trees: Vec<Tree>,
    pub rocks: Vec<Rock>,
    pub cliffs: Vec<Cliff>,
}

/// Hills of the two fields. They are wider than a map one plays on, so that no
/// two maps have the same share of grass.
const BROAD: [(i32, i32); 7] = [(3800, 65536), (1500, 52000), (600, 30000), (240, 20000), (90, 15000), (36, 10500), (13, 6500)];
/// And of the woods.
const WOODS: [(i32, i32); 4] = [(420, 24000), (130, 40000), (48, 40000), (17, 24000)];

/// Wetter than the first number is the first ground, else than the second the
/// second, and so on. Where it is wet, on the way to red desert and to sand.
const WET_RED: [(i32, u8); 3] = [(24800, 2), (6900, 3), (i32::MIN, 17)];
const WET_SAND: [(i32, u8); 8] = [(24800, 2), (16200, 4), (11000, 5), (9900, 12), (5900, 11), (1100, 10), (-1500, 8), (i32::MIN, 7)];
/// And where it is dry.
const DRY_RED: [(i32, u8); 3] = [(-15000, 18), (-25300, 19), (i32::MIN, 20)];
const DRY_SAND: [(i32, u8); 4] = [(-9200, 6), (-19500, 16), (-27500, 15), (i32::MIN, 14)];
/// Below this it is dry.
const DRY: i32 = -2450;
/// More than this of the other field is red: where it is wet, and where it is
/// dry; there, two kinds of dirt lie between red and sand.
const RED: (i32, i32) = (3000, 11500);
const DIRT: (i32, i32) = (5600, -4200);

/// Of what is wood there is so much more the wetter it is: with each step of
/// wetness, that many steps less of the woods' own field will do.
const SPARSE: i32 = 12300;
const THIRST: (i32, i32) = (2, 5);
/// So much less will do for woods of twice the size.
const LARGER: i32 = 4608;
/// So much more of that field and the wood is as thick as woods get: trees on so
/// many of 65536 tiles.
const EDGE: i32 = 11000;
const THICK: i32 = 11600;
/// Which tree lives where: from the wettest place on, the next sort after so
/// much less wetness, give or take a patch's own and a tree's own taste.
const SORTS: [(i32, i32); 2] = [(70, 26000), (25, 14000)];
const ALIKE: (i32, i32, i32) = (30000, 3000, 3600);
/// Where a player starts nothing is in the way: no tree nearer than the first,
/// and from there to the second they grow thicker, tiles.
const CLEAR: (i32, i32) = (8, 40);
/// One tree of so many is dead.
const DEAD: i32 = 8;

/// And of the places with rocks. More than the second number and there are some:
/// on so many of 65536 squares, for each 256 more, of green and of dry land.
const STONY: [(i32, i32); 3] = [(110, 24000), (34, 50000), (13, 24000)];
const BARE: i32 = 17000;
const ROCKY: [[i32; 2]; GENERATIONS] = [[415, 270], [480, 235]];
/// So many of 256 of the green ones are huge, and a beach has one of so many.
const HUGE: (i32, i32) = (68, 5);

fn first(of: &[(i32, u8)], wet: i32) -> u8 {
    of.iter().find(|(least, _)| wet >= *least).unwrap().1
}

fn kind(wet: i32, red: i32) -> u8 {
    if wet >= DRY {
        first(if red >= RED.0 { &WET_RED } else { &WET_SAND }, wet)
    } else if red >= RED.1 {
        first(&DRY_RED, wet)
    } else if red >= DIRT.0 {
        9
    } else if red >= DIRT.1 {
        13
    } else {
        first(&DRY_SAND, wet)
    }
}

/// How wet each tile of a chunk is, and how red where it is dry.
pub fn fields(s: &Settings, cx: i32, cy: i32) -> [[[i32; SIDE]; SIDE]; 2] {
    let mut out = [[[0; SIDE]; SIDE]; 2];
    for (n, field) in out.iter_mut().enumerate() {
        layers(s, 400 + 40 * n as u32, &BROAD, cx, cy, field);
    }
    out
}

fn layers(s: &Settings, salt: u32, of: &[(i32, i32)], cx: i32, cy: i32, out: &mut [[i32; SIDE]; SIDE]) {
    let a = Area::chunk(cx, cy);
    noise::layers::<SIDE, 5>(s.seed, shifted(s, salt, of), a.x0, a.y0, out);
}

fn shifted<'a>(s: &'a Settings, salt: u32, of: &'a [(i32, i32)]) -> impl Iterator<Item = Layer> + 'a {
    of.iter().enumerate().map(move |(k, (step, high))| {
        let off = hash(s.seed, salt + 20 + k as u32, 0, 0);
        Layer { salt: salt + k as u32, shift: (pick(off, 0, 4096), pick(off, 16, 4096)), step: *step, high: *high }
    })
}

pub fn land(s: &Settings, cx: i32, cy: i32) -> Land {
    let a = Area::chunk(cx, cy);
    let high = heights(s, cx, cy);
    let mut out = Land { ground: [[0; SIDE]; SIDE], trees: vec![], rocks: vec![], cliffs: vec![] };
    if high.iter().flatten().all(|h| *h < DEEP) {
        return out;
    }
    let [wet, red] = fields(s, cx, cy);
    for j in 0..SIDE {
        for i in 0..SIDE {
            let h = high[j][i];
            out.ground[j][i] = if h < 0 {
                (h >= DEEP) as u8 * WATER
            } else if h < BEACH && red[j][i] < RED.0 {
                SAND
            } else {
                kind(wet[j][i], red[j][i])
            };
        }
    }
    // Tiles of nests, and then of cliffs and rocks: a bit each.
    let mut taken = [0u32; SIDE];
    nests(s, Area { x0: a.x0 - 3, y0: a.y0 - 3, x1: a.x1 + 3, y1: a.y1 + 3 }, |n| {
        for y in (n.y - 2).max(a.y0)..(n.y + 3).min(a.y1) {
            for x in (n.x - 2).max(a.x0)..(n.x + 3).min(a.x1) {
                taken[(y - a.y0) as usize] |= 1 << (x - a.x0);
            }
        }
    });
    let square = PIECE as usize;
    for c in cliffs(s, cx, cy) {
        let (i, j) = ((c.x - a.x0) as usize - square / 2, (c.y - a.y0) as usize - square / 2);
        if out.take(&mut taken, i, j, square) {
            out.cliffs.push(c);
        }
    }
    let mut stony = [[0; SIDE / PIECE as usize]; SIDE / PIECE as usize];
    noise::points(s.seed, shifted(s, 640, &STONY), a.x0, a.y0, PIECE, &mut stony);
    for (n, more) in stony.iter().flatten().enumerate().map(|(n, m)| (n as i32, *m - BARE)).filter(|(_, m)| *m > 0) {
        let per = SIDE as i32 / PIECE;
        let h = hash(s.seed, 680, cx * per + n % per, cy * per + n / per);
        let (i, j) = ((n % per * PIECE) as usize + (h >> 16 & 1) as usize, (n / per * PIECE) as usize + (h >> 17 & 1) as usize);
        let (x, y) = (a.x0 + i as i32 + 1, a.y0 + j as i32 + 1);
        let ground = out.ground[j + 1][i + 1];
        let dry = matches!(ground, 6 | 9 | 13..=16 | 18..=20);
        let rate = ROCKY[s.generation as usize][dry as usize] / if ground == SAND { HUGE.1 } else { 1 };
        if (h & 0xFFFF) as i32 >= more / 256 * rate || root(x as i64 * x as i64 + y as i64 * y as i64) < 2 * CLEAR.0 as i64 {
            continue;
        }
        if out.take(&mut taken, i, j, 3) {
            let kind = if dry { 2 } else { (pick(h, 32, 256) < HUGE.0) as u8 };
            out.rocks.push(Rock { x, y, kind, off: ((h >> 40) as u8, (h >> 48) as u8) });
        }
    }
    if !s.trees.is_none() {
        trees(s, a, &wet, &taken, &mut out);
    }
    out
}

impl Land {
    pub fn is_dry(&self, x: usize, y: usize) -> bool {
        self.ground[y][x] > WATER
    }
    /// Takes a square of tiles of the chunk, if all of it is dry and free.
    fn take(&self, taken: &mut [u32; SIDE], i: usize, j: usize, wide: usize) -> bool {
        let bits = ((1u64 << wide) - 1 << i) as u32;
        let free = (j..j + wide).all(|j| taken[j] & bits == 0 && self.ground[j][i..i + wide].iter().all(|g| *g > WATER));
        if free {
            taken[j..j + wide].iter_mut().for_each(|t| *t |= bits);
        }
        free
    }
}

fn trees(s: &Settings, a: Area, wet: &[[i32; SIDE]; SIDE], taken: &[u32; SIDE], out: &mut Land) {
    let (mut woods, mut sort) = ([[0; SIDE]; SIDE], [[0; SIDE]; SIDE]);
    let (cx, cy) = (a.x0.div_euclid(SIDE as i32), a.y0.div_euclid(SIDE as i32));
    layers(s, 480, &WOODS.map(|(step, high)| (closer(step, s.trees.frequency), high)), cx, cy, &mut woods);
    let sparse = SPARSE - doublings(s.trees.size) * (LARGER / 256);
    layers(s, 520, &SORTS, cx, cy, &mut sort);
    for j in 0..SIDE {
        for i in 0..SIDE {
            let more = woods[j][i] - sparse + wet[j][i] * THIRST.0 / THIRST.1;
            if more <= 0 || out.ground[j][i] <= WATER || taken[j] >> i & 1 == 1 {
                continue;
            }
            let (x, y) = (a.x0 + i as i32, a.y0 + j as i32);
            let h = hash(s.seed, 560, x, y);
            let far = root(x as i64 * x as i64 + y as i64 * y as i64).min(CLEAR.1 as i64) as i32;
            if (h & 0xFFFF) as i32 >= more.min(EDGE) * (THICK / 100) / (EDGE / 100) * (far - CLEAR.0) / (CLEAR.1 - CLEAR.0) {
                continue;
            }
            let kind = if pick(h, 16, DEAD) == 0 {
                LIVING + pick(h, 32, TREES.len() as i32 - LIVING)
            } else {
                // Neighbours are mostly of one sort.
                let at = ALIKE.0 - wet[j][i] + sort[j][i] + pick(h, 32, 2 * ALIKE.1) - ALIKE.1;
                (at.div_euclid(ALIKE.2)).clamp(0, LIVING - 1)
            };
            let off = hash(s.seed, 561, x, y);
            out.trees.push(Tree { x, y, kind: kind as u8, off: (off as u8, (off >> 8) as u8) });
        }
    }
}
