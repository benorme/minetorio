//! Pollution, creatures, turrets and damage in the world (DESIGN section 20):
//! the glue between `tp_combat` and entities, inventories, timers and power.
//!
//! **Bodies.** The crate only knows what may be hit. Walls, gates, turrets,
//! nests and creatures are bodies from the start. Everything else becomes one
//! when it is first damaged, or when a fight may reach it: creatures that set
//! off or enter a chunk *awaken* the chunks around, and so does a hostile
//! turret for those it covers. What stands or is built there is a body from
//! then on. A factory nobody attacks thus costs nothing here.
//!
//! **Time.** World tick `t` is tick `t + 1` for the crate, which so never sees a
//! tick zero, and whose world time then reads the same as [`ClockId::WORLD`] all
//! through the stage. What the crate plans for its tick `t + 1` happens in the
//! world's tick `t`: [`World::file_wakes`] is the only place that converts, and
//! [`crate_clock`] the only one that translates clock names. Its wake-ups share the wheel and the clock
//! queues with entities, under the name [`COMBAT`].
//!
//! **Pollution.** A machine's emission changes only where its power draw does:
//! [`World::emission_full`] when its modules change, [`Fight::emit`] when it
//! starts and stops.

use crate::action::*;
use crate::combat_protos::*;
use crate::construct::NOBODY;
use crate::entity::{Class, Entities, EntityInfo};
use crate::inventory::InvId;
use crate::job::{ClockId, Job};
use crate::proto::*;
use crate::stats::Count;
use crate::snap::Snap;
use crate::space_guard::{MARK, SKY}; // --- space ---
use crate::surface::Surface;
use crate::tune;
use crate::world::{InertRow, World};
use std::cell::RefCell;
use std::collections::BTreeMap;
use tp_base::*;
use tp_fluid::TapId;
use tp_logi::{JobId, JobSpec, Key};
use tp_rail::{PieceId, TrainId};

foreign!(Combat);
ids!(BodyId);

/// Stands for the combat crate in timer events; no entity has this id.
pub(crate) const COMBAT: EntityId = EntityId(u32::MAX - 2);
/// Chunks around a moving creature in which everything is a body. More than a
/// raider looks for targets.
const ALERT: i32 = 3;
/// Steps a machine's emission is told apart in, for those that work in part.
pub(crate) const FULL: u64 = 8;
const LEVEL_BITS: u32 = 4;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct TurretRow {
        pub id: EntityId,
        pub(crate) body: BodyId,
        pub(crate) clock: ClockId,
        /// Magazines, or `NONE`.
        pub(crate) ammo: InvId,
        /// Of a turret that shoots with a fluid.
        pub(crate) tap: TapId,
        /// The crate asked for rounds and has none yet.
        pub(crate) wants: bool,
        /// Drawn for shooting, micro-joules per tick.
        pub(crate) rate: u64,
    }
}
state_struct! {
    #[derive(Clone, Debug)]
    pub struct GateRow {
        pub id: EntityId,
        /// Track that runs through it.
        pub(crate) pieces: Vec<PieceId>,
        /// Kept open by its circuit condition.
        pub(crate) held: bool,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct RadarRow {
        pub id: EntityId,
        pub(crate) job: Job,
        /// Next sector, row by row through the square it can see.
        pub(crate) next: u32,
        pub(crate) on: bool,
        /// It has shown what is near.
        pub(crate) near: bool,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct TreeRow {
        pub id: EntityId,
        /// Leaves lost and how grey it is, from 0.
        pub(crate) stage: u8,
        pub(crate) grey: u8,
    }
}
impl TreeRow {
    /// How grey it can get at its stage, if there is an end to it.
    pub(crate) fn greyest(&self, stages: u8) -> Option<u8> {
        let sort = Rng::new(self.id.0 as u64).below(2) as usize;
        let left = (stages - 1).saturating_sub(self.stage);
        tune::TREE_SPENT[sort].get(left as usize).copied()
    }
    /// Whether dirty air can still do something to it.
    fn is_tender(&self, stages: u8) -> bool {
        stages > 1 && self.greyest(stages).is_none_or(|g| self.grey < g)
    }
    /// Takes one step. True if it lost leaves.
    fn suffer(&mut self, stages: u8, rng: &mut Rng) -> bool {
        let leaves = self.stage + 1 < stages && (self.grey >= tune::TREE_GREY || rng.below(tune::TREE_LEAVES) == 0);
        if leaves {
            self.stage += 1;
        } else {
            self.grey += 1;
        }
        leaves
    }
}
state_struct! {
    /// A damaged entity.
    #[derive(Clone, Copy, Debug)]
    pub(crate) struct Mend {
        /// `NONE` while no robot is asked for.
        job: JobId,
        /// Place in `CombatProtos::kits`, and a kit that came out of a roboport.
        kit: u32,
        held: ItemStack,
        home: EntityId,
    }
}
state_struct! {
    #[derive(Clone, Debug, Default)]
    pub(crate) struct Lost {
        targets: Vec<EntityProtoId>,
        only: bool,
        /// Its circuit condition, which counts again once it is wired.
        control: Vec<crate::control::Control>,
    }
}
state_struct! {
    /// What all machines of one sort give off on a surface.
    #[derive(Clone, Copy, Debug)]
    pub(crate) struct Fume {
        pub(crate) surface: SurfaceId,
        pub(crate) proto: EntityProtoId,
        /// In [`POLLUTION`](tp_combat::POLLUTION).
        pub(crate) rate: Rate,
        /// Its place in the statistics, 0 until it is known.
        pub(crate) at: u32,
    }
}
const HURT: Mend = Mend { job: JobId::NONE, kit: 0, held: ItemStack::EMPTY, home: EntityId::NONE };

/// A shot without a projectile, in the last tick.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Beam {
    pub shot: ShotSpecId,
    pub surface: SurfaceId,
    pub from: Pos,
    pub to: Pos,
}

/// Everything about fighting that the world keeps.
#[derive(Default)]
pub struct Fight {
    pub(crate) core: Combat,
    pub(crate) turrets: Vec<TurretRow>,
    pub(crate) walls: Vec<InertRow>,
    pub(crate) gates: Vec<GateRow>,
    pub(crate) radars: Vec<RadarRow>,
    pub(crate) nests: Vec<InertRow>,
    pub(crate) trees: Vec<TreeRow>,
    pub(crate) bodies: BTreeMap<EntityId, BodyId>,
    /// Chunks whose entities are bodies.
    awake: BTreeMap<(u16, (i32, i32)), bool>,
    /// By entity: emission at full work, and the present level in the low bits.
    emission: Vec<u64>,
    /// For the statistics, in the order of their first change.
    pub(crate) fumes: Vec<Fume>,
    pub(crate) mends: BTreeMap<EntityId, Mend>,
    pub(crate) priorities: BTreeMap<EntityId, (Vec<EntityProtoId>, bool)>,
    /// Trains on the way to a gate: surface, train, piece.
    near: Vec<(u16, (TrainId, PieceId))>,
    /// Forces as bits: those that attack all others, those nobody attacks, and
    /// those whose losses are planned anew.
    hives: u64,
    neutral: u64,
    pub(crate) rebuild: u64,
    /// Settings of destroyed turrets, by the ghost that takes their place.
    pub(crate) lost: BTreeMap<u32, Lost>,
    /// By surface and chunk, the trees there that dirty air can still harm, in
    /// id order. Not state: listed when some first suffer, and dropped when one
    /// is planted or felled.
    pub(crate) groves: BTreeMap<(u16, (i32, i32)), Vec<EntityId>>,
    /// Place in `fumes` by surface and prototype, or `NIL`. Derived.
    fume_at: Vec<Vec<u16>>,
    // Scratch, empty between ticks.
    /// The body of an entity that the crate made first.
    adopt: Option<BodyId>,
    /// What is being removed was destroyed: it gives nothing back.
    pub(crate) dying: bool,
    /// Damaged entities may find a robot or a kit now.
    pub(crate) look: bool,
    /// A debug action may build anything.
    anything: bool,
    effects: Vec<Effect>,
    entered: Vec<(u16, (i32, i32))>,
    /// Not state: for the renderer.
    pub(crate) beams: Vec<Beam>,
}

macro_rules! saved {
    ($m:ident) => {
        $m!(
            core, turrets, walls, gates, radars, nests, trees, bodies, awake, emission, fumes, mends, priorities, near, hives,
            neutral, rebuild, lost
        )
    };
}
impl Snap for Fight {
    fn put(&self, w: &mut Writer) {
        macro_rules! put { ($($f:ident),*) => { $(Snap::put(&self.$f, w);)* } }
        saved!(put);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut s = Fight::default();
        macro_rules! get { ($($f:ident),*) => { $(s.$f = Snap::get(r)?;)* } }
        saved!(get);
        for (i, f) in s.fumes.iter().enumerate() {
            *fume_slot(&mut s.fume_at, f.surface, f.proto) = i as u16;
        }
        Ok(s)
    }
    fn feed(&self, h: &mut Hasher64) {
        macro_rules! feed { ($($f:ident),*) => { $(Snap::feed(&self.$f, h);)* } }
        saved!(feed);
    }
}

fn fume_slot(at: &mut Vec<Vec<u16>>, s: SurfaceId, p: EntityProtoId) -> &mut u16 {
    if at.len() <= s.idx() {
        at.resize(s.idx() + 1, vec![]);
    }
    let row = &mut at[s.idx()];
    if row.len() <= p.idx() {
        row.resize(p.idx() + 1, u16::MAX);
    }
    &mut row[p.idx()]
}
fn bit(f: ForceId) -> u64 {
    if f.0 < 64 { 1 << f.0 } else { 0 }
}

impl Fight {
    pub(crate) fn new(p: &Prototypes) -> Fight {
        let mut f = Fight { core: p.combat.core(), ..Default::default() };
        f.set_relations(); // --- space --- asteroids are everybody's enemy
        f
    }
    /// The machine now works at `level` of [`FULL`].
    #[inline]
    pub(crate) fn emit(&mut self, ents: &Entities, id: EntityId, level: u64) {
        let Some(e) = self.emission.get_mut(id.idx()) else { return };
        if *e & (1 << LEVEL_BITS) - 1 != level {
            let new = *e >> LEVEL_BITS << LEVEL_BITS | level;
            let old = std::mem::replace(e, new);
            self.emission_moved(ents, id, old, new);
        }
    }
    fn emission_moved(&mut self, ents: &Entities, id: EntityId, old: u64, new: u64) {
        let rate = |e: u64| (e >> LEVEL_BITS) * (e & ((1 << LEVEL_BITS) - 1)) / FULL;
        let change = rate(new) as i64 - rate(old) as i64;
        if change != 0 {
            let at = ents.info(id).expect("a machine");
            let (cx, cy) = at.pos.chunk();
            self.core.change_emission(at.surface, cx, cy, change);
            let i = fume_slot(&mut self.fume_at, at.surface, at.proto);
            if *i == u16::MAX {
                *i = self.fumes.len() as u16;
                self.fumes.push(Fume { surface: at.surface, proto: at.proto, rate: Rate::default(), at: 0 });
            }
            self.fumes[*i as usize].rate.change(self.core.turn(), rate(old), rate(new));
        }
    }
    /// Pollution a machine gives off now, per tick.
    pub(crate) fn emits(&self, id: EntityId) -> u64 {
        self.emission.get(id.idx()).map_or(0, |e| (e >> LEVEL_BITS) * (e & ((1 << LEVEL_BITS) - 1)) / FULL)
    }
    fn is_side(&self, f: ForceId) -> bool {
        bit(f) & !(self.hives | self.neutral) != 0
    }
    pub(crate) fn is_hive(&self, f: ForceId) -> bool {
        bit(f) & self.hives != 0
    }
    fn set_relations(&mut self) {
        for f in 0..MAX_FORCES as u8 {
            let b = bit(ForceId(f));
            let sky = bit(SKY); // --- space ---
            let enemies = match (b & self.neutral != 0 || b == sky, b & self.hives != 0) {
                (true, _) => 0,
                (_, true) => !(self.hives | self.neutral | sky),
                _ => self.hives | sky,
            };
            self.core.set_enemies(ForceId(f), enemies);
        }
    }
}

/// What the crate asks about the world.
struct Ground<'a> {
    surfaces: &'a [Surface],
    protos: &'a Prototypes,
    ents: &'a Entities,
    trees: &'a [TreeRow],
    /// Chunks that dirty air has reached for the first time.
    reached: &'a RefCell<Vec<(SurfaceId, (i32, i32))>>,
}
impl Ground<'_> {
    fn masked(&self, t: TileId, mask: u64) -> bool {
        self.protos.tiles.get(t.idx()).is_some_and(|p| p.mask & mask != 0)
    }
    /// Whether dirty air can still do something to a tree.
    fn is_tender(&self, e: EntityId, proto: EntityProtoId) -> bool {
        let (Some((_, i)), EntityData::Tree { stages }) = (self.ents.locate(e), &self.protos.entities[proto.idx()].data) else { return false };
        self.trees[i].is_tender(*stages)
    }
    fn is_tree(&self, e: EntityId) -> bool {
        e.is_some() && matches!(self.ents.locate(e), Some((Class::Tree, _)))
    }
    /// In id order. A tree across an edge belongs to the chunk of its centre
    /// alone, which is the one told when it changes.
    fn trees_of(&self, s: SurfaceId, at: (i32, i32)) -> Vec<EntityId> {
        let mut trees = self.surfaces[s.idx()].entities_in(at.0, at.1);
        trees.retain(|e| self.is_tree(*e) && self.ents.info(*e).is_some_and(|i| i.pos.chunk() == at));
        trees
    }
}
impl Query for Ground<'_> {
    fn land(&self, s: SurfaceId, cx: i32, cy: i32) -> Land {
        let p = &self.protos.combat;
        self.reached.borrow_mut().push((s, (cx, cy)));
        let Some(c) = self.surfaces[s.idx()].chunk(cx, cy) else { return Land::default() };
        let mut land = Land::default();
        if !p.tile_absorbs.is_empty() {
            // Neighbouring tiles are mostly alike.
            for run in c.tiles.chunk_by(|a, b| a == b) {
                land.tiles += p.tile_absorbs.get(&run[0]).copied().unwrap_or(0) * run.len() as u64;
            }
        }
        if !p.tree_absorbs.is_empty() {
            let mut sum = 0;
            for e in self.trees_of(s, (cx, cy)) {
                let proto = self.ents.info(e).expect("a tree").proto;
                sum += p.tree_absorbs.get(&proto).copied().unwrap_or(0);
                land.trees += 1;
                land.tender += self.is_tender(e, proto) as u32;
            }
            land.per_tree = sum / land.trees.max(1) as u64;
        }
        land
    }
    fn walk_cost(&self, s: SurfaceId, cx: i32, cy: i32) -> u8 {
        // Nobody knows what is where nobody has been.
        self.surfaces[s.idx()].chunk(cx, cy).map_or(2, |c| c.walk)
    }
    /// At least half of it dry, and next to nothing built on it.
    fn can_settle(&self, s: SurfaceId, cx: i32, cy: i32) -> bool {
        let Some(c) = self.surfaces[s.idx()].chunk(cx, cy) else { return false };
        let mask = self.protos.combat.nest_mask;
        let wet = if mask == 0 { 0 } else { c.tiles.iter().filter(|t| self.masked(**t, mask)).count() };
        let built = c.cover.iter().filter(|e| e.is_some() && !self.is_tree(**e)).count();
        c.walk > 0 && wet <= c.tiles.len() / 2 && built <= c.tiles.len() / 16
    }
    fn can_build(&self, s: SurfaceId, at: Pos, half: Pos) -> bool {
        let mask = self.protos.combat.nest_mask;
        let (lo, hi) = (Pos::new(at.x - half.x, at.y - half.y).tile(), Pos::new(at.x + half.x, at.y + half.y).tile());
        let surface = &self.surfaces[s.idx()];
        (lo.1..=hi.1).all(|y| {
            (lo.0..=hi.0).all(|x| {
                let known = surface.chunk(x.div_euclid(CHUNK), y.div_euclid(CHUNK)).is_some();
                known && surface.at(x, y).is_none() && !self.masked(surface.tile(x, y), mask)
            })
        })
    }
}

impl World {
    // --- the stage --------------------------------------------------------------

    /// A generator for one call into the crate, which so needs no state here.
    pub(crate) fn combat_rng(&self) -> Rng {
        Rng::new(self.seed ^ (self.now + 1).wrapping_mul(0xD6E8_FEB8_6659_FD93))
    }

    pub(crate) fn stage_combat(&mut self) {
        self.follow_trains();
        self.file_wakes(true);
        let before = self.combat.core.work();
        let mut rng = self.combat_rng();
        let World { combat, clocks, surfaces, protos, ents, now, .. } = self;
        combat.beams.clear();
        let Fight { core, trees, .. } = &mut *combat;
        let reached = RefCell::default();
        core.tick(*now + 1, &mut rng, clocks.values(), &Ground { surfaces, protos, ents, trees, reached: &reached });
        let w = combat.core.work();
        self.times.combat += w.chunks_visited - before.chunks_visited + w.timers - before.timers + w.groups_visited
            - before.groups_visited
            + w.creatures_moved
            - before.creatures_moved
            + w.turrets_run
            - before.turrets_run;
        reached.into_inner().into_iter().for_each(|(s, c)| self.want_chunk(s, c));
        self.awaken_entered();
        self.drain_combat();
    }

    /// For the end of an import: what the first tick would do for all at once.
    pub(crate) fn combat_settle(&mut self) {
        // Parties under way have set off from somewhere.
        self.awaken_entered();
        let World { combat, clocks, surfaces, protos, ents, .. } = self;
        let Fight { core, trees, .. } = &mut *combat;
        core.settle(clocks.values(), &Ground { surfaces, protos, ents, trees, reached: &RefCell::default() });
    }

    /// Put the crate's wake-ups on the wheel and the clock queues. `late` says
    /// that this tick's deadlines are past: what is due now goes straight back.
    pub(crate) fn file_wakes(&mut self, late: bool) {
        let World { combat, wheel, clocks, now, .. } = self;
        if combat.core.out.wakes.is_empty() {
            return;
        }
        let mut wakes = std::mem::take(&mut combat.core.out.wakes);
        for w in wakes.drain(..) {
            match w {
                Wake::At { at, token } if late && at <= *now + 1 => combat.core.on_timer(token),
                Wake::At { at, token } => wheel.schedule(at - 1, COMBAT, token),
                Wake::Clock { clock, end, token } => {
                    let job = Job { start: end, end, clock: ClockId(clock) };
                    match clocks.due(&job) {
                        Some(at) => wheel.schedule(at, COMBAT, token),
                        None => clocks.enqueue(&job, COMBAT, token),
                    }
                }
            }
        }
        combat.core.out.wakes = wakes;
    }
    pub(crate) fn combat_timer(&mut self, token: u32) {
        if let Some((clock, end)) = self.combat.core.awaited(token) {
            let clock = ClockId(clock);
            if self.clocks.value(clock) < end {
                self.times.deferred += 1;
                return self.clocks.enqueue(&Job { start: end, end, clock }, COMBAT, token);
            }
        }
        self.combat.core.on_timer(token);
    }

    /// Carry out what the crate asked for.
    pub(crate) fn drain_combat(&mut self) {
        while !self.combat.core.out.effects.is_empty() {
            let mut effects = std::mem::take(&mut self.combat.effects);
            std::mem::swap(&mut effects, &mut self.combat.core.out.effects);
            effects.iter().for_each(|e| self.combat_effect(e));
            effects.clear();
            self.combat.effects = effects;
        }
        if std::mem::take(&mut self.combat.look) {
            self.post_repairs();
        }
        self.file_wakes(true);
        self.flush_edits();
    }

    fn combat_effect(&mut self, e: &Effect) {
        match *e {
            Effect::NeedRounds { tag, .. } => {
                if let Some(i) = self.turret_row(EntityId(tag)) {
                    self.combat.turrets[i].wants = true;
                    self.turret_load(i);
                }
            }
            Effect::Draw { tag, rate, .. } => {
                if let Some(i) = self.turret_row(EntityId(tag)) {
                    self.combat.turrets[i].rate = rate;
                    let draw = self.turret_draw(i);
                    self.grid.set_draw(EntityId(tag), draw);
                }
            }
            // --- space ---
            Effect::Damaged { tag, health, .. } if tag & MARK != 0 => self.mark_hit(tag, Some(health)),
            Effect::Died { tag, kind: Kind::Structure, .. } if tag & MARK != 0 => self.mark_hit(tag, None),
            Effect::Damaged { body, tag, .. } => {
                // It may have died later in the same tick.
                if self.combat.core.body(body).is_some_and(|b| b.2 == tag) {
                    self.hurt(EntityId(tag));
                }
            }
            Effect::Died { body, tag, kind: Kind::Creature, surface, pos, leaves, by, life, facing } => {
                let proto = self.protos.combat.creature_protos[tag as usize];
                self.count_entity(Count::Killed, surface, by, proto);
                self.events.push(Event::CreatureDied { surface, proto, pos, by, body: body.0, life, facing });
                self.drop_remains(leaves, surface, pos, vec![]);
            }
            Effect::Died { tag, leaves, by, .. } => self.destroy(EntityId(tag), leaves, by),
            Effect::Founded { body, kind, spec, surface, pos, force } => {
                let p = &self.protos.combat;
                let list = if kind == Kind::Turret { &p.turret_protos } else { &p.nest_protos };
                let info = EntityInfo { pos, proto: list[spec as usize], surface, dir: Dir::N, quality: self.protos.plain(), force };
                self.combat.adopt = Some(body);
                if info.proto.is_none() || self.placeable(&info, EntityId::NONE).is_err() {
                    self.combat.adopt = None;
                    self.combat.core.remove(body);
                } else {
                    self.raise(info);
                }
            }
            Effect::Gate { tag, open, .. } => {
                let entity = EntityId(tag);
                if self.ents.locate(entity).is_some() {
                    self.events.push(Event::GateMoved { entity, open });
                    self.circ.touch(entity);
                }
            }
            Effect::Trees { surface, cx, cy } => self.tree_suffers(surface, (cx, cy)),
            Effect::Beam { shot, surface, from, to } => self.combat.beams.push(Beam { shot, surface, from, to }),
        }
    }
    /// Put down what creatures have built.
    pub(crate) fn raise(&mut self, info: EntityInfo) {
        let class = self.protos.class_of(info.proto);
        let id = self.place(info, class, self.protos.entities[info.proto.idx()].solid, false);
        let EntityInfo { pos, proto, surface, dir, quality, .. } = info;
        self.events.push(Event::EntityBuilt { entity: id, surface, proto, pos, dir, quality });
    }

    // --- bodies -----------------------------------------------------------------

    /// The body an entity has or would have in a fight.
    fn body_spec(&self, info: &EntityInfo) -> Option<BodySpecId> {
        let p = &self.protos.combat;
        match self.protos.entities[info.proto.idx()].data {
            EntityData::Turret { spec, .. } => p.turrets.get(spec as usize).map(|t| t.body),
            EntityData::Nest { spec } => p.nests.get(spec as usize).map(|n| n.body),
            EntityData::Creature { spec } => p.creatures.get(spec as usize).map(|c| c.body),
            // Trains move, which bodies that stand in the way must not.
            EntityData::Stock { .. } => None,
            _ => p.body_of.get(&info.proto).copied().filter(|b| b.idx() < p.bodies.len()),
        }
    }
    /// The entity's body, made if it can have one.
    pub(crate) fn enter_body(&mut self, id: EntityId) -> Option<BodyId> {
        if let Some(b) = self.combat.bodies.get(&id) {
            return Some(*b);
        }
        let info = *self.ents.info(id)?;
        let spec = self.body_spec(&info).filter(|_| (info.force.idx()) < MAX_FORCES)?;
        let b = self.combat.core.add_structure(spec, info.surface, info.force, info.pos, id.0);
        self.combat.bodies.insert(id, b);
        Some(b)
    }

    fn awaken_entered(&mut self) {
        let mut list = std::mem::take(&mut self.combat.entered);
        self.combat.core.drain_entered(|s, cx, cy| {
            if list.last() != Some(&(s.0, (cx, cy))) {
                list.push((s.0, (cx, cy)));
            }
        });
        list.sort_unstable();
        list.dedup();
        for (s, (cx, cy)) in list.drain(..) {
            self.awaken(SurfaceId(s), (cx - ALERT, cy - ALERT), (cx + ALERT, cy + ALERT));
        }
        self.combat.entered = list;
    }
    /// Make all that creatures may attack in these chunks bodies.
    fn awaken(&mut self, s: SurfaceId, min: (i32, i32), max: (i32, i32)) {
        for cy in min.1..=max.1 {
            for cx in min.0..=max.0 {
                if self.combat.awake.insert((s.0, (cx, cy)), true).is_some() {
                    continue;
                }
                for id in self.surfaces[s.idx()].entities_in(cx, cy) {
                    if self.ents.info(id).is_some_and(|i| self.combat.is_side(i.force)) {
                        self.enter_body(id);
                    }
                }
            }
        }
    }
    /// Whether a fight could reach an entity that has just been put down.
    fn exposed(&self, info: &EntityInfo) -> bool {
        let f = &self.combat;
        if f.hives == 0 || !f.is_side(info.force) {
            return false;
        }
        let Some(spec) = self.body_spec(info) else { return false };
        let class = self.protos.combat.bodies[spec.idx()].class;
        f.awake.contains_key(&(info.surface.0, info.pos.chunk())) || f.core.is_watched(info.surface, info.pos, info.force, class)
    }

    // --- hooks of `place` and `mine` ------------------------------------------------

    /// Make the row of a class kept in [`Fight`].
    pub(crate) fn combat_insert(&mut self, class: Class, info: EntityInfo) -> EntityId {
        let protos = self.protos.clone();
        let f = &self.combat;
        let index = match class {
            Class::Turret => f.turrets.len(),
            Class::Wall => f.walls.len(),
            Class::Gate => f.gates.len(),
            Class::Radar => f.radars.len(),
            Class::Nest => f.nests.len(),
            _ => f.trees.len(),
        };
        let id = self.ents.add(info, class, index as u32);
        let adopt = self.combat.adopt.take();
        let f = &mut self.combat;
        match (class, &protos.entities[info.proto.idx()].data) {
            (Class::Turret, EntityData::Turret { spec, slots, .. }) => {
                // One that needs a grid is put on its clock, or on none, next.
                let clock = ClockId::WORLD;
                let facing = facing(info.dir);
                let body = adopt.unwrap_or_else(|| {
                    f.core.add_turret(TurretSpecId(*spec), info.surface, info.force, info.pos, facing, crate_clock(clock), id.0)
                });
                f.core.set_tag(body, id.0);
                f.bodies.insert(id, body);
                let ammo = if *slots > 0 { self.inv.alloc(*slots, false) } else { InvId::NONE };
                f.turrets.push(TurretRow { id, body, clock, ammo, tap: TapId::NONE, wants: true, rate: 0 });
                self.ents.enqueue(id);
            }
            (Class::Nest, EntityData::Nest { spec }) => {
                let body = adopt.unwrap_or_else(|| f.core.add_nest(NestSpecId(*spec), info.surface, info.force, info.pos, id.0));
                f.core.set_tag(body, id.0);
                f.bodies.insert(id, body);
                f.nests.push(InertRow { id });
            }
            (Class::Wall, _) => f.walls.push(InertRow { id }),
            (Class::Gate, _) => f.gates.push(GateRow { id, pieces: vec![], held: false }),
            (Class::Radar, _) => {
                f.radars.push(RadarRow { id, job: Job::idle(ClockId::WORLD, 1), next: 0, on: false, near: false });
                self.ents.enqueue(id);
            }
            _ => f.trees.push(TreeRow { id, stage: 0, grey: 0 }),
        }
        id
    }

    /// Free the row, handing its contents to `player`.
    pub(crate) fn combat_remove(&mut self, class: Class, i: usize, player: PlayerId) {
        macro_rules! drop_row { ($rows:ident) => {{
            self.combat.$rows.swap_remove(i);
            if let Some(m) = self.combat.$rows.get(i) {
                self.ents.moved(m.id, i as u32);
            }
        }} }
        match class {
            Class::Turret => {
                let ammo = self.combat.turrets[i].ammo;
                self.give_all(ammo, player);
                self.inv.release(&mut self.ents, ammo);
                drop_row!(turrets)
            }
            Class::Wall => drop_row!(walls),
            Class::Gate => {
                let gone = self.combat.gates[i].pieces.clone();
                let s = self.ents.info(self.combat.gates[i].id).expect("a gate").surface;
                drop_row!(gates);
                self.unwatch_track(s, &gone);
            }
            Class::Radar => drop_row!(radars),
            Class::Nest => drop_row!(nests),
            _ => drop_row!(trees),
        }
    }

    /// An entity stands in its place.
    pub(crate) fn combat_join(&mut self, id: EntityId, class: Class, info: &EntityInfo) {
        match class {
            Class::Wall => drop(self.enter_body(id)),
            Class::Gate => {
                self.enter_body(id);
                self.gate_bind(id);
            }
            Class::Turret => {
                let EntityData::Turret { spec, .. } = self.protos.entities[info.proto.idx()].data else { return };
                let mask = self.protos.combat.turrets[spec as usize].attack.mask;
                if self.combat.is_hive(info.force) && mask & class::STRUCTURE != 0 {
                    // It covers what was built there before it.
                    let (min, max) = self.combat.core.turret_reach(self.combat.bodies[&id]);
                    self.awaken(info.surface, (min.x, min.y), (max.x, max.y));
                }
            }
            Class::Nest => {}
            Class::Tree => self.trees_changed(info),
            Class::Track if !self.combat.gates.is_empty() => self.gates_near(info),
            _ => {
                if self.exposed(info) {
                    self.enter_body(id);
                }
                match class {
                    Class::Boiler => self.emission_full(id, 0, 0),
                    Class::Roboport => self.combat.look = !self.combat.mends.is_empty(),
                    _ => {}
                }
            }
        }
    }
    /// An entity is about to go.
    pub(crate) fn combat_leave(&mut self, id: EntityId) {
        self.combat.emit(&self.ents, id, 0);
        if let Some(e) = self.combat.emission.get_mut(id.idx()) {
            *e = 0;
        }
        self.mend_drop(id);
        self.combat.priorities.remove(&id);
        if let Some(b) = self.combat.bodies.remove(&id) {
            self.combat.core.remove(b);
        }
        if let Some((Class::Track, i)) = self.ents.locate(id) {
            let (s, piece) = (self.ents.info(id).expect("located").surface, self.rails.tracks[i].piece);
            self.combat.gates.iter_mut().for_each(|g| g.pieces.retain(|p| *p != piece));
            self.unwatch_track(s, &[piece]);
        }
    }
    /// It is gone and its tiles are free.
    pub(crate) fn combat_left(&mut self, class: Class, info: &EntityInfo) {
        if class == Class::Tree {
            self.trees_changed(info);
        }
    }
    /// Its direction changed.
    pub(crate) fn combat_turned(&mut self, id: EntityId, dir: Dir) {
        if let Some(i) = self.turret_row(id) {
            self.combat.core.set_facing(self.combat.turrets[i].body, facing(dir));
        }
    }
    /// Whether players and robots may build such a thing.
    pub(crate) fn combat_vet(&self, data: &EntityData) -> bool {
        let p = &self.protos.combat;
        let allowed = match data {
            EntityData::Creature { .. } => false,
            EntityData::Nest { .. } => self.combat.anything,
            EntityData::Turret { spec, .. } => {
                self.combat.anything || p.turrets.get(*spec as usize).is_some_and(|t| t.supply != Supply::Free as u8)
            }
            _ => true,
        };
        allowed && p.knows(data)
    }

    // --- death --------------------------------------------------------------------

    /// The crate says an entity is dead: take it away as if it were mined, but
    /// nobody gets anything.
    fn destroy(&mut self, id: EntityId, leaves: u32, by: ForceId) {
        self.combat.bodies.remove(&id);
        let Some(info) = self.ents.info(id).copied() else { return };
        let (targets, only) = self.combat.priorities.get(&id).cloned().unwrap_or_default();
        let control = self.turret_row(id).and_then(|_| self.control(id).cloned()).into_iter().collect();
        let lost = Lost { targets, only, control };
        let from = self.events.len();
        self.combat.dying = true;
        let gone = self.mine(id, NOBODY).is_ok();
        // Belts give up their items when the lanes are cut.
        self.flush_edits();
        self.combat.dying = false;
        if !gone {
            return; // Track under a train.
        }
        let mut held = vec![];
        for e in self.events.split_off(from) {
            match e {
                Event::GiveItems { player: NOBODY, stack, .. } => held.push(stack),
                e => self.events.push(e),
            }
        }
        let EntityInfo { surface, proto, pos, dir, quality, force } = info;
        self.count_entity(Count::Lost, surface, force, proto);
        self.count_entity(Count::Killed, surface, by, proto);
        self.events.push(Event::EntityDestroyed { entity: id, surface, proto, pos, by });
        self.drop_remains(leaves, surface, pos, held);
        if self.combat.rebuild & bit(force) != 0 {
            if let Ok(ghost) = self.place_ghost(info) {
                if !lost.targets.is_empty() || lost.only || !lost.control.is_empty() {
                    self.combat.lost.insert(ghost, lost);
                }
                self.events.push(Event::GhostPlaced { ghost, surface, proto, pos, dir, quality });
            }
        }
    }
    /// A ghost was built, or is gone (`NONE`).
    pub(crate) fn ghost_settled(&mut self, ghost: u32, built: EntityId) {
        let Some(l) = self.combat.lost.remove(&ghost) else { return };
        if built.is_some() {
            if !l.targets.is_empty() || l.only {
                let _ = self.set_priority(built, l.targets, l.only);
            }
            for c in l.control {
                let _ = self.set_control(built, c);
            }
        }
    }
    fn drop_remains(&mut self, leaves: u32, surface: SurfaceId, pos: Pos, held: Vec<ItemStack>) {
        let Some(r) = self.protos.combat.remains.get(leaves as usize) else { return };
        let quality = self.protos.plain();
        let loot = r.loot.iter().map(|&(item, count)| ItemStack { item, quality, count });
        let held = held.into_iter().filter(|_| r.contents);
        for stack in loot.chain(held).filter(|s| s.count > 0) {
            self.events.push(Event::ItemSpilled { surface, pos, stack });
        }
    }

    // --- repair ---------------------------------------------------------------------

    /// An entity lost health.
    pub(crate) fn hurt(&mut self, id: EntityId) {
        let Some(info) = self.ents.info(id).filter(|i| self.combat.is_side(i.force)).copied() else { return };
        if !self.combat.mends.contains_key(&id) {
            self.combat.mends.insert(id, HURT);
            self.events.push(Event::EntityHurt { entity: id, surface: info.surface, pos: info.pos });
        }
        self.combat.look = true;
    }
    /// Ask for a robot with a kit, unless one is on its way or all is well.
    fn post_repair(&mut self, id: EntityId) {
        let (Some(m), Some(&body)) = (self.combat.mends.get(&id), self.combat.bodies.get(&id)) else { return };
        if m.job.is_some() {
            return;
        }
        let missing = self.combat.core.max_health(body) - self.combat.core.health(body);
        if missing == 0 {
            self.combat.mends.remove(&id);
            self.events.push(Event::EntityMended { entity: id });
            return;
        }
        if self.robots.ports.is_empty() {
            return;
        }
        let protos = self.protos.clone();
        let Some(first) = protos.combat.kits.first() else { return };
        let info = *self.ents.info(id).expect("bodies are alive");
        // From a roboport around, else from the network's chests.
        let found = self.kit_near(&info);
        let (mut mend, mut needs) = (HURT, None);
        match found {
            Some((k, port)) => {
                let (home, inv, item) = (self.robots.ports[port].id, self.robots.ports[port].material, protos.combat.kits[k].item);
                mend = Mend { kit: k as u32, held: self.inv.remove(&mut self.ents, inv, 1, None, |s| s.item == item), home, ..HURT };
            }
            None => needs = Some((Key::new(first.item, protos.signals.plain()), 1)),
        }
        let kit = &protos.combat.kits[mend.kit as usize];
        let work = missing.min(kit.health).div_ceil(kit.per_tick.max(1)).min(u32::MAX as u64) as u32;
        let tag = crate::construct::MEND | id.0;
        let spec = JobSpec { surface: info.surface, force: info.force, pos: info.pos, needs, gives: None, work, tag };
        mend.job = self.robots.logi.add_job(spec);
        self.combat.mends.insert(id, mend);
    }
    /// A kit in a roboport that covers a place: which, and the port's row.
    fn kit_near(&self, at: &EntityInfo) -> Option<(usize, usize)> {
        let mut kits = self.protos.combat.kits.iter().enumerate();
        kits.find_map(|(k, kit)| Some((k, self.port_with(at, kit.item)?)))
    }
    /// Something was put into an entity: perhaps kits into a roboport.
    pub(crate) fn kits_came(&mut self, id: EntityId) {
        if !self.combat.mends.is_empty() && self.roboport_row(id).is_some() {
            self.combat.look = true;
        }
    }
    /// The first roboport with such a kit whose construction area covers a place.
    fn port_with(&self, at: &EntityInfo, item: ItemId) -> Option<usize> {
        self.robots.ports.iter().position(|p| {
            let i = self.ents.info(p.id).expect("a roboport");
            let EntityData::Roboport { r } = &self.protos.entities[i.proto.idx()].data else { return false };
            let far = (i.pos.x - at.pos.x).abs().max((i.pos.y - at.pos.y).abs());
            (i.surface, i.force) == (at.surface, at.force)
                && far <= r.construction_radius
                && self.inv.slots(p.material).iter().any(|s| s.count > 0 && s.item == item)
        })
    }
    /// For every damaged entity that nobody looks after, or whose robot waits
    /// for a kit from a chest while a roboport has one.
    pub(crate) fn post_repairs(&mut self) {
        if self.robots.ports.is_empty() || self.protos.combat.kits.is_empty() {
            return;
        }
        let waits = |m: &Mend| m.job.is_none() || m.held.is_empty() && self.robots.logi.job_waits(m.job);
        let ids: Vec<EntityId> = self.combat.mends.iter().filter(|m| waits(m.1)).map(|m| *m.0).collect();
        for id in ids {
            let job = self.combat.mends[&id].job;
            if job.is_some() && self.kit_near(self.ents.info(id).expect("damaged, not gone")).is_some() {
                self.withdraw(job);
                self.combat.mends.insert(id, HURT);
            }
            self.post_repair(id);
        }
    }
    /// A robot has used up its kit on an entity.
    pub(crate) fn repaired(&mut self, id: EntityId) {
        let (Some(m), Some(&body)) = (self.combat.mends.get_mut(&id), self.combat.bodies.get(&id)) else { return };
        let kit = m.kit as usize;
        *m = HURT;
        self.combat.core.repair(body, self.protos.combat.kits[kit].health);
        self.post_repair(id);
    }
    /// The entity goes: nobody needs to come, and an unused kit goes back.
    fn mend_drop(&mut self, id: EntityId) {
        let Some(m) = self.combat.mends.remove(&id) else { return };
        self.withdraw(m.job);
        if m.held.count > 0 {
            let left = match self.roboport_row(m.home) {
                Some(i) => {
                    let (inv, stack) = (self.robots.ports[i].material, self.inv.stack_size(m.held.item));
                    m.held.count - self.inv.insert(&mut self.ents, inv, m.held, stack, None)
                }
                None => m.held.count,
            };
            if left > 0 {
                let EntityInfo { surface, pos, .. } = *self.ents.info(id).expect("about to go");
                self.events.push(Event::ItemSpilled { surface, pos, stack: ItemStack { count: left, ..m.held } });
            }
        }
    }

    // --- pollution and ground ----------------------------------------------------------

    /// What a machine gives off at full work, with these effects on its energy
    /// use and on its pollution in basis points.
    pub(crate) fn emission_full(&mut self, id: EntityId, consumption: i32, pollution: i32) {
        if self.protos.combat.emission.is_empty() {
            return;
        }
        let at = self.ents.info(id).expect("a machine");
        if self.surfaces[at.surface.idx()].clean {
            return;
        }
        let base = self.protos.combat.emission.get(&at.proto).copied().unwrap_or(0);
        let list = &mut self.combat.emission;
        if base == 0 {
            return;
        }
        // No effect takes either below a fifth.
        let times = |v: u128, e: i32| v * (BP + e).max(BP / 5) as u128 / BP as u128;
        let full = times(times(base as u128, consumption), pollution).min(1 << 56) as u64;
        if list.len() <= id.idx() {
            list.resize(id.idx() + 1, 0);
        }
        let old = list[id.idx()];
        let new = full << LEVEL_BITS | old & ((1 << LEVEL_BITS) - 1);
        list[id.idx()] = new;
        self.combat.emission_moved(&self.ents, id, old, new);
    }

    /// A tree was planted or felled.
    fn trees_changed(&mut self, info: &EntityInfo) {
        self.combat.groves.remove(&(info.surface.0, info.pos.chunk()));
        self.land_changed(info.surface, info.pos.chunk());
    }
    /// The trees or tiles of a chunk changed.
    fn land_changed(&mut self, s: SurfaceId, (cx, cy): (i32, i32)) {
        let World { combat, surfaces, protos, ents, .. } = self;
        if combat.core.knows_land(s, cx, cy) {
            let land = Ground { surfaces, protos, ents, trees: &combat.trees, reached: &RefCell::default() }.land(s, cx, cy);
            combat.core.set_land(s, cx, cy, land);
        }
    }
    /// The tiles of a chunk were set.
    pub(crate) fn survey(&mut self, s: SurfaceId, cx: i32, cy: i32) {
        let mask = self.protos.combat.walk_mask;
        if mask != 0 {
            let protos = self.protos.clone();
            if let Some(c) = self.surfaces[s.idx()].chunk_mut(cx, cy) {
                let wet = |t: &&TileId| protos.tiles.get(t.idx()).is_some_and(|p| p.mask & mask != 0);
                let n = c.tiles.iter().filter(wet).count();
                // Mostly water: no way through. Otherwise a detour.
                c.walk = if n * 10 > c.tiles.len() * 9 { 0 } else { 1 + (n * 8 / c.tiles.len()) as u8 };
            }
            self.combat.core.terrain_changed();
        }
        self.land_changed(s, (cx, cy));
    }
    /// After loading: what is not saved.
    pub(crate) fn combat_loaded(&mut self) {
        for s in 0..self.surfaces.len() {
            let all: Vec<_> = self.surfaces[s].chunk_coords().collect();
            if self.protos.combat.walk_mask != 0 {
                all.into_iter().for_each(|(cx, cy)| self.survey(SurfaceId(s as u16), cx, cy));
            }
        }
        for g in &self.combat.gates {
            let s = self.ents.info(g.id).expect("a gate").surface;
            if let Some(net) = self.rails.nets.get_mut(s.idx()) {
                g.pieces.iter().for_each(|p| net.rail.watch_piece(*p, true));
            }
        }
    }

    /// One of the tender trees of a chunk takes a step.
    fn tree_suffers(&mut self, s: SurfaceId, at: (i32, i32)) {
        // Looking through a chunk for its trees costs far more than all below.
        let mut trees = self.combat.groves.remove(&(s.0, at)).unwrap_or_else(|| {
            let World { combat, surfaces, protos, ents, .. } = &*self;
            let ground = Ground { surfaces, protos, ents, trees: &combat.trees, reached: &RefCell::default() };
            let mut trees = ground.trees_of(s, at);
            trees.retain(|e| ground.is_tender(*e, ents.info(*e).expect("a tree").proto));
            trees
        });
        if trees.is_empty() {
            return;
        }
        let mut rng = Rng::new(self.seed ^ self.now << 20 ^ ((at.0 as u32 as u64) << 32 | at.1 as u32 as u64));
        let k = rng.below(trees.len() as u32) as usize;
        let id = trees[k];
        let (_, i) = self.ents.locate(id).expect("listed trees stand");
        let proto = self.ents.info(id).expect("a tree").proto;
        let EntityData::Tree { stages } = self.protos.entities[proto.idx()].data else { return };
        let row = &mut self.combat.trees[i];
        let fewer = row.suffer(stages, &mut rng);
        if !row.is_tender(stages) {
            trees.remove(k);
            self.combat.core.tree_spent(s, at.0, at.1);
        }
        if fewer {
            self.changed(id);
        }
        self.combat.groves.insert((s.0, at), trees);
    }

    // --- forces and actions ----------------------------------------------------------------

    /// The creatures of a force attack everybody else from now on.
    pub(crate) fn make_hive(&mut self, f: ForceId, evolution: u64) {
        let fresh = !self.combat.is_hive(f);
        self.combat.hives |= bit(f);
        self.combat.neutral &= !bit(f);
        self.combat.core.set_hive(f, evolution);
        self.combat.set_relations();
        if fresh {
            let mut rng = self.combat_rng();
            self.combat.core.start_expansion(f, &mut rng);
        }
    }
    pub(crate) fn make_neutral(&mut self, f: ForceId) {
        self.combat.neutral |= bit(f);
        self.combat.set_relations();
    }
    /// A force's research changed.
    pub(crate) fn combat_bonuses(&mut self, f: ForceId) {
        if f.idx() >= MAX_FORCES {
            return;
        }
        let part = |bp: i32| (bp.max(0) as u64 * ONE as u64 / BP as u64).min(u32::MAX as u64 / 2) as u32;
        let b = self.bonuses(f).clone();
        let of = |list: &[(u8, i32)], c: u8| list.binary_search_by_key(&c, |e| e.0).map_or(0, |i| part(list[i].1));
        for &(c, _) in b.ammo_damage.iter().chain(&b.shooting_speed) {
            self.combat.core.set_category_bonus(f, c, of(&b.ammo_damage, c), of(&b.shooting_speed, c));
        }
        for spec in &self.protos.combat.artillery {
            self.combat.core.set_range_bonus(f, *spec, part(b.artillery_range));
        }
        if b.rebuild {
            self.combat.rebuild |= bit(f);
        }
        for &(turret, bp) in &b.turret_damage {
            if let Some(EntityData::Turret { spec, .. }) = self.protos.entities.get(turret.idx()).map(|e| &e.data) {
                self.combat.core.set_turret_bonus(f, TurretSpecId(*spec), part(bp));
            }
        }
    }

    pub(crate) fn set_priority(&mut self, id: EntityId, targets: Vec<EntityProtoId>, only: bool) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let i = self.turret_row(id).ok_or(Reject::NotSupported)?;
        let mut groups = vec![];
        for &proto in &targets {
            self.protos.entities.get(proto.idx()).ok_or(Reject::BadPrototype)?;
            let info = EntityInfo { proto, ..*self.ents.info(id).expect("just located") };
            let spec = self.body_spec(&info).ok_or(Reject::NotSupported)?;
            groups.push(self.protos.combat.bodies[spec.idx()].group);
        }
        self.combat.core.set_priority(self.combat.turrets[i].body, &groups, only);
        self.combat.priorities.insert(id, (targets, only));
        Ok(())
    }

    /// Nests and worms included, which nobody else may build.
    pub(crate) fn build_anything(&mut self, info: EntityInfo, by: PlayerId) -> Result<(), Reject> {
        self.combat.anything = true;
        let done = self.build(info, by);
        self.combat.anything = false;
        done
    }

    /// The combat actions of `World::apply`.
    pub(crate) fn apply_combat(&mut self, player: PlayerId, kind: ActionKind) -> Result<(), Reject> {
        match kind {
            ActionKind::SetPriority { entity, targets, only } => {
                self.set_priority(entity, targets, only)?;
                self.changed(entity);
            }
            ActionKind::SetRebuild { force, on } => {
                let b = bit(self.acting_force(player, force)?);
                self.combat.rebuild = if on { self.combat.rebuild | b } else { self.combat.rebuild & !b };
            }
            ActionKind::DebugHive { force, evolution } => {
                if force.idx() >= MAX_FORCES {
                    return Err(Reject::NotSupported);
                }
                self.make_hive(force, (evolution as u64) << 32);
            }
            ActionKind::DebugBuild { surface, proto, pos, dir, quality, force } => {
                if force.idx() >= MAX_FORCES {
                    return Err(Reject::NotSupported);
                }
                self.build_anything(EntityInfo { pos, proto, surface, dir, quality, force }, player)?;
            }
            ActionKind::DebugCreatures { surface, proto, pos, count, force, raid } => {
                self.surfaces.get(surface.idx()).ok_or(Reject::NoSuchSurface)?;
                self.protos.entities.get(proto.idx()).ok_or(Reject::BadPrototype)?;
                if force.idx() >= MAX_FORCES || count > 10_000 {
                    return Err(Reject::NotSupported);
                }
                let edge = isqrt(count.saturating_sub(1) as u64) + 1;
                let place = |k: u32, n: u32| (k as i32 * 2 - n as i32 + 1) * FX * 3 / 4;
                let mut all = vec![];
                for k in 0..count {
                    let at = Pos::new(pos.x + place(k % edge, edge), pos.y + place(k / edge, edge));
                    all.push(self.add_creature(proto, surface, force, at, None).ok_or(Reject::BadPrototype)?);
                }
                if raid {
                    let (cx, cy) = pos.chunk();
                    self.awaken(surface, (cx - ALERT, cy - ALERT), (cx + ALERT, cy + ALERT));
                    self.combat.core.start_raid(&all);
                }
            }
            ActionKind::DebugDamage { entity, kind, amount } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                let body = self.enter_body(entity).ok_or(Reject::NotSupported)?;
                // Carried out in this tick's combat stage.
                self.combat.core.damage(body, kind, amount as u64 * HP, ForceId(MAX_FORCES as u8 - 1), None);
            }
            ActionKind::DebugPollution { surface, cx, cy, amount } => {
                self.surfaces.get(surface.idx()).ok_or(Reject::NoSuchSurface)?;
                self.combat.core.add_pollution(surface, cx, cy, amount as u64 * POLLUTION);
            }
            _ => return Err(Reject::NotSupported),
        }
        Ok(())
    }
    pub(crate) fn add_creature(&mut self, proto: EntityProtoId, s: SurfaceId, f: ForceId, pos: Pos, nest: Option<BodyId>) -> Option<BodyId> {
        let data = &self.protos.entities.get(proto.idx())?.data;
        let EntityData::Creature { spec } = *data else { return None };
        self.protos.combat.knows(data).then(|| self.combat.core.add_creature(CreatureSpecId(spec), s, f, pos, nest))
    }

    // --- trains at gates ------------------------------------------------------------------------

    /// A train may run over this piece soon, and there is a gate on it.
    pub(crate) fn train_near(&mut self, s: usize, t: TrainId, p: PieceId) {
        let key = (s as u16, (t, p));
        if let Err(at) = self.combat.near.binary_search(&key) {
            self.combat.near.insert(at, key);
        }
    }
    /// Open the gates that trains are about to reach. Nothing to do without a
    /// train that has been given the track through one.
    fn follow_trains(&mut self) {
        if self.combat.near.is_empty() {
            return;
        }
        let mut near = std::mem::take(&mut self.combat.near);
        near.retain(|&(s, (t, p))| {
            let net = &self.rails.nets[s as usize];
            let Some(gap) = net.rail.gap_ahead(t, p) else { return false };
            let speed = net.rail.train_speed(t).unsigned_abs() as i64;
            let force = net.trains.get(t.idx()).and_then(|t| t.cars.first()).and_then(|c| self.ents.info(*c)).map(|i| i.force);
            for g in self.combat.gates.iter().filter(|g| g.pieces.contains(&p)) {
                let info = self.ents.info(g.id).expect("a gate");
                let Some(&body) = self.combat.bodies.get(&g.id).filter(|_| info.surface.0 == s && Some(info.force) == force) else {
                    continue;
                };
                let spec = self.body_spec(info).expect("it has a body");
                let ticks = self.protos.combat.bodies[spec.idx()].gate_ticks as i64 + 10;
                let close = gap <= (speed * ticks >> 16) + 4 * FX as i64;
                if close && (!self.combat.core.gate_open(body) || self.now.is_multiple_of(4)) {
                    self.combat.core.approach_gate(body);
                }
            }
            true
        });
        self.combat.near = near;
    }
    /// Find the track that runs through a gate.
    fn gate_bind(&mut self, id: EntityId) {
        let Some((Class::Gate, i)) = self.ents.locate(id) else { return };
        let info = *self.ents.info(id).expect("just located");
        if self.rails.nets.get(info.surface.idx()).is_none() {
            return;
        }
        let pieces = self.pieces_over(info.surface, self.rect(&info));
        let rail = &mut self.rails.nets[info.surface.idx()].rail;
        pieces.iter().for_each(|p| rail.watch_piece(*p, true));
        self.combat.gates[i].pieces = pieces;
    }
    /// Track was laid: gates around may be on it.
    fn gates_near(&mut self, track: &EntityInfo) {
        let far = |a: Pos, b: Pos| (a.x - b.x).abs().max((a.y - b.y).abs());
        let near = |g: &GateRow| {
            let i = self.ents.info(g.id).expect("a gate");
            i.surface == track.surface && far(i.pos, track.pos) < 12 * FX
        };
        let ids: Vec<EntityId> = self.combat.gates.iter().filter(|g| near(g)).map(|g| g.id).collect();
        ids.into_iter().for_each(|id| self.gate_bind(id));
    }
    fn unwatch_track(&mut self, s: SurfaceId, pieces: &[PieceId]) {
        for p in pieces {
            let used = self.combat.gates.iter().any(|g| g.pieces.contains(p) && self.ents.info(g.id).is_some_and(|i| i.surface == s));
            if let (false, Some(net)) = (used, self.rails.nets.get_mut(s.idx())) {
                net.rail.watch_piece(*p, false);
                self.combat.near.retain(|n| (n.0, n.1 .1) != (s.0, *p));
            }
        }
    }
}

/// The crate's name for a clock.
pub(crate) fn crate_clock(c: ClockId) -> u32 {
    match c {
        ClockId::WORLD => WORLD_CLOCK,
        ClockId::FROZEN => NO_CLOCK,
        c => c.0,
    }
}

pub(crate) fn facing(d: Dir) -> u16 {
    (d.0 as u16) << 12
}
