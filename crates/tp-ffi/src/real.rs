//! The real backend: a `tp_sim::World`.

use crate::backend::{Core, ViewParams};
use crate::detail::{detail, status};
use crate::encode::*;
use crate::layout::*;
use tp_base::*;
use tp_sim::action::PushError;
use tp_sim::proto::{EntityData, RecipeProto};
use tp_sim::surface::TileRect;
use tp_sim::*;

pub struct Real {
    world: World,
}

impl Real {
    pub fn new(mut world: World) -> Real {
        world.set_timing(true);
        Real { world }
    }

    fn stat(&self, id: EntityId) -> Option<(Static, &EntityInfo)> {
        let info = self.world.entities().info(id)?;
        let size = self.world.protos().entities[info.proto.idx()].size(info.dir);
        let s = Static {
            id: id.0,
            proto: info.proto.0,
            pos: info.pos,
            size,
            dir: info.dir,
            quality: info.quality.0,
            shape: self.world.shape_code(id),
        };
        Some((s, info))
    }
}

// --- frames ---------------------------------------------------------------------
// The world visits the rectangle of the view and nothing else; each record goes
// straight into the back buffer, which keeps its capacity from frame to frame.

fn view_rect(p: &ViewParams) -> TileRect {
    let n = p.near as i32;
    TileRect { x0: (p.cx - n) * CHUNK, y0: (p.cz - n) * CHUNK, w: (2 * n + 1) * CHUNK, h: (2 * n + 1) * CHUNK }
}

fn belt_items(w: &World, s: SurfaceId, r: TileRect, out: &mut Vec<u8>) -> u32 {
    let mut n = 0;
    w.visit_belt_items(s, r, |i| {
        let p = i.payload;
        put_belt_item(out, i.pos, BELT_ITEM_Y, p.item().0, p.quality().0, p.count(), (i.vx, i.vy));
        n += 1;
    });
    n
}

fn arms(w: &World, s: SurfaceId, r: TileRect, out: &mut Vec<u8>) -> u32 {
    let mut n = 0;
    w.visit_arms(s, r, |a| {
        put_arm(out, &ArmRecord {
            id: a.entity.0,
            base: a.base,
            rotation: a.pose.rotation,
            extension: a.pose.extension,
            item: a.pose.held.item.0,
            quality: a.pose.held.quality.0,
            count: a.pose.held.count as u8,
            state: a.pose.state as u8,
        });
        n += 1;
    });
    n
}

fn anims(w: &World, s: SurfaceId, r: TileRect, out: &mut Vec<u8>) -> u32 {
    let mut n = 0;
    w.visit_anims(s, r, |a| {
        // Burners run on the world clock, which is never slow.
        let status = status(a.class, a.state, true, a.power as u64);
        let power = (a.power as u64 * 255 / CLOCK_ONE) as u8;
        put_anim(out, a.entity.0, a.working, (a.progress.min(0xFFFF) >> 8) as u8, status, power);
        n += 1;
    });
    n
}

// --- prototype numbers ------------------------------------------------------------

/// `TileProto::ground` to `GROUND_*`.
fn ground(class: u8) -> u8 {
    match class {
        2 => GROUND_TURF,
        3 => GROUND_SAND,
        4 => GROUND_PATH,
        5 | 7 => GROUND_PAVED,
        // Lava, 8, has no class of its own on this side yet.
        6 | 8 => GROUND_WATER,
        _ => GROUND_SOIL,
    }
}

fn flags(d: &EntityData) -> u8 {
    match d {
        EntityData::Belt { .. } => PF_BELT,
        EntityData::Inserter { .. } => PF_ARM,
        EntityData::Crafter { .. }
        | EntityData::Drill { .. }
        | EntityData::Lab { .. }
        | EntityData::Generator { .. }
        | EntityData::Pump { .. } => PF_ANIMATED,
        _ => 0,
    }
}

/// Blocks tall. Only the placeholder model uses it; real models know better.
fn height(d: &EntityData, w: u8, h: u8) -> u8 {
    match d {
        EntityData::Belt { .. } | EntityData::Inserter { .. } | EntityData::Chest { .. } => 1,
        EntityData::Pole { .. } => 3,
        _ => w.min(h).clamp(1, 3),
    }
}

fn whole(v: f64) -> u32 {
    f2i(v + 0.5).clamp(0, u32::MAX as i64) as u32
}

fn put_recipe(w: &mut Writer, r: &RecipeProto) {
    let small = |n: usize| u8::try_from(n).expect("recipe with over 255 parts");
    w.u64(r.categories);
    w.u32(whole(r.energy * TICKS_PER_SECOND as f64));
    w.u8(if r.enabled { RF_ENABLED } else { 0 } | if r.hidden { RF_HIDDEN } else { 0 });
    w.u8(small(r.ingredients.len() + r.fluids_in.len()));
    w.u8(small(r.products.len() + r.fluids_out.len()));
    let mut part = |fluid: bool, id: u16, min: u64, max: u64, chance: u16| {
        w.u8(fluid as u8);
        w.u16(id);
        w.u64(min);
        w.u64(max);
        w.u16(chance);
    };
    for i in &r.ingredients {
        part(false, i.item.0, i.count as u64, i.count as u64, u16::MAX);
    }
    for f in &r.fluids_in {
        part(true, f.fluid.0, f.amount, f.amount, u16::MAX);
    }
    for p in &r.products {
        // The own chance times the width of its window on the shared roll.
        let window = p.shared_hi.saturating_sub(p.shared_lo) as u128;
        let chance = (p.chance as u128 * window * 0xFFFF) >> 64;
        part(false, p.item.0, p.min as u64, p.most() as u64, chance as u16);
    }
    for f in &r.fluids_out {
        part(true, f.fluid.0, f.amount, f.amount, u16::MAX);
    }
}

/// `Table` hides its length from its iterator.
fn rows<T>(t: &proto::Table<T>) -> impl ExactSizeIterator<Item = (&str, &T)> {
    (0..t.len()).map(|i| (t.name(i), &t[i]))
}

impl Core for Real {
    fn now(&self) -> u64 {
        self.world.now()
    }

    fn surfaces(&self) -> usize {
        (0..u16::MAX).take_while(|&i| self.world.surface(SurfaceId(i)).is_some()).count()
    }

    fn push(&mut self, a: Action) -> Result<(), PushError> {
        self.world.push_action(a)
    }

    fn tick(&mut self) {
        self.world.tick();
    }

    fn take_events(&mut self, out: &mut Vec<Event>) {
        self.world.drain_events(out);
    }

    fn frame(&self, p: &ViewParams, out: &mut Vec<u8>) {
        let (w, s, r) = (&self.world, SurfaceId(p.surface), view_rect(p));
        begin_frame(out);
        let counts = [belt_items(w, s, r, out), arms(w, s, r, out), anims(w, s, r, out)];
        end_frame(out, w.now(), counts);
    }

    fn chunk(&self, surface: u16, cx: i32, cz: i32, w: &mut Writer) {
        let s = self.world.surface(SurfaceId(surface));
        let Some((s, c)) = s.and_then(|s| Some((s, s.chunk(cx, cz)?))) else {
            w.buf.resize(CHUNK_TILES_BYTES, 0xFF);
            return w.u64(0);
        };
        c.tiles.iter().for_each(|t| w.u16(t.0));
        let ids = s.entities_in(cx, cz);
        w.u32(ids.len() as u32);
        for id in ids {
            put_entity(w, &self.stat(id).expect("occupancy grid names a dead entity").0);
        }
        let ore = || c.ore.iter().zip(&c.ore_left).enumerate().filter(|(_, o)| o.0.is_some());
        w.u32(ore().count() as u32);
        for (i, (kind, left)) in ore() {
            w.u16(i as u16);
            w.u16(kind.0 as u16);
            w.u32(*left);
        }
    }

    fn entity(&self, id: u32) -> Option<Vec<u8>> {
        let (e, info) = self.stat(EntityId(id))?;
        Some(detail(&self.world, &e, info))
    }

    fn table(&self, kind: u32) -> Option<Vec<u8>> {
        let p = self.world.protos();
        Some(match kind {
            TABLE_TILES => table(rows(&p.tiles), |w, _, t| w.u8(ground(t.ground))),
            TABLE_ITEMS => table(rows(&p.items), |w, _, i| {
                w.u32(i.stack_size);
                w.u16(i.places.0);
                w.u8(if i.fuel_value > 0 { IF_FUEL } else { 0 } | if i.is_module { IF_MODULE } else { 0 });
            }),
            TABLE_ENTITIES => table(rows(&p.entities), |w, name, e| {
                let (modules, categories) = match &e.data {
                    EntityData::Crafter { c } => (c.module_slots, c.categories),
                    EntityData::Drill { module_slots, .. }
                    | EntityData::Lab { module_slots, .. }
                    | EntityData::Beacon { module_slots, .. } => (*module_slots, 0),
                    _ => (0, 0),
                };
                w.u8(e.w);
                w.u8(e.h);
                w.u8(height(&e.data, e.w, e.h));
                w.u8(flags(&e.data));
                w.u8(p.entity(name).map_or(Class::of(&e.data), |i| p.class_of(i)) as u8);
                w.u16(modules);
                w.u64(categories);
                w.u8(if let EntityData::Belt { kind, .. } = e.data { kind } else { 0 });
                w.u16(if let EntityData::Inserter { filter_slots, .. } = e.data { filter_slots } else { 0 });
            }),
            TABLE_SURFACES => {
                let info = |i| self.world.surface_info(SurfaceId(i as u16)).expect("counted");
                let rows: Vec<_> = (0..self.surfaces()).map(info).enumerate().collect();
                let named = |&(i, (n, at)): &(usize, (&str, Pos))| (if n.is_empty() { format!("surface-{i}") } else { n.into() }, at);
                let rows: Vec<(String, Pos)> = rows.iter().map(named).collect();
                table(rows.iter().map(|r| (r.0.as_str(), r.1)), |w, _, spawn| {
                    let (x, z) = spawn.tile();
                    w.i32(x);
                    w.i32(z);
                })
            }
            // --- world-fix ---
            TABLE_FORCES => {
                let own = self.world.default_force();
                table(self.world.forces().map(|(id, name)| (name, id)), |w, _, id| w.u8((id == own) as u8))
            }
            TABLE_RESOURCES => table(rows(&p.resources), |w, _, r| {
                w.u16(r.products.first().map_or(u16::MAX, |p| p.item.0));
                w.u8(r.infinite as u8);
            }),
            TABLE_TECHS => table(rows(&p.techs), |w, _, t| {
                w.u32(t.max_level);
                w.u32(whole(t.time * TICKS_PER_SECOND as f64));
                w.u8(u8::try_from(t.packs.len()).expect("technology with over 255 packs"));
                for (item, n) in &t.packs {
                    w.u16(item.0);
                    w.u32(*n);
                }
            }),
            TABLE_FLUIDS => table(rows(&p.fluids), |w, _, f| {
                let milli = |t: f64| f2i(t * 1000.0).clamp(i32::MIN as i64, i32::MAX as i64) as i32;
                w.i32(milli(f.default_temp));
                w.i32(milli(f.max_temp));
            }),
            TABLE_RECIPES => table(rows(&p.recipes), |w, _, r| put_recipe(w, r)),
            TABLE_QUALITIES => table(rows(&p.qualities), |w, _, q| {
                w.u32(q.level);
                w.i32(q.power);
                w.u8(q.next.0);
            }),
            _ => return None,
        })
    }

    fn counts(&self) -> (u32, u32) {
        let nets = (0..self.surfaces()).filter_map(|i| self.world.belt_net(SurfaceId(i as u16)));
        (self.world.entities().len() as u32, nets.map(|n| n.stats().items).sum())
    }

    fn stage_times(&self) -> StageTimes {
        self.world.stage_times().clone()
    }

    fn checksum(&self) -> u64 {
        self.world.checksum()
    }

    fn save(&self, undrained: &[Event]) -> Vec<u8> {
        self.world.save_with_events(undrained)
    }
}
