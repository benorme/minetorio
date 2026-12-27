//! The real backend: a `tp_sim::World`.

use crate::backend::{Core, ViewParams};
use crate::encode::*;
use crate::layout::*;
use tp_base::*;
use tp_sim::action::PushError;
use tp_sim::proto::{EnergySource, EntityData, RecipeProto};
use tp_sim::snap::Snap;
use tp_sim::*;

/// THE IMPORTER GOES HERE. Replace the body with
/// `tp_import::load_bundle(path).map_err(|e| e.to_string())`.
pub fn load_bundle(_path: &str) -> std::result::Result<World, String> {
    Err("importing a bundle is not wired up yet; use \"demo\" for the demo world".into())
}

/// What a view shows, by class, in id order. Rebuilt when the view moves or
/// something is built or removed inside it, so a frame only visits this.
#[derive(Default)]
struct Visible {
    of: Option<ViewParams>,
    crafters: Vec<EntityId>,
    // Belts and inserters: add a list here, fill it in `Visible::add`, and read
    // it in `belt_items` / `arms`.
}

pub struct Real {
    world: World,
    views: [Visible; MAX_VIEWS],
}

impl Real {
    pub fn new(mut world: World) -> Real {
        world.set_timing(true);
        Real { world, views: Default::default() }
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
            shape: shape(&self.world, id),
        };
        Some((s, info))
    }
}

/// Static variation of an entity's model (`SHAPE_*`). No class has any yet;
/// belts, undergrounds and pipes add an arm on `locate(id)` here.
fn shape(_w: &World, _id: EntityId) -> u16 {
    0
}

// --- frames ---------------------------------------------------------------------

impl Visible {
    fn rebuild(&mut self, w: &World, p: &ViewParams) {
        self.crafters.clear();
        self.of = Some(*p);
        let Some(s) = w.surface(SurfaceId(p.surface)) else { return };
        let n = p.near as i32;
        if n <= 32 {
            for cz in p.cz - n..=p.cz + n {
                (p.cx - n..=p.cx + n).for_each(|cx| self.add_chunk(w, s, (cx, cz)));
            }
        } else {
            // A radius this wide holds more empty chunks than real ones.
            let seen = |c: &(i32, i32)| (c.0 - p.cx).abs() <= n && (c.1 - p.cz).abs() <= n;
            s.chunk_coords().filter(seen).for_each(|c| self.add_chunk(w, s, c));
        }
        // Rows are mostly in id order, so this is also the order in memory.
        self.crafters.sort_unstable();
    }

    /// Each entity counts once: on the tile, or for overlays in the chunk, that
    /// holds its centre.
    fn add_chunk(&mut self, w: &World, s: &surface::Surface, c: (i32, i32)) {
        let Some(chunk) = s.chunk(c.0, c.1) else { return };
        let (x0, y0) = (c.0 * CHUNK, c.1 * CHUNK);
        for (i, &id) in chunk.cover.iter().enumerate().filter(|(_, id)| id.is_some()) {
            let tile = (x0 + i as i32 % CHUNK, y0 + i as i32 / CHUNK);
            if w.entities().info(id).is_some_and(|e| e.pos.tile() == tile) {
                self.add(w, id);
            }
        }
        for &id in &chunk.overlay {
            if w.entities().info(id).is_some_and(|e| e.pos.chunk() == c) {
                self.add(w, id);
            }
        }
    }

    fn add(&mut self, w: &World, id: EntityId) {
        if let Some((Class::Crafter, _)) = w.entities().locate(id) {
            self.crafters.push(id);
        }
    }
}

/// `BeltItem` records of the view. Empty until the belt class lands.
fn belt_items(_w: &World, _v: &Visible, _out: &mut Vec<u8>) -> u32 {
    0
}

/// `Arm` records of the view. Empty until the inserter class lands.
fn arms(_w: &World, _v: &Visible, _out: &mut Vec<u8>) -> u32 {
    0
}

/// `Anim` records of the view: every machine with a moving part.
fn anims(w: &World, v: &Visible, out: &mut Vec<u8>) -> u32 {
    crafter_anims(w, v, out)
}

fn crafter_anims(w: &World, v: &Visible, out: &mut Vec<u8>) -> u32 {
    out.reserve(v.crafters.len() * ANIM);
    let mut n = 0;
    for &id in &v.crafters {
        if let Some(c) = w.crafter_view(id) {
            let working = c.state == CrafterState::Crafting;
            put_anim(out, id.0, working as u8, (c.progress.min(0xFFFF) >> 8) as u8);
            n += 1;
        }
    }
    n
}

// --- prototype numbers ------------------------------------------------------------

/// The core keeps only a tile's collision layers, so the look of the ground is
/// guessed from its name until `TileProto` carries a class of its own.
fn ground(name: &str) -> u8 {
    const WORDS: &[(u8, &[&str])] = &[
        (GROUND_WATER, &["water", "ocean", "lake", "lava", "swim", "bog", "wetland"]),
        (GROUND_PAVED, &["concrete", "pav", "path", "brick", "platform", "foundation", "floor", "tile"]),
        (GROUND_SAND, &["sand", "dune", "beach"]),
        (GROUND_TURF, &["grass", "turf", "moss", "lichen", "vegetation"]),
        (GROUND_ROCK, &["rock", "stone", "cliff", "gravel", "ice", "snow", "ash", "crust", "basalt"]),
    ];
    WORDS.iter().find(|(_, w)| w.iter().any(|w| name.contains(w))).map_or(GROUND_SOIL, |g| g.0)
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

fn energy(d: &EntityData) -> Option<&EnergySource> {
    match d {
        EntityData::Crafter { c } => Some(&c.source),
        EntityData::Inserter { source, .. }
        | EntityData::Drill { source, .. }
        | EntityData::Generator { source, .. }
        | EntityData::Boiler { source, .. }
        | EntityData::Reactor { source, .. }
        | EntityData::Lab { source, .. }
        | EntityData::Beacon { source, .. }
        | EntityData::Pump { source, .. } => Some(source),
        _ => None,
    }
}

fn put_recipe(w: &mut Writer, r: &RecipeProto) {
    let small = |n: usize| u8::try_from(n).expect("recipe with over 255 parts");
    w.u64(r.categories);
    w.u32(f2i(r.energy * TICKS_PER_SECOND as f64 + 0.5).clamp(0, u32::MAX as i64) as u32);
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

// --- snapshots ---------------------------------------------------------------------

/// Put undrained events back where `World::save` keeps them: the event list is
/// the last field before the closing hash, and it is empty because
/// `take_events` emptied it. Needed until `World` can save with a given list.
fn with_events(mut buf: Vec<u8>, events: &[Event]) -> Vec<u8> {
    if events.is_empty() {
        return buf;
    }
    let hash = |b: &[u8]| {
        let mut h = Hasher64::default();
        h.bytes(b);
        h.finish().to_le_bytes()
    };
    let end = buf.len() - 8;
    if buf[end - 4..end] != [0; 4] || buf[end..] != hash(&buf[..end]) {
        // The format moved on (a test catches this): keep the world at least.
        debug_assert!(false, "World::save no longer ends in events and hash");
        return buf;
    }
    buf.truncate(end - 4);
    let mut w = Writer { buf };
    w.u32(events.len() as u32);
    events.iter().for_each(|e| e.put(&mut w));
    let sum = hash(&w.buf);
    w.buf.extend_from_slice(&sum);
    w.buf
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
        let from = out.len();
        self.world.drain_events(out);
        for e in &out[from..] {
            let (surface, pos) = match e {
                Event::EntityBuilt { surface, pos, .. } | Event::EntityRemoved { surface, pos, .. } => (surface, pos),
                _ => continue,
            };
            for v in &mut self.views {
                if v.of.is_some_and(|p| p.surface == surface.0 && p.sees(*pos)) {
                    v.of = None;
                }
            }
        }
    }

    fn frame(&mut self, view: usize, p: &ViewParams, out: &mut Vec<u8>) {
        let (w, v) = (&self.world, &mut self.views[view]);
        if v.of != Some(*p) {
            v.rebuild(w, p);
        }
        begin_frame(out);
        let counts = [belt_items(w, v, out), arms(w, v, out), anims(w, v, out)];
        end_frame(out, w.now(), counts);
    }

    fn chunk(&self, surface: u16, cx: i32, cz: i32, w: &mut Writer) {
        let s = self.world.surface(SurfaceId(surface));
        let Some((s, c)) = s.and_then(|s| Some((s, s.chunk(cx, cz)?))) else {
            w.buf.resize(CHUNK_TILES_BYTES, 0xFF);
            return w.u32(0);
        };
        c.tiles.iter().for_each(|t| w.u16(t.0));
        let ids = s.entities_in(cx, cz);
        w.u32(ids.len() as u32);
        for id in ids {
            put_entity(w, &self.stat(id).expect("occupancy grid names a dead entity").0);
        }
    }

    fn entity(&self, id: u32) -> Option<Vec<u8>> {
        let (world, id) = (&self.world, EntityId(id));
        let (e, info) = self.stat(id)?;
        let (class, _) = world.entities().locate(id)?;
        let mut d = Detail::idle(info.surface.0, class as u8);
        d.force = info.force.0;
        d.energy = energy(&world.protos().entities[info.proto.idx()].data).map_or(ENERGY_VOID, |s| s.kind);
        if let Some(c) = world.crafter_view(id) {
            d.state = c.state as u8;
            d.progress = c.progress.min(0xFFFF) as u16;
            d.recipe = c.recipe.0;
            d.recipe_quality = c.quality.0;
            d.bonus_progress = c.bonus_progress as u16;
            d.cycles = c.cycles;
            d.craft_len = c.craft_len;
            d.draw = c.draw;
            // `clock_rate` stays full: only the world clock exists so far, and
            // the core does not tell the speed of any other.
        }
        let invs: Vec<_> = (0..16).filter_map(|role| Some((role, world.slots(id, role)?))).collect();
        let mut w = Writer::default();
        d.put(&mut w, &e, invs.len() as u8);
        for (role, slots) in invs {
            w.u8(role);
            // No INV_SETTINGS: the core does not report bars and filters yet.
            w.u8(0);
            w.u16(slots.len() as u16);
            w.u16(slots.len() as u16);
            for s in slots {
                w.u16(s.item.0);
                w.u8(s.quality.0);
                w.u8(0);
                w.u32(s.count);
                w.u16(NO_ITEM);
            }
        }
        Some(w.buf)
    }

    fn table(&self, kind: u32) -> Option<Vec<u8>> {
        let p = self.world.protos();
        Some(match kind {
            TABLE_TILES => table(rows(&p.tiles), |w, name, _| w.u8(ground(name))),
            TABLE_ITEMS => table(rows(&p.items), |w, _, i| {
                w.u32(i.stack_size);
                w.u16(i.places.0);
                w.u8(if i.fuel_value > 0 { IF_FUEL } else { 0 } | if i.is_module { IF_MODULE } else { 0 });
            }),
            TABLE_ENTITIES => table(rows(&p.entities), |w, _, e| {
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
                w.u8(Class::of(&e.data) as u8);
                w.u16(modules);
                w.u64(categories);
            }),
            // The core does not name surfaces or know where players arrive.
            TABLE_SURFACES => {
                let names: Vec<_> = (0..self.surfaces()).map(|i| format!("surface-{i}")).collect();
                table(names.iter().map(|n| (n.as_str(), ())), |w, _, _| {
                    w.i32(0);
                    w.i32(0);
                })
            }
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
        (self.world.entities().len() as u32, 0)
    }

    fn stage_times(&self) -> StageTimes {
        self.world.stage_times().clone()
    }

    fn checksum(&self) -> u64 {
        self.world.checksum()
    }

    fn save(&self, undrained: &[Event]) -> Vec<u8> {
        with_events(self.world.save(), undrained)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tp_sim::testing::{protos, Driver};

    #[test]
    fn undrained_events_are_saved_exactly_as_the_world_does() {
        let mut d = Driver::new(protos());
        d.build("crate", 0, 0);
        d.build("crate", 0, 0);
        d.run(3);
        d.build("kiln", 4, 4); // left pending
        let whole = d.world.save();
        let events = d.events();
        assert_eq!(events.len(), 3);
        assert_eq!(with_events(d.world.save(), &events), whole);
        assert!(World::load(&whole).is_ok());
    }

    #[test]
    fn ground_words() {
        assert_eq!(ground("deep-water"), GROUND_WATER);
        assert_eq!(ground("turf"), GROUND_TURF);
        assert_eq!(ground("unheard-of"), GROUND_SOIL);
    }
}
