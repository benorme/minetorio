//! The world: storage, the tick, actions, snapshots.

use crate::action::*;
use crate::circuits::Circ; // --- circuits ---
use crate::belts::{BeltRow, LoaderRow, SurfaceBelts};
use crate::crafter::Crafters;
use crate::drill::Drills;
use crate::entity::*;
use crate::force::{Bonuses, Force};
use crate::inserter::Inserters;
use crate::inventory::*;
use crate::job::{ClockId, Clocks, Job};
use crate::lab::Labs;
use crate::power::{Grid, PoleRow, SourceRow};
use crate::older::Older;
use crate::proto::*;
use crate::robots::{Robots, ROBOT}; // robots
use crate::snap::{Snap, side_by_side};
use crate::stats::{Count, Stats};
use crate::surface::{Day, Surface, TileRect};
use crate::timing::{Stage, StageTimes};
use crate::wheel::{TimerEvent, Wheel, BLOCK};
use std::collections::BTreeMap;
use std::io::{self, Write};
use std::sync::Arc;
use tp_base::*;

/// Follows from the list in `tp-base/src/form.rs`: on any change to saved fields or to the tick
/// order, add a name to its end. `docs/DESIGN.md`, "Snapshots", says what else.
pub const SNAPSHOT_VERSION: u32 = form::NEWEST;
const MAGIC: u32 = u32::from_le_bytes(*b"TPSW");
/// Bytes of a stored world up to and with its form.
pub const HEAD: usize = 8;
/// Largest coordinate that can be built on, in position units.
pub(crate) const EDGE: u32 = 1 << 30;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct InertRow { pub id: EntityId }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct ChestRow {
        pub id: EntityId,
        pub inv: InvId,
        /// Robots: index of its network side, `u32::MAX` for plain storage.
        pub(crate) logi: u32,
        /// Space: a constant of `space_docks::dock`, 0 for other chests.
        pub(crate) dock: u8,
    }
}
pub struct World {
    pub(crate) protos: Arc<Prototypes>,
    pub(crate) now: Tick,
    pub(crate) seed: u64,
    /// Random draws so far; with `seed` this is the whole generator state.
    pub(crate) draws: u64,
    pub(crate) clocks: Clocks,
    pub(crate) ents: Entities,
    pub(crate) inv: Inventories,
    pub(crate) wheel: Wheel,
    pub(crate) surfaces: Vec<Surface>,
    pub(crate) stats: Stats,
    pub(crate) grid: Grid,
    /// Fluid amounts held by machines, 1/65536 unit, then a tap for each.
    pub(crate) fluids: RangePool<u64>,
    pub(crate) inert: Vec<InertRow>,
    /// Which way each cliff runs, as in [`crate::view::shape::CLIFF`]. Nothing in the tick
    /// asks: it is kept for whoever draws them.
    pub(crate) cliffs: BTreeMap<EntityId, u8>,
    pub(crate) chests: Vec<ChestRow>,
    pub(crate) crafters: Crafters,
    /// One lane network per surface.
    pub(crate) belts: Vec<SurfaceBelts>,
    pub(crate) belt_rows: Vec<BeltRow>,
    pub(crate) loaders: Vec<LoaderRow>,
    pub(crate) inserters: Inserters,
    pub(crate) drills: Drills,
    pub(crate) labs: Labs,
    pub(crate) poles: Vec<PoleRow>,
    pub(crate) sources: Vec<SourceRow>,
    /// Not state: see `deeds.rs`.
    pub(crate) deeds: crate::deeds::Open,
    pub(crate) forces: Vec<Force>,
    // --- circuits ---
    pub(crate) circ: Circ,
    /// Scratch of the circuit stage.
    pub(crate) entries: Vec<tp_circuit::Entry>,
    pub(crate) counts: Vec<((ItemId, QualityId), i32)>,
    pub(crate) flips: Vec<tp_circuit::ReaderId>,
    pub(crate) days: Vec<tp_circuit::Day>,
    // --- fluids ---
    pub(crate) pipes: crate::plumbing::Pipes,
    /// What lies on the ground.
    pub(crate) ground: crate::ground::Ground,
    // --- robots ---
    pub(crate) robots: Robots,
    // --- rail ---
    pub(crate) rails: crate::rail::Rails,
    // --- world-fix ---
    pub(crate) beacons: crate::beacon::Beacons,
    pub(crate) watch: crate::extras::Watch,
    pub(crate) sides: crate::force::Sides,
    // --- combat ---
    pub(crate) combat: crate::combat::Fight,
    // --- space ---
    pub(crate) space: crate::space::Sky,
    pub(crate) lands: crate::land::Lands,
    /// Follows from the prototypes.
    pub(crate) land_stuff: Arc<crate::land::Stuff>,
    pub(crate) seen: crate::seen::Seen,
    /// Sequence number of the action being applied, else `NO_SEQ`.
    acting: u32,
    /// Scratch.
    pub(crate) net_news: Vec<tp_logi::NetId>,
    /// Scratch of the wake stage, empty between ticks: arms that take from belts,
    /// and arms that lay on them.
    pub(crate) hunting: Vec<EntityId>,
    pub(crate) laying: Vec<EntityId>,
    pub(crate) steam: crate::steam::Steam,
    /// Saved but not hashed: peers may hold different future input.
    /// By tick, [`turn`] and sequence number: the order they run in.
    actions: BTreeMap<(Tick, (u16, u32)), ActionKind>,
    /// Saved but not hashed: drained at the host's pace.
    pub(crate) events: Vec<Event>,
    /// Scratch, empty between stages: footprints changed by this tick's
    /// actions, and what was mined by whom.
    pub(crate) edits: Vec<(SurfaceId, TileRect)>,
    pub(crate) mined_by: Vec<(EntityId, PlayerId)>,
    /// Entities that have to find their targets for the first time, or anew.
    pub(crate) fresh: Vec<EntityId>,
    /// Items to put back on `(surface, line, position)` once belts are rebuilt.
    pub(crate) reseed: Vec<(u16, tp_belt::LineId, u16, tp_belt::Payload)>,
    pub(crate) suns: Vec<f64>,
    /// Answers of `ends_early`, by the bits of what was asked.
    pub(crate) early: BTreeMap<(u64, u64), bool>,
    pub(crate) no_bonuses: Bonuses,
    pub(crate) times: StageTimes,
    /// Crafting machines that stopped work in the last tick; found again by their flags.
    pub(crate) spent: Vec<EntityId>,
}

/// The hashed part of the world, in snapshot order. Add new classes here.
macro_rules! world_state {
    ($m:ident!($($to:tt)*)) => {
        $m!(($($to)*) now, seed, draws, clocks, ents, inv, wheel, surfaces, stats, grid, fluids, inert, cliffs, chests, crafters,
            belts, belt_rows, loaders, inserters, drills, labs, poles, sources, forces,
            circ, pipes, ground,
            // --- robots ---
            robots,
            // --- rail ---
            rails,
            // --- world-fix ---
            beacons, watch, sides,
            // --- combat ---
            combat,
            // --- space ---
            space,
            seen)
    };
}

/// One generator per draw, keyed by a counter, because `tp_base::Rng` cannot be
/// saved itself.
pub(crate) fn next_rng(seed: u64, draws: &mut u64) -> Rng {
    *draws += 1;
    Rng::new(seed ^ draws.wrapping_mul(0x9E37_79B9_7F4A_7C15))
}

/// When a player's actions run among those of one tick: the host's come first.
fn turn(player: PlayerId) -> u16 {
    player.0.wrapping_add(1)
}

/// A world as it stood between two ticks. The world can go on while it is written.
pub struct WorldCopy(Vec<Vec<u8>>);

impl WorldCopy {
    /// The parts of the save in their order, then a hash of them all.
    pub fn write(&self, to: &mut impl Write) -> io::Result<()> {
        let mut h = Hasher64::default();
        h.parts(&self.0);
        self.0.iter().try_for_each(|p| to.write_all(p))?;
        to.write_all(&h.finish().to_le_bytes())
    }

    pub fn bytes(&self) -> Vec<u8> {
        let mut all = Vec::with_capacity(self.0.iter().map(Vec::len).sum::<usize>() + 8);
        self.write(&mut all).expect("a Vec takes everything");
        all
    }
}

impl World {
    pub fn new(protos: Arc<Prototypes>, seed: u64) -> World {
        let mut inv = Inventories::default();
        inv.set_stack_sizes(protos.items.iter().map(|(_, p)| p.stack_size).collect());
        World {
            circ: Circ::new(&protos, seed), // --- circuits ---
            entries: Vec::new(),
            counts: Vec::new(),
            flips: Vec::new(),
            days: Vec::new(),
            robots: Robots::new(&protos), // robots
            combat: crate::combat::Fight::new(&protos), // combat
            space: crate::space::Sky::new(&protos),
            seen: Default::default(),
            lands: Default::default(),
            land_stuff: Arc::new(crate::land::Stuff::new(&protos)),
            stats: Stats::new(&protos),
            protos,
            now: 0,
            seed,
            draws: 0,
            clocks: Clocks::default(),
            ents: Entities::default(),
            inv,
            wheel: Wheel::default(),
            surfaces: Vec::new(),
            grid: Grid::default(),
            fluids: RangePool::default(),
            inert: Vec::new(),
            cliffs: BTreeMap::new(),
            chests: Vec::new(),
            crafters: Crafters::default(),
            belts: Vec::new(),
            belt_rows: Vec::new(),
            loaders: Vec::new(),
            inserters: Inserters::default(),
            drills: Drills::default(),
            labs: Labs::default(),
            poles: Vec::new(),
            sources: Vec::new(),
            forces: Vec::new(),
            deeds: Default::default(),
            ground: Default::default(),
            pipes: Default::default(),
            rails: Default::default(),
            beacons: Default::default(),
            watch: Default::default(),
            sides: Default::default(),
            acting: NO_SEQ,
            net_news: Vec::new(),
            hunting: vec![],
            laying: vec![],
            steam: Default::default(),
            actions: BTreeMap::new(),
            events: Vec::new(),
            edits: Vec::new(),
            mined_by: Vec::new(),
            fresh: Vec::new(),
            reseed: Vec::new(),
            suns: Vec::new(),
            early: BTreeMap::new(),
            no_bonuses: Bonuses::default(),
            times: StageTimes::default(),
            spent: Vec::new(),
        }
    }

    // --- the boundary ---------------------------------------------------------

    /// Queue an action for its stamped tick. Order of arrival does not matter.
    pub fn push_action(&mut self, a: Action) -> Result<(), PushError> {
        if a.tick < self.now {
            return Err(PushError::Late);
        }
        let key = (a.tick, (turn(a.player), a.seq));
        if self.actions.contains_key(&key) {
            return Err(PushError::Duplicate);
        }
        self.actions.insert(key, a.kind);
        Ok(())
    }

    /// Move all events since the last drain into `out`, oldest first.
    pub fn drain_events(&mut self, out: &mut Vec<Event>) {
        out.append(&mut self.events);
    }

    // --- the tick ---------------------------------------------------------------

    /// Advance exactly one tick. The stage order is DESIGN section 5.
    pub fn tick(&mut self) {
        self.run(Stage::Actions, World::stage_actions);
        self.run(Stage::Power, World::stage_power);
        self.run(Stage::Deadlines, World::stage_deadlines);
        self.run(Stage::Belts, World::stage_belts);
        self.run(Stage::Wake, World::stage_wake);
        self.run(Stage::Fluids, World::stage_fluids);
        self.run(Stage::Circuits, World::stage_circuits);
        self.run(Stage::Trains, World::stage_trains);
        self.run(Stage::Robots, World::stage_robots);
        self.run(Stage::Combat, World::stage_combat); // combat
        self.run(Stage::Space, World::stage_space);
        self.count_deeds();
        self.run(Stage::Statistics, World::stage_statistics);
        self.now += 1;
        self.times.ticks += 1;
    }

    #[inline]
    fn run(&mut self, stage: Stage, f: impl FnOnce(&mut World)) {
        let t = self.times.start();
        f(self);
        self.times.stop(stage, t);
    }

    fn stage_actions(&mut self) {
        self.robots.told.clear();
        while let Some(e) = self.actions.first_entry() {
            let (tick, (turn, seq)) = *e.key();
            if tick > self.now {
                break;
            }
            let player = PlayerId(turn.wrapping_sub(1));
            let kind = e.remove();
            self.acting = seq;
            if let Err(why) = self.apply(player, kind) {
                self.events.push(Event::ActionRejected { player, seq, reason: why as u8 });
            }
        }
        self.acting = NO_SEQ;
        self.open_wanted();
        self.apply_toggles(); // --- circuits ---
        self.flush_edits();
        self.file_wakes(false); // combat
    }

    /// The wheel slot in insertion order, then each clock's queue while its head
    /// is due.
    fn stage_deadlines(&mut self) {
        let mut cursor = self.wheel.begin(self.now);
        while let Some(b) = self.wheel.next_block(&mut cursor) {
            self.times.events_fired += b.events().len() as u64;
            self.preload(b.events().iter().map(|e| e.entity));
            b.events().iter().for_each(|e| self.fire(e));
        }
        let mut cursor = 0;
        while let Some(e) = self.clocks.pop_due(&mut cursor) {
            self.times.popped += 1;
            self.fire(&e);
        }
    }

    /// Read what a block of events is about to touch, one level of indirection
    /// at a time for the whole block, so the cache misses overlap instead of
    /// queueing up. Has no effect on state.
    #[inline]
    fn preload(&self, ids: impl Iterator<Item = EntityId>) {
        let (mut crafters, mut arms) = ([usize::MAX; BLOCK], [usize::MAX; BLOCK]);
        let (mut c, mut a) = (0, 0);
        for id in ids.take(BLOCK) {
            match self.ents.locate(id) {
                Some((Class::Crafter, i)) => {
                    crafters[c] = i;
                    c += 1;
                }
                Some((Class::Inserter, i)) => {
                    arms[a] = i;
                    a += 1;
                }
                _ => {}
            }
        }
        self.crafters.preload(&crafters[..c], &self.inv);
        self.inserters.preload(&arms[..a], &self.belts);
    }

    #[inline]
    fn fire(&mut self, e: &TimerEvent) {
        if let Some((class, i)) = self.ents.locate(e.entity) {
            if self.ents.token(e.entity) == e.token {
                self.on_timer(class, i);
            }
        } else if e.entity == ROBOT {
            self.robot_timer(e.token);
        } else if e.entity == crate::combat::COMBAT {
            self.combat_timer(e.token); // combat
        } else if e.entity == crate::space::SPACE {
            self.space_timer(e.token);
        }
    }

    // --- jobs -----------------------------------------------------------------------

    /// Fire this entity's timer when `job` is done: on the wheel while its clock
    /// runs at full speed, else in the clock's queue.
    #[inline]
    pub(crate) fn wait_for(&mut self, id: EntityId, job: &Job) {
        if job.clock == ClockId::FROZEN {
            return; // Nothing comes due there; leaving it starts a new wait.
        }
        let token = self.ents.token(id);
        match self.clocks.due(job) {
            Some(at) => self.wheel.schedule(at, id, token),
            None => self.clocks.enqueue(job, id, token),
        }
    }

    /// For timer handlers: false if the clock slowed since the job was put on
    /// the wheel. The job then waits in the clock's queue; do nothing.
    #[inline]
    pub(crate) fn job_ready(&mut self, id: EntityId, job: &Job) -> bool {
        let done = job.done(self.clocks.value(job.clock));
        if !done {
            self.times.deferred += 1;
            self.clocks.enqueue(job, id, self.ents.token(id));
        }
        done
    }

    /// `id` now runs on `clock`, which reads `delta` more than its old one.
    /// Called during stage 1.
    pub(crate) fn shift_jobs(&mut self, id: EntityId, clock: ClockId, delta: i64) {
        match self.ents.locate(id) {
            Some((Class::Crafter, i)) => {
                self.crafter_shift(i, clock, delta);
            }
            Some((Class::Drill, i)) => {
                self.drill_shift(i, clock, delta);
            }
            Some((Class::Lab, i)) => {
                self.labs.hot[i].job.rehome(clock, delta);
                self.lab_restart_timer(i);
            }
            Some((Class::Inserter, i)) => self.inserter_shift(i, clock, delta),
            // --- circuits ---
            Some((Class::Device, i)) => {
                self.circ.devices[i].clock = clock;
                self.circ.moved.push(id);
            }
            Some((Class::Pump, i)) => self.pipes.pumps[i].clock = clock,
            Some((Class::Roboport, i)) => self.roboport_shift(i, clock, delta), // robots
            // --- world-fix ---
            Some((Class::Beacon, i)) => {
                self.beacons.rows[i].clock = clock;
                self.beacons.moved = true;
            }
            // --- combat ---
            Some((Class::Turret, i)) => self.turret_shift(i, clock, delta),
            Some((Class::Radar, i)) => self.radar_shift(i, clock, delta),
            // --- space ---
            Some((Class::Collector, i)) => {
                self.space.collectors[i].clock = clock;
                self.space.moved = true;
            }
            _ => {}
        }
    }
    /// The clock an entity's jobs run on.
    pub fn clock_of(&self, id: EntityId) -> Option<ClockId> {
        Some(match self.ents.locate(id)? {
            (Class::Crafter, i) => self.crafters.hot[i].job.clock,
            (Class::Drill, i) => self.drills.hot[i].job.clock,
            (Class::Lab, i) => self.labs.hot[i].job.clock,
            (Class::Inserter, i) => self.inserters.hot[i].job.clock,
            (Class::Device, i) => self.circ.devices[i].clock,
            (Class::Pump, i) => self.pump_clock(i),
            (Class::Roboport, i) => self.robots.ports[i].clock, // robots
            (Class::Beacon, i) => self.beacons.rows[i].clock, // world-fix
            // --- combat ---
            (Class::Turret, i) => self.combat.turrets[i].clock,
            (Class::Radar, i) => self.combat.radars[i].job.clock,
            (Class::Collector, i) => self.space.collectors[i].clock, // space
            _ => return None,
        })
    }
    /// Put a machine that has not started anything on a clock.
    pub(crate) fn set_clock(&mut self, id: EntityId, clock: ClockId) {
        if let Some(old) = self.clock_of(id) {
            let delta = self.clocks.value(clock).wrapping_sub(self.clocks.value(old)) as i64;
            self.shift_jobs(id, clock, delta);
        }
    }

    fn stage_wake(&mut self) {
        self.ents.wake_put_off();
        // Arms at belts have an order, read off recorded ticks. One that lays at the
        // mouth of a tunnel comes before one that takes there: it goes on in the
        // tick after that has made room, and what it lays is taken at once. Anywhere
        // else those that take come first, and room they make is used in the same tick.
        let mut laying = std::mem::take(&mut self.laying);
        let mut ran = laying.len();
        laying.retain(|&id| {
            let mouth = self.ents.locate(id).is_some_and(|(class, i)| class == Class::Inserter && self.lays_at_mouth(i));
            if mouth {
                self.run_queued(&[id]);
            }
            !mouth
        });
        let mut hunting = std::mem::take(&mut self.hunting);
        ran += hunting.len();
        self.run_queued(&hunting);
        hunting.clear();
        self.hunting = hunting;
        self.run_queued(&laying);
        laying.clear();
        std::mem::swap(&mut self.laying, &mut laying);
        ran += laying.len();
        self.run_queued(&laying);
        debug_assert!(self.hunting.is_empty() && self.laying.is_empty());
        laying.clear();
        self.laying = laying;
        ran += self.run_woken();
        // Machines go last: they see what arms did in this tick, and arms see
        // what they made in the next.
        let n = self.ents.late_len();
        for at in 0..n {
            if at % BLOCK == 0 {
                self.preload(self.ents.upcoming_late(at, n));
            }
            let id = self.ents.take_late(at);
            if let Some((class, i)) = self.ents.locate(id) {
                self.on_wake(class, i);
            }
        }
        self.ents.drop_late(n);
        self.times.woken += (ran + n) as u64;
    }
    /// What `Entities::enqueue_on` has put on a list.
    fn run_queued(&mut self, list: &[EntityId]) {
        for block in list.chunks(BLOCK) {
            self.preload(block.iter().copied());
            for &id in block {
                self.ents.unqueue(id);
                if let Some((class, i)) = self.ents.locate(id) {
                    self.on_wake(class, i);
                }
            }
        }
    }
    /// The wake queue, first in first out, with all that is woken meanwhile. Returns
    /// how many ran.
    fn run_woken(&mut self) -> usize {
        let mut cursor = 0;
        loop {
            if cursor % BLOCK == 0 {
                self.preload(self.ents.upcoming(cursor));
            }
            let Some(id) = self.ents.pop_wake(&mut cursor) else { break };
            if let Some((class, i)) = self.ents.locate(id) {
                self.on_wake(class, i);
            }
        }
        cursor
    }

    /// Seams for later phases. Anything they wake runs next tick.
    fn stage_trains(&mut self) {
        self.stage_rail()
    }

    // --- class dispatch ---------------------------------------------------------

    fn on_timer(&mut self, class: Class, i: usize) {
        match class {
            Class::Inserter => self.inserter_timer(i),
            Class::Crafter => self.crafter_timer(i),
            Class::Drill => self.drill_timer(i),
            Class::Lab => self.lab_timer(i),
            Class::Loader => self.ents.enqueue(self.loaders[i].id),
            Class::Reactor => self.reactor_timer(i),
            Class::Pipe | Class::Pump | Class::Boiler | Class::Generator => {}
            Class::Inert | Class::Chest | Class::Belt | Class::Pole | Class::Source | Class::Device => {}
            Class::Roboport | Class::Beacon => {} // robots, world-fix
            // --- rail ---
            Class::Track | Class::RailSignal | Class::TrainStop | Class::Stock => {}
            // --- combat ---
            Class::Radar => self.radar_timer(i),
            Class::Turret | Class::Wall | Class::Gate | Class::Nest | Class::Tree => {}
            Class::CargoBay | Class::Thruster | Class::Collector => {} // space
        }
    }

    fn on_wake(&mut self, class: Class, i: usize) {
        match class {
            Class::Inserter => self.inserter_wake(i),
            Class::Crafter => self.crafter_wake(i),
            Class::Drill => self.drill_wake(i),
            Class::Lab => self.lab_wake(i),
            Class::Loader => self.loader_wake(i),
            Class::Pipe | Class::Pump | Class::Boiler | Class::Generator | Class::Reactor => self.fluid_wake(class, i),
            Class::Chest => {
                self.circ.touch(self.chests[i].id); // --- circuits ---
                self.chest_wake(i); // robots
                if self.chests[i].dock != 0 {
                    self.dock_wake(self.chests[i].id); // --- space ---
                }
            }
            Class::Inert | Class::Belt | Class::Pole | Class::Source | Class::Device => {}
            Class::Roboport | Class::Beacon => {} // robots, world-fix
            // --- rail ---
            Class::Stock => self.stock_wake(i),
            // --- space ---
            Class::Thruster => self.thruster_wake(i),
            Class::Collector => self.collector_refresh(i),
            Class::CargoBay => {}
            Class::Track | Class::RailSignal | Class::TrainStop => {}
            // --- combat ---
            Class::Turret => self.turret_load(i),
            Class::Radar => self.radar_wake(i),
            Class::Wall | Class::Gate | Class::Nest | Class::Tree => {}
        }
    }

    fn class_insert(&mut self, class: Class, info: EntityInfo) -> EntityId {
        // A line in the statistics from the start, so that their order depends on the order
        // of building alone.
        self.stats.row(info.surface, info.force);
        let protos = self.protos.clone();
        let data = &protos.entities[info.proto.idx()].data;
        match (class, data) {
            (Class::Chest, EntityData::Chest { slots, logistic }) => {
                let id = self.ents.add(info, class, self.chests.len() as u32);
                let power = protos.qualities[info.quality.idx()].power;
                let n = (*slots as i64 * power as i64 / BP as i64).clamp(0, u16::MAX as i64);
                let inv = self.inv.alloc(n as u16, false);
                let logi = self.logi_chest_insert(id, &info, *logistic, inv); // robots
                self.chests.push(ChestRow { id, inv, logi, dock: 0 });
                id
            }
            (Class::Crafter, EntityData::Crafter { c }) => {
                let id = self.ents.add(info, class, self.crafters.hot.len() as u32);
                self.crafter_insert(id, c, info.surface, info.force);
                id
            }
            (Class::Belt, _) => {
                let id = self.ents.add(info, class, self.belt_rows.len() as u32);
                self.belt_rows.push(BeltRow { id, exit: false });
                id
            }
            (Class::Loader, _) => {
                let id = self.ents.add(info, class, self.loaders.len() as u32);
                self.loader_insert(id, info.surface);
                id
            }
            (Class::Inserter, _) => {
                let id = self.ents.add(info, class, self.inserters.hot.len() as u32);
                self.inserter_insert(id, &info, data);
                id
            }
            (Class::Drill, _) => {
                let id = self.ents.add(info, class, self.drills.hot.len() as u32);
                self.drill_insert(id, &info, data);
                id
            }
            (Class::Lab, _) => {
                let id = self.ents.add(info, class, self.labs.hot.len() as u32);
                self.lab_insert(id, &info, data);
                id
            }
            (Class::Pipe | Class::Pump | Class::Boiler | Class::Generator | Class::Reactor, _) => self.fluid_insert(class, info),
            // --- robots ---
            (Class::Roboport, EntityData::Roboport { r }) => {
                let id = self.ents.add(info, class, self.robots.ports.len() as u32);
                self.roboport_insert(id, &info, r);
                id
            }
            // --- world-fix ---
            (Class::Beacon, _) => {
                let id = self.ents.add(info, class, self.beacons.rows.len() as u32);
                self.beacon_insert(id, data);
                id
            }
            // Its row is made by `connect_pole`, once the tiles are covered.
            (Class::Pole, _) => self.ents.add(info, class, self.poles.len() as u32),
            // --- circuits ---
            (Class::Device, EntityData::Device { kind, .. }) => {
                let id = self.ents.add(info, class, self.circ.devices.len() as u32);
                self.device_insert(id, &info, *kind);
                id
            }
            (Class::Source, _) => {
                let id = self.ents.add(info, class, self.sources.len() as u32);
                self.sources.push(SourceRow { id });
                id
            }
            // --- rail ---
            (Class::Track | Class::RailSignal | Class::TrainStop | Class::Stock, _) => self.rail_row_insert(class, info),
            // --- combat ---
            (Class::Turret | Class::Wall | Class::Gate | Class::Radar | Class::Nest | Class::Tree, _) => self.combat_insert(class, info),
            (Class::CargoBay | Class::Thruster | Class::Collector, _) => self.space_row_insert(class, info), // space
            _ => {
                let id = self.ents.add(info, Class::Inert, self.inert.len() as u32);
                self.inert.push(InertRow { id });
                id
            }
        }
    }

    /// Free the row, handing its contents to `player`.
    fn class_remove(&mut self, class: Class, i: usize, player: PlayerId) {
        macro_rules! drop_row { ($rows:ident) => {{
            self.$rows.swap_remove(i);
            if let Some(m) = self.$rows.get(i) {
                self.ents.moved(m.id, i as u32);
            }
        }} }
        match class {
            Class::Inert => {
                self.cliffs.remove(&self.inert[i].id);
                drop_row!(inert)
            }
            Class::Belt => drop_row!(belt_rows),
            Class::Loader => drop_row!(loaders),
            Class::Pole => drop_row!(poles),
            Class::Source => drop_row!(sources),
            Class::Inserter => self.inserter_remove(i, player),
            Class::Device => self.device_remove(i), // --- circuits ---
            Class::Drill => self.drill_remove(i, player),
            Class::Lab => self.lab_remove(i, player),
            Class::Pipe | Class::Pump | Class::Boiler | Class::Generator | Class::Reactor => self.fluid_remove(class, i, player),
            Class::Roboport => self.roboport_remove(i, player), // robots
            Class::Beacon => self.beacon_remove(i, player), // world-fix
            Class::Chest => {
                self.logi_chest_remove(i, player); // robots
                let inv = self.chests[i].inv;
                self.give_all(inv, player);
                self.inv.release(&mut self.ents, inv);
                drop_row!(chests)
            }
            Class::Crafter => self.crafter_remove(i, player),
            // --- rail ---
            Class::Track | Class::RailSignal | Class::TrainStop | Class::Stock => self.rail_row_remove(class, i, player),
            // --- combat ---
            Class::Turret | Class::Wall | Class::Gate | Class::Radar | Class::Nest | Class::Tree => self.combat_remove(class, i, player),
            Class::CargoBay | Class::Thruster | Class::Collector => self.space_row_remove(class, i, player), // space
        }
    }

    pub(crate) fn inventory_of(&self, id: EntityId, r: InvRole) -> Option<InvId> {
        let inv = match self.ents.locate(id)? {
            (Class::Chest, i) if r == role::MAIN => self.chests[i].inv,
            // --- space ---
            (Class::Chest, i) if r == role::TRASH && self.chests[i].dock != 0 => self.space.docks[self.dock_row(id)?].trash,
            (Class::Crafter, i) if r == role::CARGO && self.crafter_is_silo(i) => self.silo_cargo(id)?,
            (Class::Collector, i) if r == role::MAIN => self.space.collectors[i].inv,
            // --- robots ---
            (Class::Chest, _) if r == role::TRASH => self.robots.chests[self.logi_chest(id)?].trash,
            (Class::Roboport, i) if r == role::MAIN => self.robots.ports[i].material,
            (Class::Chest, _) => return None,
            (Class::Crafter, i) => {
                let h = &self.crafters.hot[i];
                let (fuel, modules, burnt) = self.crafters.side_inventories(i);
                match r {
                    role::INPUT => h.input,
                    role::OUTPUT => h.output,
                    role::FUEL => fuel,
                    role::MODULES => modules,
                    role::BURNT => burnt,
                    _ => return None,
                }
            }
            (Class::Drill, i) => {
                let c = &self.drills.cold[i];
                match r {
                    role::OUTPUT => self.drills.hot[i].output,
                    role::FUEL => c.fuel,
                    role::MODULES => c.modules,
                    role::BURNT => c.burnt,
                    _ => return None,
                }
            }
            (Class::Inserter, i) if r == role::FUEL => self.inserters.fuel_of(i),
            (Class::Lab, i) if r == role::INPUT => self.labs.hot[i].input,
            (Class::Lab, i) if r == role::MODULES => self.labs.cold[i].modules,
            // --- rail ---
            (Class::Stock, i) => crate::rail::stock_inventory(&self.rails.stock[i], r),
            (Class::Beacon, i) if r == role::MODULES => self.beacons.rows[i].modules, // world-fix
            (Class::Turret, i) if r == role::AMMO => self.combat.turrets[i].ammo, // combat
            (c, i) if r == role::FUEL => self.fire_of(c, i)?.fuel,
            (c, i) if r == role::BURNT => self.fire_of(c, i)?.burnt,
            _ => return None,
        };
        inv.is_some().then_some(inv)
    }

    pub(crate) fn crafter_row(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Crafter, i) => Some(i),
            _ => None,
        }
    }

    /// Seam for beacons: replace the summed effect a machine receives.
    pub(crate) fn set_beacon_effects(&mut self, id: EntityId, e: Effects) {
        match self.ents.locate(id) {
            Some((Class::Crafter, i)) => self.crafter_set_beacon(i, e),
            Some((Class::Drill, i)) => self.drill_set_beacon(i, e),
            Some((Class::Lab, i)) => self.lab_set_beacon(i, e),
            _ => {}
        }
    }

    /// Sum of the effects of the modules in an inventory.
    pub(crate) fn module_effects(&self, inv: InvId) -> Effects {
        let mut sum = Effects::default();
        if inv.is_some() {
            for s in self.inv.slots(inv).iter().filter(|s| s.count > 0) {
                let power = self.protos.qualities[s.quality.idx()].power;
                sum.add(&self.protos.items[s.item.idx()].module.at_quality(power));
            }
        }
        sum
    }

    // --- actions ------------------------------------------------------------------

    pub(crate) fn apply(&mut self, player: PlayerId, kind: ActionKind) -> Result<(), Reject> {
        match kind {
            ActionKind::CreateSurface {} => {
                let surface = SurfaceId(self.surfaces.len() as u16);
                self.add_surface(Surface::default());
                self.events.push(Event::SurfaceCreated { surface });
            }
            ActionKind::SetTiles { surface, cx, cy, tiles } => {
                self.surfaces.get(surface.idx()).ok_or(Reject::NoSuchSurface)?;
                let known = |t: &TileId| t.is_none() || t.idx() < self.protos.tiles.len();
                if tiles.len() != (CHUNK * CHUNK) as usize || !tiles.iter().all(known) {
                    return Err(Reject::BadPrototype);
                }
                let edge = EDGE / (FX * CHUNK) as u32;
                if cx.unsigned_abs() > edge || cy.unsigned_abs() > edge {
                    return Err(Reject::Blocked);
                }
                self.open_chunk(surface, (cx, cy));
                // --- space ---
                let s = &self.surfaces[surface.idx()];
                let old = s.chunk(cx, cy).map_or_else(|| vec![TileId::NONE; tiles.len()], |c| c.tiles.clone());
                self.tiles_fit(surface, cx, cy, &tiles)?;
                self.surfaces[surface.idx()].forget_under(cx, cy, &tiles);
                self.set_ground(surface, cx, cy, &old, &tiles);
            }
            ActionKind::LayFloor { surface, item, quality, turns, tiles } => self.lay_floor(surface, item, quality, turns, &tiles, player)?,
            ActionKind::TakeFloor { surface, tiles } => self.take_floor(surface, &tiles, player)?,
            ActionKind::Build { surface, proto, pos, dir, quality, force } => {
                let force = self.acting_force(player, force)?; // world-fix
                let info = EntityInfo { pos, proto, surface, dir, quality, force };
                if !self.release_robot(&info)? {
                    self.build(info, player)?;
                }
            }
            ActionKind::Mine { entity } => {
                let proto = self.ents.info(entity).map(|i| i.proto);
                self.mine(entity, player)?;
                if let Some(proto) = proto {
                    self.did(self.player_force(player), crate::deeds::Deed::Mined(proto));
                }
            }
            ActionKind::Rotate { entity, dir } => self.rotate(entity, dir)?,
            ActionKind::SetRecipe { entity, recipe, quality } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                let i = self.crafter_row(entity).ok_or(Reject::NotSupported)?;
                // --- world-fix ---
                let info = *self.ents.info(entity).ok_or(Reject::NoSuchEntity)?;
                if recipe.is_some() && recipe.idx() < self.protos.recipes.len() && !self.recipe_open(info.force, recipe) {
                    return Err(Reject::Locked);
                }
                let around = self.masks_around(info.surface, self.rect(&info));
                self.recipe_fits(entity, recipe)?;
                if !self.crafter_set_recipe(i, recipe, quality, player) {
                    return Err(Reject::BadRecipe);
                }
                self.changed(entity);
                self.masks_changed(around, entity);
            }
            // --- robots ---
            ActionKind::PutStack { entity, role: role::ROBOTS, stack, .. } => {
                let n = self.put_robots(entity, stack, u64::MAX)?;
                self.give(player, ItemStack { count: stack.count - n, ..stack });
            }
            // Whoever only says "into it" need not know that a roboport keeps robots apart from the rest.
            ActionKind::PutStack { entity, slot: ANY_SLOT, stack, .. } if self.roboport_row(entity).is_some() && self.robots.spec_of(stack.item).is_some() => {
                let n = self.put_robots(entity, stack, u64::MAX)?;
                self.give(player, ItemStack { count: stack.count - n, ..stack });
            }
            ActionKind::TakeStack { entity, role: role::ROBOTS, slot, item, count } => {
                let st = self.take_robots(entity, slot, item, count)?;
                self.give(player, st);
            }
            kind @ (ActionKind::SetRequests { .. }
            | ActionKind::SetRequestRules { .. }
            | ActionKind::SetStorageFilter { .. }
            | ActionKind::PlaceGhost { .. }
            | ActionKind::CancelGhost { .. }
            | ActionKind::MarkDeconstruct { .. }) => self.apply_robots(kind)?,
            ActionKind::PutStack { entity, role, slot, stack } => {
                let n = self.put_stack(entity, role, slot, stack)?;
                self.give(player, ItemStack { count: stack.count - n, ..stack });
            }
            ActionKind::TakeStack { entity, role, slot, item, count } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                let inv = self.inventory_of(entity, role).ok_or(Reject::NotSupported)?;
                let only = (slot != ANY_SLOT).then_some(slot);
                let st = self.inv.remove(&mut self.ents, inv, count, only, |s| item.is_none() || s.item == item);
                self.give(player, st);
                self.modules_changed(entity, role);
            }
            ActionKind::SetFilter { entity, role, slot, item } => {
                if item.is_some() && item.idx() >= self.protos.items.len() {
                    return Err(Reject::BadPrototype);
                }
                if let Some(i) = self.inserter_row(entity) {
                    self.inserter_set_filter(i, slot, item, None)?;
                    self.changed(entity);
                    return Ok(());
                }
                if self.logi_chest(entity).is_some() {
                    return Err(Reject::NotSupported); // robots: see SetStorageFilter
                }
                let inv = self.chest_setting(entity, role)?;
                self.inv.set_filter(&mut self.ents, inv, slot, item);
                self.changed(entity);
            }
            ActionKind::SetBar { entity, role, bar } => {
                let inv = self.chest_setting(entity, role)?;
                self.inv.set_bar(&mut self.ents, inv, bar);
                self.changed(entity);
            }
            ActionKind::Sort { entity, role } => self.sort(entity, role)?,
            ActionKind::Flip { entity } => match self.mirror(entity) {
                Some(done) => done?,
                None => self.flip(entity)?,
            },
            ActionKind::SetPumpFilter { entity, fluid } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                if !self.pump_set_filter(entity, fluid) {
                    return Err(Reject::NotSupported);
                }
                self.changed(entity);
            }
            ActionKind::Flush { entity, slot, all } => self.flush(entity, slot, all)?,
            ActionKind::SetSplitter { entity, in_side, out_side, filter } => {
                let side = |s: u8| (s < 2).then_some(s);
                let filter = filter.is_some().then_some((filter.0 as u32, tp_belt::Payload::ITEM_MASK));
                let cfg = tp_belt::SplitterConfig { in_prio: side(in_side), out_prio: side(out_side), filter };
                self.set_splitter(entity, cfg)?;
                self.changed(entity);
            }
            ActionKind::SetInserter { entity, limit, leave_listed, lanes } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                self.inserter_set(entity, limit, leave_listed, lanes)?;
                self.changed(entity);
            }
            ActionKind::Wire { a, b, on } => {
                if !self.set_wire(a, b, on, true) {
                    return Err(Reject::NotSupported);
                }
                self.changed(a);
                self.changed(b);
            }
            // --- circuits ---
            k @ (ActionKind::WireSignal { .. }
            | ActionKind::WireCopper { .. }
            | ActionKind::SetControl { .. }
            | ActionKind::SetCombinator { .. }
            | ActionKind::SetDevice { .. }
            | ActionKind::SetFiltering { .. }) => self.apply_circuit(k)?,
            ActionKind::CopySettings { from, to } => self.copy_settings(player, from, to)?,
            ActionKind::SetResearch { force, tech, queue } => {
                let force = self.acting_force(player, force)?; // world-fix
                self.set_research(force, tech, queue)?
            }
            ActionKind::DropResearch { force, tech } => {
                let force = self.acting_force(player, force)?;
                self.drop_research(force, tech)?
            }
            ActionKind::Gather { surface, pos, reach } => self.gather(player, surface, pos, reach)?,
            ActionKind::Handmade { surface, recipe, quality, times } => self.handmade(player, surface, recipe, quality, times)?,
            ActionKind::SetDay { surface, day } => {
                self.surfaces.get_mut(surface.idx()).ok_or(Reject::NoSuchSurface)?.day = day;
            }
            ActionKind::SetOre { surface, tiles } => {
                self.surfaces.get(surface.idx()).ok_or(Reject::NoSuchSurface)?;
                let edge = EDGE / FX as u32;
                let known = |t: &(Pos, (ResourceId, u32))| {
                    t.1 .0.idx() < self.protos.resources.len() && t.0.x.unsigned_abs() < edge && t.0.y.unsigned_abs() < edge
                };
                if !tiles.iter().all(known) {
                    return Err(Reject::BadPrototype);
                }
                self.set_ores(surface, &tiles);
            }
            ActionKind::SetObstacles { surface, tiles } => {
                let s = self.surfaces.get_mut(surface.idx()).ok_or(Reject::NoSuchSurface)?;
                let edge = EDGE / FX as u32;
                if tiles.iter().any(|t| t.0.x.unsigned_abs() >= edge || t.0.y.unsigned_abs() >= edge) {
                    return Err(Reject::Blocked);
                }
                let changed: Vec<_> = tiles.into_iter().filter(|&(p, on)| s.set_obstacle(p.x, p.y, on)).collect();
                self.site_obstacles(surface, &changed);
            }
            ActionKind::OpenSurface { name } => {
                if !self.surfaces.iter().any(|s| s.name == name) {
                    let mut s = Surface::default();
                    s.name = name;
                    let surface = self.add_surface(s);
                    self.events.push(Event::SurfaceCreated { surface });
                }
            }
            ActionKind::OpenLand { name, land } => self.open_land(name, land)?,
            ActionKind::OpenChunks { surface, chunks } => self.want_chunks(surface, &chunks)?,
            ActionKind::See { surface, force, cx, cy, reach } => {
                self.surfaces.get(surface.idx()).ok_or(Reject::NoSuchSurface)?;
                let edge = EDGE / (FX * CHUNK) as u32;
                if player != HOST || force == ForceId::NONE || cx.unsigned_abs() >= edge || cy.unsigned_abs() >= edge {
                    return Err(Reject::NotSupported);
                }
                self.seen.mark(force, surface, (cx, cy), reach);
            }
            // --- rail ---
            kind @ (ActionKind::SetStop { .. }
            | ActionKind::SetSchedule { .. }
            | ActionKind::SetTrainManual { .. }
            | ActionKind::SendTrain { .. }
            | ActionKind::PartTrain { .. }
            | ActionKind::JoinTrain { .. }
            | ActionKind::SetColour { .. }) => self.rail_action(kind)?,
            // --- combat ---
            kind @ (ActionKind::SetPriority { .. }
            | ActionKind::SetRebuild { .. }
            | ActionKind::DebugHive { .. }
            | ActionKind::DebugBuild { .. }
            | ActionKind::DebugCreatures { .. }
            | ActionKind::DebugDamage { .. }
            | ActionKind::DebugPollution { .. }) => self.apply_combat(player, kind)?,
            // --- space ---
            kind @ (ActionKind::CreatePlatform { .. }
            | ActionKind::SetPlanet { .. }
            | ActionKind::SetPlatformSchedule { .. }
            | ActionKind::SetPlatformPaused { .. }
            | ActionKind::SendPlatform { .. }
            | ActionKind::LaunchRocket { .. }
            | ActionKind::SetSpaceRequests { .. }
            | ActionKind::SetSilo { .. }
            | ActionKind::SetCollector { .. }
            | ActionKind::DropCargo { .. }) => self.space_action(player, kind)?,
        }
        Ok(())
    }

    pub(crate) fn add_surface(&mut self, s: Surface) -> SurfaceId {
        self.surfaces.push(s);
        self.belts.push(SurfaceBelts { net: tp_belt::BeltNet::new(), tiles: tp_belt::TileBuilder::new() });
        self.find_kin();
        SurfaceId(self.surfaces.len() as u16 - 1)
    }

    /// In an ordinary world every height that machines stand on is a surface of its own, named
    /// `minecraft:overworld@64`. To a robot in the air they are one land.
    pub(crate) fn find_kin(&mut self) {
        let land = |s: &Surface| s.name.rsplit_once('@').filter(|n| n.0.contains(':') && n.1.parse::<i32>().is_ok()).map(|n| n.0.to_owned());
        let lands: Vec<_> = self.surfaces.iter().map(land).collect();
        let first = |i: usize| lands[i].as_ref().and_then(|_| lands.iter().position(|l| *l == lands[i])).unwrap_or(i);
        self.robots.logi.set_kin((0..lands.len()).map(|i| first(i) as u16).collect());
    }

    /// Ore as it is found, or worn since. An amount of zero clears the tile.
    pub(crate) fn lay_ore(&mut self, s: SurfaceId, p: Pos, kind: ResourceId, left: u32, began: u32) {
        let endless = left > 0 && self.protos.resources[kind.idx()].infinite;
        let s = &mut self.surfaces[s.idx()];
        s.set_ore(p.x, p.y, kind, left);
        s.set_well(p.x, p.y, endless.then_some(began));
    }
    pub(crate) fn set_ores(&mut self, surface: SurfaceId, tiles: &[(Pos, (ResourceId, u32))]) {
        tiles.iter().for_each(|&(p, (kind, left))| self.lay_ore(surface, p, kind, left, left));
        let (xs, ys) = (tiles.iter().map(|t| t.0.x), tiles.iter().map(|t| t.0.y));
        if let (Some(x0), Some(y0)) = (xs.clone().min(), ys.clone().min()) {
            let (w, h) = (xs.max().unwrap_or(x0) - x0 + 1, ys.max().unwrap_or(y0) - y0 + 1);
            self.wake_drills(surface, TileRect { x0, y0, w, h });
        }
    }

    pub(crate) fn set_splitter(&mut self, id: EntityId, cfg: tp_belt::SplitterConfig) -> Result<(), Reject> {
        let info = *self.ents.info(id).ok_or(Reject::NoSuchEntity)?;
        let b = &mut self.belts[info.surface.idx()];
        let s = b.tiles.splitter(id).ok_or(Reject::NotSupported)?;
        // Only a committed network knows its splitter lanes. What lays onto it looks again: it may wait at an exit that is no longer its only one.
        self.edits.push((info.surface, TileRect::footprint(info.pos, self.protos.entities[info.proto.idx()].size(info.dir))));
        b.net.configure_splitter(s, cfg);
        // --- circuits ---
        let side = |s: Option<u8>| s.unwrap_or(2);
        let item = cfg.filter.map_or(ItemId::NONE, |f| ItemId(f.0 as u16));
        self.circ.splitters.insert(id, ((side(cfg.in_prio), side(cfg.out_prio)), item));
        self.splitter_sides(id);
        Ok(())
    }

    /// Filters and bars exist on plain storage only.
    fn chest_setting(&self, id: EntityId, r: InvRole) -> Result<InvId, Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        if r != role::MAIN {
            return Err(Reject::NotSupported);
        }
        self.inventory_of(id, r).ok_or(Reject::NotSupported)
    }

    /// What players may sort: storage, whose slots mean nothing by themselves.
    fn sort(&mut self, id: EntityId, r: InvRole) -> Result<(), Reject> {
        let (class, i) = self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let store = match (class, r) {
            (Class::Chest, role::MAIN | role::TRASH) => true,
            (Class::Stock, role::MAIN) => self.rails.stock[i].kind == stock::CARGO,
            _ => false,
        };
        let inv = self.inventory_of(id, r).filter(|_| store).ok_or(Reject::NotSupported)?;
        let protos = self.protos.clone();
        if self.inv.sort(inv, |item, quality| protos.signals.sort_key(item, quality)) {
            // There may be more empty slots, but no item came or went.
            match class {
                Class::Stock => self.stock_sorted(i),
                _ => self.inv.wake_remove(&mut self.ents, inv),
            }
            self.modules_changed(id, r); // nothing sleeps on trash
        }
        Ok(())
    }

    pub(crate) fn rect(&self, info: &EntityInfo) -> TileRect {
        TileRect::footprint(info.pos, self.protos.entities[info.proto.idx()].size(info.dir))
    }

    /// North-west tile of an entity's footprint.
    #[inline]
    pub(crate) fn corner(&self, id: EntityId) -> (i32, i32) {
        self.ents.info(id).map_or((0, 0), |i| {
            let r = self.rect(i);
            (r.x0, r.y0)
        })
    }

    /// Whether an entity may stand here, ignoring what is in `except`.
    pub(crate) fn placeable(&self, info: &EntityInfo, except: &[EntityId]) -> Result<(), Reject> {
        let p = &self.protos.entities[info.proto.idx()];
        // --- rail ---
        // A gate may stand on track. --- combat ---
        let gate = matches!(p.data, EntityData::Gate {});
        if p.solid && !gate && self.on_track(info.surface, self.rect(info)) {
            return Err(Reject::Blocked);
        }
        self.ground_fits(info)?; // space
        let s = &self.surfaces[info.surface.idx()];
        // Where it stands already, nothing can have come in its way.
        let own: Vec<TileRect> = except.iter().filter_map(|e| self.ents.info(*e)).map(|i| self.rect(i)).collect();
        for (x, y) in self.rect(info).tiles() {
            if s.obstacle(x, y) && !own.iter().any(|r| r.contains(x, y)) {
                return Err(Reject::Blocked);
            }
            let (tile, at) = (s.tile(x, y), s.at(x, y));
            let bad_ground = tile.is_some() && self.protos.tiles[tile.idx()].mask & p.mask != 0;
            if bad_ground || (p.solid && at.is_some() && !except.contains(&at)) {
                return Err(Reject::Blocked);
            }
        }
        Ok(())
    }

    /// Whether such an entity can exist at all, wherever it stands.
    pub(crate) fn vet(&self, info: &EntityInfo) -> Result<(), Reject> {
        self.surfaces.get(info.surface.idx()).ok_or(Reject::NoSuchSurface)?;
        let p = self.protos.entities.get(info.proto.idx()).ok_or(Reject::BadPrototype)?;
        self.protos.qualities.get(info.quality.idx()).ok_or(Reject::BadPrototype)?;
        if info.dir.0 > 15 || info.pos.x.unsigned_abs() > EDGE || info.pos.y.unsigned_abs() > EDGE {
            return Err(Reject::Blocked);
        }
        if p.turns_by_quarters() && !info.dir.is_cardinal() {
            return Err(Reject::NotSupported);
        }
        // --- robots ---
        if matches!(p.data, EntityData::Robot { .. }) {
            return Err(Reject::NotSupported);
        }
        // --- combat ---
        if !self.combat_vet(&p.data) {
            return Err(Reject::NotSupported);
        }
        Ok(())
    }

    /// What lies in the way goes to `by`. Which entity it is now: a new one, or, if the same stood there another way round, that.
    pub(crate) fn build(&mut self, mut info: EntityInfo, by: PlayerId) -> Result<EntityId, Reject> {
        self.vet(&info)?;
        let protos = self.protos.clone();
        let p = &protos.entities[info.proto.idx()];
        info.dir = p.stands(info.dir);
        let old = self.gives_way(&info);
        if !old.is_empty() {
            return self.build_over(info, &old, by);
        }
        self.placeable(&info, &[])?;
        let fixed = if let EntityData::Crafter { c } = &p.data { c.fixed_recipe } else { RecipeId::NONE };
        self.pipes_fit(&info, false, fixed, EntityId::NONE)?;
        self.rail_check(&info, self.protos.class_of(info.proto))?; // --- rail ---
        let id = self.put_up(info, by, true);
        self.site_built(id, &info); // robots
        Ok(id)
    }

    /// Put up what fits, as [`World::build`] has seen to. `wire` to have a pole wired to those around it. Whoever calls it says so to
    /// what was planned there, by `site_built`, once the new one has all that it is to have.
    pub(crate) fn put_up(&mut self, info: EntityInfo, by: PlayerId, wire: bool) -> EntityId {
        let class = self.protos.class_of(info.proto);
        let solid = self.protos.entities[info.proto.idx()].solid;
        let around = self.masks_around(info.surface, self.rect(&info)); // world-fix
        let id = self.place(info, class, solid, wire);
        let EntityInfo { pos, proto, surface, dir, quality, .. } = info;
        self.count_entity(Count::Built, surface, info.force, proto);
        self.events.push(Event::EntityBuilt { entity: id, surface, proto, pos, dir, quality });
        self.ground_built_on(id, surface, self.rect(&info), by);
        self.masks_changed(around, id); // world-fix
        self.did(info.force, crate::deeds::Deed::Built(proto));
        id
    }

    /// The first half of `place`: the row and the tiles. Rolling stock has no
    /// tiles; it moves.
    pub(crate) fn place_unlinked(&mut self, info: EntityInfo, class: Class, solid: bool) -> EntityId {
        assert!(self.ents.next_id().0 < MAX_ENTITIES, "out of entity ids");
        self.force_mut(info.force);
        let id = self.class_insert(class, info);
        let rect = self.rect(&info);
        let s = &mut self.surfaces[info.surface.idx()];
        if solid {
            s.cover(rect, id);
        } else if class != Class::Stock {
            s.add_overlay(rect, id);
        }
        id
    }

    /// Put an entity down: its row, its tiles, its power, lanes and watches.
    pub(crate) fn place(&mut self, info: EntityInfo, class: Class, solid: bool, auto_wire: bool) -> EntityId {
        let id = self.place_unlinked(info, class, solid);
        let rect = self.rect(&info);
        match class {
            Class::Pole => self.connect_pole(id, auto_wire),
            Class::Belt | Class::Loader => self.connect_belt(id, &info),
            Class::Inert | Class::Chest => {}
            Class::Pipe | Class::Boiler | Class::Reactor => {}
            Class::Pump | Class::Generator => self.connect_member(id),
            Class::Crafter | Class::Inserter | Class::Drill | Class::Lab | Class::Source | Class::Device => {
                self.connect_member(id)
            }
            Class::Roboport | Class::Beacon => self.connect_member(id), // robots, world-fix
            // --- combat ---
            Class::Turret | Class::Radar => self.connect_member(id),
            Class::Wall | Class::Gate | Class::Nest | Class::Tree => {}
            // --- rail ---
            Class::Track | Class::RailSignal | Class::TrainStop | Class::Stock => self.connect_rail(id, class),
            // --- space ---
            Class::Collector => self.connect_member(id),
            Class::CargoBay | Class::Thruster => {}
        }
        self.beacon_join(id); // world-fix
        self.space_join(id); // space
        self.plumb(id);
        self.watch(id);
        self.edits.push((info.surface, rect));
        if matches!(class, Class::Inserter | Class::Drill | Class::Loader | Class::Crafter) {
            self.fresh.push(id);
        }
        self.combat_join(id, class, &info); // combat
        id
    }

    pub(crate) fn mine(&mut self, id: EntityId, player: PlayerId) -> Result<(), Reject> {
        self.rail_detach(id)?; // --- rail ---
        let (class, i) = self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let info = *self.ents.info(id).ok_or(Reject::NoSuchEntity)?;
        let rect = self.rect(&info);
        let mut around = self.masks_around(info.surface, rect); // world-fix
        around.extend(self.cliffs_beside(id));
        self.beacon_leave(id);
        self.combat_leave(id); // combat
        self.space_leave(id, player); // space
        self.unwatch(id);
        cancel_waits(&mut self.ents, &mut self.inv, id);
        self.lift(id);
        self.set_mirrored(id, false);
        self.disconnect_member(id);
        let (ends, corner) = (self.wired_to(id), self.corner(id));
        if class == Class::Pole {
            self.bridge(id);
        }
        self.circuit_remove(id); // --- circuits ---
        match class {
            Class::Device => self.remove_switch_poles(i),
            Class::Pole => self.disconnect_pole(id),
            Class::Belt | Class::Loader => {
                let b = &mut self.belts[info.surface.idx()];
                b.tiles.remove(&mut b.net, id);
                self.mined_by.push((id, player));
            }
            _ => {}
        }
        self.touched(info.surface, rect);
        self.class_remove(class, i, player);
        self.ents.kill(id);
        let protos = self.protos.clone();
        let p = &protos.entities[info.proto.idx()];
        let s = &mut self.surfaces[info.surface.idx()];
        if p.solid {
            s.cover(rect, EntityId::NONE);
        } else {
            s.drop_overlay(rect, id);
        }
        let dying = self.combat.dying; // combat
        if !dying {
            self.give_mined(player, &p.mined, info.quality);
        }
        let EntityInfo { pos, proto, surface, dir, quality, .. } = info;
        if !dying {
            self.count_entity(Count::Removed, surface, info.force, proto);
        }
        self.events.push(Event::EntityRemoved { entity: id, surface, pos, proto, dir, quality });
        self.rewired(surface, corner, &ends);
        self.masks_changed(around, id); // world-fix
        self.site_cleared(id, &info); // robots
        self.combat_left(class, &info); // combat
        Ok(())
    }

    /// What somebody gets for taking an entity away. Only a rock and its like draw a number.
    pub(crate) fn give_mined(&mut self, player: PlayerId, mined: &[Product], quality: QualityId) {
        let mut rng = (!mined.iter().all(Product::is_fixed)).then(|| next_rng(self.seed, &mut self.draws));
        let shared = rng.as_mut().map_or(0, |r| r.next_u32() as u64);
        for p in mined {
            let count = if p.is_fixed() { p.min } else { p.draw(shared, rng.as_mut().expect("not all are fixed")).unwrap_or(0) };
            if count > 0 {
                self.give(player, ItemStack { item: p.item, quality, count });
            }
        }
    }

    pub(crate) fn rotate(&mut self, id: EntityId, dir: Dir) -> Result<(), Reject> {
        let old = *self.ents.info(id).ok_or(Reject::NoSuchEntity)?;
        if dir.0 > 15 {
            return Err(Reject::NotSupported);
        }
        let dir = self.protos.entities[old.proto.idx()].stands(dir);
        let (class, row) = self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        // --- rail ---
        if matches!(class, Class::Track | Class::RailSignal | Class::TrainStop | Class::Stock) {
            return Err(Reject::NotSupported);
        }
        // --- space ---
        if matches!(class, Class::CargoBay | Class::Thruster | Class::Collector) {
            return Err(Reject::NotSupported);
        }
        if self.protos.entities[old.proto.idx()].turns_by_quarters() && !dir.is_cardinal() {
            return Err(Reject::NotSupported);
        }
        let new = EntityInfo { dir, ..old };
        let (from, to) = (self.rect(&old), self.rect(&new));
        let mut around = self.masks_around(old.surface, from); // world-fix
        around.extend(self.masks_around(old.surface, to));
        around.sort_unstable();
        around.dedup();
        let mut held = None;
        if self.has_ports(old.proto) {
            self.placeable(&new, &[id])?;
            let recipe = if class == Class::Crafter { self.crafter_recipe(row) } else { RecipeId::NONE };
            held = Some(self.lift_for(id, &new, self.is_mirrored(id), recipe)?);
        }
        if from != to {
            self.placeable(&new, &[id])?;
            self.beacon_leave(id); // world-fix
            let solid = self.protos.entities[old.proto.idx()].solid;
            let s = &mut self.surfaces[old.surface.idx()];
            if solid {
                s.cover(from, EntityId::NONE);
                s.cover(to, id);
            } else {
                s.drop_overlay(from, id);
                s.add_overlay(to, id);
            }
        }
        self.unwatch(id);
        match class {
            Class::Belt | Class::Loader => self.rebuild_piece(id, |w| *w.ents.info_mut(id) = new),
            _ => *self.ents.info_mut(id) = new,
        }
        if class == Class::Inserter {
            self.inserter_turn(row, old.dir, dir);
        }
        if let Some(held) = held {
            self.replumb(id, &held);
        }
        self.watch(id);
        self.touched(old.surface, from);
        self.touched(old.surface, to);
        self.fresh.push(id);
        self.events.push(Event::EntityChanged { entity: id, old_dir: old.dir });
        self.combat_turned(id, dir); // combat
        // --- world-fix ---
        self.masks_changed(around, id);
        if from != to {
            self.beacon_join(id);
        }
        Ok(())
    }

    /// A player puts a stack in by hand. Returns how much fitted.
    fn put_stack(&mut self, id: EntityId, r: InvRole, slot: u16, st: ItemStack) -> Result<u32, Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let inv = self.inventory_of(id, r).ok_or(Reject::NotSupported)?;
        self.protos.items.get(st.item.idx()).ok_or(Reject::BadPrototype)?;
        self.protos.qualities.get(st.quality.idx()).ok_or(Reject::BadPrototype)?;
        let cap = self.takes_by_hand(id, r, st);
        let only = (slot != ANY_SLOT).then_some(slot);
        let n = self.inv.insert(&mut self.ents, inv, st, cap, only);
        self.modules_changed(id, r);
        self.kits_came(id); // combat
        Ok(n)
    }

    /// How many of an item a player may have in one slot there.
    pub(crate) fn takes_by_hand(&self, id: EntityId, r: InvRole, st: ItemStack) -> u32 {
        let Some((class, i)) = self.ents.locate(id) else { return 0 };
        let stack = self.protos.items[st.item.idx()].stack_size;
        match (class, r) {
            (Class::Chest, _) => stack,
            (Class::Crafter, role::INPUT) => self.crafter_input_caps(i, st.item, st.quality).map_or(0, |c| c.1),
            (Class::Crafter, role::FUEL) if self.crafter_burns(i, st.item) => stack,
            (Class::Crafter, role::MODULES) if self.crafter_takes_module(i, st.item) => 1,
            (Class::Drill, role::FUEL) if self.drill_burns(i, st.item) => stack,
            (Class::Inserter, role::FUEL) if self.arm_burns(i, st.item) => stack,
            (c, role::FUEL) if self.fire_burns(c, i, st.item) => stack,
            (Class::Beacon, role::MODULES) if self.beacon_takes_module(i, st.item) => 1, // world-fix
            (Class::Drill | Class::Lab, role::MODULES) if self.protos.items[st.item.idx()].is_module => 1,
            // The slots' own filters sort the packs.
            (Class::Lab, role::INPUT) => stack,
            (Class::Roboport, role::MAIN) if self.roboport_row(id).is_some_and(|p| self.roboport_kits(p, st.item, st.quality, 1).is_some()) => stack, // robots
            // --- rail ---
            (Class::Stock, role::MAIN) => stack,
            (Class::Turret, role::AMMO) if self.turret_eats(i, st.item) => stack, // combat
            (Class::Crafter, role::CARGO) => stack, // space
            (Class::Stock, role::FUEL) if self.engine_burns(i, st.item) => stack,
            _ => 0,
        }
    }

    pub(crate) fn modules_changed(&mut self, id: EntityId, r: InvRole) {
        match self.ents.locate(id) {
            Some((Class::Crafter, i)) if r == role::MODULES => self.crafter_refresh(i),
            Some((Class::Drill, i)) if r == role::MODULES => self.drill_refresh(i),
            Some((Class::Inserter, _)) if r == role::FUEL => self.ents.enqueue(id), // an empty slot sends it for more
            Some((Class::Lab, i)) if r == role::MODULES => self.lab_refresh(i),
            Some((Class::Chest, _)) if r == role::TRASH => self.ents.enqueue(id), // robots
            // --- space ---
            Some((Class::Crafter, _)) if r == role::CARGO => {
                self.ents.enqueue(id);
                self.silo_arms(id);
            }
            Some((Class::Beacon, _)) if r == role::MODULES => self.beacon_changed(id), // world-fix
            _ => {}
        }
    }

    /// A setting other than the direction changed.
    pub(crate) fn changed(&mut self, entity: EntityId) {
        let old_dir = self.ents.info(entity).map_or(Dir::N, |i| i.dir);
        self.events.push(Event::EntityChanged { entity, old_dir });
    }

    pub(crate) fn give(&mut self, player: PlayerId, stack: ItemStack) {
        if stack.count > 0 {
            self.events.push(Event::GiveItems { player, seq: self.acting, stack });
        }
    }
    /// Announce the contents of an inventory as given; the caller then frees or
    /// reshapes it.
    pub(crate) fn give_all(&mut self, inv: InvId, player: PlayerId) {
        if inv.is_some() {
            for s in self.inv.slots(inv).iter().filter(|s| s.count > 0) {
                self.events.push(Event::GiveItems { player, seq: self.acting, stack: s.stack() });
            }
        }
    }

    // --- read-only views ------------------------------------------------------------

    /// The next tick to run.
    pub fn now(&self) -> Tick {
        self.now
    }
    pub fn protos(&self) -> &Arc<Prototypes> {
        &self.protos
    }
    pub fn entities(&self) -> &Entities {
        &self.ents
    }
    pub fn stats(&self) -> &Stats {
        &self.stats
    }
    pub fn clock_value(&self, c: ClockId) -> u64 {
        self.clocks.value(c)
    }
    pub fn surface(&self, s: SurfaceId) -> Option<&Surface> {
        self.surfaces.get(s.idx())
    }
    /// Solid entity on a tile.
    pub fn entity_at(&self, s: SurfaceId, x: i32, y: i32) -> Option<EntityId> {
        self.surface(s).map(|s| s.at(x, y)).filter(|e| e.is_some())
    }
    pub fn slots(&self, id: EntityId, r: InvRole) -> Option<&[Slot]> {
        self.inventory_of(id, r).map(|i| self.inv.slots(i))
    }
    /// First slot automation leaves alone, or `None` without such an inventory.
    pub fn bar(&self, id: EntityId, r: InvRole) -> Option<u16> {
        self.inventory_of(id, r).map(|i| self.inv.bar(i))
    }
    /// The item a slot is reserved for by a filter, or `NONE`.
    pub fn filter(&self, id: EntityId, r: InvRole, slot: u16) -> ItemId {
        if let Some(i) = self.inserter_row(id) {
            return self.inserter_filter(i, slot);
        }
        match self.inventory_of(id, r) {
            Some(i) if (slot as usize) < self.inv.slots(i).len() => self.inv.filter(i, slot),
            _ => ItemId::NONE,
        }
    }
    /// How far a clock advanced in the last tick, `0..=CLOCK_ONE`.
    pub fn clock_step(&self, c: ClockId) -> u64 {
        self.clocks.step(c)
    }
    /// Fluid held by a machine in 1/65536 unit: inputs, then outputs, in recipe
    /// order. For a drill, what it needs, then what it extracted. `None` if it is
    /// not such a machine or its recipe has no fluids. See also `fluid_view`.
    pub fn fluid_amounts(&self, id: EntityId) -> Option<&[u64]> {
        if let Some((Class::Drill, i)) = self.ents.locate(id) {
            return self.drill_tank(i);
        }
        let (from, n) = self.crafter_tanks(self.crafter_row(id)?);
        (n > 0).then(|| &self.fluids.data[from..from + n])
    }
    // --- world-fix ---
    /// Fluid a crafting machine holds in 1/65536 unit, for its recipe's
    /// ingredients and for its products. `None` if it is no such machine.
    pub fn crafter_fluids(&self, id: EntityId) -> Option<(&[u64], &[u64])> {
        let i = self.crafter_row(id)?;
        let (from, n) = self.crafter_tanks(i);
        let ins = self.protos.recipes.get(self.crafter_recipe(i).idx()).map_or(0, |r| r.fluids_in.len());
        Some(self.fluids.data[from..from + n].split_at(ins))
    }
    /// The first slot automation leaves alone, and the filter of each slot;
    /// the latter is empty if none was ever set.
    pub fn inventory_settings(&self, id: EntityId, r: InvRole) -> Option<(u16, &[ItemId])> {
        self.inventory_of(id, r).map(|i| (self.inv.bar(i), self.inv.filters_of(i)))
    }
    /// A splitter's own settings, which signals may overrule.
    pub fn splitter_config(&self, id: EntityId) -> Option<tp_belt::SplitterConfig> {
        self.belts[self.ents.info(id)?.surface.idx()].tiles.splitter(id)?;
        let ((a, b), item) = self.circ.splitters.get(&id).copied().unwrap_or(((2, 2), ItemId::NONE));
        let side = |s: u8| (s < 2).then_some(s);
        let filter = item.is_some().then_some((item.0 as u32, tp_belt::Payload::ITEM_MASK));
        Some(tp_belt::SplitterConfig { in_prio: side(a), out_prio: side(b), filter })
    }
    /// What a loader fills or empties, if anything is there.
    pub fn loader_store(&self, id: EntityId) -> Option<EntityId> {
        match self.ents.locate(id)? {
            (Class::Loader, i) => Some(self.loaders[i].store).filter(|s| s.is_some()),
            _ => None,
        }
    }

    /// Name and spawn position.
    pub fn surface_info(&self, s: SurfaceId) -> Option<(&str, Pos)> {
        self.surface(s).map(|s| (s.name.as_str(), s.spawn))
    }
    /// The course of the sun, which only `SetDay` changes.
    pub fn day(&self, s: SurfaceId) -> Option<Day> {
        self.surface(s).map(|s| s.day)
    }
    pub fn stage_times(&self) -> &StageTimes {
        &self.times
    }
    /// Reset the counters and turn clock reading on or off. Host-side
    /// bookkeeping, not sim state.
    pub fn set_timing(&mut self, on: bool) {
        self.times = StageTimes { enabled: on, ..Default::default() };
    }

    /// Heap use by part, for the layout report.
    pub fn heap_report(&self) -> [(&'static str, usize); 6] {
        [
            ("entities", self.ents.heap_bytes()),
            ("inventories", self.inv.heap_bytes()),
            ("wheel", self.wheel.heap_bytes()),
            ("crafters", self.crafters.heap_bytes()),
            ("inserters", self.inserters.heap_bytes() + self.ground_bytes()),
            ("belts", self.belts.iter().map(|b| b.net.stats().heap_bytes).sum()),
        ]
    }

    // --- snapshots --------------------------------------------------------------------

    /// Hash of every sim-visible field. Equal on all peers after equal ticks.
    pub fn checksum(&self) -> u64 {
        let mut h = Hasher64::default();
        world_state!(feed_columns!(self, &mut h, Snap));
        self.lands.feed(&mut h);
        h.finish()
    }

    /// A hash of what each part of a save holds, the rules and what is not in the checksum
    /// included: to name the part in which two worlds differ.
    pub fn sums(&self) -> Vec<(&'static str, u64)> {
        let sum = |put: &dyn Fn(&mut Writer)| {
            let mut w = Writer::default();
            put(&mut w);
            let mut h = Hasher64::default();
            h.bytes(&w.buf);
            h.finish()
        };
        macro_rules! each { (() $($f:ident $([$($note:tt)*])*),*) => { vec![$((stringify!($f), sum(&|w| self.$f.put(w)))),*] } }
        let mut all = world_state!(each!());
        all.insert(0, ("rules", sum(&|w| self.protos.put(w))));
        all.push(("actions", sum(&|w| self.actions.put(w))));
        all.push(("events", sum(&|w| self.events.put(w))));
        all.push(("lands", sum(&|w| self.lands.put(w))));
        all
    }

    /// Exact state, prototypes included, so a save stands on its own.
    pub fn save(&self) -> Vec<u8> {
        self.copy(&[]).bytes()
    }

    /// What a save holds, taken in a fraction of the time that writing it takes.
    /// It also holds `drained`: events the host took out but has not acted on.
    /// They come before those still queued.
    pub fn copy(&self, drained: &[Event]) -> WorldCopy {
        type Part<'a> = &'a (dyn Fn(&mut Writer) + Sync);
        let head = |w: &mut Writer| {
            w.u32(MAGIC);
            w.u32(SNAPSHOT_VERSION);
            self.protos.put(w);
        };
        let tail = |w: &mut Writer| {
            self.actions.put(w);
            w.u32((drained.len() + self.events.len()) as u32);
            drained.iter().chain(&self.events).for_each(|e| e.put(w));
            self.lands.put(w);
        };
        macro_rules! parts { (() $($f:ident $([$($note:tt)*])*),*) => { [&head as Part, $(&|w: &mut Writer| self.$f.put(w)),*, &tail] } }
        let parts = world_state!(parts!());
        WorldCopy(side_by_side(parts.len(), |i, w| parts[i](w)))
    }

    /// A world with the same prototypes and sides, in which nothing is built and no
    /// surface exists. With `open` those who play know every technology that opens
    /// something and none that only makes things faster or richer, whatever they know
    /// here: all can be built and runs at its plain speed. Else they know nothing.
    pub fn fresh(&self, open: bool) -> World {
        let mut w = World::new(self.protos.clone(), self.seed);
        w.sides = self.sides.clone();
        let blank = |f: &Force| Force { name: f.name.clone(), ..Force::new(self.protos.techs.len()) };
        w.forces = self.forces.iter().map(blank).collect();
        if open {
            let mut play: Vec<ForceId> = w.sides.players.values().copied().chain([w.sides.default]).collect();
            play.sort_unstable();
            play.dedup();
            play.into_iter().for_each(|f| w.force_mut(f).open_all(&self.protos.techs));
        }
        w.combat_loaded(); // combat
        w
    }

    /// The form of a stored world, from its first [`HEAD`] bytes. An error says why it
    /// cannot be opened, whatever comes after them.
    pub fn form_of(head: &[u8]) -> Result<u32, SnapError> {
        let mut r = Reader::new(head);
        if r.u32()? != MAGIC {
            return Err(SnapError::Invalid("not a world snapshot"));
        }
        match r.u32()? {
            ..form::FIRST => Err(SnapError::Invalid("older snapshot version than any that opens")),
            f if f > form::NEWEST => Err(SnapError::Invalid("newer snapshot version")),
            f => Ok(f),
        }
    }

    pub fn load(buf: &[u8]) -> Result<World, SnapError> {
        World::open(buf, None).map(|o| o.0)
    }

    /// Opens a stored world of any form from [`form::FIRST`] on, and says what was done to
    /// one that is older than today's. `rules` are those kept on this computer, for what
    /// its own lack: see `older.rs`.
    pub fn open(buf: &[u8], rules: Option<&Prototypes>) -> Result<(World, Option<Older>), SnapError> {
        let form = World::form_of(buf)?;
        let body = buf.len().checked_sub(8).ok_or(SnapError::Truncated)?;
        let r = &mut Reader::of_form(&buf[..body], form);
        r.take(HEAD)?;
        let mut h = Hasher64::default();
        h.bytes(&buf[..body]);
        if Reader::new(&buf[body..]).u64()? != h.finish() {
            return Err(SnapError::Invalid("snapshot is damaged"));
        }
        let mut protos = Prototypes::get(r)?;
        let mut older = (form < form::NEWEST).then(|| Older { form, told: crate::older::fill(&mut protos, form, rules) });
        let mut world = World::new(Arc::new(protos), 0);
        world_state!(get_columns!(world, r, Snap));
        world.actions = Snap::get(r)?;
        world.events = Snap::get(r)?;
        world.lands = Snap::get(r)?;
        // `inv` was replaced whole, so its derived table is set again.
        world.inv.set_stack_sizes(world.protos.items.iter().map(|(_, p)| p.stack_size).collect());
        if !r.is_done() {
            return Err(SnapError::Invalid("trailing bytes"));
        }
        world.stats.attach(&world.protos);
        world.ents.loaded();
        world.crafters_loaded();
        world.combat_loaded(); // combat
        if let Some(older) = &mut older {
            crate::older::respec(&mut world, &mut older.told);
            crate::older::mend(&mut world, form);
        }
        world.restock();
        world.find_kin();
        Ok((world, older))
    }
}
