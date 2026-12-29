use super::*;
use crate::older_tests as older;
use std::path::{Path, PathBuf};
use std::ptr::null_mut;
use std::sync::atomic::AtomicBool;
use std::sync::Arc;
use std::time::Duration;
use crate::backend::ViewParams;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::testing::protos;
use tp_sim::{ActionKind, ArmState, Class, CrafterState, Day, DrillState, LabState, Reject, ResourceId, StageTimes, TechId, World};

// --- driving the C functions ----------------------------------------------------

/// A world behind the ABI, freed on drop.
struct W(*mut c_void);
// SAFETY: the ABI is what is under test; the tests keep to its thread rules.
unsafe impl Sync for W {}
unsafe impl Send for W {}

impl Drop for W {
    fn drop(&mut self) {
        unsafe { tp_world_free(self.0) }
    }
}

type Opener = unsafe extern "C" fn(*const u8, u32, *mut *mut c_void) -> i32;

fn open_with(f: Opener, path: &str) -> Result<W, i32> {
    let mut w = null_mut();
    match unsafe { f(path.as_ptr(), path.len() as u32, &mut w) } {
        OK => Ok(W(w)),
        e => Err(e),
    }
}

fn demo() -> W {
    open_with(tp_world_from_bundle, "demo").unwrap()
}

fn last_error() -> String {
    let mut b = vec![0; 4096];
    let n = unsafe { tp_last_error(b.as_mut_ptr(), b.len() as u32) };
    b.truncate(n as usize);
    String::from_utf8(b).unwrap()
}

struct Temp(PathBuf);
impl Temp {
    fn new(name: &str) -> Temp {
        Temp(std::env::temp_dir().join(format!("tp-ffi-{}-{name}", std::process::id())))
    }
    fn str(&self) -> &str {
        self.0.to_str().unwrap()
    }
}
impl Drop for Temp {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

/// A real world with one empty surface, opened from a plain `World::save`.
fn bare(name: &str, free_power: bool) -> W {
    let mut w = tp_sim::testing::builder(Arc::new(protos()), 7).finish();
    w.push_action(Action { tick: 0, player: PlayerId(0), seq: 0, kind: ActionKind::CreateSurface {} }).unwrap();
    w.tick();
    if free_power {
        tp_sim::testing::free_power(&mut w, SurfaceId(0));
    }
    let file = Temp::new(name);
    std::fs::write(&file.0, w.save()).unwrap();
    open_with(tp_world_load, file.str()).unwrap()
}

/// On which electric machines need no grid.
fn real(name: &str) -> W {
    bare(name, true)
}

impl W {
    fn tick(&self) {
        assert_eq!(unsafe { tp_tick(self.0) }, OK);
    }
    fn sum(&self) -> u64 {
        unsafe { tp_checksum(self.0) }
    }
    fn push_raw(&self, b: &[u8]) -> i32 {
        unsafe { tp_action_push(self.0, b.as_ptr(), b.len() as u32) }
    }
    fn push(&self, tick: u64, player: u16, seq: u32, kind: ActionKind) {
        let mut w = Writer::default();
        Action { tick, player: PlayerId(player), seq, kind }.save(&mut w);
        assert_eq!(self.push_raw(&w.buf), OK);
    }
    fn save(&self, path: &str) -> i32 {
        let mut copy = null_mut();
        unsafe {
            let taken = tp_world_copy(self.0, &mut copy);
            let written = if taken < 0 { taken } else { tp_copy_write(copy, path.as_ptr(), path.len() as u32) };
            tp_copy_free(copy);
            written
        }
    }
    fn query(&self, f: impl Fn(*mut c_void, *mut u8, u32) -> i32) -> Result<Vec<u8>, i32> {
        let n = f(self.0, null_mut(), 0);
        if n < 0 {
            return Err(n);
        }
        let mut b = vec![0; n as usize];
        assert_eq!(f(self.0, b.as_mut_ptr(), n as u32), n);
        Ok(b)
    }
    fn chunk(&self, cx: i32, cz: i32) -> Result<Vec<u8>, i32> {
        self.query(|w, b, n| unsafe { tp_query_chunk(w, 0, cx, cz, b, n) })
    }
    fn chunk_into(&self, cx: i32, cz: i32, buf: &mut [u8]) -> i32 {
        unsafe { tp_query_chunk(self.0, 0, cx, cz, buf.as_mut_ptr(), buf.len() as u32) }
    }
    fn entity_into(&self, id: u32, buf: &mut [u8]) -> i32 {
        unsafe { tp_query_entity(self.0, id, buf.as_mut_ptr(), buf.len() as u32) }
    }
    fn entity(&self, id: u32) -> Result<Vec<u8>, i32> {
        self.query(|w, b, n| unsafe { tp_query_entity(w, id, b, n) })
    }
    fn table(&self, kind: u32) -> Vec<u8> {
        self.query(|w, b, n| unsafe { tp_proto_table(w, kind, b, n) }).unwrap()
    }
    fn events(&self) -> Vec<Event> {
        let mut b = vec![0; 1 << 16];
        let mut out = vec![];
        loop {
            let n = unsafe { tp_events_drain(self.0, b.as_mut_ptr(), b.len() as u32) };
            assert!(n >= 0);
            if n == 0 {
                return out;
            }
            let mut r = Reader::new(&b[..n as usize]);
            while !r.is_done() {
                out.push(Event::load(&mut r).unwrap());
            }
        }
    }
    fn view(&self, cx: i32, cz: i32, near: u16) -> i32 {
        unsafe { tp_view_set(self.0, 0, 0, cx, cz, near, near) }
    }
    /// The latest frame with its sections one after the other: tick and counts,
    /// then all items, arms and machines.
    fn frame(&self) -> Result<Vec<u8>, i32> {
        let f = self.raw_frame()?;
        let sections = sections(&f);
        let mut out = f[..FLAT_HEADER - 4].to_vec();
        out.extend_from_slice(&[0; 4]);
        (0..3).for_each(|k| sections.iter().for_each(|s| out.extend_from_slice(&s.records[k])));
        Ok(out)
    }
    fn raw_frame(&self) -> Result<Vec<u8>, i32> {
        let (mut p, mut n) = (std::ptr::null(), 0);
        match unsafe { tp_frame_acquire(self.0, 0, &mut p, &mut n) } {
            OK => Ok(unsafe { std::slice::from_raw_parts(p, n as usize) }.to_vec()),
            e => Err(e),
        }
    }
}

const FLAT_HEADER: usize = 24;

/// One entry of a frame's directory with the records behind it.
#[derive(Clone, PartialEq, Debug)]
struct Sec {
    chunk: (i32, i32),
    version: u32,
    versions: [u32; KINDS],
    flags: u32,
    records: [Vec<u8>; KINDS],
}

/// All of a frame that means anything: offsets and gaps do not.
fn sections(f: &[u8]) -> Vec<Sec> {
    let n = u32_at(f, 56) as usize;
    assert_eq!(u16_at(f, 70) as usize, KINDS);
    let sizes = sections::SIZE;
    let sec = |i: usize| {
        let e = FRAME_HEADER + i * SECTION;
        let part = |k: usize| {
            let (at, n) = (u32_at(f, e + 20 + k * 12) as usize, u32_at(f, e + 24 + k * 12) as usize);
            f[at..at + n * sizes[k]].to_vec()
        };
        Sec {
            chunk: (u32_at(f, e) as i32, u32_at(f, e + 4) as i32),
            version: u32_at(f, e + 8),
            flags: u32_at(f, e + 12),
            versions: std::array::from_fn(|k| u32_at(f, e + 16 + k * 12)),
            records: std::array::from_fn(part),
        }
    };
    let all: Vec<Sec> = (0..n).map(sec).collect();
    for (k, size) in sizes.into_iter().enumerate() {
        assert_eq!(all.iter().map(|s| s.records[k].len()).sum::<usize>(), u32_at(f, 8 + k * 4) as usize * size);
    }
    let tick = u64_at(f, 0) as u32;
    assert_eq!(all.iter().filter(|s| s.versions.contains(&tick)).count(), u32_at(f, 60) as usize);
    all
}

/// Hash of what a frame says, versions and flags included.
fn meaning(f: &[u8]) -> u64 {
    let mut h = Hasher64::default();
    h.bytes(&f[..FRAME_HEADER]);
    for s in sections(f) {
        [s.chunk.0, s.chunk.1].iter().for_each(|v| h.i32(*v));
        [s.version, s.flags].iter().chain(&s.versions).for_each(|v| h.u32(*v));
        s.records.iter().for_each(|r| h.bytes(r));
    }
    h.finish()
}

fn u16_at(b: &[u8], o: usize) -> u16 {
    u16::from_le_bytes(b[o..o + 2].try_into().unwrap())
}
fn u32_at(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes(b[o..o + 4].try_into().unwrap())
}
fn u64_at(b: &[u8], o: usize) -> u64 {
    u64::from_le_bytes(b[o..o + 8].try_into().unwrap())
}

fn build(proto: &str, tx: i32, ty: i32) -> ActionKind {
    build_dir(proto, tx, ty, Dir::N)
}
fn build_dir(proto: &str, tx: i32, ty: i32, dir: Dir) -> ActionKind {
    let p = protos();
    let id = p.entity(proto).unwrap();
    let (w, h) = p.entities[id.idx()].size(dir);
    let pos = Pos::new(tx * FX + w * FX / 2, ty * FX + h * FX / 2);
    ActionKind::Build { surface: SurfaceId(0), proto: id, pos, dir, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER }
}
fn tile(name: &str) -> TileId {
    protos().tile(name).unwrap()
}
fn put(id: u32, role: u8, item: &str, count: u32) -> ActionKind {
    let stack = ItemStack { item: protos().item(item).unwrap(), quality: tp_sim::testing::PLAIN, count };
    ActionKind::PutStack { entity: EntityId(id), role, slot: ANY_SLOT, stack }
}
fn recipe(id: u32, name: &str) -> ActionKind {
    ActionKind::SetRecipe { entity: EntityId(id), recipe: protos().recipe(name).unwrap(), quality: tp_sim::testing::PLAIN }
}

// --- one source of truth ----------------------------------------------------------

fn layout_constants() -> Vec<(&'static str, String)> {
    let lines = include_str!("layout.rs").lines().filter_map(|l| l.strip_prefix("pub const "));
    let parse = |l: &'static str| {
        let (name, value) = (l.split(':').next().unwrap(), l.split(" = ").nth(1).unwrap());
        (name, value.trim_end_matches(';').replace("u16::MAX", "65535"))
    };
    lines.map(parse).collect()
}

#[test]
fn header_matches_layout() {
    let header = include_str!("../include/throughput.h");
    for (name, value) in layout_constants() {
        let line = header.lines().find_map(|l| l.strip_prefix(&format!("#define TP_{name} ")));
        assert_eq!(line.map(|v| v.trim_matches(['(', ')'])), Some(value.as_str()), "TP_{name}");
    }
}

#[test]
fn java_matches_layout() {
    let java = include_str!("../../../mod/src/main/java/dev/throughput/nat/Layout.java");
    let ours: std::collections::BTreeMap<_, _> = layout_constants().into_iter().collect();
    let mut checked = 0;
    for l in java.lines().filter_map(|l| l.trim().strip_prefix("public static final ")) {
        let Some((name, value)) = l.split_once(' ').and_then(|(_, r)| r.trim_end_matches(';').split_once(" = ")) else {
            continue;
        };
        if let Some(want) = ours.get(name) {
            assert_eq!(value.replace("0xFFFF", "65535"), *want, "{name} in Layout.java");
            checked += 1;
        } else {
            assert!(["U16", "I32", "I64", "FX", "CHUNK"].contains(&name), "{name} is not in layout.rs");
        }
    }
    assert!(checked > 130);
    // The mod cannot read past an event it does not know, so it has to know all.
    for name in ours.keys().filter(|n| ["EV_", "CLASS_", "REJECT_"].iter().any(|p| n.starts_with(p))) {
        assert!(java.contains(&format!(" {name} = ")), "{name} is missing in Layout.java");
    }
}

#[test]
fn names_match_the_sim() {
    assert_eq!([ROLE_MAIN, ROLE_INPUT, ROLE_OUTPUT], [role::MAIN, role::INPUT, role::OUTPUT]);
    assert_eq!([ROLE_FUEL, ROLE_MODULES, ROLE_BURNT], [role::FUEL, role::MODULES, role::BURNT]);
    assert_eq!([ROLE_TRASH, ROLE_ROBOTS], [role::TRASH, role::ROBOTS]);
    assert_eq!([ROLE_AMMO, ROLE_CARGO], [role::AMMO, role::CARGO]); // combat, space
    assert_eq!(ANY_SLOT, tp_sim::action::ANY_SLOT);
    let rejects = [
        (REJECT_NO_ENTITY, Reject::NoSuchEntity),
        (REJECT_NO_SURFACE, Reject::NoSuchSurface),
        (REJECT_BAD_PROTO, Reject::BadPrototype),
        (REJECT_BLOCKED, Reject::Blocked),
        (REJECT_UNSUPPORTED, Reject::NotSupported),
        (REJECT_BAD_RECIPE, Reject::BadRecipe),
        (REJECT_FLUID_MIX, Reject::FluidMix),
        (REJECT_NO_TRACK, Reject::NoTrack),
        (REJECT_WRONG_FORCE, Reject::WrongForce),
        (REJECT_LOCKED, Reject::Locked),
        // --- space ---
        (REJECT_NO_PLATFORM, Reject::NoSuchPlatform),
        (REJECT_NOT_THERE, Reject::NotThere),
        (REJECT_NO_ROCKET, Reject::NoRocket),
        (REJECT_NO_FOUNDATION, Reject::NoFoundation),
    ];
    assert!(rejects.iter().all(|(a, b)| *a == *b as u8));
    let classes = [
        (CLASS_INERT, Class::Inert),
        (CLASS_CHEST, Class::Chest),
        (CLASS_CRAFTER, Class::Crafter),
        (CLASS_BELT, Class::Belt),
        (CLASS_LOADER, Class::Loader),
        (CLASS_INSERTER, Class::Inserter),
        (CLASS_DRILL, Class::Drill),
        (CLASS_LAB, Class::Lab),
        (CLASS_POLE, Class::Pole),
        (CLASS_SOURCE, Class::Source),
        (CLASS_DEVICE, Class::Device),
        (CLASS_PIPE, Class::Pipe),
        (CLASS_PUMP, Class::Pump),
        (CLASS_BOILER, Class::Boiler),
        (CLASS_BEACON, Class::Beacon),
        // --- combat ---
        (CLASS_TURRET, Class::Turret),
        (CLASS_WALL, Class::Wall),
        (CLASS_GATE, Class::Gate),
        (CLASS_RADAR, Class::Radar),
        (CLASS_NEST, Class::Nest),
        (CLASS_TREE, Class::Tree),
        (CLASS_GENERATOR, Class::Generator),
        (CLASS_REACTOR, Class::Reactor),
        (CLASS_ROBOPORT, Class::Roboport),
        (CLASS_TRACK, Class::Track),
        (CLASS_RAIL_SIGNAL, Class::RailSignal),
        (CLASS_TRAIN_STOP, Class::TrainStop),
        (CLASS_STOCK, Class::Stock),
        // --- space ---
        (CLASS_CARGO_BAY, Class::CargoBay),
        (CLASS_THRUSTER, Class::Thruster),
        (CLASS_COLLECTOR, Class::Collector),
    ];
    assert_eq!(classes.len(), Class::COUNT);
    assert!(classes.iter().all(|(a, b)| *a == *b as u8));
    let states = [
        (STATE_NO_RECIPE, CrafterState::NoRecipe),
        (STATE_WAITING, CrafterState::WaitIngredients),
        (STATE_WORKING, CrafterState::Crafting),
        (STATE_OUTPUT_FULL, CrafterState::OutputFull),
        (STATE_NO_FUEL, CrafterState::NoPower),
    ];
    assert!(states.iter().all(|(a, b)| *a == *b as u8));
    let drills = [
        (DRILL_NO_ORE, DrillState::NoOre),
        (DRILL_MINING, DrillState::Mining),
        (DRILL_OUTPUT_FULL, DrillState::OutputFull),
        (DRILL_NO_FUEL, DrillState::NoFuel),
        (DRILL_NO_FLUID, DrillState::NoFluid),
    ];
    assert!(drills.iter().all(|(a, b)| *a == *b as u8));
    let labs = [(LAB_NO_RESEARCH, LabState::NoResearch), (LAB_WAIT_PACKS, LabState::WaitPacks), (LAB_WORKING, LabState::Working)];
    assert!(labs.iter().all(|(a, b)| *a == *b as u8));
    let arms = [
        (ARM_TO_PICKUP, ArmState::ToPickup),
        (ARM_AT_PICKUP, ArmState::AtPickup),
        (ARM_TO_DROP, ArmState::ToDrop),
        (ARM_AT_DROP, ArmState::AtDrop),
    ];
    assert!(arms.iter().all(|(a, b)| *a == *b as u8));
    use tp_sim::view::shape;
    assert_eq!([SHAPE_BELT_LEFT, SHAPE_BELT_RIGHT, SHAPE_ENTRY, SHAPE_EXIT], [shape::FROM_LEFT, shape::FROM_RIGHT, shape::ENTRY, shape::EXIT]);
}

// --- golden wire file -----------------------------------------------------------------

fn resource(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../mod/src/test/resources").join(name)
}
/// `TP_BLESS=1 cargo test -p tp-ffi` rewrites the files both languages test with.
fn blessing() -> bool {
    std::env::var_os("TP_BLESS").is_some()
}

/// One of every kind, every field distinct. `GoldenWireTest.java` spells out the
/// same values, so change both together.
fn samples() -> (Vec<ActionKind>, Vec<Event>) {
    let (e, s) = (EntityId(0x01020304), SurfaceId(0x0506));
    let pos = Pos::new(-70_000, 80_000);
    let stack = ItemStack { item: ItemId(0x0708), quality: QualityId(3), count: 1_000_000 };
    let actions = vec![
        ActionKind::CreateSurface {},
        ActionKind::SetTiles { surface: s, cx: -2, cy: 3, tiles: vec![TileId(9), TileId::NONE, TileId(258)] },
        ActionKind::Build {
            surface: s, proto: EntityProtoId(0x090A), pos, dir: Dir::W, quality: QualityId(2), force: ForceId(1),
        },
        ActionKind::Mine { entity: e },
        ActionKind::Rotate { entity: e, dir: Dir::E },
        ActionKind::SetRecipe { entity: e, recipe: RecipeId(0x0B0C), quality: QualityId(4) },
        ActionKind::PutStack { entity: e, role: role::FUEL, slot: 5, stack },
        ActionKind::TakeStack { entity: e, role: role::OUTPUT, slot: ANY_SLOT, item: ItemId(0x0D0E), count: 77 },
        ActionKind::SetFilter { entity: e, role: role::MAIN, slot: 6, item: ItemId(0x0F10) },
        ActionKind::SetBar { entity: e, role: role::MAIN, bar: 0x1112 },
        ActionKind::Flip { entity: e },
        ActionKind::SetSplitter { entity: e, in_side: 2, out_side: 1, filter: ItemId(0x0708) },
        ActionKind::SetInserter { entity: e, limit: 7, leave_listed: true, lanes: 2 },
        ActionKind::Wire { a: e, b: EntityId(0x191A1B1C), on: true },
        ActionKind::SetResearch { force: ForceId(1), tech: TechId(0x1D1E), queue: true },
        ActionKind::SetDay {
            surface: s,
            day: Day { phase: 1, length: 21_000, dusk: 2, evening: 3, morning: 4, dawn: 5, strength: 70_000 },
        },
        ActionKind::SetOre { surface: s, tiles: vec![(Pos::new(-5, 6), (ResourceId(3), 900_000)), (Pos::new(7, -8), (ResourceId(1), 0))] },
        ActionKind::SetObstacles { surface: s, tiles: vec![(Pos::new(-5, 6), true), (Pos::new(7, -8), false)] },
        ActionKind::OpenSurface { name: "meadow@70".into() },
        ActionKind::OpenLand { name: "meadow".into(), land: tp_land::Settings { least: [0, 1, 2, 3, 400, 0x2726], ..tp_land::Settings::usual(0x0102030405060708) } },
        ActionKind::OpenChunks { surface: s, chunks: vec![(-2, 3), (4, -5)] },
        ActionKind::LayFloor {
            surface: SurfaceId(0x0506), item: ItemId(0x0708), quality: QualityId(3), turns: 1, tiles: vec![Pos::new(-5, 6), Pos::new(7, -8)],
        },
        ActionKind::TakeFloor { surface: SurfaceId(0x0506), tiles: vec![Pos::new(-5, 6)] },
        ActionKind::See { surface: s, force: ForceId(1), cx: -6, cy: 7, reach: 2 },
        ActionKind::Sort { entity: e, role: role::TRASH },
    ];
    let events = vec![
        Event::SurfaceCreated { surface: s },
        Event::TilesChanged { surface: s, cx: -2, cy: 3 },
        Event::EntityBuilt {
            entity: e, surface: s, proto: EntityProtoId(0x090A), pos, dir: Dir::W, quality: QualityId(2),
        },
        Event::EntityRemoved { entity: e, surface: s, pos, proto: EntityProtoId(0x090A), dir: Dir::W, quality: QualityId(2) },
        Event::EntityChanged { entity: e, old_dir: Dir::S },
        Event::GiveItems { player: PlayerId(0x1314), seq: 0x15161718, stack },
        Event::ActionRejected { player: PlayerId(0x1314), seq: 0x15161718, reason: REJECT_BLOCKED },
        Event::ItemSpilled { surface: s, pos, stack },
        Event::ResearchFinished { force: ForceId(1), tech: 0x1D1E, level: 0x1F202122 },
        Event::OreGone { surface: s, x: -5, y: 6, kind: ResourceId(3) },
    ];
    (actions, events)
}

/// Kinds of the later subsystems, numbered from a block of ten each.
fn later_samples() -> (Vec<(u8, ActionKind)>, Vec<(u8, Event)>) {
    use tp_circuit::{Cmp, Condition, Op, Operand, Params, Sel, SignalId};
    use tp_sim::control::{Control, DeviceSettings, PanelMessage};
    use tp_sim::rail_sched::{TrainInterrupt, TrainRecord, TrainSchedule, WaitCond, WaitFor};
    use tp_sim::{RequestFilter, RequestRules, RequestSection};
    let (e, o) = (EntityId(0x01020304), EntityId(0x05060708));
    let sig = |n: u32| SignalId(0x0A0B_0C00 + n);
    let when = Condition { first: Operand::signal(sig(1)).on(Sel::RED), cmp: Cmp::Ge, second: Operand::constant(-9) };
    let control = Control {
        gated: true, when, input: Sel::GREEN, output: Sel::RED, reads: 0x0D0E0F, sets: 0x11,
        signals: [sig(2), sig(3), SignalId::NONE, SignalId::EACH], sides: vec![when],
    };
    let params = Params::Arithmetic { first: Operand::signal(sig(4)), op: Op::Shl, second: Operand::constant(3), output: sig(5) };
    let settings = DeviceSettings::Panel {
        always_show: true, on_map: false, messages: vec![PanelMessage { when, icon: sig(6), text: "low".into() }],
    };
    let filters = vec![RequestFilter { item: ItemId(0x2324), quality: QualityId(1), min: 0x2526, max: u32::MAX }];
    let sections = vec![RequestSection { active: true, multiplier: 0x18000, group: "ammo".into(), filters }];
    let rules = RequestRules { from_buffers: true, exact: false, trash_unrequested: true };
    let wait = vec![
        WaitFor::and(WaitCond::Items { item: ItemId(0x2324), quality: QualityId(1), cmp: 3, count: 500 }),
        WaitFor::or(WaitCond::Inactivity { ticks: 0x2526 }),
    ];
    let refuel = TrainRecord { station: String::new(), rail: o, wait: vec![], temporary: true, by_interrupt: true };
    let schedule = TrainSchedule {
        records: vec![TrainRecord::stop("yard", wait)],
        interrupts: vec![TrainInterrupt {
            name: "dry".into(),
            when: vec![WaitFor::and(WaitCond::Circuit { when })],
            targets: vec![refuel],
            inside_interrupt: true,
        }],
    };
    let (surface, proto, pos) = (SurfaceId(0x0506), EntityProtoId(0x090A), Pos::new(-70_000, 80_000));
    // --- space ---
    use tp_space::{Cond, Interrupt, Key, LocationId, Record, Request, Schedule, Wait};
    let key = Key::new(ItemId(0x2324), QualityId(2));
    let stop = Record::new(LocationId(3), &[Wait::and(Cond::Time(500)), Wait::or(Cond::Circuit(0))]);
    let detour = Interrupt { tag: 0, when: vec![Wait::and(Cond::Items { key, cmp: tp_space::Cmp::Lt, count: 5 })], targets: vec![stop.clone()], inside_interrupt: true };
    let flight = tp_sim::space::PlatformSchedule {
        schedule: Schedule { records: vec![stop], interrupts: vec![detour] },
        names: vec!["low".into()],
        conditions: vec![Condition::new(sig(1), Cmp::Gt, Operand::constant(9))],
    };
    let wanted = tp_sim::space::SpaceSection { active: true, multiplier: 1 << 16, group: "ammo".into(), requests: vec![Request::from_planet(key, 300, LocationId(3))] };
    let actions = vec![
        (AC_WIRE_SIGNAL, ActionKind::WireSignal { a: (e, 0), b: (o, 1), green: true, on: false }),
        (AC_WIRE_COPPER, ActionKind::WireCopper { a: (e, 1), b: (o, 0), on: true }),
        (AC_SET_CONTROL, ActionKind::SetControl { entity: e, control }),
        (AC_SET_COMBINATOR, ActionKind::SetCombinator { entity: e, params }),
        (AC_SET_DEVICE, ActionKind::SetDevice { entity: e, settings }),
        (AC_SET_FILTERING, ActionKind::SetFiltering { entity: e, on: true }),
        (AC_COPY_SETTINGS, ActionKind::CopySettings { from: e, to: o }),
        (AC_SET_PUMP_FILTER, ActionKind::SetPumpFilter { entity: e, fluid: FluidId(0x2122) }),
        (AC_FLUSH, ActionKind::Flush { entity: e, slot: ANY_BOX, all: true }),
        (AC_SET_REQUESTS, ActionKind::SetRequests { entity: e, sections }),
        (AC_SET_REQUEST_RULES, ActionKind::SetRequestRules { entity: e, rules }),
        (AC_SET_STORAGE_FILTER, ActionKind::SetStorageFilter { entity: e, item: ItemId(0x2324), quality: QualityId::NONE }),
        (AC_PLACE_GHOST, ActionKind::PlaceGhost { surface, proto, pos, dir: Dir::W, quality: QualityId(2), force: ForceId(1) }),
        (AC_CANCEL_GHOST, ActionKind::CancelGhost { ghost: 0x25262728 }),
        (AC_MARK_DECONSTRUCT, ActionKind::MarkDeconstruct { entity: e, on: true }),
        (AC_SET_STOP, ActionKind::SetStop { entity: e, name: "yard".into(), limit: 3, priority: 60, enabled: true }),
        (AC_SET_SCHEDULE, ActionKind::SetSchedule { entity: e, schedule, current: 1 }),
        (AC_SET_TRAIN_MANUAL, ActionKind::SetTrainManual { entity: e, manual: true }),
        (AC_SEND_TRAIN, ActionKind::SendTrain { entity: e, record: 2 }),
        (AC_PART_TRAIN, ActionKind::PartTrain { entity: e }),
        (AC_JOIN_TRAIN, ActionKind::JoinTrain { entity: e }),
        (AC_SET_COLOUR, ActionKind::SetColour { entity: e, colour: 0x3B3C3D }),
        (AC_DROP_RESEARCH, ActionKind::DropResearch { force: ForceId(1), tech: TechId(0x1D1E) }),
        (AC_HANDMADE, ActionKind::Handmade { surface, recipe: RecipeId(0x1F20), quality: QualityId(2), times: 0x292A }),
        (AC_GATHER, ActionKind::Gather { surface, pos, reach: 0x1B1C }),
        // --- combat ---
        (AC_SET_PRIORITY, ActionKind::SetPriority { entity: e, targets: vec![proto, EntityProtoId(0x2F30)], only: true }),
        (AC_SET_REBUILD, ActionKind::SetRebuild { force: ForceId(1), on: true }),
        (AC_DEBUG_HIVE, ActionKind::DebugHive { force: ForceId(2), evolution: 0x3132 }),
        (AC_DEBUG_BUILD, ActionKind::DebugBuild { surface, proto, pos, dir: Dir::S, quality: QualityId(2), force: ForceId(1) }),
        (AC_DEBUG_CREATURES, ActionKind::DebugCreatures { surface, proto, pos, count: 0x3334, force: ForceId(2), raid: true }),
        (AC_DEBUG_DAMAGE, ActionKind::DebugDamage { entity: e, kind: 3, amount: 0x35363738 }),
        (AC_DEBUG_POLLUTION, ActionKind::DebugPollution { surface, cx: -4, cy: 5, amount: 0x393A }),
        // --- space ---
        (AC_CREATE_PLATFORM, ActionKind::CreatePlatform { force: ForceId(1), location: LocationId(3), name: "scow".into() }),
        (AC_SET_PLANET, ActionKind::SetPlanet { surface, location: LocationId(3) }),
        (AC_SET_PLATFORM_SCHEDULE, ActionKind::SetPlatformSchedule { platform: 7, schedule: flight, current: 1 }),
        (AC_SET_PLATFORM_PAUSED, ActionKind::SetPlatformPaused { platform: 7, paused: true }),
        (AC_SEND_PLATFORM, ActionKind::SendPlatform { platform: 7, to: LocationId(3) }),
        (AC_LAUNCH_ROCKET, ActionKind::LaunchRocket { silo: e, platform: 7 }),
        (AC_SET_SPACE_REQUESTS, ActionKind::SetSpaceRequests { entity: e, sections: vec![wanted] }),
        (AC_SET_SILO, ActionKind::SetSilo { entity: e, automatic: true }),
        (AC_SET_COLLECTOR, ActionKind::SetCollector { entity: e, chunks: vec![tp_sim::proto::AsteroidChunkId(2)] }),
        (AC_DROP_CARGO, ActionKind::DropCargo { hub: e, pad: o, item: ItemId(0x2324), quality: QualityId(2), count: 300 }),
    ];
    let stack = |item, count| ItemStack { item: ItemId(item), quality: QualityId(3), count };
    let events = vec![
        (EV_SPEAKER, Event::Speaker { entity: e, playing: true, value: -5 }),
        (EV_GHOST_PLACED, Event::GhostPlaced { ghost: 0x25262728, surface, proto, pos, dir: Dir::W, quality: QualityId(2) }),
        (EV_GHOST_REMOVED, Event::GhostRemoved { ghost: 0x25262728, built: o }),
        (EV_DECONSTRUCT_MARKED, Event::DeconstructMarked { entity: e, on: true }),
        (EV_ROBOT_LOST, Event::RobotLost { robot: stack(0x292A, 1), cargo: stack(0x2B2C, 0x2D2E) }),
        (EV_PLANS_CHANGED, Event::PlansChanged { surface, cx: -2, cy: 3 }),
        (EV_SIGNAL_CHANGED, Event::SignalChanged { entity: e, state: 3 }),
        (EV_TRAIN_ARRIVED, Event::TrainArrived { train: e, stop: o }),
        (EV_TRAIN_DEPARTED, Event::TrainDeparted { train: e, stop: EntityId::NONE }),
        (EV_TRAINS_MET, Event::TrainsMet { a: e, b: o }),
        // --- combat ---
        (EV_ENTITY_HURT, Event::EntityHurt { entity: e, surface, pos }),
        (EV_ENTITY_MENDED, Event::EntityMended { entity: e }),
        (EV_ENTITY_DESTROYED, Event::EntityDestroyed { entity: e, surface, proto, pos, by: ForceId(2) }),
        (EV_CREATURE_DIED, Event::CreatureDied { surface, proto, pos, by: ForceId(1), body: 0x2F303132, life: 33, facing: 0x3435 }),
        (EV_GATE_MOVED, Event::GateMoved { entity: e, open: true }),
        (EV_CHUNKS_SEEN, Event::ChunksSeen { entity: e, surface, cx: -6, cy: 7, reach: 3 }),
        // --- space ---
        (EV_PLATFORM_CREATED, Event::PlatformCreated { platform: 7, surface }),
        (EV_PLATFORM_STATE, Event::PlatformState { platform: 7, state: 2 }),
        (EV_PLATFORM_ARRIVED, Event::PlatformArrived { platform: 7, location: LocationId(3) }),
        (EV_PLATFORM_DEPARTED, Event::PlatformDeparted { platform: 7, location: LocationId(3) }),
        (EV_POD_SENT, Event::PodSent { pod: 9, from: e }),
        (EV_POD_LANDED, Event::PodLanded { pod: 9, at: EntityId::NONE }),
        (EV_ASTEROID_HIT, Event::AsteroidHit { platform: 7, x: -5, y: 6, health: 100 }),
        (EV_PLATFORM_PASSED, Event::PlatformPassed { platform: 7, location: LocationId(3) }),
    ];
    (actions, events)
}

/// The golden lines of the later kinds.
fn later_lines() -> String {
    let (actions, events) = later_samples();
    let mut text = String::new();
    // Every tag past the first block that decodes has a sample here.
    let known: Vec<u8> = actions.iter().map(|a| a.0).collect();
    let tags = |head: usize, tag: u8| [&[0; 64][..head], &[tag], &[0; 200]].concat();
    for tag in AC_SORT + 1..=u8::MAX {
        assert_eq!(Action::load(&mut Reader::new(&tags(ACTION_HEADER - 1, tag))).is_ok(), known.contains(&tag), "action {tag}");
        let known = events.iter().any(|e| e.0 == tag);
        assert_eq!(tag > EV_ORE_GONE && Event::load(&mut Reader::new(&tags(0, tag))).is_ok(), known, "event {tag}");
    }
    for (tag, kind) in actions {
        let a = Action { tick: 0x1122334455, player: PlayerId(0x1314), seq: 0x15161718, kind };
        let mut w = Writer::default();
        a.save(&mut w);
        assert_eq!((w.buf[ACTION_HEADER - 1], Action::load(&mut Reader::new(&w.buf))), (tag, Ok(a)));
        text += &format!("action {tag} {}\n", hex(&w.buf));
    }
    for (tag, e) in events {
        let mut w = Writer::default();
        e.save(&mut w);
        assert_eq!((w.buf[0], Event::load(&mut Reader::new(&w.buf))), (tag, Ok(e)));
        text += &format!("event {tag} {}\n", hex(&w.buf));
    }
    text
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|b| format!("{b:02x}")).collect()
}

#[test]
fn golden_wire_file_round_trips_every_kind() {
    let (actions, events) = samples();
    let (n_actions, n_events) = (actions.len() as u8, events.len() as u8);
    let mut lines = vec![];
    for kind in actions {
        let a = Action { tick: 0x1122334455, player: PlayerId(0x1314), seq: 0x15161718, kind };
        let mut w = Writer::default();
        a.save(&mut w);
        assert_eq!(Action::load(&mut Reader::new(&w.buf)), Ok(a));
        lines.push((format!("action {}", w.buf[ACTION_HEADER - 1]), w.buf));
    }
    for e in events {
        let mut w = Writer::default();
        e.save(&mut w);
        assert_eq!(Event::load(&mut Reader::new(&w.buf)), Ok(e));
        lines.push((format!("event {}", w.buf[0]), w.buf));
    }
    // Kinds are numbered without gaps, and there is none we have no sample of.
    let kinds: Vec<_> = lines.iter().map(|l| l.0.clone()).collect();
    let want = (0..n_actions).map(|i| format!("action {i}")).chain((0..n_events).map(|i| format!("event {i}")));
    assert_eq!(kinds, want.collect::<Vec<_>>());
    let zeros = [0; 64];
    let next = |head: usize, tag: u8| [&zeros[..head], &[tag], &zeros[..]].concat();
    assert!(Action::load(&mut Reader::new(&next(ACTION_HEADER - 1, n_actions))).is_err(), "add a sample");
    assert!(Event::load(&mut Reader::new(&next(0, n_events))).is_err(), "add a sample");
    assert_eq!(HOST, tp_sim::action::HOST.0);
    assert_eq!((AC_SORT + 1, EV_ORE_GONE + 1), (n_actions, n_events));

    let first: String = lines.iter().map(|(k, b)| format!("{k} {}\n", hex(b))).collect();
    let text = first + &later_lines();
    let file = resource("golden-wire.txt");
    if blessing() {
        std::fs::create_dir_all(file.parent().unwrap()).unwrap();
        std::fs::write(&file, &text).unwrap();
    }
    let golden = std::fs::read_to_string(&file).expect("golden file; TP_BLESS=1 writes it");
    assert_eq!(golden, text, "the wire format changed: bless, then fix GoldenWireTest.java");
}

/// Open a checked-in snapshot, writing it first with `make` when blessing. The same scene as
/// older forms stored it has to come out the same.
fn fixture(name: &str, make: impl Fn() -> W) -> W {
    let file = resource(name);
    let bytes = || {
        let to = Temp::new(name);
        assert_eq!(make().save(to.str()), OK);
        std::fs::read(&to.0).unwrap()
    };
    checked_in(&file, bytes);
    open_with(tp_world_load, file.to_str().unwrap())
        .unwrap_or_else(|e| panic!("error {e}, {}: run TP_BLESS=1 cargo test -p tp-ffi", last_error()))
}

/// Writes a checked-in world when blessing, here and among the samples of today's form.
fn checked_in(file: &Path, make: impl Fn() -> Vec<u8>) {
    let name = file.file_name().unwrap().to_str().unwrap();
    if blessing() {
        let bytes = make();
        std::fs::write(file, &bytes).unwrap();
        older::keep(name, &bytes);
    }
    older::agree(name, &make());
}

/// The snapshot `RealWorldTest.java` opens. Its contents are asserted here and
/// there; only a new snapshot format makes it stale.
#[test]
fn java_fixture_is_current() {
    let w = fixture("workshop.tps", || {
        let w = real("fixture");
        w.push(0, 0, 1, ActionKind::SetTiles { surface: SurfaceId(0), cx: 0, cy: 0, tiles: vec![tile("turf"); 1024] });
        w.push(0, 0, 2, build("bench-mid", 4, 4));
        w.push(0, 0, 3, build("crate", 1, 1));
        w.push(0, 0, 4, build("trough", 31, 10));
        w.push(0, 0, 5, recipe(0, "press-ratchet"));
        w.push(0, 0, 6, put(0, role::INPUT, "plate-blank", 40));
        w.push(0, 0, 7, put(1, role::MAIN, "ratchet", 60));
        for _ in 0..61 {
            w.tick();
        }
        w.events();
        // One undrained event and one pending action travel along.
        w.push(0, 0, 8, build("crate", 1, 1));
        w.tick();
        w.push(0, 0, 9, build("crate", 2, 1));
        w
    });
    assert_eq!(unsafe { tp_now(w.0) }, 63);
    assert_eq!(w.events(), [Event::ActionRejected { player: PlayerId(0), seq: 8, reason: REJECT_BLOCKED }]);
    w.tick();
    assert!(matches!(w.events()[..], [Event::EntityBuilt { entity: EntityId(3), .. }]));
}

/// The invented prototypes, plus what a player needs: a deep chest, and items
/// that build machines and come back when these are taken down. New names sort
/// last, so the ids inside recipes stay right.
fn yard_protos() -> tp_sim::proto::Prototypes {
    use tp_sim::proto::{EntityData, ItemProto, Table};
    fn rows<T: Clone>(t: &Table<T>) -> Vec<(String, T)> {
        (0..t.len()).map(|i| (t.name(i).to_string(), t[i].clone())).collect()
    }
    let mut p = protos();
    let mut ents = rows(&p.entities);
    let mut vault = ents.iter().find(|e| e.0 == "crate").unwrap().1.clone();
    vault.data = EntityData::Chest { slots: 60, logistic: 0 };
    ents.push(("vault".into(), vault));
    // As fast as belts get, to walk across.
    let mut rush = ents.iter().find(|e| e.0 == "slatway").unwrap().1.clone();
    rush.data = EntityData::Belt { kind: 0, speed: 32, max_distance: 0 };
    ents.push(("yard-rush".into(), rush));
    // Named as in the original, so that it is drawn as one and joins its neighbours; and like there it has no direction.
    let mut wall = ents.iter().find(|e| e.0 == "crate").unwrap().1.clone();
    (wall.data, wall.turns) = (EntityData::Wall {}, false);
    ents.push(("stone-wall".into(), wall));
    ents.sort_by(|a, b| a.0.cmp(&b.0));
    let mut items = rows(&p.items);
    let built = [
        "auger", "bench-mid", "bench-quick", "bin", "claw", "claw-long", "crate", "kiln", "mast", "mast-long", "slat-dive", "slat-fork", "slatway", "slatway-swift",
        "stone-wall", "trough", "vault",
    ];
    for name in built {
        let at = ents.iter().position(|e| e.0 == name).unwrap();
        items.push((format!("yard-{name}"), ItemProto { stack_size: 50, places: EntityProtoId(at as u16), ..Default::default() }));
    }
    // What fills a bog, and paves that and the turf: one plain floor and one with stripes to either side.
    use tp_sim::floors::{Floor, Lays};
    let mut tiles = rows(&p.tiles);
    for name in ["landfill", "concrete", "hazard-concrete-left", "hazard-concrete-right"] {
        tiles.push((name.into(), tp_sim::proto::TileProto { mask: 0, ground: 7, swallows: false, holds: true }));
    }
    for name in ["fill", "paving", "stripes"] {
        items.push((format!("yard-{name}"), ItemProto { stack_size: 100, ..Default::default() }));
    }
    p.tiles = Table::new(tiles).unwrap();
    p.items = Table::new(items).unwrap();
    p.entities = Table::new(ents).unwrap();
    // By name, as only the sorted table knows its ids.
    let kinds = [("fill", vec!["landfill"], vec!["bog"]), ("paving", vec!["concrete"], vec![]), ("stripes", vec!["hazard-concrete-left", "hazard-concrete-right"], vec![])];
    for (name, lays, on) in kinds {
        let item = p.item(&format!("yard-{name}")).unwrap();
        let tiles: Vec<TileId> = lays.iter().map(|t| p.tile(t).unwrap()).collect();
        let ground = !on.is_empty();
        let dry = (0..p.tiles.len()).map(|i| TileId(i as u16)).filter(|t| p.tiles[t.idx()].mask & 1 == 0);
        let on = if ground { on.iter().map(|t| p.tile(t).unwrap()).collect() } else { dry.collect() };
        p.extra.floors.lays.insert(item, Lays { tile: tiles[0], on, space: false });
        for (i, &t) in tiles.iter().enumerate() {
            p.extra.floors.made.insert(t, Floor { item, count: 1, ground, next: tiles[(i + 1) % tiles.len()] });
        }
    }
    for name in built {
        let item = p.item(&format!("yard-{name}")).unwrap();
        assert!(p.entities.edit(name, |e| e.mined = vec![tp_sim::proto::Product::plain(item, 1)]));
    }
    let wall = p.entity("stone-wall").unwrap();
    p.extra.joins.insert(wall, 1);
    let mut recipes = rows(&p.recipes);
    recipes.iter_mut().for_each(|(n, r)| r.by_hand = n == "press-ratchet");
    p.recipes = Table::new(recipes).unwrap();
    // The lists a player picks from: what stands in no row there is hidden.
    let lists = [
        ("hauling", &[&["yard-slatway", "yard-claw"][..], &["yard-vault", "yard-crate", "yard-trough"]][..]),
        ("making", &[&["yard-kiln", "yard-bench-mid"], &["tuner-swift", "tuner-yield", "tuner-fine"], &["yard-stone-wall"]]),
        ("wares", &[&["plate-blank", "murk-lump", "ratchet", "peat-brick", "ash"]]),
    ];
    let mut row = 0;
    for (group, (name, stands)) in lists.into_iter().enumerate() {
        p.signals.groups.push(name.into());
        for items in stands {
            for name in *items {
                let index = p.item(name).unwrap().0;
                p.signals.places.push(tp_sim::signals::Place { kind: tp_sim::signals::SignalKind::Item as u8, index, group: group as u16, row });
            }
            row += 1;
        }
    }
    // Better ones may be built straight over lesser ones.
    tp_sim::testing::grouped(p)
}

/// What the original gives no direction stands one way, however it is built, planned or turned, and joins its
/// neighbours so; and one that was built turned in an older world is shown as if it were not.
#[test]
fn what_has_no_direction_stands_one_way() {
    use tp_sim::EntityInfo;
    let protos = Arc::new(yard_protos());
    let [wall, belt] = ["stone-wall", "slatway"].map(|n| protos.entity(n).unwrap());
    let info = |proto, x: i32, y: i32, dir| EntityInfo {
        pos: Pos::new(x * FX + FX / 2, y * FX + FX / 2), proto, surface: SurfaceId(0), dir, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER,
    };
    let mut b = tp_sim::testing::builder(protos.clone(), 7);
    b.surface("", Pos::default(), Day::default());
    b.tiles(SurfaceId(0), 0, 0, &[tile("turf"); 1024]);
    let old = b.entity(info(wall, 3, 3, Dir::E)).unwrap();
    let mut w = b.finish();
    let mut seq = 0;
    let mut act = |w: &mut World, kind| {
        seq += 1;
        w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind }).unwrap();
        w.tick();
        let mut out = vec![];
        w.drain_events(&mut out);
        out
    };
    let built = |i: EntityInfo| ActionKind::Build { surface: i.surface, proto: i.proto, pos: i.pos, dir: i.dir, quality: i.quality, force: i.force };
    let mut ids = vec![];
    for i in [info(wall, 4, 3, Dir::E), info(wall, 5, 3, Dir::S), info(belt, 9, 9, Dir::E)] {
        for e in act(&mut w, built(i)) {
            if let Event::EntityBuilt { entity, dir, .. } = e {
                ids.push((entity, dir));
            }
        }
    }
    assert_eq!(ids.iter().map(|i| i.1).collect::<Vec<_>>(), [Dir::N, Dir::N, Dir::E], "walls stand one way, a belt as it is told");
    act(&mut w, ActionKind::Rotate { entity: ids[0].0, dir: Dir::E });
    assert_eq!(w.entities().info(ids[0].0).unwrap().dir, Dir::N, "nor does it turn later");
    let i = info(wall, 7, 7, Dir::W);
    let plan = act(&mut w, ActionKind::PlaceGhost { surface: i.surface, proto: i.proto, pos: i.pos, dir: i.dir, quality: i.quality, force: i.force });
    assert!(plan.iter().any(|e| matches!(e, Event::GhostPlaced { dir: Dir::N, .. })), "nor when it is planned: {plan:?}");
    assert_eq!(w.entities().info(old).unwrap().dir, Dir::E, "the old one is as it was built");
    let real = real::Real::new(w);
    let looks = [old, ids[0].0, ids[1].0].map(|id| real.stat(id).unwrap().0).map(|s| (s.dir, s.shape));
    assert_eq!(looks, [(Dir::N, 2), (Dir::N, 2 | 8), (Dir::N, 8)], "but all are shown alike, joined to east and west");
}

/// The snapshot the client game test plays in: two surfaces with working
/// machines. Entity ids follow build order; the test looks things up by tile.
#[test]
fn game_test_fixture_is_current() {
    let file = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../mod/src/gametest/resources/yard.tps");
    checked_in(&file, || {
        let mut w = tp_sim::testing::builder(Arc::new(yard_protos()), 7).finish();
        let mut seq = 0;
        let mut act = |w: &mut World, kind| {
            seq += 1;
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind }).unwrap();
        };
        act(&mut w, ActionKind::CreateSurface {});
        act(&mut w, ActionKind::CreateSurface {});
        for s in 0..2 {
            for c in 0..36 {
                let tiles = vec![tile(if s == 0 { "turf" } else { "bog" }); 1024];
                act(&mut w, ActionKind::SetTiles { surface: SurfaceId(s), cx: c % 6 - 3, cy: c / 6 - 3, tiles });
            }
        }
        // Rows of benches and kilns with crates before them, then deep chests.
        let mut id = 0;
        for s in 0..2u16 {
            for i in 0..8 {
                for (name, x, y) in [("bench-mid", i * 5 - 20, -8), ("crate", i * 5 - 19, -4), ("kiln", i * 5 - 20, 2), ("vault", i * 5 - 19, 6)] {
                    let proto = w.protos().entity(name).unwrap();
                    let (pw, ph) = w.protos().entities[proto.idx()].size(Dir::N);
                    let pos = Pos::new(x * FX + pw * FX / 2, y * FX + ph * FX / 2);
                    // The second surface is bog, which only overlays may stand on.
                    if s == 1 { continue; }
                    act(&mut w, ActionKind::Build { surface: SurfaceId(s), proto, pos, dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
                    let mut fill = |w: &mut World, role, item: &str, count| {
                        let stack = ItemStack { item: w.protos().item(item).unwrap(), quality: tp_sim::testing::PLAIN, count };
                        act(w, ActionKind::PutStack { entity: EntityId(id), role, slot: tp_sim::action::ANY_SLOT, stack });
                    };
                    match name {
                        "crate" => fill(&mut w, role::MAIN, "ratchet", 60),
                        "vault" => (0..9).for_each(|_| fill(&mut w, role::MAIN, "plate-blank", 100)),
                        "kiln" => {
                            fill(&mut w, role::FUEL, "peat-brick", 20);
                            fill(&mut w, role::INPUT, "murk-lump", 40);
                        }
                        _ if i < 6 => act(&mut w, recipe(id, ["press-ratchet", "string-beads"][i as usize % 2])),
                        _ => {}
                    }
                    if name == "bench-mid" && i < 6 {
                        let stack = ItemStack { item: w.protos().item("plate-blank").unwrap(), quality: tp_sim::testing::PLAIN, count: 100 };
                        act(&mut w, ActionKind::PutStack { entity: EntityId(id), role: role::INPUT, slot: tp_sim::action::ANY_SLOT, stack });
                    }
                    id += 1;
                }
            }
        }
        (0..90).for_each(|_| w.tick());
        w.save()
    });
    let w = open_with(tp_world_load, file.to_str().unwrap())
        .unwrap_or_else(|e| panic!("error {e}, {}: run TP_BLESS=1 cargo test -p tp-ffi", last_error()));
    assert_eq!(unsafe { tp_now(w.0) }, 90);
    let d = w.entity(3).unwrap();
    assert_eq!(d[22], CLASS_CHEST);
}

/// The ground on which the client lays track: an item that builds it, a row that lies there already, and a crate in the way.
#[test]
fn track_test_fixture_is_current() {
    let file = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../mod/src/gametest/resources/track.tps");
    if blessing() {
        let mut w = tp_sim::testing::builder(Arc::new(tp_sim::rail_testing::rail_protos()), 7).finish();
        let mut kinds = vec![ActionKind::CreateSurface {}];
        for c in 0..36 {
            kinds.push(ActionKind::SetTiles { surface: SurfaceId(0), cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![tile("turf"); 1024] });
        }
        let at = (0..5).map(|i| ("tieway", -21 * FX, (-11 + 2 * i) * FX)).chain([("crate", 8 * FX + FX / 2, -11 * FX + FX / 2)]);
        for (name, x, y) in at {
            let proto = w.protos().entity(name).unwrap();
            kinds.push(ActionKind::Build { surface: SurfaceId(0), proto, pos: Pos::new(x, y), dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        for (seq, kind) in kinds.into_iter().enumerate() {
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq: seq as u32 + 1, kind }).unwrap();
        }
        w.tick();
        std::fs::write(&file, w.save()).unwrap();
    }
    let w = open_with(tp_world_load, file.to_str().unwrap())
        .unwrap_or_else(|e| panic!("error {e}, {}: run TP_BLESS=1 cargo test -p tp-ffi", last_error()));
    assert_eq!(w.entity(4).unwrap()[22], CLASS_TRACK);
    assert_eq!(w.entity(5).unwrap()[22], CLASS_CHEST);
}

/// The snapshot in which the client looks at the bars of machines: a drill that gets
/// 3.4 more with each piece and has its crate before it, and a bench with a little.
#[test]
fn bars_test_fixture_is_current() {
    let file = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../mod/src/gametest/resources/bars.tps");
    if blessing() {
        let mut b = tp_sim::testing::builder(Arc::new(yard_protos()), 7);
        let s = b.surface("", Pos::new(0, 0), Day::default());
        let press = yard_protos().recipe("press-ratchet").unwrap();
        let known = &mut b.force(tp_sim::testing::PLAYER).bonuses;
        known.mining_productivity = 34_000;
        known.add_recipe(press, 3_000);
        (0..25).for_each(|i| b.ore(s, i % 5 - 1, i / 5 - 9, yard_protos().resource("murk-seam").unwrap(), 100_000));
        let mut w = b.finish();
        tp_sim::testing::free_power(&mut w, s);
        let kinds = [build_dir("auger", 0, -8, Dir::N), build("crate", 1, -9), build("bench-mid", 6, -8), recipe(2, "press-ratchet"), put(2, role::INPUT, "plate-blank", 100)];
        let ground = (0..36).map(|c| ActionKind::SetTiles { surface: s, cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![tile("turf"); 1024] });
        for (seq, kind) in ground.chain(kinds).enumerate() {
            w.push_action(Action { tick: 0, player: PlayerId(0), seq: seq as u32, kind }).unwrap();
        }
        (0..60).for_each(|_| w.tick());
        std::fs::write(&file, w.save()).unwrap();
    }
    let w = open_with(tp_world_load, file.to_str().unwrap())
        .unwrap_or_else(|e| panic!("error {e}, {}: run TP_BLESS=1 cargo test -p tp-ffi", last_error()));
    let d = [0, 2].map(|id| Detail::of(&w, id));
    assert_eq!(d.each_ref().map(|d| (d.head[22], d.head[56])), [(CLASS_DRILL, STATUS_WORKING), (CLASS_CRAFTER, STATUS_WORKING)]);
    assert_eq!(d.map(|d| d.fact(FACT_PRODUCTIVITY)), [222_823, 19_661]);
}

const DUG: [&str; 4] = ["iron-ore", "copper-ore", "coal", "stone"];

/// The rules the test of the flat world plays by: names the land knows, and what a
/// player begins with there.
#[test]
fn land_test_fixture_is_current() {
    let file = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../mod/src/gametest/resources/land.tps");
    checked_in(&file, || {
        use tp_sim::proto::{ItemProto, Product, Table};
        let mut p = tp_sim::testing_land::protos();
        let mut items: Vec<(String, ItemProto)> = p.items.iter().map(|(n, i)| (n.into(), i.clone())).collect();
        for name in ["burner-mining-drill", "stone-furnace", "burner-inserter", "transport-belt", "wooden-chest", "iron-plate"].into_iter().chain(DUG) {
            if items.iter().all(|i| i.0 != name) {
                items.push((name.into(), ItemProto { stack_size: 50, ..Default::default() }));
            }
        }
        p.items = Table::new(items).unwrap();
        // What can be dug by hand gives a piece of the same name.
        for name in DUG {
            let one = Product::plain(p.item(name).unwrap(), 1);
            assert!(p.resources.edit(name, |ore| ore.products = vec![one]));
        }
        p.index();
        tp_sim::testing::builder(Arc::new(p), 7).finish().save()
    });
    let w = open_with(tp_world_load, file.to_str().unwrap())
        .unwrap_or_else(|e| panic!("error {e}, {}: run TP_BLESS=1 cargo test -p tp-ffi", last_error()));
    w.push(0, HOST, 1, ActionKind::OpenLand { name: "land".into(), land: tp_land::Settings::usual(1) });
    w.tick();
    assert_eq!(w.events(), [Event::SurfaceCreated { surface: SurfaceId(0) }]);
}

// --- demo world ---------------------------------------------------------------------

#[test]
fn demo_frames_move_and_match_velocity() {
    let w = demo();
    assert_eq!(w.view(0, 0, 2), OK);
    w.tick();
    let a = w.frame().unwrap();
    w.tick();
    let b = w.frame().unwrap();
    let n = u32_at(&a, 8) as usize;
    assert!(n > 100);
    for i in 0..n {
        let o = FLAT_HEADER + i * BELT_ITEM;
        let (vx, vz) = (a[o + 14] as i8 as i32, a[o + 15] as i8 as i32);
        assert_ne!((vx, vz), (0, 0));
        assert_eq!(u32_at(&b, o) as i32, u32_at(&a, o) as i32 + vx);
        assert_eq!(u32_at(&b, o + 4) as i32, u32_at(&a, o + 4) as i32 + vz);
    }
}

#[test]
fn demo_actions_events_and_queries() {
    let w = demo();
    let pos = Pos::new(20 * 256 + 128, 20 * 256 + 128);
    let crate_ = ActionKind::Build {
        surface: SurfaceId(0), proto: EntityProtoId(synth::CRATE), pos, dir: Dir::N, quality: QualityId(0), force: tp_sim::testing::PLAYER,
    };
    // The second build hits the same tile and must be refused.
    w.push(0, 0, 0, crate_.clone());
    w.push(0, 0, 1, crate_);
    let before = w.chunk(0, 0).unwrap().len();
    w.tick();
    assert_eq!(w.chunk(0, 0).unwrap().len(), before + ENTITY);
    let mut small = [0u8; 8];
    assert_eq!(unsafe { tp_events_drain(w.0, small.as_mut_ptr(), 8) }, E_SMALL);
    let ev = w.events();
    let Event::EntityBuilt { entity, .. } = ev[0] else { panic!("{ev:?}") };
    assert_eq!(ev[1], Event::ActionRejected { player: PlayerId(0), seq: 1, reason: REJECT_BLOCKED });
    assert_eq!(w.entity(entity.0).unwrap().len(), DETAIL_HEAD + 4);
    w.push(0, 0, 2, ActionKind::Mine { entity });
    w.tick();
    assert_eq!(w.entity(entity.0), Err(E_NOT_FOUND));
    assert_eq!(last_error(), "no such entity");
}

#[test]
fn demo_replays_and_round_trips() {
    let (a, b, file) = (demo(), demo(), Temp::new("demo"));
    (0..500).for_each(|_| { a.tick(); b.tick() });
    assert_eq!(a.sum(), b.sum());
    a.push(600, 0, 1, ActionKind::Mine { entity: EntityId(70) });
    assert_eq!(a.save(file.str()), OK);
    let c = open_with(tp_world_load, file.str()).unwrap();
    (0..500).for_each(|_| { a.tick(); c.tick() });
    assert_eq!(a.sum(), c.sum());
    assert_eq!(a.events(), c.events());
}

#[test]
fn paths_choose_the_backend() {
    assert_eq!(open_with(tp_world_from_bundle, "somewhere").err(), Some(E_IO));
    assert!(last_error().contains("somewhere"));
    assert_eq!(open_with(tp_world_from_bundle, "demo#nonsense").err(), Some(E_ARG));
    assert!(open_with(tp_world_from_bundle, "demo#stress=2").is_ok());
    assert_eq!(open_with(tp_world_load, "/no/such/file").err(), Some(E_IO));
    let junk = Temp::new("junk");
    std::fs::write(&junk.0, b"junk").unwrap();
    assert_eq!(open_with(tp_world_load, junk.str()).err(), Some(E_FORMAT));
}

/// What is written is tested in tp-import; here only what crosses the boundary.
#[test]
fn a_bundle_is_assembled_and_watched() {
    let folder = Temp::new("assemble");
    let at = |name: &str| folder.0.join(name);
    for f in ["raw", "out"] {
        std::fs::create_dir_all(at(f)).unwrap();
    }
    let write = |name: &str, text: &str| std::fs::write(at(name), text).unwrap();
    write("raw/manifest.json", r#"{"mode":"export","tick":7,"totals":{"trains":0},"surfaces":[]}"#);
    write("raw/defines.json", r#"{"cargo_destination":{"nowhere":0}}"#);
    for f in ["raw/footprints.json", "raw/destructibles.json", "out/data-raw-dump.json"] {
        write(f, r#"{"peg":{"type":"tree"}}"#);
    }
    for f in ["forces", "platforms", "circuits", "electric", "logistics", "players", "trains"] {
        write(&format!("raw/{f}.jsonl"), "");
    }
    let call = |raw: &str, watch: *mut u32| {
        let [raw, out, bundle] = [raw, "out", "bundle"].map(|f| at(f).to_str().unwrap().to_string());
        let n = |s: &str| s.len() as u32;
        unsafe { tp_export_assemble(raw.as_ptr(), n(&raw), out.as_ptr(), n(&out), bundle.as_ptr(), n(&bundle), watch) }
    };
    let mut watch = [5u32, 0];
    assert_eq!(call("raw", watch.as_mut_ptr()), OK, "{}", last_error());
    assert_eq!(watch, [1000, 0]);
    assert!(std::fs::read_to_string(at("bundle/census.json")).unwrap().starts_with("{\n \"tick\": 7,"));

    watch[1] = 1;
    assert_eq!(call("raw", watch.as_mut_ptr()), E_STOPPED);
    assert_eq!((watch, last_error().as_str()), ([0, 1], "stopped"));
    watch[1] = 0;
    assert_eq!(call("elsewhere", watch.as_mut_ptr()), E_IO);
    assert!(last_error().contains("elsewhere"));
    write("raw/players.jsonl", "{\"index\":1}\n{\n");
    assert_eq!(call("raw", watch.as_mut_ptr()), E_FORMAT);
    assert!(last_error().contains("players.jsonl:2: "), "{}", last_error());
    assert_eq!(call("raw", null_mut()), E_ARG);
    assert_eq!(call("raw", watch.as_mut_ptr().cast::<u8>().wrapping_add(1).cast()), E_ARG);
    std::fs::remove_dir_all(&folder.0).unwrap();
}

// --- real world -----------------------------------------------------------------------

const CRAFTERS: u32 = 3000;
const CHESTS: u32 = 1000;

/// 3,000 crafters then 1,000 chests, built and stocked through the ABI.
fn factory(name: &str) -> W {
    let w = real(name);
    let mut seq = 0;
    let mut act = |kind| { seq += 1; w.push(0, 1, seq, kind) };
    for i in 0..CRAFTERS as i32 {
        act(build(["bench-slow", "bench-mid", "bench-quick"][i as usize % 3], i % 60 * 3 - 90, i / 60 * 3 - 75));
    }
    for i in 0..CHESTS as i32 {
        act(build("crate", i % 100 - 50, 80 + i / 100));
    }
    for i in 0..CRAFTERS {
        act(recipe(i, "press-ratchet"));
        act(put(i, role::INPUT, "plate-blank", 20 + i % 80));
    }
    for i in 0..CHESTS {
        act(put(CRAFTERS + i, role::MAIN, "ratchet", 1 + i % 50));
    }
    w.tick();
    w.events();
    w
}

/// Restocks and empties a few machines per tick, and builds and mines a crate.
fn meddle(w: &W, t: u32) {
    let seq = |k: u32| t * 16 + k;
    for k in 0..4 {
        let id = (t * 4 + k) % CRAFTERS;
        let take = ActionKind::TakeStack {
            entity: EntityId(id), role: role::OUTPUT, slot: ANY_SLOT, item: ItemId::NONE, count: 50,
        };
        w.push(0, 2, seq(k * 2), take);
        w.push(0, 2, seq(k * 2 + 1), put(id, role::INPUT, "plate-blank", 60));
    }
    if t % 10 == 0 {
        w.push(0, 2, seq(8), build("bench-quick", 100, 100));
    } else if t % 10 == 5 {
        w.push(0, 2, seq(8), ActionKind::Mine { entity: EntityId(CRAFTERS + CHESTS + t / 10) });
    }
}

#[test]
fn readers_never_block_or_change_the_sim() {
    const TICKS: u32 = 2000;
    // Alone first: the checksum, and the frame that belongs to each tick.
    let alone = factory("alone");
    assert_eq!(alone.view(0, 0, 3), OK);
    let base = unsafe { tp_now(alone.0) };
    let mut frames = vec![];
    for t in 0..TICKS {
        meddle(&alone, t);
        alone.tick();
        let f = alone.raw_frame().unwrap();
        assert_eq!(u64_at(&f, 0), base + t as u64 + 1);
        frames.push(meaning(&f));
    }
    let f = alone.frame().unwrap();
    assert!(u32_at(&f, 16) > 2000, "{} machines in view", u32_at(&f, 16));

    let busy = factory("busy");
    assert_eq!(busy.view(0, 0, 3), OK);
    let done = AtomicBool::new(false);
    // Under load a thread may not get a turn for thousands of ticks, so the
    // ticking starts once every reader has read something.
    let reading = std::sync::atomic::AtomicU32::new(0);
    let (chunks, seen) = std::thread::scope(|s| {
        let chunks = s.spawn(|| {
            let mut n = 0u64;
            let mut buf = vec![0u8; 1 << 16];
            while !done.load(Relaxed) {
                let (cx, cz) = ((n % 7) as i32 - 3, (n / 7 % 7) as i32 - 3);
                let len = busy.chunk_into(cx, cz, &mut buf);
                assert!(len >= 0);
                let count = u32_at(&buf, CHUNK_TILES_BYTES) as usize;
                assert_eq!(len as usize, CHUNK_TILES_BYTES + 20 + count * ENTITY);
                if n == 0 {
                    reading.fetch_add(1, Relaxed);
                }
                n += 1;
            }
            n
        });
        let reader = s.spawn(|| {
            let (mut n, mut last) = (0u64, 0);
            while !done.load(Relaxed) {
                let f = busy.raw_frame().unwrap();
                let tick = u64_at(&f, 0);
                if tick > base {
                    assert_eq!(meaning(&f), frames[(tick - base - 1) as usize], "frame of tick {tick}");
                }
                assert!(tick >= last);
                if last == 0 {
                    reading.fetch_add(1, Relaxed);
                }
                n += (tick != last) as u64;
                last = tick;
            }
            n
        });
        while reading.load(Relaxed) < 2 && !(chunks.is_finished() || reader.is_finished()) {
            std::thread::yield_now();
        }
        for t in 0..TICKS {
            meddle(&busy, t);
            busy.tick();
        }
        done.store(true, Relaxed);
        (chunks.join().unwrap(), reader.join().unwrap())
    });
    assert!(chunks > 0 && seen > 0, "{chunks} chunk queries, {seen} distinct frames");
    assert_eq!(busy.sum(), alone.sum());
    assert_eq!(busy.events(), alone.events());
}

#[test]
fn a_copy_holds_the_world_as_it_was_and_outlives_it() {
    let (now, later) = (Temp::new("copy-now"), Temp::new("copy-later"));
    for w in [demo(), factory("copied")] {
        (0..300).for_each(|_| w.tick());
        w.push(0, 0, 1, ActionKind::Mine { entity: EntityId(5) });
        let mut copy = null_mut();
        assert_eq!(unsafe { tp_world_copy(w.0, &mut copy) }, OK);
        assert_eq!(w.save(now.str()), OK);
        (0..100).for_each(|_| w.tick());
        drop(w);
        let write = |path: &str| unsafe { tp_copy_write(copy, path.as_ptr(), path.len() as u32) };
        assert_eq!(write("/no/such/folder/x"), E_IO);
        assert!(!last_error().contains("folder"), "the text is shown to players: {}", last_error());
        assert_eq!(write(later.str()), OK);
        assert!(std::fs::read(&now.0).unwrap() == std::fs::read(&later.0).unwrap());
        unsafe { tp_copy_free(copy) };
    }
}

#[test]
fn real_world_saves_and_continues_the_same() {
    let (a, file) = (factory("saved"), Temp::new("saved-out"));
    for t in 0..300 {
        meddle(&a, t);
        a.tick();
    }
    // Undrained events, one queued action, and one stamped for later.
    meddle(&a, 300);
    a.push(unsafe { tp_now(a.0) } + 50, 3, 1, ActionKind::Mine { entity: EntityId(5) });
    assert_eq!(a.save(file.str()), OK);
    let b = open_with(tp_world_load, file.str()).unwrap();
    assert_eq!(a.sum(), b.sum());
    for t in 301..700 {
        for w in [&a, &b] {
            meddle(w, t);
            w.tick();
        }
    }
    assert_eq!(a.sum(), b.sum());
    let (ea, eb) = (a.events(), b.events());
    assert!(ea.len() > 2000);
    assert_eq!(ea, eb);
}

/// A chunk of made-up land reads as it will be, before anybody has opened it.
#[test]
fn a_chunk_of_land_reads_the_same_before_it_opens() {
    let world = tp_sim::testing::builder(Arc::new(tp_sim::testing_land::protos()), 7).finish();
    let file = Temp::new("land");
    std::fs::write(&file.0, world.save()).unwrap();
    let w = open_with(tp_world_load, file.str()).unwrap();
    let s = SurfaceId(0);
    w.push(0, HOST, 2, ActionKind::OpenLand { name: "land".into(), land: tp_land::Settings::usual(5_000) });
    w.tick();
    // Its ground, and its ore, behind which come neither wires nor track.
    let parts = |b: &[u8]| {
        let entities = u32_at(b, CHUNK_TILES_BYTES) as usize;
        (b[..CHUNK_TILES_BYTES].to_vec(), entities, b[CHUNK_TILES_BYTES + 4 + entities * ENTITY..].to_vec())
    };
    let all: Vec<_> = (-4..4).flat_map(|z| (-4..4).map(move |x| (x, z))).collect();
    let before: Vec<_> = all.iter().map(|c| parts(&w.chunk(c.0, c.1).unwrap())).collect();
    w.push(1, HOST, 3, ActionKind::OpenChunks { surface: s, chunks: all.clone() });
    (0..40).for_each(|_| w.tick());
    let mut stands = 0;
    for (c, (tiles, none, ore)) in all.iter().zip(before) {
        let now = parts(&w.chunk(c.0, c.1).unwrap());
        assert_eq!((none, &now.0, &now.2), (0, &tiles, &ore), "{c:?}");
        stands += now.1;
    }
    assert!(stands > 20, "{stands} trees");
    assert!(w.events().iter().filter(|e| matches!(e, Event::TilesChanged { .. })).count() >= all.len());
}

#[test]
fn real_entity_detail_chunk_and_stats() {
    let w = real("detail");
    w.push(0, 0, 1, build("bench-mid", 4, 4));
    w.push(0, 0, 2, build("crate", 1, 1));
    w.push(0, 0, 3, recipe(0, "press-ratchet"));
    w.push(0, 0, 4, put(0, role::INPUT, "plate-blank", 40));
    w.push(0, 0, 5, put(1, role::MAIN, "ratchet", 60));
    (0..21).for_each(|_| w.tick());
    // 0.5 s at speed 0.75 is 40 ticks, and the one it started in counts.
    let d = w.entity(0).unwrap();
    assert_eq!(u16_at(&d, 0) as usize, DETAIL_HEAD);
    assert_eq!((d[22], d[23], d[29]), (CLASS_CRAFTER, STATE_WORKING, ENERGY_ELECTRIC));
    assert_eq!(u16_at(&d, 24) as u32, 21 * 65536 / 40);
    assert_eq!(u16_at(&d, 26), protos().recipe("press-ratchet").unwrap().0);
    assert_eq!((u64_at(&d, 40), u64_at(&d, 48)), (40 << 20, 1040));
    assert_eq!(d[39], 3); // input, output, modules
    let input = DETAIL_HEAD;
    assert_eq!((d[input], u16_at(&d, input + 4)), (ROLE_INPUT, 1));
    assert_eq!(u32_at(&d, input + INVENTORY + 4), 38);
    // A crate holds two stacks: 50 and 10.
    let c = w.entity(1).unwrap();
    // One fact, the tick it is told at: `real` has done one, and 21 came here.
    let facts = DETAIL_HEAD + INVENTORY + 4 * SLOT;
    assert_eq!((c.len(), u16_at(&c, facts), u16_at(&c, facts + 2), u64_at(&c, facts + 6)), (facts + 4 + FACT, 1, FACT_TICK, 22));
    assert_eq!(c[DETAIL_HEAD + 1], INV_SETTINGS);
    let slot = |i: usize| u32_at(&c, DETAIL_HEAD + INVENTORY + i * SLOT + 4);
    assert_eq!([slot(0), slot(1), slot(2)], [50, 10, 0]);

    let k = w.chunk(0, 0).unwrap();
    assert_eq!((u16_at(&k, 0), u32_at(&k, CHUNK_TILES_BYTES)), (TILE_NONE, 2));
    let e = CHUNK_TILES_BYTES + 4;
    assert_eq!((u32_at(&k, e), u32_at(&k, e + 6), u32_at(&k, e + 10)), (0, 1408, 1408));
    assert_eq!(w.chunk(900, 0).unwrap().len(), CHUNK_TILES_BYTES + 20);
    assert_eq!(w.chunk(i32::MAX, 0), Err(E_ARG));

    let s = w.query(|w, b, n| unsafe { tp_stats(w, b, n) }).unwrap();
    let stages = u32_at(&s, STATS - 4) as usize;
    assert_eq!(s.len(), STATS + stages * 8);
    assert_eq!((u64_at(&s, 0), u32_at(&s, 8), u64_at(&s, 48)), (22, 2, 21));
    assert!((0..stages).map(|i| u64_at(&s, STATS + i * 8)).sum::<u64>() > 0);
}

#[test]
fn statistics_answer_questions() {
    let w = real("statistics");
    let ask = |q: &str| w.query(|w, b, n| unsafe { tp_statistics(w, q.as_ptr(), q.len() as u32, b, n) });
    let text = |q: &str| String::from_utf8(ask(q).unwrap()).unwrap();
    (0..100).for_each(|_| w.tick());
    let all = text("kind=items&span=1m&points=1");
    assert!(all.starts_with("{\"kind\":\"items\"") && all.contains("\"rows\":[") && all.ends_with('}'), "{all}");
    assert!(text("kind=world").contains("\"surfaces\":["));
    assert_eq!(ask("kind=nonsense").unwrap_err(), E_ARG);
    assert!(last_error().contains("nonsense"), "{}", last_error());
}

#[test]
fn tables_have_every_row() {
    let (w, p) = (real("tables"), protos());
    let lens = [
        (TABLE_TILES, p.tiles.len()),
        (TABLE_ITEMS, p.items.len()),
        (TABLE_ENTITIES, p.entities.len()),
        (TABLE_SURFACES, 1),
        (TABLE_FLUIDS, p.fluids.len()),
        (TABLE_RECIPES, p.recipes.len()),
        (TABLE_QUALITIES, p.qualities.len()),
        (TABLE_RESOURCES, p.resources.len()),
        (TABLE_TECHS, p.techs.len()),
        (TABLE_PLACES, p.signals.places.len()),
        (TABLE_FORCES, 3), // the players' is number two, as in the game
    ];
    for world in [&w, &demo()] {
        for (kind, len) in lens {
            let t = world.table(kind);
            let (mut o, mut n) = (4, 0);
            while o < t.len() {
                o += 2 + u16_at(&t, o) as usize;
                n += 1;
            }
            assert_eq!((o, n), (t.len(), u32_at(&t, 0)), "table {kind}");
            assert!(world.0 != w.0 || n as usize == len);
        }
    }
    assert_eq!(w.query(|w, b, n| unsafe { tp_proto_table(w, 99, b, n) }), Err(E_ARG));
    // The fields of a row, after its name.
    let rows = |kind| {
        let (t, mut o, mut out) = (w.table(kind), 4, vec![]);
        while o < t.len() {
            let end = o + 2 + u16_at(&t, o) as usize;
            out.push(t[o + 4 + u16_at(&t, o + 2) as usize..end].to_vec());
            o = end;
        }
        out
    };
    let (tiles, ents) = (rows(TABLE_TILES), rows(TABLE_ENTITIES));
    let masks = |rows: &[Vec<u8>], o| rows.iter().map(|r| u64_at(r, o)).collect::<Vec<_>>();
    assert_eq!(masks(&tiles, 1), p.tiles.iter().map(|t| t.1.mask).collect::<Vec<_>>());
    assert_eq!(masks(&ents, 18), p.entities.iter().map(|e| e.1.mask).collect::<Vec<_>>());
    assert!(masks(&tiles, 1).iter().any(|m| *m != 0) && masks(&ents, 18).iter().any(|m| *m != 0));
    let row = |name| &ents[p.entity(name).unwrap().idx()];
    assert_eq!(ents.iter().map(|r| r[28]).collect::<Vec<_>>(), p.entities.iter().map(|e| e.1.points().map_or(0xFF, |d| d.0)).collect::<Vec<_>>());
    assert_eq!((row("slatway")[28], row("claw")[28], row("crate")[28]), (0, 8, 0xFF));
    let speeds: Vec<u32> = ents.iter().map(|r| u16_at(r, 26) as u32).collect();
    let belts = p.entities.iter().map(|e| if let tp_sim::proto::EntityData::Belt { speed, .. } = e.1.data { speed } else { 0 });
    assert_eq!(speeds, belts.collect::<Vec<_>>());
    // What it may be built over, and by which quarters the same thing is turned so.
    let over = |rows: &[Vec<u8>]| rows.iter().map(|r| (u16_at(r, 29), r[31])).collect::<Vec<_>>();
    assert_eq!(over(&ents), p.entities.iter().map(|e| (e.1.group, e.1.turns_over())).collect::<Vec<_>>());
    // What reaches beyond it: from where to where an arm swings, how far a belt dives, and whom a mast supplies.
    let around = |name| {
        let r = row(name);
        let side = |o| u16_at(r, o) as i16 as i32;
        let areas: Vec<_> = (0..r[46] as usize).map(|i| (r[47 + i * 9], u32_at(r, 48 + i * 9), u32_at(r, 52 + i * 9))).collect();
        assert_eq!(r.len(), 47 + areas.len() * 9);
        ([side(36), side(38), side(40), side(42)], (r[44], r[45]), areas)
    };
    assert_eq!(around("claw-long"), ([0, -2 * FX, 0, 2 * FX + FX / 5], (0, 0), vec![]));
    assert_eq!(around("slat-dive"), ([0; 4], (5, 0), vec![]));
    assert_eq!(around("mast"), ([0; 4], (0, 0), vec![(AREA_POWER, 7 * FX as u32 / 2, 0)]));
    let wired = |name| row(name)[3] & PF_WIRED != 0;
    assert!(["claw", "auger", "sunplate", "cell", "dynamo"].into_iter().all(wired) && !["mast", "crate", "slatway", "auger-coal"].into_iter().any(wired));
    let dig = around("auger").2;
    assert!(dig.len() == 1 && dig[0].0 == AREA_DIG && dig[0].1 >= 3 * FX as u32 / 2, "{dig:?}");
    assert!(speeds.contains(&8));
    let gives: Vec<(u16, u16)> = ents.iter().map(|r| (u16_at(r, 32), u16_at(r, 34))).collect();
    let mined = p.entities.iter().map(|e| e.1.mined.first().map_or((u16::MAX, 0), |m| (m.item.0, m.min as u16)));
    assert_eq!(gives, mined.collect::<Vec<_>>());
}

#[test]
fn bad_late_and_duplicate_actions_are_reported() {
    let w = real("bad");
    assert_eq!(w.events(), [Event::SurfaceCreated { surface: SurfaceId(0) }]);
    (0..5).for_each(|_| w.tick());
    assert_eq!(w.push_raw(&[1, 2, 3]), E_FORMAT);
    let mut long = Writer::default();
    Action { tick: 0, player: PlayerId(0), seq: 1, kind: ActionKind::Mine { entity: EntityId(0) } }.save(&mut long);
    long.u8(0);
    assert_eq!(w.push_raw(&long.buf), E_FORMAT);
    w.push(2, 4, 1, build("crate", 0, 0));
    w.push(0, 4, 2, build("crate", 0, 0));
    w.push(0, 4, 2, build("crate", 5, 0));
    w.tick();
    let ev = w.events();
    let no = |seq, reason| Event::ActionRejected { player: PlayerId(4), seq, reason };
    assert_eq!(ev[..2], [no(1, REJECT_LATE), no(2, REJECT_DUPLICATE)]);
    assert!(matches!(ev[2..], [Event::EntityBuilt { .. }]));
}

#[test]
fn views_follow_builds_moves_and_removals() {
    let w = real("views");
    let ids = |w: &W| {
        let f = w.frame().unwrap();
        (0..u32_at(&f, 16) as usize).map(|i| u32_at(&f, FLAT_HEADER + i * ANIM)).collect::<Vec<_>>()
    };
    assert_eq!(w.view(0, 0, 0), OK);
    assert_eq!(unsafe { tp_view_set(w.0, 0, 1, 0, 0, 1, 0) }, E_ARG);
    // The first straddles the border of chunks 0 and 1. It belongs to the one
    // with its north-west tile, and only that one shows it.
    w.push(0, 0, 1, build("bench-mid", 30, 0));
    w.push(0, 0, 2, build("bench-mid", 40, 0));
    w.push(0, 0, 3, build("crate", 0, 0));
    w.tick();
    assert_eq!(ids(&w), [0]);
    w.view(1, 0, 0);
    w.tick();
    assert_eq!(ids(&w), [1]);
    for near in [1, 40, u16::MAX] {
        w.view(0, 0, near);
        w.tick();
        assert_eq!(ids(&w), [0, 1]);
    }
    w.push(0, 0, 4, ActionKind::Mine { entity: EntityId(0) });
    w.push(0, 0, 5, build("bench-mid", 30, 0));
    w.tick();
    assert_eq!(ids(&w), [3, 1]);
}

// --- a powered line -----------------------------------------------------------------------

/// Entity numbers of `line`, in building order.
mod part {
    pub const FIRST_BELT: u32 = 0;
    pub const BEND: u32 = 20;
    pub const LAST_BELT: u32 = 29;
    pub const AUGER: u32 = 30;
    pub const CLAW: u32 = 31;
    pub const BENCH: u32 = 32;
    pub const BIN: u32 = 34;
    pub const STUDY: u32 = 35;
    pub const MAST: u32 = 36;
    pub const DYNAMO: u32 = 40;
    pub const CELL: u32 = 41;
    pub const FORK: u32 = 42;
    pub const FEED: u32 = 43;
}

/// An auger digs onto a belt that turns a corner and runs through a splitter; a
/// bin of blanks feeds the belt too, a claw feeds a bench from it, another
/// empties the bench into a bin, and a study has half its packs. A dynamo and a
/// cell run it all through four masts.
fn line(name: &str) -> W {
    let w = bare(name, false);
    let mut seq = 0;
    let mut act = |kind| { seq += 1; w.push(0, 1, seq, kind) };
    act(ActionKind::SetTiles { surface: SurfaceId(0), cx: 0, cy: 0, tiles: vec![tile("turf"); 1024] });
    let ore = (0..25).map(|i| (Pos::new(i % 5, 6 + i / 5), (protos().resource("murk-seam").unwrap(), 1000))).collect();
    act(ActionKind::SetOre { surface: SurfaceId(0), tiles: ore });
    (0..20).for_each(|x| act(build_dir("slatway", x, 10, Dir::E)));
    (0..10).for_each(|y| act(build_dir("slatway", 20, 10 + y, Dir::S)));
    act(build_dir("auger", 1, 7, Dir::S));
    act(build_dir("claw", 12, 9, Dir::S)); // from the belt, up into the bench
    act(build("bench-mid", 11, 6));
    act(build_dir("claw-slow", 14, 7, Dir::W));
    act(build("bin", 15, 7));
    act(build("study", 24, 12));
    for (x, y) in [(5, 9), (14, 9), (21, 13), (10, 11)] {
        act(build("mast", x, y));
    }
    act(build("dynamo", 6, 12));
    act(build("cell", 11, 12));
    act(build_dir("slat-fork", 20, 20, Dir::S));
    act(build("claw", 9, 9)); // onto the far lane, where the auger does not drop
    act(build("bin", 9, 8));
    act(recipe(part::BENCH, "press-ratchet"));
    act(put(44, role::MAIN, "plate-blank", 3000));
    act(put(part::STUDY, role::INPUT, "ratchet", 3));
    act(ActionKind::SetResearch { force: tp_sim::testing::PLAYER, tech: protos().tech("broad-claws").unwrap(), queue: false });
    act(ActionKind::SetFilter { entity: EntityId(part::CLAW), role: role::MAIN, slot: 1, item: protos().item("plate-blank").unwrap() });
    act(ActionKind::SetFilter { entity: EntityId(part::BIN), role: role::MAIN, slot: 39, item: protos().item("ash").unwrap() });
    act(ActionKind::SetBar { entity: EntityId(part::BIN), role: role::MAIN, bar: 20 });
    w
}

/// Head, inventories by role, facts.
struct Detail {
    head: Vec<u8>,
    invs: Vec<(u8, u8, u16, Vec<(u16, u32, u16)>)>,
    facts: Vec<(u16, u8, i64)>,
}
impl Detail {
    fn of(w: &W, id: u32) -> Detail {
        Detail::read(w.entity(id).unwrap())
    }
    fn read(b: Vec<u8>) -> Detail {
        let mut o = DETAIL_HEAD;
        let invs = (0..b[39])
            .map(|_| {
                let (head, n) = (o, u16_at(&b, o + 4) as usize);
                let slot = |i: usize| head + INVENTORY + i * SLOT;
                o = slot(n);
                let slots = (0..n).map(|i| (u16_at(&b, slot(i)), u32_at(&b, slot(i) + 4), u16_at(&b, slot(i) + 8))).collect();
                (b[head], b[head + 1], u16_at(&b, head + 2), slots)
            })
            .collect();
        let n = u16_at(&b, o) as usize;
        Detail::tail(&b);
        let facts = (0..n).map(|i| o + 2 + i * FACT).map(|o| (u16_at(&b, o), b[o + 2], u64_at(&b, o + 4) as i64)).collect();
        Detail { head: b[..DETAIL_HEAD].to_vec(), invs, facts }
    }
    /// The parts after the facts, which have to fill the rest exactly.
    fn tail(b: &[u8]) -> Vec<(u16, Vec<u8>)> {
        let slots = |o: usize| o + INVENTORY + u16_at(b, o + 4) as usize * SLOT;
        let facts = (0..b[39]).fold(DETAIL_HEAD, |o, _| slots(o));
        let mut o = facts + 2 + u16_at(b, facts) as usize * FACT;
        let n = u16_at(b, o);
        o += 2;
        let parts = (0..n).map(|_| {
            let (tag, len) = (u16_at(b, o), u32_at(b, o + 2) as usize);
            o += 6 + len;
            (tag, b[o - len..o].to_vec())
        });
        let parts = parts.collect();
        assert_eq!(b.len(), o);
        parts
    }
    fn inv(&self, role: u8) -> &(u8, u8, u16, Vec<(u16, u32, u16)>) {
        self.invs.iter().find(|i| i.0 == role).unwrap()
    }
    fn fact(&self, key: u16) -> i64 {
        self.facts.iter().find(|f| f.0 == key).unwrap_or_else(|| panic!("no fact {key}")).2
    }
    fn class_state_status(&self) -> (u8, u8, u8) {
        (self.head[22], self.head[23], self.head[56])
    }
}

#[test]
fn every_class_describes_itself() {
    let w = line("classes");
    // Long enough for ore to back up along the whole belt.
    (0..18_000).for_each(|_| w.tick());
    let ev = w.events();
    assert!(!ev.iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{ev:?}");
    let item = |n: &str| protos().item(n).unwrap().0;
    let at = |id| Detail::of(&w, id);

    let d = at(part::AUGER);
    assert_eq!((d.head[22], d.head[29]), (CLASS_DRILL, ENERGY_ELECTRIC));
    assert_eq!((d.fact(FACT_ORE), d.fact(FACT_DROP_ENTITY)), (1, part::FIRST_BELT as i64 + 2));
    let left = d.fact(FACT_ORE_LEFT);
    assert!(left < 25_000 && left > 20_000, "{left}");
    assert_eq!((d.fact(FACT_ORE_KIND), d.fact(FACT_ORE_KIND_LEFT)), (1, left));

    let d = at(part::CLAW);
    assert_eq!(d.head[22], CLASS_INSERTER);
    assert_eq!((d.fact(FACT_PICKUP_ENTITY), d.fact(FACT_DROP_ENTITY)), (part::FIRST_BELT as i64 + 12, part::BENCH as i64));
    assert_eq!((d.fact(FACT_PICKUP_X), d.fact(FACT_PICKUP_Z)), (12 * 256 + 128, 10 * 256 + 128));
    assert_eq!((d.fact(FACT_HAND_SIZE), d.fact(FACT_SWING_TICKS)), (1, 12));
    assert_eq!((d.fact(FACT_HAND_LIMIT), d.fact(FACT_LEAVE_LISTED), d.fact(FACT_LANES)), (0, 0, 3));
    assert_eq!((d.fact(FACT_HAND_MOST), d.fact(FACT_FILTERING)), (1, 0));
    let d = at(part::FORK);
    assert_eq!((d.fact(FACT_IN_SIDE), d.fact(FACT_OUT_SIDE), d.fact(FACT_SPLIT_FILTER)), (2, 2, -1));
    assert!(at(part::DYNAMO).fact(FACT_PRODUCED) > 0);
    let d = at(part::CLAW);
    let filters = d.inv(ROLE_MAIN);
    assert_eq!((filters.1, filters.3.len(), filters.3[1].2), (INV_SETTINGS | INV_READ_ONLY | INV_FILTERS, 5, item("plate-blank")));
    assert_eq!((d.inv(ROLE_HAND).1, d.inv(ROLE_HAND).3.len()), (INV_READ_ONLY, 1));

    let d = at(part::BIN);
    let main = d.inv(ROLE_MAIN);
    assert_eq!((main.1, main.2, main.3[39].2, main.3[0].0), (INV_SETTINGS, 20, item("ash"), item("ratchet")));

    // Four units of one pack each, and only three packs.
    let d = at(part::STUDY);
    assert_eq!(d.class_state_status(), (CLASS_LAB, LAB_WAIT_PACKS, STATUS_WAIT_INPUT));
    assert_eq!((d.fact(FACT_RESEARCH), d.fact(FACT_RESEARCH_PROGRESS)), (0, 49152));

    let d = at(part::MAST);
    assert_eq!((d.head[22], d.facts.iter().filter(|f| f.0 == FACT_NETWORK).count()), (CLASS_POLE, 1));
    assert!(d.facts.iter().filter(|f| f.0 == FACT_WIRE).count() >= 1);
    assert_eq!(d.fact(FACT_NET_SATISFACTION), 65536);
    assert!(d.fact(FACT_NET_DEMAND) > 0 && d.fact(FACT_NET_SUPPLY) >= d.fact(FACT_NET_DEMAND));
    // What each says it draws is what the network is asked for in the next tick, arms at
    // rest included.
    let draw = |id| w.entity(id).map_or(0, |b| u64_at(&b, 48) as i64);
    assert!(draw(part::CLAW) > 0);
    let draws = (0..200).map(draw).sum::<i64>();
    w.tick();
    let d = at(part::MAST);
    assert_eq!(draws, d.fact(FACT_NET_DEMAND));
    let c = at(part::CELL);
    assert_eq!(c.head[22], CLASS_SOURCE);
    assert_eq!((c.fact(FACT_CHARGE), c.fact(FACT_CHARGE_CAPACITY)), (d.fact(FACT_NET_STORED), d.fact(FACT_NET_CAPACITY)));
    assert!(c.fact(FACT_CHARGE) > 0);

    // Belts are full by now: four items per lane and tile, blanks right of ore.
    let d = at(part::BEND - 2);
    assert_eq!((d.head[22], d.fact(FACT_BELT_ITEMS)), (CLASS_BELT, d.inv(ROLE_LANE).3.iter().chain(&d.inv(ROLE_LANE + 1).3).map(|s| s.1 as i64).sum()));
    assert_eq!(d.fact(FACT_BELT_ITEMS), 8);
    let bend = at(part::BEND);
    let lane = |d: &Detail, k: u8| d.inv(ROLE_LANE + k).3.iter().map(|s| s.0).collect::<Vec<_>>();
    assert_eq!((u16_at(&bend.head, 20), at(part::LAST_BELT).fact(FACT_BELT_SPEED)), (SHAPE_BELT_RIGHT, 8));
    assert_eq!((lane(&d, 0), lane(&d, 1)), (lane(&bend, 0), lane(&bend, 1)));
    assert_ne!(lane(&d, 0), lane(&d, 1));
    assert_eq!(at(part::FORK).invs.len(), 4);

    let k = w.chunk(0, 0).unwrap();
    let ore = CHUNK_TILES_BYTES + 4 + u32_at(&k, CHUNK_TILES_BYTES) as usize * ENTITY;
    assert_eq!((u32_at(&k, ore), u16_at(&k, ore + 4), u16_at(&k, ore + 6)), (25, 6 * 32, 1));
    // Three copper wires join the four masts; no rail and no paint.
    let wires = ore + 4 + 25 * ORE;
    let n = u32_at(&k, wires) as usize;
    assert_eq!((k.len(), u64_at(&k, wires + 4 + n * WIRE)), (wires + 12 + n * WIRE, 0));
    let masts = part::MAST..part::MAST + 4;
    for o in (0..n).map(|i| wires + 4 + i * WIRE) {
        let (a, b) = (u32_at(&k, o), u32_at(&k, o + 4));
        assert!(a < b && masts.contains(&a) && masts.contains(&b), "{a} {b}");
        assert_eq!((k[o + 26], k[o + 27]), (WIRE_COPPER, 1));
        assert_eq!(w.entity(a).unwrap()[10..18], k[o + 8..o + 16], "end a");
    }
    assert!(n >= 3);

    // Cut the dynamo off: machines slow, then stop, and say so.
    w.push(0, 1, 9999, ActionKind::Mine { entity: EntityId(part::DYNAMO) });
    w.push(0, 1, 10_000, ActionKind::Mine { entity: EntityId(part::CELL) });
    (0..3).for_each(|_| w.tick());
    let d = at(part::AUGER);
    assert_eq!((d.head[56], u16_at(&d.head, 36)), (STATUS_NO_POWER, 0));
}

/// Between two answers a menu draws its bars on by what it was told: they have to be
/// where the core is. A drill that gives 4.4 for one, whose bonus fills several times
/// within a job, and a bench.
#[test]
fn a_job_goes_on_as_it_was_told() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 7);
    let s = b.surface("", Pos::new(0, 0), Day::default());
    b.force(tp_sim::testing::PLAYER).bonuses.mining_productivity = 34_000;
    (0..25).for_each(|i| b.ore(s, i % 5, 6 + i / 5, protos().resource("murk-seam").unwrap(), 1000));
    let mut world = b.finish();
    tp_sim::testing::free_power(&mut world, s);
    let file = Temp::new("goes-on");
    std::fs::write(&file.0, world.save()).unwrap();
    let w = open_with(tp_world_load, file.str()).unwrap();
    w.push(0, 0, 1, build_dir("auger", 1, 7, Dir::S));
    w.push(0, 0, 2, build("crate", 2, 10));
    w.push(0, 0, 3, build("bench-mid", 10, 4));
    w.push(0, 0, 4, recipe(2, "press-ratchet"));
    w.push(0, 0, 5, put(2, role::INPUT, "plate-blank", 40));
    (0..3).for_each(|_| w.tick());

    // Job and bonus from 0 to 1, whether it works, and the tick.
    let told = |id: u32| {
        let d = Detail::of(&w, id);
        let each = d.facts.iter().find(|f| f.0 == FACT_PRODUCTIVITY).map_or(0.0, |f| f.2 as f64 / 65536.0);
        let speed = (1u64 << 20) as f64 / u64_at(&d.head, 40) as f64 * u16_at(&d.head, 36) as f64 / 65535.0;
        let bars = (u16_at(&d.head, 24) as f64 / 65535.0, u16_at(&d.head, 30) as f64 / 10_000.0);
        (bars, speed, each, d.head[56] == STATUS_WORKING, d.fact(FACT_TICK))
    };
    let (mut seen, mut fills) = ([0; 2], 0);
    for _ in 0..60 {
        let before = [0, 2].map(told);
        let mut last = before[0].0 .1;
        for k in 1..=5 {
            w.tick();
            for (n, id) in [0, 2].into_iter().enumerate() {
                let (then, now) = (before[n], told(id));
                let share = k as f64 * then.1;
                if !then.3 || !now.3 || then.0 .0 + share > 1.0 {
                    continue;
                }
                assert_eq!(now.4, then.4 + k);
                assert!((then.0 .0 + share - now.0 .0).abs() < 1e-3, "{id}, {k} later: {then:?} {now:?}");
                let off = (then.0 .1 + share * then.2 - now.0 .1).rem_euclid(1.0);
                assert!(off.min(1.0 - off) < 2e-3, "{id}, {k} later: {then:?} {now:?}");
                seen[n] += 1;
                if n == 0 {
                    fills += (now.0 .1 < last) as i32;
                    last = now.0 .1;
                }
            }
        }
    }
    assert!(seen[0] > 100 && seen[1] > 100 && fills > 3, "{seen:?} {fills}");
    assert_eq!(Detail::of(&w, 0).fact(FACT_PRODUCTIVITY), 34 * 65536 / 10 + 1);
}

/// The free piece is in the machine from the tick in which its bar empties, wherever
/// in a job that is, and none is lost or given twice in some hundred jobs.
#[test]
fn a_full_bonus_bar_empties_with_its_piece() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 7);
    let s = b.surface("", Pos::new(0, 0), Day::default());
    let press = protos().recipe("press-ratchet").unwrap();
    b.force(tp_sim::testing::PLAYER).bonuses.add_recipe(press, 3_000);
    let mut world = b.finish();
    tp_sim::testing::free_power(&mut world, s);
    let file = Temp::new("bonus-piece");
    std::fs::write(&file.0, world.save()).unwrap();
    let w = open_with(tp_world_load, file.str()).unwrap();
    w.push(0, 0, 1, build("bench-mid", 10, 4));
    w.push(0, 0, 2, recipe(0, "press-ratchet"));
    w.tick();
    // Job, bonus and what lies in the output.
    let told = || {
        let d = w.entity(0).unwrap();
        let out = DETAIL_HEAD + INVENTORY + SLOT;
        assert_eq!(d[out], ROLE_OUTPUT);
        (u16_at(&d, 24), u16_at(&d, 30), u32_at(&d, out + INVENTORY + 4))
    };
    let (mut seq, mut jobs, mut free, mut inside, mut had) = (2, 0, 0, 0, told());
    for k in 0..16_000u64 {
        // Taken and refilled between two looks, so that nothing else changes the number.
        if k % 377 == 0 {
            seq += 2;
            w.push(k + 1, 0, seq, put(0, role::INPUT, "plate-blank", 40));
            w.push(k + 1, 0, seq + 1, ActionKind::TakeStack { entity: EntityId(0), role: role::OUTPUT, slot: ANY_SLOT, item: ItemId::NONE, count: 1000 });
            w.tick();
            had = told();
            continue;
        }
        w.tick();
        let now = told();
        let (job, fill) = ((now.0 < had.0) as u32, (now.1 < had.1) as u32);
        assert_eq!(now.2 - had.2, job + fill, "{k}: {had:?} {now:?}");
        (jobs, free, inside) = (jobs + job, free + fill, inside + (fill > job) as u32);
        had = now;
    }
    assert!(jobs > 300 && free.abs_diff(jobs * 3 / 10) <= 5 && inside > 50, "{jobs} {free} {inside}");
}

struct Item {
    x: i32,
    z: i32,
    item: u16,
    v: (i32, i32),
}
fn items(f: &[u8]) -> Vec<Item> {
    (0..u32_at(f, 8) as usize)
        .map(|i| FLAT_HEADER + i * BELT_ITEM)
        .map(|o| {
            assert_eq!((u16_at(f, o + 8), f[o + 13]), (BELT_ITEM_Y as u16, 1));
            let v = (f[o + 14] as i8 as i32, f[o + 15] as i8 as i32);
            Item { x: u32_at(f, o) as i32, z: u32_at(f, o + 4) as i32, item: u16_at(f, o + 10), v }
        })
        .collect()
}

#[test]
fn frames_carry_belts_arms_and_machines() {
    let w = line("frames");
    assert_eq!(w.view(0, 0, 0), OK);
    let (mut last, mut followed, mut turned, mut loads) = (vec![], 0, 0, 0);
    let (mut rot, mut phases) = (None::<u16>, [false; 4]);
    for t in 0..1200 {
        w.tick();
        let f = w.frame().unwrap();
        let (n, arms, anims) = (u32_at(&f, 8) as usize, u32_at(&f, 12) as usize, u32_at(&f, 16));
        assert_eq!(f.len(), FLAT_HEADER + n * BELT_ITEM + arms * ARM + anims as usize * ANIM);
        assert!(t < 1 || (arms, anims) == (3, 3), "{arms} arms and {anims} machines in tick {t}");
        // Every item that moved is where one of its kind was, plus its velocity.
        let now = items(&f);
        for i in &now {
            let from = (i.x - i.v.0, i.z - i.v.1);
            let straight = i.v.0 == 0 || i.v.1 == 0;
            if i.v != (0, 0) && straight {
                // Within a unit where it left or entered the bend.
                let near = |p: &Item| p.item == i.item && (p.x - from.0).abs() <= 8 && (p.z - from.1).abs() <= 8;
                let exact = |p: &Item| p.item == i.item && (p.x, p.z) == from;
                followed += last.iter().any(exact) as u32;
                assert!(last.iter().any(near) || i.v.0.abs() + i.v.1.abs() < 8 || fresh(i), "tick {t}: from nowhere at {} {}", i.x, i.z);
            }
            turned += !straight as u32;
        }
        last = now;
        if t >= 1 {
            // In tile order, not by number.
            let arm = |id| (0..arms).map(|i| FLAT_HEADER + n * BELT_ITEM + i * ARM).find(|&o| u32_at(&f, o) == id);
            assert!(arm(part::FEED).is_some());
            let o = arm(part::CLAW).unwrap();
            let (r, held, state) = (u16_at(&f, o + 12), f[o + 19], f[o + 20]);
            assert_eq!(held > 0, u16_at(&f, o + 16) != NO_ITEM);
            phases[state as usize] = true;
            if let Some(before) = rot {
                let step = (r.wrapping_sub(before) as i16).unsigned_abs();
                loads += (step > 0) as u32;
                // A twenty-fifth of a turn a tick, and it arrives with two to go.
                assert!(step as u32 <= 2 * 65536 / 25 + 1, "an arm jumped {step}");
            }
            rot = Some(r);
        }
    }
    assert!(followed > 5000 && turned > 50, "{followed} followed, {turned} on the bend");
    assert!(loads > 50 && phases[ARM_TO_DROP as usize] && phases[ARM_AT_PICKUP as usize], "{loads} {phases:?}");
}

/// Just put down by the auger or a claw, or changing sides in the splitter.
fn fresh(i: &Item) -> bool {
    [(2, 10), (9, 10), (20, 20), (21, 20)].contains(&(i.x.div_euclid(FX), i.z.div_euclid(FX)))
}

#[test]
fn readers_do_not_disturb_a_powered_line() {
    const TICKS: usize = 2000;
    let alone = line("line-alone");
    alone.view(0, 0, 1);
    let mut frames = vec![0; TICKS + 1];
    for t in 1..=TICKS {
        alone.tick();
        let f = alone.raw_frame().unwrap();
        frames[(u64_at(&f, 0) - 1) as usize] = meaning(&f);
        assert_eq!(u64_at(&f, 0), t as u64 + 1);
    }
    let busy = line("line-busy");
    busy.view(0, 0, 1);
    busy.tick(); // so that everything is built
    let done = AtomicBool::new(false);
    // Under load a thread may not get a turn for thousands of ticks, so the
    // ticking starts once every reader has read something.
    let reading = std::sync::atomic::AtomicU32::new(0);
    std::thread::scope(|s| {
        let chunks = s.spawn(|| {
            let (mut n, mut buf) = (0u32, vec![0; 1 << 16]);
            while !done.load(Relaxed) {
                assert!(busy.chunk_into(n as i32 % 3 - 1, 0, &mut buf) > 0);
                if n == 0 {
                    reading.fetch_add(1, Relaxed);
                }
                n += 1;
            }
            n
        });
        let details = s.spawn(|| {
            let (mut n, mut buf) = (0u32, vec![0; 1 << 12]);
            while !done.load(Relaxed) {
                let len = busy.entity_into(n % 45, &mut buf);
                assert!(len >= 0, "{len}");
                if len >= 0 {
                    Detail::read(buf[..len as usize].to_vec());
                }
                if n == 0 {
                    reading.fetch_add(1, Relaxed);
                }
                n += 1;
            }
            n
        });
        let reader = s.spawn(|| {
            let (mut seen, mut last) = (0, 0);
            while !done.load(Relaxed) {
                let f = busy.raw_frame().unwrap();
                let tick = u64_at(&f, 0);
                if tick > 1 {
                    assert_eq!(meaning(&f), frames[tick as usize - 1], "frame of tick {tick}");
                }
                if last == 0 {
                    reading.fetch_add(1, Relaxed);
                }
                seen += (tick != last) as u32;
                last = tick;
            }
            seen
        });
        while reading.load(Relaxed) < 3 && !(chunks.is_finished() || details.is_finished() || reader.is_finished()) {
            std::thread::yield_now();
        }
        (1..TICKS).for_each(|_| busy.tick());
        done.store(true, Relaxed);
        let n = [chunks.join().unwrap(), details.join().unwrap(), reader.join().unwrap()];
        // How often each got its turn is up to the machine's load.
        assert!(n.iter().all(|&n| n > 0), "{n:?}");
    });
    assert_eq!(busy.sum(), alone.sum());
    assert_eq!(busy.events(), alone.events());
}

#[test]
fn each_player_has_the_force_the_world_gives_it() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.default_force(ForceId(2));
    b.player(PlayerId(7), ForceId(0));
    b.player(PlayerId(8), ForceId(1));
    let file = Temp::new("sides");
    std::fs::write(&file.0, b.finish().save()).unwrap();
    let w = open_with(tp_world_load, file.str()).unwrap();
    let of = |p| unsafe { tp_player_force(w.0, p) };
    assert_eq!([of(7), of(8), of(1), of(u16::MAX)], [0, 1, 2, 2]);
    assert_eq!(unsafe { tp_player_force(std::ptr::null_mut(), 7) }, E_ARG);
}

/// Poles report what their network does, on the player's own factory. Before
/// the first tick after an import nothing has flowed yet.
#[test]
fn poles_of_the_real_world_report_their_network() {
    let Some(bundle) = export() else { return eprintln!("skipped: no bundle") };
    let mut world = tp_import::load_bundle(bundle).unwrap();
    let poles = |w: &tp_sim::World| {
        let mut all = vec![];
        w.visit_entities(SurfaceId(0), tp_sim::surface::TileRect { x0: -20_000, y0: -20_000, w: 40_000, h: 40_000 }, |e, c| {
            if c == Class::Pole {
                all.push(e);
            }
        });
        all.sort_unstable();
        all
    };
    let ids = poles(&world);
    let read = |r: &real::Real, id: EntityId| {
        let d = Detail::read(crate::backend::Core::entity(r, id.0).unwrap());
        [d.fact(FACT_NETWORK), d.fact(FACT_NET_DEMAND), d.fact(FACT_NET_SUPPLY)]
    };
    let before = real::Real::new(tp_sim::World::load(&world.save()).unwrap());
    assert!(ids.iter().all(|p| read(&before, *p)[1..] == [0, 0]));
    (0..5).for_each(|_| world.tick());
    let after = real::Real::new(world);
    let mut nets = std::collections::BTreeMap::new();
    for p in &ids {
        let [n, want, got] = read(&after, *p);
        nets.entry(n).or_insert((0, p.0, want, got)).0 += 1;
    }
    let idle: usize = nets.values().filter(|n| n.2 == 0).map(|n| n.0).sum();
    eprintln!("{} poles in {} networks; {idle} in networks nothing draws from; first pole {:?} {:?}", ids.len(), nets.len(), ids[0], read(&after, ids[0]));
    nets.iter().filter(|n| n.1 .0 > 20 || n.1 .2 > 0).for_each(|n| eprintln!("  network {} (poles, first, wants, gets) {:?}", n.0, n.1));
    let main = nets.values().max_by_key(|n| n.0).unwrap();
    assert!(main.2 > 0 && main.3 > 0, "{main:?}");

    // What the machines say they draw is what all networks are asked for.
    let world = &after.world;
    let power = world.grid().power();
    let asked: u64 = power.networks().map(|n| power.demand(n).iter().sum::<u64>()).sum();
    let mut said = std::collections::BTreeMap::new();
    for id in (0..world.entities().next_id().0).map(EntityId).filter(|id| !world.networks_of(*id).is_empty()) {
        let b = crate::backend::Core::entity(&after, id.0).unwrap();
        *said.entry(b[22]).or_insert(0) += u64_at(&b, 48);
    }
    eprintln!("drawn by class, micro-joules per tick: {said:?}; asked for {asked}");
    let off = said.values().sum::<u64>().abs_diff(asked);
    assert!(off < asked / 1_000_000, "{off} of {asked}");
}

/// The world `PartTest.java` and the client test of circuit screens open:
/// every circuit device in a row, wired in red to a constant combinator.
#[test]
fn java_circuit_fixture_is_current() {
    use tp_circuit::{Entry, Op, Operand, Params, Section};
    let w = fixture("circuits.tps", || {
        let mut w = tp_sim::testing::builder(Arc::new(tp_sim::testing_circuits::protos()), 7).finish();
        let mut seq = 0;
        let mut act = |w: &mut World, kind| {
            seq += 1;
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind }).unwrap();
        };
        act(&mut w, ActionKind::CreateSurface {});
        w.tick();
        tp_sim::testing::free_power(&mut w, SurfaceId(0));
        for c in 0..36 {
            act(&mut w, ActionKind::SetTiles { surface: SurfaceId(0), cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![tile("turf"); 1024] });
        }
        let row = ["teller", "reckoner", "judge", "picker", "glim", "breaker", "klaxon", "slate", "crate"];
        for (i, name) in row.iter().enumerate() {
            let proto = w.protos().entity(name).unwrap();
            let (pw, ph) = w.protos().entities[proto.idx()].size(Dir::N);
            let pos = Pos::new(i as i32 * 3 * FX + pw * FX / 2, ph * FX / 2);
            act(&mut w, ActionKind::Build { surface: SurfaceId(0), proto, pos, dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        w.tick();
        let sig = |w: &World, n: &str| w.protos().signals.named(n);
        let (a, b) = (sig(&w, "sig-a"), sig(&w, "sig-b"));
        let values: Vec<Entry> = vec![(a, 7), (b, -1200)];
        act(&mut w, ActionKind::SetCombinator { entity: EntityId(0), params: Params::Constant { enabled: true, sections: vec![Section { active: true, values }] } });
        let sum = Params::Arithmetic { first: Operand::signal(a), op: Op::Mul, second: Operand::constant(3), output: sig(&w, "sig-c") };
        act(&mut w, ActionKind::SetCombinator { entity: EntityId(1), params: sum });
        // From neighbour to neighbour, to stay in reach.
        for i in 1..row.len() as u32 {
            act(&mut w, ActionKind::WireSignal { a: (EntityId(i - 1), 0), b: (EntityId(i), 0), green: false, on: true });
        }
        w.tick();
        let file = Temp::new("circuits-fixture");
        std::fs::write(&file.0, w.save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    let refused = w.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count();
    assert_eq!(refused, 0);
    // The parts of a combinator that is wired: what it does, and its network.
    let b = w.entity(1).unwrap();
    let tail = Detail::tail(&b);
    let tags: Vec<u16> = tail.iter().map(|p| p.0).collect();
    assert_eq!(tags, [PART_COMBINATOR, PART_SIGNALS, PART_DEVICE]);
}

/// The world the client test of wires by hand opens: things that take wires, under the names our models have, so that they look like
/// themselves. In a row, three tiles apart, each wired in red to the one before it, then two poles and a chest far off. To the north, two
/// of every kind of pole with all three wires between them, and one more medium pole north of the last.
#[test]
fn java_wires_fixture_is_current() {
    use tp_sim::proto::Table;
    let looks = [("teller", "constant-combinator"), ("reckoner", "arithmetic-combinator"), ("judge", "decider-combinator"), ("picker", "selector-combinator"),
        ("glim", "small-lamp"), ("breaker", "power-switch"), ("klaxon", "programmable-speaker"), ("mast", "medium-electric-pole"), ("crate", "iron-chest")];
    let w = fixture("wires.tps", || {
        let mut p = tp_sim::testing_circuits::protos();
        let rows = p.entities.iter().map(|(n, e)| {
            let look = looks.iter().find(|l| l.0 == n).map_or(n, |l| l.1);
            (look.to_string(), tp_sim::proto::EntityProto { w: if n == "breaker" { 2 } else { e.w }, ..e.clone() })
        });
        let mut rows: Vec<_> = rows.collect();
        let mast = rows.iter().find(|r| r.0 == "medium-electric-pole").unwrap().1.clone();
        for (name, size) in [("small-electric-pole", 1), ("big-electric-pole", 2), ("substation", 2)] {
            rows.push((name.to_string(), tp_sim::proto::EntityProto { w: size, h: size, ..mast.clone() }));
        }
        // To have in hand behind a wire, and to pick. Its name is the last of all, so that no other item gets another id.
        rows.sort_by(|a, b| a.0.cmp(&b.0));
        let at = rows.iter().position(|r| r.0 == "medium-electric-pole").unwrap();
        let mut items: Vec<_> = p.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
        items.push(("yard-pole".to_string(), tp_sim::proto::ItemProto { stack_size: 50, places: EntityProtoId(at as u16), ..Default::default() }));
        p.items = Table::new(items).unwrap();
        p.entities = Table::new(rows).unwrap();
        p.index();
        let mut w = tp_sim::testing::builder(Arc::new(p), 7).finish();
        let mut seq = 0;
        let mut act = |w: &mut World, kind| {
            seq += 1;
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind }).unwrap();
        };
        act(&mut w, ActionKind::CreateSurface {});
        w.tick();
        tp_sim::testing::free_power(&mut w, SurfaceId(0));
        for c in 0..36 {
            act(&mut w, ActionKind::SetTiles { surface: SurfaceId(0), cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![tile("turf"); 1024] });
        }
        for (i, (x, z)) in [(0, 0), (3, 0), (6, 0), (9, 0), (12, 0), (15, 0), (19, 0), (13, 4), (18, 4), (25, 0)].into_iter().enumerate() {
            let name = looks[[0, 1, 2, 3, 4, 5, 6, 7, 7, 8][i]].1;
            let proto = w.protos().entity(name).unwrap();
            let (pw, ph) = w.protos().entities[proto.idx()].size(Dir::N);
            let pos = Pos::new(x * FX + pw * FX / 2, z * FX + ph * FX / 2);
            act(&mut w, ActionKind::Build { surface: SurfaceId(0), proto, pos, dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        w.tick();
        for i in 1..7 {
            act(&mut w, ActionKind::WireSignal { a: (EntityId(i - 1), 0), b: (EntityId(i), 0), green: false, on: true });
        }
        let poles = [("small-electric-pole", 0, -10), ("small-electric-pole", 6, -10), ("medium-electric-pole", 14, -10), ("medium-electric-pole", 20, -10),
            ("big-electric-pole", 0, -24), ("big-electric-pole", 8, -24), ("substation", 16, -24), ("substation", 24, -24), ("medium-electric-pole", 20, -16)];
        for (name, x, z) in poles {
            let proto = w.protos().entity(name).unwrap();
            let half = w.protos().entities[proto.idx()].w as i32 * FX / 2;
            let pos = Pos::new(x * FX + half, z * FX + half);
            act(&mut w, ActionKind::Build { surface: SurfaceId(0), proto, pos, dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        w.tick();
        for (a, b) in [(10, 11), (12, 13), (14, 15), (16, 17), (13, 18)].map(|(a, b)| ((EntityId(a), 0), (EntityId(b), 0))) {
            act(&mut w, ActionKind::WireCopper { a, b, on: true });
            for green in [false, true] {
                act(&mut w, ActionKind::WireSignal { a, b, green, on: true });
            }
        }
        w.tick();
        let file = Temp::new("wires-fixture");
        std::fs::write(&file.0, w.save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    let refused = w.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count();
    assert_eq!(refused, 0);
}

/// The world the client test of copied settings opens, with things that look like themselves in a row from the west: a machine that
/// makes ratchets, three that make nothing yet, an arm, a chest that robots fill, a lamp and a pole.
#[test]
fn java_copying_fixture_is_current() {
    use tp_sim::proto::Table;
    let looks = [("bench-mid", "assembling-machine-2"), ("claw", "fast-inserter"), ("glim", "small-lamp"), ("mast", "medium-electric-pole")];
    let w = fixture("copying.tps", || {
        let mut p = tp_sim::testing_circuits::protos();
        let rows = p.entities.iter().map(|(n, e)| (looks.iter().find(|l| l.0 == n).map_or(n, |l| l.1).to_string(), e.clone()));
        let mut rows: Vec<_> = rows.collect();
        let mut chest = rows.iter().find(|r| r.0 == "crate").unwrap().1.clone();
        chest.data = tp_sim::proto::EntityData::Chest { slots: 48, logistic: 5 };
        rows.push(("requester-chest".to_string(), chest));
        // To have in hand. Its name is the last of all, so that no other item gets another id.
        rows.sort_by(|a, b| a.0.cmp(&b.0));
        let at = rows.iter().position(|r| r.0 == "medium-electric-pole").unwrap();
        let mut items: Vec<_> = p.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
        items.push(("yard-pole".to_string(), tp_sim::proto::ItemProto { stack_size: 50, places: EntityProtoId(at as u16), ..Default::default() }));
        p.items = Table::new(items).unwrap();
        p.entities = Table::new(rows).unwrap();
        p.index();
        let mut w = tp_sim::testing::builder(Arc::new(p), 7).finish();
        let mut seq = 0;
        let mut act = |w: &mut World, kind| {
            seq += 1;
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind }).unwrap();
        };
        act(&mut w, ActionKind::CreateSurface {});
        w.tick();
        tp_sim::testing::free_power(&mut w, SurfaceId(0));
        for c in 0..36 {
            act(&mut w, ActionKind::SetTiles { surface: SurfaceId(0), cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![tile("turf"); 1024] });
        }
        let row = [("assembling-machine-2", 0), ("assembling-machine-2", 4), ("assembling-machine-2", 8), ("assembling-machine-2", 12),
            ("fast-inserter", 16), ("requester-chest", 18), ("small-lamp", 20), ("medium-electric-pole", 22)];
        for (name, x) in row {
            let proto = w.protos().entity(name).unwrap();
            let (pw, ph) = w.protos().entities[proto.idx()].size(Dir::N);
            let pos = Pos::new(x * FX + pw * FX / 2, ph * FX / 2);
            act(&mut w, ActionKind::Build { surface: SurfaceId(0), proto, pos, dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        w.tick();
        let recipe = RecipeId(w.protos().recipes.find("press-ratchet").unwrap() as u16);
        act(&mut w, ActionKind::SetRecipe { entity: EntityId(0), recipe, quality: tp_sim::testing::PLAIN });
        w.tick();
        let file = Temp::new("copying-fixture");
        std::fs::write(&file.0, w.save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    let refused = w.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count();
    assert_eq!(refused, 0);
}

/// The world of the window test of what is planned: a row in which all but one machine and a chest were destroyed and are to be built
/// again, a machine with a recipe, an arm, a lamp and two poles with wires, and one more lamp; the chest is to be taken away.
#[test]
fn java_plans_fixture_is_current() {
    use tp_sim::proto::{ItemProto, Table};
    let looks = [("bench-mid", "assembling-machine-2"), ("claw", "fast-inserter"), ("glim", "small-lamp"), ("mast", "medium-electric-pole"), ("crate", "steel-chest")];
    let row = [("assembling-machine-2", 0), ("fast-inserter", 4), ("steel-chest", 6), ("small-lamp", 8), ("medium-electric-pole", 10),
        ("medium-electric-pole", 14), ("small-lamp", 16), ("assembling-machine-2", 18)];
    let w = fixture("plans.tps", || {
        let mut p = tp_sim::testing_circuits::protos();
        let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (looks.iter().find(|l| l.0 == n).map_or(n, |l| l.1).to_string(), e.clone())).collect();
        rows.sort_by(|a, b| a.0.cmp(&b.0));
        p.entities = Table::new(rows).unwrap();
        p.index();
        let mut p = tp_sim::testing_combat::add(p);
        // What builds them. Their names are the last of all, so that no other item gets another id.
        let mut items: Vec<_> = p.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
        for (_, name) in looks {
            items.push((format!("zzzz-{name}"), ItemProto { stack_size: 50, places: p.entity(name).unwrap(), ..Default::default() }));
        }
        p.items = Table::new(items).unwrap();
        p.index();
        let mut w = tp_sim::testing::builder(Arc::new(p), 7).finish();
        let mut seq = 0;
        let mut act = |w: &mut World, kind| {
            seq += 1;
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq, kind }).unwrap();
        };
        act(&mut w, ActionKind::CreateSurface {});
        w.tick();
        tp_sim::testing::free_power(&mut w, SurfaceId(0));
        for c in 0..36 {
            act(&mut w, ActionKind::SetTiles { surface: SurfaceId(0), cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![tile("turf"); 1024] });
        }
        for (name, x) in row {
            let proto = w.protos().entity(name).unwrap();
            let (pw, ph) = w.protos().entities[proto.idx()].size(Dir::N);
            let pos = Pos::new(x * FX + pw * FX / 2, ph * FX / 2);
            act(&mut w, ActionKind::Build { surface: SurfaceId(0), proto, pos, dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        w.tick();
        let recipe = RecipeId(w.protos().recipes.find("press-ratchet").unwrap() as u16);
        act(&mut w, ActionKind::SetRecipe { entity: EntityId(0), recipe, quality: tp_sim::testing::PLAIN });
        act(&mut w, ActionKind::SetInserter { entity: EntityId(1), limit: 2, leave_listed: false, lanes: 0 });
        act(&mut w, ActionKind::WireSignal { a: (EntityId(3), 0), b: (EntityId(4), 0), green: true, on: true });
        act(&mut w, ActionKind::WireSignal { a: (EntityId(4), 0), b: (EntityId(5), 0), green: true, on: true });
        act(&mut w, ActionKind::SetRebuild { force: tp_sim::testing::PLAYER, on: true });
        act(&mut w, ActionKind::MarkDeconstruct { entity: EntityId(2), on: true });
        w.tick();
        for entity in [0, 1, 3, 4, 5, 6].map(EntityId) {
            act(&mut w, ActionKind::DebugDamage { entity, kind: 0, amount: 1_000_000 });
        }
        w.tick();
        let file = Temp::new("plans-fixture");
        std::fs::write(&file.0, w.save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    let refused = w.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count();
    let planned = w.query(|w, b, n| unsafe { tp_query_planned(w, 0, 0, 0, b, n) }).unwrap();
    assert_eq!((refused, u32_at(&planned, 0), u32_at(&planned, 4 + 6 * PLANNED)), (0, 6, 1));
}

/// What is said of a wire in hand, byte for byte.
#[test]
fn a_wire_in_hand_is_told_where_it_can_go() {
    let bytes = include_bytes!("../../../mod/src/test/resources/circuits.tps");
    let file = Temp::new("wiring");
    std::fs::write(&file.0, bytes).unwrap();
    let w = open_with(tp_world_load, file.str()).unwrap();
    let ask = |kind: u8, from: u32, to: u32| {
        let mut buf = [0u8; 256];
        let n = unsafe { tp_query_wiring(w.0, kind as u32, from, to, buf.as_mut_ptr(), 256) };
        assert!(n >= 0, "{n}: {}", last_error());
        let b = &buf[..n as usize];
        let count = u32_at(b, 8) as usize;
        assert_eq!(b.len(), WIRING_HEADER + count * WIRING_PLACE);
        let places: Vec<_> = (0..count).map(|i| WIRING_HEADER + i * WIRING_PLACE).map(|o| {
            ((b[o], b[o + 1], b[o + 2]), [4, 8, 12, 16].map(|k| u32_at(b, o + k) as i32))
        }).collect();
        ([u32_at(b, 0), u32_at(b, 4)], places)
    };
    let nine = 9 * FX as u32;
    // Nothing chosen yet: only where. A combinator takes in at its back, the south.
    assert_eq!(ask(WIRE_RED, NO_ENTITY, 1), ([0, 0], vec![((0, 0, 0), [768, 256, 256, 256]), ((1, 0, 0), [768, 0, 256, 256])]));
    // From the constant combinator: wired to the input in red, not in green.
    let sides = |a: (_, Vec<((u8, u8, u8), [i32; 4])>)| a.1.iter().map(|p| p.0).collect::<Vec<_>>();
    let red = ask(WIRE_RED, 0, 1);
    assert_eq!(red.0, [nine, nine]);
    assert_eq!(sides(red), [(0, WIRING_THERE, WIRING_NO), (1, WIRING_FREE, WIRING_NO)]);
    assert_eq!(sides(ask(WIRE_GREEN, 0, 1)), [(0, WIRING_FREE, WIRING_NO), (1, WIRING_FREE, WIRING_NO)]);
    // Seen from both of its ends, and one of them itself.
    assert_eq!(sides(ask(WIRE_GREEN, 1, 1)), [(0, WIRING_NO, WIRING_FREE), (1, WIRING_FREE, WIRING_NO)]);
    // Eight times three tiles off.
    assert_eq!(sides(ask(WIRE_RED, 0, 8)), [(0, WIRING_FAR, WIRING_NO)]);
    // Copper only at the switch, left and right.
    assert_eq!(ask(WIRE_COPPER, NO_ENTITY, 5).1.iter().map(|p| (p.0 .0, p.1[0])).collect::<Vec<_>>(), [(0, 15 * 256), (1, 15 * 256 + 128)]);
    assert_eq!(ask(WIRE_COPPER, NO_ENTITY, 1).1, []);
    let none = |kind, to| unsafe { tp_query_wiring(w.0, kind, NO_ENTITY, to, std::ptr::null_mut(), 0) };
    assert_eq!([none(0, 999), none(3, 1)], [E_NOT_FOUND, E_ARG]);
}

/// The snapshot `PartTest.java` reads the open recipes from: of two that new games
/// lack, one is researched.
#[test]
fn java_recipes_fixture_is_current() {
    use tp_sim::proto::{Table, TechEffect};
    let w = fixture("recipes.tps", || {
        let mut p = protos();
        let locked = ["string-beads", "sift-ash"].map(|n| {
            assert!(p.recipes.edit(n, |r| r.enabled = false));
            p.recipe(n).unwrap()
        });
        let mut techs: Vec<_> = p.techs.iter().map(|(n, t)| (n.to_string(), t.clone())).collect();
        (0..2).for_each(|i| techs[i].1.effects.push(TechEffect::UnlockRecipe { recipe: locked[i] }));
        p.techs = Table::new(techs).unwrap();
        p.index();
        let mut b = tp_sim::testing::builder(Arc::new(p), 1);
        let s = b.surface("", Pos::new(0, 0), Day::default());
        b.force(tp_sim::testing::PLAYER).levels[0] = 1;
        for (name, x) in [("bench-mid", 0), ("crate", 4)] {
            let ActionKind::Build { proto, pos, dir, quality, force, .. } = build(name, x, 0) else { unreachable!() };
            b.entity(tp_sim::EntityInfo { pos, proto, surface: s, dir, quality, force }).unwrap();
        }
        let file = Temp::new("recipes-fixture");
        std::fs::write(&file.0, b.finish().save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    let open = |id| Detail::tail(&w.entity(id).unwrap()).into_iter().find(|p| p.0 == PART_RECIPES).map(|p| p.1);
    let ids = open(0).unwrap();
    assert_eq!(ids.len(), 4 + 2 * u32_at(&ids, 0) as usize);
    let has = |n: &str| (4..ids.len()).step_by(2).any(|o| u16_at(&ids, o) == protos().recipe(n).unwrap().0);
    assert_eq!(["press-ratchet", "string-beads", "sift-ash"].map(has), [true, true, false]);
    assert_eq!(open(1), None);
}

/// The snapshot `PoweredLineTest.java` opens.
#[test]
fn java_line_fixture_is_current() {
    let w = fixture("line.tps", || {
        let w = line("line-fixture");
        (0..299).for_each(|_| w.tick());
        w.events();
        w
    });
    assert_eq!(unsafe { tp_now(w.0) }, 300);
    assert_eq!(Detail::of(&w, part::AUGER).head[22], CLASS_DRILL);
}

#[test]
fn any_surface_can_be_viewed_and_queried() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 1);
    for (i, name) in ["home", "", "moon"].iter().enumerate() {
        let s = b.surface(name, Pos::new(i as i32 * 256 * 10, -256), Day::default());
        b.free_power(s);
        for k in 0..=i as i32 {
            let ActionKind::Build { proto, pos, dir, quality, force, .. } = build("bench-mid", k * 4, 0) else { unreachable!() };
            b.entity(tp_sim::EntityInfo { pos, proto, surface: s, dir, quality, force }).unwrap();
        }
    }
    let file = Temp::new("surfaces");
    std::fs::write(&file.0, b.finish().save()).unwrap();
    let w = open_with(tp_world_load, file.str()).unwrap();
    let day = Day { phase: 1 << 22, length: 5000, ..Default::default() };
    w.push(0, 0, 0, ActionKind::SetDay { surface: SurfaceId(1), day });
    w.tick();
    w.tick();
    let t = w.table(TABLE_SURFACES);
    let mut days = vec![];
    let mut rows = vec![];
    let mut o = 4;
    while o < t.len() {
        let (len, n) = (u16_at(&t, o) as usize, u16_at(&t, o + 2) as usize);
        let at = o + 4 + n;
        rows.push((String::from_utf8(t[o + 4..at].to_vec()).unwrap(), u32_at(&t, at) as i32, u32_at(&t, at + 4) as i32));
        days.push((u32_at(&t, at + 8), u32_at(&t, at + 12)));
        o += 2 + len;
    }
    assert_eq!(rows, [("home".into(), 0, -1), ("surface-1".into(), 10, -1), ("moon".into(), 20, -1)]);
    assert_eq!(days, [(0, 0), (1 << 22, 5000), (0, 0)]);
    for s in 0..3u16 {
        let k = w.query(|w, b, n| unsafe { tp_query_chunk(w, s, 0, 0, b, n) }).unwrap();
        assert_eq!(u32_at(&k, CHUNK_TILES_BYTES), s as u32 + 1);
        assert_eq!(unsafe { tp_view_set(w.0, 0, s, 0, 0, 1, 0) }, OK);
        w.tick();
        assert_eq!(u32_at(&w.frame().unwrap(), 16), s as u32 + 1);
        let last = (0..=s as u32).sum::<u32>() + s as u32;
        assert_eq!(u16_at(&w.entity(last).unwrap(), 2), s);
    }
    assert_eq!(unsafe { tp_view_set(w.0, 0, 3, 0, 0, 1, 0) }, E_ARG);
    assert_eq!(w.query(|w, b, n| unsafe { tp_query_chunk(w, 3, 0, 0, b, n) }), Err(E_ARG));
}

/// Checks the importer's world as soon as it can build one.
#[test]
fn a_bundle_opens_through_the_importer() {
    let bundle = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../tp-import/tests/data/mini");
    match open_with(tp_world_from_bundle, bundle.to_str().unwrap()) {
        Err(e) => {
            assert_eq!(e, E_FORMAT, "{}", last_error());
            assert!(last_error().contains("not wired"), "{}", last_error());
            eprintln!("skipped: {}", last_error());
        }
        Ok(w) => {
            assert!(u32_at(&w.table(TABLE_SURFACES), 0) > 0);
            (0..60).for_each(|_| w.tick());
            let s = w.query(|w, b, n| unsafe { tp_stats(w, b, n) }).unwrap();
            assert!(u32_at(&s, 8) > 0, "no entities");
        }
    }
}

// --- sections ---------------------------------------------------------------------------

/// Drives views of a `Real` by hand, with the three buffers of a view in turn.
struct Watched {
    real: real::Real,
    bufs: [Vec<u8>; 3],
    turn: usize,
    aim: ViewParams,
    last: Vec<Sec>,
    seq: u32,
}

impl Watched {
    fn new(world: World, aim: ViewParams) -> Watched {
        Watched { real: real::Real::new(world), bufs: Default::default(), turn: 0, aim, last: vec![], seq: 1 << 20 }
    }
    fn act(&mut self, kind: ActionKind) {
        self.seq += 1;
        let tick = self.real.now();
        self.real.push(Action { tick, player: PlayerId(9), seq: self.seq, kind }).unwrap();
    }
    /// One tick and one frame, checked against the world read from scratch and
    /// against the frame before. Returns the sections whose version moved.
    fn step(&mut self) -> usize {
        self.real.tick();
        self.real.take_events(&mut vec![]);
        // Not strictly in turn: a reader decides which buffer comes back.
        self.turn = (self.turn + if self.real.now() % 7 == 0 { 2 } else { 1 }) % 3;
        self.real.frame(0, &self.aim, self.turn, &mut self.bufs[self.turn]);
        let now = self.real.now();
        let got = sections(&self.bufs[self.turn]);
        let want = live::flat(&self.real.world, &self.aim);
        assert_eq!((got.len(), u64_at(&self.bufs[self.turn], 0)), (want.len(), now));
        for (i, (g, w)) in got.iter().zip(&want).enumerate() {
            let mut items: Vec<_> = g.records[0].chunks(BELT_ITEM).map(<[u8]>::to_vec).collect();
            items.sort();
            assert_eq!(g.chunk, self.aim.chunk(i));
            if items.concat() != w[0] {
                let want: Vec<_> = w[0].chunks(BELT_ITEM).map(<[u8]>::to_vec).collect();
                let only = |a: &[Vec<u8>], b: &[Vec<u8>]| a.iter().filter(|x| !b.contains(x)).map(|x| (u32_at(x, 0) as i32, u32_at(x, 4) as i32, x[14] as i8, x[15] as i8)).collect::<Vec<_>>();
                panic!("items of {:?} in tick {now}: only in the section {:?}, only in the world {:?}", g.chunk, only(&items, &want), only(&want, &items));
            }
            // Health that comes back by itself is told of now and then.
            let but_health = |r: &[u8]| r.chunks(CREATURE).flat_map(|r| [&r[..23], &r[24..]].concat()).collect::<Vec<_>>();
            assert!(but_health(&g.records[KIND_CREATURES]) == but_health(&w[KIND_CREATURES]), "creatures of {:?} in tick {now}", g.chunk);
            for (a, b) in g.records[KIND_CREATURES].chunks(CREATURE).zip(w[KIND_CREATURES].chunks(CREATURE)) {
                assert!(a[23] == b[23] || a[23] < b[23] && now % HEAL_TICKS as u64 != 0, "health {} for {} in tick {now}", a[23], b[23]);
            }
            for k in [KIND_ARMS, KIND_ANIMS, KIND_SIGNALS, KIND_SHOTS] {
                assert!(g.records[k] == w[k], "kind {k} of {:?} in tick {now}", g.chunk);
            }
            let moves = g.records[0].chunks(BELT_ITEM).any(|r| r[14] != 0 || r[15] != 0);
            assert_eq!(g.flags & 1 << KIND_ITEMS != 0, moves);
            assert_eq!(g.flags & SECTION_HAS_ITEMS != 0, self.aim.shows_items(g.chunk));
            assert_eq!(g.version, *g.versions.iter().max().unwrap());
            // The version of a kind moves exactly when its records change, or
            // when the chunk comes into view.
            match self.last.iter().find(|s| s.chunk == g.chunk) {
                Some(old) => (0..KINDS).for_each(|k| {
                    let want = if old.records[k] == g.records[k] { old.versions[k] } else { now as u32 };
                    assert_eq!(g.versions[k], want, "kind {k} of {:?} in tick {now}", g.chunk);
                }),
                None => assert_eq!(g.versions, [now as u32; KINDS]),
            }
        }
        self.last = got;
        self.last.iter().filter(|s| s.version == now as u32).count()
    }
}

fn aim(cx: i32, cz: i32, near: u16, items: u16) -> ViewParams {
    ViewParams { surface: 0, cx, cz, near, items }
}

/// Belts at random with everything that feeds, empties and changes them.
#[test]
fn sections_equal_the_world_read_from_scratch() {
    let p = protos();
    let kinds = [
        "slatway", "slatway", "slatway", "slatway-swift", "slat-dive", "slat-fork", "slat-hopper", "claw", "claw-slow", "bin",
        "bench-mid", "auger", "kiln", "crate",
    ];
    let seeds = std::env::var("SEEDS").map_or(12, |n| n.parse().unwrap());
    for seed in 0..seeds {
        let mut rng = Rng::new(seed);
        let mut w = tp_sim::testing::builder(Arc::new(protos()), seed).finish();
        w.push_action(Action { tick: 0, player: PlayerId(0), seq: 0, kind: ActionKind::CreateSurface {} }).unwrap();
        w.tick();
        tp_sim::testing::free_power(&mut w, SurfaceId(0));
        let mut v = Watched::new(w, aim(0, 0, 1, 1));
        // Straight runs, so that lanes span chunks, with clutter around them.
        for _ in 0..14 {
            let (x, y, dir) = (rng.below(90) as i32 - 45, rng.below(90) as i32 - 45, Dir(rng.below(4) as u8 * 4));
            let kind = kinds[rng.below(4) as usize];
            for k in 0..5 + rng.below(40) as i32 {
                v.act(build_dir(kind, x + dir.step().0 * k, y + dir.step().1 * k, dir));
            }
            // Fed from the side: a claw takes from where it points.
            let side = dir.rotated(4);
            v.act(build_dir("claw", x + side.step().0, y + side.step().1, side));
            v.act(build("bin", x + 2 * side.step().0, y + 2 * side.step().1));
        }
        let mut next = 0;
        for t in 0..260 {
            for _ in 0..if t < 60 { 5 } else { rng.below(8) / 6 } {
                let kind = kinds[rng.below(kinds.len() as u32) as usize];
                let dir = Dir(rng.below(4) as u8 * 4);
                v.act(build_dir(kind, rng.below(100) as i32 - 50, rng.below(100) as i32 - 50, dir));
            }
            next = next.max(v.real.world.entities().iter().last().map_or(0, |e| e.0 .0));
            let any = EntityId(rng.below(next + 1));
            match rng.below(12) {
                0 => v.act(ActionKind::Mine { entity: any }),
                1 => v.act(ActionKind::Rotate { entity: any, dir: Dir(rng.below(4) as u8 * 4) }),
                2 => v.act(ActionKind::Flip { entity: any }),
                3 => v.act(recipe(any.0, "press-ratchet")),
                _ => {}
            }
            // Bins full of all sorts keep the arms and hoppers busy.
            let bins: Vec<_> = v.real.world.entities().iter().filter(|e| p.entities.name(e.1.proto.idx()) == "bin").map(|e| e.0).collect();
            if !bins.is_empty() {
                let item = ["plate-blank", "ratchet", "ash", "peat-brick"][rng.below(4) as usize];
                for _ in 0..3 {
                    v.act(put(bins[rng.below(bins.len() as u32) as usize].0, role::MAIN, item, 50));
                }
            }
            if t % 20 == 19 {
                v.aim = aim(rng.below(3) as i32 - 1, rng.below(3) as i32 - 1, rng.below(3) as u16, 0);
                v.aim.items = rng.below(v.aim.near as u32 + 1) as u16;
            }
            v.step();
        }
        v.aim = aim(0, 0, 2, 2);
        v.step();
        let (items, arms) = (v.last.iter().map(|s| s.records[0].len()).sum::<usize>(), v.last.iter().map(|s| s.records[1].len()).sum::<usize>());
        assert!(items > 20 * BELT_ITEM && arms > 5 * ARM, "seed {seed}: {items} bytes of items, {arms} of arms");
    }
}

#[test]
fn a_jammed_line_rebuilds_nothing() {
    // A bin emptied onto a belt that goes nowhere, and a bench that is full.
    let mut w = tp_sim::testing::builder(Arc::new(protos()), 1).finish();
    w.push_action(Action { tick: 0, player: PlayerId(0), seq: 0, kind: ActionKind::CreateSurface {} }).unwrap();
    w.tick();
    tp_sim::testing::free_power(&mut w, SurfaceId(0));
    let mut v = Watched::new(w, aim(0, 0, 2, 2));
    (0..60).for_each(|x| v.act(build_dir("slatway", x - 30, 5, Dir::E)));
    v.act(build("bin", -30, 3));
    v.act(build("claw", -30, 4));
    v.act(build("bench-mid", 0, 8));
    v.act(recipe(62, "press-ratchet"));
    for n in 0..3 {
        v.act(put(60, role::MAIN, "plate-blank", 1000));
        v.act(put(62, role::INPUT, "plate-blank", 100 * (n + 1)));
    }
    let busy: usize = (0..200).map(|_| v.step()).sum();
    assert!(busy > 200, "{busy}");
    // Until both lanes and the bench are full.
    let mut quiet = 0;
    for _ in 0..12_000 {
        quiet = if v.step() == 0 { quiet + 1 } else { 0 };
        if quiet == 300 {
            break;
        }
    }
    assert_eq!(quiet, 300);
    assert!(v.last.iter().all(|s| s.flags & SECTION_MOVES == 0));
    // And nothing is written but the header.
    v.real.tick();
    for b in 0..3 {
        v.real.frame(0, &v.aim, b, &mut v.bufs[b]);
        assert_eq!(v.real.frame(0, &v.aim, b, &mut v.bufs[b]), FRAME_HEADER);
    }
    // Both lanes would stand, but the claw fills only one: the far one.
    let stalls: Vec<_> = v.last.iter().flat_map(|s| s.records[KIND_STALLS].chunks(STALL)).map(|r| (u32_at(r, 0), r[4])).collect();
    assert_eq!(stalls.len(), 60, "{stalls:?}");
    assert!(stalls.iter().all(|s| s.0 < 60 && s.1 == stalls[0].1 && s.1.count_ones() == 1));
    // One seen for the first time is listed at once.
    v.aim = aim(8, 0, 1, 1);
    v.step();
    v.aim = aim(0, 0, 2, 2);
    v.step();
    assert_eq!(v.last.iter().map(|s| s.records[KIND_STALLS].len()).sum::<usize>(), 60 * STALL);
    // One item taken off wakes the chunk it was in.
    v.act(ActionKind::Mine { entity: EntityId(59) });
    assert!(v.step() > 0);
    // Shortened, it stands as before; given more way, it runs, and then stands
    // again, but is not listed before it has done so for a while.
    let listed = |v: &Watched| v.last.iter().map(|s| s.records[KIND_STALLS].len() / STALL).sum::<usize>();
    (0..40).for_each(|_| { v.step(); });
    assert_eq!(listed(&v), 59);
    v.act(build_dir("slatway", 29, 5, Dir::E));
    let runs: Vec<usize> = (0..120).map(|_| { v.step(); listed(&v) }).collect();
    let free = runs.iter().filter(|n| **n < 59).count();
    assert!(free as u32 > STALL_TICKS && *runs.last().unwrap() == 60, "{runs:?}");
}

#[test]
fn moving_a_view_keeps_what_stays_in_it() {
    let w = factory("moving");
    let at = |cx, cz, near, items| assert_eq!(unsafe { tp_view_set(w.0, 0, 0, cx, cz, near, items) }, OK);
    at(0, 0, 2, 1);
    w.tick();
    let a = sections(&w.raw_frame().unwrap());
    assert_eq!((a.len(), a.iter().filter(|s| s.flags & SECTION_HAS_ITEMS != 0).count()), (25, 9));
    at(1, 0, 2, 1);
    w.tick();
    let f = w.raw_frame().unwrap();
    let (b, now) = (sections(&f), u64_at(&f, 0) as u32);
    for s in &b {
        match a.iter().find(|o| o.chunk == s.chunk) {
            Some(o) => (0..KINDS).for_each(|k| assert_eq!(s.versions[k] == o.versions[k], s.records[k] == o.records[k])),
            None => assert_eq!(s.versions, [now; KINDS]),
        }
    }
    assert_eq!(b.iter().filter(|s| a.iter().all(|o| o.chunk != s.chunk)).count(), 5);
    // Radii are cut to size, items to the other radius.
    at(0, 0, 100, 200);
    w.tick();
    let f = w.raw_frame().unwrap();
    assert_eq!((u32_at(&f, 56), u16_at(&f, 66), u16_at(&f, 68)), (33 * 33, MAX_NEAR, MAX_NEAR));
    at(0, 0, 1, 5);
    w.tick();
    assert_eq!(u16_at(&w.raw_frame().unwrap(), 68), 1);
}

/// A nest whose robots carry from one chest to another.
fn robot_yard() -> World {
    use tp_sim::{RequestFilter, RequestSection};
    let mut d = tp_sim::testing::Driver::new(tp_sim::robot_testing::protos());
    // Across the border between two chunks.
    d.build("zz-nest", 32, 6);
    d.build("zz-bin-offer", 24, 0);
    d.build("zz-bin-call", 40, 0);
    d.run(1);
    let (nest, offer, call) = (d.at(32, 6), d.at(24, 0), d.at(40, 0));
    d.put(offer, role::MAIN, "ratchet", 200);
    d.put(nest, role::ROBOTS, "zz-porter", 10);
    let item = d.world.protos().item("ratchet").unwrap();
    let filters = vec![RequestFilter { item, quality: tp_sim::testing::PLAIN, min: 200, max: u32::MAX }];
    let sections = vec![RequestSection { active: true, multiplier: 0x10000, group: String::new(), filters }];
    d.act(ActionKind::SetRequests { entity: call, sections });
    d.run(1);
    d.world
}

#[test]
fn robots_fly_through_the_sections() {
    let mut v = Watched::new(robot_yard(), aim(0, 0, 2, 0));
    let mut last: std::collections::BTreeMap<u32, (i32, i32)> = Default::default();
    let (mut moved, mut loaded, mut chunks) = (0, 0, std::collections::BTreeSet::new());
    for _ in 0..500 {
        v.real.tick();
        v.real.take_events(&mut vec![]);
        v.turn = (v.turn + 1) % 3;
        v.real.frame(0, &v.aim, v.turn, &mut v.bufs[v.turn]);
        let mut want = vec![];
        let all = tp_sim::surface::TileRect { x0: -64, y0: -64, w: 160, h: 160 };
        v.real.world.visit_robots(SurfaceId(0), all, |r| want.push((r.robot.0, r.pos.x, r.pos.y)));
        want.sort();
        let (mut got, mut now) = (vec![], std::collections::BTreeMap::new());
        for s in sections(&v.bufs[v.turn]) {
            let mut any = false;
            for r in s.records[KIND_ROBOTS].chunks(ROBOT) {
                let (id, x, z) = (u32_at(r, 0), u32_at(r, 4) as i32, u32_at(r, 8) as i32);
                assert_eq!(Pos::new(x, z).chunk(), s.chunk);
                let speed = (u16_at(r, 20) as i16 as i32, u16_at(r, 22) as i16 as i32);
                if let Some(old) = last.get(&id) {
                    assert_eq!((old.0 + speed.0, old.1 + speed.1), (x, z));
                    moved += (speed != (0, 0)) as u32;
                }
                any |= speed != (0, 0);
                let p = v.real.world.protos();
                assert_eq!((p.items.name(u16_at(r, 24) as usize), r[30]), ("zz-porter", ROBOT_LOGISTIC));
                if u16_at(r, 26) != NO_ITEM {
                    assert_eq!(p.items.name(u16_at(r, 26) as usize), "ratchet");
                    assert!(r[29] > 0);
                    loaded += 1;
                }
                assert!(r[31] >= ROBOT_FLYING);
                chunks.insert(s.chunk);
                got.push((id, x, z));
                now.insert(id, (x, z));
            }
            assert!(!any || s.flags & 1 << KIND_ROBOTS != 0);
        }
        got.sort();
        assert_eq!(got, want);
        last = now;
    }
    assert!(moved > 500 && loaded > 100 && chunks.len() > 1, "{moved} {loaded} {chunks:?}");
}

/// A nest with creatures at rest, a band of others on their way to two turrets,
/// and a mortar in reach of a second nest.
fn battlefield() -> World {
    use tp_sim::testing_combat::{self as c, HIVE};
    let mut d = tp_sim::testing::Driver::powered(c::add(tp_sim::robot_testing::protos()));
    let turf = d.world.protos().tile("turf").unwrap();
    let s = SurfaceId(0);
    for (cx, cy) in (-3..=5).flat_map(|x| (-3..=3).map(move |y| (x, y))) {
        d.act(ActionKind::SetTiles { surface: s, cx, cy, tiles: vec![turf; 1024] });
    }
    d.act(ActionKind::DebugHive { force: HIVE, evolution: 0 });
    let proto = |d: &tp_sim::testing::Driver, n: &str| d.world.protos().entity(n).unwrap();
    let nest = proto(&d, "zzz-burrow");
    d.act(ActionKind::DebugBuild { surface: s, proto: nest, pos: Pos::from_tile(-60, -60), dir: Dir::N, quality: tp_sim::testing::PLAIN, force: HIVE });
    d.act(ActionKind::DebugBuild { surface: s, proto: nest, pos: Pos::from_tile(45, -20), dir: Dir::N, quality: tp_sim::testing::PLAIN, force: HIVE });
    d.build("zzz-popper", 0, 0);
    d.build("zzz-popper", 0, 6);
    d.build("zzz-mortar", 0, -12);
    d.run(1);
    let mortar = d.at(0, -12);
    d.put(mortar, role::AMMO, "zzz-shell", 1);
    for y in [0, 6] {
        let e = d.at(0, y);
        d.put(e, role::AMMO, "zzz-pellets", 10);
    }
    for (name, x, y, count, raid) in [("zzz-nipper", 50, 4, 12, true), ("zzz-gnasher", 58, 0, 3, true), ("zzz-nipper", -58, -52, 4, false)] {
        let proto = proto(&d, name);
        d.act(ActionKind::DebugCreatures { surface: s, proto, pos: Pos::from_tile(x, y), count, force: HIVE, raid });
    }
    d.run(1);
    d.world
}

/// The part of an entity with this tag.
fn part_of(r: &real::Real, id: u32, tag: u16) -> Vec<u8> {
    Detail::tail(&r.entity(id).unwrap()).into_iter().find(|p| p.0 == tag).unwrap().1
}

#[test]
fn a_turret_tells_its_rounds_and_whom_it_prefers() {
    let mut r = real::Real::new(battlefield());
    let (nipper, burrow) = (r.world.protos().entity("zzz-nipper").unwrap().0, r.world.protos().entity("zzz-burrow").unwrap().0);
    let id = r.world.entity_at(SurfaceId(0), 0, 0).unwrap();
    let foes = |b: &[u8], at: usize| (0..u32_at(b, at) as usize).map(|i| u16_at(b, at + 4 + i * 2)).collect::<Vec<_>>();
    let b = part_of(&r, id.0, PART_TURRET);
    assert_eq!((b[4], b[5], b[22]), (0, 0, 0));
    assert!(u64_at(&b, 6) == u64_at(&b, 14) && u64_at(&b, 6) > 0);
    assert!(foes(&b, 23).is_empty());
    assert!(foes(&b, 27).contains(&nipper) && foes(&b, 27).contains(&burrow));
    let kind = ActionKind::SetPriority { entity: id, targets: vec![EntityProtoId(nipper)], only: true };
    r.world.push_action(Action { tick: r.world.now(), player: PlayerId(0), seq: 1 << 20, kind }).unwrap();
    r.world.tick();
    let b = part_of(&r, id.0, PART_TURRET);
    assert_eq!((b[22], foes(&b, 23)), (1, vec![nipper]));
}

#[test]
fn a_silo_tells_its_rocket_and_who_is_overhead() {
    use tp_sim::space_testing::{self as st, HOME};
    let mut d = tp_sim::testing::Driver::new(st::protos());
    d.act(ActionKind::SetPlanet { surface: SurfaceId(0), location: HOME });
    d.run(1);
    d.build("zzy-silo", 0, 0);
    d.act(ActionKind::CreatePlatform { force: tp_sim::testing::PLAYER, location: HOME, name: "raft".into() });
    d.run(1);
    let id = d.at(0, 0);
    d.put(id, role::INPUT, "plate-blank", 10);
    d.act(ActionKind::SetSilo { entity: id, automatic: true });
    d.run(1);
    let look = |d: tp_sim::testing::Driver| {
        let r = real::Real::new(d.world);
        part_of(&r, id.0, PART_SILO)
    };
    d.run(2000);
    let ready = look(d);
    assert_eq!((ready[0], u32_at(&ready, 1), ready[13], u16_at(&ready, 14)), (tp_sim::rocket::READY, 0, 1, ItemId::NONE.0));
    assert!(u32_at(&ready, 9) > 0);
    assert_eq!((u32_at(&ready, 17), u32_at(&ready, 21)), (1, 0));
    let end = ready.len() - 2;
    assert_eq!((&ready[end - 4..end], u16_at(&ready, end)), (&b"raft"[..], HOME.0));
}

#[test]
fn a_hub_tells_its_requests_and_orders_and_a_collector_its_chunks() {
    use tp_sim::space_build::PlatformSetup;
    use tp_sim::space_testing::{self as st, HOME, MOOR};
    use tp_sim::snap::Snap;
    use tp_space::{Cond, Record, Request, Wait};
    let p = std::sync::Arc::new(st::protos());
    let mut b = tp_sim::testing::builder(p.clone(), 77);
    b.surface("", Pos::new(0, 0), Default::default());
    let up = b.surface("raft", Pos::new(0, 0), Default::default());
    let deck = p.tile("zz-deck").unwrap();
    for (cx, cy) in [(-1, -1), (0, -1), (-1, 0), (0, 0)] {
        b.tiles(up, cx, cy, &vec![deck; (CHUNK * CHUNK) as usize]);
    }
    let records = vec![Record::new(HOME, &[Wait::and(Cond::Time(600))]), Record::new(MOOR, &[])];
    let schedule = tp_sim::space::PlatformSchedule { schedule: tp_space::Schedule { records, interrupts: vec![] }, ..Default::default() };
    let place = tp_space::Place::At(HOME);
    let (stage, history, force) = (tp_space::Stage::Built, Default::default(), tp_sim::testing::PLAYER);
    b.platform(&PlatformSetup { surface: up, force, name: "raft".into(), stage, place, paused: false, schedule: schedule.clone(), current: 0, history }).unwrap();
    let mut put = |n: &str, x: i32, y: i32| {
        let proto = p.entity(n).unwrap();
        let (w, h) = p.entities[proto.idx()].size(Dir::N);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        b.entity(tp_sim::entity::EntityInfo { pos, proto, surface: up, dir: Dir::N, quality: tp_sim::testing::PLAIN, force }).unwrap()
    };
    let (hub, net) = (put("zzy-helm", -2, -2), put("zzy-net", 6, -CHUNK));
    let key = tp_space::Key::new(p.item("ash").unwrap(), tp_sim::testing::PLAIN);
    let wanted = tp_sim::space::SpaceSection { active: true, multiplier: 1 << 16, group: "ash".into(), requests: vec![Request::from_planet(key, 300, HOME)] };
    assert!(b.space_requests(hub, vec![wanted.clone()]));
    assert!(b.collector_filter(net, &[tp_sim::proto::AsteroidChunkId(1)]));
    let mut w = b.finish();
    w.tick();
    let mut r = real::Real::new(w);

    let dock = part_of(&r, hub.0, PART_DOCK);
    let mut o = Writer::default();
    vec![wanted].put(&mut o);
    assert_eq!((dock[0], u16_at(&dock, 1)), (1, HOME.0));
    // Nothing waits, and no pad is below.
    assert_eq!(dock[3..], [&o.buf[..], &[0; 5]].concat());

    let ship = part_of(&r, hub.0, PART_PLATFORM);
    let mut o = Writer::default();
    schedule.put(&mut o);
    assert_eq!((u32_at(&ship, 0), &ship[8..12], ship[12], ship[13]), (0, &b"raft"[..], tp_space::State::Waiting as u8, 0));
    assert_eq!((u16_at(&ship, 14), u16_at(&ship, 16), u32_at(&ship, 18)), (HOME.0, HOME.0, 0));
    assert_eq!(ship[50..], o.buf[..]);

    let c = part_of(&r, net.0, PART_COLLECTOR);
    assert_eq!((c[8], u32_at(&c, 9), u16_at(&c, 13)), (0, 1, 1));
    let kind = ActionKind::SetCollector { entity: net, chunks: vec![] };
    r.world.push_action(Action { tick: r.world.now(), player: PlayerId(0), seq: 1 << 20, kind }).unwrap();
    r.world.tick();
    let c = part_of(&r, net.0, PART_COLLECTOR);
    assert_eq!((c[8], u32_at(&c, 9)), (1, 0));
}

#[test]
fn creatures_come_through_the_sections() {
    let mut v = Watched::new(battlefield(), aim(0, 0, 2, 0));
    let mut last: std::collections::BTreeMap<u32, (u8, i32, i32, u16)> = Default::default();
    let (mut moved, mut died, mut beams, mut chunks) = (0, 0, 0, std::collections::BTreeSet::new());
    let (mut fired, mut rested, mut flights) = (0, 0, std::collections::BTreeSet::new());
    for t in 0..1200 {
        if t == 600 {
            v.aim.cx = 1; // those that stay in view keep what is known of them
        }
        v.step();
        let now = v.real.now() as u32;
        let mut all = std::collections::BTreeMap::new();
        for s in &v.last {
            let mut any = false;
            for r in s.records[KIND_CREATURES].chunks(CREATURE) {
                let (body, x, z) = (u32_at(r, 0), u32_at(r, 8) as i32, u32_at(r, 12) as i32);
                assert_eq!(Pos::new(x, z).chunk(), s.chunk);
                let speed = (u16_at(r, 16) as i16 as i32, u16_at(r, 18) as i16 as i32);
                if let Some(old) = last.get(&body).filter(|o| o.0 == r[6]) {
                    if speed != (0, 0) {
                        assert_eq!((old.1 + speed.0, old.2 + speed.1), (x, z));
                        moved += 1;
                    }
                }
                any |= speed != (0, 0);
                rested += (r[22] == CREATURE_REST) as u32;
                chunks.insert(s.chunk);
                all.insert(body, (r[6], x, z, u16_at(r, 20)));
            }
            assert_eq!(any, s.flags & 1 << KIND_CREATURES != 0);
            assert_eq!(s.flags & 1 << KIND_BEAMS != 0, !s.records[KIND_BEAMS].is_empty());
            for r in s.records[KIND_BEAMS].chunks(BEAM) {
                assert!(now - u32_at(r, 16) < BEAM_TICKS);
                beams += (u32_at(r, 16) == now) as u32;
            }
            for r in s.records[KIND_SHOTS].chunks(SHOT) {
                assert!(u32_at(r, 20) <= now && now <= u32_at(r, 24), "{now} {} {}", u32_at(r, 20), u32_at(r, 24));
                flights.insert((u32_at(r, 0), u32_at(r, 20)));
            }
        }
        let mut hits = vec![];
        let view = tp_sim::surface::TileRect { x0: -200, y0: -200, w: 400, h: 400 };
        v.real.world.visit_beams(SurfaceId(0), view, |b| hits.push(*b));
        fired += hits.len() as u32;
        last = all;
    }
    let mut events = vec![];
    v.real.take_events(&mut events);
    died += 15 - v.real.world.combat().counts().creatures.min(15);
    assert!(moved > 500 && chunks.len() > 3 && rested > 1000, "{moved} {chunks:?} {rested}");
    assert!(died > 0 && beams > 10 && beams == fired && !flights.is_empty(), "{died} {beams} {fired} {}", flights.len());
}

/// The record of one that stands and strikes says when its blow falls, so a client
/// that sees it once knows how to move it until then.
#[test]
fn a_blow_falls_when_the_record_said() {
    let mut v = Watched::new(battlefield(), aim(0, 0, 3, 0));
    let mut said: std::collections::BTreeMap<(i32, i32), (u16, u16)> = Default::default();
    let mut blows = 0;
    let table = v.real.table(TABLE_SHOTS).unwrap();
    // A row: what follows, no name, the look.
    let looks: Vec<u8> = table[4..].chunks(5).map(|r| r[4]).collect();
    assert_eq!(looks[..4], [LOOK_BULLET, LOOK_RAY, LOOK_FLAME, LOOK_NONE]);
    for _ in 0..1500 {
        v.step();
        let now = v.real.now() as u32;
        for s in &v.last {
            for r in s.records[KIND_BEAMS].chunks(BEAM).filter(|r| u32_at(r, 16) == now) {
                if looks[u16_at(r, 20) as usize] == LOOK_NONE {
                    let (next, pause) = said[&(u32_at(r, 0) as i32, u32_at(r, 4) as i32)];
                    assert_eq!(next, now as u16);
                    assert!([35, 40].contains(&pause), "{pause}"); // of the two sorts there
                    blows += 1;
                }
            }
        }
        said.clear();
        for r in v.last.iter().flat_map(|s| s.records[KIND_CREATURES].chunks(CREATURE)) {
            if r[22] == CREATURE_STRIKE {
                said.insert((u32_at(r, 8) as i32, u32_at(r, 12) as i32), (u16_at(r, 24), u16_at(r, 26)));
            } else {
                assert_eq!(r[24..], [0; 4]);
            }
        }
    }
    assert!(blows > 10, "{blows}");
}

/// What dies is told of by the names the frame gave it, and a body number that
/// is used again comes with another `life`.
#[test]
fn a_death_names_the_creature_of_the_frame() {
    let mut v = Watched::new(battlefield(), aim(0, 0, 3, 0));
    let mut before: std::collections::BTreeMap<u32, (u8, u16)> = Default::default();
    let (mut deaths, mut lives) = (0, std::collections::BTreeSet::new());
    for _ in 0..1500 {
        v.real.tick();
        let mut events = vec![];
        v.real.take_events(&mut events);
        for e in events {
            if let Event::CreatureDied { body, life, .. } = e {
                assert_eq!(before.get(&body).map(|b| b.0), Some(life));
                deaths += 1;
            }
        }
        v.turn = (v.turn + 1) % 3;
        v.real.frame(0, &v.aim, v.turn, &mut v.bufs[v.turn]);
        before.clear();
        for s in sections(&v.bufs[v.turn]) {
            for r in s.records[KIND_CREATURES].chunks(CREATURE) {
                before.insert(u32_at(r, 0), (r[6], u16_at(r, 20)));
                lives.insert((u32_at(r, 0), r[6]));
            }
        }
    }
    assert!(deaths > 3, "{deaths}");
}

/// Looking at creatures leaves no trace in the world.
#[test]
fn being_seen_changes_nothing() {
    let (a, mut b) = (battlefield(), battlefield());
    let mut v = Watched::new(a, aim(0, 0, 2, 0));
    for _ in 0..400 {
        v.real.tick();
        v.turn = (v.turn + 1) % 3;
        v.real.frame(0, &v.aim, v.turn, &mut v.bufs[v.turn]);
        b.tick();
        assert_eq!(v.real.world.checksum(), b.checksum());
    }
    assert!(v.real.world.save() == b.save());
}

/// The snapshot the creatures of `SectionFrameTest.java` attack in.
#[test]
fn java_battle_fixture_is_current() {
    let w = fixture("battle.tps", || {
        let file = Temp::new("battle");
        std::fs::write(&file.0, battlefield().save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    w.view(0, 0, 2);
    (0..60).for_each(|_| w.tick());
    assert!(sections(&w.raw_frame().unwrap()).iter().any(|s| !s.records[KIND_CREATURES].is_empty()));
}

/// Steam, benches that run on it, and turrets with something to shoot at, so that figures of every kind come up.
fn busy() -> World {
    use tp_sim::testing_combat::{self as c, HIVE};
    let mut p = c::add(tp_sim::testing_fluids::protos());
    // A new world by these rules has something to make by hand.
    let mut recipes: Vec<(String, tp_sim::proto::RecipeProto)> = p.recipes.iter().map(|(n, r)| (n.into(), r.clone())).collect();
    recipes.iter_mut().for_each(|r| r.1.by_hand = r.1.fluids_in.is_empty() && r.1.fluids_out.is_empty());
    p.recipes = tp_sim::proto::Table::new(recipes).expect("the names they had");
    p.index();
    let mut d = tp_sim::testing::Driver::powered(p);
    let s = SurfaceId(0);
    for (cx, cy) in (-2..=3).flat_map(|x| (-2..=2).map(move |y| (x, y))) {
        let tile = d.world.protos().tile(if cy == -1 && cx < 2 { "bog" } else { "turf" }).unwrap();
        d.act(ActionKind::SetTiles { surface: s, cx, cy, tiles: vec![tile; 1024] });
    }
    d.act(ActionKind::DebugHive { force: HIVE, evolution: 0 });
    d.build("dredge", 0, 0);
    (1..=11).for_each(|y| d.build("duct", 0, y));
    d.build_dir("scalder", 1, 11, Dir::S);
    (2..=6).for_each(|x| d.build("duct", x, 13));
    d.build("whirler", 1, 14);
    d.build("mast", 4, 14);
    for x in [6, 10] {
        d.build("bench-wet", x, 15);
    }
    d.build("mast", 9, 14);
    d.build("zzz-popper", 40, 20);
    d.build("zzz-popper", 40, 26);
    d.run(1);
    let refused = d.events().into_iter().filter(|e| matches!(e, tp_sim::Event::ActionRejected { .. })).count();
    assert_eq!(refused, 0);
    d.put(d.at(1, 11), role::FUEL, "peat-brick", 50);
    for x in [6, 10] {
        d.recipe(d.at(x, 15), "press-ratchet");
        d.put(d.at(x, 15), role::INPUT, "plate-blank", 100);
    }
    for y in [20, 26] {
        d.put(d.at(40, y), role::AMMO, "zzz-pellets", 10);
    }
    let proto = d.world.protos().entity("zzz-nipper").unwrap();
    d.act(ActionKind::DebugCreatures { surface: s, proto, pos: Pos::from_tile(70, 24), count: 8, force: HIVE, raid: true });
    d.run(1);
    d.world
}

/// The world `Kept.java` leaves and opens again. What it was asked before it is saved it answers the same afterwards, over every
/// span, and it goes on as if it had never been saved.
#[test]
fn figures_of_every_kind_are_kept() {
    let w = fixture("figures.tps", || {
        let file = Temp::new("figures");
        std::fs::write(&file.0, busy().save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    let kinds = ["items", "fluids", "machines", "kills", "pollution", "power"];
    let answers = |w: &W| -> Vec<String> {
        let ask = |q: String| String::from_utf8(w.query(|w, b, n| unsafe { tp_statistics(w, q.as_ptr(), q.len() as u32, b, n) }).unwrap()).unwrap();
        kinds.iter().flat_map(|k| tp_sim::stats::text::SPANS.map(|s| ask(format!("kind={k}&span={s}&points=1")))).collect()
    };
    let file = Temp::new("figures-kept");
    let mut now = w;
    // Long enough for a point of the ring of an hour; and saved at odd moments, between two points of most rings.
    for ticks in [1, 7, 500, 1003] {
        (0..ticks).for_each(|_| now.tick());
        let before = answers(&now);
        assert_eq!(now.save(file.str()), OK);
        let again = open_with(tp_world_load, file.str()).unwrap();
        assert_eq!(answers(&again), before);
        (0..200).for_each(|_| (now.tick(), again.tick()).0);
        assert_eq!(answers(&again), answers(&now));
        now = again;
    }
    for (k, all) in kinds.iter().zip(answers(&now).chunks(9)) {
        assert!(all[8].contains("\"name\":"), "nothing of {k} to keep: {}", all[8]);
    }
}

/// The snapshot the robots of `SectionFrameTest.java` fly in.
#[test]
fn java_robot_fixture_is_current() {
    let w = fixture("robots.tps", || {
        let file = Temp::new("robots");
        std::fs::write(&file.0, robot_yard().save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    w.view(0, 0, 2);
    (0..60).for_each(|_| w.tick());
    assert!(sections(&w.raw_frame().unwrap()).iter().any(|s| !s.records[KIND_ROBOTS].is_empty()));
}

/// A closed loop with a stop on either long side, signals, and an engine with
/// two cars that goes round between them. Tracks come first, then the rest.
fn rail_yard() -> World {
    use tp_sim::rail_sched::{TrainRecord, TrainSchedule, WaitCond, WaitFor};
    use tp_sim::rail_testing::{rail_protos, Pen};
    let mut d = tp_sim::testing::Driver::new(rail_protos());
    let mut pen = Pen::new(0, 1, Dir::E);
    for _ in 0..2 {
        pen.ahead(20).stop().signal(false).ahead(20).signal(false).quarter(1).quarter(1);
    }
    assert_eq!((pen.at, pen.heading), (Pos::new(0, FX), Dir::E));
    let mut laid: Vec<(String, Pos, Dir)> = pen.laid.iter().map(|l| (l.name.clone(), l.pos, l.dir)).collect();
    laid.sort_by_key(|l| !l.0.contains("tieway"));
    for (name, x) in [("hauler", 24), ("tub", 17), ("tub", 10)] {
        laid.push((name.into(), Pos::new(x * FX, FX), Dir::E));
    }
    for (name, pos, dir) in &laid {
        let proto = d.world.protos().entity(name).unwrap();
        d.act(ActionKind::Build { surface: SurfaceId(0), proto, pos: *pos, dir: *dir, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
    }
    d.run(1);
    let id = |name: &str, n: usize| EntityId(laid.iter().enumerate().filter(|l| l.1 .0 == name).nth(n).unwrap().0 as u32);
    let hauler = id("hauler", 0);
    for (n, name) in ["east", "west"].into_iter().enumerate() {
        d.act(ActionKind::SetStop { entity: id("halt", n), name: name.into(), limit: u32::MAX, priority: 50, enabled: true });
    }
    d.put(hauler, role::FUEL, "peat-brick", 100);
    let rest = || vec![WaitFor::and(WaitCond::Inactivity { ticks: 60 })];
    let records = vec![TrainRecord::stop("east", rest()), TrainRecord::stop("west", rest())];
    d.act(ActionKind::SetSchedule { entity: hauler, schedule: TrainSchedule { records, interrupts: vec![] }, current: 0 });
    d.act(ActionKind::SetTrainManual { entity: hauler, manual: false });
    d.run(1);
    let ev = d.events();
    assert!(!ev.iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{ev:?}");
    d.world
}

/// Track of every kind in one line, straight, bending and slanting, and a single piece by itself, for a player with a
/// carriage of each kind in the hand.
#[test]
fn carriages_test_fixture_is_current() {
    use tp_sim::proto::{ItemProto, Table};
    use tp_sim::rail_geom::track;
    use tp_sim::rail_testing::{bare_rails, Pen};
    let file = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../mod/src/gametest/resources/carriages.tps");
    checked_in(&file, || {
        let mut p = bare_rails(tp_sim::testing::protos());
        let mut items: Vec<(String, ItemProto)> = p.items.iter().map(|(n, i)| (n.into(), i.clone())).collect();
        for name in ["hauler", "tub", "bowser"] {
            items.push((name.into(), ItemProto { stack_size: 5, places: p.entity(name).unwrap(), ..Default::default() }));
        }
        p.items = Table::new(items).unwrap();
        p.index();
        let mut w = tp_sim::testing::builder(Arc::new(p), 7).finish();
        let mut kinds = vec![ActionKind::CreateSurface {}];
        for c in 0..36 {
            kinds.push(ActionKind::SetTiles { surface: SurfaceId(0), cx: c % 6 - 3, cy: c / 6 - 3, tiles: vec![tile("turf"); 1024] });
        }
        let mut pen = Pen::new(-21, 26, Dir::N);
        pen.ahead(6).piece("tieway-ease", track::CURVE_A, 1).ahead(4).piece("tieway-bend", track::CURVE_B, 1).ahead(8);
        let mut lone = Pen::new(31, 20, Dir::N);
        lone.ahead(1);
        for l in pen.laid.iter().chain(&lone.laid) {
            let proto = w.protos().entity(&l.name).unwrap();
            kinds.push(ActionKind::Build { surface: SurfaceId(0), proto, pos: l.pos, dir: l.dir, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        for (seq, kind) in kinds.into_iter().enumerate() {
            w.push_action(Action { tick: w.now(), player: PlayerId(0), seq: seq as u32 + 1, kind }).unwrap();
        }
        w.tick();
        w.save()
    });
    let w = open_with(tp_world_load, file.to_str().unwrap())
        .unwrap_or_else(|e| panic!("error {e}, {}: run TP_BLESS=1 cargo test -p tp-ffi", last_error()));
    assert!((0..21).all(|id| w.entity(id).unwrap()[22] == CLASS_TRACK));
}

#[test]
fn trains_and_signals_in_the_sections() {
    let mut v = Watched::new(rail_yard(), aim(1, 0, 3, 0));
    let (mut moved, mut bends, mut states, mut chunks) = (0, 0, std::collections::BTreeSet::new(), std::collections::BTreeSet::new());
    let mut last: std::collections::BTreeMap<u32, (i32, i32)> = Default::default();
    for _ in 0..3000 {
        v.step(); // which also checks signals and versions
        let mut now = std::collections::BTreeMap::new();
        for s in &v.last {
            for r in s.records[KIND_CARRIAGES].chunks(CARRIAGE) {
                let (id, x, z, speed) = (u32_at(r, 0), u32_at(r, 8) as i32, u32_at(r, 12) as i32, u16_at(r, 18) as i16);
                let c = v.real.world.carriage(EntityId(id)).unwrap();
                assert_eq!((c.pos, c.orientation), (Pos::new(x, z), u16_at(r, 16)));
                assert_eq!([c.bogies[0], c.bogies[1], c.tilt], [24, 26, 28].map(|at| u16_at(r, at) as i16));
                // On level track; a quarter turn of the approved line gives at most 2309.
                assert!(c.tilt == 0 && c.bogies.iter().all(|b| b.abs() < 2320), "{:?}", c.bogies);
                bends += (c.bogies[0].abs() > 400) as u32;
                assert_eq!(c.pos.chunk(), s.chunk);
                let train = v.real.world.train_view(EntityId(id)).unwrap();
                assert_eq!(u32_at(r, 4), train.cars[0].0);
                assert!(speed == 0 || s.flags & 1 << KIND_CARRIAGES != 0);
                assert!(["hauler", "tub"].contains(&v.real.world.protos().entities.name(u16_at(r, 20) as usize)));
                if let Some(old) = last.get(&id) {
                    // Along the track it goes as far as its speed says, or a
                    // little less as the crow flies in a curve.
                    let d = (((x - old.0) as f64).powi(2) + ((z - old.1) as f64).powi(2)).sqrt();
                    assert!((d - (speed as f64).abs()).abs() < 24.0, "{d} at {speed}");
                    moved += (d > 0.0) as u32;
                }
                chunks.insert(s.chunk);
                now.insert(id, (x, z));
            }
            s.records[KIND_SIGNALS].chunks(SIGNAL).for_each(|r| { states.insert(r[4]); });
        }
        assert_eq!(now.len(), 3);
        last = now;
    }
    assert!(moved > 3000 && bends > 100 && chunks.len() > 3, "{moved} {bends} {chunks:?}");
    assert!(states.contains(&SIGNAL_CLOSED) && states.contains(&SIGNAL_OPEN), "{states:?}");

    // Every joint of the closed loop joins two ends that face each other.
    let mut ends = std::collections::BTreeMap::<(i32, i32), Vec<u8>>::new();
    let mut seen = std::collections::BTreeSet::new();
    for (cx, cz) in (-3..5).flat_map(|z| (-3..5).map(move |x| (x, z))) {
        let mut w = Writer::default();
        v.real.chunk(0, cx, cz, &mut w);
        let mut o = CHUNK_TILES_BYTES;
        for size in [ENTITY, ORE, WIRE] {
            o += 4 + u32_at(&w.buf, o) as usize * size;
        }
        let end = o + 4 + u32_at(&w.buf, o) as usize * RAIL;
        assert_eq!((w.buf.len(), u32_at(&w.buf, end)), (end + 4, 0), "nothing is painted");
        for r in w.buf[o + 4..end].chunks(RAIL).filter(|r| seen.insert(u32_at(r, 0))) {
            assert!(r[22] == 0 && r[23] <= RAIL_CURVE_B);
            for k in 0..2 {
                ends.entry((u32_at(r, 4 + k * 8) as i32, u32_at(r, 8 + k * 8) as i32)).or_default().push(r[20 + k]);
            }
        }
    }
    assert_eq!(seen.len(), 96);
    assert!(ends.values().all(|d| d.len() == 2 && (d[0] + 8) % 16 == d[1]), "{ends:?}");
}

/// The colours the client is to draw: of stops in the chunk they stand in, of
/// carriages in the frame, of both in their details.
#[test]
fn colours_reach_the_client() {
    use tp_sim::NO_COLOUR;
    const RED: u32 = 0xB0_30_20;
    const TEAL: u32 = 0x10_80_70;
    let mut v = Watched::new(rail_yard(), aim(1, 0, 3, 0));
    let of = |v: &Watched, class| v.real.world.entities().iter().filter(|e| v.real.world.entities().locate(e.0).unwrap().0 == class).map(|e| e.0).collect::<Vec<_>>();
    let (stops, cars) = (of(&v, Class::TrainStop), of(&v, Class::Stock));
    let shown = |v: &Watched| -> Vec<(u32, u32)> {
        let all = v.last.iter().flat_map(|s| s.records[KIND_CARRIAGES].chunks(CARRIAGE)).map(|r| (u32_at(r, 0), u32_at(r, 32)));
        let mut all: Vec<_> = all.collect();
        all.sort();
        all
    };
    let listed = |v: &Watched, e: EntityId| {
        let c = v.real.world.entities().info(e).unwrap().pos.chunk();
        let mut w = Writer::default();
        v.real.chunk(0, c.0, c.1, &mut w);
        let mut o = CHUNK_TILES_BYTES;
        for size in [ENTITY, ORE, WIRE, RAIL] {
            o += 4 + u32_at(&w.buf, o) as usize * size;
        }
        assert_eq!(w.buf.len(), o + 4 + u32_at(&w.buf, o) as usize * COLOUR);
        w.buf[o + 4..].chunks(COLOUR).map(|r| (u32_at(r, 0), u32_at(r, 4))).collect::<Vec<_>>()
    };
    let told = |v: &Watched, e: EntityId, part| {
        let parts = Detail::tail(&v.real.entity(e.0).unwrap());
        let b = &parts.iter().find(|p| p.0 == part).unwrap().1;
        u32_at(b, b.len() - 4)
    };
    // It stands still, so nothing but the paint changes.
    v.act(ActionKind::SetTrainManual { entity: cars[0], manual: true });
    (0..600).for_each(|_| { v.step(); });
    assert_eq!(shown(&v), cars.iter().map(|c| (c.0, NO_COLOUR)).collect::<Vec<_>>());
    assert_eq!((told(&v, stops[0], PART_STOP), told(&v, cars[0], PART_CARRIAGE)), (NO_COLOUR, NO_COLOUR));
    v.act(ActionKind::SetColour { entity: stops[0], colour: TEAL });
    v.act(ActionKind::SetColour { entity: cars[1], colour: RED });
    assert!(v.step() > 0, "the section of the car has a new version");
    assert_eq!(shown(&v), [(cars[0].0, NO_COLOUR), (cars[1].0, RED), (cars[2].0, NO_COLOUR)]);
    assert_eq!(listed(&v, stops[0]), [(stops[0].0, TEAL)], "and not the other stop");
    assert_eq!((told(&v, stops[0], PART_STOP), told(&v, cars[1], PART_CARRIAGE)), (TEAL, RED));
    v.act(ActionKind::SetColour { entity: stops[0], colour: NO_COLOUR });
    v.step();
    assert_eq!(listed(&v, stops[0]), []);
}

/// Boxes a recipe has no use for are not told of; the others keep their numbers,
/// which is what a flush goes by.
#[test]
fn fluid_boxes_carry_the_number_to_flush_them_by() {
    use tp_sim::proto::EntityData;
    // One of the recipes makes fluid from solids alone, so that its first box is idle.
    let mut p = tp_sim::testing_fluids::protos();
    let dry = (0..p.recipes.len()).find(|&r| !p.recipes[r].fluids_in.is_empty() && !p.recipes[r].fluids_out.is_empty()).unwrap();
    let mut rows: Vec<_> = (0..p.recipes.len()).map(|r| (p.recipes.name(r).to_string(), p.recipes[r].clone())).collect();
    rows[dry].1.fluids_in.clear();
    p.recipes = tp_sim::proto::Table::new(rows).unwrap();
    let mut d = tp_sim::testing::Driver::new(p);
    let kinds: Vec<_> = (0..d.world.protos().entities.len()).filter(|&i| {
        let e = &d.world.protos().entities[i];
        matches!(e.data, EntityData::Crafter { .. }) && e.fluid_boxes.len() > 1
    }).collect();
    let mut seen = 0;
    for (n, &kind) in kinds.iter().enumerate() {
        let name = d.world.protos().entities.name(kind).to_string();
        d.build(&name, n as i32 * 12, 0);
        d.run(1);
        let e = d.at(n as i32 * 12, 0);
        for r in (0..d.world.protos().recipes.len()).map(|r| RecipeId(r as u16)) {
            d.act(ActionKind::SetRecipe { entity: e, recipe: r, quality: tp_sim::testing::PLAIN });
            d.run(1);
            d.events();
            let used: Vec<u8> = (0..d.world.fluid_boxes(e)).filter(|&b| d.world.fluid_view(e, b).is_some()).map(|b| b as u8).collect();
            let real = real::Real::new(World::load(&d.world.save()).unwrap());
            let part = Detail::tail(&real.entity(e.0).unwrap()).into_iter().find(|p| p.0 == PART_FLUIDS);
            const RECORD: usize = 1 + 4 + 32 + 4 + 1;
            let told: Vec<u8> = part.map_or(vec![], |p| p.1[4..].chunks(RECORD).map(|r| r[0]).collect());
            assert_eq!(told, used);
            for b in 0..d.world.fluid_boxes(e) as u8 {
                d.act(ActionKind::Flush { entity: e, slot: b, all: false });
                d.run(1);
                let refused = d.events().iter().any(|e| matches!(e, Event::ActionRejected { reason, .. } if *reason == Reject::NotSupported as u8));
                assert_eq!(refused, !used.contains(&b), "box {b}");
                seen += (used.iter().enumerate().any(|(k, &b)| k != b as usize)) as u32;
            }
        }
    }
    assert!(seen > 0, "some recipe leaves out a box before another");
}

#[test]
fn turrets_tell_what_they_did() {
    let mut v = Watched::new(battlefield(), aim(0, 0, 2, 0));
    let guns: Vec<_> = v.real.world.entities().iter().map(|e| e.0).filter(|&e| v.real.world.turret_view(e).is_some()).collect();
    let told = |v: &Watched| -> Vec<(i64, i64)> {
        let fact = |e: EntityId, key| Detail::read(v.real.entity(e.0).unwrap()).fact(key);
        guns.iter().map(|&e| (fact(e, FACT_KILLS), fact(e, FACT_DAMAGE_DEALT))).collect()
    };
    (0..1500).for_each(|_| { v.step(); });
    let want: Vec<_> = guns.iter().map(|&e| v.real.world.turret_view(e).unwrap()).map(|t| (t.kills as i64, t.dealt as i64)).collect();
    assert_eq!(told(&v), want);
    assert!(want.iter().map(|t| t.0).sum::<i64>() > 5, "{want:?}");
}

/// The snapshot the train of `SectionFrameTest.java` runs in.
#[test]
fn java_rail_fixture_is_current() {
    let w = fixture("railway.tps", || {
        let file = Temp::new("rail");
        std::fs::write(&file.0, rail_yard().save()).unwrap();
        open_with(tp_world_load, file.str()).unwrap()
    });
    w.tick();
    w.view(0, 0, 3);
    w.tick();
    assert_eq!(sections(&w.raw_frame().unwrap()).iter().map(|s| s.records[KIND_CARRIAGES].len()).sum::<usize>(), 3 * CARRIAGE);
}

/// Looks for each piece of track in the list of every chunk its two tiles of
/// width touch. Gives the number of pieces and how often one is outside its
/// footprint's chunks.
fn track_is_listed_where_it_lies(w: &World) -> (usize, usize) {
    use tp_sim::rail_geom::{point_on, shown_on};
    let file = Temp::new(&format!("track-{}", w.entities().len()));
    std::fs::write(&file.0, w.save()).unwrap();
    let ours = open_with(tp_world_load, file.str()).unwrap();
    let mut lists = std::collections::BTreeMap::new();
    let (mut pieces, mut outside) = (0, 0);
    for (id, _) in w.entities().iter() {
        let Some((ends, len)) = w.track_ends(id) else { continue };
        let s = w.entities().info(id).unwrap().surface;
        pieces += 1;
        let mut touched = std::collections::BTreeSet::new();
        for i in 0..=len / 16 + 1 {
            // Where the state has it, and where it is drawn.
            for p in [point_on(&ends, len, i * 16).pos, shown_on(&ends, len, i * 16).pos] {
                // More than the slanted strip itself covers.
                for (x, y) in [(-FX, -FX), (FX - 1, -FX), (-FX, FX - 1), (FX - 1, FX - 1)] {
                    touched.insert(Pos::new(p.x + x, p.y + y).chunk());
                }
            }
        }
        for (cx, cy) in touched {
            let Some(c) = w.surface(s).unwrap().chunk(cx, cy) else { continue };
            outside += !c.overlay.contains(&id) as usize;
            let list = lists.entry((s.0, cx, cy)).or_insert_with(|| {
                let k = ours.query(|w, b, n| unsafe { tp_query_chunk(w, s.0, cx, cy, b, n) }).unwrap();
                let mut at = CHUNK_TILES_BYTES;
                for size in [ENTITY, ORE, WIRE] {
                    at += 4 + u32_at(&k, at) as usize * size;
                }
                let n = u32_at(&k, at) as usize;
                assert_eq!(at + 8 + n * RAIL, k.len());
                let ids: Vec<u32> = (0..n).map(|i| u32_at(&k, at + 4 + i * RAIL)).collect();
                assert!(ids.windows(2).all(|w| w[0] < w[1]), "each once");
                ids
            });
            assert!(list.contains(&id.0), "{ends:?} is missing from chunk {cx}, {cy} of surface {}", s.0);
        }
    }
    (pieces, outside)
}

#[test]
fn chunks_list_all_track_that_touches_them() {
    use tp_sim::rail_testing::{rail_protos, Pen};
    let mut outside = 0;
    // Curves at every place relative to the chunk borders.
    for shift in 0..16 {
        let mut d = tp_sim::testing::Driver::new(rail_protos());
        let mut pen = Pen::new(shift * 2, shift * 2 + 1, Dir::E);
        for _ in 0..4 {
            pen.ahead(4).quarter(1);
        }
        for l in &pen.laid {
            let proto = d.world.protos().entity(&l.name).unwrap();
            d.act(ActionKind::Build { surface: SurfaceId(0), proto, pos: l.pos, dir: l.dir, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER });
        }
        d.run(1);
        let (n, out) = track_is_listed_where_it_lies(&d.world);
        assert_eq!(n, pen.laid.len());
        outside += out;
    }
    assert!(outside > 0, "no curve left its footprint's chunks, so nothing was tested");
}

fn export() -> Option<PathBuf> {
    let here = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let near = || here.ancestors().map(|a| a.join("local/export/huel-v3")).find(|p| p.join("trains.jsonl").is_file());
    std::env::var_os("TP_BUNDLE").map(PathBuf::from).or_else(near)
}
/// The same for the player's own railways, when there is an export: set
/// `TP_BUNDLE`, or keep it under `local/export/` here or in a folder above.
#[test]
fn chunks_list_all_track_of_the_real_world() {
    let Some(bundle) = export() else { return eprintln!("skipped: no bundle") };
    let (pieces, outside) = track_is_listed_where_it_lies(&tp_import::load_bundle(bundle).unwrap());
    eprintln!("{pieces} pieces, {outside} places outside their footprint's chunks");
    assert!(pieces > 1000);
}

#[test]
fn rail_names_match_the_sim() {
    use tp_sim::rail_geom::track;
    assert_eq!(
        [RAIL_STRAIGHT, RAIL_SLANT, RAIL_CURVE_A, RAIL_CURVE_B, RAIL_RAMP, RAIL_OTHER],
        [track::STRAIGHT, track::HALF_DIAGONAL, track::CURVE_A, track::CURVE_B, track::RAMP, track::OTHER]
    );
    use tp_rail::SignalState as S;
    let states = [S::Closed, S::ClosedByCircuit, S::Reserved, S::Partial, S::Open].map(|s| s as u8);
    assert_eq!([SIGNAL_CLOSED, SIGNAL_SHUT, SIGNAL_RESERVED, SIGNAL_PARTIAL, SIGNAL_OPEN], states);
}

#[test]
fn robot_names_match_the_crate() {
    use tp_logi::{RobotKind, State};
    assert_eq!([ROBOT_LOGISTIC, ROBOT_CONSTRUCTION], [RobotKind::Logistic as u8, RobotKind::Construction as u8]);
    let states = [
        (ROBOT_FLYING, State::Flying), (ROBOT_TO_CHARGE, State::ToCharge), (ROBOT_WAITING, State::Waiting),
        (ROBOT_TO_PAD, State::ToPad), (ROBOT_CHARGING, State::Charging), (ROBOT_TO_DOCK, State::ToDock),
        (ROBOT_HOVERING, State::Hover), (ROBOT_STUCK, State::Stuck), (ROBOT_WORKING, State::Working),
    ];
    assert!(states.iter().all(|(a, b)| *a == *b as u8));
}

#[test]
fn static_looks_carry_joints_wires_and_stops() {
    use tp_circuit::{Cmp, Condition, Operand};
    use tp_sim::control::Control;
    let w = real("looks");
    let mut seq = 0;
    let mut act = |kind| { seq += 1; w.push(0, 0, seq, kind) };
    // Three poles in a row, the last in the next chunk, and one belt to stop.
    act(build("mast", 24, 0));
    act(build("mast", 30, 0));
    act(build("mast", 36, 0));
    act(build("slatway", 28, 5));
    act(ActionKind::WireSignal { a: (EntityId(1), 0), b: (EntityId(3), 0), green: true, on: true });
    let never = Condition { first: Operand::constant(0), cmp: Cmp::Gt, second: Operand::constant(1) };
    act(ActionKind::SetControl { entity: EntityId(3), control: Control { gated: true, when: never, ..Default::default() } });
    (0..3).for_each(|_| w.tick());
    let ev = w.events();
    assert!(!ev.iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{ev:?}");
    let wires = |cx| {
        let k = w.chunk(cx, 0).unwrap();
        let o = CHUNK_TILES_BYTES + 4 + u32_at(&k, CHUNK_TILES_BYTES) as usize * ENTITY + 4;
        let one = |i: usize| { let o = o + 4 + i * WIRE; (u32_at(&k, o), u32_at(&k, o + 4), k[o + 26], k[o + 27]) };
        let mut v: Vec<_> = (0..u32_at(&k, o) as usize).map(one).collect();
        v.sort();
        v
    };
    assert_eq!(wires(0), [(0, 1, WIRE_COPPER, 1), (1, 2, WIRE_COPPER, 1), (1, 3, WIRE_GREEN, 1)]);
    // The one across the border is listed there too, but not as its own.
    assert_eq!(wires(1), [(1, 2, WIRE_COPPER, 0)]);
    assert_eq!(u32_at(&w.table(TABLE_FORCES), 0), 3);
    let shape = |id| u16_at(&w.entity(id).unwrap(), 20);
    assert_eq!(shape(3), SHAPE_STOPPED);

    // Walls join their neighbours, and nothing else does.
    let mut p = protos();
    let mut list: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    let mut wall = p.entities[p.entity("trough").unwrap().idx()].clone();
    (wall.w, wall.h) = (1, 1);
    list.push(("rampart".into(), wall));
    p.entities = tp_sim::proto::Table::new(list).unwrap();
    p.extra.joins = [(p.entity("rampart").unwrap(), 1)].into();
    p.index();
    let mut d = tp_sim::testing::Driver::new(p);
    [(0, 0), (1, 0), (1, 1), (5, 5)].iter().for_each(|(x, y)| d.build("rampart", *x, *y));
    d.build("crate", 0, 1);
    d.run(1);
    let ids: Vec<u32> = [(0, 0), (1, 0), (1, 1), (5, 5), (0, 1)].iter().map(|(x, y)| d.at(*x, *y).0).collect();
    let r = real::Real::new(d.world);
    let shapes: Vec<u16> = ids.iter().map(|id| u16_at(&r.entity(*id).unwrap(), 20)).collect();
    assert_eq!(shapes, [SHAPE_EAST, SHAPE_WEST | SHAPE_SOUTH, SHAPE_NORTH, 0, 0]);
}

/// A cliff tells the way it runs. It, and all else that is inert or grew, is told
/// where it is to the last bit, machines as they stand on their tiles.
#[test]
fn what_stands_off_the_grid_is_told_as_it_stands() {
    assert_eq!(tp_sim::view::shape::CLIFF.len(), SHAPE_CLIFF_WAYS as usize);
    assert_eq!(tp_sim::view::shape::CLIFF_LOOSE, [SHAPE_CLIFF_LOOSE_FROM, SHAPE_CLIFF_LOOSE_TO]);
    let p = Arc::new(protos());
    let mut b = tp_sim::testing::builder(p.clone(), 1);
    let surface = b.surface("moor", Pos::new(0, 0), Default::default());
    let mut put = |name: &str, x, y| {
        let proto = p.entity(name).unwrap();
        b.entity(tp_sim::entity::EntityInfo { pos: Pos::new(x, y), proto, surface, dir: Dir::N, quality: tp_sim::testing::PLAIN, force: tp_sim::testing::PLAYER }).unwrap()
    };
    let (rim, rock, crate_) = (put("trough", 2701, 733), put("trough", 5133, 733), put("crate", 7171, 733));
    assert!(b.cliff(rim, "south-to-west"));
    let r = real::Real::new(b.finish());
    let mut k = tp_base::Writer::default();
    r.chunk(0, 0, 0, &mut k);
    let told: Vec<_> = (0..3).map(|i| CHUNK_TILES_BYTES + 4 + i * ENTITY).map(|e| (u32_at(&k.buf, e), u32_at(&k.buf, e + 6), u32_at(&k.buf, e + 10), u16_at(&k.buf, e + 16))).collect();
    assert_eq!(told, [(rim.0, 2701, 733, 11 | SHAPE_CLIFF_LOOSE_FROM | SHAPE_CLIFF_LOOSE_TO), (rock.0, 5133, 733, 0), (crate_.0, 7296, 640, 0)]);
}

/// What is planned is told with each chunk it touches, and a chunk is announced once in a tick, however much is planned there.
#[test]
fn what_is_planned_is_told_by_the_chunk() {
    use tp_sim::testing::{PLAIN, PLAYER};
    let mut d = tp_sim::testing::Driver::new(tp_sim::robot_testing::protos());
    let s = SurfaceId(0);
    let post = d.world.protos().entity("zz-post").unwrap();
    let item = d.world.protos().items.iter().position(|(_, i)| i.places == post).unwrap();
    d.build("crate", 7, 7);
    d.run(1);
    d.events();
    for (x, y) in [(3, 3), (5, 3), (40, 3)] {
        let pos = Pos::new(x * FX + FX / 2, y * FX + FX / 2);
        d.act(ActionKind::PlaceGhost { surface: s, proto: post, pos, dir: Dir::N, quality: PLAIN, force: PLAYER });
    }
    let chest = d.at(7, 7);
    d.act(ActionKind::MarkDeconstruct { entity: chest, on: true });
    d.run(1);
    let told = |d: &mut tp_sim::testing::Driver| -> Vec<_> {
        d.events().iter().filter_map(|e| if let Event::PlansChanged { cx, cy, .. } = e { Some((*cx, *cy)) } else { None }).collect()
    };
    assert_eq!(told(&mut d), [(0, 0), (1, 0)]);
    d.run(5);
    assert_eq!(told(&mut d), [], "nothing is said while nothing changes");
    let ghosts = d.world.ghosts_in(s, tp_sim::surface::TileRect { x0: 0, y0: 0, w: 64, h: 32 });
    let read = |r: &real::Real, cx| {
        let mut k = tp_base::Writer::default();
        r.planned(0, cx, 0, &mut k);
        let n = u32_at(&k.buf, 0) as usize;
        let at = |i: usize| 4 + i * PLANNED;
        let one = |i: usize| (u32_at(&k.buf, at(i)), u16_at(&k.buf, at(i) + 4), u32_at(&k.buf, at(i) + 6), u16_at(&k.buf, at(i) + ENTITY), u16_at(&k.buf, at(i) + ENTITY + 2), k.buf[at(i) + ENTITY + 4]);
        let marked: Vec<u32> = (0..u32_at(&k.buf, at(n)) as usize).map(|i| u32_at(&k.buf, at(n) + 4 + i * 4)).collect();
        assert_eq!(k.buf.len(), at(n) + 4 + marked.len() * 4);
        ((0..n).map(one).collect::<Vec<_>>(), marked)
    };
    let r = real::Real::new(d.world);
    let of = |i: usize, x: u32| (ghosts[i], post.0, x * FX as u32 + FX as u32 / 2, item as u16, u16::MAX, PLAYER.0);
    assert_eq!(read(&r, 0), (vec![of(0, 3), of(1, 5)], vec![chest.0]));
    assert_eq!(read(&r, 1), (vec![of(2, 40)], vec![]));
    assert_eq!(read(&r, -1), (vec![], vec![]));
}

/// Every order in which one writer and one reader can take their steps: the
/// protocol of `Triple`, step by atomic step.
#[test]
fn no_interleaving_shares_a_buffer_or_goes_back() {
    // Buffers hold the number of the frame in them. Writer: fill the back, swap
    // it with the middle. Reader: look at the flag, then swap if it was set.
    #[derive(Clone, PartialEq, Eq, Hash, Debug)]
    struct S { bufs: [u8; 3], middle: u8, fresh: bool, back: u8, front: u8, filling: bool, looked: bool, wrote: u8, seen: u8 }
    let start = S { bufs: [0; 3], middle: 1, fresh: false, back: 0, front: 2, filling: false, looked: false, wrote: 0, seen: 0 };
    let (mut todo, mut known) = (vec![start.clone()], std::collections::HashSet::from([start]));
    while let Some(s) = todo.pop() {
        let mut ids = [s.back, s.middle, s.front];
        ids.sort();
        assert_eq!(ids, [0, 1, 2], "{s:?}");
        assert!(s.bufs[s.front as usize] >= s.seen, "{s:?}");
        let mut next = vec![];
        if s.filling {
            let mut n = S { filling: false, middle: s.back, back: s.middle, fresh: true, ..s.clone() };
            n.wrote = n.wrote.max(n.bufs[n.middle as usize]);
            next.push(n);
        } else if s.wrote < 6 {
            let mut n = S { filling: true, ..s.clone() };
            n.bufs[s.back as usize] = s.wrote + 1;
            next.push(n);
        }
        if s.looked {
            let n = S { looked: false, front: s.middle, middle: s.front, fresh: false, ..s.clone() };
            // What it gets is the newest published frame, whole.
            assert_eq!(n.bufs[n.front as usize], s.wrote, "{s:?}");
            next.push(S { seen: s.wrote, ..n });
        } else if s.fresh {
            next.push(S { looked: true, ..s.clone() });
        }
        for n in next {
            if known.insert(n.clone()) {
                todo.push(n);
            }
        }
    }
    assert!(known.len() > 50, "{}", known.len());
}

// --- panics ------------------------------------------------------------------------------

/// Works until told to fail in one call.
struct Faulty {
    inner: synth::World,
    tick: bool,
    query: bool,
    /// Until a tick is over.
    takes: Duration,
}
#[rustfmt::skip]
impl Core for Faulty {
    fn now(&self) -> u64 { self.inner.now() }
    fn surfaces(&self) -> usize { self.inner.surfaces() }
    fn push(&mut self, a: Action) -> Result<(), PushError> { self.inner.push(a) }
    fn tick(&mut self) {
        self.inner.tick();
        std::thread::sleep(self.takes);
        assert!(!self.tick, "the tick hook failed");
    }
    fn take_events(&mut self, out: &mut Vec<Event>) { self.inner.take_events(out) }
    fn frame(&mut self, v: usize, p: &ViewParams, b: usize, out: &mut Vec<u8>) -> usize { self.inner.frame(v, p, b, out) }
    fn chunk(&self, s: u16, x: i32, z: i32, w: &mut Writer) {
        assert!(!self.query, "the query hook failed");
        self.inner.chunk(s, x, z, w)
    }
    fn entity(&self, id: u32) -> Option<Vec<u8>> { self.inner.entity(id) }
    fn player_force(&self, _: u16) -> u8 {
        0
    }
    fn table(&self, kind: u32) -> Option<Vec<u8>> { self.inner.table(kind) }
    fn counts(&self) -> (u32, u32) { self.inner.counts() }
    fn stage_times(&self) -> StageTimes { self.inner.stage_times() }
    fn checksum(&self) -> u64 { self.inner.checksum() }
    fn copy(&self, e: &[Event]) -> SaveCopy { self.inner.copy(e) }
}

fn behind(core: Faulty) -> W {
    W(Box::into_raw(Box::new(Handle::new(Box::new(core)))).cast())
}

fn faulty(tick: bool, query: bool) -> W {
    behind(Faulty { inner: synth::World::new(0), tick, query, takes: Duration::ZERO })
}

fn assert_poisoned(w: &W, why: &str) {
    let file = Temp::new("poisoned");
    let mut a = Writer::default();
    Action { tick: 0, player: PlayerId(0), seq: 1, kind: ActionKind::CreateSurface {} }.save(&mut a);
    let mut buf = [0u8; 64];
    let codes = [
        unsafe { tp_tick(w.0) },
        w.save(file.str()),
        w.push_raw(&a.buf),
        unsafe { tp_events_drain(w.0, buf.as_mut_ptr(), 64) },
        w.view(0, 0, 1),
        w.frame().unwrap_err(),
        w.chunk(0, 0).unwrap_err(),
        w.entity(0).unwrap_err(),
        unsafe { tp_proto_table(w.0, TABLE_ITEMS, null_mut(), 0) },
        unsafe { tp_stats(w.0, null_mut(), 0) },
        unsafe { tp_now(w.0) } as i32,
        w.sum() as i32,
    ];
    assert_eq!(codes, [E_POISONED; 12]);
    assert!(!file.0.exists());
    // The text reaches a thread that did not see the panic itself.
    let text = std::thread::scope(|s| {
        s.spawn(|| (w.chunk(0, 0).unwrap_err(), last_error())).join().unwrap()
    });
    assert_eq!(text.0, E_POISONED);
    assert!(text.1.contains(why) && text.1.contains("tests.rs"), "{}", text.1);
}

/// The clock of a factory that is too big for the machine never rests, and saves and
/// chunks are to come in between its ticks all the same.
#[test]
fn a_clock_that_is_behind_lets_others_in_between_ticks() {
    let w = behind(Faulty { inner: synth::World::new(0), tick: false, query: false, takes: Duration::from_millis(1) });
    let over = AtomicBool::new(false);
    std::thread::scope(|s| {
        s.spawn(|| {
            while !over.load(Relaxed) {
                w.tick();
            }
        });
        while unsafe { tp_now(w.0) } < 5 {
            std::thread::yield_now();
        }
        let waited = |ask: &dyn Fn()| {
            let of = |_| {
                let before = unsafe { tp_now(w.0) };
                ask();
                unsafe { tp_now(w.0) - before }
            };
            (0..100).map(of).sum::<u64>()
        };
        let chunk = waited(&|| drop(w.chunk(0, 0)));
        let copy = waited(&|| {
            let mut c = null_mut();
            assert_eq!(unsafe { tp_world_copy(w.0, &mut c) }, OK);
            unsafe { tp_copy_free(c) }
        });
        over.store(true, Relaxed);
        // The one under way each time, and some for when this thread was not let run.
        assert!(chunk <= 400 && copy <= 400, "{chunk} and {copy} ticks for a hundred each");
    });
}

#[test]
fn a_panic_poisons_the_world_and_keeps_its_message() {
    let w = faulty(true, false);
    assert_eq!(unsafe { tp_tick(w.0) }, E_POISONED);
    assert!(last_error().contains("the tick hook failed"));
    assert_poisoned(&w, "the tick hook failed");

    // A read-only call poisons just the same.
    let w = faulty(false, true);
    w.tick();
    assert_eq!(w.chunk(0, 0), Err(E_POISONED));
    assert_poisoned(&w, "the query hook failed");

    // Other worlds carry on, and one can be asked to fail from outside.
    let w = open_with(tp_world_from_bundle, "demo#panic=2").unwrap();
    w.tick();
    w.tick();
    assert_eq!(unsafe { tp_tick(w.0) }, E_POISONED);
    assert!(last_error().contains("requested for tick 2"));
    demo().tick();
}

#[test]
fn threads_waiting_on_a_panicking_tick_get_the_message() {
    for _ in 0..50 {
        let w = faulty(true, false);
        std::thread::scope(|s| {
            for _ in 0..3 {
                s.spawn(|| {
                    let mut buf = vec![0; 1 << 16];
                    while w.chunk_into(0, 0, &mut buf) >= 0 {}
                    assert!(last_error().contains("the tick hook failed"));
                });
            }
            assert_eq!(unsafe { tp_tick(w.0) }, E_POISONED);
        });
    }
}

#[test]
fn null_arguments_and_error_text_limits() {
    unsafe {
        assert_eq!(tp_tick(null_mut()), E_ARG);
        assert_eq!(last_error(), "null world");
        let mut b = [0u8; 4];
        assert_eq!(tp_last_error(b.as_mut_ptr(), 4), 4);
        assert_eq!(&b, b"null");
        tp_world_free(null_mut());
        tp_copy_free(null_mut());
        assert_eq!(tp_copy_write(null_mut(), b"x".as_ptr(), 1), E_ARG);
        assert_eq!(tp_world_from_bundle(std::ptr::null(), 0, null_mut()), E_ARG);
    }
}

// --- triple buffer --------------------------------------------------------------------------

#[test]
fn triple_buffer_never_tears() {
    let t = Triple::new();
    std::thread::scope(|s| {
        s.spawn(|| for i in 0..200_000u32 {
            unsafe { t.publish(|_, b| { b.clear(); b.resize(64 + (i % 64) as usize, i as u8); 0 }) };
        });
        for _ in 0..200_000 {
            let (p, n) = unsafe { t.acquire() };
            let b = unsafe { std::slice::from_raw_parts(p, n) };
            assert!(b.iter().all(|x| *x == b[0]));
        }
    });
}
