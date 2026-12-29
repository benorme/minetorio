//! A player gathers up what lies on belts round them.

use crate::action::Reject;
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;
use tp_belt::{Payload, SegId};

/// No arm is longer than this, whatever the host says.
const FAR: u32 = 4 * FX as u32;

impl World {
    /// See `ActionKind::Gather`. All in whole numbers, as what is taken has to be the same everywhere.
    pub(crate) fn gather(&mut self, player: PlayerId, surface: SurfaceId, pos: Pos, reach: u32) -> Result<(), Reject> {
        if surface.idx() >= self.belts.len() || self.surface(surface).is_none() {
            return Err(Reject::NoSuchSurface);
        }
        if reach > FAR {
            return Err(Reject::NotSupported);
        }
        let tile = |v: i32| v.div_euclid(FX);
        let r = reach as i32;
        let (x0, y0) = (tile(pos.x.saturating_sub(r)), tile(pos.y.saturating_sub(r)));
        let area = TileRect { x0, y0, w: tile(pos.x.saturating_add(r)) - x0 + 1, h: tile(pos.y.saturating_add(r)) - y0 + 1 };
        let mut found: Vec<(SegId, u32, Payload)> = vec![];
        self.visit_entities(surface, area, |id, _| {
            self.visit_runs(id, |run| {
                let net = &self.belts[surface.idx()].net;
                let at = net.locate(run.line, 0);
                // An item on a joint belongs to the line before it.
                for it in net.items(at.seg, at.pos + (at.pos > 0) as i32, at.pos + run.len) {
                    let p = run.place(it.pos - at.pos);
                    let (dx, dy) = ((p.x - pos.x) as i64, (p.y - pos.y) as i64);
                    if dx * dx + dy * dy <= r as i64 * r as i64 {
                        found.push((at.seg, it.index, it.payload));
                    }
                }
            });
        });
        // From the back of each segment, so that the others keep their places meanwhile.
        found.sort_by_key(|f| std::cmp::Reverse((f.0 .0, f.1)));
        found.dedup_by_key(|f| (f.0, f.1));
        let mut got: Vec<ItemStack> = vec![];
        for (seg, index, payload) in found {
            let took = self.belts[surface.idx()].net.take(seg, index);
            debug_assert_eq!(took, Some(payload));
            let Some(st) = took.map(crate::belts::stack_of) else { continue };
            match got.iter_mut().find(|g| (g.item, g.quality) == (st.item, st.quality)) {
                Some(g) => g.count += st.count,
                None => got.push(st),
            }
        }
        got.sort_by_key(|g| (g.item, g.quality));
        got.into_iter().for_each(|st| self.give(player, st));
        Ok(())
    }
}
