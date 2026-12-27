//! The per-tick pass.

use super::{f2i, AccGroup, Flow, Kind, MemberId, Net, NetId, Power, Stats, ACTIVE, RESTING};

/// What the caller must act on after a tick.
#[derive(Copy, Clone, Debug)]
pub struct TickReport<'a> {
    /// Networks where some class's satisfaction differs from the last tick, in
    /// id order. Rebase everything in [`Power::consumers`].
    pub networks: &'a [NetId],
    /// Consumers whose satisfaction changed because they moved between networks
    /// or lost their last one since the last tick. May contain repeats, and
    /// members of `networks`; rebasing twice is harmless.
    pub members: &'a [MemberId],
}

/// Fraction bits of the solar multiplier.
const SOLAR_BITS: u32 = 32;

impl AccGroup {
    fn can_charge(&self) -> u64 {
        let n = self.count as u128;
        (n * self.spec.input as u128).min(n * self.spec.capacity as u128 - self.charge) as u64
    }
    fn can_discharge(&self) -> u64 {
        (self.count as u128 * self.spec.output as u128).min(self.charge) as u64
    }
}

/// Hands `amount` out over the pools in proportion to `limit`, exactly: each
/// takes its part of what is left, so the last one takes the remainder.
fn spread(
    accs: &mut [AccGroup],
    mut amount: u64,
    mut total: u64,
    limit: fn(&AccGroup) -> u64,
    apply: fn(&mut AccGroup, u64),
) {
    for g in accs {
        if amount == 0 {
            return;
        }
        let l = limit(g);
        if l == 0 {
            continue;
        }
        // `l == total` for the last (often the only) pool: skip the division.
        let x = if l == total {
            amount
        } else {
            (amount as u128 * l as u128 / total as u128) as u64
        };
        apply(g, x);
        amount -= x;
        total -= l;
    }
}

#[inline]
fn ratio(delivered: u64, demand: u64) -> f64 {
    if delivered >= demand {
        1.0
    } else {
        delivered as f64 / demand as f64
    }
}

impl Net {
    fn tick(&mut self, solar_mult: u64) {
        let [d0, d1, d2] = self.demand;
        let firm = d0 + d1;
        let (mut room, mut reserve) = (0u64, 0u64);
        for g in &self.accs {
            room += g.can_charge();
            reserve += g.can_discharge();
        }
        let want = firm + d2 + room;

        let sun = (self.solar_peak as u128 * solar_mult as u128) >> SOLAR_BITS;
        let sun = sun.min(u64::MAX as u128) as u64;
        let solar = sun.min(want);

        let mut left = want - solar;
        let mut generated = 0;
        for t in &mut self.gens {
            t.avail = t.max;
            t.used = left.min(t.max);
            left -= t.used;
            generated += t.used;
        }

        let mut supply = solar + generated;
        let discharged = firm.saturating_sub(supply).min(reserve);
        if discharged > 0 {
            let take = |g: &mut AccGroup, x: u64| g.charge -= x as u128;
            spread(&mut self.accs, discharged, reserve, AccGroup::can_discharge, take);
            supply += discharged;
        }

        let mut delivered = [0; 3];
        for ((got, sat), d) in delivered.iter_mut().zip(&mut self.sat).zip(self.demand) {
            *got = supply.min(d);
            supply -= *got;
            *sat = ratio(*got, d);
        }
        if supply > 0 {
            let put = |g: &mut AccGroup, x: u64| g.charge += x as u128;
            spread(&mut self.accs, supply, room, AccGroup::can_charge, put);
        }
        self.flow = Flow {
            demand: self.demand,
            delivered,
            solar_available: sun,
            solar,
            generated,
            discharged,
            charged: supply,
        };
    }
}

impl Stats {
    /// Counts `ticks` ticks of the same flow.
    pub(crate) fn add(&mut self, f: &Flow, ticks: u64) {
        let of = |v: u64| v as u128 * ticks as u128;
        for (total, v) in self.delivered.iter_mut().zip(f.delivered) {
            *total += of(v);
        }
        self.solar += of(f.solar);
        self.generated += of(f.generated);
        self.discharged += of(f.discharged);
        self.charged += of(f.charged);
    }
}

impl Power {
    /// Runs one tick. `solar[s]` is the current multiplier of surface `s`
    /// (0 at night, 1 at noon, above 1 where the sun is stronger); surfaces
    /// past the end get 0.
    ///
    /// Supply order: solar, generators by priority, then accumulators, which
    /// discharge only for primary and secondary demand. Generation beyond the
    /// demand of all classes charges accumulators, and generators do run to
    /// charge them.
    pub fn tick(&mut self, solar: &[f64]) -> TickReport<'_> {
        self.changed.clear();
        // Rests on suns as they were, so compare before replacing them.
        let fixed = |m: f64| f2i(m * (1u64 << SOLAR_BITS) as f64 + 0.5).max(0) as u64;
        let sun = |s: usize| solar.get(s).map_or(0, |&m| fixed(m));
        for i in 0..self.nets.len() {
            let rest = self.rest[i];
            if rest == RESTING
                || rest != ACTIVE
                    && self.suns.get(rest as usize).copied().unwrap_or(0) == sun(rest as usize)
            {
                continue;
            }
            let net = &mut self.nets[i];
            // The old flow held for every tick skipped since it was computed.
            self.stats[i].add(&net.flow, self.now - self.counted[i]);
            self.counted[i] = self.now;
            let before = net.sat;
            net.tick(sun(net.surface as usize));
            if net.sat != before {
                self.changed.push(NetId(i as u32));
            }
            self.rest[i] = if net.flow.charged != 0 || net.flow.discharged != 0 {
                ACTIVE
            } else if net.solar_peak != 0 {
                net.surface as u32
            } else {
                RESTING
            };
        }
        self.now += 1;
        self.suns.clear();
        self.suns.extend(solar.iter().map(|&m| fixed(m)));
        self.rehomed.clear();
        for m in self.pending.drain(..) {
            if self.members[m.idx()].kind == Kind::Consumer {
                self.rehomed.push(m);
            }
        }
        TickReport { networks: &self.changed, members: &self.rehomed }
    }
}
