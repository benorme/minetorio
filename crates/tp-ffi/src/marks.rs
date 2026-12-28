//! What the Alt view shows of a chunk (`tp_query_marks`). A tick waits for a
//! reader, so a long chunk is read in several goes, and nothing is done under
//! the lock but copying.

use crate::layout::*;
use tp_base::*;
use tp_circuit::{Operand, Params, Selector, SignalId};
use tp_sim::control::DeviceSettings;
use tp_sim::proto::EntityData;
use tp_sim::surface::TileRect;
use tp_sim::*;

/// What one go may cost. A tile is one, a slot one, an entity [`ENTITY_COST`].
const BUDGET: u32 = 2500;
const ENTITY_COST: u32 = 12;
/// The ordinary one, or any.
const NO_QUALITY: QualityId = QualityId::NONE;
/// Icons of a chest, a wagon or what asks for things.
const FEW: usize = 4;
/// Kinds a chest is searched for; the rest of a very mixed one is left out.
const KINDS: usize = 12;
const TILES: u32 = (CHUNK * CHUNK) as u32;

pub struct Marks {
    out: Writer,
    text: Writer,
    n: u32,
    spent: u32,
}

impl Marks {
    pub fn new() -> Marks {
        // Enough for most chunks, so that nothing grows under the lock.
        let mut out = Writer { buf: Vec::with_capacity(64 << 10) };
        out.buf.resize(MARKS_HEADER, 0);
        Marks { out, text: Writer { buf: Vec::with_capacity(4 << 10) }, n: 0, spent: 0 }
    }

    pub fn done(mut self) -> Vec<u8> {
        self.out.buf[8..12].copy_from_slice(&self.n.to_le_bytes());
        let text = self.out.buf.len() as u32;
        self.out.buf[12..16].copy_from_slice(&text.to_le_bytes());
        self.out.buf.append(&mut self.text.buf);
        let mut sum = Hasher64::default();
        sum.bytes(&self.out.buf[8..]);
        self.out.buf[..8].copy_from_slice(&sum.finish().to_le_bytes());
        self.out.buf
    }

    fn mark(&mut self, place: u8, kind: u8, id: u32, quality: QualityId, flags: u8) {
        [place, kind, quality.0, flags].iter().for_each(|v| self.out.u8(*v));
        self.out.u32(id);
    }
    fn plain(&mut self, place: u8, kind: u8, id: u32) {
        self.mark(place, kind, id, NO_QUALITY, 0);
    }
    fn item(&mut self, place: u8, item: ItemId, quality: QualityId) {
        self.mark(place, MARK_ITEM, item.0 as u32, quality, 0);
    }
    fn signal(&mut self, place: u8, s: SignalId) {
        if s.is_some() {
            self.plain(place, MARK_SIGNAL, s.0);
        }
    }
    fn operand(&mut self, place: u8, o: &Operand) {
        match o.signal.is_some() {
            true => self.signal(place, o.signal),
            false => self.plain(place, MARK_NUMBER, o.constant as u32),
        }
    }
    fn says(&mut self, place: u8, text: &str) {
        if !text.is_empty() {
            self.plain(place, MARK_TEXT, self.text.buf.len() as u32);
            let mut n = text.len().min(MARK_LETTERS as usize);
            while !text.is_char_boundary(n) {
                n -= 1;
            }
            self.text.u16(n as u16);
            self.text.buf.extend_from_slice(&text.as_bytes()[..n]);
        }
    }

    /// Of what lies in `slots`, the kinds there is most of, in the order of
    /// their ids, so that they do not change places as the numbers do.
    fn most(&mut self, place: u8, slots: &[tp_sim::inventory::Slot]) {
        self.spent += slots.len() as u32;
        let mut kinds = [(0u64, ItemId::NONE, NO_QUALITY); KINDS];
        let mut n = 0;
        for s in slots.iter().filter(|s| s.count > 0) {
            match kinds[..n].iter_mut().find(|k| (k.1, k.2) == (s.item, s.quality)) {
                Some(k) => k.0 += s.count as u64,
                None if n < KINDS => {
                    kinds[n] = (s.count as u64, s.item, s.quality);
                    n += 1;
                }
                None => {}
            }
        }
        let kinds = &mut kinds[..n];
        kinds.sort_unstable_by_key(|k| (std::cmp::Reverse(k.0), k.1, k.2));
        let few = &mut kinds[..n.min(FEW)];
        few.sort_unstable_by_key(|k| (k.1, k.2));
        few.iter().for_each(|k| self.item(place, k.1, k.2));
    }

    /// The first few different ones of a list.
    fn few(&mut self, place: u8, all: impl Iterator<Item = (ItemId, QualityId)>) {
        let mut seen = [(ItemId::NONE, NO_QUALITY); FEW];
        let mut n = 0;
        for k in all.take(64).filter(|k| k.0.is_some()) {
            if n < FEW && !seen[..n].contains(&k) {
                seen[n] = k;
                n += 1;
                self.item(place, k.0, k.1);
            }
        }
    }
}

/// Go on from `from`; the next go starts at what it returns.
pub fn read(w: &World, surface: SurfaceId, c: (i32, i32), from: u32, m: &mut Marks) -> Option<u32> {
    let chunk = w.surface(surface)?.chunk(c.0, c.1)?;
    m.spent = 0;
    let mut at = from;
    while at < TILES {
        let (i, id) = (at as usize, chunk.cover[at as usize]);
        at += 1;
        m.spent += 1;
        // Only at the first tile it has in this chunk.
        let (left, above) = (i % CHUNK as usize > 0, i >= CHUNK as usize);
        let seen = left && chunk.cover[i - 1] == id || above && chunk.cover[i - CHUNK as usize] == id;
        if id.is_some() && !seen {
            entity(w, id, (!left || !above).then_some(c), m);
            if m.spent > BUDGET {
                return Some(at);
            }
        }
    }
    while let Some(&id) = chunk.overlay.get((at - TILES) as usize) {
        at += 1;
        m.spent += 1;
        if m.spent > BUDGET {
            return Some(at - 1);
        }
        entity(w, id, Some(c), m);
    }
    None
}

/// The same for entities by number: the carriages, which the caller draws and
/// so knows better where they are.
pub fn read_these(w: &World, ids: &[u32], from: u32, m: &mut Marks) -> Option<u32> {
    m.spent = 0;
    for (i, &id) in ids.iter().enumerate().skip(from as usize) {
        if m.spent > BUDGET {
            return Some(i as u32);
        }
        if let Some((class, _)) = w.entities().locate(EntityId(id)) {
            put(w, EntityId(id), class, m);
        }
    }
    None
}

/// With `only`, if its north-west corner lies in that chunk.
fn entity(w: &World, id: EntityId, only: Option<(i32, i32)>, m: &mut Marks) {
    let Some((class, _)) = w.entities().locate(id) else { return };
    use Class::*;
    if matches!(class, Inert | Pole | Source | Track | Stock | RailSignal | Wall | Gate | Tree | Nest | Radar | Roboport) {
        return;
    }
    let elsewhere = |c: (i32, i32)| {
        let (x, y) = w.corner_of(id);
        (x.div_euclid(CHUNK), y.div_euclid(CHUNK)) != c
    };
    if !only.is_some_and(elsewhere) {
        put(w, id, class, m);
    }
}

fn put(w: &World, id: EntityId, class: Class, m: &mut Marks) {
    m.spent += ENTITY_COST;
    let info = w.entities().info(id).expect("located");
    let proto = &w.protos().entities[info.proto.idx()];
    let at = m.out.buf.len();
    m.out.u32(id.0);
    // The middle of its footprint, as `tp_query_chunk` has it.
    let r = TileRect::footprint(info.pos, proto.size(info.dir));
    m.out.i32(r.x0 * FX + r.w * FX / 2);
    m.out.i32(r.y0 * FX + r.h * FX / 2);
    m.out.u16(info.proto.0);
    m.out.u8(info.dir.0);
    m.out.u8(info.quality.0);
    m.out.u32(0);
    marks(w, id, info, class, &proto.data, m);
    let n = (m.out.buf.len() - at - MARKED) / MARK;
    if n == 0 {
        return m.out.buf.truncate(at);
    }
    m.out.buf[at + MARKED - 4..at + MARKED].copy_from_slice(&(n as u32).to_le_bytes());
    m.n += 1;
}

fn marks(w: &World, id: EntityId, info: &EntityInfo, class: Class, data: &EntityData, m: &mut Marks) {
    match class {
        Class::Chest => chest(w, id, m),
        Class::Crafter => {
            if let Some(v) = w.crafter_view(id).filter(|v| v.recipe.is_some()) {
                m.mark(MARK_MAKES, MARK_RECIPE, v.recipe.0 as u32, v.quality, 0);
            }
        }
        Class::Belt => match (data, w.splitter_config(id)) {
            (EntityData::Belt { kind: BELT_UNDERGROUND, .. }, _) => {
                let way = if w.shape_code(id) == SHAPE_EXIT { MARK_WAY_OUT } else { MARK_WAY_IN };
                m.plain(way, MARK_ARROW, 0);
            }
            (_, Some(s)) => {
                if let Some((item, _)) = s.filter {
                    m.plain(MARK_FILTER, MARK_ITEM, item);
                }
                if let Some(side) = s.in_prio {
                    m.plain(MARK_SIDE_IN, MARK_ARROW, side as u32);
                }
                if let Some(side) = s.out_prio {
                    m.plain(MARK_SIDE_OUT, MARK_ARROW, side as u32);
                }
            }
            _ => {}
        },
        Class::Loader => {
            let way = if w.shape_code(id) == SHAPE_EXIT { MARK_WAY_OUT } else { MARK_WAY_IN };
            m.plain(way, MARK_ARROW, 0);
        }
        Class::Inserter => {
            m.plain(MARK_CARRIES, MARK_ARROW, 0);
            if let EntityData::Inserter { filter_slots, .. } = data {
                let leave = w.arm_settings(id).is_some_and(|s| s.1);
                for item in (0..*filter_slots).map(|i| w.filter(id, ROLE_MAIN, i)).filter(|i| i.is_some()) {
                    m.mark(MARK_FILTER, MARK_ITEM, item.0 as u32, NO_QUALITY, if leave { MARK_LEAVE } else { 0 });
                }
            }
        }
        Class::Drill => {
            if let Some(v) = w.drill_view(id).filter(|v| v.ore.is_some()) {
                m.plain(MARK_MAKES, MARK_RESOURCE, v.ore.0 as u32);
            }
        }
        Class::Device => device(w, id, m),
        Class::Pipe => {
            let proto = &w.protos().entities[info.proto.idx()];
            let sunk = || proto.fluid_boxes.iter().any(|b| b.ports.iter().any(|p| p.underground > 0));
            if !proto.fluid_boxes.is_empty() && (proto.w > 1 || proto.h > 1 || sunk()) {
                holds_fluid(w, id, m);
            }
        }
        Class::Pump => {
            if let Some(f) = w.pump_filter(id).filter(|f| f.is_some()) {
                m.plain(MARK_FILTER, MARK_FLUID, f.0 as u32);
            }
        }
        Class::TrainStop => {
            if let Some(s) = w.stop_view(id) {
                m.says(MARK_SAYS, s.name);
            }
        }
        Class::Stock => {
            if let Some((fluid, _)) = w.wagon_fluid(id).filter(|f| f.0.is_some() && f.1 > 0) {
                m.plain(MARK_HOLDS, MARK_FLUID, fluid.0 as u32);
            }
            if let Some(slots) = w.slots(id, ROLE_MAIN) {
                let at = m.out.buf.len();
                m.most(MARK_HOLDS, slots);
                if m.out.buf.len() == at {
                    let filters = w.inventory_settings(id, ROLE_MAIN).map_or(&[][..], |s| s.1);
                    m.few(MARK_FILTER, filters.iter().map(|i| (*i, NO_QUALITY)));
                }
            }
        }
        Class::Turret => match w.slots(id, ROLE_AMMO) {
            Some(slots) => {
                if let Some(s) = slots.iter().find(|s| s.count > 0) {
                    m.item(MARK_AMMO, s.item, s.quality);
                }
            }
            None => {
                if let Some(f) = (0..w.fluid_boxes(id)).find_map(|b| w.fluid_view(id, b)).filter(|f| f.fluid.is_some()) {
                    m.plain(MARK_AMMO, MARK_FLUID, f.fluid.0 as u32);
                }
            }
        },
        Class::Collector => {
            let kinds = w.collector_view(id).map_or(u64::MAX, |v| v.kinds);
            if kinds != u64::MAX {
                let all = w.protos().space.asteroids.iter().enumerate();
                let mine = all.filter(|(i, a)| *i < 64 && kinds >> i & 1 != 0 && a.chunk.is_some());
                mine.take(FEW).for_each(|(_, a)| m.plain(MARK_FILTER, MARK_CHUNK, a.chunk.0 as u32));
            }
        }
        _ => {}
    }
    if !matches!(class, Class::Pipe | Class::Pump) {
        joints(w, id, class, m);
    }
    for s in w.slots(id, ROLE_MODULES).unwrap_or(&[]).iter().filter(|s| s.count > 0) {
        m.item(MARK_MODULE, s.item, s.quality);
    }
}

/// Those its recipe has no use for are shut, and a drill's are of no use where
/// no ore needs a fluid.
fn joints(w: &World, id: EntityId, class: Class, m: &mut Marks) {
    let corner = w.corner_of(id);
    w.openings(id, |b, tile, dir, takes, gives| {
        let Some(v) = w.fluid_view(id, b) else { return };
        let fluid = if v.filter.is_some() { v.filter } else { v.fluid };
        if fluid.is_none() && class == Class::Drill {
            return;
        }
        let at = (tile.0 - corner.0) as u32 & 15 | ((tile.1 - corner.1) as u32 & 15) << 4 | (dir.0 as u32 / 4) << 8;
        let does = if takes { MARK_TAKES } else { 0 } | if gives { MARK_GIVES } else { 0 };
        m.mark(MARK_JOINT, MARK_FLUID, fluid.0 as u32 | at << 16, NO_QUALITY, does);
        m.spent += 1;
    });
}

fn chest(w: &World, id: EntityId, m: &mut Marks) {
    if let Some(c) = w.logistic_chest(id) {
        let asked = c.sections.iter().filter(|s| s.active).flat_map(|s| &s.filters);
        let at = m.out.buf.len();
        m.few(MARK_ASKS, asked.map(|f| (f.item, f.quality)));
        if c.filter.0.is_some() {
            m.item(MARK_FILTER, c.filter.0, c.filter.1);
        }
        if m.out.buf.len() > at {
            return;
        }
    }
    m.most(MARK_HOLDS, w.slots(id, ROLE_MAIN).unwrap_or(&[]));
}

fn holds_fluid(w: &World, id: EntityId, m: &mut Marks) {
    if let Some(f) = w.fluid_view(id, 0).filter(|f| f.fluid.is_some() && f.total > 0) {
        m.plain(MARK_HOLDS, MARK_FLUID, f.fluid.0 as u32);
    }
}

fn device(w: &World, id: EntityId, m: &mut Marks) {
    let sign = |m: &mut Marks, of: u8, k: u8| m.plain(MARK_SIGN, MARK_SYMBOL, (of + k) as u32);
    match w.combinator(id) {
        Some(Params::Constant { enabled, sections }) => {
            let on = sections.iter().filter(|s| s.active).flat_map(|s| &s.values).take(FEW);
            let flags = if *enabled { 0 } else { MARK_LEAVE };
            on.for_each(|v| m.mark(MARK_HOLDS, MARK_SIGNAL, v.0 .0, NO_QUALITY, flags));
        }
        Some(Params::Arithmetic { first, op, second, output }) => {
            m.operand(MARK_FIRST, first);
            sign(m, SIGN_OP, *op as u8);
            m.operand(MARK_SECOND, second);
            m.signal(MARK_RESULT, *output);
        }
        Some(Params::Decider { conditions, outputs, .. }) => {
            if let Some(c) = conditions.first() {
                m.operand(MARK_FIRST, &c.test.first);
                sign(m, SIGN_CMP, c.test.cmp as u8);
                m.operand(MARK_SECOND, &c.test.second);
            }
            outputs.iter().take(2).for_each(|o| m.signal(MARK_RESULT, o.signal));
        }
        Some(Params::Selector(s)) => {
            let mode = match s {
                Selector::Select { max: true, .. } => 0,
                Selector::Select { .. } => 1,
                Selector::Count { .. } => 2,
                Selector::Random { .. } => 3,
                Selector::StackSize => 4,
                Selector::RocketCapacity => 5,
                Selector::QualityFilter { .. } | Selector::QualityTransfer { .. } | Selector::QualitySelect { .. } => 6,
                Selector::Time { .. } => 7,
            };
            sign(m, SIGN_SELECT, mode);
            if let Selector::Count { output } = s {
                m.signal(MARK_RESULT, *output);
            }
        }
        None => match w.device_settings(id) {
            Some(DeviceSettings::Speaker { icon, .. }) => m.signal(MARK_MAKES, *icon),
            Some(DeviceSettings::Switch { .. }) => sign(m, SIGN_SWITCH, w.switch_closed(id).unwrap_or(false) as u8),
            Some(DeviceSettings::Panel { always_show, messages, .. }) => {
                let shown = w.panel_message(id).or(messages.first().filter(|p| p.when.first.signal.is_none()));
                if let Some(p) = shown {
                    m.signal(MARK_MAKES, p.icon);
                    if *always_show {
                        m.says(MARK_SAYS, &p.text);
                    }
                }
            }
            _ => {}
        },
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;
    use tp_sim::action::{role, ActionKind, ANY_SLOT};
    use tp_sim::testing;

    type Seen = (u32, Vec<(u8, u8, u8, u8, u32)>);

    /// Whether anything changed is told by the sum alone, so all else is in it.
    fn parse(b: &[u8]) -> (Vec<Seen>, usize) {
        let u32_at = |o: usize| u32::from_le_bytes(b[o..o + 4].try_into().unwrap());
        let (mut o, text) = (MARKS_HEADER, u32_at(12) as usize);
        let mut all = vec![];
        for _ in 0..u32_at(8) {
            let n = u32_at(o + 16) as usize;
            let marks = (0..n).map(|k| o + MARKED + k * MARK);
            all.push((u32_at(o), marks.map(|m| (b[m], b[m + 1], b[m + 2], b[m + 3], u32_at(m + 4))).collect()));
            o += MARKED + n * MARK;
        }
        assert_eq!(o, text);
        (all, text)
    }

    /// Every go of a chunk with the time it took.
    fn whole(w: &World, s: SurfaceId, c: (i32, i32)) -> (Vec<u8>, Vec<u32>) {
        let (mut m, mut from, mut times) = (Marks::new(), Some(0), vec![]);
        while let Some(at) = from {
            let start = Instant::now();
            from = read(w, s, c, at, &mut m);
            times.push(start.elapsed().as_nanos() as u32);
        }
        (m.done(), times)
    }

    #[test]
    fn a_machine_shows_its_recipe_and_a_chest_what_is_in_it() {
        let p = testing::protos();
        let mut w = World::new(p.clone().into(), 1);
        let act = |w: &mut World, seq: u32, kind| w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind }).unwrap();
        let place = |name: &str, x: i32, y: i32| {
            let e = &p.entities[p.entity(name).unwrap().idx()];
            let pos = Pos::new(x * FX + e.w as i32 * FX / 2, y * FX + e.h as i32 * FX / 2);
            ActionKind::Build { surface: SurfaceId(0), proto: p.entity(name).unwrap(), pos, dir: Dir::N, quality: testing::PLAIN, force: ForceId(0) }
        };
        let tiles = |cx| ActionKind::SetTiles { surface: SurfaceId(0), cx, cy: 0, tiles: vec![p.tile("turf").unwrap(); 1024] };
        if w.surface(SurfaceId(0)).is_none() {
            act(&mut w, 1, ActionKind::CreateSurface {});
        }
        let bench = p.recipe("press-ratchet").unwrap();
        act(&mut w, 2, tiles(0));
        act(&mut w, 3, tiles(1));
        // It lies in both chunks and is told of in the first only.
        act(&mut w, 4, place("bench-mid", 30, 4));
        act(&mut w, 5, place("crate", 1, 1));
        w.tick();
        act(&mut w, 6, ActionKind::SetRecipe { entity: EntityId(0), recipe: bench, quality: testing::PLAIN });
        w.tick();
        let (before, _) = whole(&w, SurfaceId(0), (0, 0));
        assert_eq!(parse(&before).0, [(0, vec![(MARK_MAKES, MARK_RECIPE, testing::PLAIN.0, 0, bench.0 as u32)])]);
        assert_eq!(parse(&whole(&w, SurfaceId(0), (1, 0)).0).0, []);
        assert_eq!(parse(&whole(&w, SurfaceId(0), (9, 9)).0).0, []);
        let item = p.item("ratchet").unwrap();
        let stack = ItemStack { item, quality: testing::PLAIN, count: 5 };
        act(&mut w, 7, ActionKind::PutStack { entity: EntityId(1), role: role::MAIN, slot: ANY_SLOT, stack });
        w.tick();
        let (after, _) = whole(&w, SurfaceId(0), (0, 0));
        assert_ne!(before[..8], after[..8]);
        assert_eq!(parse(&after).0[0], (1, vec![(MARK_HOLDS, MARK_ITEM, testing::PLAIN.0, 0, item.0 as u32)]));
        // More of the same is the same picture.
        act(&mut w, 8, ActionKind::PutStack { entity: EntityId(1), role: role::MAIN, slot: ANY_SLOT, stack });
        w.tick();
        assert_eq!(after, whole(&w, SurfaceId(0), (0, 0)).0);
    }

    #[test]
    fn joints_turn_with_their_machine_and_are_shut_without_a_fluid() {
        use tp_sim::testing_fluids::{self as fluids, GRUEL, ICHOR};
        let mut d = testing::Driver::new(fluids::protos());
        d.build_dir("bench-wet", 2, 2, Dir::N);
        d.build_dir("bench-wet", 8, 2, Dir::E);
        d.build("bench-wet", 14, 2);
        d.build("scalder", 2, 8);
        d.run(1);
        let (north, east, dry) = (d.at(2, 2), d.at(8, 2), d.at(14, 2));
        d.recipe(north, "t-stew");
        d.recipe(east, "t-stew");
        d.recipe(dry, "press-ratchet");
        d.run(1);
        let all = parse(&whole(&d.world, SurfaceId(0), (0, 0)).0).0;
        let joints = |id: EntityId| {
            let of = all.iter().find(|e| e.0 == id.0).unwrap();
            of.1.iter().filter(|m| m.0 == MARK_JOINT).map(|m| (m.3, m.4)).collect::<Vec<_>>()
        };
        let at = |f: FluidId, x: u32, y: u32, way: u32| f.0 as u32 | x << 16 | y << 20 | way << 24;
        assert_eq!(joints(north), [(MARK_TAKES, at(GRUEL, 0, 0, 0)), (MARK_GIVES, at(ICHOR, 0, 2, 2))]);
        assert_eq!(joints(east), [(MARK_TAKES, at(GRUEL, 2, 0, 1)), (MARK_GIVES, at(ICHOR, 0, 0, 3))]);
        assert_eq!(joints(dry), []);
        assert!(!joints(d.at(2, 8)).is_empty());
    }

    /// How long a tick may have to wait for one go, over every chunk of a real
    /// world: `TP_WORLD=<file.tps>`, with `--nocapture` for the numbers.
    #[test]
    fn no_go_takes_long() {
        let Some(file) = std::env::var_os("TP_WORLD") else { return eprintln!("skipped: no TP_WORLD") };
        let mut w = World::load(&std::fs::read(file).unwrap()).unwrap();
        (0..120).for_each(|_| w.tick());
        // The best of a few, chunk by chunk: the machine has other things to do.
        let (mut gos, mut chunks, mut marked) = (Vec::<u32>::new(), vec![], 0);
        for s in (0..).map(SurfaceId).take_while(|s| w.surface(*s).is_some()) {
            for c in w.surface(s).unwrap().chunk_coords() {
                let (bytes, mut times) = whole(&w, s, c);
                for _ in 0..4 {
                    let again = whole(&w, s, c).1;
                    times.iter_mut().zip(again).for_each(|(t, a)| *t = a.min(*t));
                }
                let n = parse(&bytes).0.len();
                marked += n;
                gos.extend(&times);
                chunks.push((times.iter().sum::<u32>(), times.len(), n, bytes.len(), s.0, c));
            }
        }
        gos.sort_unstable();
        chunks.sort_unstable();
        let at = |share: f64| gos[((gos.len() - 1) as f64 * share) as usize] as f64 / 1e3;
        eprintln!("{} chunks, {marked} entities with marks, {} goes", chunks.len(), gos.len());
        eprintln!("one go: half under {:.1} us, 99 % under {:.1}, 99.9 % under {:.1}, longest {:.1}", at(0.5), at(0.99), at(0.999), at(1.0));
        chunks.iter().rev().take(5).for_each(|c| eprintln!("{} ns in {} goes, {} entities, {} bytes, surface {} chunk {:?}", c.0, c.1, c.2, c.3, c.4, c.5));
    }
}
