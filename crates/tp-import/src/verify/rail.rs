//! Railways against the bundle.

use super::*;
use tp_rail::{SignalState as Light, TrainState as Doing};

/// How far a carriage may lie from where the source has it, 1/256 tile.
const NEAR: i32 = 16;
/// Units half a pump's box holds.
const PUMP_SIDE: f64 = 200.0;

impl Check<'_> {
    pub(super) fn rail_entity(&mut self, id: EntityId, unit: u64, e: &Entity<'_>, body: &Body<'_>) {
        let w = &self.to.world;
        match &e.class {
            Class::Rail(r) => {
                let ours = w.track_ends(id).map(|(ends, len)| (ends.map(|e| (e.pos, e.dir.0, e.layer)), len as i32));
                let end = |e: &RailPoint| (Pos::new(e.x, e.y), e.dir, (e.layer == RailLayer::Elevated) as u8);
                let same = match (&r.rail_ends[..], ours) {
                    ([a, b], Some((ends, len))) => ends == [end(a), end(b)] && Some(len) == r.length,
                    _ => false,
                };
                self.out.check("track ends and length", same, || format!("{ours:?}, rail {unit}"));
            }
            Class::RailSignal(s) => {
                let live = w.signal_state(id);
                self.out.check("signal guards something or not", live.is_some() == !s.signal_guards.is_empty(), || unit.to_string());
                let Some(now) = live else { return };
                let (what, same) = match s.chain_signal_state {
                    None | Some(ChainState::None) => (
                        "signal state",
                        match s.signal_state {
                            Some(SignalState::Closed) => now == Light::Closed,
                            // Who has booked a block shows once trains move.
                            Some(SignalState::Open | SignalState::Reserved) => matches!(now, Light::Open | Light::Reserved),
                            _ => now == Light::ClosedByCircuit,
                        },
                    ),
                    Some(state) => (
                        "chain signal state",
                        match state {
                            ChainState::AllOpen => matches!(now, Light::Open | Light::Reserved),
                            ChainState::PartiallyOpen => now == Light::Partial,
                            _ => now == Light::Closed,
                        },
                    ),
                };
                let was = (s.signal_state, s.chain_signal_state);
                self.out.check(what, same, || format!("{now:?} instead of {was:?}, signal {unit}"));
            }
            Class::TrainStop(s) => {
                let Some(v) = w.stop_view(id) else { return };
                let on = s.stop_on.as_ref().and_then(|o| Some((self.to.entity(o.rail?.unit()?)?, (o.towards? == RailEnd::Back) as u8)));
                let same = Some(v.name) == body.backer_name.as_deref() && v.rail == on && v.limit == s.trains_limit.unwrap_or(u32::MAX);
                self.out.check("stop", same, || format!("{v:?}, stop {unit}"));
                let want = s.trains_count.unwrap_or(0);
                self.out.check("trains at or bound for a stop", v.trains == want, || format!("{} instead of {want}, stop {unit}", v.trains));
            }
            Class::RollingStock(_) => {
                let at = w.carriage(id);
                let near = at.is_some_and(|c| (c.pos.x - e.pos.x).abs().max((c.pos.y - e.pos.y).abs()) <= NEAR);
                self.out.check("carriage on its place", near, || format!("{:?} instead of {:?}, {unit}", at.map(|c| c.pos), e.pos));
                for f in &body.fluids {
                    let Some((fluid, amount)) = w.wagon_fluid(id) else { continue };
                    // A thousandth of a unit is rounding.
                    let ours = amount as f64 / 65536.0;
                    let same = fluid == f.name && (ours - f.amount).abs() < 1e-3;
                    // Up to three pumps, each with half its box on this side.
                    if !same && fluid == f.name && (ours - f.amount).abs() <= 3.0 * PUMP_SIDE {
                        let what = "fluid of a berthed wagon shared with the pumps at it";
                        self.out.explained(what.into(), || format!("{ours} instead of {}, {unit}", f.amount));
                        continue;
                    }
                    self.out.check("fluid in a wagon", same, || format!("{ours} instead of {}, {unit}", f.amount));
                }
            }
            _ => {}
        }
    }

    pub(super) fn train(&mut self, t: &Train<'_>) {
        let w = &self.to.world;
        let cars: Vec<_> = t.carriages.iter().filter_map(|c| self.to.entity(c.unit()?)).collect();
        // A bundle read in part has only some of the trains.
        let Some(v) = cars.first().and_then(|c| w.train_view(*c)) else { return };
        self.out.check("train has its carriages in order", v.cars == cars, || format!("train {}", t.id));
        let stands = matches!(t.state, Some(TrainState::WaitStation | TrainState::DestinationFull));
        if stands {
            let stop = t.station.and_then(|s| self.to.entity(s.unit()?));
            let same = Some(v.stop) == stop && matches!(v.state, Doing::WaitStop | Doing::DestinationFull);
            self.out.check("train stands at its stop", same, || format!("{:?}, train {}", v.state, t.id));
        }
        self.out.check("train in manual mode or not", v.manual == t.manual_mode, || format!("train {}", t.id));
    }
}
