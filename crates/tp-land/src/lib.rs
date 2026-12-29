//! Land made up from a seed: pure functions of settings and place. The same
//! place comes out the same whenever and in whatever order it is asked for, on
//! every thread and machine, so nothing here is kept anywhere. Integers only.
//!
//! Lengths are tiles, counted from where a player starts. Chunks are the sim's
//! ([`tp_base::CHUNK`]).

mod cliffs;
mod ground;
mod nests;
mod noise;
mod ore;
mod water;

pub use cliffs::{Cliff, PIECE, RUNS};
pub use ore::{chunk, patch, patches, reach, wells, Ground, Patch, Well};
pub use ground::{fields, land, Land, Rock, Tree, GROUNDS, ROCKS, TREES};
pub use nests::{nests, Dweller, Nest};
pub use water::{height, heights, DEEP};

/// Tiles along a chunk.
pub const SIDE: usize = tp_base::CHUNK as usize;
/// Tiles of a chunk, row by row.
pub const TILES: usize = SIDE * SIDE;

/// Tiles from `x0`, `y0` on, as far as `x1`, `y1`, which are the first beyond.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Area {
    pub x0: i32,
    pub y0: i32,
    pub x1: i32,
    pub y1: i32,
}

impl Area {
    pub fn chunk(cx: i32, cy: i32) -> Area {
        let c = tp_base::CHUNK;
        Area { x0: cx * c, y0: cy * c, x1: (cx + 1) * c, y1: (cy + 1) * c }
    }
    /// Tiles in it, row by row.
    pub fn len(&self) -> usize {
        (self.x1 - self.x0).max(0) as usize * (self.y1 - self.y0).max(0) as usize
    }
    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }
    pub fn has(&self, x: i32, y: i32) -> bool {
        x >= self.x0 && x < self.x1 && y >= self.y0 && y < self.y1
    }
}

/// What lies in the ground. The numbers cross the C ABI.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
#[repr(u8)]
pub enum Kind {
    Iron = 0,
    Copper = 1,
    Coal = 2,
    Stone = 3,
    Uranium = 4,
    /// Comes up at wells and covers no tiles.
    Oil = 5,
}

impl Kind {
    pub const ALL: [Kind; 6] = [Kind::Iron, Kind::Copper, Kind::Coal, Kind::Stone, Kind::Uranium, Kind::Oil];
    /// As the prototypes call it.
    pub const fn name(self) -> &'static str {
        ["iron-ore", "copper-ore", "coal", "stone", "uranium-ore", "crude-oil"][self as usize]
    }
}

/// How much of something there is, in 1/256 of an ordinary map. No size or no
/// frequency is none of it.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Dial {
    /// Places to an area.
    pub frequency: u16,
    /// Area of each.
    pub size: u16,
    /// Content of a tile, or of a well.
    pub richness: u16,
}

impl Dial {
    pub const USUAL: Dial = Dial { frequency: 256, size: 256, richness: 256 };
    pub const NONE: Dial = Dial { frequency: 0, size: 0, richness: 0 };
    pub fn is_none(self) -> bool {
        self.frequency == 0 || self.size == 0
    }
}

/// The land's numbers change now and then, and a world begun with some goes on
/// with them, or what is new in it would not fit what is there. So each set is
/// kept: this is the newest, for worlds that begin.
///
/// 0: what worlds have that do not say, those of the fourth demo and before.
/// 1: held to more maps of the original: the start, lakes, oil, uranium.
pub const NEWEST: u16 = 1;
/// How many there are, for the tables.
const GENERATIONS: usize = NEWEST as usize + 1;

#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Settings {
    pub seed: u64,
    /// By [`Kind`].
    pub ores: [Dial; 6],
    /// No patch of a kind has its middle nearer to the start than so many tiles,
    /// but for those one begins with. 0 leaves it to the land, which puts none of
    /// them close by either.
    pub least: [u16; 6],
    pub water: Dial,
    pub trees: Dial,
    pub cliffs: Dial,
    pub nests: Dial,
    /// Whose numbers it is made with, up to [`NEWEST`].
    pub generation: u16,
}

impl Settings {
    /// Bytes across the C ABI.
    pub const BYTES: usize = Self::BYTES_AT_FIRST + 2;
    /// As they were before there were generations.
    pub const BYTES_AT_FIRST: usize = 8 + 10 * 6 + 6 * 2;

    pub fn usual(seed: u64) -> Settings {
        let d = Dial::USUAL;
        Settings { seed, ores: [d; 6], least: [0; 6], water: d, trees: d, cliffs: d, nests: d, generation: NEWEST }
    }
    /// As [`Settings::read`] takes it.
    pub fn write(&self) -> [u8; Self::BYTES] {
        let mut out = [0; Self::BYTES];
        out[..8].copy_from_slice(&self.seed.to_le_bytes());
        let dials = self.ores.iter().chain([&self.water, &self.trees, &self.cliffs, &self.nests]);
        let halves = dials.flat_map(|d| [d.frequency, d.size, d.richness]).chain(self.least).chain([self.generation]);
        out[8..].chunks_exact_mut(2).zip(halves).for_each(|(to, v)| to.copy_from_slice(&v.to_le_bytes()));
        out
    }
    /// The seed, then the dials in the order of the fields, each as its three
    /// numbers, then `least` and `generation`; little-endian. Without the last it is
    /// of the first. `None` if it is of another length, or of a generation yet to come.
    pub fn read(b: &[u8]) -> Option<Settings> {
        if b.len() != Self::BYTES && b.len() != Self::BYTES_AT_FIRST {
            return None;
        }
        let half = |i: usize| u16::from_le_bytes([b[i], b[i + 1]]);
        let dial = |k: usize| Dial { frequency: half(8 + k * 6), size: half(10 + k * 6), richness: half(12 + k * 6) };
        let seed = u64::from_le_bytes(b[..8].try_into().ok()?);
        let generation = if b.len() == Self::BYTES { half(Self::BYTES_AT_FIRST) } else { 0 };
        if generation > NEWEST {
            return None;
        }
        Some(Settings { seed, ores: std::array::from_fn(dial), least: std::array::from_fn(|k| half(68 + k * 2)), water: dial(6), trees: dial(7), cliffs: dial(8), nests: dial(9), generation })
    }
}
