//! Platforms under way.

use crate::math::{lerp, pow};
use crate::*;

pub(crate) enum Moved {
    Along { scroll: i64 },
    /// At one end of the route.
    To { scroll: i64, end: LocationId, over: i64 },
}

impl Space {
    /// The part of the drag that depends on mass, Q16 per squared speed.
    pub(crate) fn drag_factor(t: &Tuning, mass: u64) -> u64 {
        let ratio = ((mass as u128) << 32) / t.drag_mass_unit.max(1) as u128;
        let f = pow(ratio.min(u64::MAX as u128) as u64, t.drag_mass_exponent_q16);
        ((f as u128 * t.drag_quadratic_q16 as u128) >> 32).min(1 << 60) as u64
    }

    /// Advances platform `p` by one tick.
    pub(crate) fn fly(&mut self, p: u32, query: &impl Query) -> Moved {
        self.work.platforms_moved += 1;
        let t = &self.tuning;
        let pl = &mut self.platforms[p as usize];
        let offered = if pl.thrusting { query.thrust(PlatformId(p)) } else { 0 };
        let used = {
            let (v, m) = (pl.speed as u128, pl.mass.max(1) as u128);
            let half = t.thrust_half_mass.max(1) as u128;
            // Forces in Q16.
            let square = (v * v) >> 32;
            let drag = ((square * pl.drag as u128) >> 32) + ((v * t.drag_linear_q16 as u128) >> 32) + ((t.drag_base as u128) << 16);
            let push = |thrust: u64| ((thrust as u128) << 16) * half / (half + m);
            let heavy = (m * t.inertia.max(1) as u128) as i128;
            let gain = |thrust: u64| ((push(thrust) as i128 - drag as i128) << 16) / heavy;
            let mut used = offered;
            let mut speed = v as i128 + gain(used);
            if speed > t.max_speed as i128 {
                speed = t.max_speed as i128;
                // Only what holds that speed, rounded up.
                let need = (speed - v as i128) * heavy / (1 << 16) + drag as i128;
                let need = need.max(0) as u128 * (half + m) / half;
                used = need.div_ceil(1 << 16).min(offered as u128) as u64;
            }
            pl.speed = speed.max(0) as i64;
            used
        };
        if offered > 0 {
            self.out.effects.push(Effect::Burn { platform: PlatformId(p), used, offered });
        }
        let r = &self.map.routes[pl.route.idx()];
        let end = r.end();
        let pull = |l: LocationId| self.map.locations[l.idx()].pull;
        let drift = lerp(-pull(r.from), pull(r.to), pl.pos as u64 / r.length as u64);
        let step = if pl.forward { pl.speed } else { -pl.speed } + drift;
        // Positive when asteroids come from ahead.
        let along = if pl.forward { step } else { -step };
        let scroll = (((along as i128 * t.scroll_q16 as i128) >> 24) as i64).clamp(-TILE, TILE);
        let pos = pl.pos + step;
        pl.pos = pos.clamp(0, end);
        // The end it is leaving only takes it back if it has given up.
        let idle = offered == 0 && pl.speed == 0;
        let to = |end, over| Moved::To { scroll, end, over };
        if pos >= end && (pl.forward || idle || !pl.thrusting) {
            to(r.to, if pl.forward { pos - end } else { 0 })
        } else if pos <= 0 && (!pl.forward || idle || !pl.thrusting) {
            to(r.from, if pl.forward { 0 } else { -pos })
        } else {
            Moved::Along { scroll }
        }
    }

    /// Reports surface properties when they have moved a step.
    pub(crate) fn report_properties(&mut self, p: u32) {
        let pl = &mut self.platforms[p as usize];
        let r = &self.map.routes[pl.route.idx()];
        let f = pl.pos as u64 / r.length as u64;
        let step = ((f as u128 * self.tuning.property_steps as u128) >> 32) as u32;
        if step == pl.property_step {
            return;
        }
        pl.property_step = step;
        let (a, b) = (&self.map.locations[r.from.idx()].properties, &self.map.locations[r.to.idx()].properties);
        for (index, (&a, &b)) in a.iter().zip(b).enumerate() {
            if a != b {
                let value = lerp(a, b, f);
                self.out.effects.push(Effect::Property { platform: PlatformId(p), index: index as u32, value });
            }
        }
    }

    /// Those of the location `p` is at or passes, exactly.
    pub(crate) fn report_local(&mut self, p: u32, at: LocationId) {
        for (index, &value) in self.map.locations[at.idx()].properties.iter().enumerate() {
            self.out.effects.push(Effect::Property { platform: PlatformId(p), index: index as u32, value });
        }
    }
}
