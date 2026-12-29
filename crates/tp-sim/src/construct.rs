//! Work for construction robots: ghosts to build, entities to take away, and
//! items lying at a site until a robot brings them to storage.
//!
//! Each is one job in `tp_logi`, whose tag says which. When a job is done the
//! world does the rest by the same code that player actions run: `build` for a
//! ghost, `mine` for a marked entity.
//!
//! SEAM: an upgrade has both `needs` and `gives`. None is posted yet.

use crate::action::*;
use crate::entity::{Class, EntityInfo};
use crate::surface::TileRect;
use crate::world::World;
use std::collections::BTreeMap;
use tp_base::*;
use tp_logi::{JobId, JobSpec, Key, RobotKind};

/// Top two bits of a job's tag. The rest is the id of the ghost, entity or
/// loose stack.
const KIND: u32 = 3 << 30;
const GHOST: u32 = 0;
const REMOVE: u32 = 1 << 30;
const LOOSE: u32 = 2 << 30;
/// Repair of a damaged entity; see `combat.rs`.
pub(crate) const MEND: u32 = 3 << 30;
/// Stands in for the player when a robot takes something apart.
pub(crate) const NOBODY: PlayerId = PlayerId::NONE;

type Chunk = (u16, (i32, i32));

state_struct! {
    /// A planned entity.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Ghost {
        pub info: EntityInfo,
        /// What builds it, at the quality in `info`.
        pub item: ItemId,
        /// `NONE` while a marked entity is in the way.
        pub job: JobId,
    }
}
state_struct! {
    /// Items at a site, on their way to storage.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Loose { pub surface: SurfaceId, pub pos: Pos, pub stack: ItemStack }
}
state_struct! {
    #[derive(Default)]
    pub struct Sites {
        pub(crate) ghosts: BTreeMap<u32, Ghost>,
        /// Ghosts by the chunks they touch.
        chunks: BTreeMap<Chunk, Vec<u32>>,
        marks: BTreeMap<EntityId, JobId>,
        pub(crate) loose: BTreeMap<u32, Loose>,
        /// Ids of ghosts and loose stacks are not used twice.
        last: u32,
    }
}
impl Sites {
    fn next_id(&mut self) -> u32 {
        self.last += 1;
        assert!(self.last < 1 << 30, "out of site ids");
        self.last
    }
}

fn overlap(a: TileRect, b: TileRect) -> bool {
    a.x0 < b.x0 + b.w && b.x0 < a.x0 + a.w && a.y0 < b.y0 + b.h && b.y0 < a.y0 + a.h
}

impl World {
    // --- ghosts -----------------------------------------------------------------

    pub(crate) fn place_ghost(&mut self, mut info: EntityInfo) -> Result<u32, Reject> {
        self.vet(&info)?;
        info.dir = self.protos.entities[info.proto.idx()].stands(info.dir);
        let item = self.protos.items.iter().position(|(_, p)| p.places == info.proto);
        let item = ItemId(item.ok_or(Reject::NotSupported)? as u16);
        let solid = self.protos.entities[info.proto.idx()].solid;
        let rect = self.rect(&info);
        for g in self.ghosts_near(info.surface, rect) {
            let other = self.robots.sites.ghosts[&g].info;
            if other == info || (solid && self.protos.entities[other.proto.idx()].solid) {
                return Err(Reject::Blocked);
            }
        }
        let clear = self.site_clear(&info)?;
        let id = self.robots.sites.next_id();
        self.robots.sites.ghosts.insert(id, Ghost { info, item, job: JobId::NONE });
        for c in rect.chunks() {
            self.robots.sites.chunks.entry((info.surface.0, c)).or_default().push(id);
        }
        self.plans_changed(&info);
        if clear {
            self.post_ghost(id);
        }
        Ok(id)
    }

    /// Whether the ghost could be built now; an error if it never can, as far
    /// as anyone knows.
    fn site_clear(&self, info: &EntityInfo) -> Result<bool, Reject> {
        let p = &self.protos.entities[info.proto.idx()];
        let s = &self.surfaces[info.surface.idx()];
        self.ground_fits(info)?; // space
        // What it is built straight over is not in its way.
        let over = self.gives_way(info);
        let mut clear = true;
        for (x, y) in self.rect(info).tiles() {
            let (tile, at) = (s.tile(x, y), s.at(x, y));
            if tile.is_some() && self.protos.tiles[tile.idx()].mask & p.mask != 0 {
                return Err(Reject::Blocked);
            }
            clear &= !s.obstacle(x, y);
            if p.solid && at.is_some() {
                if self.robots.sites.marks.contains_key(&at) {
                    clear = false;
                } else if !over.contains(&at) {
                    return Err(Reject::Blocked);
                }
            }
        }
        Ok(clear)
    }

    fn post_ghost(&mut self, id: u32) {
        let g = self.robots.sites.ghosts[&id];
        let needs = Some((Key::new(g.item, g.info.quality), 1));
        let job = self.post(&g.info, needs, None, GHOST | id);
        self.robots.sites.ghosts.get_mut(&id).expect("just read").job = job;
    }

    fn post(&mut self, at: &EntityInfo, needs: Option<(Key, u32)>, gives: Option<(Key, u32)>, tag: u32) -> JobId {
        let spec = JobSpec { surface: at.surface, force: at.force, pos: at.pos, needs, gives, work: 0, tag };
        self.robots.logi.add_job(spec)
    }

    /// Ghosts whose chunks touch a rectangle, by id.
    fn ghosts_near(&self, s: SurfaceId, r: TileRect) -> Vec<u32> {
        let mut v: Vec<u32> = r.chunks().filter_map(|c| self.robots.sites.chunks.get(&(s.0, c))).flatten().copied().collect();
        v.sort_unstable();
        v.dedup();
        v.retain(|g| overlap(self.rect(&self.robots.sites.ghosts[g].info), r));
        v
    }

    fn drop_ghost(&mut self, id: u32) -> Option<Ghost> {
        let g = self.robots.sites.ghosts.remove(&id)?;
        self.plans_changed(&g.info);
        for c in self.rect(&g.info).chunks() {
            let key = (g.info.surface.0, c);
            if let Some(v) = self.robots.sites.chunks.get_mut(&key) {
                v.retain(|x| *x != id);
                if v.is_empty() {
                    self.robots.sites.chunks.remove(&key);
                }
            }
        }
        Some(g)
    }

    pub(crate) fn cancel_ghost(&mut self, id: u32) -> Result<(), Reject> {
        self.ghost(id).ok_or(Reject::NoSuchEntity)?;
        self.end_ghost(id, EntityId::NONE);
        Ok(())
    }
    /// A ghost is no more: `built` stands there, or nothing.
    fn end_ghost(&mut self, id: u32, built: EntityId) {
        let g = self.drop_ghost(id).expect("only of ghosts there are");
        self.withdraw(g.job);
        self.ghost_settled(id, built);
        self.events.push(Event::GhostRemoved { ghost: id, built });
    }
    pub(crate) fn withdraw(&mut self, job: JobId) {
        if job.is_some() {
            self.robots.logi.cancel_job(job);
            self.drain_robots(None);
        }
    }

    /// Whoever shows what is planned looks at these chunks again.
    fn plans_changed(&mut self, at: &EntityInfo) {
        for (cx, cy) in self.rect(at).chunks() {
            if self.robots.told.insert((at.surface.0, (cx, cy))) {
                self.events.push(Event::PlansChanged { surface: at.surface, cx, cy });
            }
        }
    }

    // --- taking away --------------------------------------------------------------

    pub(crate) fn mark_deconstruct(&mut self, id: EntityId, on: bool) -> Result<(), Reject> {
        let info = *self.ents.info(id).ok_or(Reject::NoSuchEntity)?;
        if on == self.robots.sites.marks.contains_key(&id) {
            return Ok(());
        }
        if on {
            let gives = self.dismantled(&info).map(|k| (k, 1));
            let job = self.post(&info, None, gives, REMOVE | id.0);
            self.robots.sites.marks.insert(id, job);
        } else if let Some(job) = self.robots.sites.marks.remove(&id) {
            self.withdraw(job);
        }
        self.plans_changed(&info);
        self.events.push(Event::DeconstructMarked { entity: id, on });
        Ok(())
    }

    /// The item that the robot taking an entity apart leaves with.
    fn dismantled(&self, info: &EntityInfo) -> Option<Key> {
        let mined = &self.protos.entities[info.proto.idx()].mined;
        mined.first().filter(|m| m.is_sure()).map(|m| Key::new(m.item, info.quality))
    }

    // --- hooks of `build` and `mine` --------------------------------------------------

    /// A real entity stands here now: it replaces the ghosts it covers. If it is what one of them was to be, it has what that brings
    /// along, whoever built it.
    pub(crate) fn site_built(&mut self, id: EntityId, info: &EntityInfo) {
        if self.robots.sites.ghosts.is_empty() {
            return;
        }
        let solid = self.protos.entities[info.proto.idx()].solid;
        for g in self.ghosts_near(info.surface, self.rect(info)) {
            let ghost = self.robots.sites.ghosts[&g].info;
            // By its tiles: a player builds on those, and what was planned may be some way off their middle. Two pieces of track can
            // lie at one place and cross there.
            if id.is_some() && ghost.proto == info.proto && self.rect(&ghost) == self.rect(info) && (solid || ghost.dir == info.dir) {
                self.end_ghost(g, id);
            } else if solid && self.protos.entities[ghost.proto.idx()].solid {
                self.end_ghost(g, EntityId::NONE);
            }
        }
    }

    /// An entity is gone and its tiles are free.
    pub(crate) fn site_cleared(&mut self, id: EntityId, info: &EntityInfo) {
        if let Some(job) = self.robots.sites.marks.remove(&id) {
            self.plans_changed(info);
            self.withdraw(job);
        }
        if self.robots.sites.ghosts.is_empty() {
            return;
        }
        for g in self.ghosts_near(info.surface, self.rect(info)) {
            let ghost = self.robots.sites.ghosts[&g];
            if ghost.job.is_none() && self.site_clear(&ghost.info) == Ok(true) {
                self.post_ghost(g);
            }
        }
    }

    /// Robots leave a ghost alone while something stands in its place, and
    /// come back to it when that has gone.
    pub(crate) fn site_obstacles(&mut self, surface: SurfaceId, changed: &[(Pos, bool)]) {
        if self.robots.sites.ghosts.is_empty() {
            return;
        }
        for &(p, on) in changed {
            for g in self.ghosts_near(surface, TileRect { x0: p.x, y0: p.y, w: 1, h: 1 }) {
                let ghost = self.robots.sites.ghosts[&g];
                if on && ghost.job.is_some() {
                    self.robots.sites.ghosts.get_mut(&g).expect("just read").job = JobId::NONE;
                    self.withdraw(ghost.job);
                } else if !on && ghost.job.is_none() && self.site_clear(&ghost.info) == Ok(true) {
                    self.post_ghost(g);
                }
            }
        }
    }

    // --- done ---------------------------------------------------------------------

    /// A robot has done the job with this tag.
    pub(crate) fn site_done(&mut self, tag: u32) {
        let id = tag & !KIND;
        match tag & KIND {
            GHOST => {
                let Some(g) = self.drop_ghost(id) else { return };
                let from = self.events.len();
                let over = !self.gives_way(&g.info).is_empty();
                let built = self.build(g.info, NOBODY).unwrap_or(EntityId::NONE);
                if over {
                    // What a belt that took another's place pushes off itself is known only then.
                    self.flush_edits();
                }
                self.drop_gifts(from, &g.info, None);
                if built.is_none() {
                    // Something else is in the way after all.
                    self.drop_loose(&g.info, ItemStack { item: g.item, quality: g.info.quality, count: 1 });
                }
                self.ghost_settled(id, built);
                self.events.push(Event::GhostRemoved { ghost: id, built });
            }
            REMOVE => self.take_apart(EntityId(id)),
            MEND => self.repaired(EntityId(id)), // combat
            _ => {
                // The robot has it.
                self.robots.sites.loose.remove(&id);
            }
        }
    }

    /// Mine an entity, with a robot where a player would be. The robot leaves
    /// with one item; the rest is fetched load by load.
    fn take_apart(&mut self, id: EntityId) {
        let marked = self.robots.sites.marks.remove(&id).is_some();
        let Some(&info) = self.ents.info(id) else { return };
        if marked {
            self.plans_changed(&info);
        }
        let taken = self.dismantled(&info);
        let from = self.events.len();
        self.mine(id, NOBODY).expect("it exists");
        // Belts give up their items when the lanes are cut.
        self.flush_edits();
        self.drop_gifts(from, &info, taken);
    }

    /// What robots were given since event `from` waits at the site to be fetched,
    /// but for the one item of kind `taken` that has gone along.
    fn drop_gifts(&mut self, from: usize, info: &EntityInfo, taken: Option<Key>) {
        let mut items: Vec<(Key, u32)> = vec![];
        let events = self.events.split_off(from);
        for e in events {
            match e {
                Event::GiveItems { player: NOBODY, stack, .. } => {
                    let key = Key::new(stack.item, stack.quality);
                    match items.iter_mut().find(|i| i.0 == key) {
                        Some(i) => i.1 += stack.count,
                        None => items.push((key, stack.count)),
                    }
                }
                e => self.events.push(e),
            }
        }
        for (key, n) in items {
            let count = n - (taken == Some(key)) as u32;
            self.drop_loose(info, ItemStack { item: key.item(), quality: key.quality(), count });
        }
    }

    fn drop_loose(&mut self, at: &EntityInfo, st: ItemStack) {
        let load = self.robots.logi.payload(at.force, RobotKind::Construction).unwrap_or(1).max(1);
        let mut left = st.count;
        while left > 0 {
            let stack = ItemStack { count: left.min(load), ..st };
            left -= stack.count;
            let id = self.robots.sites.next_id();
            self.robots.sites.loose.insert(id, Loose { surface: at.surface, pos: at.pos, stack });
            self.post(at, None, Some((Key::new(st.item, st.quality), stack.count)), LOOSE | id);
        }
    }

    // --- views ----------------------------------------------------------------------

    pub fn ghost(&self, id: u32) -> Option<&Ghost> {
        self.robots.sites.ghosts.get(&id)
    }
    /// Ghosts that overlap `r`, by id.
    pub fn ghosts_in(&self, s: SurfaceId, r: TileRect) -> Vec<u32> {
        self.ghosts_near(s, r)
    }
    pub fn is_marked(&self, id: EntityId) -> bool {
        self.robots.sites.marks.contains_key(&id)
    }
    /// Stacks waiting at sites for a robot.
    pub fn loose_items(&self) -> impl Iterator<Item = &Loose> {
        self.robots.sites.loose.values()
    }
    /// The class a ghost will have.
    pub fn ghost_class(&self, g: &Ghost) -> Class {
        self.protos.class_of(g.info.proto)
    }
}

impl World {
    pub(crate) fn mark_job(&self, id: EntityId) -> Option<JobId> {
        self.robots.sites.marks.get(&id).copied()
    }
}
