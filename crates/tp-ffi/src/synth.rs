//! The demo world, bundle path `demo`: a few chunks of ground, belt loops,
//! machines and arms. It lets the mod be built and tested without an export and
//! moves things the real core does not have yet. All content here is invented.

use crate::backend::{Core, SaveCopy, ViewParams};
use crate::encode::*;
use crate::layout::*;
use crate::sections::{stamp, Grid};
use std::collections::BTreeMap;
use std::io::Write;
use tp_base::*;
use tp_sim::action::PushError;
use tp_sim::snap::Snap;
use tp_sim::surface::TileRect;
use tp_sim::{Action, ActionKind, Event, Reject, StageTimes};

pub struct ProtoRow {
    pub name: &'static str,
    pub w: u8,
    pub h: u8,
    pub height: u8,
    pub flags: u8,
}

const fn proto(name: &'static str, w: u8, h: u8, height: u8, flags: u8) -> ProtoRow {
    ProtoRow { name, w, h, height, flags }
}

pub const BELT: u16 = 0;
pub const ARM_P: u16 = 1;
pub const PRESS: u16 = 2;
pub const KILN: u16 = 3;
pub const AUGER: u16 = 4;
pub const CRATE: u16 = 5;

pub const ENTITIES: [ProtoRow; 6] = [
    proto("stub-belt", 1, 1, 1, PF_BELT),
    proto("stub-arm", 1, 1, 1, PF_ARM),
    proto("stub-press", 3, 3, 2, PF_ANIMATED),
    proto("stub-kiln", 2, 2, 2, PF_ANIMATED),
    proto("stub-auger", 3, 3, 3, PF_ANIMATED),
    proto("stub-crate", 1, 1, 1, 0),
];
pub const ITEMS: [(&str, u32); 6] = [
    ("stub-ingot", 100),
    ("stub-gear", 100),
    ("stub-shard", 50),
    ("stub-coil", 200),
    ("stub-brick", 100),
    ("stub-vial", 200),
];
pub const TILES: [(&str, u8); 6] = [
    ("stub-soil", GROUND_SOIL),
    ("stub-turf", GROUND_TURF),
    ("stub-sand", GROUND_SAND),
    ("stub-rock", GROUND_ROCK),
    ("stub-paving", GROUND_PAVED),
    ("stub-water", GROUND_WATER),
];
pub const SURFACES: [(&str, i32, i32); 1] = [("proving-ground", 0, 14)];

#[derive(Clone, Copy)]
pub struct Entity {
    pub proto: u16,
    pub pos: Pos,
    pub dir: Dir,
    pub quality: u8,
    pub shape: u16,
}

impl Entity {
    fn size(&self) -> (i32, i32) {
        let p = &ENTITIES[self.proto as usize];
        let (w, h) = (p.w as i32, p.h as i32);
        if self.dir.0 & 7 == 4 { (h, w) } else { (w, h) }
    }

    fn rect(&self) -> TileRect {
        TileRect::footprint(self.pos, self.size())
    }

    fn stat(&self, id: u32) -> Static {
        let Entity { proto, pos, dir, quality, shape } = *self;
        Static { id, proto, pos, size: self.size(), dir, quality, shape, off_grid: false }
    }
}

/// A closed rectangular belt; items ride at fixed spacing around it.
struct Loop {
    /// Per tile: north-west corner, direction in, direction out.
    tiles: Vec<(i32, i32, Dir, Dir)>,
    /// Per lane, item distances along the loop in units; payload is derived.
    items: [Vec<i32>; 2],
}

const SPEED: i32 = 8;
const LANE_OFF: i32 = 60;

impl Loop {
    fn new(x0: i32, y0: i32, w: i32, h: i32) -> Loop {
        let mut cells = Vec::new();
        for x in x0..x0 + w - 1 { cells.push((x, y0)); }
        for y in y0..y0 + h - 1 { cells.push((x0 + w - 1, y)); }
        for x in (x0 + 1..x0 + w).rev() { cells.push((x, y0 + h - 1)); }
        for y in (y0 + 1..y0 + h).rev() { cells.push((x0, y)); }
        let n = cells.len();
        let toward = |a: (i32, i32), b: (i32, i32)| match (b.0 - a.0, b.1 - a.1) {
            (1, 0) => Dir::E,
            (-1, 0) => Dir::W,
            (0, 1) => Dir::S,
            _ => Dir::N,
        };
        let tiles: Vec<_> = (0..n)
            .map(|i| {
                let (p, c, q) = (cells[(i + n - 1) % n], cells[i], cells[(i + 1) % n]);
                (c.0, c.1, toward(p, c), toward(c, q))
            })
            .collect();
        // Runs of six items, then a gap, so motion is visible.
        let len = n as i32 * FX;
        let lane = |phase: i32| {
            (0..len / 64).filter(|i| (i + phase) % 10 < 6).map(|i| i * 64).collect()
        };
        Loop { tiles, items: [lane(0), lane(5)] }
    }

    fn len(&self) -> i32 {
        self.tiles.len() as i32 * FX
    }

    fn advance(&mut self) {
        let len = self.len();
        for d in self.items.iter_mut().flatten() {
            *d += SPEED;
            if *d >= len { *d -= len; }
        }
    }

    fn at(&self, lane: usize, d: i32) -> Pos {
        let d = d.rem_euclid(self.len());
        let (tx, ty, din, dout) = self.tiles[(d / FX) as usize];
        let t = d % FX;
        let off = if lane == 0 { -LANE_OFF } else { LANE_OFF };
        let ((ix, iy), (ox, oy)) = (din.step(), dout.step());
        // Right-hand perpendicular of (x, y) is (-y, x) with y pointing south.
        let ((ax, ay), (bx, by)) = ((-iy * off, ix * off), (-oy * off, ox * off));
        let c = (tx * FX + 128, ty * FX + 128);
        let p0 = (c.0 - ix * 128 + ax, c.1 - iy * 128 + ay);
        let p2 = (c.0 + ox * 128 + bx, c.1 + oy * 128 + by);
        if din == dout {
            return Pos::new(p0.0 + ix * t, p0.1 + iy * t);
        }
        let p1 = (c.0 + ax + bx, c.1 + ay + by);
        let q = |a: i32, b: i32, c: i32| {
            (a * (FX - t) * (FX - t) + 2 * b * t * (FX - t) + c * t * t) / (FX * FX)
        };
        Pos::new(q(p0.0, p1.0, p2.0), q(p0.1, p1.1, p2.1))
    }
}

pub struct World {
    pub tick: u64,
    entities: Vec<Option<Entity>>,
    /// Occupied tile -> entity id. Fine for a stub, not for a factory.
    grid: BTreeMap<(i32, i32), u32>,
    loops: Vec<Loop>,
    stress: u32,
    /// Fail on purpose in this tick, to test what happens then. Not saved.
    panic_at: Option<u64>,
    actions: BTreeMap<(Tick, PlayerId, u32), ActionKind>,
    /// Sequence number of the action being applied.
    acting: u32,
    events: Vec<Event>,
    views: [Grid<()>; MAX_VIEWS],
    /// Chunk range is `-extent..extent` on both axes.
    extent: i32,
}

impl World {
    /// `None` if `path` does not name the demo world, else the world or what is
    /// wrong with its options.
    pub fn from_path(path: &str) -> Option<Result<World, String>> {
        let mut parts = path.split('#');
        if parts.next() != Some("demo") { return None; }
        let (mut stress, mut panic_at) = (0, None);
        for p in parts {
            match p.split_once('=').and_then(|(k, v)| Some((k, v.parse::<u64>().ok()?))) {
                Some(("stress", n)) => stress = n.min(MAX_STRESS as u64) as u32,
                Some(("panic", n)) => panic_at = Some(n),
                _ => return Some(Err(format!("unknown demo option: {p}"))),
            }
        }
        Some(Ok(World { panic_at, ..World::new(stress) }))
    }

    /// `stress` adds that many extra loops for renderer measurements.
    pub fn new(stress: u32) -> World {
        let mut w = World {
            tick: 0,
            entities: Vec::new(),
            grid: BTreeMap::new(),
            loops: Vec::new(),
            stress,
            panic_at: None,
            actions: BTreeMap::new(),
            acting: 0,
            events: Vec::new(),
            views: Default::default(),
            extent: 2,
        };
        w.add_loop(-14, -4, 28, 8);
        for i in 0..5 {
            let x = -12 + i * 5;
            w.place(PRESS, x, -9, Dir::S);
            w.place(ARM_P, x + 1, -6, Dir::N);
            w.place(CRATE, x + 1, -5, Dir::N);
            w.place(KILN, x, 6, Dir::N);
            w.place(ARM_P, x, 4, Dir::S);
            w.place(AUGER, x, -14, Dir([0, 4, 8, 12, 0][i as usize]));
        }
        for i in 0..stress as i32 {
            w.add_loop(-60 + (i % 4) * 30, 20 + (i / 4) * 5, 29, 4);
        }
        if stress > 0 { w.extent = 4; }
        w
    }

    fn add_loop(&mut self, x: i32, y: i32, w: i32, h: i32) {
        let l = Loop::new(x, y, w, h);
        for &(tx, ty, din, dout) in &l.tiles {
            let shape = match (dout.0 + 16 - din.0) & 15 {
                4 => SHAPE_BELT_LEFT,
                12 => SHAPE_BELT_RIGHT,
                _ => 0,
            };
            let id = self.place(BELT, tx, ty, dout).expect("loop tiles are free");
            self.entities[id as usize].as_mut().unwrap().shape = shape;
        }
        self.loops.push(l);
    }

    /// Place with the footprint's north-west tile at `(tx, ty)`.
    fn place(&mut self, proto: u16, tx: i32, ty: i32, dir: Dir) -> Option<u32> {
        let p = &ENTITIES[proto as usize];
        let (w, h) = if dir.0 & 7 == 4 { (p.h, p.w) } else { (p.w, p.h) };
        let pos = Pos::new(tx * FX + w as i32 * FX / 2, ty * FX + h as i32 * FX / 2);
        self.build(Entity { proto, pos, dir, quality: 0, shape: 0 })
    }

    fn build(&mut self, e: Entity) -> Option<u32> {
        let tiles = || e.rect().tiles();
        if tiles().any(|t| self.grid.contains_key(&t)) { return None; }
        let id = self.entities.len() as u32;
        self.entities.push(Some(e));
        for t in tiles() { self.grid.insert(t, id); }
        Some(id)
    }

    fn get(&self, id: u32) -> Option<&Entity> {
        self.entities.get(id as usize)?.as_ref()
    }

    fn apply(&mut self, player: PlayerId, kind: ActionKind) -> Result<(), Reject> {
        let live = |w: &World, id: EntityId| w.get(id.0).copied().ok_or(Reject::NoSuchEntity);
        match kind {
            ActionKind::Build { surface, proto, pos, dir, quality, .. } => {
                if surface.idx() >= SURFACES.len() { return Err(Reject::NoSuchSurface); }
                if proto.idx() >= ENTITIES.len() || quality.0 != 0 { return Err(Reject::BadPrototype); }
                // Keeps every tile of the footprint far from overflow.
                let far = |v: i32| v.unsigned_abs() > 1 << 30;
                if far(pos.x) || far(pos.y) { return Err(Reject::Blocked); }
                let dir = Dir(dir.0 & 12);
                let e = Entity { proto: proto.0, pos, dir, quality: 0, shape: 0 };
                let entity = EntityId(self.build(e).ok_or(Reject::Blocked)?);
                self.events.push(Event::EntityBuilt { entity, surface, proto, pos, dir, quality });
            }
            ActionKind::Mine { entity } => {
                let e = live(self, entity)?;
                // Loop belts carry items the demo cannot re-route, so they stay.
                if e.proto == BELT { return Err(Reject::NotSupported); }
                self.grid.retain(|_, v| *v != entity.0);
                self.entities[entity.idx()] = None;
                self.events.push(Event::EntityRemoved {
                    entity, surface: SurfaceId(0), pos: e.pos, proto: EntityProtoId(e.proto), dir: e.dir, quality: QualityId(0),
                });
            }
            ActionKind::Rotate { entity, dir } => {
                let e = live(self, entity)?;
                if e.proto == BELT { return Err(Reject::NotSupported); }
                // Every rotatable demo footprint is square.
                self.entities[entity.idx()] = Some(Entity { dir: Dir(dir.0 & 12), ..e });
                self.events.push(Event::EntityChanged { entity, old_dir: e.dir });
            }
            // Every entity is a bottomless source of anything.
            ActionKind::TakeStack { entity, item, count, .. } => {
                live(self, entity)?;
                let (_, stack) = ITEMS.get(item.idx()).ok_or(Reject::BadPrototype)?;
                let stack = ItemStack { item, quality: QualityId(0), count: count.min(*stack) };
                self.events.push(Event::GiveItems { player, seq: self.acting, stack });
            }
            // There are no inventories, so all of it comes back.
            ActionKind::PutStack { entity, stack, .. } => {
                live(self, entity)?;
                self.events.push(Event::GiveItems { player, seq: self.acting, stack });
            }
            _ => return Err(Reject::NotSupported),
        }
        Ok(())
    }

    fn arm_pose(&self, id: u32, e: &Entity) -> (u16, u16) {
        // 48-tick half swings; the loaded half goes from pickup to drop.
        let phase = ((self.tick + id as u64 * 7) % 96) as u32;
        let swing = if phase < 48 { phase } else { 96 - phase };
        let rot = (e.dir.0 as u32 * 4096 + swing * 32768 / 48) & 0xFFFF;
        (rot as u16, if phase < 48 { (id % ITEMS.len() as u32) as u16 } else { NO_ITEM })
    }

    fn anim(&self, id: u32) -> (u8, u8) {
        // One in four machines idles.
        if id % 4 == 3 { (0, 0) } else { (1, ((self.tick * 4 + id as u64 * 31) & 255) as u8) }
    }

    fn save_state(&self) -> Writer {
        let mut w = Writer::default();
        w.buf.extend_from_slice(MAGIC);
        w.u64(self.tick);
        w.u32(self.stress);
        w.u32(self.entities.len() as u32);
        for (i, e) in self.entities.iter().enumerate() {
            w.bool(e.is_some());
            if let Some(e) = e { put_entity(&mut w, &e.stat(i as u32)); }
        }
        for l in &self.loops {
            for lane in &l.items {
                for d in lane { w.i32(*d); }
            }
        }
        w
    }
}

impl World {
    pub fn load(b: &[u8]) -> Result<World, SnapError> {
        let mut r = Reader::new(b);
        if r.take(MAGIC.len())? != MAGIC { return Err(SnapError::Invalid("magic")); }
        let tick = r.u64()?;
        let stress = r.u32()?;
        if stress > MAX_STRESS { return Err(SnapError::Invalid("stress")); }
        let mut w = World::new(stress);
        w.tick = tick;
        w.entities.clear();
        w.grid.clear();
        for _ in 0..r.u32()? {
            if !r.bool()? { w.entities.push(None); continue; }
            r.u32()?;
            let e = Entity {
                proto: r.u16()?,
                pos: Pos::new(r.i32()?, r.i32()?),
                dir: Dir(r.u8()?),
                quality: r.u8()?,
                shape: r.u16()?,
            };
            if e.proto as usize >= ENTITIES.len() || w.build(e).is_none() {
                return Err(SnapError::Invalid("entity"));
            }
        }
        for l in &mut w.loops {
            let len = l.len();
            for d in l.items.iter_mut().flatten() {
                *d = r.i32()?;
                if !(0..len).contains(d) { return Err(SnapError::Invalid("belt item")); }
            }
        }
        for a in Vec::<Action>::get(&mut r)? {
            w.push(a).map_err(|_| SnapError::Invalid("pending action"))?;
        }
        w.events = Snap::get(&mut r)?;
        if !r.is_done() { return Err(SnapError::Invalid("trailing bytes")); }
        Ok(w)
    }

    /// Whether a save file came from this backend.
    pub fn wrote(b: &[u8]) -> bool {
        b.starts_with(MAGIC)
    }
}

impl Core for World {
    fn now(&self) -> u64 {
        self.tick
    }

    fn surfaces(&self) -> usize {
        SURFACES.len()
    }

    fn push(&mut self, a: Action) -> Result<(), PushError> {
        if a.tick < self.tick { return Err(PushError::Late); }
        let key = (a.tick, a.player, a.seq);
        if self.actions.contains_key(&key) { return Err(PushError::Duplicate); }
        self.actions.insert(key, a.kind);
        Ok(())
    }

    fn tick(&mut self) {
        while let Some(e) = self.actions.first_entry() {
            let (tick, player, seq) = *e.key();
            if tick > self.tick { break; }
            let kind = e.remove();
            self.acting = seq;
            if let Err(why) = self.apply(player, kind) {
                self.events.push(Event::ActionRejected { player, seq, reason: why as u8 });
            }
        }
        for l in &mut self.loops { l.advance(); }
        if self.panic_at == Some(self.tick) { panic!("demo failure requested for tick {}", self.tick); }
        self.tick += 1;
    }

    fn take_events(&mut self, out: &mut Vec<Event>) {
        out.append(&mut self.events);
    }

    fn frame(&mut self, view: usize, p: &ViewParams, back: usize, out: &mut Vec<u8>) -> usize {
        // Small enough to be read whole every tick.
        let now = stamp(self.tick);
        self.views[view].point(p, now);
        let mut parts: Vec<[Vec<u8>; KINDS]> = vec![Default::default(); p.side() * p.side()];
        let mut moving = vec![[false; KINDS]; parts.len()];
        let place = |at: Pos| if p.surface == 0 { p.index(at.chunk()) } else { None };
        for l in &self.loops {
            for lane in 0..2 {
                for (i, &d) in l.items[lane].iter().enumerate() {
                    let at = l.at(lane, d);
                    let Some(k) = place(at).filter(|_| p.shows_items(at.chunk())) else { continue };
                    let q = l.at(lane, d + SPEED);
                    let v = ((q.x - at.x) as i8, (q.y - at.y) as i8);
                    put_belt_item(&mut parts[k][KIND_ITEMS], at, BELT_ITEM_Y, (i / 6 % ITEMS.len()) as u16, 0, 1, v);
                    moving[k][KIND_ITEMS] = true;
                }
            }
        }
        for (id, e) in self.entities.iter().enumerate().filter_map(|(i, e)| Some((i as u32, e.as_ref()?))) {
            let r = e.rect();
            let Some(k) = place(Pos::from_tile(r.x0, r.y0)) else { continue };
            if e.proto == ARM_P {
                let (rot, item) = self.arm_pose(id, e);
                let held = item != NO_ITEM;
                put_arm(&mut parts[k][KIND_ARMS], &ArmRecord {
                    id,
                    base: e.pos,
                    rotation: rot,
                    extension: FX as u16,
                    item,
                    quality: 0,
                    count: held as u8,
                    state: if held { ARM_TO_DROP } else { ARM_TO_PICKUP },
                });
                moving[k][KIND_ARMS] = true;
            } else if ENTITIES[e.proto as usize].flags & PF_ANIMATED != 0 {
                let (state, progress) = self.anim(id);
                let status = if state != 0 { STATUS_WORKING } else { STATUS_WAIT_INPUT };
                put_anim(&mut parts[k][KIND_ANIMS], id, state != 0, progress, status, u8::MAX);
                moving[k][KIND_ANIMS] |= state != 0;
            }
        }
        let grid = &mut self.views[view];
        for (s, (new, moving)) in grid.sections.iter_mut().zip(parts.iter_mut().zip(moving)) {
            (0..KINDS).for_each(|k| s.put(k, &mut new[k], moving[k], now));
        }
        grid.write(back, out, self.tick)
    }

    fn chunk(&self, _surface: u16, cx: i32, cz: i32, w: &mut Writer) {
        let known = (-self.extent..self.extent).contains(&cx) && (-self.extent..self.extent).contains(&cz);
        let tiles = || (cz * 32..cz * 32 + 32).flat_map(move |z| (cx * 32..cx * 32 + 32).map(move |x| (x, z)));
        for (x, z) in tiles() {
            w.u16(if known { tile_at(x, z) } else { TILE_NONE });
        }
        let mut ids: Vec<u32> = tiles().filter_map(|t| self.grid.get(&t).copied()).collect();
        ids.sort_unstable();
        ids.dedup();
        w.u32(ids.len() as u32);
        for id in ids { put_entity(w, &self.get(id).unwrap().stat(id)); }
        (0..4).for_each(|_| w.u32(0)); // ore, wires, rail, colours
    }

    fn entity(&self, id: u32) -> Option<Vec<u8>> {
        let e = self.get(id)?;
        let animated = ENTITIES[e.proto as usize].flags & PF_ANIMATED != 0;
        let mut d = Detail::idle(0, class_of(&ENTITIES[e.proto as usize]));
        if animated {
            let (working, progress) = self.anim(id);
            (d.state, d.status) = if working != 0 { (STATE_WORKING, STATUS_WORKING) } else { (STATE_WAITING, STATUS_WAIT_INPUT) };
            d.progress = progress as u16 * 257;
        }
        let mut w = Writer::default();
        d.put(&mut w, &e.stat(id), 0);
        w.u16(0); // facts
        w.u16(0); // parts
        Some(w.buf)
    }

    fn player_force(&self, _: u16) -> u8 {
        0
    }

    fn table(&self, kind: u32) -> Option<Vec<u8>> {
        Some(match kind {
            TABLE_TILES => table(TILES.into_iter(), |w, _, ground| w.u8(ground)),
            TABLE_ITEMS => table(ITEMS.into_iter(), |w, _, stack| {
                w.u32(stack);
                w.u16(u16::MAX);
                w.u8(0);
            }),
            TABLE_ENTITIES => table(ENTITIES.iter().map(|p| (p.name, p)), |w, _, p| {
                w.buf.extend_from_slice(&[p.w, p.h, p.height, p.flags, class_of(p)]);
                w.u16(0);
                w.u64(0);
                w.u8(0);
                w.u16(0);
            }),
            TABLE_SURFACES => table(SURFACES.iter().map(|s| (s.0, s)), |w, _, s| {
                w.i32(s.1);
                w.i32(s.2);
                w.u32(0);
                w.u32(0);
            }),
            TABLE_QUALITIES => table([("stub-plain", ())].into_iter(), |w, _, ()| {
                w.u32(0);
                w.i32(10_000);
                w.u8(u8::MAX);
            }),
            TABLE_FORCES => table([("stub-force", ())].into_iter(), |w, _, ()| w.u8(1)),
            TABLE_FLUIDS | TABLE_RECIPES | TABLE_RESOURCES | TABLE_TECHS | TABLE_PLACES => table(std::iter::empty::<(&str, ())>(), |_, _, ()| {}),
            _ => return None,
        })
    }

    fn stage_times(&self) -> StageTimes {
        StageTimes { ticks: self.tick, ..Default::default() }
    }

    fn counts(&self) -> (u32, u32) {
        let items = self.loops.iter().map(|l| l.items[0].len() + l.items[1].len()).sum::<usize>();
        (self.entities.iter().flatten().count() as u32, items as u32)
    }

    fn checksum(&self) -> u64 {
        let mut h = Hasher64::default();
        h.bytes(&self.save_state().buf);
        h.finish()
    }

    fn copy(&self, undrained: &[Event]) -> SaveCopy {
        let mut w = self.save_state();
        let pending = self.actions.iter().map(|(&(tick, player, seq), kind)| Action { tick, player, seq, kind: kind.clone() });
        pending.collect::<Vec<_>>().put(&mut w);
        undrained.to_vec().put(&mut w);
        Box::new(move |f| f.write_all(&w.buf))
    }
}

pub const MAX_STRESS: u32 = 64;

const MAGIC: &[u8] = b"TPDEMO2\n";

fn class_of(p: &ProtoRow) -> u8 {
    match p.name {
        "stub-crate" => CLASS_CHEST,
        _ if p.flags & PF_ANIMATED != 0 => CLASS_CRAFTER,
        _ if p.flags & PF_BELT != 0 => CLASS_BELT,
        _ if p.flags & PF_ARM != 0 => CLASS_INSERTER,
        _ => CLASS_INERT,
    }
}

/// Patches of ground from integer value noise, paved around the machines.
fn tile_at(x: i32, z: i32) -> u16 {
    if (-16..16).contains(&x) && (-16..10).contains(&z) { return 4; }
    let corner = |cx: i32, cz: i32| {
        let mut h = Hasher64::default();
        h.i32(cx);
        h.i32(cz);
        (h.finish() & 255) as i32
    };
    let (gx, gz, fx, fz) = (x.div_euclid(12), z.div_euclid(12), x.rem_euclid(12), z.rem_euclid(12));
    let top = corner(gx, gz) * (12 - fx) + corner(gx + 1, gz) * fx;
    let bottom = corner(gx, gz + 1) * (12 - fx) + corner(gx + 1, gz + 1) * fx;
    match (top * (12 - fz) + bottom * fz) / 144 {
        0..=54 => 5,
        55..=84 => 2,
        85..=149 => 1,
        150..=189 => 0,
        _ => 3,
    }
}
