//! Integer geometry.

use tp_base::{Pos, CHUNK, FX};

/// `floor(sqrt(v))`, by Newton's method from above.
pub fn isqrt(v: u64) -> u32 {
    if v < 2 {
        return v as u32;
    }
    let mut x = 1u64 << (64 - v.leading_zeros()).div_ceil(2);
    loop {
        let y = (x + v / x) >> 1;
        if y >= x {
            return x as u32;
        }
        x = y;
    }
}

pub fn dist2(a: Pos, b: Pos) -> u64 {
    let (dx, dy) = (a.x as i64 - b.x as i64, a.y as i64 - b.y as i64);
    (dx * dx + dy * dy) as u64
}

/// Squared distance between two boxes given by centre and half extents.
#[inline]
pub fn gap2(a: Pos, ha: Pos, b: Pos, hb: Pos) -> u64 {
    let axis = |a: i32, ha: i32, b: i32, hb: i32| ((a as i64 - b as i64).abs() - ha as i64 - hb as i64).max(0);
    let (dx, dy) = (axis(a.x, ha.x, b.x, hb.x), axis(a.y, ha.y, b.y, hb.y));
    (dx * dx + dy * dy) as u64
}

pub const fn sq(v: u32) -> u64 {
    v as u64 * v as u64
}

/// SplitMix64 finaliser, used only to spread keys and idle positions.
#[inline]
pub fn mix(mut x: u64) -> u64 {
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    x ^ (x >> 31)
}

/// `v` scaled by a ratio in 1/65536.
#[inline]
pub fn q16(v: u64, ratio: u64) -> u64 {
    ((v as u128 * ratio as u128) >> 16) as u64
}

/// `a * b / 2^shift`, saturating.
#[inline]
pub fn mul_shift(a: u64, b: u64, shift: u32) -> u64 {
    u64::try_from((a as u128 * b as u128) >> shift).unwrap_or(u64::MAX)
}

/// Direction of `to` seen from `from`: 65536 per turn, clockwise from north.
/// Within a quarter degree; the same on every machine.
pub fn heading(from: Pos, to: Pos) -> u16 {
    let (dx, dy) = (to.x as i64 - from.x as i64, to.y as i64 - from.y as i64);
    let (ax, ay) = (dx.unsigned_abs(), dy.unsigned_abs());
    if ax == 0 && ay == 0 {
        return 0;
    }
    let ratio = (ax.min(ay) * 32768 / ax.max(ay)) as i64;
    // atan(z) is close to z * (pi/4 + 0.273 * (1 - z)) for z in 0..=1.
    let part = (ratio * (8192 + 2847 * (32768 - ratio) / 32768)) >> 15;
    let from_axis = if ax > ay { 16384 - part } else { part };
    let turn = match (dx >= 0, dy <= 0) {
        (true, true) => from_axis,
        (true, false) => 32768 - from_axis,
        (false, false) => 32768 + from_axis,
        (false, true) => 65536 - from_axis,
    };
    turn as u16
}

/// Smaller angle between two headings.
pub fn turn_between(a: u16, b: u16) -> u32 {
    let d = a.wrapping_sub(b);
    d.min(d.wrapping_neg()) as u32
}

/// The point `len` units from `from` towards `to`, rounded to the nearest unit.
pub fn step(from: Pos, to: Pos, len: u32) -> Pos {
    let d2 = dist2(from, to);
    if d2 <= sq(len) {
        return to;
    }
    let d = isqrt(d2) as i64;
    let axis = |a: i32, b: i32| {
        let v = (b as i64 - a as i64) * len as i64;
        a + ((2 * v + d).div_euclid(2 * d)) as i32
    };
    Pos::new(axis(from.x, to.x), axis(from.y, to.y))
}

/// The `k`-th cell of a square spiral around the origin.
pub fn spiral(k: u32) -> (i32, i32) {
    if k == 0 {
        return (0, 0);
    }
    let r = (isqrt(k as u64) as i32 + 1) / 2;
    let o = k as i32 - (2 * r - 1) * (2 * r - 1);
    let (side, o) = (o / (2 * r), o % (2 * r));
    match side {
        0 => (o - r, -r),
        1 => (r, o - r),
        2 => (r - o, r),
        _ => (-r, r - o),
    }
}

pub fn offset(p: Pos, k: u32, spacing: i32) -> Pos {
    let (x, y) = spiral(k);
    Pos::new(p.x + x * spacing, p.y + y * spacing)
}

/// Place of the `k`-th member of group `g`, from the middle of the group: cells
/// of a square spiral, each off by up to `scatter` either way.
pub fn seat(g: u32, k: u32, spacing: i32, scatter: i32) -> Pos {
    let r = mix((g as u64) << 32 | (k as u64 + 1));
    let off = |r: u32| (r as u64 * (2 * scatter as u64 + 1) >> 32) as i32 - scatter;
    let p = offset(Pos::default(), k, spacing);
    Pos::new(p.x + off(r as u32), p.y + off((r >> 32) as u32))
}

pub fn chunk_centre(c: Pos) -> Pos {
    Pos::from_tile(c.x * CHUNK + CHUNK / 2, c.y * CHUNK + CHUNK / 2)
}

pub fn chunk_of(p: Pos) -> Pos {
    let (x, y) = p.chunk();
    Pos::new(x, y)
}

/// Tiles covered by a box: `(x0, y0, x1, y1)`, the last ones included.
pub fn tiles(p: Pos, half: Pos) -> (i32, i32, i32, i32) {
    let lo = |v: i32, h: i32| (v - h).div_euclid(FX);
    let hi = |v: i32, h: i32| (v + h - 1).max(v - h).div_euclid(FX);
    (lo(p.x, half.x), lo(p.y, half.y), hi(p.x, half.x), hi(p.y, half.y))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn headings() {
        let o = Pos::new(0, 0);
        assert_eq!(heading(o, Pos::new(0, -9)), 0);
        assert_eq!(heading(o, Pos::new(9, 0)), 16384);
        assert_eq!(heading(o, Pos::new(0, 9)), 32768);
        assert_eq!(heading(o, Pos::new(-9, 0)), 49152);
        for i in 0..3600 {
            let a = i as f64 * std::f64::consts::TAU / 3600.0;
            let p = Pos::new((a.sin() * 1e6) as i32, (-a.cos() * 1e6) as i32);
            let want = (i * 65536 / 3600) as u16;
            assert!(turn_between(heading(o, p), want) < 60, "{i}");
        }
    }

    #[test]
    fn spiral_fills_squares() {
        let mut seen: Vec<_> = (0..81).map(spiral).collect();
        seen.sort_unstable();
        let mut all: Vec<_> = (-4..=4).flat_map(|x| (-4..=4).map(move |y| (x, y))).collect();
        all.sort_unstable();
        assert_eq!(seen, all);
    }

    #[test]
    fn steps_reach_and_never_overshoot() {
        let to = Pos::new(-7000, 5123);
        let mut p = Pos::new(1234, -99);
        let mut n = 0;
        while p != to {
            let q = step(p, to, 51);
            assert!(dist2(p, q) <= sq(52) && dist2(q, to) < dist2(p, to));
            p = q;
            n += 1;
        }
        let whole = isqrt(dist2(Pos::new(1234, -99), to)) / 51;
        assert!(n >= whole && n <= whole + 3);
    }
}
