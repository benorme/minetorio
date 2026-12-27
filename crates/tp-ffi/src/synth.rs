//! Stand-in world: a few chunks of ground, belt loops, machines and arms. It
//! exists so the mod can be built and tested before the real core lands. All
//! content here is invented.

use crate::layout::*;
use std::collections::BTreeMap;
use tp_base::{Dir, Hasher64, Pos, Reader, SnapError, Writer, FX};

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
    /// Tile rectangle `(x0, y0, x1, y1)`, half open.
    fn rect(&self) -> (i32, i32, i32, i32) {
        let p = &ENTITIES[self.proto as usize];
        let (w, h) = if self.dir.0 & 7 == 4 { (p.h, p.w) } else { (p.w, p.h) };
        let x0 = (self.pos.x - w as i32 * FX / 2).div_euclid(FX);
        let y0 = (self.pos.y - h as i32 * FX / 2).div_euclid(FX);
        (x0, y0, x0 + w as i32, y0 + h as i32)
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
    /// Chunk range is `-extent..extent` on both axes.
    extent: i32,
}

impl World {
    /// `stress` adds that many extra loops for renderer measurements.
    pub fn new(stress: u32) -> World {
        let mut w = World {
            tick: 0,
            entities: Vec::new(),
            grid: BTreeMap::new(),
            loops: Vec::new(),
            stress,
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
        let (x0, y0, x1, y1) = e.rect();
        let tiles = || (y0..y1).flat_map(move |y| (x0..x1).map(move |x| (x, y)));
        if tiles().any(|t| self.grid.contains_key(&t)) { return None; }
        let id = self.entities.len() as u32;
        self.entities.push(Some(e));
        for t in tiles() { self.grid.insert(t, id); }
        Some(id)
    }

    pub fn get(&self, id: u32) -> Option<&Entity> {
        self.entities.get(id as usize)?.as_ref()
    }

    pub fn tick(&mut self, actions: &mut Vec<Vec<u8>>, events: &mut Vec<u8>) {
        let now = self.tick;
        // Stable order whatever thread pushed first: (player, sequence).
        actions.sort_by_key(|a| action_key(a));
        actions.retain(|a| {
            let due = u64::from_le_bytes(a[..8].try_into().unwrap()) <= now;
            // A malformed payload is dropped; the header was checked on push.
            if due { let _ = self.apply(a, events); }
            !due
        });
        for l in &mut self.loops { l.advance(); }
        self.tick += 1;
    }

    fn apply(&mut self, a: &[u8], events: &mut Vec<u8>) -> Result<(), SnapError> {
        let mut r = Reader::new(&a[8..]);
        let player = r.u16()?;
        r.u32()?;
        match r.u8()? {
            AC_BUILD => {
                let (surface, proto) = (r.u16()?, r.u16()?);
                let pos = Pos::new(r.i32()?, r.i32()?);
                let e = Entity { proto, pos, dir: Dir(r.u8()? & 12), quality: r.u8()?, shape: 0 };
                if surface as usize >= SURFACES.len() || proto as usize >= ENTITIES.len() {
                    return Err(SnapError::Invalid("build"));
                }
                if let Some(id) = self.build(e) { entity_event(events, EV_BUILT, id, &e); }
            }
            AC_MINE => {
                let id = r.u32()?;
                // Loop belts carry items the stub cannot re-route, so they stay.
                if let Some(e) = self.get(id).copied().filter(|e| e.proto != BELT) {
                    self.grid.retain(|_, v| *v != id);
                    self.entities[id as usize] = None;
                    entity_event(events, EV_REMOVED, id, &e);
                }
            }
            AC_ROTATE => {
                let (id, dir) = (r.u32()?, Dir(r.u8()? & 12));
                if let Some(Some(e)) = self.entities.get_mut(id as usize) {
                    if e.proto != BELT {
                        // Every rotatable stub footprint is square.
                        e.dir = dir;
                        entity_event(events, EV_CHANGED, id, e);
                    }
                }
            }
            AC_TAKE_STACK => {
                let (id, item, quality, count) = (r.u32()?, r.u16()?, r.u8()?, r.u32()?);
                if self.get(id).is_some() && (item as usize) < ITEMS.len() {
                    let mut w = Writer::default();
                    w.u16(player);
                    w.u16(item);
                    w.u8(quality);
                    w.u8(0);
                    w.u32(count.min(ITEMS[item as usize].1));
                    push_event(events, EV_GIVE_ITEMS, &w.buf);
                }
            }
            // Accepted, but the stub has no inventories, recipes or filters.
            AC_SET_RECIPE | AC_PUT_STACK | AC_SET_FILTER => {}
            _ => return Err(SnapError::Invalid("action kind")),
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

    /// Fill a frame for chunks within `near` of `(cx, cz)`.
    pub fn frame(&self, cx: i32, cz: i32, near: u16, out: &mut Vec<u8>) {
        let n = near as i32;
        let inside = |p: Pos| {
            let (x, y) = p.chunk();
            (x - cx).abs() <= n && (y - cz).abs() <= n
        };
        out.clear();
        out.resize(FRAME_HEADER, 0);
        let mut counts = [0u32; 3];
        for l in &self.loops {
            for lane in 0..2 {
                for (i, &d) in l.items[lane].iter().enumerate() {
                    let p = l.at(lane, d);
                    if !inside(p) { continue; }
                    let q = l.at(lane, d + SPEED);
                    out.extend_from_slice(&p.x.to_le_bytes());
                    out.extend_from_slice(&p.y.to_le_bytes());
                    out.extend_from_slice(&5i16.to_le_bytes());
                    out.extend_from_slice(&((i / 6 % ITEMS.len()) as u16).to_le_bytes());
                    out.extend_from_slice(&[0, 1, (q.x - p.x) as i8 as u8, (q.y - p.y) as i8 as u8]);
                    counts[0] += 1;
                }
            }
        }
        let live = || self.entities.iter().enumerate().filter_map(|(i, e)| Some((i as u32, e.as_ref()?)));
        for (id, e) in live().filter(|(_, e)| e.proto == ARM_P && inside(e.pos)) {
            let (rot, item) = self.arm_pose(id, e);
            out.extend_from_slice(&id.to_le_bytes());
            out.extend_from_slice(&e.pos.x.to_le_bytes());
            out.extend_from_slice(&e.pos.y.to_le_bytes());
            out.extend_from_slice(&rot.to_le_bytes());
            out.extend_from_slice(&(FX as u16).to_le_bytes());
            out.extend_from_slice(&item.to_le_bytes());
            out.extend_from_slice(&[0, (item != NO_ITEM) as u8, 0, 0, 0, 0]);
            counts[1] += 1;
        }
        for (id, _) in live().filter(|(_, e)| {
            ENTITIES[e.proto as usize].flags & PF_ANIMATED != 0 && inside(e.pos)
        }) {
            let (state, progress) = self.anim(id);
            out.extend_from_slice(&id.to_le_bytes());
            out.extend_from_slice(&[state, progress, 0, 0]);
            counts[2] += 1;
        }
        out[..8].copy_from_slice(&self.tick.to_le_bytes());
        for (i, c) in counts.iter().enumerate() {
            out[8 + i * 4..12 + i * 4].copy_from_slice(&c.to_le_bytes());
        }
    }

    pub fn chunk(&self, cx: i32, cz: i32) -> Vec<u8> {
        let mut w = Writer::default();
        let known = (-self.extent..self.extent).contains(&cx) && (-self.extent..self.extent).contains(&cz);
        for z in cz * 32..cz * 32 + 32 {
            for x in cx * 32..cx * 32 + 32 {
                w.u16(if known { tile_at(x, z) } else { TILE_NONE });
            }
        }
        let mut ids: Vec<u32> = (cz * 32..cz * 32 + 32)
            .flat_map(|z| (cx * 32..cx * 32 + 32).map(move |x| (x, z)))
            .filter_map(|t| self.grid.get(&t).copied())
            .collect();
        ids.sort_unstable();
        ids.dedup();
        w.u32(ids.len() as u32);
        for id in ids { put_entity(&mut w, id, self.get(id).unwrap()); }
        w.buf
    }

    pub fn entity(&self, id: u32) -> Option<Vec<u8>> {
        let e = self.get(id)?;
        let mut w = Writer::default();
        w.u16(0);
        put_entity(&mut w, id, e);
        let (state, progress) = self.anim(id);
        w.u8(state);
        w.u8(progress);
        Some(w.buf)
    }

    pub fn counts(&self) -> (u32, u32) {
        let items = self.loops.iter().map(|l| l.items[0].len() + l.items[1].len()).sum::<usize>();
        (self.entities.iter().flatten().count() as u32, items as u32)
    }

    pub fn checksum(&self) -> u64 {
        let mut h = Hasher64::default();
        h.bytes(&self.save());
        h.finish()
    }

    pub fn save(&self) -> Vec<u8> {
        let mut w = Writer::default();
        w.bytes(b"TPSTUB1");
        w.u64(self.tick);
        w.u32(self.stress);
        w.u32(self.entities.len() as u32);
        for (i, e) in self.entities.iter().enumerate() {
            w.bool(e.is_some());
            if let Some(e) = e { put_entity(&mut w, i as u32, e); }
        }
        for l in &self.loops {
            for lane in &l.items {
                for d in lane { w.i32(*d); }
            }
        }
        w.buf
    }

    pub fn load(b: &[u8]) -> Result<World, SnapError> {
        let mut r = Reader::new(b);
        if r.bytes()? != b"TPSTUB1" { return Err(SnapError::Invalid("magic")); }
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
        Ok(w)
    }
}

pub const MAX_STRESS: u32 = 64;

fn action_key(a: &[u8]) -> (u16, u32) {
    (u16::from_le_bytes([a[8], a[9]]), u32::from_le_bytes([a[10], a[11], a[12], a[13]]))
}

fn put_entity(w: &mut Writer, id: u32, e: &Entity) {
    w.u32(id);
    w.u16(e.proto);
    w.i32(e.pos.x);
    w.i32(e.pos.y);
    w.u8(e.dir.0);
    w.u8(e.quality);
    w.u16(e.shape);
}

fn push_event(out: &mut Vec<u8>, kind: u8, payload: &[u8]) {
    out.extend_from_slice(&[kind, 0]);
    out.extend_from_slice(&(payload.len() as u16).to_le_bytes());
    out.extend_from_slice(payload);
}

fn entity_event(out: &mut Vec<u8>, kind: u8, id: u32, e: &Entity) {
    let mut w = Writer::default();
    w.u16(0);
    put_entity(&mut w, id, e);
    push_event(out, kind, &w.buf);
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

pub fn table(kind: u32) -> Option<Vec<u8>> {
    let mut w = Writer::default();
    let row = |w: &mut Writer, name: &str, fields: &[u8]| {
        w.u16((2 + name.len() + fields.len()) as u16);
        w.u16(name.len() as u16);
        w.buf.extend_from_slice(name.as_bytes());
        w.buf.extend_from_slice(fields);
    };
    match kind {
        TABLE_TILES => {
            w.u32(TILES.len() as u32);
            for (n, g) in TILES { row(&mut w, n, &[g]); }
        }
        TABLE_ITEMS => {
            w.u32(ITEMS.len() as u32);
            for (n, s) in ITEMS { row(&mut w, n, &s.to_le_bytes()); }
        }
        TABLE_ENTITIES => {
            w.u32(ENTITIES.len() as u32);
            for p in &ENTITIES { row(&mut w, p.name, &[p.w, p.h, p.height, p.flags]); }
        }
        TABLE_SURFACES => {
            w.u32(SURFACES.len() as u32);
            for (n, x, z) in SURFACES {
                let mut f = x.to_le_bytes().to_vec();
                f.extend_from_slice(&z.to_le_bytes());
                row(&mut w, n, &f);
            }
        }
        _ => return None,
    }
    Some(w.buf)
}
