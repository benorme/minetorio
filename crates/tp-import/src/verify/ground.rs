//! What lies on the ground and in it, and which arms end over it.

use super::*;

/// Surface, place, item and quality.
type Lying = (u8, Pos, ItemId, QualityId);

#[derive(Default)]
pub(super) struct Seen {
    items: Vec<(Lying, u32)>,
    /// Arms without a target that wait for room with a full hand.
    waiting: Vec<(u64, u8, Pos)>,
}

impl Check<'_> {
    pub(super) fn ground_entity(&mut self, e: &Entity<'_>, surface: u32) {
        let Some(s) = self.to.surfaces.iter().find(|s| s.0 == surface).map(|s| s.1 .0 as u8) else { return };
        match &e.class {
            Class::LooseItem(Some(st)) => {
                let st = st.stack();
                self.ground.items.push(((s, e.pos, st.item, st.quality), st.count));
            }
            Class::Inserter(i) if i.drop_target.is_none() && i.held_stack.is_some() => {
                let waits = e.body.as_ref().is_some_and(|b| b.status.as_deref() == Some("waiting_for_space_in_destination"));
                if let (true, Some(unit), Some(at)) = (waits, e.id, i.drop_position) {
                    self.ground.waiting.push((unit, s, at));
                }
            }
            _ => {}
        }
    }

    /// What was paved or filled is there to come up again.
    pub(super) fn under_floors(&mut self, c: &TileChunk, surface: u32) {
        let to = self.to;
        let Some(s) = to.surfaces.iter().find(|s| s.0 == surface).and_then(|s| to.world.surface(s.1)) else { return };
        for &(i, under) in &c.hidden {
            let deeper = c.double_hidden.iter().find(|d| d.0 == i).map_or(TileId::NONE, |d| d.1);
            let (x, y) = (c.cx * CHUNK + i as i32 % CHUNK, c.cy * CHUNK + i as i32 / CHUNK);
            let ours = s.floor(x, y);
            self.out.check("ground under a floor", ours == (c.tiles[i as usize], (under, deeper)), || format!("{x},{y}: {ours:?}"));
        }
    }

    /// What is left in worn wells, and what they began with.
    pub(super) fn wells(&mut self, chunk: &OreChunk, surface: u32) {
        let to = self.to;
        let Some(s) = to.surfaces.iter().find(|s| s.0 == surface).and_then(|s| to.world.surface(s.1)) else { return };
        for o in chunk.resources.iter().flat_map(|r| &r.1) {
            let Some(began) = o.initial else { continue };
            let (x, y) = Pos::new(o.x, o.y).tile();
            let ours = (s.ore(x, y).map(|o| o.1 as u64), s.well(x, y).map(u64::from));
            self.out.check("wells", ours == (Some(o.amount), Some(began)), || format!("{ours:?} instead of {} of {began} at {x},{y}", o.amount));
        }
    }

    pub(super) fn ground(&mut self) {
        let w = &self.to.world;
        let mut ours: BTreeMap<Lying, u32> = BTreeMap::new();
        for (s, at, st) in w.lying() {
            *ours.entry((s.0 as u8, at, st.item, st.quality)).or_default() += st.count;
        }
        for &(what, n) in &self.ground.items {
            let found = ours.get_mut(&what).filter(|m| **m >= n);
            let ok = found.is_some();
            if let Some(m) = found {
                *m -= n;
            }
            self.out.check("item on the ground", ok, || format!("{n} of item {:?} at {:?} on surface {}", what.2, what.1, what.0));
        }
        let more: u32 = ours.values().sum();
        self.out.check("nothing else on the ground", more == 0, || format!("{more} items"));
        // One waits for room either because an item lies there or because none can.
        for &(unit, s, at) in &self.ground.waiting {
            let Some(id) = self.to.entity(unit) else { continue };
            let laid = self.ground.items.iter().any(|i| i.0 .0 == s && i.0 .1 == at);
            let [_, over] = w.arm_over_ground(id).unwrap_or_default();
            let what = if laid { "arm lays on the ground" } else { "arm cannot lay there" };
            self.out.check(what, over == laid, || format!("arm {unit}, over {at:?}"));
        }
    }
}
