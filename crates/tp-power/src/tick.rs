//! The per-tick pass.

use super::{f2i, AccGroup, Flow, Net, Power, Stats, ACTIVE, CLOCK_ONE, RESTING};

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

/// Serves `demand` from `supply`: `(satisfaction, energy)`.
///
/// The energy is what the rounded-down satisfaction costs, `ceil(demand * sat /
/// CLOCK_ONE)`, which never exceeds the supply. The crumb between the two (under
/// a millionth of the demand) is not produced at all, so energy taken from
/// sources, energy delivered and clock progress always agree.
#[inline]
fn serve(demand: u64, supply: u64) -> (u64, u64) {
    if supply >= demand {
        return (CLOCK_ONE, demand);
    }
    let (d, one) = (demand as u128, CLOCK_ONE as u128);
    let sat = supply as u128 * one / d;
    (sat as u64, (d * sat).div_ceil(one) as u64)
}

impl Net {
    fn tick(&mut self, solar_mult: u64) {
        let demand = self.demand;
        let (mut room, mut reserve) = (0u64, 0u64);
        for g in &self.accs {
            room += g.can_charge();
            reserve += g.can_discharge();
        }
        let sun = (self.solar_peak as u128 * solar_mult as u128) >> SOLAR_BITS;
        let sun = sun.min(u64::MAX as u128) as u64;
        // What solar and generators could give; accumulators back it up for the
        // first two classes only.
        let own = self.gens.iter().fold(sun, |a, t| a.saturating_add(t.max));

        // Once a class goes short, nothing is left for the ones after it.
        let mut delivered = [0; 3];
        let mut spent = 0;
        let mut short = false;
        for c in 0..3 {
            let supply = if c < 2 { own.saturating_add(reserve) } else { own };
            let left = if short { 0 } else { supply.saturating_sub(spent) };
            (self.sat[c], delivered[c]) = serve(demand[c], left);
            spent += delivered[c];
            short |= self.sat[c] < CLOCK_ONE;
        }
        let discharged = spent.saturating_sub(own);
        let charged = if short { 0 } else { room.min(own.saturating_sub(spent)) };

        let mut left = spent - discharged + charged;
        let solar = sun.min(left);
        left -= solar;
        let generated = left;
        for t in &mut self.gens {
            t.avail = t.max;
            t.used = left.min(t.max);
            left -= t.used;
        }
        if discharged > 0 {
            let take = |g: &mut AccGroup, x: u64| g.charge -= x as u128;
            spread(&mut self.accs, discharged, reserve, AccGroup::can_discharge, take);
        }
        if charged > 0 {
            let put = |g: &mut AccGroup, x: u64| g.charge += x as u128;
            spread(&mut self.accs, charged, room, AccGroup::can_charge, put);
        }
        self.flow =
            Flow { demand, delivered, solar_available: sun, offered: own, solar, generated, discharged, charged };
    }
}

impl Stats {
    /// Counts `ticks` ticks of the same flow.
    pub(crate) fn add(&mut self, f: &Flow, ticks: u64) {
        let of = |v: u64| v as u128 * ticks as u128;
        for (total, v) in self.demand.iter_mut().zip(f.demand).chain(self.delivered.iter_mut().zip(f.delivered)) {
            *total += of(v);
        }
        self.offered += of(f.offered);
        self.solar += of(f.solar);
        self.generated += of(f.generated);
        self.discharged += of(f.discharged);
        self.charged += of(f.charged);
    }
    /// Replaces every total by `f` of it and that of `o`.
    pub(crate) fn each(&mut self, o: &Stats, f: fn(u128, u128) -> u128) {
        let classes = self.demand.iter_mut().zip(o.demand).chain(self.delivered.iter_mut().zip(o.delivered));
        classes.for_each(|(a, b)| *a = f(*a, b));
        let own = [&mut self.offered, &mut self.solar, &mut self.generated, &mut self.discharged, &mut self.charged];
        let other = [o.offered, o.solar, o.generated, o.discharged, o.charged];
        own.into_iter().zip(other).for_each(|(a, b)| *a = f(*a, b));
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
    /// charge them. Afterwards every class clock has advanced by its
    /// satisfaction in this tick.
    pub fn tick(&mut self, solar: &[f64]) {
        // Rests on suns as they were, so compare before replacing them.
        let fixed = |m: f64| f2i(m * (1u64 << SOLAR_BITS) as f64 + 0.5).max(0) as u64;
        let sun = |s: usize| solar.get(s).map_or(0, |&m| fixed(m));
        for i in self.live.iter().map(|i| i as usize) {
            let rest = self.rest[i];
            if rest == RESTING
                || rest != ACTIVE
                    && self.suns.get(rest as usize).copied().unwrap_or(0) == sun(rest as usize)
            {
                continue;
            }
            let net = &mut self.nets[i];
            // The old flow held for every tick since it was computed.
            let ticks = self.now - self.counted[i];
            self.stats[i].add(&net.flow, ticks);
            for (clock, sat) in net.clock.iter_mut().zip(net.sat) {
                *clock += sat * ticks;
            }
            self.counted[i] = self.now;
            net.tick(sun(net.surface as usize));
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
    }
}
