//! Arms (DESIGN section 8).
//!
//! An arm is a job while it swings and asleep otherwise, except over a belt,
//! where it goes after items (`hunt.rs`). Its timer only puts it on the wake
//! queue, so everything it does to the world happens in the wake stage, after
//! the belts of that tick have moved and before machines go on.
//!
//! Blocked arms wait on up to three things: the source inventory (link 0), the
//! target inventory (link 1), and lane waiters, whose registrations are the
//! bits of `Hot::waits`. Waits are left in place when the arm moves on for
//! another reason; the late wake then costs one look.

// --- circuits ---
mod circuit;
// --- world-fix ---
mod read;
mod fire;
mod ground;
mod hunt;
mod over;
pub(crate) use over::Kept;

use crate::action::Reject;
use crate::belts::{drop_place, past_mouth, stack_of, token, SurfaceBelts};
use crate::entity::{Class, WaitKind};
use crate::ground::{packed, pile_of, GROUND};
use crate::inventory::RangePool;
use crate::job::{ClockId, Job, CLOCK_ONE};
use crate::proto::*;
use crate::settings::Setting;
use crate::tune;
use crate::wheel::BLOCK;
use crate::world::World;
use tp_base::*;
use tp_belt::{BeltNet, LineId, Payload, SegId};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum ArmState {
    /// Swinging, empty.
    ToPickup = 0,
    /// At the pickup point, waiting for something to take.
    AtPickup = 1,
    /// Swinging, loaded.
    ToDrop = 2,
    /// At the drop point, waiting for room.
    AtDrop = 3,
}
use ArmState::*;

/// `src[0]` and `src[1]` are the two lanes of a belt piece, not an entity.
const SRC_LANE: u8 = 1;
/// `dst` is a lane.
const DST_LANE: u8 = 2;
/// The target is storage and is never brought more than fits.
const DST_STORE: u8 = 4;
/// The swing ended this tick; the next one starts where it ended.
const DONE: u8 = 8;
/// A wake-up on the wheel is pending while standing.
const TIMER: u8 = 16;
const WORKING: u8 = 32;
/// Kept in the upper bits of `Hot::lanes`: newly built, on its first way out.
const FRESH: u8 = 1 << 7;
/// Look at lane 1 first.
const RIGHT_FIRST: u8 = 64;
/// Leaves with a full hand only, and onto a belt with whole piles. Measured
/// between chests, from a belt and onto one: three plates were still in its hand
/// after 2,600 ticks. VERIFY over bare ground, where it goes as any other arm.
const PATIENT: u8 = 128;

const DROP_BIT: u8 = 1 << token::DROP;
const EXIT_BIT: u8 = 1 << token::OTHER_EXIT;
pub(crate) const NOTHING: u32 = u32::MAX;
/// As `dst`: ground that swallows what is dropped on it. It always has room.
pub(crate) const PIT: u32 = u32::MAX - 1;

state_struct! {
    /// Everything a pick, swing or drop touches: one cache line per arm.
    #[repr(align(64))]
    #[derive(Clone, Copy, Debug)]
    pub struct Hot {
        /// The swing. While standing with a part-filled hand, `end` is instead
        /// the tick at which it leaves.
        pub(crate) job: Job,
        pub(crate) id: EntityId,
        /// The entity to take from, `GROUND` and a pile, or two lines.
        src: [u32; 2],
        /// The entity to give to, `GROUND` and a pile, a line, or `PIT`.
        dst: u32,
        /// Start of the filter list, header first, or `NOTHING`.
        filters: u32,
        /// Positions on the source lines, and on the target line (`drop_place`)
        /// or tile (`packed`).
        src_at: [u16; 2],
        dst_at: u16,
        surface: SurfaceId,
        item: ItemId,
        quality: QualityId,
        count: u8,
        /// Most it carries at once.
        size: u8,
        state: u8,
        flags: u8,
        pub(crate) waits: u8,
        /// Ticks per swing at full speed.
        swing: u8,
        /// Lanes it may take from, bit per lane; upper bits in `circuit.rs`.
        lanes: u8,
    }
}
const _: () = assert!(size_of::<Hot>() == 64);

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct Cold {
        /// What it draws now, at rest, over a swing between its two points, and
        /// on the way home to a belt: per tick, in microjoules.
        draw: u64,
        draw_idle: u64,
        draw_swing: u64,
        draw_home: u64,
        /// Pickup and drop points relative to the base.
        pickup: Pos,
        drop: Pos,
        /// Movement per tick at full power, in 1/2^32 turn and 1/65536 tile.
        turn_step: u32,
        reach_step: i32,
        /// Microjoules for 1/65536 of a turn, and of a tile.
        turn_cost: u32,
        reach_cost: u32,
        /// Ticks of the swing back after which an arm that takes from a belt is
        /// close enough to go after items.
        back: u8,
        /// Hand size set by the player, zero for none.
        limit: u8,
        /// Items it stacks into one belt slot.
        belt_stack: u8,
        /// Hand size set by a signal, zero for none.
        wire_limit: u8,
        /// Its row in `Inserters::fires`, if it burns fuel.
        fire: u32,
    }
}

state_struct! {
    /// The first entry of a list is its header: `item` counts the slots, `any`
    /// is set if the listed items are the ones to leave alone.
    #[derive(Clone, Copy, Debug)]
    struct Filter { item: ItemId, quality: QualityId, any: bool }
}

state_struct! {
    #[derive(Default)]
    pub struct Inserters {
        pub(crate) hot: Vec<Hot>,
        cold: Vec<Cold>,
        hunts: Vec<hunt::Hunt>,
        filters: RangePool<Filter>,
        /// Of the few that burn fuel. `spare` are rows nobody uses.
        fires: Vec<fire::Fire>,
        spare: Vec<u32>,
    }
}

impl Hot {
    /// Whether it waits for a full hand where it stands. Not asked of one that
    /// gathers from the ground.
    #[inline]
    fn is_patient(&self) -> bool {
        self.flags & PATIENT != 0 && (self.flags & DST_LANE != 0 || self.dst < GROUND)
    }
    /// Whether it stands over a belt to take from it, or has just come there.
    #[inline]
    pub(crate) fn hunts(&self) -> bool {
        self.flags & SRC_LANE != 0 && (self.state == AtPickup as u8 || self.state == ToPickup as u8 && self.flags & DONE != 0)
    }
    /// Whether it stands over a belt to lay something there, or has just come.
    #[inline]
    pub(crate) fn lays(&self) -> bool {
        self.flags & DST_LANE != 0 && (self.state == AtDrop as u8 || self.state == ToDrop as u8 && self.flags & DONE != 0)
    }
    /// Both ends, as `ground::pile_of` reads them.
    pub(crate) fn ends(&self) -> [u32; 2] {
        [self.src[0], self.dst]
    }
}

impl Default for Filter {
    fn default() -> Self {
        Filter { item: ItemId::NONE, quality: QualityId(0), any: true }
    }
}

impl Inserters {
    pub(crate) fn heap_bytes(&self) -> usize {
        self.hot.capacity() * size_of::<Hot>()
            + self.cold.capacity() * size_of::<Cold>()
            + self.hunts.capacity() * size_of::<hunt::Hunt>()
            + self.filters.data.capacity() * size_of::<Filter>()
            + self.fires.capacity() * size_of::<fire::Fire>()
    }

    /// The row and, for an arm at a belt, the segments it will look at.
    #[inline]
    pub(crate) fn preload(&self, rows: &[usize], belts: &[SurfaceBelts]) {
        let mut sum = 0;
        for h in rows.iter().filter_map(|i| self.hot.get(*i)) {
            sum ^= h.src[0] ^ h.flags as u32;
        }
        let mut segs = [None; 2 * BLOCK];
        for (k, h) in rows.iter().filter_map(|i| self.hot.get(*i)).enumerate() {
            let net = &belts[h.surface.idx()].net;
            // As it will be after the swing that ends now.
            let dropping = h.state == ToDrop as u8 || h.state == AtDrop as u8;
            if dropping && h.flags & DST_LANE != 0 {
                segs[2 * k] = Some((net, net.locate(LineId(h.dst), 0).seg));
            } else if !dropping && h.flags & SRC_LANE != 0 {
                for j in 0..2 {
                    segs[2 * k + j] = Some((net, net.locate(LineId(h.src[j]), 0).seg));
                }
            }
        }
        for (net, seg) in segs.iter().flatten() {
            sum ^= net.segment_len(*seg) as u32;
        }
        std::hint::black_box(sum);
    }

    /// Whether the filters let `item` through. No filter set lets all through.
    #[inline]
    fn passes(&self, list: u32, item: ItemId, q: QualityId) -> bool {
        if list == NOTHING {
            return true;
        }
        let head = self.filters.data[list as usize];
        let slots = &self.filters.data[list as usize + 1..][..head.item.idx()];
        let mut set = slots.iter().filter(|f| f.item.is_some()).peekable();
        (set.peek().is_none() && head.quality.0 == 0) || set.any(|f| f.item == item && (f.any || f.quality == q)) != head.any
    }
}

/// Where the arm is, for the renderer and the importer.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ArmPose {
    /// Direction of the hand from the base, 65536 per turn, north zero.
    pub rotation: u16,
    /// Distance of the hand from the base, 256 per tile.
    pub extension: u16,
    pub held: ItemStack,
    pub state: ArmState,
}

/// Where the hand of a new arm starts, and its pickup point.
fn fresh(c: &Cold) -> ((u32, i32), (u32, i32)) {
    let home = hunt::aim(c.pickup);
    ((home.0, (home.1 - tune::NEW_ARM_SHORT).max(0)), home)
}

/// Direction of a vector in turns from north, clockwise, and its length. Only
/// basic arithmetic and square roots, so it gives the same answer everywhere.
fn bearing(p: Pos) -> (f64, f64) {
    let (x, y) = (p.x as f64, -p.y as f64);
    let len = (x * x + y * y).sqrt();
    if len == 0.0 {
        return (0.0, 0.0);
    }
    // Angle from north, by halving into the range where the series is exact
    // enough: tan(a / 2) = s / (1 + c).
    let (s, c) = (x.abs() / len, y.abs() / len);
    let half = |t: f64| t / (1.0 + (1.0 + t * t).sqrt());
    let t = half(half(s / (1.0 + c)));
    let q = t * t;
    let a = 8.0 * t * (1.0 - q * (1.0 / 3.0 - q * (1.0 / 5.0 - q * (1.0 / 7.0 - q * (1.0 / 9.0 - q / 11.0)))));
    let turn = a / std::f64::consts::TAU;
    let turn = if y < 0.0 { 0.5 - turn } else { turn };
    (if x < 0.0 { 1.0 - turn } else { turn }, len)
}

/// The same in 1/65536 turn and whole units.
pub(crate) fn polar(p: Pos) -> (u16, u16) {
    let (turns, len) = bearing(p);
    (f2i(turns * 65536.0 + 0.5) as u16, f2i(len + 0.5).min(u16::MAX as i64) as u16)
}

/// `p` turned from north to a cardinal direction.
pub(crate) fn turned(p: Pos, d: Dir) -> Pos {
    match d.0 / 4 {
        0 => p,
        1 => Pos::new(-p.y, p.x),
        2 => Pos::new(-p.x, -p.y),
        _ => Pos::new(p.y, -p.x),
    }
}

enum Watch {
    /// Look again in this many ticks.
    In(u32),
    /// Look again when this comes true.
    On(tp_belt::WaitKind),
}

/// The next moment the contents of a window can change. Nothing wanted is in it
/// now; `last` is the rearmost item that is.
fn watch(net: &BeltNet, seg: SegId, (lo, hi): (i32, i32), last: Option<i32>) -> Watch {
    let edge = lo - (last == Some(lo)) as i32;
    let arrival = net.next_arrival(seg, edge.max(0));
    let Some(last) = last else {
        return match arrival {
            Some(t) if (1..=tune::ARRIVAL_TIMER).contains(&t) => Watch::In(t),
            _ => Watch::On(tp_belt::WaitKind::Item { lo, hi }),
        };
    };
    // Something unwanted is there: wait for what comes after it.
    if let Some(t) = arrival {
        return Watch::In(t.clamp(1, tune::ARRIVAL_TIMER));
    }
    let behind = if last > 0 { net.peek(seg, 0, last - 1).map(|h| h.pos) } else { None };
    if behind.is_none() && last > 0 {
        return Watch::On(tp_belt::WaitKind::Item { lo: 0, hi: last - 1 });
    }
    // The lane stands still. Its next move carries the nearest item into the
    // empty stretch just ahead of it.
    let from = behind.unwrap_or(last) + 1;
    let ahead = net.items(seg, from, from + tp_belt::MAX_SPEED as i32).last().map_or(i32::MAX, |i| i.pos);
    let to = (from + tp_belt::MAX_SPEED as i32 - 1).min(ahead - 1);
    if to < from || from > net.segment_len(seg) {
        return Watch::In(tune::ARRIVAL_TIMER);
    }
    Watch::On(tp_belt::WaitKind::Item { lo: from, hi: to })
}

impl World {
    pub(crate) fn inserter_insert(&mut self, id: EntityId, info: &crate::entity::EntityInfo, data: &EntityData) {
        let EntityData::Inserter { pickup, drop, filter_slots, waits_full, move_energy, turn_energy, source, .. } = data else {
            unreachable!("inserter row with another prototype")
        };
        let filters = match *filter_slots {
            0 => NOTHING,
            n => {
                let at = self.inserters.filters.alloc(n as u32 + 1, Filter::default());
                self.inserters.filters.data[at as usize] = Filter { item: ItemId(n), quality: QualityId(0), any: false };
                at
            }
        };
        let electric = source.kind == source::ELECTRIC;
        let idle = if electric { source.drain } else { 0 };
        let share = if electric { BP as u64 } else { source.effectivity.max(1) as u64 };
        let paid = electric || source.kind == source::BURNER;
        let cost = |uj: u64| if paid { ((uj * BP as u64 / share + (1 << 15)) >> 16).min(u32::MAX as u64) as u32 } else { 0 };
        let fire = self.fire_new(source, info);
        self.inserters.hot.push(Hot {
            job: Job::idle(ClockId::WORLD, CLOCK_ONE),
            id,
            src: [NOTHING; 2],
            dst: NOTHING,
            filters,
            src_at: [0; 2],
            dst_at: 0,
            surface: info.surface,
            item: ItemId::NONE,
            quality: QualityId(0),
            count: 0,
            size: 1,
            state: AtPickup as u8,
            flags: if *waits_full { PATIENT } else { 0 },
            waits: 0,
            swing: 1,
            lanes: if fire == fire::NO_FIRE { 3 } else { 3 | fire::BURNS },
        });
        self.inserters.cold.push(Cold {
            draw: idle,
            draw_idle: idle,
            draw_swing: idle,
            draw_home: idle,
            pickup: turned(*pickup, info.dir),
            drop: turned(*drop, info.dir),
            turn_step: 1,
            reach_step: 1,
            turn_cost: cost(*turn_energy),
            reach_cost: cost(*move_energy),
            back: 1,
            limit: 0,
            belt_stack: 1,
            wire_limit: 0,
            fire,
        });
        self.inserters.hunts.push(hunt::Hunt::new());
        let i = self.inserters.hot.len() - 1;
        self.inserter_refresh(i);
        self.hunt_home(i);
        // The hand of a new one is still to be reached out.
        let c = self.inserters.cold[i];
        let (from, home) = fresh(&c);
        let ticks = hunt::swing_ticks(from, home, &c);
        let effort = hunt::effort(from, home, ticks, &c);
        self.fire_paid(i, effort);
        self.inserters.cold[i].draw = c.draw_idle + effort / ticks as u64;
        let start = self.clocks.value(ClockId::WORLD);
        let job = Job { start, end: start + ticks as u64 * CLOCK_ONE, clock: ClockId::WORLD };
        let h = &mut self.inserters.hot[i];
        (h.job, h.state) = (job, ToPickup as u8);
        h.lanes |= FRESH;
        h.flags |= WORKING;
        self.wait_for(id, &job);
    }
    /// One that comes from a save is not new: it stands over its pickup point until
    /// more is said of it.
    fn inserter_settle(&mut self, i: usize) {
        let h = &mut self.inserters.hot[i];
        if h.lanes & FRESH == 0 {
            return;
        }
        let id = h.id;
        h.job = Job::idle(h.job.clock, CLOCK_ONE);
        h.state = AtPickup as u8;
        h.lanes &= !FRESH;
        self.ents.bump_token(id);
        self.inserter_working(i, false);
        self.ents.enqueue(id);
    }

    pub(crate) fn inserter_remove(&mut self, i: usize, player: PlayerId) {
        let h = self.inserters.hot[i];
        self.ground_ends([h.src[0], h.dst], [NOTHING; 2]);
        self.give(player, ItemStack { item: h.item, quality: h.quality, count: h.count as u32 });
        self.fire_gone(i, player);
        if h.filters != NOTHING {
            let n = self.inserters.filters.data[h.filters as usize].item.0 as u32 + 1;
            self.inserters.filters.free(h.filters, n);
        }
        self.inserters.hot.swap_remove(i);
        self.inserters.cold.swap_remove(i);
        self.inserters.hunts.swap_remove(i);
        if let Some(m) = self.inserters.hot.get(i) {
            self.ents.moved(m.id, i as u32);
        }
    }

    /// Fold prototype, force bonuses and settings into hand size and swing.
    pub(crate) fn inserter_refresh(&mut self, i: usize) {
        let id = self.inserters.hot[i].id;
        let info = *self.ents.info(id).expect("row without entity");
        let EntityData::Inserter { rotation, extension, bulk, stack_bonus, belt_stack, .. } =
            &self.protos.entities[info.proto.idx()].data
        else {
            return;
        };
        let bonus = self.bonuses(info.force);
        let (bonus_hand, bonus_stack) = (if *bulk { bonus.bulk_hand } else { bonus.hand }, bonus.belt_stack);
        let power = self.protos.qualities[info.quality.idx()].power as f64 / BP as f64;
        let c = &mut self.inserters.cold[i];
        let hand = 1 + stack_bonus + bonus_hand;
        let hand = if c.limit > 0 { hand.min(c.limit as u32) } else { hand };
        let hand = if c.wire_limit > 0 { hand.min(c.wire_limit as u32) } else { hand };
        c.belt_stack = (1 + bonus_stack).min(*belt_stack).clamp(1, 255) as u8;
        (c.turn_step, c.reach_step) = (hunt::turn_step(rotation * power), hunt::reach_step(extension * power));
        let h = &mut self.inserters.hot[i];
        h.size = hand.clamp(1, 255) as u8;
        h.swing = hunt::swing_ticks(hunt::aim(c.pickup), hunt::aim(c.drop), c) as u8;
        c.back = hunt::back_ticks(h.swing, c);
        let (from, to) = (hunt::aim(c.pickup), hunt::aim(c.drop));
        c.draw_swing = c.draw_idle + hunt::effort(from, to, h.swing as u32, c) / h.swing as u64;
        // In its last tick the hand is over the belt already, and that move is
        // counted there (`inserter_hunt`).
        let steps = c.back as u32 - 1;
        c.draw_home = c.draw_idle + hunt::effort(to, from, steps, c) / steps.max(1) as u64;
    }

    /// What every arm derives from the rules, derived once more: for older worlds.
    pub(crate) fn arms_anew(&mut self) {
        (0..self.inserters.hot.len()).for_each(|i| self.inserter_refresh(i));
    }

    pub(crate) fn inserter_draw(&self, i: usize) -> u64 {
        self.inserters.cold[i].draw
    }
    #[inline]
    fn inserter_drive(&mut self, i: usize, draw: u64) {
        let c = &mut self.inserters.cold[i];
        if c.draw != draw && c.fire == fire::NO_FIRE {
            c.draw = draw;
            self.grid.set_draw(self.inserters.hot[i].id, draw);
        }
    }

    /// World positions it picks from and drops to.
    pub(crate) fn inserter_points(&self, i: usize) -> [Pos; 2] {
        let (c, base) = (&self.inserters.cold[i], self.ents.info(self.inserters.hot[i].id).expect("row without entity").pos);
        [c.pickup, c.drop].map(|p| Pos::new(base.x + p.x, base.y + p.y))
    }

    /// Rotated, or given other points: `watch` must be off around this call.
    pub(crate) fn inserter_aim(&mut self, i: usize, pickup: Pos, drop: Pos) {
        let c = &mut self.inserters.cold[i];
        (c.pickup, c.drop) = (pickup, drop);
        self.inserter_refresh(i);
        self.hunt_home(i);
    }
    pub(crate) fn inserter_turn(&mut self, i: usize, from: Dir, to: Dir) {
        let c = self.inserters.cold[i];
        let by = to.rotated(16 - from.0);
        self.inserter_aim(i, turned(c.pickup, by), turned(c.drop, by));
    }

    pub(crate) fn inserter_resolve(&mut self, i: usize) {
        let [from, to] = self.inserter_points(i);
        let h = self.inserters.hot[i];
        let base = self.ents.info(h.id).expect("row without entity").pos;
        let at = |p: Pos| {
            let (x, y) = p.tile();
            Some(self.store_at(h.surface, x, y)) // --- rail ---
                .filter(|e| e.is_some() && *e != h.id)
        };
        let (from_e, to_e) = (at(from), at(to));
        let mut n = Hot { src: [NOTHING; 2], dst: NOTHING, src_at: [0; 2], dst_at: 0, ..h };
        n.flags &= !(SRC_LANE | DST_LANE | DST_STORE | RIGHT_FIRST);
        if let Some(e) = from_e {
            if let Some(l) = self.lane_point(e, from) {
                n.src = l.lines.map(|l| l.0);
                n.src_at = l.pos;
                n.flags |= SRC_LANE;
                // Which side of the belt the base is on.
                let dir = self.ents.info(e).expect("covers a tile").dir.rotated(4).step();
                let right = (base.x - from.x) * dir.0 + (base.y - from.y) * dir.1 > 0;
                if right == tune::NEAR_LANE_FIRST {
                    n.flags |= RIGHT_FIRST;
                }
            } else {
                n.src[0] = e.0;
            }
        }
        if let Some(e) = to_e {
            if let Some(l) = self.lane_point(e, to) {
                let k = l.side();
                (n.dst, n.dst_at) = (l.lines[k].0, l.drop_at(k));
                n.flags |= DST_LANE;
            } else {
                n.dst = e.0;
                if let Some((Class::Chest | Class::Stock, _)) = self.ents.locate(e) {
                    n.flags |= DST_STORE;
                }
                // --- space ---
                if self.crafter_row(e).is_some_and(|c| self.crafter_is_silo(c)) {
                    n.flags |= DST_STORE;
                }
            }
        }
        if n.dst == NOTHING {
            let (x, y) = to.tile();
            let ground = self.surfaces[h.surface.idx()].tile(x, y);
            if self.protos.tiles.get(ground.idx()).is_some_and(|t| t.swallows) {
                n.dst = PIT;
            } else if to_e.is_none() {
                (n.dst, n.dst_at) = (self.ground_end(h.surface, to), packed(to));
            }
        }
        if from_e.is_none() {
            n.src[0] = self.ground_end(h.surface, from);
        }
        self.ground_ends([h.src[0], h.dst], [n.src[0], n.dst]);
        if n.src != h.src || n.src_at != h.src_at {
            n.waits &= DROP_BIT | EXIT_BIT;
        }
        if (n.dst, n.dst_at) != (h.dst, h.dst_at) {
            n.waits &= !(DROP_BIT | EXIT_BIT);
        }
        self.inserters.hot[i] = n;
        self.ents.enqueue(h.id);
    }

    pub(crate) fn inserter_shift(&mut self, i: usize, clock: ClockId, delta: i64) {
        let h = &mut self.inserters.hot[i];
        if h.state == ToPickup as u8 || h.state == ToDrop as u8 {
            h.job.rehome(clock, delta);
            if h.flags & DONE == 0 {
                let (id, job) = (h.id, h.job);
                self.ents.bump_token(id);
                self.wait_for(id, &job);
            }
        } else {
            h.job.clock = clock;
            self.ents.enqueue(h.id);
        }
    }

    #[inline]
    pub(crate) fn inserter_timer(&mut self, i: usize) {
        let h = &mut self.inserters.hot[i];
        let id = h.id;
        if h.state == ToPickup as u8 || h.state == ToDrop as u8 {
            let job = h.job;
            if h.lanes & fire::BURNS != 0 && self.fire_timer(i) {
                return;
            }
            if !self.job_ready(id, &job) {
                return;
            }
            self.inserters.hot[i].flags |= DONE;
        } else {
            h.flags &= !TIMER;
        }
        self.inserter_enqueue(i);
    }
    /// Those at belts have an order of their own: see `World::stage_wake`.
    #[inline]
    pub(crate) fn inserter_enqueue(&mut self, i: usize) {
        let h = &self.inserters.hot[i];
        if h.hunts() {
            self.ents.enqueue_on(h.id, &mut self.hunting);
        } else if h.lays() {
            self.ents.enqueue_on(h.id, &mut self.laying);
        } else {
            self.ents.enqueue(h.id);
        }
    }
    /// Whether what it lays comes to lie at the mouth of an underground belt.
    pub(crate) fn lays_at_mouth(&self, i: usize) -> bool {
        let h = &self.inserters.hot[i];
        h.lays() && past_mouth(&self.belts[h.surface.idx()].net, h.dst, h.dst_at)
    }

    #[inline]
    pub(crate) fn inserter_wake(&mut self, i: usize) {
        let h = &mut self.inserters.hot[i];
        let at = if h.flags & DONE != 0 {
            h.flags &= !DONE;
            h.state += 1;
            let (end, over_belt) = (h.job.end, h.state == AtPickup as u8 && h.flags & SRC_LANE != 0);
            if h.lanes & FRESH != 0 {
                h.lanes &= !FRESH;
                self.hunt_home(i);
            } else if h.state == AtPickup as u8 && self.inserters.is_own(i) {
                self.hunt_home(i);
            } else if over_belt {
                self.hunt_arrive(i);
            }
            end
        } else if h.state == ToPickup as u8 || h.state == ToDrop as u8 {
            if h.lanes & fire::BURNS != 0 {
                self.fire_wake(i);
            }
            return;
        } else {
            self.clocks.value(h.job.clock)
        };
        // --- circuits ---
        let h = &self.inserters.hot[i];
        let (lanes, id) = (h.lanes, h.id);
        if lanes & circuit::STOPPED != 0 && self.inserter_held(i) {
            return;
        }
        let h = &self.inserters.hot[i];
        if h.state == AtDrop as u8 && self.inserters.is_own(i) {
            self.fire_feed(i, at)
        } else if h.state == AtDrop as u8 {
            self.inserter_drop(i, at)
        } else if h.flags & SRC_LANE != 0 {
            self.inserter_hunt(i, at)
        } else {
            self.inserter_pick(i, at)
        }
        if lanes & circuit::WATCHED != 0 {
            self.circ.touch(id);
        }
    }

    /// Leave for the other side at clock value `at`.
    #[inline]
    fn inserter_swing(&mut self, i: usize, to: ArmState, at: u64) {
        let mut ticks = self.inserters.hot[i].swing as u32;
        let mut draw = self.inserters.cold[i].draw_swing;
        if to == ToDrop {
            ticks = self.inserter_leave(i);
            if self.inserters.hot[i].flags & SRC_LANE != 0 {
                draw = self.hunt_pay(i, ticks);
            }
        } else if self.inserters.hot[i].flags & SRC_LANE != 0 {
            (ticks, draw) = (self.inserters.cold[i].back as u32, self.inserters.cold[i].draw_home);
        }
        let burns = self.inserters.hot[i].lanes & fire::BURNS != 0;
        if burns {
            ticks = self.fire_swing(i, to, ticks, draw);
        }
        let h = &mut self.inserters.hot[i];
        h.state = to as u8;
        h.job = Job { start: at, end: at + ticks as u64 * CLOCK_ONE, clock: h.job.clock };
        let (id, job) = (h.id, h.job);
        if h.flags & TIMER != 0 {
            h.flags &= !TIMER;
            self.ents.bump_token(id);
        }
        self.inserters.hot[i].flags |= WORKING;
        self.inserter_drive(i, draw);
        if burns && self.fire_lit(i) {
            return;
        }
        self.wait_for(id, &job);
    }

    /// Ticks the swing to the drop point takes from where the hand is.
    fn inserter_leave(&mut self, i: usize) -> u32 {
        let (h, c) = (&self.inserters.hot[i], &self.inserters.cold[i]);
        let (from, to) = (self.arm_start(i), hunt::aim(c.drop));
        let ticks = if h.flags & SRC_LANE != 0 { hunt::swing_ticks(from, to, c) } else { h.swing as u32 };
        let d = hunt::way(from.0, to.0, true);
        let u = &mut self.inserters.hunts[i];
        // A half turn goes on the way the hand turned last (recorded): between
        // chests that is one way round and the next time the other.
        u.clockwise = if hunt::is_half(d) { !u.clockwise } else { d > 0 };
        ticks
    }
    /// Where the hand is, or was when it left for the drop point.
    fn arm_start(&self, i: usize) -> (u32, i32) {
        let u = &self.inserters.hunts[i];
        match self.inserters.hot[i].flags & SRC_LANE {
            0 => hunt::aim(self.inserters.cold[i].pickup),
            _ => (u.angle, u.reach),
        }
    }

    /// Whether it is at work. One that goes after items on a belt draws what it
    /// does on the way home; what that is off by goes on its next swing.
    #[inline]
    fn inserter_working(&mut self, i: usize, on: bool) {
        let h = &mut self.inserters.hot[i];
        if on != (h.flags & WORKING != 0) {
            h.flags ^= WORKING;
            let c = &self.inserters.cold[i];
            self.inserter_drive(i, if on { c.draw_home } else { c.draw_idle });
        }
    }

    /// How many of an item to have in hand when leaving for the target.
    #[inline]
    fn inserter_goal(&self, h: &Hot, item: ItemId, q: QualityId) -> u32 {
        if self.arm_craves(h, item) {
            return h.size as u32;
        }
        if !self.inserters.passes(h.filters, item, q) {
            return 0;
        }
        if h.flags & DST_LANE != 0 {
            return if h.flags & PATIENT != 0 { self.inserter_piles(h) } else { h.size as u32 };
        }
        if (GROUND..NOTHING).contains(&h.dst) {
            return h.size as u32;
        }
        match self.port_wants(EntityId(h.dst), item, q, h.size as u32) {
            0 => 0,
            n if h.flags & DST_STORE != 0 || !tune::OVERFILL_MACHINES => n.min(h.size as u32),
            _ => h.size as u32,
        }
    }

    /// What a patient arm takes for a belt: as many whole piles as its hand holds.
    /// Measured: four with a hand of five and piles of four. That it is so for
    /// other sizes is a guess (VERIFY).
    fn inserter_piles(&self, h: &Hot) -> u32 {
        let pile = self.inserter_row(h.id).map_or(1, |i| self.inserters.cold[i].belt_stack.max(1));
        (if h.size >= pile { h.size - h.size % pile } else { h.size }) as u32
    }

    /// Whether its target takes what is in the hand but wants no more of it.
    fn inserter_begun(&self, h: &Hot) -> bool {
        h.count > 0 && h.flags & DST_LANE == 0 && h.dst < GROUND && self.port_takes(EntityId(h.dst), h.item, h.quality)
    }

    fn inserter_pick(&mut self, i: usize, at: u64) {
        let h = self.inserters.hot[i];
        if let Some(p) = pile_of(h.src[0]) {
            return self.inserter_gather(i, p, at);
        }
        let from = EntityId(h.src[0]);
        let for_lab = h.flags & DST_LANE == 0 && matches!(self.ents.locate(EntityId(h.dst)), Some((Class::Lab, _)));
        if h.count > 0 {
            // Taken already, but the target filled up before it left, or the
            // hand is not full yet and this arm waits for that.
            let goal = if h.dst == NOTHING { 0 } else { self.inserter_goal(&h, h.item, h.quality) };
            if goal > 0 {
                if !h.is_patient() || self.inserter_fill(i, for_lab, goal) {
                    self.inserter_swing(i, ToDrop, at);
                }
                return;
            }
            if self.inserter_begun(&h) {
                return self.inserter_swing(i, ToDrop, at);
            }
            self.inserter_working(i, false);
            return self.inserter_wait_target(&h);
        }
        let source = if h.dst == NOTHING { None } else { self.port_source(from, for_lab) };
        let Some(inv) = source else { return self.inserter_working(i, false) };
        if h.lanes & fire::BURNS != 0 && self.fire_fetch(i, inv) {
            return self.inserter_swing(i, ToDrop, at);
        }
        let mut refused: Option<(ItemId, QualityId)> = None;
        let mut found = None;
        // Arms search an inventory from its last slot. Measured: 100 of 100 picks
        // that had a choice, and the slots chests are emptied from.
        for s in self.inv.slots(inv).iter().rev() {
            if s.count == 0 || refused == Some((s.item, s.quality)) {
                continue;
            }
            match self.inserter_goal(&h, s.item, s.quality) {
                0 => refused = Some((s.item, s.quality)),
                n => {
                    found = Some((s.item, s.quality, n));
                    break;
                }
            }
        }
        if let Some((item, q, n)) = found {
            let got = self.inv.remove_last(&mut self.ents, inv, n, item, q);
            let h = &mut self.inserters.hot[i];
            (h.item, h.quality, h.count) = (item, q, got as u8);
            if got < n && h.is_patient() && !self.inserter_fill(i, for_lab, n) {
                return;
            }
            return self.inserter_swing(i, ToDrop, at);
        }
        self.inserter_working(i, false);
        self.sleep_link(h.id, 0, inv, WaitKind::InvAdd);
        if refused.is_some() {
            self.inserter_wait_target(&h);
        }
    }

    /// Take more of what is in the hand, up to `goal`. False, and asleep until
    /// something comes, if it is not full then.
    fn inserter_fill(&mut self, i: usize, for_lab: bool, goal: u32) -> bool {
        let h = self.inserters.hot[i];
        let have = h.count as u32;
        if have >= goal {
            return true;
        }
        let Some(inv) = self.port_source(EntityId(h.src[0]), for_lab) else {
            self.inserter_working(i, false);
            return false;
        };
        let got = self.inv.remove_last(&mut self.ents, inv, goal - have, h.item, h.quality);
        self.inserters.hot[i].count += got as u8;
        if have + got >= goal {
            return true;
        }
        self.inserter_working(i, false);
        self.sleep_link(h.id, 0, inv, WaitKind::InvAdd);
        false
    }

    /// The target may come to want something it does not want now.
    fn inserter_wait_target(&mut self, h: &Hot) {
        if h.flags & DST_LANE == 0 && h.dst < GROUND {
            if let Some(inv) = self.port_room(EntityId(h.dst)) {
                self.sleep_link(h.id, 1, inv, WaitKind::InvRemove);
            }
        }
    }

    /// Wake up by the wheel in `t` ticks, replacing an earlier wish.
    fn inserter_look_in(&mut self, i: usize, t: u32) {
        let h = &mut self.inserters.hot[i];
        let token = if h.flags & TIMER != 0 { self.ents.bump_token(h.id) } else { self.ents.token(h.id) };
        h.flags |= TIMER;
        self.wheel.schedule(self.now + t.max(1) as u64, h.id, token);
    }

    fn inserter_drop(&mut self, i: usize, at: u64) {
        let h = self.inserters.hot[i];
        if h.count == 0 {
            return self.inserter_swing(i, ToPickup, at);
        }
        if h.dst == NOTHING {
            return self.inserter_working(i, false);
        }
        if h.dst == PIT {
            // The whole hand in the tick it arrives, and no statistic has it.
            self.inserters.hot[i].count = 0;
            return self.inserter_swing(i, ToPickup, at);
        }
        if let Some(p) = pile_of(h.dst) {
            return self.inserter_lay(i, p, at);
        }
        let (item, quality) = (h.item, h.quality);
        if h.flags & DST_LANE != 0 {
            let n = h.count.min(self.inserters.cold[i].belt_stack);
            let net = &mut self.belts[h.surface.idx()].net;
            let what = Payload::new(item, quality, n);
            // On a splitter it goes on by turns, like what comes in on a belt.
            let exits = net.exits(LineId(h.dst), what);
            let other = exits.map_or(LineId::NONE, |e| if e[0].0 == h.dst { e[1] } else { e[0] });
            let own = exits.is_none_or(|e| e.contains(&LineId(h.dst)));
            let laid = exits.unwrap_or([LineId(h.dst), LineId::NONE]).into_iter().filter(|e| e.is_some()).find(|e| {
                let (l, floor) = drop_place(net, e.0, h.dst_at);
                net.drop_near(l.seg, l.pos, floor, what)
            });
            if let Some(on) = laid {
                if exits.is_some() {
                    net.took_exit(on);
                }
                self.inserters.hot[i].count -= n;
                if h.count == n {
                    return self.inserter_swing(i, ToPickup, at);
                }
                // One a tick, and the hand stands still for it.
                self.inserter_drive(i, self.inserters.cold[i].draw_idle);
                return self.inserter_look_in(i, 1);
            }
            self.inserter_working(i, false);
            for (line, bit, tag) in [(if own { h.dst } else { NOTHING }, DROP_BIT, token::DROP), (other.0, EXIT_BIT, token::OTHER_EXIT)] {
                if line != NOTHING && h.waits & bit == 0 {
                    let net = &mut self.belts[h.surface.idx()].net;
                    let (l, floor) = drop_place(net, line, h.dst_at);
                    if net.wait(l.seg, tp_belt::WaitKind::Gap { pos: l.pos, floor }, token::new(h.id, tag)) {
                        self.inserters.hot[i].waits |= bit;
                    } else {
                        self.inserter_look_in(i, 1);
                    }
                }
            }
            return;
        }
        let to = EntityId(h.dst);
        let put = self.port_put(to, ItemStack { item, quality, count: h.count as u32 });
        let left = h.count - put as u8;
        self.inserters.hot[i].count = left;
        if left == 0 {
            return self.inserter_swing(i, ToPickup, at);
        }
        self.inserter_working(i, false);
        self.port_wait_room(h.id, 1, to, item, quality);
    }

    // --- settings -----------------------------------------------------------

    pub(crate) fn inserter_row(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Inserter, i) => Some(i),
            _ => None,
        }
    }

    pub(crate) fn inserter_set(&mut self, id: EntityId, limit: u8, leave_listed: bool, lanes: u8) -> Result<(), Reject> {
        let i = self.inserter_row(id).ok_or(Reject::NotSupported)?;
        self.inserters.cold[i].limit = limit;
        let h = &mut self.inserters.hot[i];
        h.lanes = if lanes & 3 == 0 { 3 } else { lanes & 3 } | (h.lanes & !circuit::LANES);
        if h.filters != NOTHING {
            self.inserters.filters.data[h.filters as usize].any = leave_listed;
        }
        self.inserter_refresh(i);
        self.ents.enqueue(id);
        Ok(())
    }

    /// What a player has set on an arm.
    pub(crate) fn arm_given(&self, id: EntityId) -> Option<Setting> {
        let i = self.inserter_row(id)?;
        let h = &self.inserters.hot[i];
        let list = self.inserters.filters.data.get(h.filters as usize).filter(|_| h.filters != NOTHING);
        let filters = list.map_or(vec![], |head| {
            let from = h.filters as usize + 1;
            let named = |f: &Filter| (f.item, if f.any { QualityId::NONE } else { f.quality });
            self.inserters.filters.data[from..from + head.item.0 as usize].iter().map(named).collect()
        });
        Some(Setting::Arm {
            limit: self.inserters.cold[i].limit,
            leave_listed: list.is_some_and(|f| f.any),
            lanes: h.lanes & circuit::LANES,
            filtering: self.arm_filtering(id),
            filters,
        })
    }

    /// The same given to another. A list longer than its own is cut, a shorter one leaves the rest empty.
    pub(crate) fn arm_give(&mut self, id: EntityId, limit: u8, leave_listed: bool, lanes: u8, filtering: bool, filters: &[(ItemId, QualityId)]) -> Result<(), Reject> {
        let i = self.inserter_row(id).ok_or(Reject::NotSupported)?;
        let (items, qualities) = (self.protos.items.len(), self.protos.qualities.len());
        if filters.iter().any(|(f, q)| f.is_some() && f.idx() >= items || q.is_some() && q.idx() >= qualities) {
            return Err(Reject::BadPrototype);
        }
        self.inserter_set(id, limit, leave_listed, lanes)?;
        let list = self.inserters.hot[i].filters;
        if list != NOTHING {
            for k in 0..self.inserters.filters.data[list as usize].item.0 {
                let (item, quality) = filters.get(k as usize).copied().unwrap_or((ItemId::NONE, QualityId::NONE));
                self.inserter_set_filter(i, k, item, quality.is_some().then_some(quality))?;
            }
            self.inserter_filtering(id, filtering)?;
        }
        Ok(())
    }

    /// `quality` of `None` matches every quality.
    pub(crate) fn inserter_set_filter(&mut self, i: usize, slot: u16, item: ItemId, quality: Option<QualityId>) -> Result<(), Reject> {
        let h = &self.inserters.hot[i];
        if h.filters == NOTHING || slot >= self.inserters.filters.data[h.filters as usize].item.0 {
            return Err(Reject::NotSupported);
        }
        let f = Filter { item, quality: quality.unwrap_or(QualityId(0)), any: quality.is_none() };
        self.inserters.filters.data[h.filters as usize + 1 + slot as usize] = f;
        self.ents.enqueue(h.id);
        Ok(())
    }
    pub(crate) fn inserter_filter(&self, i: usize, slot: u16) -> ItemId {
        let h = &self.inserters.hot[i];
        if h.filters == NOTHING || slot >= self.inserters.filters.data[h.filters as usize].item.0 {
            return ItemId::NONE;
        }
        self.inserters.filters.data[h.filters as usize + 1 + slot as usize].item
    }

    /// A partly filled hand has been over its belt this long.
    pub(crate) fn inserter_waited(&mut self, i: usize, since: u64) {
        let now = self.now;
        let h = &mut self.inserters.hot[i];
        if h.state == AtPickup as u8 {
            h.job.end = (now + tune::FILL_WAIT).saturating_sub(since);
        }
    }

    /// Put a hand and a pose in place before the first tick. `hand` is where the
    /// hand is drawn relative to the base: on its circle around the base, and
    /// raised while it swings.
    pub(crate) fn inserter_restore(&mut self, i: usize, held: ItemStack, hand: Option<Pos>) {
        self.inserter_settle(i);
        let c = self.inserters.cold[i];
        let h = &mut self.inserters.hot[i];
        (h.item, h.quality, h.count) = (held.item, held.quality, held.count.min(255) as u8);
        let loaded = h.count > 0;
        let (belt, full) = (h.flags & SRC_LANE != 0, h.count >= h.size);
        let close = |a: Pos, b: Pos, by: i32| (a.x - b.x).abs() <= by && (a.y - b.y).abs() <= by;
        let p = hand.unwrap_or(if loaded { c.drop } else { c.pickup });
        h.job.end = self.now + tune::FILL_WAIT;
        let (home, away) = (hunt::aim(c.pickup), hunt::aim(c.drop));
        if close(p, c.pickup, 1) || (belt && !full && close(p, c.pickup, FX * 9 / 16)) {
            h.state = AtPickup as u8;
            self.hunt_from(i, if close(p, c.pickup, 1) { c.pickup } else { p });
            // A hand that is ready to go left in the coming tick.
            let h = self.inserters.hot[i];
            let one_by_one = belt || pile_of(h.src[0]).is_some();
            if loaded && (full || !one_by_one) && self.inserter_goal(&h, h.item, h.quality) > 0 {
                self.inserter_swing(i, ToDrop, self.clocks.value(h.job.clock));
            }
            return;
        }
        if close(p, c.drop, 1) {
            h.state = AtDrop as u8;
            if !loaded && h.dst != NOTHING {
                self.inserter_swing(i, ToPickup, self.clocks.value(self.inserters.hot[i].job.clock));
            }
            return;
        }
        let to = if loaded { away } else { home };
        // The tick of a swing that is drawn nearest to that, either way round.
        // One that left a belt may have started some way off.
        let spread = if loaded && belt { 24i64 } else { 0 };
        let mut best = (i64::MAX, 0, false, home, 1);
        for off in -spread..=spread {
            let from = if loaded { (home.0.wrapping_add((off << 23) as u32), home.1) } else { away };
            for clockwise in [false, true] {
                let whole = hunt::swing_ticks(from, to, &c);
                for k in 0..=whole {
                    let (a, r) = hunt::moved(from, to, clockwise, (k as u64) << 16, &c);
                    let flat = point(a, r);
                    let (dx, dy) = ((p.x - flat.x) as i64, (p.y - flat.y) as i64 + f2i(lift(k as f64, whole as f64)));
                    let miss = (dx * dx + dy * dy) * 16 + off.abs();
                    if miss < best.0 {
                        best = (miss, k, clockwise, from, whole);
                    }
                }
            }
        }
        let (_, k, clockwise, from, whole) = best;
        let mut whole = whole;
        let u = &mut self.inserters.hunts[i];
        (u.angle, u.reach) = if loaded { from } else { home };
        u.clockwise = clockwise == loaded;
        if !loaded && belt {
            if k + 1 >= c.back as u32 {
                (u.angle, u.reach) = hunt::moved(away, home, clockwise, (k as u64) << 16, &c);
                self.inserters.hot[i].state = AtPickup as u8;
                return;
            }
            whole = c.back as u32;
        }
        let h = &mut self.inserters.hot[i];
        h.state = if loaded { ToDrop } else { ToPickup } as u8;
        // It arrives in the next tick at the earliest.
        let start = self.clocks.value(h.job.clock).wrapping_sub(k.min(whole - 1) as u64 * CLOCK_ONE);
        h.job = Job { start, end: start.wrapping_add(whole as u64 * CLOCK_ONE), clock: h.job.clock };
        let (id, job) = (h.id, h.job);
        h.flags |= WORKING;
        let c = &self.inserters.cold[i];
        self.inserter_drive(i, if !loaded && belt { c.draw_home } else { c.draw_swing });
        self.wait_for(id, &job);
    }

    /// Where an export of this world would say the hand is, relative to the base:
    /// the inverse of `inserter_restore`.
    pub(crate) fn inserter_drawn(&self, i: usize) -> Pos {
        let (h, a) = (&self.inserters.hot[i], self.arm_pose(i));
        let flat = point((a.rotation as u32) << 16, (a.extension as i32) << 8);
        let gone = self.clocks.value(h.job.clock).saturating_sub(h.job.start).min(h.job.length()) as f64 / CLOCK_ONE as f64;
        let whole = match a.state {
            ToPickup => h.swing as f64,
            ToDrop => (h.job.length() / CLOCK_ONE) as f64,
            _ => return flat,
        };
        Pos::new(flat.x, flat.y - f2i(lift(gone, whole)) as i32)
    }

    // --- views -----------------------------------------------------------------

    pub fn arm(&self, id: EntityId) -> Option<ArmPose> {
        self.inserter_row(id).map(|i| self.arm_pose(i))
    }
    /// State, hand and, for one that goes after items on a belt, where the hand is
    /// (as in `ArmPose`), without working out the pose. Any other arm that stands
    /// keeps its pose until one of these changes or it is turned.
    #[inline]
    pub fn arm_brief(&self, id: EntityId) -> Option<(ArmState, ItemStack, Option<(u16, u16)>)> {
        let i = self.inserter_row(id)?;
        let h = &self.inserters.hot[i];
        let item = if h.count > 0 { h.item } else { ItemId::NONE };
        let state = [ToPickup, AtPickup, ToDrop, AtDrop][h.state as usize & 3];
        let hand = (state == AtPickup && h.flags & SRC_LANE != 0).then(|| shown(self.arm_start(i)));
        Some((state, ItemStack { item, quality: h.quality, count: h.count as u32 }, hand))
    }
    /// Whether it moves over its belt although it is at its pickup point.
    pub fn arm_hunts(&self, id: EntityId) -> bool {
        self.inserter_row(id).is_some_and(|i| {
            let h = &self.inserters.hot[i];
            h.state == AtPickup as u8 && h.flags & (SRC_LANE | WORKING) == SRC_LANE | WORKING
        })
    }
    pub(crate) fn arm_pose(&self, i: usize) -> ArmPose {
        let (h, c) = (&self.inserters.hot[i], &self.inserters.cold[i]);
        let state = [ToPickup, AtPickup, ToDrop, AtDrop][h.state as usize & 3];
        let gone = || self.clocks.value(h.job.clock).wrapping_sub(h.job.start).min(h.job.length()) >> 4;
        let (start, u) = (self.arm_start(i), &self.inserters.hunts[i]);
        let done = h.job.progress(self.clocks.value(h.job.clock)) == 65536;
        let own = self.inserters.fire(i).filter(|f| f.own);
        let (angle, reach) = match state {
            AtPickup => start,
            // In to its own base and out again.
            _ if own.is_some() => {
                let centre = own.expect("just seen").centre;
                match state {
                    AtDrop => centre,
                    ToDrop => hunt::moved(start, centre, u.clockwise, gone(), c),
                    _ => hunt::moved(centre, hunt::aim(c.pickup), !u.clockwise, gone(), c),
                }
            }
            AtDrop => hunt::aim(c.drop),
            ToDrop if done => hunt::aim(c.drop),
            ToPickup if done => hunt::aim(c.pickup),
            ToPickup if h.lanes & FRESH != 0 => {
                let (from, home) = fresh(c);
                hunt::moved(from, home, true, gone(), c)
            }
            ToDrop => hunt::moved(start, hunt::aim(c.drop), u.clockwise, gone(), c),
            ToPickup => hunt::moved(hunt::aim(c.drop), hunt::aim(c.pickup), !u.clockwise, gone(), c),
        };
        let (rotation, extension) = shown((angle, reach));
        ArmPose {
            rotation,
            extension,
            held: ItemStack { item: if h.count > 0 { h.item } else { ItemId::NONE }, quality: h.quality, count: h.count as u32 },
            state,
        }
    }
    /// Ticks one swing takes at full power, and the most it carries.
    pub fn arm_numbers(&self, id: EntityId) -> Option<(u32, u32)> {
        self.inserter_row(id).map(|i| (self.inserters.hot[i].swing as u32, self.inserters.hot[i].size as u32))
    }
}

/// Direction and distance of a hand as `ArmPose` has them.
fn shown((angle, reach): (u32, i32)) -> (u16, u16) {
    ((angle.wrapping_add(1 << 15) >> 16) as u16, ((reach + 128) >> 8) as u16)
}

/// How high a hand is drawn `gone` ticks into a swing of `whole`.
fn lift(gone: f64, whole: f64) -> f64 {
    let part = (gone / (whole - 0.5)).min(1.0);
    tune::ARM_LIFT as f64 * 4.0 * part * (1.0 - part)
}

/// The place at a direction and distance from the base.
fn point(angle: u32, reach: i32) -> Pos {
    let quarter = (angle & (1 << 30) - 1) as f64 / (1u64 << 30) as f64;
    let (sin, cos) = crate::view::arc(quarter);
    let r = reach as f64 / (65536 / FX) as f64;
    let whole = |v: f64| f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 }) as i32;
    let (a, b) = (whole(r * sin), whole(r * cos));
    match angle >> 30 {
        0 => Pos::new(a, -b),
        1 => Pos::new(b, a),
        2 => Pos::new(-a, b),
        _ => Pos::new(-b, -a),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn angles_are_exact_on_the_axes_and_close_elsewhere() {
        let at = |x, y| hunt::aim(Pos::new(x, y));
        let t = 65536;
        assert_eq!([at(0, -256), at(256, 0), at(0, 256), at(-512, 0)], [(0, t), (1 << 30, t), (1 << 31, t), (3 << 30, 2 * t)]);
        assert_eq!(at(256, -256).0, 1 << 29);
        assert_eq!(at(-256, 256).0, 5 << 29);
        for a in 0..360u64 {
            let r = a as f64 * std::f64::consts::PI / 180.0;
            let p = Pos::new((r.sin() * 1e6) as i32, (-r.cos() * 1e6) as i32);
            let (angle, _) = hunt::aim(p);
            let want = ((a << 32) / 360) as u32;
            assert!((angle.wrapping_sub(want) as i32).abs() < 1 << 13, "{a}");
            let back = point(angle, 1000 << 8);
            assert!((back.x - p.x / 1000).abs() <= 1 && (back.y - p.y / 1000).abs() <= 1, "{a}: {back:?}");
        }
    }

    #[test]
    fn a_hand_arrives_with_two_steps_to_go() {
        let cold = |turn: f64, reach: f64| Cold {
            draw: 0,
            draw_idle: 0,
            draw_swing: 0,
            draw_home: 0,
            pickup: Pos::new(0, -256),
            drop: Pos::new(0, 307),
            turn_step: hunt::turn_step(turn),
            reach_step: hunt::reach_step(reach),
            turn_cost: 0,
            reach_cost: 0,
            back: 1,
            limit: 0,
            belt_stack: 1,
            wire_limit: 0,
            fire: fire::NO_FIRE,
        };
        let swing = |c: Cold| hunt::swing_ticks(hunt::aim(c.pickup), hunt::aim(c.drop), &c);
        assert_eq!([(0.04, 0.1), (0.02, 0.05), (0.05, 0.1), (0.013, 0.035)].map(|(t, r)| swing(cold(t, r))), [12, 24, 9, 38]);
        // Slow to reach, quick to turn.
        assert_eq!(swing(cold(0.5, 0.05)), 3);
    }
}
