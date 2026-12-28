//! Which chunks a force has seen: what a map may show it. Radars tell inside the
//! tick, the host tells where players are (`ActionKind::See`), an import tells what
//! was seen before. Nothing in the tick asks.

use std::collections::BTreeMap;
use tp_base::*;

/// Chunks to a side of a region.
pub const REGION: i32 = 32;
/// A bit per chunk, a word per row.
pub type Region = [u32; REGION as usize];

state_struct! {
    /// By force, surface and region (row first). A region nobody saw anything of is left out.
    #[derive(Default)]
    pub struct Seen { regions: BTreeMap<((ForceId, SurfaceId), (i32, i32)), Region> }
}

impl crate::World {
    pub fn seen(&self) -> &Seen {
        &self.seen
    }
}

impl Seen {
    /// The chunks up to `reach` around one.
    pub(crate) fn mark(&mut self, force: ForceId, surface: SurfaceId, (cx, cy): (i32, i32), reach: u8) {
        let reach = reach as i32;
        for y in cy.saturating_sub(reach)..=cy.saturating_add(reach) {
            for x in cx.saturating_sub(reach)..=cx.saturating_add(reach) {
                let at = (y.div_euclid(REGION), x.div_euclid(REGION));
                self.regions.entry(((force, surface), at)).or_default()[y.rem_euclid(REGION) as usize] |= 1 << x.rem_euclid(REGION);
            }
        }
    }
    /// What a force knows of a surface: `(x, y)` of each region and its chunks. When
    /// forces come to share their maps, this is the place.
    pub fn of(&self, force: ForceId, surface: SurfaceId) -> impl Iterator<Item = ((i32, i32), &Region)> {
        let whose = (force, surface);
        self.regions.range((whose, (i32::MIN, i32::MIN))..=(whose, (i32::MAX, i32::MAX))).map(|(k, r)| ((k.1 .1, k.1 .0), r))
    }
    pub fn has(&self, force: ForceId, surface: SurfaceId, cx: i32, cy: i32) -> bool {
        let at = (cy.div_euclid(REGION), cx.div_euclid(REGION));
        self.regions.get(&((force, surface), at)).is_some_and(|r| r[cy.rem_euclid(REGION) as usize] >> cx.rem_euclid(REGION) & 1 == 1)
    }
    pub fn count(&self, force: ForceId, surface: SurfaceId) -> u32 {
        self.of(force, surface).flat_map(|(_, r)| r).map(|row| row.count_ones()).sum()
    }
}
