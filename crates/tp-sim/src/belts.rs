//! Belts in the world: one lane network per surface, the pieces' geometry as
//! machines see it, waiter tokens, and loaders (DESIGN section 7).
//!
//! Building and mining edit the network through `tp_belt::TileBuilder`. All
//! edits of a tick are applied by one `commit` in `World::flush_edits`, which
//! also has every machine near an edit look for its lanes again.

use crate::action::{Event, Reject};
use crate::entity::{Class, EntityInfo, WaitKey, WaitKind};
use crate::inventory::sleep_on;
use crate::proto::*;
use crate::surface::TileRect;
use crate::tune;
use crate::world::World;
use tp_base::*;
use tp_belt::{BeltNet, BeltShape, LineId, Payload, Piece, PieceKind, TileBuilder};

state_struct! {
    #[derive(Default)]
    pub struct SurfaceBelts {
        pub(crate) net: BeltNet,
        pub(crate) tiles: TileBuilder,
    }
}

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct BeltRow {
        pub id: EntityId,
        /// For an underground end: it is the exit.
        pub(crate) exit: bool,
    }
}

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct LoaderRow {
        pub id: EntityId,
        pub(crate) lines: [LineId; 2],
        /// The entity it fills or empties.
        pub(crate) store: EntityId,
        /// Moves items from the store onto the belt.
        pub(crate) unload: bool,
        waits: u8,
        /// Lane served first next time.
        turn: u8,
        surface: SurfaceId,
    }
}

/// A lane token is the waiting entity's id with a tag in the top two bits.
/// Tags 0 and 1 are the lanes an entity picks from, 2 is where it drops, 3 the other exit where that is a splitter's.
pub(crate) mod token {
    use tp_base::EntityId;
    pub const DROP: usize = 2;
    pub const OTHER_EXIT: usize = 3;
    pub fn new(id: EntityId, tag: usize) -> u32 {
        id.0 | (tag as u32) << 30
    }
    pub fn split(t: u32) -> (EntityId, u8) {
        (EntityId(t & (super::super::entity::MAX_ENTITIES - 1)), 1 << (t >> 30))
    }
}

/// Where a point lies on a belt piece: its line and position in either lane,
/// and which lane is on the point's side.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct LanePoint {
    pub lines: [LineId; 2],
    pub pos: [u16; 2],
    /// Distance to the right of the centre line, looking along the belt.
    pub right: i32,
    /// How far the point lies past the end of the visible line, where an
    /// underground entrance goes on. A point before the start of an exit's line
    /// counts as at its start, so 189 before the exit is reached and 205 is not.
    pub over: i32,
}
impl LanePoint {
    /// The line that something dropped at the point goes on.
    pub fn side(&self) -> usize {
        match self.right {
            0 => crate::tune::CENTRE_DROP_LANE,
            r => (r > 0) as usize,
        }
    }
    /// Where on line `k` something dropped at the point goes; see `drop_place`.
    pub fn drop_at(&self, k: usize) -> u16 {
        (self.pos[k] as i32 + self.over) as i16 as u16
    }
}
/// The place for `LanePoint::drop_at`, which may lie on a line before or after
/// as long as that is part of the same segment. Also how far back it may line up,
/// 0 for the usual distance: past the mouth of an underground belt nothing backs
/// up across the mouth. Measured on recorded ticks.
pub(crate) fn drop_place(net: &tp_belt::BeltNet, line: u32, at: u16) -> (tp_belt::Loc, i32) {
    let l = net.locate(LineId(line), 0);
    let (at, len) = (at as i16 as i32, net.line_desc(LineId(line)).len as i32);
    let floor = if at > len { l.pos + len } else { 0 };
    (tp_belt::Loc { seg: l.seg, pos: (l.pos + at).clamp(0, net.segment_len(l.seg)) }, floor)
}

/// Whether a point on a line lies past its end, as it does at a mouth.
#[inline]
pub(crate) fn past_mouth(net: &tp_belt::BeltNet, line: u32, at: u16) -> bool {
    at as i16 as i32 > net.line_desc(LineId(line)).len as i32
}

fn dot(p: Pos, d: Dir) -> i32 {
    let (x, y) = d.step();
    p.x * x + p.y * y
}

impl World {
    /// The belt piece at a point, seen by something that takes or drops there.
    pub(crate) fn lane_point(&self, id: EntityId, at: Pos) -> Option<LanePoint> {
        let info = self.ents.info(id)?;
        let belts = &self.belts[info.surface.idx()];
        let lines = belts.tiles.lines(id)?;
        let kind = self.piece_kind(id)?;
        let t = at.tile();
        let local = Pos::new(at.x - t.0 * FX - FX / 2, at.y - t.1 * FX - FX / 2);
        let (along, right) = (dot(local, info.dir), dot(local, info.dir.rotated(4)));
        let len = |l: LineId| belts.net.line_desc(l).len as i32;
        let half = FX / 2;
        // First line of the pair, distance from its start, nominal length.
        let (first, from, whole) = match kind {
            PieceKind::Belt => (0, half + along, FX),
            PieceKind::UndergroundIn { .. } => (0, half + along, half),
            PieceKind::UndergroundOut { .. } => (0, along, half),
            PieceKind::Splitter => {
                let off = Pos::new(t.0 * FX + half - info.pos.x, t.1 * FX + half - info.pos.y);
                let side = if dot(off, info.dir.rotated(4)) > 0 { 2 } else { 0 };
                if along < 0 { (side, half + along, half) } else { (4 + side, along, half) }
            }
        };
        let lines = [lines[first], lines[first + 1]];
        let pos = lines.map(|l| (from.clamp(0, whole) * len(l) / whole) as u16);
        Some(LanePoint { lines, pos, right, over: (from - whole).max(0) })
    }

    fn piece_kind(&self, id: EntityId) -> Option<PieceKind> {
        let info = self.ents.info(id)?;
        let EntityData::Belt { kind, max_distance, .. } = self.protos.entities[info.proto.idx()].data else {
            return None;
        };
        Some(match (kind, self.ents.locate(id)?) {
            (1, (Class::Belt, i)) => {
                // Ends pair up within one prototype.
                let same = |e: &(&str, &EntityProto)| matches!(e.1.data, EntityData::Belt { kind: 1, .. });
                let tier = self.protos.entities.iter().take(info.proto.idx()).filter(same).count() as u8;
                match self.belt_rows[i].exit {
                    false => PieceKind::UndergroundIn { tier, reach: max_distance },
                    true => PieceKind::UndergroundOut { tier, reach: max_distance },
                }
            }
            (2, _) => PieceKind::Splitter,
            _ => PieceKind::Belt,
        })
    }

    /// The tile of a loader's belt half and the tile of its store.
    fn loader_tiles(&self, i: usize) -> ((i32, i32), (i32, i32)) {
        let r = &self.loaders[i];
        let info = self.ents.info(r.id).expect("row without entity");
        let (_, h) = self.protos.entities[info.proto.idx()].size(Dir::N);
        let (dx, dy) = info.dir.step();
        // Items flow along `dir`: into the store at the front, or out of one
        // behind.
        let sign = if r.unload { -1 } else { 1 };
        let out = |d: i32| Pos::new(info.pos.x + dx * sign * d, info.pos.y + dy * sign * d).tile();
        (out(-(h - 1) * FX / 2), out((h + 1) * FX / 2))
    }

    pub(crate) fn loader_belt_tile(&self, i: usize) -> (i32, i32) {
        self.loader_tiles(i).0
    }

    fn piece(&self, id: EntityId) -> Option<Piece> {
        let info = *self.ents.info(id)?;
        let p = &self.protos.entities[info.proto.idx()];
        let EntityData::Belt { speed, .. } = p.data else { return None };
        let rect = self.rect(&info);
        let tile = match self.ents.locate(id)? {
            (Class::Loader, i) => self.loader_tiles(i).0,
            _ => (rect.x0, rect.y0),
        };
        let speed = speed.clamp(1, tp_belt::MAX_SPEED as u32) as u8;
        Some(Piece { entity: id, surface: info.surface, tile, dir: info.dir, speed, kind: self.piece_kind(id)? })
    }

    /// Put a new belt or loader into its lane network.
    pub(crate) fn connect_belt(&mut self, id: EntityId, info: &EntityInfo) {
        if let Some((Class::Belt, i)) = self.ents.locate(id) {
            self.belt_rows[i].exit = self.pairs_as_exit(id, info);
        }
        self.add_piece(id);
    }

    fn add_piece(&mut self, id: EntityId) {
        let piece = self.piece(id).expect("a belt piece");
        let b = &mut self.belts[piece.surface.idx()];
        let ok = b.tiles.add(&mut b.net, piece);
        debug_assert!(ok, "the world checked the tiles");
        if let (Some((Class::Loader, i)), Some(l)) = (self.ents.locate(id), b.tiles.lines(id)) {
            self.loaders[i].lines = [l[0], l[1]];
        }
    }

    /// A new underground end becomes an exit if an entrance without one is
    /// waiting for it.
    fn pairs_as_exit(&self, id: EntityId, info: &EntityInfo) -> bool {
        let EntityData::Belt { kind: 1, max_distance, .. } = self.protos.entities[info.proto.idx()].data else {
            return false;
        };
        let (dx, dy) = info.dir.step();
        let (x, y) = info.pos.tile();
        let s = &self.surfaces[info.surface.idx()];
        for n in 1..=max_distance as i32 {
            let e = s.at(x - dx * n, y - dy * n);
            let Some(o) = self.ents.info(e).filter(|o| e != id && o.proto == info.proto && o.dir == info.dir) else {
                continue;
            };
            debug_assert_eq!(o.surface, info.surface);
            let lines = self.belts[info.surface.idx()].tiles.lines(e);
            return matches!(self.ents.locate(e), Some((_, i)) if !self.belt_rows[i].exit)
                && lines.is_some_and(|l| l[2].is_none());
        }
        false
    }

    /// Take a piece out and put it back with `change` made, keeping its items.
    pub(crate) fn rebuild_piece(&mut self, id: EntityId, change: impl FnOnce(&mut World)) {
        let surface = self.ents.info(id).expect("a belt piece").surface.idx();
        let b = &mut self.belts[surface];
        let mut kept = vec![];
        for (k, l) in b.tiles.lines(id).copied().unwrap_or([LineId::NONE; 8]).into_iter().enumerate() {
            if l.is_none() || b.net.locate(l, 0).seg.is_none() {
                continue;
            }
            let (at, len) = (b.net.locate(l, 0), b.net.line_desc(l).len as i32);
            while let Some(hit) = b.net.peek(at.seg, at.pos + (at.pos > 0) as i32, at.pos + len) {
                kept.push((k, hit.pos - at.pos, len, hit.payload));
                b.net.take(at.seg, hit.index);
            }
        }
        b.tiles.remove(&mut b.net, id);
        change(self);
        self.add_piece(id);
        let b = &mut self.belts[surface];
        let lines = *b.tiles.lines(id).expect("just added");
        for (k, pos, len, payload) in kept {
            if lines[k].is_some() {
                let now = b.net.line_desc(lines[k]).len as i32;
                self.reseed.push((surface as u16, lines[k], (pos * now / len) as u16, payload));
            } else {
                let info = self.ents.info(id).expect("a belt piece");
                self.events.push(spilled(info.surface, info.pos, payload));
            }
        }
    }

    /// Turn an entrance into an exit, or a loader around.
    pub(crate) fn flip(&mut self, id: EntityId) -> Result<(), Reject> {
        let info = *self.ents.info(id).ok_or(Reject::NoSuchEntity)?;
        let kind = &self.protos.entities[info.proto.idx()].data;
        match (self.ents.locate(id), kind) {
            (Some((Class::Belt, i)), EntityData::Belt { kind: 1, .. }) => {
                self.rebuild_piece(id, |w| w.belt_rows[i].exit ^= true);
            }
            (Some((Class::Loader, i)), _) => {
                self.unwatch(id);
                self.rebuild_piece(id, |w| w.loaders[i].unload ^= true);
                self.watch(id);
                self.fresh.push(id);
            }
            _ => return Err(Reject::NotSupported),
        }
        self.touched(info.surface, self.rect(&info));
        self.changed(id);
        Ok(())
    }

    // --- after edits ----------------------------------------------------------

    /// Note a changed footprint; machines around it look again at the end of
    /// the action stage.
    pub(crate) fn touched(&mut self, s: SurfaceId, r: TileRect) {
        self.edits.push((s, r));
    }

    /// Other tiles in a chunk. Arms look again where ground came to swallow what
    /// they drop, or to hold it, or ceased to.
    pub(crate) fn ground_changed(&mut self, s: SurfaceId, cx: i32, cy: i32, old: &[TileId], new: &[TileId]) {
        let swallows = |t: &TileId| self.protos.tiles.get(t.idx()).is_some_and(|t| t.swallows);
        let holds = |t: &TileId| self.protos.tiles.get(t.idx()).is_none_or(|t| t.holds);
        if old.iter().zip(new).any(|(a, b)| a != b && (swallows(a) != swallows(b) || holds(a) != holds(b))) {
            self.ground_lost(s, cx, cy);
            self.touched(s, TileRect { x0: cx * CHUNK, y0: cy * CHUNK, w: CHUNK, h: CHUNK });
        }
    }

    /// Apply the tick's belt edits and let machines find their targets again.
    pub(crate) fn flush_edits(&mut self) {
        if self.edits.is_empty() {
            return;
        }
        let edits = std::mem::take(&mut self.edits);
        self.hold_stopped_belts(); // --- circuits ---
        self.commit_belts();
        self.watch_belts(); // --- circuits ---
        let mut who = std::mem::take(&mut self.fresh);
        for (s, r) in &edits {
            // A belt can change the shape of the ones around it.
            self.surfaces[s.idx()].watchers(r.grown(1), &mut who);
        }
        who.sort_unstable();
        who.dedup();
        who.into_iter().for_each(|id| self.resolve(id));
        self.mined_by.clear();
    }

    pub(crate) fn commit_belts(&mut self) {
        let mut reseed = std::mem::take(&mut self.reseed);
        for s in 0..self.belts.len() {
            let mut spills = self.belts[s].net.commit();
            // Only now: `commit` moves an item along with its line's change of
            // length, and these positions are on the new length already.
            for r in reseed.iter().filter(|r| r.0 as usize == s) {
                if self.belts[s].net.seed_item(r.1, r.2, r.3).is_err() {
                    // Changed twice in one tick and gone again.
                    let at = Pos::default();
                    self.events.push(spilled(SurfaceId(r.0), at, r.3));
                }
            }
            spills.extend(self.belts[s].net.commit());
            for spill in spills {
                let by = self.mined_by.iter().find(|m| m.0 == spill.owner);
                let stack = stack_of(spill.payload);
                match (by, self.ents.info(spill.owner)) {
                    (Some(&(_, player)), _) => self.give(player, stack),
                    (None, Some(info)) => self.events.push(spilled(info.surface, info.pos, spill.payload)),
                    (None, None) => {}
                }
            }
        }
        reseed.clear();
        self.reseed = reseed;
    }

    /// Look up what stands at the points an entity picks from and drops to.
    pub(crate) fn resolve(&mut self, id: EntityId) {
        match self.ents.locate(id) {
            Some((Class::Inserter, i)) => self.inserter_resolve(i),
            Some((Class::Drill, i)) => self.drill_resolve(i),
            Some((Class::Crafter, i)) => self.crafter_resolve(i),
            Some((Class::Loader, i)) => {
                let (surface, at) = (self.loaders[i].surface, self.loader_tiles(i).1);
                self.loaders[i].store = self.store_at(surface, at.0, at.1); // --- rail ---
                self.loaders[i].waits = 0;
                self.ents.enqueue(id);
            }
            _ => {}
        }
    }

    fn watched_tiles(&self, id: EntityId) -> Vec<(i32, i32)> {
        match self.ents.locate(id) {
            Some((Class::Inserter, i)) => self.inserter_points(i).map(Pos::tile).to_vec(),
            Some((Class::Drill, i)) => vec![self.drill_drop_point(i).tile()],
            Some((Class::Crafter, i)) => self.crafter_outlet_point(i).map(Pos::tile).into_iter().collect(),
            Some((Class::Loader, i)) => vec![self.loader_tiles(i).1],
            _ => vec![],
        }
    }
    pub(crate) fn watch(&mut self, id: EntityId) {
        self.set_watches(id, true)
    }
    pub(crate) fn unwatch(&mut self, id: EntityId) {
        self.set_watches(id, false)
    }
    fn set_watches(&mut self, id: EntityId, on: bool) {
        let Some(s) = self.ents.info(id).map(|i| i.surface.idx()) else { return };
        for t in self.watched_tiles(id) {
            self.surfaces[s].set_watch(t, id, on);
        }
    }

    // --- the tick --------------------------------------------------------------

    pub(crate) fn stage_belts(&mut self) {
        let World { belts, ents, inserters, drills, crafters, loaders, hunting, laying, .. } = self;
        // The nets of other surfaces stand still, their time too.
        for k in 0..ents.surfaces_in_use().len() {
            let s = ents.surfaces_in_use()[k] as usize;
            for &t in belts[s].net.tick() {
                let (id, bit) = token::split(t);
                // Tokens of machines that are gone or have moved on are only
                // hints and do no harm.
                match ents.locate(id) {
                    Some((Class::Inserter, i)) => {
                        let h = &mut inserters.hot[i];
                        h.waits &= !bit;
                        if h.hunts() || h.lays() {
                            ents.enqueue_on(id, if h.hunts() { hunting } else { laying });
                            continue;
                        }
                    }
                    Some((Class::Drill, i)) => drills.hot[i].waits &= !bit,
                    Some((Class::Crafter, i)) => crafters.outlet_woken(i, bit),
                    Some((Class::Loader, i)) => loaders[i].waits &= !bit,
                    _ => continue,
                }
                ents.enqueue(id);
            }
        }
    }

    // --- loaders ----------------------------------------------------------------

    pub(crate) fn loader_insert(&mut self, id: EntityId, surface: SurfaceId) {
        self.loaders.push(LoaderRow {
            id,
            lines: [LineId::NONE; 2],
            store: EntityId::NONE,
            unload: false,
            waits: 0,
            turn: 0,
            surface,
        });
    }

    /// Move at most one item per lane, then wait for the next.
    pub(crate) fn loader_wake(&mut self, i: usize) {
        let l = self.loaders[i];
        if l.store.is_none() || l.lines[0].is_none() {
            return;
        }
        for k in [l.turn as usize, 1 - l.turn as usize] {
            let line = l.lines[k];
            let moved = if l.unload { self.unload_lane(&l, k, line) } else { self.load_lane(&l, k, line) };
            if moved {
                self.loaders[i].turn = 1 - k as u8;
            }
        }
    }

    fn lane_wait(&mut self, id: EntityId, surface: SurfaceId, line: LineId, kind: tp_belt::WaitKind, k: usize) {
        let Some((Class::Loader, i)) = self.ents.locate(id) else { return };
        if self.loaders[i].waits & 1 << k == 0 {
            if self.belts[surface.idx()].net.wait_on_line(line, kind, token::new(id, k)) {
                self.loaders[i].waits |= 1 << k;
            } else {
                // True already: look again next tick.
                self.wheel.schedule(self.now + 1, id, self.ents.token(id));
            }
        }
    }

    fn load_lane(&mut self, l: &LoaderRow, k: usize, line: LineId) -> bool {
        let net = &self.belts[l.surface.idx()].net;
        let (at, len) = (net.locate(line, 0), net.line_desc(line).len as i32);
        let window = tp_belt::WaitKind::Item { lo: len - tune::LOADER_REACH, hi: len };
        let mut moved = false;
        if let Some(hit) = net.peek(at.seg, at.pos + len - tune::LOADER_REACH, at.pos + len) {
            let st = stack_of(hit.payload);
            if self.port_wants(l.store, st.item, st.quality, st.count) < st.count {
                // It has to go first, so the lane itself need not be watched.
                self.port_wait_room(l.id, k, l.store, st.item, st.quality);
                return false;
            }
            self.belts[l.surface.idx()].net.take(at.seg, hit.index);
            self.port_put(l.store, st);
            moved = true;
        }
        self.lane_wait(l.id, l.surface, line, window, k);
        moved
    }

    fn unload_lane(&mut self, l: &LoaderRow, k: usize, line: LineId) -> bool {
        let net = &self.belts[l.surface.idx()].net;
        let at = net.locate(line, 0);
        let mut moved = false;
        if net.find_space(at.seg, at.pos, at.pos).is_some() {
            let st = self.port_take(l.store, 1, |_| true);
            if st.is_empty() {
                self.port_wait_supply(l.id, k, l.store);
                return false;
            }
            let payload = Payload::new(st.item, st.quality, st.count as u8);
            moved = self.belts[l.surface.idx()].net.try_insert(at.seg, at.pos, payload);
            debug_assert!(moved);
        }
        self.lane_wait(l.id, l.surface, line, tp_belt::WaitKind::Space { pos: 0 }, k);
        moved
    }

    // --- views -------------------------------------------------------------------

    /// The lane network of a surface, for statistics.
    pub fn belt_net(&self, s: SurfaceId) -> Option<&BeltNet> {
        self.belts.get(s.idx()).map(|b| &b.net)
    }
    pub fn belt_shape(&self, id: EntityId) -> Option<BeltShape> {
        self.belts[self.ents.info(id)?.surface.idx()].tiles.shape(id)
    }
    /// Whether an underground end is an exit, or a loader unloads.
    pub fn is_exit(&self, id: EntityId) -> bool {
        match self.ents.locate(id) {
            Some((Class::Belt, i)) => self.belt_rows[i].exit,
            Some((Class::Loader, i)) => self.loaders[i].unload,
            _ => false,
        }
    }
}

pub(crate) fn stack_of(p: Payload) -> ItemStack {
    ItemStack { item: p.item(), quality: p.quality(), count: p.count() as u32 }
}
fn spilled(surface: SurfaceId, pos: Pos, p: Payload) -> Event {
    Event::ItemSpilled { surface, pos, stack: stack_of(p) }
}

/// Put `link` of an entity to sleep on an inventory. Shared by all machines.
impl World {
    pub(crate) fn sleep_link(&mut self, id: EntityId, link: usize, inv: crate::InvId, kind: WaitKind) {
        sleep_on(&mut self.ents, &mut self.inv, id, link, WaitKey::new(kind, inv.0));
    }
}
