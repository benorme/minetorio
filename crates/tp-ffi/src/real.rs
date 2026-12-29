//! The real backend: a `tp_sim::World`.

use crate::backend::{Core, SaveCopy, Telling, ViewParams};
use crate::detail::detail;
use crate::encode::*;
use crate::layout::*;
use crate::live::Live;
use crate::parts;
use crate::marks::{self, Marks};
use tp_base::*;
use tp_sim::action::PushError;
use tp_sim::proto::{EntityData, EntityProto, RecipeProto, Trigger};
use tp_sim::settings::Setting;
use tp_sim::surface::TileRect;
use tp_sim::wire_view::Between;
use tp_sim::*;

pub struct Real {
    pub(crate) world: World,
    views: [Live; MAX_VIEWS],
}

impl Real {
    pub fn new(mut world: World) -> Real {
        world.set_timing(true);
        Real { world, views: Default::default() }
    }

    pub(crate) fn stat(&self, id: EntityId) -> Option<(Static, &EntityInfo)> {
        let info = self.world.entities().info(id)?;
        let proto = &self.world.protos().entities[info.proto.idx()];
        let size = proto.size(info.dir);
        let s = Static {
            id: id.0,
            proto: info.proto.0,
            pos: info.pos,
            size,
            // Some may have been built turned before `build` saw to it.
            dir: proto.stands(info.dir),
            quality: info.quality.0,
            shape: self.shape(id),
            off_grid: matches!(self.world.entities().locate(id), Some((Class::Tree | Class::Inert, _))),
        };
        Some((s, info))
    }
}

// --- static looks ---------------------------------------------------------------

impl Real {
    fn shape(&self, id: EntityId) -> u16 {
        let (w, code) = (&self.world, self.world.shape_code(id));
        match w.entities().locate(id) {
            Some((Class::Belt, _)) if w.belt_stopped(id) => code | SHAPE_STOPPED,
            _ => code,
        }
    }

    fn wires(&self, s: SurfaceId, c: (i32, i32), out: &mut Writer) {
        let (w, at) = (&self.world, out.buf.len());
        out.u32(0);
        let mut n = 0u32;
        w.visit_wires(s, TileRect { x0: c.0 * CHUNK, y0: c.1 * CHUNK, w: CHUNK, h: CHUNK }, |l| {
            let (a, b) = if l.a.0 < l.b.0 { (l.a, l.b) } else { (l.b, l.a) };
            let (Some(ea), Some(eb)) = (w.entities().info(a.0), w.entities().info(b.0)) else { return };
            let corner = w.corner_of(a.0);
            let own = (corner.0.div_euclid(CHUNK), corner.1.div_euclid(CHUNK)) == c;
            [a.0 .0, b.0 .0].iter().for_each(|v| out.u32(*v));
            [ea.pos.x, ea.pos.y, eb.pos.x, eb.pos.y].iter().for_each(|v| out.i32(*v));
            let colour = match l.colour {
                None => WIRE_COPPER,
                Some(tp_circuit::Wire::Red) => WIRE_RED,
                Some(tp_circuit::Wire::Green) => WIRE_GREEN,
            };
            [a.1, b.1, colour, own as u8].iter().for_each(|v| out.u8(*v));
            n += 1;
        });
        out.buf[at..at + 4].copy_from_slice(&n.to_le_bytes());
    }
}

// --- prototype numbers ------------------------------------------------------------

/// `TileProto::ground` to `GROUND_*`.
fn ground(class: u8) -> u8 {
    match class {
        2 => GROUND_TURF,
        3 => GROUND_SAND,
        4 => GROUND_PATH,
        5 | 7 => GROUND_PAVED,
        6 => GROUND_WATER,
        8 => GROUND_LAVA,
        9 => GROUND_SPACE,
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
        | EntityData::Pump { .. }
        | EntityData::Thruster { .. }
        | EntityData::Collector { .. } => PF_ANIMATED,
        EntityData::Track { elevated: true, .. } => PF_HIGH,
        _ => 0,
    }
}

/// Whether it matters which way it faces: it works to one side, is longer than
/// wide, or its pipes are not the same on all four sides.
fn faces(e: &EntityProto) -> bool {
    let sided = matches!(
        e.data,
        EntityData::Belt { .. }
            | EntityData::Inserter { .. }
            | EntityData::Drill { .. }
            | EntityData::Pump { .. }
            | EntityData::Generator { .. }
            | EntityData::Track { .. }
            | EntityData::Stock { .. }
            | EntityData::Thruster { .. }
            | EntityData::Collector { .. }
    ) || matches!(Class::of(&e.data), Class::RailSignal | Class::TrainStop | Class::Gate | Class::Boiler);
    let ports: Vec<_> = e.fluid_boxes.iter().flat_map(|b| b.ports.iter().map(|p| (p.pos, p.dir.0, b.role, b.filter, p.underground))).collect();
    let round = ports.iter().all(|p| ports.contains(&(Pos::new(-p.0.y, p.0.x), (p.1 + 4) & 15, p.2, p.3, p.4)));
    sided || e.w != e.h || !round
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

/// Its kind, how many, and what: items, or ores and then entities.
fn trigger(w: &mut Writer, t: &Trigger) {
    let mut put = |kind: u8, count: u32, ores: &[ResourceId], of: &[u16]| {
        w.u8(kind);
        w.u32(count);
        w.u8(ores.len() as u8);
        ores.iter().for_each(|o| w.u8(o.0));
        w.u16(of.len() as u16);
        of.iter().for_each(|i| w.u16(*i));
    };
    match t {
        Trigger::Lab {} => put(TRIGGER_LAB, 0, &[], &[]),
        Trigger::Make { item, count } => put(TRIGGER_MAKE, *count, &[], &[item.0]),
        Trigger::Mine { ores, things } => put(TRIGGER_MINE, 1, ores, &things.iter().map(|e| e.0).collect::<Vec<_>>()),
        Trigger::Build { entity } => put(TRIGGER_BUILD, 1, &[], &[entity.0]),
        Trigger::Platform {} => put(TRIGGER_PLATFORM, 1, &[], &[]),
        Trigger::Other {} => put(TRIGGER_OTHER, 1, &[], &[]),
    }
}

fn put_recipe(w: &mut Writer, r: &RecipeProto) {
    let small = |n: usize| u8::try_from(n).expect("recipe with over 255 parts");
    w.u64(r.categories);
    w.u32(whole(r.energy * TICKS_PER_SECOND as f64));
    w.u8(if r.enabled { RF_ENABLED } else { 0 } | if r.hidden { RF_HIDDEN } else { 0 } | if r.by_hand { RF_BY_HAND } else { 0 });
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

/// How far something goes on under the ground at most, and which way if it faces north.
fn under(e: &EntityProto) -> (u8, Dir) {
    match e.data {
        EntityData::Belt { kind: BELT_UNDERGROUND, max_distance, .. } => (max_distance, Dir::N),
        _ => e.fluid_boxes.iter().flat_map(|b| &b.ports).find(|p| p.underground > 0).map_or((0, Dir::N), |p| (p.underground, p.dir)),
    }
}

/// What something does all round it: kind, reach from its middle, and what is too near for it.
fn areas(p: &Prototypes, e: &EntityProto) -> Vec<(u8, u32, u32)> {
    let all = match &e.data {
        EntityData::Pole { supply, .. } => vec![(AREA_POWER, *supply, 0)],
        EntityData::Roboport { r } => vec![(AREA_CARRY, r.logistic_radius, 0), (AREA_BUILD, r.construction_radius, 0)],
        // It counts whole tiles from its edges.
        EntityData::Beacon { supply, .. } => vec![(AREA_BEACON, supply / FX * FX + e.w as i32 * FX / 2, 0)],
        EntityData::Drill { radius, .. } => vec![(AREA_DIG, *radius, 0)],
        EntityData::Turret { spec, .. } => {
            let a = p.combat.turrets.get(*spec as usize).map(|t| t.attack);
            a.map(|a| (AREA_RANGE, a.range as i32, a.min_range)).into_iter().collect()
        }
        _ => vec![],
    };
    all.into_iter().filter(|a| a.1 > 0).map(|a| (a.0, a.1 as u32, a.2)).collect()
}

impl Core for Real {
    fn now(&self) -> u64 {
        self.world.now()
    }

    fn force(&self, id: u8) -> Option<Vec<u8>> {
        let mut out = Writer::default();
        parts::force(&self.world, ForceId(id), &mut out).then_some(out.buf)
    }

    fn rules(&self) -> Option<&tp_sim::Prototypes> {
        Some(self.world.protos())
    }

    fn fresh(&self, open: bool) -> Option<Box<dyn Core>> {
        Some(Box::new(Real::new(self.world.fresh(open))))
    }

    fn surfaces(&self) -> usize {
        (0..u16::MAX).take_while(|&i| self.world.surface(SurfaceId(i)).is_some()).count()
    }

    fn push(&mut self, a: Action) -> Result<(), PushError> {
        self.world.push_action(a)
    }

    fn tick(&mut self) {
        self.world.watch_creatures(self.views.iter().filter_map(Live::eye));
        self.world.tick();
    }

    fn take_events(&mut self, out: &mut Vec<Event>) {
        let from = out.len();
        self.world.drain_events(out);
        for e in &out[from..] {
            let at = match e {
                Event::EntityBuilt { surface, pos, .. } | Event::EntityRemoved { surface, pos, .. } => Some((*surface, *pos)),
                Event::TilesChanged { surface, cx, cy } => Some((*surface, Pos::new(cx * CHUNK * FX, cy * CHUNK * FX))),
                Event::EntityChanged { entity, .. } => self.world.entities().info(*entity).map(|i| (i.surface, i.pos)),
                _ => None,
            };
            if let Some((surface, pos)) = at {
                self.views.iter_mut().for_each(|v| v.disturb(surface, pos));
            }
        }
    }

    fn frame(&mut self, view: usize, p: &ViewParams, back: usize, out: &mut Vec<u8>) -> usize {
        self.views[view].frame(&self.world, p, back, out)
    }

    fn land(&self, surface: u16, cx: i32, cz: i32) -> Option<Box<dyn FnOnce(&mut Writer)>> {
        let s = SurfaceId(surface);
        // With something on it, it is opened within a few ticks and read again.
        let chunk = self.world.unopened(s, cx, cz).filter(|_| self.world.surface(s).is_some_and(|s| s.chunk(cx, cz).is_none()))?;
        Some(Box::new(move |w| {
            let (tiles, ore) = chunk.look();
            tiles.iter().for_each(|t| w.u16(t.0));
            w.u32(0);
            w.u32(ore.len() as u32);
            for (i, kind, left) in ore {
                w.u16(i);
                w.u16(kind.0 as u16);
                w.u32(left);
            }
            (0..3).for_each(|_| w.u32(0)); // wires, rail, colours
        }))
    }

    fn chunk(&self, surface: u16, cx: i32, cz: i32, w: &mut Writer) {
        let s = self.world.surface(SurfaceId(surface));
        let Some((s, c)) = s.and_then(|s| Some((s, s.chunk(cx, cz)?))) else {
            w.buf.resize(CHUNK_TILES_BYTES, 0xFF);
            return (0..5).for_each(|_| w.u32(0));
        };
        c.tiles.iter().for_each(|t| w.u16(t.0));
        let ids = s.entities_in(cx, cz);
        w.u32(ids.len() as u32);
        for &id in &ids {
            put_entity(w, &self.stat(id).expect("occupancy grid names a dead entity").0);
        }
        let ore = || c.ore.iter().zip(&c.ore_left).enumerate().filter(|(_, o)| o.0.is_some());
        w.u32(ore().count() as u32);
        for (i, (kind, left)) in ore() {
            w.u16(i as u16);
            w.u16(kind.0 as u16);
            w.u32(*left);
        }
        self.wires(SurfaceId(surface), (cx, cz), w);
        let at = w.buf.len();
        w.u32(0);
        let mut n = 0u32;
        let area = TileRect { x0: cx * CHUNK, y0: cz * CHUNK, w: CHUNK, h: CHUNK };
        for id in self.world.tracks_about(SurfaceId(surface), area) {
            let Some((ends, _)) = self.world.track_ends(id) else { continue };
            let info = self.world.entities().info(id).expect("track in the overlay");
            let EntityData::Track { kind, .. } = self.world.protos().entities[info.proto.idx()].data else { continue };
            w.u32(id.0);
            ends.iter().for_each(|e| {
                w.i32(e.pos.x);
                w.i32(e.pos.y);
            });
            [ends[0].dir.0, ends[1].dir.0, ends[0].layer & 1 | (ends[1].layer & 1) << 1, kind].iter().for_each(|v| w.u8(*v));
            n += 1;
        }
        w.buf[at..at + 4].copy_from_slice(&n.to_le_bytes());
        let painted = || ids.iter().filter_map(|&id| Some((id, self.world.colour(id).filter(|&c| c != NO_COLOUR)?)));
        w.u32(painted().count() as u32);
        for (id, colour) in painted() {
            w.u32(id.0);
            w.u32(colour);
        }
    }

    fn planned(&self, surface: u16, cx: i32, cz: i32, w: &mut Writer) {
        let (on, area) = (SurfaceId(surface), TileRect { x0: cx * CHUNK, y0: cz * CHUNK, w: CHUNK, h: CHUNK });
        let ghosts = self.world.ghosts_in(on, area);
        w.u32(ghosts.len() as u32);
        for id in ghosts {
            let g = self.world.ghost(id).expect("listed ghosts exist");
            let proto = &self.world.protos().entities[g.info.proto.idx()];
            put_entity(w, &Static {
                id,
                proto: g.info.proto.0,
                pos: g.info.pos,
                size: proto.size(g.info.dir),
                dir: proto.stands(g.info.dir),
                quality: g.info.quality.0,
                shape: 0,
                off_grid: false,
            });
            let makes = self.world.carried(id).into_iter().flat_map(|c| &c.settings).find_map(|s| match s {
                Setting::Recipe { recipe, .. } => Some(*recipe),
                _ => None,
            });
            w.u16(g.item.0);
            w.u16(makes.unwrap_or(RecipeId::NONE).0);
            w.u8(g.info.force.0);
        }
        let marked = self.world.surface(on).map(|s| s.entities_in(cx, cz)).unwrap_or_default();
        let marked: Vec<_> = marked.into_iter().filter(|e| self.world.is_marked(*e)).collect();
        w.u32(marked.len() as u32);
        marked.iter().for_each(|e| w.u32(e.0));
    }

    fn entity(&self, id: u32) -> Option<Vec<u8>> {
        let (mut e, info) = self.stat(EntityId(id))?;
        // A carriage is where its train is, not where it last stood.
        if let Some(c) = self.world.carriage(EntityId(id)) {
            e.pos = c.pos;
        }
        Some(detail(&self.world, &e, info))
    }

    fn marks(&self, surface: u16, chunk: (i32, i32), from: u32, out: &mut Marks) -> Option<u32> {
        marks::read(&self.world, SurfaceId(surface), chunk, from, out)
    }

    fn marks_of(&self, ids: &[u32], from: u32, out: &mut Marks) -> Option<u32> {
        marks::read_these(&self.world, ids, from, out)
    }

    fn copying(&self, from: u32, to: u32) -> Option<bool> {
        self.world.copies(EntityId(from), EntityId(to))
    }
    fn wiring(&self, kind: u8, from: u32, to: u32) -> Option<Vec<u8>> {
        let (w, from, to) = (&self.world, EntityId(from), EntityId(to));
        w.entities().info(to)?;
        let wire = match kind {
            WIRE_RED => Some(tp_circuit::Wire::Red),
            WIRE_GREEN => Some(tp_circuit::Wire::Green),
            _ => None,
        };
        let mut out = Writer::default();
        let span = w.wire_span(from, wire);
        out.i32(span.to_poles);
        out.i32(span.to_rest);
        let places = w.wire_places(to, wire);
        out.u32(places.len() as u32);
        for p in places {
            out.u8(p.side);
            for side in 0..2 {
                out.u8(match w.wire_between((from, side), (to, p.side), wire) {
                    Between::No => WIRING_NO,
                    Between::TooFar => WIRING_FAR,
                    Between::Free => WIRING_FREE,
                    Between::Wired => WIRING_THERE,
                });
            }
            out.u8(0);
            [p.at.x, p.at.y, p.size.x, p.size.y].iter().for_each(|v| out.i32(*v));
        }
        Some(out.buf)
    }

    fn player_force(&self, player: u16) -> u8 {
        self.world.player_force(PlayerId(player)).0
    }

    fn seen(&self, force: u8, surface: u16) -> Vec<u8> {
        let mut out = Writer::default();
        for ((x, z), rows) in self.world.seen().of(ForceId(force), SurfaceId(surface)) {
            out.i32(x);
            out.i32(z);
            rows.iter().for_each(|r| out.u32(*r));
        }
        out.buf
    }

    fn table(&self, kind: u32) -> Option<Vec<u8>> {
        let p = self.world.protos();
        Some(match kind {
            TABLE_TILES => table(rows(&p.tiles), |w, name, t| {
                w.u8(ground(t.ground));
                w.u64(t.mask);
                let f = p.tile(name).and_then(|t| p.extra.floors.made.get(&t));
                w.u16(f.map_or(NO_ITEM, |f| f.item.0));
                w.u8(f.is_some_and(|f| f.ground) as u8);
                w.u16(f.map_or(u16::MAX, |f| f.next.0));
            }),
            TABLE_ITEMS => table(rows(&p.items), |w, name, i| {
                w.u32(i.stack_size);
                w.u16(i.places.0);
                w.u8(if i.fuel_value > 0 { IF_FUEL } else { 0 } | if i.is_module { IF_MODULE } else { 0 });
                let lays = p.item(name).and_then(|i| Some((i, p.extra.floors.lays.get(&i)?)));
                w.u16(lays.map_or(u16::MAX, |l| l.1.tile.0));
                let on = |&t: &TileId| lays.is_some_and(|l| p.extra.floors.bears(l.0, t));
                let on: Vec<_> = (0..p.tiles.len() as u16).map(TileId).filter(on).collect();
                let space = lays.is_some_and(|l| l.1.space);
                w.u16(on.len() as u16 + space as u16);
                on.iter().for_each(|t| w.u16(t.0));
                if space {
                    w.u16(u16::MAX);
                }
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
                w.u8(flags(&e.data) | if faces(e) { PF_FACES } else { 0 } | if e.stands(Dir::E) == Dir::E { PF_TURNS } else { 0 }
                    | if World::is_wired(&e.data) { PF_WIRED } else { 0 });
                w.u8(p.entity(name).map_or(Class::of(&e.data), |i| p.class_of(i)) as u8);
                w.u16(modules);
                w.u64(categories);
                w.u8(match e.data {
                    EntityData::Belt { kind, .. } => kind,
                    EntityData::Drill { radius, .. } => {
                        let c = e.w as i32 * FX / 2;
                        ((c + radius - 1).div_euclid(FX) - (c - radius).div_euclid(FX) + 1).clamp(0, 255) as u8
                    }
                    EntityData::Pump { .. } if p.entity(name).is_some_and(|i| p.draws_from_ground(i)) => PUMP_GROUND,
                    EntityData::Track { kind, .. } => kind,
                    EntityData::Robot { .. } => LET_GO,
                    _ => 0,
                });
                w.u16(if let EntityData::Inserter { filter_slots, .. } = e.data { filter_slots } else { 0 });
                w.u64(e.mask);
                w.u16(if let EntityData::Belt { speed, .. } = e.data { speed.min(u16::MAX.into()) as u16 } else { 0 });
                w.u8(e.points().map_or(0xFF, |d| d.0));
                w.u16(e.group);
                w.u8(e.turns_over());
                let (item, count) = e.mined.first().map_or((ItemId::NONE, 0), |m| (m.item, m.min));
                w.u16(item.0);
                w.u16(count.min(u16::MAX.into()) as u16);
                let (from, to) = if let EntityData::Inserter { pickup, drop, .. } = e.data { (pickup, drop) } else { Default::default() };
                for v in [from.x, from.y, to.x, to.y] {
                    w.u16(v.clamp(i16::MIN.into(), i16::MAX.into()) as i16 as u16);
                }
                let (under, way) = under(e);
                w.u8(under);
                w.u8(way.0);
                let areas = areas(p, e);
                w.u8(areas.len() as u8);
                for (kind, reach, least) in areas {
                    w.u8(kind);
                    w.u32(reach);
                    w.u32(least);
                }
            }),
            TABLE_SURFACES => {
                let row = |i| {
                    let (name, at) = self.world.surface_info(SurfaceId(i as u16)).expect("counted");
                    let day = self.world.day(SurfaceId(i as u16)).expect("counted");
                    (if name.is_empty() { format!("surface-{i}") } else { name.into() }, at, day)
                };
                let rows: Vec<(String, Pos, Day)> = (0..self.surfaces()).map(row).collect();
                table(rows.iter().map(|r| (r.0.as_str(), (r.1, r.2))), |w, _, (spawn, day)| {
                    let (x, z) = spawn.tile();
                    w.i32(x);
                    w.i32(z);
                    w.u32(day.phase);
                    w.u32(day.length);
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
                w.u32(r.normal);
            }),
            TABLE_TECHS => table(rows(&p.techs), |w, _, t| {
                w.u32(t.max_level);
                w.u32(whole(t.time * TICKS_PER_SECOND as f64));
                w.u8(u8::try_from(t.packs.len()).expect("technology with over 255 packs"));
                for (item, n) in &t.packs {
                    w.u16(item.0);
                    w.u32(*n);
                }
                w.u32(t.first_level);
                w.u16(t.needs.len() as u16);
                t.needs.iter().for_each(|n| w.u16(n.0));
                trigger(w, &t.trigger);
            }),
            TABLE_SIGNALS => {
                use tp_sim::signals::SignalKind as K;
                let named = |(k, i): (K, u16)| {
                    let i = i as usize;
                    (match k {
                        K::Virtual => p.signals.virtuals.name(i),
                        K::Item => p.items.name(i),
                        K::Fluid => p.fluids.name(i),
                        K::Recipe => p.recipes.name(i),
                        K::Entity => p.entities.name(i),
                        K::Location => p.locations.name(i),
                        K::Chunk => p.asteroid_chunks.name(i),
                        K::Quality => p.qualities.name(i),
                    }, (k, i))
                };
                let all: Vec<_> = p.signals.bases().iter().map(|b| named(*b)).collect();
                table(all.into_iter(), |w, _, (k, i)| {
                    let v = if k == K::Virtual { p.signals.virtuals[i] } else { Default::default() };
                    w.u8(k as u8);
                    w.u16(i as u16);
                    w.u8(v.special);
                    w.u32(if v.is_colour { v.colour } else { u32::MAX });
                })
            }
            TABLE_PLACES => table(p.signals.places.iter().map(|at| (p.signals.groups.get(at.group as usize).map_or("", |g| g), at)), |w, _, at| {
                w.u8(at.kind);
                w.u16(at.index);
                w.u16(at.group);
                w.u16(at.row);
            }),
            TABLE_SHOTS => table(p.combat.shots.iter().map(|s| ("", s.look)), |w, _, look| w.u8(look)),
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

    fn tell(&self, question: &str) -> Result<Telling, String> {
        let told = self.world.tell(self.world.read_question(question)?);
        let protos = self.world.protos().clone();
        Ok(Box::new(move || told.json(&protos)))
    }
    fn stage_times(&self) -> StageTimes {
        self.world.stage_times().clone()
    }

    fn checksum(&self) -> u64 {
        self.world.checksum()
    }

    fn copy(&self, undrained: &[Event]) -> SaveCopy {
        let copy = self.world.copy(undrained);
        Box::new(move |f| copy.write(f))
    }
}
