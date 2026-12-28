//! Sums over time of things that have a rate.

use crate::{Hasher64, Reader, SnapError, Snapshot, StateHash, Tick, Writer};

/// The sum over time of a rate that changes now and then, such as the power all
/// machines of one kind draw. A change costs two additions and a multiplication, and
/// nothing is done in the ticks between; the sum is exact at every tick.
///
/// The sum is `rate * now - owed`: a machine that starts in tick `t` adds its rate for all
/// ticks since zero and owes those before `t`.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Rate {
    rate: u64,
    /// Modulo 2^128, as it may be below zero for a while.
    owed: u128,
}

impl Rate {
    /// One that stands at `total` at tick `now`.
    pub fn new(rate: u64, total: u128, now: Tick) -> Rate {
        Rate { rate, owed: (rate as u128 * now as u128).wrapping_sub(total) }
    }
    /// One part of the rate becomes `new` instead of `old` from tick `now` on.
    #[inline]
    pub fn change(&mut self, now: Tick, old: u64, new: u64) {
        self.rate = self.rate.wrapping_sub(old).wrapping_add(new);
        let more = (new as u128).wrapping_sub(old as u128);
        self.owed = self.owed.wrapping_add(more.wrapping_mul(now as u128));
    }
    /// What came together in the ticks before `now`.
    #[inline]
    pub fn total(&self, now: Tick) -> u128 {
        (self.rate as u128 * now as u128).wrapping_sub(self.owed)
    }
    #[inline]
    pub fn rate(&self) -> u64 {
        self.rate
    }
}

impl Snapshot for Rate {
    fn save(&self, w: &mut Writer) {
        [self.rate, self.owed as u64, (self.owed >> 64) as u64].iter().for_each(|&v| w.u64(v));
    }
    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Rate { rate: r.u64()?, owed: r.u64()? as u128 | (r.u64()? as u128) << 64 })
    }
}
impl StateHash for Rate {
    fn state_hash(&self, h: &mut Hasher64) {
        [self.rate, self.owed as u64, (self.owed >> 64) as u64].iter().for_each(|&v| h.u64(v));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_rate_sums_what_adding_every_tick_sums() {
        let mut rng = crate::Rng::new(3);
        let (mut r, mut parts, mut sum) = (Rate::default(), [0u64; 5], 0u128);
        for now in 0..5000 {
            for p in &mut parts {
                if rng.below(20) == 0 {
                    let new = (rng.next_u32() as u64) << rng.below(12);
                    r.change(now, *p, new);
                    *p = new;
                }
            }
            assert_eq!((r.rate(), r.total(now)), (parts.iter().sum(), sum));
            if now == 2500 {
                // As after loading a save, where the count of ticks begins anew.
                assert_eq!(Rate::new(r.rate(), sum, 0).total(10), sum + 10 * r.rate() as u128);
            }
            sum += parts.iter().map(|p| *p as u128).sum::<u128>();
        }
    }
}
