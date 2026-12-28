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

pub const ONE: i32 = 1 << 16;

/// Sixteen ways, evenly round, 256 long.
const WAYS: [(i32, i32); 16] = [
    (256, 0), (237, 98), (181, 181), (98, 237), (0, 256), (-98, 237), (-181, 181), (-237, 98),
    (-256, 0), (-237, -98), (-181, -181), (-98, -237), (0, -256), (98, -237), (181, -181), (237, -98),
];

/// The way so far round, of 65536 for all of it; 256 long but for a fiftieth.
pub fn way(round: i32) -> (i32, i32) {
    let (k, t) = ((round >> 12 & 15) as usize, round & 4095);
    let ((ax, ay), (bx, by)) = (WAYS[k], WAYS[(k + 1) & 15]);
    (ax + ((bx - ax) * t >> 12), ay + ((by - ay) * t >> 12))
}

/// Where a line of places cuts through the cells of a grid of `step` tiles: for
/// each the cell, how far into it, and that eased, of [`ONE`].
struct Cut<const N: usize> {
    cell: [i32; N],
    into: [i32; N],
    eased: [i32; N],
}

impl<const N: usize> Cut<N> {
    fn new(from: i32, apart: i32, step: i32) -> Cut<N> {
        let mut c = Cut { cell: [0; N], into: [0; N], eased: [0; N] };
        for i in 0..N {
            let at = from + i as i32 * apart;
            c.cell[i] = at.div_euclid(step);
            let t = ((at.rem_euclid(step) as i64 * 2 + 1) * ONE as i64 / (2 * step as i64)) as i32;
            c.into[i] = t;
            // 6t^5 - 15t^4 + 10t^3
            let t = t as i64;
            let cube = (t * t >> 16) * t >> 16;
            c.eased[i] = (cube * ((t * (6 * t - 15 * ONE as i64) >> 16) + 10 * ONE as i64) >> 16) as i32;
        }
        c
    }
}

/// Adds smooth noise to `out`, `W` by `H` places `apart` tiles from each other,
/// row by row from `x`, `y`: hills about `step` tiles wide, `high` times what
/// lies between -0.7 and 0.7 and is mostly within 0.3.
#[allow(clippy::too_many_arguments)]
pub fn hills<const W: usize, const H: usize>(seed: u64, salt: u32, x: i32, y: i32, apart: i32, step: i32, high: i32, out: &mut [[i32; W]; H]) {
    let (cx, cy) = (Cut::<W>::new(x, apart, step), Cut::<H>::new(y, apart, step));
    let corner = |i: i32, j: i32| WAYS[(hash(seed, salt, i, j) >> 60) as usize];
    let mut j = 0;
    while j < H {
        let below = (j..H).take_while(|k| cy.cell[*k] == cy.cell[j]).count();
        let mut i = 0;
        while i < W {
            let beside = (i..W).take_while(|k| cx.cell[*k] == cx.cell[i]).count();
            let (c, r) = (cx.cell[i], cy.cell[j]);
            let (a, b, d, e) = (corner(c, r), corner(c + 1, r), corner(c, r + 1), corner(c + 1, r + 1));
            for (k, line) in out.iter_mut().enumerate().skip(j).take(below) {
                let (v, ev) = (cy.into[k], cy.eased[k] as i64);
                for (n, to) in line.iter_mut().enumerate().skip(i).take(beside) {
                    let (u, eu) = (cx.into[n], cx.eased[n] as i64);
                    let dot = |g: (i32, i32), u: i32, v: i32| (g.0 as i64 * u as i64 + g.1 as i64 * v as i64) >> 8;
                    let (p, q) = (dot(a, u, v), dot(b, u - ONE, v));
                    let (s, t) = (dot(d, u, v - ONE), dot(e, u - ONE, v - ONE));
                    let (up, down) = (p + ((q - p) * eu >> 16), s + ((t - s) * eu >> 16));
                    *to += ((up + ((down - up) * ev >> 16)) * high as i64 >> 16) as i32;
                }
            }
            i += beside;
        }
        j += below;
    }
}

/// Hills of one size, as [`hills`] takes them.
pub struct Layer {
    pub salt: u32,
    /// So far from where they would be by their place alone.
    pub shift: (i32, i32),
    pub step: i32,
    pub high: i32,
}

/// How often a size is twice the usual, in 1/256.
pub fn doublings(size: u16) -> i32 {
    let size = size.max(1) as i32;
    let k = size.ilog2() as i32;
    (k - 8) * 256 + ((size - (1 << k)) * 256 >> k)
}

/// Tiles between what is usually `step` apart: twice as many to an area are root
/// two closer.
pub fn closer(step: i32, frequency: u16) -> i32 {
    (root(step as i64 * step as i64 * 256 / frequency.max(1) as i64) as i32).max(4)
}

/// Adds hills of many sizes to `N` by `N` places `apart` tiles from each other.
pub fn points<const N: usize>(seed: u64, of: impl Iterator<Item = Layer>, x: i32, y: i32, apart: i32, out: &mut [[i32; N]; N]) {
    for l in of {
        hills(seed, l.salt, x + l.shift.0, y + l.shift.1, apart, l.step, l.high, out);
    }
}

/// Tiles between two places that wide hills are worked out for. A chunk is a
/// multiple of it, so chunks agree on their common rim.
const COARSE: i32 = 8;
/// As wide as this hills are all but level from one such place to the next.
const WIDE: i32 = 128;

/// Adds hills of many sizes to a square of `N` tiles. `M` is one more than the
/// steps of [`COARSE`] it reaches into.
pub fn layers<const N: usize, const M: usize>(seed: u64, of: impl Iterator<Item = Layer>, x: i32, y: i32, out: &mut [[i32; N]; N]) {
    let (x0, y0) = (x.div_euclid(COARSE) * COARSE, y.div_euclid(COARSE) * COARSE);
    let (ox, oy) = ((x - x0) as usize, (y - y0) as usize);
    let step = COARSE as usize;
    debug_assert!(ox.max(oy) + N <= (M - 1) * step);
    let mut wide = [[0; M]; M];
    for l in of {
        if l.step >= WIDE {
            hills(seed, l.salt, x0 + l.shift.0, y0 + l.shift.1, COARSE, l.step, l.high, &mut wide);
        } else {
            hills(seed, l.salt, x + l.shift.0, y + l.shift.1, 1, l.step, l.high, out);
        }
    }
    for (j, line) in out.iter_mut().enumerate() {
        let (r, v) = ((oy + j) / step, ((oy + j) % step) as i32);
        let ends: [i32; M] = std::array::from_fn(|c| wide[r][c] * (COARSE - v) + wide[r + 1][c] * v);
        for (i, to) in line.iter_mut().enumerate() {
            let (c, u) = ((ox + i) / step, ((ox + i) % step) as i32);
            *to += (ends[c] * (COARSE - u) + ends[c + 1] * u) / (COARSE * COARSE);
        }
    }
}
