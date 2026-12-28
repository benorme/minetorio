//! Arms (DESIGN section 8).
//!
//! An arm is a job while it swings and asleep otherwise. Its timer only puts it
//! on the wake queue, so everything it does to the world happens in the wake
//! stage, after the belts of that tick have moved.
//!
//! Blocked arms wait on up to three things: the source inventory (link 0), the
//! target inventory (link 1), and lane waiters, whose registrations are the
//! bits of `Hot::waits`. Waits are left in place when the arm moves on for
//! another reason; the late wake then costs one look.

// --- circuits ---
mod circuit;
// --- world-fix ---
mod read;

use crate::action::Reject;
use crate::belts::{stack_of, token, SurfaceBelts};
use crate::entity::{Class, WaitKind};
use crate::inventory::RangePool;
use crate::job::{ClockId, Job, CLOCK_ONE};
use crate::proto::*;
use crate::tune;
use crate::wheel::BLOCK;
use crate::world::World;
use tp_base::*;
use tp_belt::{BeltNet, LineId, Loc, Payload};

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
/// Look at lane 1 first.
const RIGHT_FIRST: u8 = 64;

const DROP_BIT: u8 = 1 << token::DROP;
const NOTHING: u32 = u32::MAX;

state_struct! {
    /// Everything a pick, swing or drop touches: one cache line per arm.
    #[repr(align(64))]
    #[derive(Clone, Copy, Debug)]
    pub struct Hot {
        /// The swing. While standing with a part-filled hand, `end` is instead
        /// the tick at which it leaves.
        pub(crate) job: Job,
        pub(crate) id: EntityId,
        /// The entity to take from, or two lines.
        src: [u32; 2],
        /// The entity to give to, or a line.
        dst: u32,
        /// Start of the filter list, header first, or `NOTHING`.
        filters: u32,
        /// Positions on the source lines and on the target line.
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
        draw_working: u64,
        draw_idle: u64,
        /// Pickup and drop points relative to the base.
        pickup: Pos,
        drop: Pos,
        /// Hand size set by the player, zero for none.
        limit: u8,
        /// Items it stacks into one belt slot.
        belt_stack: u8,
        /// Hand size set by a signal, zero for none.
        wire_limit: u8,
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
        filters: RangePool<Filter>,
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
            + self.filters.data.capacity() * size_of::<Filter>()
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

/// Direction and length of a vector. Only basic arithmetic and square roots, so
/// it gives the same answer everywhere.
pub(crate) fn polar(p: Pos) -> (u16, u16) {
    let (x, y) = (p.x as f64, -p.y as f64);
    let len = (x * x + y * y).sqrt();
    if len == 0.0 {
        return (0, 0);
    }
    // Angle from north, by halving into the range where the series is exact
    // enough: tan(a / 2) = s / (1 + c).
    let (s, c) = (x.abs() / len, y.abs() / len);
    let half = |t: f64| t / (1.0 + (1.0 + t * t).sqrt());
    let t = half(half(s / (1.0 + c)));
    let q = t * t;
    let a = 8.0 * t * (1.0 - q * (1.0 / 3.0 - q * (1.0 / 5.0 - q * (1.0 / 7.0 - q * (1.0 / 9.0 - q / 11.0)))));
    let turn = f2i(a / std::f64::consts::TAU * 65536.0 + 0.5) as i32;
    let turn = if y < 0.0 { 32768 - turn } else { turn };
    let turn = if x < 0.0 { -turn } else { turn };
    (turn as u16, f2i(len + 0.5).min(u16::MAX as i64) as u16)
}

/// Signed turn from `a` to `b`, the short way round.
fn turn(a: u16, b: u16) -> i32 {
    match b.wrapping_sub(a) as i16 as i32 {
        -32768 if tune::HALF_TURN_CLOCKWISE => 32768,
        d => d,
    }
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

/// Whole ticks to cover `distance` at `rate`.
fn ticks(distance: f64, rate: f64) -> i64 {
    if distance <= 0.0 || rate <= 0.0 {
        return 0;
    }
    // Tolerates the rounding of quotients that are really whole.
    let t = distance / rate;
    f2i(t) + (t - f2i(t) as f64 > 1e-6) as i64
}

enum Watch {
    /// Look again in this many ticks.
    In(u32),
    /// Look again when this comes true.
    On(tp_belt::WaitKind),
}

/// The next moment the contents of a window can change. Nothing wanted is in it
/// now; `last` is the rearmost item that is.
fn watch(net: &BeltNet, at: Loc, last: Option<i32>) -> Watch {
    let (lo, hi) = window(net, at);
    let edge = lo - (last == Some(lo)) as i32;
    let arrival = net.next_arrival(at.seg, edge.max(0));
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
    let behind = if lo > 0 { net.peek(at.seg, 0, lo - 1).map(|h| h.pos) } else { None };
    if behind.is_none() && lo > 0 {
        return Watch::On(tp_belt::WaitKind::Item { lo: 0, hi: lo - 1 });
    }
    // The lane stands still. Its next move carries the nearest item into the
    // empty stretch just ahead of it.
    let from = behind.unwrap_or(last) + 1;
    let ahead = net.items(at.seg, from, from + tp_belt::MAX_SPEED as i32).last().map_or(i32::MAX, |i| i.pos);
    let to = (from + tp_belt::MAX_SPEED as i32 - 1).min(ahead - 1);
    if to < from || from > net.segment_len(at.seg) {
        return Watch::In(tune::ARRIVAL_TIMER);
    }
    Watch::On(tp_belt::WaitKind::Item { lo: from, hi: to })
}

fn window(net: &BeltNet, at: Loc) -> (i32, i32) {
    ((at.pos - tune::PICKUP_REACH).max(0), (at.pos + tune::PICKUP_REACH).min(net.segment_len(at.seg)))
}

impl World {
    pub(crate) fn inserter_insert(&mut self, id: EntityId, info: &crate::entity::EntityInfo, data: &EntityData) {
        let EntityData::Inserter { rotation, extension, pickup, drop, filter_slots, move_energy, turn_energy, source, .. } =
            data
        else {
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
        let moving = f2i(rotation * *turn_energy as f64 + extension * *move_energy as f64 + 0.5).max(0) as u64;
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
            flags: 0,
            waits: 0,
            swing: 1,
            lanes: 3,
        });
        self.inserters.cold.push(Cold {
            draw_working: if electric { source.drain + moving } else { 0 },
            draw_idle: if electric { source.drain } else { 0 },
            pickup: turned(*pickup, info.dir),
            drop: turned(*drop, info.dir),
            limit: 0,
            belt_stack: 1,
            wire_limit: 0,
        });
        let i = self.inserters.hot.len() - 1;
        self.inserter_refresh(i);
        self.ents.enqueue(id);
    }

    pub(crate) fn inserter_remove(&mut self, i: usize, player: PlayerId) {
        let h = self.inserters.hot[i];
        self.give(player, ItemStack { item: h.item, quality: h.quality, count: h.count as u32 });
        if h.filters != NOTHING {
            let n = self.inserters.filters.data[h.filters as usize].item.0 as u32 + 1;
            self.inserters.filters.free(h.filters, n);
        }
        self.inserters.hot.swap_remove(i);
        self.inserters.cold.swap_remove(i);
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
        let ((ra, la), (rb, lb)) = (polar(c.pickup), polar(c.drop));
        let around = ticks(turn(ra, rb).abs() as f64 / 65536.0, rotation * power);
        let along = ticks((la as i32 - lb as i32).abs() as f64 / FX as f64, extension * power);
        let h = &mut self.inserters.hot[i];
        h.size = hand.clamp(1, 255) as u8;
        h.swing = around.max(along).clamp(1, 255) as u8;
    }

    pub(crate) fn inserter_draw(&self, i: usize) -> u64 {
        let c = &self.inserters.cold[i];
        if self.inserters.hot[i].flags & WORKING != 0 { c.draw_working } else { c.draw_idle }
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
                let k = match l.right {
                    0 => tune::CENTRE_DROP_LANE,
                    r => (r > 0) as usize,
                };
                (n.dst, n.dst_at) = (l.lines[k].0, l.pos[k]);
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
        if n.src != h.src || n.src_at != h.src_at {
            n.waits &= DROP_BIT;
        }
        if (n.dst, n.dst_at) != (h.dst, h.dst_at) {
            n.waits &= !DROP_BIT;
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
        }
    }

    #[inline]
    pub(crate) fn inserter_timer(&mut self, i: usize) {
        let h = &mut self.inserters.hot[i];
        let id = h.id;
        if h.state == ToPickup as u8 || h.state == ToDrop as u8 {
            let job = h.job;
            if !self.job_ready(id, &job) {
                return;
            }
            self.inserters.hot[i].flags |= DONE;
        } else {
            h.flags &= !TIMER;
        }
        self.ents.enqueue(id);
    }

    #[inline]
    pub(crate) fn inserter_wake(&mut self, i: usize) {
        let h = &mut self.inserters.hot[i];
        let at = if h.flags & DONE != 0 {
            h.flags &= !DONE;
            h.state += 1;
            h.job.end
        } else if h.state == ToPickup as u8 || h.state == ToDrop as u8 {
            return;
        } else {
            self.clocks.value(h.job.clock)
        };
        // --- circuits ---
        let (lanes, id) = (h.lanes, h.id);
        if lanes & circuit::STOPPED != 0 && self.inserter_held(i) {
            return;
        }
        let h = &self.inserters.hot[i];
        if h.state == AtDrop as u8 {
            self.inserter_drop(i, at)
        } else if h.flags & SRC_LANE != 0 {
            self.inserter_pick_lane(i, at)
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
        let h = &mut self.inserters.hot[i];
        h.state = to as u8;
        h.job = Job { start: at, end: at + h.swing as u64 * CLOCK_ONE, clock: h.job.clock };
        let (id, job) = (h.id, h.job);
        if h.flags & TIMER != 0 {
            h.flags &= !TIMER;
            self.ents.bump_token(id);
        }
        self.inserter_working(i, true);
        self.wait_for(id, &job);
    }

    #[inline]
    fn inserter_working(&mut self, i: usize, on: bool) {
        let h = &mut self.inserters.hot[i];
        if on != (h.flags & WORKING != 0) {
            h.flags ^= WORKING;
            let c = &self.inserters.cold[i];
            self.grid.set_draw(h.id, if on { c.draw_working } else { c.draw_idle });
        }
    }

    /// How many of an item to have in hand when leaving for the target.
    #[inline]
    fn inserter_goal(&self, h: &Hot, item: ItemId, q: QualityId) -> u32 {
        if !self.inserters.passes(h.filters, item, q) {
            return 0;
        }
        if h.flags & DST_LANE != 0 {
            return h.size as u32;
        }
        match self.port_wants(EntityId(h.dst), item, q, h.size as u32) {
            0 => 0,
            n if h.flags & DST_STORE != 0 || !tune::OVERFILL_MACHINES => n.min(h.size as u32),
            _ => h.size as u32,
        }
    }

    fn inserter_pick(&mut self, i: usize, at: u64) {
        let h = self.inserters.hot[i];
        let from = EntityId(h.src[0]);
        let for_lab = h.flags & DST_LANE == 0 && matches!(self.ents.locate(EntityId(h.dst)), Some((Class::Lab, _)));
        let source = if h.dst == NOTHING { None } else { self.port_source(from, for_lab) };
        let Some(inv) = source else { return self.inserter_working(i, false) };
        let mut refused: Option<(ItemId, QualityId)> = None;
        let mut found = None;
        for s in self.inv.slots(inv) {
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
            let got = self.inv.remove(&mut self.ents, inv, n, None, |s| s.holds(item, q));
            let h = &mut self.inserters.hot[i];
            (h.item, h.quality, h.count) = (item, q, got.count as u8);
            return self.inserter_swing(i, ToDrop, at);
        }
        self.inserter_working(i, false);
        self.sleep_link(h.id, 0, inv, WaitKind::InvAdd);
        if refused.is_some() {
            self.inserter_wait_target(&h);
        }
    }

    /// The target may come to want something it does not want now.
    fn inserter_wait_target(&mut self, h: &Hot) {
        if h.flags & DST_LANE == 0 {
            if let Some(inv) = self.port_room(EntityId(h.dst)) {
                self.sleep_link(h.id, 1, inv, WaitKind::InvRemove);
            }
        }
    }

    fn inserter_pick_lane(&mut self, i: usize, at: u64) {
        let h = self.inserters.hot[i];
        if h.dst == NOTHING {
            return self.inserter_working(i, false);
        }
        if h.count == 0 && h.flags & DST_LANE == 0 && !self.port_wants_any(EntityId(h.dst)) {
            self.inserter_working(i, false);
            return self.inserter_wait_target(&h);
        }
        let first = (h.flags & RIGHT_FIRST != 0) as usize;
        let lanes = [first, 1 - first].into_iter().filter(|k| h.lanes & 1 << k != 0);
        let mut goal = if h.count > 0 { self.inserter_goal(&h, h.item, h.quality) } else { 0 };
        let mut full = h.count > 0 && h.count as u32 >= goal;
        let mut found = None;
        // Rearmost item seen in each lane's window.
        let mut last = [None; 2];
        let net = &self.belts[h.surface.idx()].net;
        if !full {
            'look: for k in lanes.clone() {
                let l = net.locate(LineId(h.src[k]), h.src_at[k] as i32);
                let (lo, hi) = window(net, l);
                for it in net.items(l.seg, lo, hi) {
                    let st = stack_of(it.payload);
                    let ok = if h.count > 0 {
                        (st.item, st.quality) == (h.item, h.quality) && h.count as u32 + st.count <= goal
                    } else {
                        goal = self.inserter_goal(&h, st.item, st.quality);
                        goal > 0
                    };
                    if ok {
                        found = Some((l.seg, it.index, st));
                        break 'look;
                    }
                    last[k] = Some(it.pos);
                }
            }
        }
        let mut deadline = h.job.end;
        if let Some((seg, index, st)) = found {
            self.belts[h.surface.idx()].net.take(seg, index);
            deadline = self.now + tune::FILL_WAIT;
            let h = &mut self.inserters.hot[i];
            (h.item, h.quality) = (st.item, st.quality);
            h.count = (h.count as u32 + st.count).min(255) as u8;
            h.job.end = deadline;
            full = h.count as u32 >= goal;
        } else if h.count > 0 {
            full |= self.now >= deadline;
        }
        if full {
            return self.inserter_swing(i, ToDrop, at);
        }

        if found.is_some() {
            // The next one may be within reach already; one item per tick.
            return self.inserter_look_in(i, 1);
        }
        let mut soonest = if self.inserters.hot[i].count > 0 { deadline.saturating_sub(self.now) as u32 } else { u32::MAX };
        if soonest == u32::MAX {
            self.inserter_working(i, false);
        }
        let mut waits = self.inserters.hot[i].waits;
        let net = &mut self.belts[h.surface.idx()].net;
        for k in lanes {
            let l = net.locate(LineId(h.src[k]), h.src_at[k] as i32);
            match watch(net, l, last[k]) {
                Watch::In(t) => soonest = soonest.min(t),
                Watch::On(what) if waits & 1 << k == 0 => {
                    if net.wait(l.seg, what, token::new(h.id, k)) {
                        waits |= 1 << k;
                    } else {
                        soonest = soonest.min(1);
                    }
                }
                Watch::On(_) => {}
            }
        }
        self.inserters.hot[i].waits = waits;
        if soonest != u32::MAX {
            self.inserter_look_in(i, soonest);
        }
        if last != [None; 2] {
            self.inserter_wait_target(&h);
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
        let (item, quality) = (h.item, h.quality);
        if h.flags & DST_LANE != 0 {
            let n = h.count.min(self.inserters.cold[i].belt_stack);
            let net = &mut self.belts[h.surface.idx()].net;
            let l = net.locate(LineId(h.dst), h.dst_at as i32);
            let left = if net.try_insert(l.seg, l.pos, Payload::new(item, quality, n)) { h.count - n } else { h.count };
            self.inserters.hot[i].count = left;
            if left == 0 {
                return self.inserter_swing(i, ToPickup, at);
            }
            self.inserter_working(i, false);
            if h.waits & DROP_BIT == 0 {
                let net = &mut self.belts[h.surface.idx()].net;
                if net.wait(l.seg, tp_belt::WaitKind::Space { pos: l.pos }, token::new(h.id, token::DROP)) {
                    self.inserters.hot[i].waits |= DROP_BIT;
                } else {
                    self.inserter_look_in(i, 1);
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

    /// Put a hand and a pose in place before the first tick. `hand` is the
    /// hand's position relative to the base.
    pub(crate) fn inserter_restore(&mut self, i: usize, held: ItemStack, hand: Option<Pos>) {
        let c = self.inserters.cold[i];
        let h = &mut self.inserters.hot[i];
        (h.item, h.quality, h.count) = (held.item, held.quality, held.count.min(255) as u8);
        let loaded = h.count > 0;
        let (from, to) = if loaded { (c.pickup, c.drop) } else { (c.drop, c.pickup) };
        let goal = if loaded { ToDrop } else { ToPickup };
        // How far along the swing the hand is, by angle or else by length.
        let done = hand.map_or(1.0, |p| {
            let ((ra, la), (rb, lb), (r, l)) = (polar(from), polar(to), polar(p));
            let whole = turn(ra, rb);
            let part = |d: i32, w: i32| (d as f64 / w as f64).clamp(0.0, 1.0);
            match whole {
                0 if la == lb => 1.0,
                0 => part(l as i32 - la as i32, lb as i32 - la as i32),
                // The way still to go is unambiguous even for a half turn.
                w => 1.0 - part(turn(r, rb).abs(), w.abs()),
            }
        });
        let left = f2i((1.0 - done) * h.swing as f64 * CLOCK_ONE as f64 + 0.5) as u64;
        if left == 0 {
            h.state = goal as u8 + 1;
            return;
        }
        h.state = goal as u8;
        let now = self.clocks.value(h.job.clock);
        let end = now + left;
        h.job = Job { start: end.wrapping_sub(h.swing as u64 * CLOCK_ONE), end, clock: h.job.clock };
        let (id, job) = (h.id, h.job);
        self.inserter_working(i, true);
        self.wait_for(id, &job);
    }

    // --- views -----------------------------------------------------------------

    pub fn arm(&self, id: EntityId) -> Option<ArmPose> {
        self.inserter_row(id).map(|i| self.arm_pose(i))
    }
    /// State and hand only, without working out the pose. An arm that stands
    /// keeps its pose until one of these changes or it is turned.
    #[inline]
    pub fn arm_brief(&self, id: EntityId) -> Option<(ArmState, ItemStack)> {
        let h = &self.inserters.hot[self.inserter_row(id)?];
        let item = if h.count > 0 { h.item } else { ItemId::NONE };
        let state = [ToPickup, AtPickup, ToDrop, AtDrop][h.state as usize & 3];
        Some((state, ItemStack { item, quality: h.quality, count: h.count as u32 }))
    }
    pub(crate) fn arm_pose(&self, i: usize) -> ArmPose {
        let (h, c) = (&self.inserters.hot[i], &self.inserters.cold[i]);
        let state = [ToPickup, AtPickup, ToDrop, AtDrop][h.state as usize & 3];
        let ((ra, la), (rb, lb)) = (polar(c.pickup), polar(c.drop));
        let gone = match state {
            AtPickup => 0,
            AtDrop => 65536,
            ToDrop => h.job.progress(self.clocks.value(h.job.clock)) as i64,
            ToPickup => 65536 - h.job.progress(self.clocks.value(h.job.clock)) as i64,
        };
        let mix = |d: i64| (d * gone) >> 16;
        ArmPose {
            rotation: ra.wrapping_add(mix(turn(ra, rb) as i64) as u16),
            extension: (la as i64 + mix(lb as i64 - la as i64)) as u16,
            held: ItemStack { item: if h.count > 0 { h.item } else { ItemId::NONE }, quality: h.quality, count: h.count as u32 },
            state,
        }
    }
    /// Ticks one swing takes at full power, and the most it carries.
    pub fn arm_numbers(&self, id: EntityId) -> Option<(u32, u32)> {
        self.inserter_row(id).map(|i| (self.inserters.hot[i].swing as u32, self.inserters.hot[i].size as u32))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn angles_are_exact_on_the_axes_and_close_elsewhere() {
        let at = |x, y| polar(Pos::new(x, y));
        assert_eq!([at(0, -256), at(256, 0), at(0, 256), at(-300, 0)], [(0, 256), (16384, 256), (32768, 256), (49152, 300)]);
        assert_eq!(at(256, -256).0, 8192);
        assert_eq!(at(-256, 256).0, 40960);
        for a in 0..360 {
            let r = a as f64 * std::f64::consts::PI / 180.0;
            let p = Pos::new((r.sin() * 1e6) as i32, (-r.cos() * 1e6) as i32);
            let want = (a * 65536 + 180) / 360;
            assert!((polar(p).0.wrapping_sub(want as u16) as i16).abs() <= 1, "{a}");
        }
    }

    #[test]
    fn whole_quotients_do_not_round_up() {
        assert_eq!([ticks(0.5, 0.05), ticks(0.5, 0.04), ticks(0.5, 0.1), ticks(0.0, 1.0)], [10, 13, 5, 0]);
    }
}
