//! Items that lie on the ground (DESIGN section 8).
//!
//! A pile is what lies on one tile, or a bare tile an arm ends over with nothing
//! on it. An arm keeps the number of its pile, so nothing is looked up while it
//! works, and it waits on the pile's inventory as on that of a chest: nobody
//! visits what just lies there. A tile without either has no pile.
//!
//! Measured on 2,656 picks at 1,737 spots, and by building on 28 of them:
//! - An arm lays one item and waits while that lies in its way. The next one
//!   follows in the tick in which the first is taken, in whatever order the two
//!   arms run.
//! - An arm takes one item a tick, as soon as one lies there. Of several that
//!   wait the one built last gets it. A hand that is not full waits as long for
//!   another item as over a belt.

use crate::entity::Class;
use crate::inserter::{NOTHING, PIT};
use crate::inventory::Slot;
use crate::surface::TileRect;
use crate::tune;
use crate::world::World;
use crate::InvId;
use tp_base::*;

/// The end of an arm that is over a pile: this plus the pile's number. Entities
/// and lines stay below it.
pub(crate) const GROUND: u32 = crate::entity::MAX_ENTITIES;

/// The pile an arm ends over, if that is what `end` says.
#[inline]
pub(crate) fn pile_of(end: u32) -> Option<usize> {
    (GROUND..PIT).contains(&end).then(|| (end - GROUND) as usize)
}

state_struct! {
    #[derive(Debug, Default)]
    pub struct Pile {
        surface: SurfaceId,
        x: i32,
        y: i32,
        pub(crate) inv: InvId,
        /// Ends of arms over it.
        ends: u32,
        /// Place of each slot's item on the tile, in 1/256.
        at: Vec<(u8, u8)>,
    }
}

state_struct! {
    #[derive(Default)]
    pub struct Ground {
        piles: Vec<Pile>,
        free: Vec<u32>,
    }
}

fn offset(p: Pos) -> (u8, u8) {
    (p.x.rem_euclid(FX) as u8, p.y.rem_euclid(FX) as u8)
}
/// Where an arm lays, as `dst_at`.
pub(crate) fn packed(p: Pos) -> u16 {
    let (x, y) = offset(p);
    x as u16 | (y as u16) << 8
}

impl World {
    /// Whether an item can lie on a tile. What Minecraft has put there does not
    /// count.
    fn bare(&self, s: SurfaceId, x: i32, y: i32) -> bool {
        let row = &self.surfaces[s.idx()];
        let holds = match self.protos.tiles.get(row.tile(x, y).idx()) {
            Some(t) => t.holds,
            // Ground nobody described, but not beside a platform.
            None => self.space.platform_on(s).is_none(),
        };
        holds && row.at(x, y).is_none() && !self.track_in(s, TileRect { x0: x, y0: y, w: 1, h: 1 })
    }

    fn pile_make(&mut self, s: SurfaceId, x: i32, y: i32) -> usize {
        if let Some(p) = self.surfaces[s.idx()].pile(x, y) {
            return p as usize;
        }
        let pile = Pile { surface: s, x, y, inv: self.inv.alloc(1, false), ends: 0, at: vec![(0, 0)] };
        let p = match self.ground.free.pop() {
            Some(p) => {
                self.ground.piles[p as usize] = pile;
                p
            }
            None => {
                self.ground.piles.push(pile);
                self.ground.piles.len() as u32 - 1
            }
        };
        self.surfaces[s.idx()].set_pile(x, y, Some(p));
        p as usize
    }

    /// Forget a pile that has nothing left and nobody over it.
    fn pile_settle(&mut self, p: usize) {
        let pile = &self.ground.piles[p];
        if pile.ends > 0 || pile.inv.is_none() || self.inv.slots(pile.inv).iter().any(|s| s.count > 0) {
            return;
        }
        let Pile { surface, x, y, inv, .. } = std::mem::take(&mut self.ground.piles[p]);
        self.ground.piles[p].inv = InvId::NONE;
        self.inv.release(&mut self.ents, inv);
        self.surfaces[surface.idx()].set_pile(x, y, None);
        self.ground.free.push(p as u32);
    }

    /// What an arm ends over where no entity is.
    pub(crate) fn ground_end(&mut self, s: SurfaceId, at: Pos) -> u32 {
        let (x, y) = at.tile();
        if self.bare(s, x, y) { GROUND + self.pile_make(s, x, y) as u32 } else { NOTHING }
    }
    /// Its ends were `old` and are `new`.
    pub(crate) fn ground_ends(&mut self, old: [u32; 2], new: [u32; 2]) {
        for p in new.into_iter().filter_map(pile_of) {
            self.ground.piles[p].ends += 1;
        }
        for p in old.into_iter().filter_map(pile_of) {
            self.ground.piles[p].ends -= 1;
            self.pile_settle(p);
        }
    }

    #[inline]
    pub(crate) fn pile_inv(&self, p: usize) -> InvId {
        self.ground.piles[p].inv
    }

    /// Lay one item down at a place, if none is in the way there.
    pub(crate) fn pile_lay(&mut self, p: usize, at: u16, item: ItemId, quality: QualityId) -> bool {
        let (x, y) = ((at & 0xFF) as u8, (at >> 8) as u8);
        let pile = &self.ground.piles[p];
        let near = |a: u8, b: u8| (a as i32 - b as i32).abs() < tune::ITEM_WIDTH;
        let mut empty = None;
        for (k, s) in self.inv.slots(pile.inv).iter().enumerate() {
            if s.count == 0 {
                empty = empty.or(Some(k));
            } else if near(pile.at[k].0, x) && near(pile.at[k].1, y) {
                return false;
            }
        }
        self.pile_put(p, empty, (x, y), Slot { item, quality, count: 1 });
        true
    }

    fn pile_put(&mut self, p: usize, empty: Option<usize>, at: (u8, u8), what: Slot) {
        let pile = &mut self.ground.piles[p];
        let k = empty.unwrap_or(pile.at.len());
        if k == pile.at.len() {
            pile.at.push(at);
            self.inv.resize(&mut self.ents, pile.inv, k as u16 + 1);
        }
        pile.at[k] = at;
        self.inv.slots_mut(pile.inv)[k] = what;
        self.inv.wake_add_now(&mut self.ents, pile.inv);
    }

    /// Pick one item up from a slot.
    pub(crate) fn pile_take(&mut self, p: usize, k: usize) {
        let inv = self.ground.piles[p].inv;
        let s = &mut self.inv.slots_mut(inv)[k];
        s.count -= 1;
        if s.count == 0 {
            *s = Slot::EMPTY;
        }
        self.inv.wake_remove_now(&mut self.ents, inv);
    }

    /// Everything on a tile, which is empty then.
    fn pile_clear(&mut self, p: usize) -> Vec<(Pos, ItemStack)> {
        let Pile { x, y, inv, ref at, .. } = self.ground.piles[p];
        let slots = self.inv.slots_mut(inv);
        let place = |(dx, dy): (u8, u8)| Pos::new(x * FX + dx as i32, y * FX + dy as i32);
        let all = at.iter().zip(slots.iter()).filter(|(_, s)| s.count > 0).map(|(a, s)| (place(*a), s.stack())).collect();
        slots.fill(Slot::EMPTY);
        self.inv.wake_remove_now(&mut self.ents, inv);
        self.pile_settle(p);
        all
    }

    /// Something was built. What lay in its way goes to whoever built it, or on
    /// along the new belt.
    pub(crate) fn ground_built_on(&mut self, id: EntityId, s: SurfaceId, r: TileRect, by: PlayerId) {
        let track = matches!(self.ents.locate(id), Some((Class::Track, _)));
        for p in self.surfaces[s.idx()].piles_in(if track { r.grown(2) } else { r }) {
            let Pile { x, y, .. } = self.ground.piles[p as usize];
            if self.bare(s, x, y) {
                continue;
            }
            for (at, st) in self.pile_clear(p as usize) {
                match self.lane_point(id, at) {
                    Some(l) => {
                        let k = l.side();
                        let payload = tp_belt::Payload::new(st.item, st.quality, st.count.min(255) as u8);
                        self.reseed.push((s.0 as u16, l.lines[k], l.pos[k], payload));
                    }
                    None => self.give(by, st),
                }
            }
        }
    }

    /// The tiles of a chunk changed. What lay where nothing can lie now is gone.
    pub(crate) fn ground_lost(&mut self, s: SurfaceId, cx: i32, cy: i32) {
        for p in self.surfaces[s.idx()].piles_in(TileRect { x0: cx * CHUNK, y0: cy * CHUNK, w: CHUNK, h: CHUNK }) {
            let Pile { x, y, .. } = self.ground.piles[p as usize];
            let tile = self.surfaces[s.idx()].tile(x, y);
            if self.protos.tiles.get(tile.idx()).is_some_and(|t| !t.holds) {
                self.pile_clear(p as usize);
            }
        }
    }

    /// Put something down, whatever is there already. For import.
    pub(crate) fn ground_restore(&mut self, s: SurfaceId, at: Pos, st: ItemStack) {
        let (x, y) = at.tile();
        let p = self.pile_make(s, x, y);
        let empty = self.inv.slots(self.ground.piles[p].inv).iter().position(|s| s.count == 0);
        self.pile_put(p, empty, offset(at), Slot { item: st.item, quality: st.quality, count: st.count });
    }

    // --- views ------------------------------------------------------------------

    fn on_pile(&self, p: &Pile) -> impl Iterator<Item = (Pos, ItemStack)> + '_ {
        let (x, y) = (p.x * FX, p.y * FX);
        let slots = if p.inv.is_none() { &[] } else { self.inv.slots(p.inv) };
        let at: Vec<_> = if slots.iter().any(|s| s.count > 0) { p.at.clone() } else { vec![] };
        at.into_iter().zip(slots).filter(|(_, s)| s.count > 0).map(move |((dx, dy), s)| (Pos::new(x + dx as i32, y + dy as i32), s.stack()))
    }
    pub(crate) fn anything_lies(&self, s: SurfaceId, r: TileRect) -> bool {
        self.surfaces[s.idx()].piles_in(r).into_iter().any(|p| self.on_pile(&self.ground.piles[p as usize]).next().is_some())
    }
    /// Everything that lies on the ground.
    pub fn lying(&self) -> impl Iterator<Item = (SurfaceId, Pos, ItemStack)> + '_ {
        self.ground.piles.iter().flat_map(move |p| self.on_pile(p).map(move |(at, st)| (p.surface, at, st)))
    }
    /// What lies in a chunk, by tile.
    pub fn lying_in(&self, s: SurfaceId, cx: i32, cy: i32) -> impl Iterator<Item = (Pos, ItemStack)> + '_ {
        let chunk = self.surfaces[s.idx()].chunk(cx, cy);
        chunk.into_iter().flat_map(|c| &c.piles).flat_map(move |(_, p)| self.on_pile(&self.ground.piles[*p as usize]))
    }
    pub(crate) fn ground_bytes(&self) -> usize {
        self.ground.piles.capacity() * size_of::<Pile>() + self.ground.piles.iter().map(|p| p.at.capacity() * 2).sum::<usize>()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::action::{role, ActionKind};
    use crate::testing::{self as t, Driver};
    use crate::Event;

    impl World {
        /// Every pile is known to its tile, has the ends that arms say, and is
        /// there for a reason.
        fn ground_audit(&self) {
            let mut ends = vec![0; self.ground.piles.len()];
            for h in &self.inserters.hot {
                h.ends().into_iter().filter_map(pile_of).for_each(|p| ends[p] += 1);
            }
            let mut live = 0;
            for (p, pile) in self.ground.piles.iter().enumerate() {
                assert_eq!(pile.ends, ends[p]);
                if pile.inv.is_none() {
                    assert!(self.ground.free.contains(&(p as u32)));
                    continue;
                }
                live += 1;
                let slots = self.inv.slots(pile.inv);
                assert_eq!(slots.len(), pile.at.len());
                assert!(pile.ends > 0 || slots.iter().any(|s| s.count > 0));
                assert_eq!(self.surfaces[pile.surface.idx()].pile(pile.x, pile.y), Some(p as u32));
            }
            let known: usize = self.surfaces.iter().flat_map(|s| s.chunk_coords().map(|(x, y)| s.chunk(x, y).unwrap().piles.len())).sum();
            assert_eq!((live, live + self.ground.free.len()), (known, self.ground.piles.len()));
        }
    }

    /// Ratchets in bins, hands and on belts, and what lies there.
    fn ratchets(d: &Driver) -> u32 {
        let item = d.stack("ratchet", 0).item;
        let w = &d.world;
        let stored = w.entities().iter().map(|(e, _)| d.count(e, role::MAIN, "ratchet") + w.arm(e).filter(|a| a.held.item == item).map_or(0, |a| a.held.count));
        let on_belts = w.belt_net(SurfaceId(0)).unwrap().stats().items;
        stored.sum::<u32>() + on_belts + w.lying().map(|l| l.2.count).sum::<u32>()
    }

    /// Building, turning, mining and other ground in any order: no pile is lost,
    /// kept for nothing or counted wrong, and where the ground stays as it is no
    /// item appears or disappears.
    #[test]
    fn piles_come_and_go_with_what_needs_them() {
        let s = SurfaceId(0);
        let mut most = 0;
        for seed in 0..16 {
            let mut rng = Rng::new(seed);
            let mut d = Driver::new(t::protos());
            let [turf, bog] = ["turf", "bog"].map(|n| d.world.protos().tile(n).unwrap());
            let (mut put, mut back) = (0, 0);
            for i in 0..9 {
                d.build("bin", i % 3 * 3 + 1, i / 3 * 3 + 1);
                d.run(1);
                d.put(d.at(i % 3 * 3 + 1, i / 3 * 3 + 1), role::MAIN, "ratchet", 50);
                put += 50;
            }
            for _ in 0..400 {
                let (x, y) = (rng.below(9) as i32, rng.below(9) as i32);
                let dir = Dir(rng.below(4) as u8 * 4);
                let here = d.world.entity_at(s, x, y);
                match (rng.below(12), here) {
                    (0..=4, None) => d.build_dir(["claw", "claw-long", "claw-bulk"][rng.below(3) as usize], x, y, dir),
                    (5, None) => d.build("bin", x, y),
                    (6, None) => d.build_dir("slatway", x, y, dir),
                    (7, Some(e)) => d.act(ActionKind::Rotate { entity: e, dir }),
                    (8, Some(e)) => d.act(ActionKind::Mine { entity: e }),
                    (9 | 10, Some(e)) if d.world.slots(e, role::MAIN).is_some() => {
                        d.put(e, role::MAIN, "ratchet", 7);
                        put += 7;
                    }
                    (11, _) if seed % 2 == 1 && rng.below(4) == 0 => {
                        let tiles = (0..1024).map(|_| if rng.below(20) == 0 { bog } else { turf }).collect();
                        d.act(ActionKind::SetTiles { surface: s, cx: 0, cy: 0, tiles });
                    }
                    _ => {}
                }
                d.run(1 + rng.below(30) as u64);
                d.world.ground_audit();
                most = most.max(d.world.lying().count());
                for e in d.events() {
                    match e {
                        Event::GiveItems { stack, .. } if stack.item == d.stack("ratchet", 0).item => back += stack.count,
                        Event::ItemSpilled { stack, .. } => back += stack.count,
                        _ => {}
                    }
                }
                if seed % 2 == 0 {
                    assert_eq!(ratchets(&d) + back, put, "seed {seed}, tick {}", d.world.now());
                }
            }
            let mut e = d.resume(World::load(&d.world.save()).unwrap());
            e.world.ground_audit();
            e.run(100);
            d.run(100);
            assert_eq!(d.world.checksum(), e.world.checksum());
            // With everything gone nothing is kept.
            let all: Vec<_> = d.world.entities().iter().map(|e| e.0).collect();
            all.into_iter().for_each(|entity| d.act(ActionKind::Mine { entity }));
            for (cx, cy) in [(0, 0), (-1, 0), (0, -1), (-1, -1)] {
                d.act(ActionKind::SetTiles { surface: s, cx, cy, tiles: vec![bog; 1024] });
            }
            d.run(2);
            d.world.ground_audit();
            assert_eq!((d.world.lying().count(), d.world.ground.free.len()), (0, d.world.ground.piles.len()));
        }
        assert!(most > 5, "{most}: that tested little");
    }
}
