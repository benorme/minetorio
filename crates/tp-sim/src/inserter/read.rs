//! What hosts read of an arm besides its pose.

use super::*;

impl World {
    /// Hand size limit (zero for none), whether the filters name what to leave
    /// alone, and the lanes it may take from, a bit each.
    pub fn arm_settings(&self, id: EntityId) -> Option<(u8, bool, u8)> {
        let i = self.inserter_row(id)?;
        let h = &self.inserters.hot[i];
        let leave = h.filters != NOTHING && self.inserters.filters.data[h.filters as usize].any;
        Some((self.inserters.cold[i].limit, leave, h.lanes & circuit::LANES))
    }
    /// What its hand holds with neither the player nor a wire limiting it.
    pub fn arm_most(&self, id: EntityId) -> Option<u32> {
        self.inserter_row(id)?;
        let info = self.ents.info(id)?;
        let EntityData::Inserter { bulk, stack_bonus, .. } = &self.protos.entities[info.proto.idx()].data else { return None };
        let bonus = self.bonuses(info.force);
        Some((1 + stack_bonus + if *bulk { bonus.bulk_hand } else { bonus.hand }).clamp(1, 255))
    }

    /// The entity it gives to, if that is no belt.
    pub fn arm_feeds(&self, id: EntityId) -> Option<EntityId> {
        let h = &self.inserters.hot[self.inserter_row(id)?];
        (h.flags & DST_LANE == 0 && h.dst < GROUND).then_some(EntityId(h.dst))
    }

    /// How far the present swing is, in 1/65536. An arm that stands is done.
    pub fn arm_progress(&self, id: EntityId) -> Option<u32> {
        let h = &self.inserters.hot[self.inserter_row(id)?];
        let swings = h.state == ToPickup as u8 || h.state == ToDrop as u8;
        Some(if swings { h.job.progress(self.clocks.value(h.job.clock)) } else { 65536 })
    }
}
