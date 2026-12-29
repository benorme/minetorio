//! Shared primitives for the Throughput sim crates. `std` only.
//!
//! Everything here is part of the determinism contract in `docs/DESIGN.md`:
//! integer positions, one RNG, explicit little-endian snapshots, and a state
//! hash that is fed values (never raw memory) in a fixed order.
#![forbid(unsafe_code)]

mod bits;
pub mod form;
mod rate;
pub use bits::Bits;
pub use rate::Rate;

pub type Tick = u64;
pub const TICKS_PER_SECOND: u32 = 60;

/// Fixed-point units per tile.
pub const FX: i32 = 256;
/// Tiles per chunk edge.
pub const CHUNK: i32 = 32;

/// A position in fixed-point units (256 per tile). Sim `y` is Minecraft `z`.
#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Debug, Default)]
pub struct Pos {
    pub x: i32,
    pub y: i32,
}

impl Pos {
    pub const fn new(x: i32, y: i32) -> Self {
        Pos { x, y }
    }
    pub const fn from_tile(tx: i32, ty: i32) -> Self {
        Pos { x: tx * FX, y: ty * FX }
    }
    /// Tile containing this position (floor division).
    pub const fn tile(self) -> (i32, i32) {
        (self.x.div_euclid(FX), self.y.div_euclid(FX))
    }
    /// Chunk containing this position.
    pub const fn chunk(self) -> (i32, i32) {
        (self.x.div_euclid(FX * CHUNK), self.y.div_euclid(FX * CHUNK))
    }
}

/// Sixteen-way direction. N=0, E=4, S=8, W=12; north is negative `y`.
#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Debug, Default)]
pub struct Dir(pub u8);

impl Dir {
    pub const N: Dir = Dir(0);
    pub const E: Dir = Dir(4);
    pub const S: Dir = Dir(8);
    pub const W: Dir = Dir(12);

    pub const fn rotated(self, sixteenths: u8) -> Dir {
        Dir((self.0 + sixteenths) & 15)
    }
    pub const fn opposite(self) -> Dir {
        self.rotated(8)
    }
    pub const fn is_cardinal(self) -> bool {
        self.0 & 3 == 0
    }
    /// Unit tile step for a cardinal direction; `(0, 0)` otherwise.
    pub const fn step(self) -> (i32, i32) {
        match self.0 {
            0 => (0, -1),
            4 => (1, 0),
            8 => (0, 1),
            12 => (-1, 0),
            _ => (0, 0),
        }
    }
}

/// Declares a dense index newtype with a `NONE` sentinel.
#[macro_export]
macro_rules! dense_id {
    ($(#[$m:meta])* $name:ident, $repr:ty) => {
        $(#[$m])*
        #[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Debug)]
        pub struct $name(pub $repr);
        impl $name {
            pub const NONE: $name = $name(<$repr>::MAX);
            #[inline]
            pub const fn is_none(self) -> bool {
                self.0 == <$repr>::MAX
            }
            #[inline]
            pub const fn is_some(self) -> bool {
                self.0 != <$repr>::MAX
            }
            #[inline]
            pub const fn idx(self) -> usize {
                self.0 as usize
            }
        }
        impl Default for $name {
            fn default() -> Self {
                $name::NONE
            }
        }
    };
}

dense_id!(/// Stable entity identity; monotonic, never reused.
    EntityId, u32);
dense_id!(ItemId, u16);
dense_id!(FluidId, u16);
dense_id!(RecipeId, u16);
dense_id!(EntityProtoId, u16);
dense_id!(TileId, u16);
dense_id!(QualityId, u8);
dense_id!(SurfaceId, u16);
dense_id!(ForceId, u8);
dense_id!(PlayerId, u16);

#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct ItemStack {
    pub item: ItemId,
    pub quality: QualityId,
    pub count: u32,
}

impl ItemStack {
    pub const EMPTY: ItemStack = ItemStack { item: ItemId::NONE, quality: QualityId(0), count: 0 };
    pub const fn is_empty(self) -> bool {
        self.count == 0
    }
}

/// The only sanctioned float-to-int conversion: truncates toward zero and
/// saturates, with NaN mapped to zero, identically on every target.
#[inline]
pub fn f2i(v: f64) -> i64 {
    if v.is_nan() {
        0
    } else if v >= 9.2e18 {
        i64::MAX
    } else if v <= -9.2e18 {
        i64::MIN
    } else {
        v as i64
    }
}

/// PCG32. The world owns exactly one.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Rng {
    state: u64,
    inc: u64,
}

impl Rng {
    pub fn new(seed: u64) -> Self {
        let mut r = Rng { state: 0, inc: (seed << 1) | 1 };
        r.next_u32();
        r.state = r.state.wrapping_add(seed);
        r.next_u32();
        r
    }
    pub fn next_u32(&mut self) -> u32 {
        let old = self.state;
        self.state = old.wrapping_mul(6364136223846793005).wrapping_add(self.inc);
        let xorshifted = (((old >> 18) ^ old) >> 27) as u32;
        xorshifted.rotate_right((old >> 59) as u32)
    }
    /// Uniform in `0..bound` without modulo bias. `bound` must be non-zero.
    pub fn below(&mut self, bound: u32) -> u32 {
        let threshold = bound.wrapping_neg() % bound;
        loop {
            let r = self.next_u32();
            if r >= threshold {
                return r % bound;
            }
        }
    }
}

impl Rng {
    pub fn save(&self, w: &mut Writer) {
        w.u64(self.state);
        w.u64(self.inc);
    }
    pub fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let state = r.u64()?;
        let inc = r.u64()?;
        if inc & 1 == 0 {
            return Err(SnapError::Invalid("rng increment"));
        }
        Ok(Rng { state, inc })
    }
    pub fn state_hash(&self, h: &mut Hasher64) {
        h.u64(self.state);
        h.u64(self.inc);
    }
}

/// Order-sensitive 64-bit state hash. Feed values, never raw memory.
#[derive(Clone, Debug)]
pub struct Hasher64(u64);

impl Default for Hasher64 {
    fn default() -> Self {
        Hasher64(0x9E37_79B9_7F4A_7C15)
    }
}

impl Hasher64 {
    #[inline]
    pub fn u64(&mut self, v: u64) {
        let x = (self.0 ^ v).wrapping_mul(0xFF51_AFD7_ED55_8CCD);
        self.0 = x.rotate_left(29) ^ (x >> 32);
    }
    #[inline]
    pub fn u32(&mut self, v: u32) {
        self.u64(v as u64)
    }
    #[inline]
    pub fn i32(&mut self, v: i32) {
        self.u64(v as u32 as u64)
    }
    #[inline]
    pub fn f64(&mut self, v: f64) {
        self.u64(v.to_bits())
    }
    pub fn bytes(&mut self, b: &[u8]) {
        self.parts(&[b]);
    }
    /// The same as [`bytes`](Self::bytes) of all the parts put together.
    pub fn parts<B: AsRef<[u8]>>(&mut self, parts: &[B]) {
        self.u64(parts.iter().map(|p| p.as_ref().len() as u64).sum());
        // A word that began in one part and ends in a later one.
        let (mut word, mut n) = ([0u8; 8], 0);
        for p in parts {
            let mut p = p.as_ref();
            if n > 0 {
                let more = p.len().min(8 - n);
                word[n..n + more].copy_from_slice(&p[..more]);
                n += more;
                p = &p[more..];
                if n < 8 {
                    continue;
                }
                self.u64(u64::from_le_bytes(word));
                word = [0; 8];
            }
            let (words, rest) = p.as_chunks::<8>();
            words.iter().for_each(|w| self.u64(u64::from_le_bytes(*w)));
            word[..rest.len()].copy_from_slice(rest);
            n = rest.len();
        }
        if n > 0 {
            self.u64(u64::from_le_bytes(word));
        }
    }
    pub fn finish(&self) -> u64 {
        let mut x = self.0;
        x ^= x >> 33;
        x = x.wrapping_mul(0xC4CE_B9FE_1A85_EC53);
        x ^ (x >> 33)
    }
}

/// Implemented by every type that holds sim-visible state.
pub trait StateHash {
    fn state_hash(&self, h: &mut Hasher64);
}

/// Little-endian snapshot writer.
#[derive(Default)]
pub struct Writer {
    pub buf: Vec<u8>,
}

macro_rules! put {
    ($($name:ident: $t:ty),*) => {$(
        #[inline]
        pub fn $name(&mut self, v: $t) {
            self.buf.extend_from_slice(&v.to_le_bytes());
        }
    )*};
}

impl Writer {
    put!(u8: u8, u16: u16, u32: u32, u64: u64, i16: i16, i32: i32, i64: i64);
    pub fn f64(&mut self, v: f64) {
        self.u64(v.to_bits());
    }
    pub fn bool(&mut self, v: bool) {
        self.u8(v as u8);
    }
    pub fn bytes(&mut self, b: &[u8]) {
        self.u32(b.len() as u32);
        self.buf.extend_from_slice(b);
    }
}

#[derive(Debug, PartialEq, Eq)]
pub enum SnapError {
    Truncated,
    Invalid(&'static str),
}

/// Little-endian snapshot reader.
pub struct Reader<'a> {
    buf: &'a [u8],
    pos: usize,
    form: u32,
}

macro_rules! get {
    ($($name:ident: $t:ty),*) => {$(
        #[inline]
        pub fn $name(&mut self) -> Result<$t, SnapError> {
            const N: usize = core::mem::size_of::<$t>();
            let s = self.take(N)?;
            let mut a = [0u8; N];
            a.copy_from_slice(s);
            Ok(<$t>::from_le_bytes(a))
        }
    )*};
}

impl<'a> Reader<'a> {
    /// Of today's form.
    pub fn new(buf: &'a [u8]) -> Self {
        Self::of_form(buf, form::NEWEST)
    }
    /// Of the form a file says it has; see [`form`].
    pub fn of_form(buf: &'a [u8], form: u32) -> Self {
        Reader { buf, pos: 0, form }
    }
    /// The form of the world that is read.
    #[inline]
    pub fn form(&self) -> u32 {
        self.form
    }
    pub fn take(&mut self, n: usize) -> Result<&'a [u8], SnapError> {
        let end = self.pos.checked_add(n).ok_or(SnapError::Truncated)?;
        let s = self.buf.get(self.pos..end).ok_or(SnapError::Truncated)?;
        self.pos = end;
        Ok(s)
    }
    get!(u8: u8, u16: u16, u32: u32, u64: u64, i16: i16, i32: i32, i64: i64);
    pub fn f64(&mut self) -> Result<f64, SnapError> {
        Ok(f64::from_bits(self.u64()?))
    }
    pub fn bool(&mut self) -> Result<bool, SnapError> {
        match self.u8()? {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(SnapError::Invalid("bool")),
        }
    }
    pub fn bytes(&mut self) -> Result<&'a [u8], SnapError> {
        let n = self.u32()? as usize;
        self.take(n)
    }
    pub fn is_done(&self) -> bool {
        self.pos == self.buf.len()
    }
}

/// Exact binary round-trip of sim state.
pub trait Snapshot: Sized {
    fn save(&self, w: &mut Writer);
    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError>;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pos_floor_division() {
        assert_eq!(Pos::new(-1, 255).tile(), (-1, 0));
        assert_eq!(Pos::new(-1, 32 * 256).chunk(), (-1, 1));
    }

    #[test]
    fn hashing_in_parts_is_hashing_it_all() {
        let all: Vec<u8> = (0..60u8).map(|i| i.wrapping_mul(37)).collect();
        let hash = |parts: &[&[u8]]| {
            let mut h = Hasher64::default();
            h.parts(parts);
            h.finish()
        };
        let mut plain = Hasher64::default();
        plain.u64(60);
        for c in all.chunks(8) {
            let mut w = [0; 8];
            w[..c.len()].copy_from_slice(c);
            plain.u64(u64::from_le_bytes(w));
        }
        assert_eq!(hash(&[&all]), plain.finish());
        for a in 0..=60 {
            for b in a..=60 {
                assert_eq!(hash(&[&all[..a], &all[a..b], &[], &all[b..]]), plain.finish(), "cut at {a} and {b}");
            }
        }
        assert_ne!(hash(&[&all[..59]]), plain.finish());
    }

    #[test]
    fn rng_is_stable() {
        let mut a = Rng::new(42);
        let mut b = Rng::new(42);
        let xs: Vec<u32> = (0..8).map(|_| a.next_u32()).collect();
        let ys: Vec<u32> = (0..8).map(|_| b.next_u32()).collect();
        assert_eq!(xs, ys);
        assert!((0..1000).all(|_| a.below(7) < 7));
    }

    #[test]
    fn snapshot_roundtrip_and_hash_order() {
        let mut w = Writer::default();
        w.u16(7);
        w.i32(-9);
        w.f64(0.1);
        w.bytes(b"abc");
        let mut r = Reader::new(&w.buf);
        assert_eq!(r.u16(), Ok(7));
        assert_eq!(r.i32(), Ok(-9));
        assert_eq!(r.f64(), Ok(0.1));
        assert_eq!(r.bytes(), Ok(&b"abc"[..]));
        assert!(r.is_done());
        assert_eq!(r.u8(), Err(SnapError::Truncated));

        let mut rng = Rng::new(7);
        rng.next_u32();
        let mut w = Writer::default();
        rng.save(&mut w);
        let mut back = Rng::load(&mut Reader::new(&w.buf)).unwrap();
        assert_eq!(rng.next_u32(), back.next_u32());

        let (mut h1, mut h2) = (Hasher64::default(), Hasher64::default());
        h1.u64(1);
        h1.u64(2);
        h2.u64(2);
        h2.u64(1);
        assert_ne!(h1.finish(), h2.finish());
    }
}
