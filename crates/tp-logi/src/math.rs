//! Integer geometry and closed-form flight.

use tp_base::{Pos, Tick};

/// `floor(sqrt(v))`, by Newton's method from above.
pub fn isqrt(v: u64) -> u32 {
    if v < 2 {
        return v as u32;
    }
    // The first guess is a power of two that is not below the root.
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

pub fn dist(a: Pos, b: Pos) -> u32 {
    isqrt(dist2(a, b))
}

/// SplitMix64 finaliser, used only to spread keys over buckets.
#[inline]
pub fn mix(mut x: u64) -> u64 {
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    x ^ (x >> 31)
}

/// How a robot spec flies with its force's bonuses applied.
///
/// Speeds are in 1/65536 position units per tick. A tick begun with any energy
/// left covers `speed` and costs `drain`; with none it covers `slow` for free.
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub struct Flight {
    pub speed: u64,
    /// Zero: the robot is lost when its battery is empty.
    pub slow: u64,
    pub drain: u64,
    pub max: u64,
    /// Goes to charge below `low`; docks without charging above `high`.
    pub low: u64,
    pub high: u64,
    pub payload: u32,
}

/// Ticks to cover `q16` at `speed`.
#[inline]
fn span(q16: u64, speed: u64) -> u64 {
    q16.div_ceil(speed)
}

impl Flight {
    /// Ticks for a distance on a good battery; a leg takes at least one.
    #[inline]
    pub fn ticks(&self, dist: u32) -> u64 {
        span((dist as u64) << 16, self.speed).max(1)
    }
    /// Ticks at full speed before the battery is empty.
    #[inline]
    fn powered(&self, energy: u64) -> u64 {
        if self.drain == 0 {
            u64::MAX >> 24
        } else {
            energy.div_ceil(self.drain)
        }
    }
    /// Duration of a leg, or the tick the robot is lost.
    pub fn leg(&self, energy: u64, dist: u32) -> Result<u64, u64> {
        let (n, full) = (self.ticks(dist), self.powered(energy));
        if n <= full {
            return Ok(n);
        }
        if self.slow == 0 {
            return Err(full);
        }
        let left = ((dist as u64) << 16) - (full * self.speed).min((dist as u64) << 16);
        Ok((full + span(left, self.slow)).max(1))
    }
    /// First tick of flight after which the charge is below `low`.
    pub fn low_after(&self, energy: u64) -> u64 {
        if energy < self.low {
            0
        } else if self.drain == 0 {
            u64::MAX
        } else {
            (energy - self.low) / self.drain + 1
        }
    }
    #[inline]
    pub fn energy_after(&self, energy: u64, ticks: Tick) -> u64 {
        energy.saturating_sub(self.drain.saturating_mul(ticks))
    }
    /// Distance covered after `ticks`, in 1/65536 units.
    #[inline]
    pub fn covered(&self, energy: u64, ticks: Tick) -> u64 {
        let full = self.powered(energy).min(ticks);
        full * self.speed + (ticks - full) * self.slow
    }
}

/// The point `q16 / 65536` units along a leg of length `dist`.
pub fn along(from: Pos, to: Pos, dist: u32, q16: u64) -> Pos {
    let whole = (dist as u64) << 16;
    if q16 >= whole {
        return to;
    }
    let lerp = |a: i32, b: i32| {
        let d = b as i64 - a as i64;
        // Fits 64 bits for legs under 4096 tiles, which spares a wide division.
        a + if dist < 1 << 20 {
            (d * q16 as i64 / whole as i64) as i32
        } else {
            (d as i128 * q16 as i128 / whole as i128) as i32
        }
    };
    Pos::new(lerp(from.x, to.x), lerp(from.y, to.y))
}

#[cfg(test)]
mod tests {
    use super::*;
    use tp_base::Rng;

    #[test]
    fn isqrt_is_exact() {
        let check = |v: u64| {
            let r = isqrt(v) as u128;
            assert!(r * r <= v as u128 && (r + 1) * (r + 1) > v as u128, "{v}");
        };
        (0..200_000).for_each(check);
        for r in (1..=u32::MAX as u64).step_by(65_521).chain([u32::MAX as u64]) {
            [r * r - 1, r * r, r * r + 1].into_iter().for_each(check);
        }
        for b in 0..64 {
            [1u64 << b, (1 << b) - 1, u64::MAX >> b].into_iter().for_each(check);
        }
        let mut rng = Rng::new(9);
        for _ in 0..200_000 {
            let v = (rng.next_u32() as u64) << 32 | rng.next_u32() as u64;
            check(v >> rng.below(64));
        }
    }

    /// The closed form against one step per tick.
    #[test]
    fn flight_matches_stepping() {
        let mut rng = Rng::new(4);
        for _ in 0..3000 {
            let f = Flight {
                speed: 1 + rng.below(3_000_000) as u64,
                slow: rng.below(400_000) as u64,
                drain: rng.below(5000) as u64,
                max: 1_000_000,
                low: rng.below(300_000) as u64,
                high: 0,
                payload: 1,
            };
            let (e0, d) = (rng.below(1_000_001) as u64, rng.below(20_000));
            let (mut e, mut q, mut t, mut low) = (e0, 0u64, 0u64, None);
            let want = loop {
                if low.is_none() && e < f.low {
                    low = Some(t);
                }
                if t > 0 && q >= (d as u64) << 16 {
                    break Ok(t);
                }
                if e == 0 && f.drain > 0 && f.slow == 0 {
                    break Err(t);
                }
                if e > 0 || f.drain == 0 {
                    q += f.speed;
                    e = e.saturating_sub(f.drain);
                } else {
                    q += f.slow;
                }
                t += 1;
                assert_eq!((f.covered(e0, t), f.energy_after(e0, t)), (q, e));
                if t > 200_000 {
                    break Ok(f.leg(e0, d).unwrap());
                }
            };
            assert_eq!(f.leg(e0, d), want);
            if let Some(l) = low {
                assert_eq!(f.low_after(e0), l);
            }
        }
    }

    #[test]
    fn along_agrees_on_both_paths() {
        let (a, b) = (Pos::new(-700, 30), Pos::new(1_048_000, -90_000));
        let d = dist(a, b);
        assert!(d > 1 << 20);
        assert_eq!(along(a, b, d, 0), a);
        assert_eq!(along(a, b, d, (d as u64) << 16), b);
        let mid = along(a, b, d, (d as u64) << 15);
        assert!((mid.x - (a.x + b.x) / 2).abs() <= 1);
    }
}
