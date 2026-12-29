//! Logistic networks in the world (DESIGN section 19): roboports, logistic
//! chests, and the glue between `tp_logi` and inventories, timers and power.
//!
//! **A chest's contents reach its network by the ordinary waiter lists.** A
//! logistic chest sleeps on its own inventory, on both lists. Whatever changes
//! it puts the chest on the wake queue like any arm waiting there, and the
//! chest then reports the items that differ from what the network knows, once
//! however often it was touched. Other inventories do not pay for this, not even
//! with a test. All of it happens before the robot stage, which thus finds every
//! chest reported truthfully.
//!
//! **Timers.** Robots share the wheel and the clock queues with entities. Their
//! events carry [`ROBOT`] for an entity and the crate's token.
//!
//! **Effects** of one stage are applied in two passes: first everything robots
//! took and put, in the order of the crate, then what may add or remove
//! entities. The crate had finished with all of them before the first is
//! applied, so removing a chest must not come before what was taken from it.

use crate::action::*;
use crate::construct::Sites;
use crate::entity::{Class, EntityInfo, WaitKey, WaitKind};
use crate::inventory::{sleep_on, InvId, Slot};
use crate::job::{ClockId, Job};
use crate::proto::*;
use crate::snap::Snap;
use crate::world::{World, EDGE};
use std::collections::BTreeSet;
use tp_base::*;
use tp_logi::*;

ids!(PortId, PointId, JobId, RobotSpecId, PortSpecId, Key);
foreign!(Logi);

/// Stands for "a robot" in timer events; no entity has this id.
pub(crate) const ROBOT: EntityId = EntityId(u32::MAX - 1);
/// In the tag of a point: it is the trash of the chest named by the rest.
const TRASH: u32 = 1 << 31;
const NIL: u32 = u32::MAX;
/// No upper limit in a request.
pub const NO_MAX: u32 = u32::MAX;
/// A request multiplier of one.
pub const TIMES_ONE: u32 = 1 << 16;

state_struct! {
    /// One line of a request section.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct RequestFilter {
        pub item: ItemId,
        pub quality: QualityId,
        pub min: u32,
        /// More than this goes to the trash; [`NO_MAX`] for no limit.
        pub max: u32,
    }
}
state_struct! {
    #[derive(Clone, Debug, PartialEq, Eq)]
    pub struct RequestSection {
        pub active: bool,
        /// In 1/65536.
        pub multiplier: u32,
        /// Sections of a force with the same name have the same filters. Empty
        /// for a section of its own.
        pub group: String,
        pub filters: Vec<RequestFilter>,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct RequestRules {
        /// Buffer chests may serve this chest.
        pub from_buffers: bool,
        /// Never bring more than requested to fill a robot.
        pub exact: bool,
        /// What is not requested goes to the trash.
        pub trash_unrequested: bool,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    struct Want { key: Key, min: u32, max: u32 }
}

state_struct! {
    /// The network's side of a chest.
    #[derive(Clone, Debug)]
    pub(crate) struct LogiChest {
        pub id: EntityId,
        pub inv: InvId,
        pub point: PointId,
        /// `NONE` for chests without trash.
        pub trash: InvId,
        pub trash_point: PointId,
        pub sections: Vec<RequestSection>,
        pub rules: RequestRules,
        /// The active sections added up, by key.
        wants: Vec<Want>,
        /// Storage filter.
        pub filter: Key,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct RoboportRow {
        pub id: EntityId,
        pub(crate) port: PortId,
        pub(crate) clock: ClockId,
        /// Repair kits. Whoever waits to put a robot in sleeps on this too.
        pub(crate) material: InvId,
    }
}

/// Everything about robots that the world keeps.
#[derive(Default)]
pub struct Robots {
    pub(crate) logi: Logi,
    pub(crate) ports: Vec<RoboportRow>,
    pub(crate) chests: Vec<LogiChest>,
    pub(crate) sites: Sites,
    /// By item, and by roboport prototype. From the prototypes.
    kinds: Vec<(ItemId, RobotSpecId)>,
    port_specs: Vec<(EntityProtoId, PortSpecId)>,
    /// Scratch.
    seen: Vec<(Key, u32)>,
    effects: Vec<Effect>,
    /// Chunks of which this tick has told already that their plans are others.
    pub(crate) told: BTreeSet<(u16, (i32, i32))>,
}

macro_rules! saved {
    ($m:ident!($($to:tt)*)) => {
        $m!(($($to)*) logi, ports, chests, sites, kinds, port_specs)
    };
}
impl Snap for Robots {
    fn put(&self, w: &mut Writer) {
        saved!(put_columns!(self, w, Snap));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut s = Robots::default();
        saved!(get_columns!(s, r, Snap));
        Ok(s)
    }
    fn feed(&self, h: &mut Hasher64) {
        saved!(feed_columns!(self, h, Snap));
    }
}

/// A fraction in 1/65536.
fn q16(v: f64) -> u32 {
    f2i(v * 65536.0 + 0.5).clamp(0, u32::MAX as i64) as u32
}

impl Robots {
    pub(crate) fn new(p: &Prototypes) -> Robots {
        let mut s = Robots::default();
        for (i, (_, item)) in p.items.iter().enumerate() {
            s.logi.set_stack_size(ItemId(i as u16), item.stack_size.max(1));
        }
        let mut per_slot = u32::MAX;
        for (i, (_, item)) in p.items.iter().enumerate() {
            let Some(EntityData::Robot { r }) = p.entities.get(item.places.idx()).map(|e| &e.data) else { continue };
            let speed = |v: f64| f2i(v * (1u64 << 24) as f64 + 0.5).max(0) as u64;
            if speed(r.speed) == 0 || r.max_energy == 0 {
                continue;
            }
            let spec = s.logi.add_robot_spec(RobotSpec {
                kind: if r.construction { RobotKind::Construction } else { RobotKind::Logistic } as u8,
                speed: speed(r.speed),
                max_speed: speed(r.max_speed),
                slow_ratio: q16(r.slow),
                max_energy: r.max_energy,
                energy_per_tick: r.energy_per_tick,
                energy_per_tile: r.energy_per_tile,
                min_to_charge: q16(r.min_to_charge),
                max_to_charge: q16(r.max_to_charge),
                payload: r.payload,
                max_payload: r.max_payload,
            });
            s.kinds.push((ItemId(i as u16), spec));
            per_slot = per_slot.min(item.stack_size.max(1));
        }
        for (i, (_, e)) in p.entities.iter().enumerate() {
            let EntityData::Roboport { r } = &e.data else { continue };
            let spec = s.logi.add_port_spec(PortSpec {
                logistic_radius: r.logistic_radius,
                connection_radius: r.connection_radius,
                construction_radius: r.construction_radius,
                approach: r.approach,
                charge_rate: r.charge_rate.max(1),
                pads: r.pads.clone(),
                robot_slots: (r.robot_slots as u32).saturating_mul(if per_slot == u32::MAX { 1 } else { per_slot }),
            });
            s.port_specs.push((EntityProtoId(i as u16), spec));
        }
        s
    }
    pub(crate) fn spec_of(&self, item: ItemId) -> Option<RobotSpecId> {
        self.kinds.binary_search_by_key(&item, |k| k.0).ok().map(|i| self.kinds[i].1)
    }
    pub fn logi(&self) -> &Logi {
        &self.logi
    }
}

/// The stack a robot is worth: its tag names it.
pub(crate) fn robot_stack(tag: u32, count: u32) -> ItemStack {
    ItemStack { item: Key(tag).item(), quality: Key(tag).quality(), count }
}
fn stack_of(key: Key, count: u32) -> ItemStack {
    if key.is_some() { ItemStack { item: key.item(), quality: key.quality(), count } } else { ItemStack::EMPTY }
}

impl World {
    // --- the stage --------------------------------------------------------------

    pub(crate) fn stage_robots(&mut self) {
        self.robots.logi.tick(self.now, self.clocks.values());
        self.drain_robots(None);
        self.touch_network_readers(); // world-fix
        self.apply_toggles();
        // Entities that robots built or removed find their neighbours now.
        self.flush_edits();
    }

    /// A robot's timer event.
    pub(crate) fn robot_timer(&mut self, token: u32) {
        if let Some((clock, end)) = self.robots.logi.charge_end(token) {
            let clock = ClockId(clock);
            if self.clocks.value(clock) < end {
                self.times.deferred += 1;
                return self.clocks.enqueue(&Job { start: end, end, clock }, ROBOT, token);
            }
        }
        self.robots.logi.on_timer(token);
    }

    /// Carry out what the crate asked for. Call it after anything that may move
    /// a robot. `owner` gets the robots of a port that is being removed.
    pub(crate) fn drain_robots(&mut self, owner: Option<PlayerId>) {
        loop {
            let World { robots, wheel, clocks, .. } = self;
            for w in robots.logi.out.wakes.drain(..) {
                match w {
                    Wake::At { at, token } => wheel.schedule(at, ROBOT, token),
                    Wake::Clock { clock, end, token } => {
                        let job = Job { start: end, end, clock: ClockId(clock) };
                        match clocks.due(&job) {
                            Some(at) => wheel.schedule(at, ROBOT, token),
                            None => clocks.enqueue(&job, ROBOT, token),
                        }
                    }
                }
            }
            if robots.logi.out.effects.is_empty() {
                return;
            }
            let mut effects = std::mem::take(&mut robots.effects);
            std::mem::swap(&mut effects, &mut robots.logi.out.effects);
            effects.iter().for_each(|e| self.move_items(e));
            effects.iter().for_each(|e| self.apply_effect(e, owner));
            effects.clear();
            self.robots.effects = effects;
        }
    }

    /// The inventory behind a point.
    fn point_store(&self, p: PointId) -> (EntityId, InvId) {
        let tag = self.robots.logi.point_tag(p);
        let id = EntityId(tag & !TRASH);
        let c = &self.robots.chests[self.logi_chest(id).expect("points belong to chests")];
        (id, if tag & TRASH != 0 { c.trash } else { c.inv })
    }

    fn move_items(&mut self, e: &Effect) {
        match *e {
            Effect::Take { point, key, count, .. } => {
                let (id, inv) = self.point_store(point);
                let got = self.inv.remove(&mut self.ents, inv, count, None, |s| s.holds(key.item(), key.quality()));
                debug_assert_eq!(got.count, count, "the network knew what was there");
                self.trash_changed(point, id);
            }
            Effect::Put { point, key, count, .. } => {
                let (id, inv) = self.point_store(point);
                let left = self.robot_put(inv, stack_of(key, count));
                debug_assert_eq!(left, 0, "the network knew the room");
                self.trash_changed(point, id);
            }
            _ => {}
        }
    }
    /// Nothing sleeps on trash, so its chest is told outright: room there may
    /// let more go.
    fn trash_changed(&mut self, p: PointId, id: EntityId) {
        // Nor on the cargo of a silo. --- space ---
        if self.robots.logi.point_tag(p) & TRASH != 0 || self.crafter_row(id).is_some() {
            self.ents.enqueue(id);
        }
    }

    /// Like an arm's drop, but stacks past the bar are topped up as well, for
    /// the network counts stacks and does not know where they are. Returns what
    /// found no room.
    fn robot_put(&mut self, inv: InvId, st: ItemStack) -> u32 {
        let (cap, bar) = (self.inv.stack_size(st.item).max(1), self.inv.bar(inv) as usize);
        let mut left = st.count;
        let mut fill = |s: &mut Slot| {
            let n = left.min(cap.saturating_sub(s.count));
            if n > 0 {
                *s = Slot { count: s.count + n, item: st.item, quality: st.quality };
                left -= n;
            }
        };
        let slots = self.inv.slots_mut(inv);
        slots.iter_mut().filter(|s| s.count > 0 && s.holds(st.item, st.quality)).for_each(&mut fill);
        slots.iter_mut().take(bar).filter(|s| s.count == 0).for_each(&mut fill);
        if left > 0 {
            left = self.squeeze_in(inv, ItemStack { count: left, ..st });
        }
        self.inv.wake_add(&mut self.ents, inv);
        left
    }

    /// The network counts stacks as if each item filled its slots in turn. When
    /// a robot takes from two half stacks and another brings something else in
    /// the same tick, the slot it counts on is there only once the halves are
    /// put together, or lies past the bar. Then there is always room.
    #[cold]
    fn squeeze_in(&mut self, inv: InvId, st: ItemStack) -> u32 {
        let mut all = vec![];
        tally(self.inv.slots(inv), &mut all);
        let new = Key::new(st.item, st.quality);
        match all.iter_mut().find(|e| e.0 == new) {
            Some(e) => e.1 += st.count,
            None => all.push((new, st.count)),
        }
        let mut packed = vec![];
        for (key, mut n) in all {
            let cap = self.inv.stack_size(key.item()).max(1);
            while n > 0 {
                packed.push(Slot { count: n.min(cap), item: key.item(), quality: key.quality() });
                n -= n.min(cap);
            }
        }
        let slots = self.inv.slots_mut(inv);
        if packed.len() > slots.len() {
            return st.count;
        }
        slots.fill(Slot::EMPTY);
        slots[..packed.len()].copy_from_slice(&packed);
        0
    }

    fn apply_effect(&mut self, e: &Effect, owner: Option<PlayerId>) {
        match *e {
            Effect::Draw { port, .. } => {
                let id = EntityId(self.robots.logi.port_tag(port));
                if let Some(i) = self.roboport_row(id) {
                    // A store asks for what it needs when it is reckoned up.
                    if self.watch.stores.contains_key(&id) {
                        return self.store_wake(id);
                    }
                    let draw = self.roboport_draw(i);
                    self.grid.set_draw(id, draw);
                }
            }
            Effect::Lost { tag, key, count, .. } => match owner {
                Some(player) => {
                    self.give(player, robot_stack(tag, 1));
                    self.give(player, stack_of(key, count));
                }
                None => {
                    self.events.push(Event::RobotLost { robot: robot_stack(tag, 1), cargo: stack_of(key, count) })
                }
            },
            Effect::JobDone { tag, .. } => self.site_done(tag),
            Effect::Room { port } => {
                if let Some(i) = self.roboport_row(EntityId(self.robots.logi.port_tag(port))) {
                    self.inv.wake_remove(&mut self.ents, self.robots.ports[i].material);
                }
            }
            // What a site gets is used up when its job is done, in this tick.
            Effect::Delivered { .. } | Effect::Docked { .. } | Effect::Take { .. } | Effect::Put { .. } => {}
        }
    }

    // --- chests -------------------------------------------------------------------

    /// Index in `Robots::chests` of a logistic chest.
    pub(crate) fn logi_chest(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Chest, i) if self.chests[i].logi != NIL => Some(self.chests[i].logi as usize),
            (Class::Crafter, i) if self.crafter_is_silo(i) => self.silo_logi(id), // space
            _ => None,
        }
    }

    /// The network's side of a new chest; `NIL` for a plain one.
    pub(crate) fn logi_chest_insert(&mut self, id: EntityId, info: &EntityInfo, logistic: u8, inv: InvId) -> u32 {
        let mode = match logistic {
            1 => Mode::Passive,
            2 => Mode::Active,
            3 => Mode::Storage,
            4 => Mode::Buffer,
            5 => Mode::Requester,
            _ => return NIL,
        };
        let slots = self.inv.slots(inv).len() as u32;
        let mut spec = PointSpec {
            surface: info.surface,
            force: info.force,
            pos: info.pos,
            mode,
            tag: id.0,
            free_stacks: slots,
            filter: Key::NONE,
            exact: false,
            from_buffers: false,
            moving: false,
        };
        let point = self.robots.logi.add_point(spec);
        let n = self.protos.trash_slots.get(&info.proto).copied().unwrap_or(0);
        let (mut trash, mut trash_point) = (InvId::NONE, PointId::NONE);
        if n > 0 && matches!(mode, Mode::Requester | Mode::Buffer) {
            trash = self.inv.alloc(n, false);
            spec = PointSpec { mode: Mode::Active, tag: id.0 | TRASH, free_stacks: n as u32, ..spec };
            trash_point = self.robots.logi.add_point(spec);
        }
        self.robots.chests.push(LogiChest {
            id,
            inv,
            point,
            trash,
            trash_point,
            sections: vec![],
            rules: RequestRules::default(),
            wants: vec![],
            filter: Key::NONE,
        });
        // Its first wake puts it to sleep on its own inventory.
        self.ents.enqueue(id);
        self.robots.chests.len() as u32 - 1
    }

    /// The chest is being removed; its main contents are the caller's.
    pub(crate) fn logi_chest_remove(&mut self, i: usize, player: PlayerId) {
        self.logi_side_remove(self.chests[i].logi as usize, player);
    }
    /// The network's side of a chest or a silo.
    pub(crate) fn logi_side_remove(&mut self, l: usize, player: PlayerId) {
        if l == NIL as usize {
            return;
        }
        let c = self.robots.chests.swap_remove(l);
        if let Some(m) = self.robots.chests.get(l).map(|m| m.id) {
            match self.ents.locate(m) {
                Some((Class::Chest, j)) => self.chests[j].logi = l as u32,
                _ => self.silo_set_logi(m, l as u32), // space
            }
        }
        self.robots.logi.remove_point(c.point);
        if c.trash.is_some() {
            self.robots.logi.remove_point(c.trash_point);
            self.give_all(c.trash, player);
            self.inv.release(&mut self.ents, c.trash);
        }
        self.drain_robots(None);
    }

    /// Something in the chest changed.
    pub(crate) fn chest_wake(&mut self, i: usize) {
        let l = self.chests[i].logi;
        if l == NIL {
            return;
        }
        self.chest_tidy(l as usize);
        self.chest_report(l as usize);
        let (id, inv) = (self.chests[i].id, self.chests[i].inv);
        for (link, kind) in [(0, WaitKind::InvAdd), (1, WaitKind::InvRemove)] {
            sleep_on(&mut self.ents, &mut self.inv, id, link, WaitKey::new(kind, inv.0));
        }
    }

    /// Move what the chest should not hold to its trash, as far as that has
    /// room. A robot emptying the trash wakes the chest again.
    pub(crate) fn chest_tidy(&mut self, l: usize) {
        let c = &self.robots.chests[l];
        let (inv, trash) = (c.inv, c.trash);
        if trash.is_none() || !(c.rules.trash_unrequested || c.wants.iter().any(|w| w.max != NO_MAX)) {
            return;
        }
        let mut seen = std::mem::take(&mut self.robots.seen);
        tally(self.inv.slots(inv), &mut seen);
        for &(key, n) in &seen {
            let c = &self.robots.chests[l];
            let limit = match c.wants.binary_search_by_key(&key, |w| w.key) {
                Ok(i) => c.wants[i].max.max(c.wants[i].min),
                Err(_) if c.rules.trash_unrequested => 0,
                Err(_) => NO_MAX,
            };
            let over = n.saturating_sub(limit);
            if over == 0 {
                continue;
            }
            let stack = self.inv.stack_size(key.item());
            let n = self.inv.space_for(trash, key.item(), key.quality(), stack, over);
            if n > 0 {
                let st = self.inv.remove(&mut self.ents, inv, n, None, |s| s.holds(key.item(), key.quality()));
                self.inv.insert(&mut self.ents, trash, st, stack, None);
            }
        }
        self.robots.seen = seen;
    }

    pub(crate) fn chest_report(&mut self, l: usize) {
        let c = &self.robots.chests[l];
        let (inv, point, trash, trash_point) = (c.inv, c.point, c.trash, c.trash_point);
        self.report(inv, point);
        if trash.is_some() {
            self.report(trash, trash_point);
        }
    }

    /// Tell the network about each item whose count it does not know.
    fn report(&mut self, inv: InvId, p: PointId) {
        let slots = self.inv.slots(inv);
        let free = slots[..self.inv.bar(inv) as usize].iter().filter(|s| s.count == 0).count() as u32;
        let Robots { logi, seen, .. } = &mut self.robots;
        tally(slots, seen);
        for &(key, n) in seen.iter() {
            // Of a requester's contents only what it asks for matters.
            let news = match logi.known(p, key) {
                Some(have) => have != n,
                None => logi.point_mode(p) != Mode::Requester,
            };
            if news {
                logi.set_contents(p, key, n, free);
            }
        }
        loop {
            let gone = logi.held(p).find(|h| !seen.iter().any(|s| s.0 == h.0));
            let Some((key, _)) = gone else { break };
            logi.set_contents(p, key, 0, free);
        }
        if logi.free_stacks(p) != free {
            logi.set_free_stacks(p, free);
        }
    }

    // --- settings -------------------------------------------------------------------

    fn requester(&self, id: EntityId) -> Result<usize, Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let l = self.logi_chest(id).ok_or(Reject::NotSupported)?;
        let mode = self.robots.logi.point_mode(self.robots.chests[l].point);
        if matches!(mode, Mode::Requester | Mode::Buffer) { Ok(l) } else { Err(Reject::NotSupported) }
    }

    pub(crate) fn set_requests(&mut self, id: EntityId, sections: Vec<RequestSection>) -> Result<(), Reject> {
        let l = self.requester(id)?;
        let (items, qualities) = (self.protos.items.len(), self.protos.qualities.len());
        let known = |f: &RequestFilter| f.item.idx() < items && f.quality.idx() < qualities;
        if !sections.iter().flat_map(|s| &s.filters).all(known) {
            return Err(Reject::BadPrototype);
        }
        self.robots.chests[l].sections = sections;
        self.requests_changed(l);
        Ok(())
    }

    /// Give every section of the same groups the filters it has at `id`.
    fn share_groups(&mut self, id: EntityId) {
        let Some(l) = self.logi_chest(id) else { return };
        let force = self.ents.info(id).map(|i| i.force);
        let named: Vec<RequestSection> =
            self.robots.chests[l].sections.iter().filter(|s| !s.group.is_empty()).cloned().collect();
        if named.is_empty() {
            return;
        }
        for k in 0..self.robots.chests.len() {
            if k == l || self.ents.info(self.robots.chests[k].id).map(|i| i.force) != force {
                continue;
            }
            let mut news = false;
            for s in &mut self.robots.chests[k].sections {
                if let Some(from) = named.iter().find(|n| n.group == s.group && n.filters != s.filters) {
                    s.filters.clone_from(&from.filters);
                    news = true;
                }
            }
            if news {
                self.requests_changed(k);
                self.changed(self.robots.chests[k].id);
            }
        }
    }

    fn requests_changed(&mut self, l: usize) {
        let c = &mut self.robots.chests[l];
        let mut wants: Vec<Want> = vec![];
        for s in c.sections.iter().filter(|s| s.active) {
            let times = |n: u32| (n as u64 * s.multiplier as u64).div_ceil(65536).min(NO_MAX as u64 - 1) as u32;
            for f in &s.filters {
                let key = Key::new(f.item, f.quality);
                let max = if f.max == NO_MAX { NO_MAX } else { times(f.max) };
                match wants.iter_mut().find(|w| w.key == key) {
                    Some(w) => {
                        w.min = w.min.saturating_add(times(f.min));
                        w.max = w.max.saturating_add(max);
                    }
                    None => wants.push(Want { key, min: times(f.min), max }),
                }
            }
        }
        wants.sort_unstable_by_key(|w| w.key);
        let mins: Vec<(Key, u32)> = wants.iter().filter(|w| w.min > 0).map(|w| (w.key, w.min)).collect();
        c.wants = wants;
        let (id, point) = (c.id, c.point);
        self.robots.logi.set_requests(point, &mins);
        // It may hold some already, or too much.
        self.ents.enqueue(id);
        self.drain_robots(None);
    }

    pub(crate) fn set_request_rules(&mut self, id: EntityId, rules: RequestRules) -> Result<(), Reject> {
        let l = self.requester(id)?;
        self.robots.chests[l].rules = rules;
        self.robots.logi.set_request_rules(self.robots.chests[l].point, rules.exact, rules.from_buffers);
        self.ents.enqueue(id);
        self.drain_robots(None);
        Ok(())
    }

    /// `quality` `NONE` accepts every quality, `item` `NONE` everything.
    pub(crate) fn set_storage_filter(&mut self, id: EntityId, item: ItemId, quality: QualityId) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let l = self.logi_chest(id).ok_or(Reject::NotSupported)?;
        let point = self.robots.chests[l].point;
        if self.robots.logi.point_mode(point) != Mode::Storage {
            return Err(Reject::NotSupported);
        }
        let unknown = |i: usize, n: usize, none: bool| !none && i >= n;
        if unknown(item.idx(), self.protos.items.len(), item.is_none())
            || unknown(quality.idx(), self.protos.qualities.len(), quality.is_none())
        {
            return Err(Reject::BadPrototype);
        }
        let key = match (item.is_none(), quality.is_none()) {
            (true, _) => Key::NONE,
            (_, true) => Key::any_quality(item),
            _ => Key::new(item, quality),
        };
        self.robots.chests[l].filter = key;
        self.robots.logi.set_filter(point, key);
        self.drain_robots(None);
        Ok(())
    }

    /// The robot actions of `World::apply`.
    pub(crate) fn apply_robots(&mut self, kind: ActionKind) -> Result<(), Reject> {
        match kind {
            ActionKind::SetRequests { entity, sections } => {
                self.set_requests(entity, sections)?;
                self.share_groups(entity);
                self.changed(entity);
            }
            ActionKind::SetRequestRules { entity, rules } => {
                self.set_request_rules(entity, rules)?;
                self.changed(entity);
            }
            ActionKind::SetStorageFilter { entity, item, quality } => {
                self.set_storage_filter(entity, item, quality)?;
                self.changed(entity);
            }
            ActionKind::PlaceGhost { surface, proto, pos, dir, quality, force } => {
                let info = EntityInfo { pos, proto, surface, dir, quality, force };
                let ghost = self.place_ghost(info)?;
                let dir = self.robots.sites.ghosts[&ghost].info.dir;
                self.events.push(Event::GhostPlaced { ghost, surface, proto, pos, dir, quality });
            }
            ActionKind::CancelGhost { ghost } => self.cancel_ghost(ghost)?,
            ActionKind::MarkDeconstruct { entity, on } => self.mark_deconstruct(entity, on)?,
            _ => return Err(Reject::NotSupported),
        }
        Ok(())
    }

    // --- roboports --------------------------------------------------------------------

    pub(crate) fn roboport_row(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Roboport, i) => Some(i),
            _ => None,
        }
    }

    pub(crate) fn roboport_insert(&mut self, id: EntityId, info: &EntityInfo, r: &RoboportProto) {
        let specs = &self.robots.port_specs;
        let k = specs.binary_search_by_key(&info.proto, |s| s.0).expect("a spec for every roboport");
        let (spec, clock) = (specs[k].1, ClockId::FROZEN);
        // It joins a network when it gets a clock that runs, or its store does.
        let port = self.robots.logi.add_port(info.surface, info.force, info.pos, spec, clock.0, false, id.0);
        let material = self.inv.alloc(r.material_slots, false);
        self.robots.ports.push(RoboportRow { id, port, clock, material });
        if self.store_insert(id) {
            self.robots.logi.set_port_clock(port, ClockId::WORLD.0, 0);
            self.robots.logi.set_port_active(port, true, 0);
        }
        self.drain_robots(None);
    }

    pub(crate) fn roboport_remove(&mut self, i: usize, player: PlayerId) {
        let row = self.robots.ports[i];
        let clock = if self.watch.stores.contains_key(&row.id) { ClockId::WORLD } else { row.clock };
        self.store_remove(row.id);
        self.robots.logi.remove_port(row.port, self.clocks.value(clock));
        self.drain_robots(Some(player));
        self.give_all(row.material, player);
        self.inv.release(&mut self.ents, row.material);
        self.robots.ports.swap_remove(i);
        if let Some(m) = self.robots.ports.get(i) {
            self.ents.moved(m.id, i as u32);
        }
    }

    /// The roboport is on another clock. On the frozen one it has no power at
    /// all and leaves its network, for a robot charging there would never be
    /// done. In a brownout or blackout it stays and is slow.
    pub(crate) fn roboport_shift(&mut self, i: usize, clock: ClockId, delta: i64) {
        let row = &mut self.robots.ports[i];
        let old = std::mem::replace(&mut row.clock, clock);
        let (id, port) = (row.id, row.port);
        // With a store of its own it does not follow the grid's clock.
        if self.watch.stores.contains_key(&id) {
            return self.store_wake(id);
        }
        let logi = &mut self.robots.logi;
        if clock == ClockId::FROZEN {
            logi.set_port_active(port, false, self.clocks.value(old));
            logi.set_port_clock(port, clock.0, 0);
        } else {
            logi.set_port_clock(port, clock.0, delta);
            logi.set_port_active(port, true, 0);
        }
        self.drain_robots(None);
    }

    /// The energy store of a roboport ran out, or is back in business.
    pub(crate) fn roboport_active(&mut self, i: usize, on: bool) {
        let port = self.robots.ports[i].port;
        self.robots.logi.set_port_active(port, on, self.clocks.value(ClockId::WORLD));
        self.drain_robots(None);
    }

    pub(crate) fn roboport_draw(&self, i: usize) -> u64 {
        let used = self.roboport_use(i);
        self.store_draw(self.robots.ports[i].id, used).unwrap_or(used)
    }
    /// What it and the robots charging there use up.
    pub(crate) fn roboport_use(&self, i: usize) -> u64 {
        let row = &self.robots.ports[i];
        let info = self.ents.info(row.id).expect("a roboport");
        let idle = match &self.protos.entities[info.proto.idx()].data {
            EntityData::Roboport { r } => r.usage,
            _ => 0,
        };
        idle + self.robots.logi.port_draw(row.port)
    }

    /// Put robots into a roboport. Returns how many there was room for.
    pub(crate) fn put_robots(&mut self, id: EntityId, st: ItemStack, energy: u64) -> Result<u32, Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let port = self.robots.ports[self.roboport_row(id).ok_or(Reject::NotSupported)?].port;
        self.protos.qualities.get(st.quality.idx()).ok_or(Reject::BadPrototype)?;
        let Some(spec) = self.robots.spec_of(st.item) else { return Ok(0) };
        let tag = Key::new(st.item, st.quality).0;
        let n = (0..st.count).take_while(|_| self.robots.logi.add_robot(port, spec, tag, energy).is_some()).count();
        self.drain_robots(None);
        Ok(n as u32)
    }

    /// Lets go of a robot out of the hand, anywhere and over anything: it joins the network it is in and docks, or stays in the air
    /// where there is none. False if this builds something else.
    pub(crate) fn release_robot(&mut self, info: &EntityInfo) -> Result<bool, Reject> {
        if !matches!(self.protos.entities.get(info.proto.idx()).map(|p| &p.data), Some(EntityData::Robot { .. })) {
            return Ok(false);
        }
        self.surfaces.get(info.surface.idx()).ok_or(Reject::NoSuchSurface)?;
        self.protos.qualities.get(info.quality.idx()).ok_or(Reject::BadPrototype)?;
        if info.pos.x.unsigned_abs() > EDGE || info.pos.y.unsigned_abs() > EDGE {
            return Err(Reject::Blocked);
        }
        let (item, spec) = *self.robots.kinds.iter().find(|k| self.protos.items[k.0.idx()].places == info.proto).ok_or(Reject::BadPrototype)?;
        self.robots.logi.add_flying_robot(info.surface, info.force, info.pos, spec, Key::new(item, info.quality).0, u64::MAX, None);
        self.drain_robots(None);
        Ok(true)
    }

    // What arms see; `port.rs` calls these.

    pub(crate) fn roboport_kits(&self, i: usize, item: ItemId, q: QualityId, most: u32) -> Option<(InvId, u32, u32)> {
        let row = &self.robots.ports[i];
        let EntityData::Roboport { r } = &self.protos.entities[self.ents.info(row.id)?.proto.idx()].data else { return None };
        r.kits.contains(&item).then(|| {
            let stack = self.inv.stack_size(item);
            (row.material, self.inv.space_for(row.material, item, q, stack, most), stack)
        })
    }
    /// VERIFY: arms fill a roboport to the brim.
    pub(crate) fn robot_room(&self, id: EntityId, item: ItemId) -> u32 {
        match self.roboport_row(id) {
            Some(i) if self.robots.spec_of(item).is_some() => self.robots.logi.room_to_dock_at(self.robots.ports[i].port),
            _ => 0,
        }
    }
    pub(crate) fn roboport_wants_any(&self, i: usize) -> bool {
        let row = &self.robots.ports[i];
        self.robots.logi.room_to_dock_at(row.port) > 0 || self.inv.slots(row.material).iter().any(|s| s.count == 0 || s.count < self.inv.stack_size(s.item))
    }

    /// Take up to `count` docked robots of the first kind that fits; from a place of [`crate::robot_view::RoboportView`] those of
    /// the quality that lies there.
    pub(crate) fn take_robots(&mut self, id: EntityId, slot: u16, item: ItemId, count: u32) -> Result<ItemStack, Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let port = self.robots.ports[self.roboport_row(id).ok_or(Reject::NotSupported)?].port;
        let there = if slot == ANY_SLOT { None } else { self.roboport_view(id).and_then(|v| v.robots.get(slot as usize).copied()) };
        // The place may have changed since the player looked.
        let quality = there.filter(|s| s.count > 0 && (item.is_none() || s.item == item)).map(|s| (s.item, s.quality));
        let mut out = ItemStack::EMPTY;
        let logi = &mut self.robots.logi;
        while out.count < count {
            let next = [RobotKind::Logistic, RobotKind::Construction].into_iter().find_map(|k| {
                logi.docked_robots(port, k).find_map(|r| {
                    let st = robot_stack(logi.robot(r)?.tag, 1);
                    let same = |k: (ItemId, QualityId)| (st.item, st.quality) == k;
                    let ok = if out.count > 0 { same((out.item, out.quality)) } else { quality.map_or(item.is_none() || st.item == item, same) };
                    ok.then_some((r, st))
                })
            });
            let Some((r, st)) = next else { break };
            logi.remove_robot(r);
            out = ItemStack { count: out.count + 1, ..st };
        }
        self.drain_robots(None);
        Ok(out)
    }

    /// A force's research changed.
    pub(crate) fn robot_bonuses(&mut self, f: ForceId) {
        let b = self.bonuses(f);
        let speed = (b.robot_speed.max(0) as u64 * 65536 / BP as u64).min(u32::MAX as u64 / 2) as u32;
        let bonus = Bonus { speed, payload: b.robot_cargo };
        self.robots.logi.set_bonus(f, bonus);
        self.drain_robots(None);
    }
}

/// Totals per item, in order of first appearance.
fn tally(slots: &[Slot], out: &mut Vec<(Key, u32)>) {
    out.clear();
    for s in slots.iter().filter(|s| s.count > 0) {
        let key = Key::new(s.item, s.quality);
        // Mostly the same as the slot before.
        match out.iter_mut().rev().find(|e| e.0 == key) {
            Some(e) => e.1 += s.count,
            None => out.push((key, s.count)),
        }
    }
}
