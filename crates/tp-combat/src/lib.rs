//! Pollution, hostile creatures, turrets and damage. See docs/DESIGN.md
//! section 20.
//!
//! **Cost.** [`Combat::tick`] costs O(polluted chunks / [`PERIOD`] + creatures
//! on the move + things that finish now). A resting creature, a nest without
//! pollution, a turret without a moving enemy near it and a wall cost nothing.
//!
//! **Contract with the caller.**
//! - The crate owns no timing wheel. It pushes [`Wake`]s; the caller hands the
//!   token back through [`Combat::on_timer`] when the tick or clock value is
//!   reached. Tokens are never cancelled: one that no longer matters is ignored.
//! - The crate owns no inventories, pipes or power. It pushes [`Effect`]s; a
//!   turret that asks for rounds gets them through [`Combat::give_rounds`].
//! - A body that dies is gone from the crate when [`Effect::Died`] is pushed.
//!   Everything else the caller removes itself.
//! - Calls between ticks take effect in the next tick, which must be the
//!   combat stage of the tick in which they are made.
//! - Terrain ([`Query`]) must not change without [`Combat::terrain_changed`].
//!
//! **Order.** Within a tick: pollution and evolution, then arriving
//! projectiles, fire and acid, gates, nests, expansion, groups, attacks of
//! creatures, movement, and turrets; within each by id. Every choice is the
//! minimum of a total order ending in an id, so nothing depends on the order
//! of wake-ups or hash buckets.
#![forbid(unsafe_code)]

#[macro_use]
mod record;
mod creature;
mod damage;
mod group;
mod index;
mod math;
mod nest;
mod path;
mod pollution;
mod query;
pub mod rules;
mod snap;
mod specs;
mod turret;

pub use index::Rect;
pub use math::{gap2, heading, isqrt, turn_between};
pub use pollution::{tree_suffers, PollutionTotals, TO_NESTS, TO_TILES, TO_TREES};
pub use query::{Counts, CreatureView, ShotView, TurretView};
pub use rules::{Tuning, PERIOD};
pub use snap::Field;
pub use specs::*;

use index::{Index, Node};
use math::*;
use std::collections::{BTreeMap, HashMap};
use std::hash::{BuildHasherDefault, Hasher};
use tp_base::{dense_id, form, ForceId, Pos, Rng, SurfaceId, Tick, CHUNK, FX};

dense_id!(/// Anything with health: structure, turret, nest or creature. Reused
    /// after death.
    BodyId, u32);

pub(crate) const NIL: u32 = u32::MAX;
pub const MAX_FORCES: usize = 64;
/// `clock` of a turret that runs on world time.
pub const WORLD_CLOCK: u32 = u32::MAX;
/// `clock` of an electric turret that no network covers.
pub const NO_CLOCK: u32 = u32::MAX - 1;

int_enum! {
    pub enum Kind {
        Structure = 1,
        Turret = 2,
        Nest = 3,
        Creature = 4,
    }
}

int_enum! {
    /// What a creature is doing.
    pub enum State {
        /// Asleep.
        Rest = 0,
        /// Towards its place in its group.
        March = 1,
        /// Towards its target.
        Chase = 2,
        /// Standing and attacking.
        Strike = 3,
        /// Waiting for its group.
        Halt = 4,
        /// Back to where it rested.
        Return = 5,
    }
}
impl State {
    fn moving(self) -> bool {
        matches!(self, State::March | State::Chase | State::Return)
    }
    fn busy(self) -> bool {
        matches!(self, State::Chase | State::Strike)
    }
}

int_enum! {
    pub(crate) enum Purpose {
        Raid = 0,
        Settle = 1,
        Home = 2,
    }
}

int_enum! {
    pub(crate) enum Phase {
        Gather = 0,
        Travel = 1,
        /// At the target, everyone for himself.
        Hunt = 2,
    }
}

int_enum! {
    pub(crate) enum GateState {
        Closed = 0,
        Opening = 1,
        Open = 2,
        Closing = 3,
    }
}

/// What a chunk takes out of the air.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Land {
    /// By its tiles, per tick, in [`POLLUTION`].
    pub tiles: u64,
    pub trees: u32,
    /// Per tree and tick.
    pub per_tree: u64,
    /// How many of the trees can still be hurt. Without any, no harm is done
    /// and none of the pollution goes that way.
    pub tender: u32,
}

/// What the crate asks about the world. The answers must be the same whenever
/// the state is the same.
pub trait Query {
    /// Asked once per chunk; changes are reported with [`Combat::set_land`].
    fn land(&self, surface: SurfaceId, cx: i32, cy: i32) -> Land;
    /// Cost of walking through a chunk: 1 for open land, more for difficult
    /// ground, 0 if there is no way through.
    fn walk_cost(&self, surface: SurfaceId, cx: i32, cy: i32) -> u8;
    /// Enough free land in the chunk for a new nest site. Structures and nests
    /// known to the crate need not be considered.
    fn can_settle(&self, surface: SurfaceId, cx: i32, cy: i32) -> bool;
    /// Room for a body of these half extents.
    fn can_build(&self, surface: SurfaceId, at: Pos, half: Pos) -> bool;
}

/// Something the caller must do, or may want to show.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Effect {
    /// A turret is running out: call [`Combat::give_rounds`], now or when there is
    /// something to load. Not repeated until then.
    NeedRounds { turret: BodyId, tag: u32 },
    /// An electric turret now draws `rate` microjoules per tick for shooting.
    Draw { turret: BodyId, tag: u32, rate: u64 },
    /// Health of a structure, turret or nest after a hit.
    Damaged { body: BodyId, tag: u32, health: u64 },
    /// Gone from the crate. Remove the entity and leave `leaves` behind.
    /// `life` and `facing` as in [`CreatureView`]; 0 for what is no creature.
    Died { body: BodyId, tag: u32, kind: Kind, surface: SurfaceId, pos: Pos, leaves: u32, by: ForceId, life: u8, facing: u16 },
    /// Settlers built a nest or turret. Its tag is zero until set.
    Founded { body: BodyId, kind: Kind, spec: u16, surface: SurfaceId, pos: Pos, force: ForceId },
    /// A gate became passable or impassable.
    Gate { body: BodyId, tag: u32, open: bool },
    /// One of the tender trees of the chunk suffers.
    Trees { surface: SurfaceId, cx: i32, cy: i32 },
    /// A shot without a projectile, for show.
    Beam { shot: ShotSpecId, surface: SurfaceId, from: Pos, to: Pos },
}

/// A request for `on_timer(token)`.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Wake {
    /// Before the combat stage of tick `at`, which is always after the last tick.
    At { at: Tick, token: u32 },
    /// In the first tick in which clock `clock` has reached `end`.
    Clock { clock: u32, end: u64, token: u32 },
}

/// Output of the crate. The caller drains it after every call.
#[derive(Default, Debug)]
pub struct Outbox {
    pub effects: Vec<Effect>,
    pub wakes: Vec<Wake>,
}

// Tokens: the job in the upper three bits, in the order of the tick.
const T_SHOT: u32 = 0;
const T_PATCH: u32 = 1;
const T_GATE: u32 = 2;
const T_NEST: u32 = 3;
const T_FORCE: u32 = 4;
const T_CREATURE: u32 = 5;
const T_TURRET: u32 = 6;
const TOKEN_BITS: u32 = 29;

record! {
    /// A body that may be gone by now.
    #[derive(Clone, Copy, PartialEq, Eq, Debug)]
    struct Ref {
        id: u32,
        gen: u32,
    }
}
impl Ref {
    const NONE: Ref = Ref { id: NIL, gen: 0 };
}

record! {
    #[derive(Clone, Copy)]
    struct Body {
        kind: u8,
        force: u8,
        surface: u16,
        spec: BodySpecId,
        pos: Pos,
        tag: u32,
        /// Unique over all bodies that ever had this id.
        gen: u32,
        /// Index of the creature, turret, nest or gate.
        part: u32,
        /// Index into `hurts`, or `NIL` at full health.
        hurt: u32,
        /// Patches sticking to it.
        burns: u32,
    }
}

record! {
    /// Health of a damaged body at tick `at`; it heals from there.
    #[derive(Clone, Copy)]
    struct Hurt {
        health: u64,
        at: u64,
    }
}

record! {
    #[derive(Clone, Copy)]
    struct Creature {
        body: u32,
        spec: CreatureSpecId,
        state: u8,
        nest: u32,
        group: u32,
        /// Its place in the group, from the group's anchor.
        seat: Pos,
        target: Ref,
        /// Where it rests.
        home: Pos,
        /// Movement in the last tick.
        vel: Pos,
        /// Part of a unit left over from the last step, in 1/256.
        frac: u32,
        /// Start of the chase.
        since: u64,
        origin: Pos,
        /// Next blow, and the earliest tick for one.
        strike: u64,
        /// It is busy with a wall, and here it came to this or the last one.
        at_wall: bool,
        wall: Pos,
    }
    derived {
        listed: bool,
    }
}

record! {
    #[derive(Clone)]
    struct Turret {
        body: u32,
        spec: TurretSpecId,
        clock: u32,
        enabled: bool,
        /// Direction it was built in, and where it points.
        facing: u16,
        aim: u16,
        ammo: AmmoSpecId,
        rounds: u32,
        asked: bool,
        /// Has a target; next look at clock value `ready`. Otherwise it looks
        /// at tick `look`, or never.
        engaged: bool,
        target: Ref,
        ready: u64,
        look: u64,
        /// Unfolded until this tick.
        warm: u64,
        /// Groups to shoot first, best first, and whether to spare all others.
        priority: Vec<u16>,
        only_priority: bool,
        /// Enemies it finished off, and what it took off them, in [`HP`].
        kills: u32 [since form::BUTTONS, else 0],
        dealt: u64 [since form::BUTTONS, else 0],
    }
}

record! {
    #[derive(Clone)]
    struct Nest {
        body: u32,
        spec: NestSpecId,
        /// Resting or alerted creatures, by index.
        owned: Vec<u32>,
        /// Pollution waiting to be spent.
        store: u64,
        /// Next spawn, or zero.
        spawn: u64,
        /// Deaf to calls until then.
        calm: u64,
    }
}

record! {
    #[derive(Clone, Copy)]
    struct Gate {
        body: u32,
        state: u8,
        at: u64,
        /// Stays open until told otherwise.
        held: bool,
    }
}

record! {
    #[derive(Clone)]
    struct Group {
        surface: u16,
        force: u8,
        purpose: u8,
        phase: u8,
        rally: Pos,
        /// Where the group is; members keep their place around it.
        anchor: Pos,
        frac: u32,
        speed: u32,
        /// Chunk settlers go to.
        goal: Pos,
        /// Chunks, and the one it is heading for.
        path: Vec<Pos>,
        leg: u32,
        depart: u64,
        started: u32,
        /// Places given out so far.
        places: u32,
        raids: u8,
        members: Vec<u32>,
    }
    derived {
        /// Members with nothing left to hunt.
        idle: u32,
    }
}

record! {
    /// A projectile in flight.
    #[derive(Clone, Copy)]
    struct Shot {
        shot: ShotSpecId,
        surface: u16,
        force: u8,
        source: Ref,
        target: Ref,
        from: Pos,
        to: Pos,
        /// Damage multiplier in 1/65536.
        power: u32,
        depart: u64,
        arrive: u64,
    }
}

record! {
    #[derive(Clone, Copy)]
    struct Patch {
        spec: PatchSpecId,
        surface: u16,
        force: u8,
        source: Ref,
        /// `Ref::NONE` on the ground.
        host: Ref,
        pos: Pos,
        power: u32,
        left: u32,
        at: u64,
    }
}

record! {
    #[derive(Clone, Default)]
    struct Force {
        enemies: u64,
        /// Evolves, raids and expands.
        hive: bool,
        evolution: u64,
        /// Next expansion party, or zero.
        expand: u64,
        /// Bonuses in 1/65536: damage and speed per category, damage per
        /// turret spec, and range per turret spec.
        damage: Vec<u32>,
        speed: Vec<u32>,
        turret: Vec<u32>,
        range: Vec<u32>,
    }
}

/// A turret that can reach into a chunk.
#[derive(Clone, Copy, PartialEq)]
struct Cover {
    turret: u32,
    force: u8,
    mask: u8,
}

record! {
    #[derive(Clone)]
    struct Chunk {
        surface: u16,
        at: Pos,
        amount: u64,
        /// What the neighbours passed on in even and odd periods.
        inbox: [u64; 2],
        /// Emission per tick, since when, and what came before: in periods that
        /// are over, and in the one of `since`.
        rate: u64,
        since: u64,
        closed: u64,
        open: u64,
        known: bool,
        tiles: u64,
        trees: u32,
        per_tree: u64,
        tender: u32,
    }
    derived {
        /// In the rotation.
        listed: bool,
        /// Neighbours' indexes plus one, or zero.
        near: [u32; 4],
        nests: Vec<u32>,
        cover: Vec<Cover>,
        /// Structures and turrets of forces that are not hives.
        structures: u32,
    }
}

/// Items with stable indexes; the last one freed is reused first.
#[derive(Clone)]
struct Slab<T> {
    items: Vec<T>,
    live: Vec<bool>,
    free: Vec<u32>,
}
impl<T> Default for Slab<T> {
    fn default() -> Self {
        Slab { items: Vec::new(), live: Vec::new(), free: Vec::new() }
    }
}
impl<T> Slab<T> {
    fn add(&mut self, x: T) -> u32 {
        match self.free.pop() {
            Some(i) => {
                self.items[i as usize] = x;
                self.live[i as usize] = true;
                i
            }
            None => {
                self.items.push(x);
                self.live.push(true);
                self.items.len() as u32 - 1
            }
        }
    }
    fn remove(&mut self, i: u32) {
        assert!(std::mem::replace(&mut self.live[i as usize], false));
        self.free.push(i);
    }
    #[inline]
    fn get(&self, i: u32) -> Option<&T> {
        if *self.live.get(i as usize)? {
            Some(&self.items[i as usize])
        } else {
            None
        }
    }
    fn iter(&self) -> impl Iterator<Item = (u32, &T)> {
        self.items.iter().enumerate().filter(|(i, _)| self.live[*i]).map(|(i, x)| (i as u32, x))
    }
    fn len(&self) -> usize {
        self.items.len() - self.free.len()
    }
}
impl<T> std::ops::Index<u32> for Slab<T> {
    type Output = T;
    #[inline]
    fn index(&self, i: u32) -> &T {
        debug_assert!(self.live[i as usize]);
        &self.items[i as usize]
    }
}
impl<T> std::ops::IndexMut<u32> for Slab<T> {
    #[inline]
    fn index_mut(&mut self, i: u32) -> &mut T {
        debug_assert!(self.live[i as usize]);
        &mut self.items[i as usize]
    }
}

/// Work done, for tests and profiling. Not state.
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
pub struct Work {
    pub chunks_visited: u64,
    pub timers: u64,
    pub groups_visited: u64,
    pub creatures_moved: u64,
    pub turrets_run: u64,
    pub paths_searched: u64,
}

#[derive(Default)]
struct KeyHasher(u64);
impl Hasher for KeyHasher {
    fn write(&mut self, _: &[u8]) {
        unreachable!("only u64 keys")
    }
    fn write_u64(&mut self, v: u64) {
        self.0 = mix(v);
    }
    fn finish(&self) -> u64 {
        self.0
    }
}
type Map = HashMap<u64, u32, BuildHasherDefault<KeyHasher>>;

fn place_key(surface: u16, x: i32, y: i32) -> u64 {
    const M: u64 = (1 << 24) - 1;
    (surface as u64) << 48 | (x as u64 & M) << 24 | (y as u64 & M)
}

/// Everything about fighting in a world.
pub struct Combat {
    now: Tick,
    tuning: Tuning,
    settings: Settings,
    body_specs: Vec<BodySpec>,
    shot_specs: Vec<ShotSpec>,
    patch_specs: Vec<PatchSpec>,
    ammo_specs: Vec<AmmoSpec>,
    turret_specs: Vec<TurretSpec>,
    creature_specs: Vec<CreatureSpec>,
    nest_specs: Vec<NestSpec>,
    forces: Vec<Force>,
    bodies: Slab<Body>,
    hurts: Slab<Hurt>,
    creatures: Slab<Creature>,
    turrets: Slab<Turret>,
    nests: Slab<Nest>,
    gates: Slab<Gate>,
    groups: Slab<Group>,
    shots: Slab<Shot>,
    patches: Slab<Patch>,
    /// Never removed.
    chunks: Vec<Chunk>,
    /// Pollution that entered the air since evolution last looked at it.
    produced: u64,
    /// Totals since the start.
    emitted: u64,
    absorbed: u64,
    /// Three to a surface, see [`Combat::taken`].
    taken: Vec<u128>,

    // Derived.
    index: Index,
    shot_index: Index,
    /// Projectiles with too long a flight for the index.
    long_shots: Vec<u32>,
    chunk_at: Map,
    /// Hostile creatures cannot enter a tile in here unless it is an open gate.
    tile_at: Map,
    patch_at: BTreeMap<(u64, u64), u32>,
    /// Polluted chunks by the tick of the period in which they are visited,
    /// each sorted by surface and position.
    rotation: Vec<Vec<u32>>,
    /// Creatures on the move; sorted once per tick if `movers_new`.
    movers: Vec<u32>,
    movers_new: bool,
    /// Turrets that must look in the next turret stage.
    looks: Vec<u32>,
    paths: path::Paths,
    /// A group has set off in this tick.
    set_off: bool,
    max_half: i32,
    due: Vec<u32>,
    /// False between ticks and in the turret stage.
    in_tick: bool,
    scratch: Vec<u32>,
    /// Where creatures set off or entered a chunk since the last drain.
    entered: Vec<(SurfaceId, Pos)>,
    sight: query::Sight,
    work: Work,
    /// Drained by the caller.
    pub out: Outbox,
}

impl Default for Combat {
    fn default() -> Self {
        Combat {
            now: 0,
            tuning: Tuning::default(),
            settings: Settings::default(),
            body_specs: vec![],
            shot_specs: vec![],
            patch_specs: vec![],
            ammo_specs: vec![],
            turret_specs: vec![],
            creature_specs: vec![],
            nest_specs: vec![],
            forces: vec![Force::default(); MAX_FORCES],
            bodies: Slab::default(),
            hurts: Slab::default(),
            creatures: Slab::default(),
            turrets: Slab::default(),
            nests: Slab::default(),
            gates: Slab::default(),
            groups: Slab::default(),
            shots: Slab::default(),
            patches: Slab::default(),
            chunks: vec![],
            produced: 0,
            emitted: 0,
            absorbed: 0,
            taken: vec![],
            index: Index::new(11),
            shot_index: Index::new(13),
            long_shots: vec![],
            chunk_at: Map::default(),
            tile_at: Map::default(),
            patch_at: BTreeMap::new(),
            rotation: vec![vec![]; PERIOD as usize],
            movers: vec![],
            movers_new: false,
            looks: vec![],
            paths: path::Paths::default(),
            set_off: false,
            max_half: 0,
            due: vec![],
            in_tick: false,
            scratch: vec![],
            entered: vec![],
            sight: Default::default(),
            work: Work::default(),
            out: Outbox::default(),
        }
    }
}

impl Combat {
    pub fn new(settings: Settings) -> Self {
        Combat { settings, ..Default::default() }
    }
    pub fn settings(&self) -> &Settings {
        &self.settings
    }
    pub fn set_settings(&mut self, s: Settings) {
        self.settings = s;
    }
    pub fn tuning(&self) -> Tuning {
        self.tuning
    }
    /// Takes effect for decisions made from now on. The path radius and the
    /// catch-up speed are fixed once there are bodies.
    pub fn set_tuning(&mut self, t: Tuning) {
        assert!(t.look_ticks > 0 && t.path_radius > 0 && t.catch_up >= 256);
        let same = t.path_radius == self.tuning.path_radius && t.catch_up == self.tuning.catch_up;
        assert!(self.bodies.len() == 0 || same);
        self.tuning = t;
    }
    pub fn work(&self) -> Work {
        self.work
    }

    // Specs. All bodies come first.

    pub fn add_body_spec(&mut self, s: BodySpec) -> BodySpecId {
        assert!(s.health > 0 && s.class.is_power_of_two() && s.class <= class::BARRIER);
        assert!(self.bodies.len() == 0, "body specs come before bodies");
        assert!(s.half.x >= 0 && s.half.y >= 0);
        self.max_half = self.max_half.max(s.half.x).max(s.half.y);
        self.body_specs.push(s);
        BodySpecId(self.body_specs.len() as u16 - 1)
    }
    pub fn add_shot_spec(&mut self, s: ShotSpec) -> ShotSpecId {
        self.shot_specs.push(s);
        ShotSpecId(self.shot_specs.len() as u16 - 1)
    }
    pub fn add_patch_spec(&mut self, s: PatchSpec) -> PatchSpecId {
        assert!(s.interval > 0);
        self.patch_specs.push(s);
        PatchSpecId(self.patch_specs.len() as u16 - 1)
    }
    pub fn add_ammo_spec(&mut self, s: AmmoSpec) -> AmmoSpecId {
        self.ammo_specs.push(s);
        AmmoSpecId(self.ammo_specs.len() as u16 - 1)
    }
    pub fn add_turret_spec(&mut self, s: TurretSpec) -> TurretSpecId {
        assert!(Supply::from_u8(s.supply).is_some() && RangeMode::from_u8(s.attack.mode).is_some());
        assert!(s.supply == Supply::Rounds as u8 || s.attack.shot.is_some());
        self.turret_specs.push(s);
        TurretSpecId(self.turret_specs.len() as u16 - 1)
    }
    pub fn add_creature_spec(&mut self, s: CreatureSpec) -> CreatureSpecId {
        assert!(self.body_specs[s.body.idx()].class == class::CREATURE && s.attack.shot.is_some());
        self.creature_specs.push(s);
        CreatureSpecId(self.creature_specs.len() as u16 - 1)
    }
    pub fn add_nest_spec(&mut self, s: NestSpec) -> NestSpecId {
        assert!(s.units.iter().all(|c| !c.turret));
        self.nest_specs.push(s);
        NestSpecId(self.nest_specs.len() as u16 - 1)
    }

    // Forces.

    /// Which forces `force` attacks, as bits.
    pub fn set_enemies(&mut self, force: ForceId, enemies: u64) {
        self.forces[force.idx()].enemies = enemies;
        for t in 0..self.turrets.items.len() as u32 {
            if self.turrets.get(t).is_some() {
                self.look_soon(t);
            }
        }
    }
    /// Makes a force evolve, raid and expand. Call before it has nests.
    pub fn set_hive(&mut self, force: ForceId, evolution: u64) {
        let f = &mut self.forces[force.idx()];
        f.hive = true;
        f.evolution = evolution.min(EVOLUTION_ONE);
    }
    /// Research bonuses in 1/65536 on top of one: damage and rate of fire of an
    /// ammunition category.
    pub fn set_category_bonus(&mut self, force: ForceId, category: u8, damage: u32, speed: u32) {
        let f = &mut self.forces[force.idx()];
        put_at(&mut f.damage, category as usize, damage);
        put_at(&mut f.speed, category as usize, speed);
    }
    pub fn set_turret_bonus(&mut self, force: ForceId, spec: TurretSpecId, damage: u32) {
        put_at(&mut self.forces[force.idx()].turret, spec.idx(), damage);
    }

    /// Extra range in 1/65536 for turrets of a spec.
    pub fn set_range_bonus(&mut self, force: ForceId, spec: TurretSpecId, range: u32) {
        let of = |c: &Combat, t: u32| {
            c.turrets.get(t).is_some_and(|x| x.spec == spec && c.bodies[x.body].force == force.0)
        };
        let ours: Vec<u32> = (0..self.turrets.items.len() as u32).filter(|&t| of(self, t)).collect();
        ours.iter().for_each(|&t| self.cover(t, false));
        put_at(&mut self.forces[force.idx()].range, spec.idx(), range);
        for t in ours {
            self.cover(t, true);
            self.look_soon(t);
        }
    }

    #[inline]
    fn hostile(&self, a: u8, b: u8) -> bool {
        self.forces[a as usize].enemies >> b & 1 != 0
    }

    // Time.

    /// The tick in which something that happens now takes effect.
    #[inline]
    pub fn turn(&self) -> Tick {
        self.now + !self.in_tick as u64
    }
    fn wake(&mut self, at: Tick, job: u32, i: u32) {
        debug_assert!(at > self.now && i < 1 << TOKEN_BITS);
        self.out.wakes.push(Wake::At { at, token: job << TOKEN_BITS | i });
    }
    /// The job behind `token` is due. Processed by the next [`Combat::tick`] in
    /// a fixed order, however the calls are ordered.
    #[inline]
    pub fn on_timer(&mut self, token: u32) {
        self.due.push(token);
    }

    /// For a caller that puts clock deadlines on a timing wheel: the clock and
    /// value a token waits for, if it still waits for a clock. An event that
    /// came early because the clock slowed has to be filed again.
    pub fn awaited(&self, token: u32) -> Option<(u32, u64)> {
        if token >> TOKEN_BITS != T_TURRET {
            return None;
        }
        let t = self.turrets.get(token & ((1 << TOKEN_BITS) - 1))?;
        (t.engaged && t.clock < NO_CLOCK).then_some((t.clock, t.ready))
    }

    /// Chunks that creatures set off in or entered since the last call, for a
    /// caller that enters bodies only where there may be a fight. They repeat.
    pub fn drain_entered(&mut self, mut f: impl FnMut(SurfaceId, i32, i32)) {
        self.entered.drain(..).for_each(|(s, c)| f(s, c.x, c.y));
    }
    fn enters(&mut self, body: u32) {
        let b = &self.bodies[body];
        let at = (SurfaceId(b.surface), chunk_of(b.pos));
        if self.entered.last() != Some(&at) {
            self.entered.push(at);
        }
    }
    /// Whether an enemy turret could hit a body of this class and force that
    /// has its centre in this chunk.
    pub fn is_watched(&self, surface: SurfaceId, pos: Pos, force: ForceId, class: u8) -> bool {
        let c = self.find_chunk(surface.0, chunk_of(pos));
        c.is_some_and(|c| self.chunks[c as usize].cover.iter().any(|e| e.mask & class != 0 && self.hostile(e.force, force.0)))
    }

    /// The combat stage of tick `now`. `clocks` holds the current value of every
    /// clock given to a turret.
    pub fn tick(&mut self, now: Tick, rng: &mut Rng, clocks: &[u64], q: &impl Query) {
        assert!(now > self.now || now == 0);
        self.now = now;
        self.in_tick = true;
        self.entered.clear();
        self.pollution_stage(q);

        let mut due = std::mem::take(&mut self.due);
        if !due.is_empty() {
            due.sort_unstable();
            due.dedup();
            self.work.timers += due.len() as u64;
        }
        let end_of = |job: u32| due.partition_point(|t| t >> TOKEN_BITS <= job);
        let (early, blows) = (end_of(T_FORCE), end_of(T_CREATURE));
        for &t in &due[..early] {
            let i = t & ((1 << TOKEN_BITS) - 1);
            match t >> TOKEN_BITS {
                T_SHOT => self.shot_arrives(i),
                T_PATCH => self.patch_pulse(i),
                T_GATE => self.gate_timer(i),
                T_NEST => self.nest_timer(i, rng),
                _ => self.expansion_timer(i, rng, q),
            }
        }
        self.set_off = false;
        if self.groups.len() > 0 {
            for g in 0..self.groups.items.len() as u32 {
                if self.groups.live[g as usize] {
                    self.work.groups_visited += 1;
                    self.group_step(g, rng, q);
                }
            }
        }
        for &t in &due[early..blows] {
            self.creature_timer(t & ((1 << TOKEN_BITS) - 1), rng);
        }
        self.move_creatures();
        self.in_tick = false;
        for &t in &due[blows..] {
            self.looks.push(t & ((1 << TOKEN_BITS) - 1));
        }
        due.clear();
        self.due = due;
        self.turret_stage(clocks);
    }

    /// For the end of an import: does what the first tick would do for
    /// everything at once and later ones for next to nothing. The first look of
    /// all turrets, and what the ground takes up under all dirty air.
    pub fn settle(&mut self, clocks: &[u64], q: &impl Query) {
        self.settle_turrets(clocks);
        for c in self.chunks.iter_mut().filter(|c| !c.known && c.active()) {
            c.learn(q.land(SurfaceId(c.surface), c.at.x, c.at.y));
        }
    }

    // Bodies.

    fn make_ref(&self, id: u32) -> Ref {
        self.bodies.get(id).map_or(Ref::NONE, |b| Ref { id, gen: b.gen })
    }
    #[inline]
    fn deref(&self, r: Ref) -> Option<&Body> {
        self.bodies.get(r.id).filter(|b| b.gen == r.gen)
    }
    #[inline]
    fn body_spec(&self, b: &Body) -> &BodySpec {
        &self.body_specs[b.spec.idx()]
    }

    #[allow(clippy::too_many_arguments)]
    fn add_body(&mut self, kind: Kind, spec: BodySpecId, surface: u16, force: u8, pos: Pos, tag: u32, part: u32) -> u32 {
        assert!((force as usize) < MAX_FORCES);
        // A dead slot keeps the generation for the next one.
        let gen = self.bodies.free.last().map_or(0, |&i| self.bodies.items[i as usize].gen.wrapping_add(1));
        let b = Body { kind: kind as u8, force, surface, spec, pos, tag, gen, part, hurt: NIL, burns: 0 };
        let id = self.bodies.add(b);
        self.file(id);
        id
    }

    /// Enters a body into the derived indexes.
    fn file(&mut self, id: u32) {
        let b = self.bodies[id];
        let s = &self.body_specs[b.spec.idx()];
        let node = Node { pos: b.pos, half: s.half, force: b.force, plane: s.class.trailing_zeros() as u8, surface: b.surface, pace: 0 };
        let blocks = s.blocks;
        self.index.insert(id, node);
        if blocks {
            let (x0, y0, x1, y1) = tiles(b.pos, node.half);
            for y in y0..=y1 {
                for x in x0..=x1 {
                    let at = self.tile_at.entry(place_key(b.surface, x, y)).or_insert(id);
                    *at = id.min(*at);
                }
            }
        }
        if self.counts_as_structure(&b) {
            let c = self.chunk(b.surface, chunk_of(b.pos));
            self.chunks[c as usize].structures += 1;
        }
    }

    fn counts_as_structure(&self, b: &Body) -> bool {
        matches!(Kind::from_u8(b.kind), Some(Kind::Structure | Kind::Turret))
            && self.body_spec(b).class & (class::STRUCTURE | class::MILITARY | class::BARRIER) != 0
            && !self.forces[b.force as usize].hive
    }

    /// Takes a body out of the world without a word.
    fn drop_body(&mut self, id: u32) {
        let b = self.bodies[id];
        self.index.remove(id);
        let s = &self.body_specs[b.spec.idx()];
        if s.blocks {
            let (x0, y0, x1, y1) = tiles(b.pos, s.half);
            for y in y0..=y1 {
                for x in x0..=x1 {
                    self.vacate(b.surface, x, y, id);
                }
            }
        }
        if self.counts_as_structure(&b) {
            let c = self.chunk(b.surface, chunk_of(b.pos));
            self.chunks[c as usize].structures -= 1;
        }
        if b.hurt != NIL {
            self.hurts.remove(b.hurt);
        }
        match Kind::from_u8(b.kind) {
            Some(Kind::Creature) => self.drop_creature(b.part),
            Some(Kind::Turret) => self.drop_turret(b.part),
            Some(Kind::Nest) => self.drop_nest(b.part),
            _ if b.part != NIL => self.gates.remove(b.part),
            _ => {}
        }
        self.bodies.remove(id);
    }

    /// A tile belongs to the blocking body with the lowest id on it, and `id`
    /// is no longer there.
    fn vacate(&mut self, surface: u16, x: i32, y: i32, id: u32) {
        let k = place_key(surface, x, y);
        if self.tile_at.get(&k) != Some(&id) {
            return;
        }
        let mut heir = NIL;
        for plane in 0..class::COUNT {
            self.index.in_rect(surface, plane, Rect::around(Pos::from_tile(x, y), self.max_half + FX), |i, n| {
                let (x0, y0, x1, y1) = tiles(n.pos, n.half);
                let there = (x0..=x1).contains(&x) && (y0..=y1).contains(&y);
                if there && i < heir && self.body_specs[self.bodies[i].spec.idx()].blocks {
                    heir = i;
                }
            });
        }
        match heir {
            NIL => self.tile_at.remove(&k),
            _ => self.tile_at.insert(k, heir),
        };
    }

    /// A wall, gate, machine, player or vehicle. Those that move must not block.
    pub fn add_structure(&mut self, spec: BodySpecId, surface: SurfaceId, force: ForceId, pos: Pos, tag: u32) -> BodyId {
        let id = self.add_body(Kind::Structure, spec, surface.0, force.0, pos, tag, NIL);
        if self.body_specs[spec.idx()].gate_ticks > 0 {
            self.bodies[id].part = self.gates.add(Gate { body: id, state: GateState::Closed as u8, at: 0, held: false });
        }
        self.stir(id);
        BodyId(id)
    }
    /// The entity was removed by other means than this crate.
    pub fn remove(&mut self, id: BodyId) {
        self.drop_body(id.0);
    }
    /// A player or vehicle has moved.
    pub fn move_body(&mut self, id: BodyId, pos: Pos) {
        let b = self.bodies[id.0];
        let s = &self.body_specs[b.spec.idx()];
        assert!(b.kind == Kind::Structure as u8 && !s.blocks);
        let (old, new) = (chunk_of(b.pos), chunk_of(pos));
        if old != new && self.counts_as_structure(&b) {
            let (old, new) = (self.chunk(b.surface, old), self.chunk(b.surface, new));
            self.chunks[old as usize].structures -= 1;
            self.chunks[new as usize].structures += 1;
        }
        self.bodies[id.0].pos = pos;
        self.index.moved(id.0, pos);
        self.stir(id.0);
        self.noticed(id.0);
    }
    pub fn set_tag(&mut self, id: BodyId, tag: u32) {
        self.bodies[id.0].tag = tag;
    }

    /// A friendly vehicle is near: opens the gate, or keeps it open.
    pub fn approach_gate(&mut self, id: BodyId) {
        let (b, now) = (self.bodies[id.0], self.turn());
        let s = self.body_spec(&b);
        let (ticks, hold) = (s.gate_ticks as u64, s.gate_hold as u64);
        let g = &mut self.gates[b.part];
        match GateState::from_u8(g.state) {
            Some(GateState::Closed) => (g.state, g.at) = (GateState::Opening as u8, now + ticks),
            // Opens again from where it is.
            Some(GateState::Closing) => (g.state, g.at) = (GateState::Opening as u8, now + ticks - (g.at - now).min(ticks)),
            Some(GateState::Open) => g.at = now + hold.max(1),
            _ => return,
        }
        g.at = g.at.max(self.now + 1);
        let at = g.at;
        self.wake(at, T_GATE, b.part);
    }
    /// Opens the gate and keeps it open, or lets it close when its time is up.
    pub fn hold_gate(&mut self, id: BodyId, on: bool) {
        let part = self.bodies[id.0].part;
        if std::mem::replace(&mut self.gates[part].held, on) != on {
            // Either way: its time to stay open starts again now.
            self.approach_gate(id);
        }
    }
    /// For imports: a gate that stands open closes as if just passed.
    pub fn set_gate_open(&mut self, id: BodyId) {
        let part = self.bodies[id.0].part;
        self.gates[part].state = GateState::Open as u8;
        self.approach_gate(id);
    }
    fn gate_timer(&mut self, i: u32) {
        let Some(&g) = self.gates.get(i) else { return };
        if g.state == GateState::Closed as u8 || g.at > self.now {
            return;
        }
        let b = self.bodies[g.body];
        let s = self.body_spec(&b);
        let (ticks, hold) = (s.gate_ticks as u64, s.gate_hold as u64);
        let mut tell = |open| self.out.effects.push(Effect::Gate { body: BodyId(g.body), tag: b.tag, open });
        let (state, wait) = match GateState::from_u8(g.state) {
            Some(GateState::Open) if g.held => (GateState::Open, 0),
            Some(GateState::Opening) => {
                tell(true);
                (GateState::Open, hold.max(1))
            }
            Some(GateState::Open) => {
                tell(false);
                (GateState::Closing, ticks)
            }
            _ => (GateState::Closed, 0),
        };
        self.gates[i] = Gate { state: state as u8, at: self.now + wait, ..g };
        if wait > 0 {
            self.wake(self.now + wait, T_GATE, i);
        }
    }
    /// Whether creatures of `force` cannot pass this tile, and because of whom.
    fn blocker(&self, surface: u16, tile: (i32, i32), force: u8) -> Option<u32> {
        let id = *self.tile_at.get(&place_key(surface, tile.0, tile.1))?;
        let b = &self.bodies[id];
        let open = b.kind == Kind::Structure as u8 && b.part != NIL && self.gates[b.part].state == GateState::Open as u8;
        (self.hostile(force, b.force) && !open).then_some(id)
    }

    /// Rebuilds everything derived.
    fn rebuild(&mut self) {
        for s in &self.body_specs {
            self.max_half = self.max_half.max(s.half.x).max(s.half.y);
        }
        for i in 0..self.chunks.len() as u32 {
            let c = &self.chunks[i as usize];
            self.chunk_at.insert(place_key(c.surface, c.at.x, c.at.y), i);
        }
        for i in 0..self.chunks.len() as u32 {
            if self.chunks[i as usize].active() {
                self.enlist(i);
            }
        }
        for id in 0..self.bodies.items.len() as u32 {
            if self.bodies.live[id as usize] {
                self.file(id);
            }
        }
        for i in 0..self.nests.items.len() as u32 {
            if self.nests.live[i as usize] {
                self.file_nest(i);
            }
        }
        for i in 0..self.turrets.items.len() as u32 {
            if let Some(t) = self.turrets.get(i) {
                if !t.engaged && t.look <= self.now + 1 {
                    self.looks.push(i);
                }
                self.cover(i, true);
            }
        }
        for i in 0..self.creatures.items.len() as u32 {
            let Some(&c) = self.creatures.get(i) else { continue };
            let s = State::from_u8(c.state).unwrap();
            if s.moving() {
                self.index.set_pace(c.body, self.pace(c.spec));
                self.creatures[i].listed = true;
                self.movers.push(i);
            }
            if let Some(true) = (c.group != NIL).then(|| self.groups.live[c.group as usize]) {
                let g = &mut self.groups[c.group];
                g.idle += (s == State::Halt && g.phase == Phase::Hunt as u8) as u32;
            }
        }
        for i in 0..self.shots.items.len() as u32 {
            if self.shots.live[i as usize] {
                self.file_shot(i);
            }
        }
        for (i, p) in self.patches.iter() {
            self.patch_at.insert(p.key(), i);
        }
    }
}

fn put_at(v: &mut Vec<u32>, i: usize, x: u32) {
    if v.len() <= i {
        v.resize(i + 1, 0);
    }
    v[i] = x;
}

/// Adds to or removes from a sorted list.
fn sorted_insert(v: &mut Vec<u32>, x: u32) {
    if let Err(i) = v.binary_search(&x) {
        v.insert(i, x);
    }
}
fn sorted_remove(v: &mut Vec<u32>, x: u32) {
    if let Ok(i) = v.binary_search(&x) {
        v.remove(i);
    }
}
