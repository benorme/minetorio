//! Floors and made ground: what an item lays, what lies under it, and taking it
//! up again.
//!
//! There are two sorts. *Made ground*, such as a filled lake, lies on what the
//! map had there; a *floor*, such as paving, lies on that or on made ground. So
//! under a tile there are at most two more, and they are kept only where
//! something was laid. A new floor takes the place of the old one, which goes
//! back to whoever laid the new. Taken up, a tile gives its item, and what lay
//! under it is seen again.

use crate::action::{Event, Reject};
use crate::construct::NOBODY;
use crate::entity::Class;
use crate::surface::TileRect;
use crate::world::{World, EDGE};
use std::collections::BTreeMap;
use tp_base::*;

/// Most tiles one action may name.
pub const MOST_TILES: usize = 1024;

rule_struct! {
    /// What an item lays, and on what.
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct Lays {
        pub tile: TileId,
        /// The tiles it goes on: by name in the end, as layers of collision have other
        /// numbers in other rules.
        pub on: Vec<TileId>,
        /// And on the open space round a platform.
        pub space: bool,
    }
}

rule_struct! {
    /// A tile that somebody laid.
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct Floor {
        /// What one gets for taking it up.
        pub item: ItemId,
        pub count: u32,
        /// Ground, on which there can be a floor, and not a floor itself.
        pub ground: bool,
        /// The same, laid the next way round, such as stripes to the other side.
        /// Itself if there is one way only.
        pub next: TileId,
    }
}

rule_struct! {
    /// Filled by the importer.
    #[derive(Clone, Debug, Default)]
    pub struct FloorProtos {
        pub lays: BTreeMap<ItemId, Lays>,
        pub made: BTreeMap<TileId, Floor>,
    }
}

/// The tile right under one that was laid, and the one under that.
pub type Under = (TileId, TileId);
pub const NOTHING_UNDER: Under = (TileId::NONE, TileId::NONE);

impl FloorProtos {
    /// What an item lays, turned so many times.
    pub fn result(&self, item: ItemId, turns: u8) -> Option<TileId> {
        let mut t = self.lays.get(&item)?.tile;
        for _ in 0..turns & 15 {
            t = self.made.get(&t).map_or(t, |f| f.next);
        }
        Some(t)
    }
    /// Whether such ground bears it, leaving aside what stands there.
    pub fn bears(&self, item: ItemId, on: TileId) -> bool {
        self.lays.get(&item).is_some_and(|l| l.on.contains(&on))
    }
    /// Whether it can be laid there and makes a difference.
    pub fn goes_on(&self, item: ItemId, turns: u8, on: TileId) -> bool {
        self.bears(item, on) && self.result(item, turns) != Some(on)
    }
}

impl World {
    /// Lay an item's floor on tiles. Those it does not go on are left out, and
    /// their items returned; refused only if it goes on none.
    pub(crate) fn lay_floor(&mut self, s: SurfaceId, item: ItemId, quality: QualityId, turns: u8, at: &[Pos], by: PlayerId) -> Result<(), Reject> {
        let protos = self.protos.clone();
        let floors = &protos.extra.floors;
        let tile = floors.result(item, turns).ok_or(Reject::BadPrototype)?;
        protos.qualities.get(quality.idx()).ok_or(Reject::BadPrototype)?;
        let ground = floors.made.get(&tile).is_some_and(|f| f.ground);
        self.surfaces.get(s.idx()).ok_or(Reject::NoSuchSurface)?;
        let (mut back, mut spare) = (BTreeMap::<ItemId, u32>::new(), at.len());
        let mut why = Reject::Blocked;
        let mut new = vec![];
        let at = each(at)?;
        // Land that nobody has looked at yet is there before anything lies on it.
        let mut last = None;
        for c in at.iter().map(|t| (t.0.div_euclid(CHUNK), t.1.div_euclid(CHUNK))) {
            if last.replace(c) != Some(c) {
                self.open_chunk(s, c);
            }
        }
        for (x, y) in at {
            let (old, under) = self.surfaces[s.idx()].floor(x, y);
            let goes = match old.is_none() && self.space.platform_on(s).is_some() {
                // Open space, of which nobody keeps a record.
                true => floors.lays[&item].space,
                false => floors.goes_on(item, turns, old),
            };
            let fits = match goes {
                true => self.ground_bears(s, (x, y), old, tile),
                false => Err(Reject::Blocked),
            };
            if let Err(e) = fits {
                why = e;
                continue;
            }
            spare -= 1;
            new.push(match floors.made.get(&old) {
                // On made ground a floor is one more; otherwise it takes the place of what was laid.
                Some(f) if !f.ground || ground => {
                    *back.entry(f.item).or_default() += f.count;
                    ((x, y), tile, under)
                }
                Some(_) => ((x, y), tile, (old, under.0)),
                None => ((x, y), tile, (old, TileId::NONE)),
            });
        }
        if new.is_empty() {
            return Err(why);
        }
        self.retile(s, &new)?;
        self.give(by, ItemStack { item, quality, count: spare as u32 });
        self.give_floors(back, by);
        Ok(())
    }

    /// Take up what was laid on tiles, down to what is under it. Refused only
    /// if none of them comes up.
    pub(crate) fn take_floor(&mut self, s: SurfaceId, at: &[Pos], by: PlayerId) -> Result<(), Reject> {
        let protos = self.protos.clone();
        let made = &protos.extra.floors.made;
        let platform = self.space.platform_on(s).is_some();
        self.surfaces.get(s.idx()).ok_or(Reject::NoSuchSurface)?;
        let mut back = BTreeMap::<ItemId, u32>::new();
        let mut why = Reject::NotSupported;
        let mut new = vec![];
        for (x, y) in each(at)? {
            let (old, under) = self.surfaces[s.idx()].floor(x, y);
            let Some(f) = made.get(&old).filter(|f| under.0.is_some() || platform && f.ground) else { continue };
            match self.ground_bears(s, (x, y), old, under.0) {
                Err(e) => why = e,
                Ok(()) => {
                    *back.entry(f.item).or_default() += f.count;
                    new.push(((x, y), under.0, (under.1, TileId::NONE)));
                }
            }
        }
        if new.is_empty() {
            return Err(why);
        }
        self.retile(s, &new)?;
        self.give_floors(back, by);
        Ok(())
    }

    /// A tile does not remember the quality of its item.
    fn give_floors(&mut self, back: BTreeMap<ItemId, u32>, by: PlayerId) {
        let quality = self.protos.base_quality();
        back.into_iter().for_each(|(item, count)| self.give(by, ItemStack { item, quality, count }));
    }

    /// Whether what is on a tile can stay when its ground changes. What swims
    /// is in nobody's way: it is gone when a lake is filled.
    fn ground_bears(&self, s: SurfaceId, (x, y): (i32, i32), old: TileId, new: TileId) -> Result<(), Reject> {
        let mask = |t: TileId| self.protos.tiles.get(t.idx()).map_or(0, |t| t.mask);
        let holds = |t: TileId| self.protos.tiles.get(t.idx()).is_some_and(|t| t.holds);
        let more = mask(new) & !mask(old);
        let one = TileRect { x0: x, y0: y, w: 1, h: 1 };
        if holds(old) && !holds(new) && self.anything_lies(s, one) {
            return Err(Reject::Blocked);
        }
        if new.is_none() && !self.on_tile(s, x, y).is_empty() {
            return Err(Reject::Blocked);
        }
        if more == 0 {
            return Ok(());
        }
        let stands = self.on_tile(s, x, y).into_iter().any(|id| self.meets(id, more) == Some(false));
        // Bent track lies elsewhere than its footprint.
        let track = || self.protos.entities.iter().any(|(_, p)| Class::of(&p.data) == Class::Track && p.mask & more != 0);
        if stands || self.track_in(s, one) && track() {
            return Err(Reject::Blocked);
        }
        Ok(())
    }

    /// Whether something is in the way of ground with these layers, and if so
    /// whether it gives way: what is dead and covers no tile, such as fish.
    fn meets(&self, id: EntityId, layers: u64) -> Option<bool> {
        let p = &self.protos.entities[self.ents.info(id)?.proto.idx()];
        match Class::of(&p.data) {
            Class::Track => None,
            class => (p.mask & layers != 0).then_some(class == Class::Inert && !p.solid),
        }
    }

    /// What covers or overlaps a tile, in id order.
    fn on_tile(&self, s: SurfaceId, x: i32, y: i32) -> Vec<EntityId> {
        let surface = &self.surfaces[s.idx()];
        let Some(c) = surface.chunk(x.div_euclid(CHUNK), y.div_euclid(CHUNK)) else { return vec![] };
        let here = |id: &EntityId| self.ents.info(*id).is_some_and(|i| self.rect(i).contains(x, y));
        let mut v: Vec<EntityId> = c.overlay.iter().copied().filter(here).collect();
        v.extend(Some(surface.at(x, y)).filter(|e| e.is_some()));
        v.sort_unstable();
        v
    }

    /// Give tiles, each named once, other ground, with what lies under it. All
    /// or nothing.
    fn retile(&mut self, s: SurfaceId, new: &[((i32, i32), TileId, Under)]) -> Result<(), Reject> {
        let mut chunks = BTreeMap::<(i32, i32), Vec<usize>>::new();
        for (i, ((x, y), ..)) in new.iter().enumerate() {
            chunks.entry((x.div_euclid(CHUNK), y.div_euclid(CHUNK))).or_default().push(i);
        }
        let index = |(x, y): (i32, i32)| (y.rem_euclid(CHUNK) * CHUNK + x.rem_euclid(CHUNK)) as usize;
        let mut after = vec![];
        for (&(cx, cy), which) in &chunks {
            let old = match self.surfaces[s.idx()].chunk(cx, cy) {
                Some(c) => c.tiles.clone(),
                None => vec![TileId::NONE; (CHUNK * CHUNK) as usize],
            };
            let mut tiles = old.clone();
            which.iter().for_each(|&i| tiles[index(new[i].0)] = new[i].1);
            self.tiles_fit(s, cx, cy, &tiles)?; // space
            after.push((old, tiles));
        }
        for ((&(cx, cy), which), (old, tiles)) in chunks.iter().zip(&after) {
            for &i in which {
                let ((x, y), tile, under) = new[i];
                self.drown(s, (x, y), tile);
                self.surfaces[s.idx()].set_under(x, y, under);
            }
            self.set_ground(s, cx, cy, old, tiles);
        }
        Ok(())
    }

    /// Whatever swims where ground is made dies. Open space, what is left of a
    /// platform's tile, is no ground.
    fn drown(&mut self, s: SurfaceId, (x, y): (i32, i32), tile: TileId) {
        let Some(mask) = self.protos.tiles.get(tile.idx()).map(|t| t.mask) else { return };
        for id in self.on_tile(s, x, y) {
            if self.meets(id, mask) == Some(true) {
                self.combat.dying = true;
                let _ = self.mine(id, NOBODY);
                self.combat.dying = false;
            }
        }
    }

    /// The ground of a chunk is another now: everything that goes by it hears.
    pub(crate) fn set_ground(&mut self, surface: SurfaceId, cx: i32, cy: i32, old: &[TileId], tiles: &[TileId]) {
        self.surfaces[surface.idx()].set_tiles(cx, cy, tiles);
        self.ground_changed(surface, cx, cy, old, tiles);
        // --- space ---
        if let Some(p) = self.space.platform_on(surface) {
            self.platform_tiles(p, cx, cy, old, tiles);
            self.weigh_platform(p);
        }
        self.survey(surface, cx, cy); // combat
        self.events.push(Event::TilesChanged { surface, cx, cy });
    }
}

/// The tiles an action names, each once, in order.
fn each(at: &[Pos]) -> Result<Vec<(i32, i32)>, Reject> {
    if at.len() > MOST_TILES || at.iter().any(|p| p.x.unsigned_abs().max(p.y.unsigned_abs()) > EDGE / FX as u32) {
        return Err(Reject::NotSupported);
    }
    let mut v: Vec<_> = at.iter().map(|p| (p.y, p.x)).collect();
    v.sort_unstable();
    v.dedup();
    Ok(v.into_iter().map(|(y, x)| (x, y)).collect())
}
