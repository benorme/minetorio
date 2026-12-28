//! Hashes and smooth noise.

/// Well mixed bits of a place.
pub fn hash(seed: u64, salt: u32, x: i32, y: i32) -> u64 {
    let mut h = seed ^ (salt as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15);
    h = mix(h ^ (x as u32 as u64 | (y as u32 as u64) << 32));
    mix(h.wrapping_add(0x9E37_79B9_7F4A_7C15))
}

fn mix(mut h: u64) -> u64 {
    h = (h ^ h >> 30).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    h = (h ^ h >> 27).wrapping_mul(0x94D0_49BB_1331_11EB);
    h ^ h >> 31
}

/// `0..n`, from 16 bits of a hash.
pub fn pick(h: u64, shift: u32, n: i32) -> i32 {
    ((h >> shift & 0xFFFF) * n as u64 >> 16) as i32
}

/// Between -65536 and 65536, smooth, changing over about `step` tiles.
pub fn value(seed: u64, salt: u32, x: i32, y: i32, step: i32) -> i32 {
    let (cx, cy) = (x.div_euclid(step), y.div_euclid(step));
    let ease = |v: i32| {
        let t = (v as i64 * 65536 + 32768) / step as i64;
        (t * t >> 16) * (3 * 65536 - 2 * t) >> 16
    };
    let (u, v) = (ease(x.rem_euclid(step)), ease(y.rem_euclid(step)));
    let at = |i: i32, j: i32| (hash(seed, salt, cx + i, cy + j) & 0x1FFFF) as i64 - 65536;
    let row = |j: i32| {
        let (a, b) = (at(0, j), at(1, j));
        a + ((b - a) * u >> 16)
    };
    let (a, b) = (row(0), row(1));
    (a + ((b - a) * v >> 16)) as i32
}

/// Whole root, rounded down.
pub fn root(v: i64) -> i64 {
    if v < 2 {
        return v.max(0);
    }
    let mut r = 1i64 << ((64 - v.leading_zeros() as i64 + 1) / 2);
    loop {
        let next = (r + v / r) / 2;
        if next >= r {
            return r;
        }
        r = next;
    }
}
