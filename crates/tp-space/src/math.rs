//! Integer helpers. No floats, no libm.

/// From `a` to `b` by the Q32 fraction `f`.
#[inline]
pub(crate) fn lerp(a: i64, b: i64, f: u64) -> i64 {
    a + (((b - a) as i128 * f as i128) >> 32) as i64
}

/// `x^e` for a Q32 `x` and a Q16 exponent, in Q32. Each binary digit of the
/// fraction of `e` is one more square root.
pub(crate) fn pow(x: u64, e: u32) -> u64 {
    if x == 0 {
        return 0;
    }
    let mul = |a: u128, b: u128| ((a * b) >> 32).min(u64::MAX as u128);
    let mut out = 1u128 << 32;
    for _ in 0..e >> 16 {
        out = mul(out, x as u128);
    }
    let mut root = x as u128;
    for bit in (0..16).rev() {
        root = (root << 32).isqrt();
        if e >> bit & 1 != 0 {
            out = mul(out, root);
        }
    }
    out as u64
}

/// `-ln((r + 1) / 2^32)` in Q32: an exponential variate from a uniform `r`.
pub(crate) fn neg_ln(r: u32) -> u64 {
    let u = r as u64 + 1;
    let whole = 63 - u.leading_zeros();
    // The mantissa in Q31, in [1, 2). Squaring it yields log2 bit by bit.
    let mut m = (u << 31) >> whole;
    let mut log = 0u64;
    for _ in 0..24 {
        m = (m * m) >> 31;
        log <<= 1;
        if m >> 32 != 0 {
            m >>= 1;
            log |= 1;
        }
    }
    let log2 = (whole as u64) << 24 | log;
    const LN2_Q32: u128 = 2_977_044_472;
    ((((32u64 << 24) - log2) as u128 * LN2_Q32) >> 24) as u64
}

/// Ticks until the next event of a rate given in events per tick, Q32.
/// `None` for a rate of zero.
pub(crate) fn gap(r: u32, rate: u64) -> Option<u64> {
    (rate > 0).then(|| neg_ln(r) / rate + 1)
}

/// The first `k >= from` with `|d + v k|^2 <= r^2`. Inputs below 2^38, `v`
/// below 2^25.
pub(crate) fn first_within(d: (i64, i64), v: (i64, i64), r: i64, from: i64) -> Option<i64> {
    let (dx, dy, vx, vy) = (d.0 as i128, d.1 as i128, v.0 as i128, v.1 as i128);
    let a = vx * vx + vy * vy;
    let b = dx * vx + dy * vy;
    let c = dx * dx + dy * dy - r as i128 * r as i128;
    let inside = |k: i64| {
        let k = k as i128;
        a * k * k + 2 * b * k + c <= 0
    };
    if inside(from) {
        return Some(from);
    }
    // Not moving, or already past the nearest point.
    if a == 0 || b + a * from as i128 >= 0 {
        return None;
    }
    let disc = b * b - a * c;
    if disc < 0 {
        return None;
    }
    let s = disc.isqrt();
    let start = ((-b - s).div_euclid(a) as i64 - 1).max(from);
    let end = (-b + s).div_euclid(a) as i64 + 1;
    (start..=end.min(start + 4)).find(|&k| inside(k))
}

/// The first `k >= 0` with `e + v k` beyond the present cell of size `cell`.
#[inline]
pub(crate) fn cell_change(e: i64, v: i64, cell: i64) -> i64 {
    let in_cell = e.rem_euclid(cell);
    match v {
        0 => i64::MAX,
        1.. => (cell - in_cell + v - 1) / v,
        _ => in_cell / -v + 1,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tp_base::Rng;

    fn near(a: u64, b: f64, tol: f64) -> bool {
        (a as f64 / 4294967296.0 - b).abs() <= tol * b.abs().max(1.0)
    }

    #[test]
    fn powers_and_logs() {
        for x in [0.3, 1.0, 2.0, 77.5, 5000.0] {
            for e in [0.0, 0.5, 0.8, 1.0, 1.75] {
                let got = pow((x * 4294967296.0) as u64, (e * 65536.0) as u32);
                assert!(near(got, f64::powf(x, e), 1e-3), "{x}^{e}: {got}");
            }
        }
        for r in [0, 1, 5, 1 << 20, 1 << 31, 3_000_000_000, u32::MAX - 1] {
            assert!(near(neg_ln(r), -((r as f64 + 1.0) / 4294967296.0).ln(), 1e-6), "{r}");
        }
        assert_eq!(neg_ln(u32::MAX), 0);
    }

    #[test]
    fn closed_forms_equal_stepping() {
        let mut g = Rng::new(3);
        let mut r = |n: i64| g.below(2 * n as u32 + 1) as i64 - n;
        for _ in 0..20_000 {
            let (d, v, radius, from) = ((r(400), r(400)), (r(9), r(9)), r(60).abs(), r(8).abs());
            let slow = (from..1200).find(|&k| (d.0 + v.0 * k).pow(2) + (d.1 + v.1 * k).pow(2) <= radius * radius);
            assert_eq!(first_within(d, v, radius, from), slow, "{d:?} {v:?} {radius} {from}");
            let (e, v) = (r(500), r(20));
            let slow = (0..100).find(|k| (e + v * k).div_euclid(64) != e.div_euclid(64));
            assert_eq!(slow.unwrap_or(i64::MAX), cell_change(e, v, 64));
        }
    }
}
