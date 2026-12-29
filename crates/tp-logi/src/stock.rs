//! Points and what they hold, want, owe and expect.

use crate::near::Item;
use crate::*;

#[derive(Clone, Copy, Debug)]
pub struct PointSpec {
    pub surface: SurfaceId,
    pub force: ForceId,
    pub pos: Pos,
    pub mode: Mode,
    pub tag: u32,
    /// Empty stacks, or [`UNLIMITED`].
    pub free_stacks: u32,
    /// Storage filter: an exact key, [`Key::any_quality`], or `NONE`.
    pub filter: Key,
    pub exact: bool,
    pub from_buffers: bool,
    /// Follows a player or vehicle: robots correct their course to it.
    pub moving: bool,
}

/// A request section. Several filters for one item add up.
#[derive(Clone, Copy, Debug)]
pub struct Section<'a> {
    pub active: bool,
    /// In 1/65536.
    pub multiplier: u32,
    /// Item and minimum count.
    pub filters: &'a [(Key, u32)],
}

/// Sums the active sections into one request per item, for
/// [`Logi::set_requests`]. Scaled counts round up.
pub fn compile_sections(sections: &[Section<'_>]) -> Vec<(Key, u32)> {
    let mut v: Vec<(Key, u32)> = vec![];
    for s in sections.iter().filter(|s| s.active) {
        for &(k, n) in s.filters {
            let n = ((n as u64 * s.multiplier as u64).div_ceil(65536)).min(u32::MAX as u64) as u32;
            match v.iter_mut().find(|e| e.0 == k) {
                Some(e) => e.1 = e.1.saturating_add(n),
                None => v.push((k, n)),
            }
        }
    }
    v.sort_unstable();
    v
}

/// Set in the turn of an order that is served after all without it.
const AFTER_ALL: u64 = 1 << 62;

impl Logi {
    pub fn add_point(&mut self, s: PointSpec) -> PointId {
        self.need_force(s.force);
        let p = Point {
            alive: true,
            mode: s.mode as u8,
            exact: s.exact,
            from_buffers: s.from_buffers,
            moving: s.moving,
            surface: s.surface.0,
            force: s.force.0,
            pos: s.pos,
            tag: s.tag,
            net: NIL,
            free: s.free_stacks,
            filter: s.filter,
            head: NIL,
            reserved: 0,
            open: 0,
            node: NIL,
        };
        let id = alloc(&mut self.points, &mut self.free_points, p);
        self.point_grid.insert(id, network::grid_key(s.surface.0, s.pos));
        let net = self.net_at(s.surface.0, s.force.0, s.pos);
        self.attach_point(id, net);
        PointId(id)
    }

    /// The chest is gone, with everything in it. Robots on their way here bring
    /// their cargo to storage; those on their way to pick up here turn around.
    pub fn remove_point(&mut self, id: PointId) {
        let p = id.0;
        self.attach_point(p, NIL);
        self.drop_tasks_of(p);
        while self.points[p as usize].head != NIL {
            let s = self.points[p as usize].head;
            let slot = &mut self.slots[s as usize];
            debug_assert!(slot.out == 0 && slot.inc == 0);
            slot.point = NIL;
            self.points[p as usize].head = slot.next;
            self.free_slots.push(s);
        }
        self.points[p as usize].alive = false;
        self.point_grid.remove(p);
        self.free_points.push(p);
    }

    /// Cancels every task that takes from or brings to point `p`.
    pub(crate) fn drop_tasks_of(&mut self, p: u32) {
        let slots = self.slots_of(p).filter(|&s| self.slots[s as usize].out + self.slots[s as usize].inc > 0).count();
        if slots == 0 {
            return;
        }
        let here = |l: &Logi, s: u32| s != NIL && l.slots[s as usize].point == p;
        for r in 0..self.robots.len() as u32 {
            for i in [1, 0] {
                let t = self.tasks[r as usize][i];
                if t.is_some() && (here(self, t.src) || here(self, t.dst)) {
                    self.cancel_task(r, i);
                }
            }
        }
    }

    /// The point now holds `have` of `key` and has `free_stacks` empty stacks.
    /// Report every item a supplier holds, and requested items of requesters.
    pub fn set_contents(&mut self, id: PointId, key: Key, have: u32, free_stacks: u32) {
        self.points[id.idx()].free = free_stacks;
        match self.find_slot(id.0, key) {
            None if have == 0 => self.touch_point(id.0),
            s => {
                let s = s.unwrap_or_else(|| self.need_slot(id.0, key));
                self.edit(s, false, |v| v.have = have);
                self.release_slot(s);
            }
        }
    }

    /// Requests at least `min` of `key`; zero withdraws the request.
    pub fn set_request(&mut self, id: PointId, key: Key, min: u32) {
        debug_assert!(matches!(self.mode(id.0), Mode::Requester | Mode::Buffer));
        if let Some(s) = self.find_slot(id.0, key).or_else(|| (min > 0).then(|| self.need_slot(id.0, key))) {
            self.edit(s, false, |v| v.want = min);
            self.release_slot(s);
        }
    }

    /// Replaces all requests of a point.
    pub fn set_requests(&mut self, id: PointId, requests: &[(Key, u32)]) {
        let mut s = self.points[id.idx()].head;
        while s != NIL {
            let Slot { next, key, want, .. } = self.slots[s as usize];
            if want > 0 && !requests.iter().any(|r| r.0 == key) {
                self.set_request(id, key, 0);
            }
            s = next;
        }
        requests.iter().for_each(|&(k, n)| self.set_request(id, k, n));
    }

    pub fn set_request_rules(&mut self, id: PointId, exact: bool, from_buffers: bool) {
        self.requeue_point(id.0, |p| {
            p.exact = exact;
            p.from_buffers = from_buffers;
        });
    }

    pub fn set_filter(&mut self, id: PointId, filter: Key) {
        self.requeue_point(id.0, |p| p.filter = filter);
    }

    fn requeue_point(&mut self, p: u32, f: impl FnOnce(&mut Point)) {
        let net = self.points[p as usize].net;
        self.attach_point(p, NIL);
        f(&mut self.points[p as usize]);
        self.attach_point(p, net);
    }

    /// A moving point is now at `pos`. Cheap enough for every tick.
    pub fn set_point_pos(&mut self, id: PointId, pos: Pos) {
        let p = id.0;
        let pt = self.points[id.idx()];
        debug_assert!(pt.moving);
        if pt.pos == pos {
            return;
        }
        let net = self.net_at(pt.surface, pt.force, pos);
        self.points[id.idx()].pos = pos;
        self.point_grid.insert(p, network::grid_key(pt.surface, pos));
        if net != pt.net {
            self.attach_point(p, net);
            self.drop_tasks_of(p);
        } else {
            // Supply entries are filed by position.
            self.refresh_store_node(p);
            let mut s = pt.head;
            while s != NIL {
                self.refresh_slot(s);
                s = self.slots[s as usize].next;
            }
        }
    }

    #[inline]
    pub(crate) fn mode(&self, p: u32) -> Mode {
        Mode::from_u8(self.points[p as usize].mode).expect("valid mode")
    }
    #[inline]
    pub(crate) fn stack(&self, key: Key) -> u32 {
        self.stacks.get(key.item().idx()).copied().unwrap_or(1)
    }

    pub(crate) fn slots_of(&self, p: u32) -> impl Iterator<Item = u32> + '_ {
        let some = |s: u32| (s != NIL).then_some(s);
        std::iter::successors(some(self.points[p as usize].head), move |&s| some(self.slots[s as usize].next))
    }
    pub(crate) fn find_slot(&self, p: u32, key: Key) -> Option<u32> {
        self.slots_of(p).find(|&s| self.slots[s as usize].key == key)
    }
    pub(crate) fn need_slot(&mut self, p: u32, key: Key) -> u32 {
        debug_assert!(key.is_some());
        if let Some(s) = self.find_slot(p, key) {
            return s;
        }
        let net = self.points[p as usize].net;
        let row = if net == NIL { NIL } else { self.need_row(net, key) };
        let slot = Slot {
            point: p,
            key,
            next: self.points[p as usize].head,
            have: 0,
            out: 0,
            inc: 0,
            want: 0,
            seq: 0,
            row,
            supply_node: NIL,
            has_node: NIL,
            heap: NIL,
            at: 0,
            counted: [0; 2],
        };
        let s = alloc(&mut self.slots, &mut self.free_slots, slot);
        self.points[p as usize].head = s;
        s
    }
    /// Frees the slot if nothing is known about its item any more.
    pub(crate) fn release_slot(&mut self, s: u32) {
        let v = self.slots[s as usize];
        if v.have | v.out | v.inc | v.want != 0 {
            return;
        }
        debug_assert!(v.supply_node == NIL && v.has_node == NIL && v.heap == NIL && v.seq == 0);
        let p = v.point;
        if self.points[p as usize].head == s {
            self.points[p as usize].head = v.next;
        } else {
            let before = self.slots_of(p).find(|&q| self.slots[q as usize].next == s).expect("slot is linked");
            self.slots[before as usize].next = v.next;
        }
        self.slots[s as usize].point = NIL;
        self.free_slots.push(s);
    }

    /// Items of a kind that still fit, given what the slot holds and expects.
    fn room_for(&self, p: u32, key: Key, held: u32) -> u32 {
        let p = &self.points[p as usize];
        // Overcommitted: someone filled the stacks that robots had reserved.
        let Some(free) = p.free.checked_sub(p.reserved) else { return 0 };
        self.fits(p.free, free, key, held)
    }
    fn fits(&self, limit: u32, free: u32, key: Key, held: u32) -> u32 {
        if limit == UNLIMITED {
            return u32::MAX;
        }
        let stack = self.stack(key) as u64;
        let partial = (stack - held as u64 % stack) % stack;
        (partial + free as u64 * stack).min(u32::MAX as u64) as u32
    }
    /// What physically fits in the slot now, whoever reserved it.
    pub(crate) fn space_of_slot(&self, s: u32) -> u32 {
        let v = &self.slots[s as usize];
        let free = self.points[v.point as usize].free;
        self.fits(free, free, v.key, v.have)
    }
    pub(crate) fn room(&self, p: u32, key: Key) -> u32 {
        let held = self.find_slot(p, key).map_or(0, |s| self.slots[s as usize].have + self.slots[s as usize].inc);
        self.room_for(p, key, held)
    }
    pub(crate) fn room_of_slot(&self, s: u32) -> u32 {
        let v = &self.slots[s as usize];
        self.room_for(v.point, v.key, v.have + v.inc)
    }

    /// Changes a slot's numbers and the stacks they reserve, and acts on it.
    /// `moved`: a robot did it, so empty stacks change too.
    pub(crate) fn edit(&mut self, s: u32, moved: bool, f: impl FnOnce(&mut Slot)) {
        let old = self.slots[s as usize];
        let stack = self.stack(old.key);
        f(&mut self.slots[s as usize]);
        let new = self.slots[s as usize];
        let stacks = |n: u32| n.div_ceil(stack);
        let extra = |v: &Slot| stacks(v.have + v.inc) - stacks(v.have);
        let p = &mut self.points[old.point as usize];
        p.reserved = p.reserved + extra(&new) - extra(&old);
        if moved && p.free != UNLIMITED {
            p.free = (p.free + stacks(old.have)).saturating_sub(stacks(new.have));
        }
        self.refresh_slot(s);
        self.touch_point(old.point);
    }
    pub(crate) fn touch_point(&mut self, p: u32) {
        let pt = &mut self.points[p as usize];
        let open = pt.free.cmp(&pt.reserved) as i8;
        let crossed = open != pt.open;
        pt.open = open;
        self.refresh_store_node(p);
        if crossed {
            let mut s = self.points[p as usize].head;
            while s != NIL {
                self.refresh_slot(s);
                s = self.slots[s as usize].next;
            }
        }
    }

    /// Files a point under a network, or none, and everything that follows.
    /// Orders keep their age.
    pub(crate) fn attach_point(&mut self, p: u32, net: u32) {
        let mut s = self.points[p as usize].head;
        if self.points[p as usize].net != NIL {
            self.points[p as usize].net = NIL;
            while s != NIL {
                self.refresh_slot(s);
                s = self.slots[s as usize].next;
            }
            self.refresh_store_node(p);
        }
        if net == NIL {
            return;
        }
        s = self.points[p as usize].head;
        while s != NIL {
            self.slots[s as usize].row = self.need_row(net, self.slots[s as usize].key);
            s = self.slots[s as usize].next;
        }
        let pt = &mut self.points[p as usize];
        pt.net = net;
        pt.open = pt.free.cmp(&pt.reserved) as i8;
        self.refresh_store_node(p);
        s = self.points[p as usize].head;
        while s != NIL {
            self.refresh_slot(s);
            s = self.slots[s as usize].next;
        }
    }

    /// Moves an index entry to where it belongs. Returns the new node and
    /// whether its list was empty before.
    pub(crate) fn file(&mut self, node: u32, want: Option<(u32, Item)>) -> (u32, bool) {
        match want {
            Some((list, item)) if node != NIL && self.near.is_at(node, list, item) => (node, false),
            _ => {
                if node != NIL {
                    self.near.remove(node);
                }
                let Some((list, item)) = want else { return (NIL, false) };
                let first = self.near.len(list) == 0;
                (self.near.insert(list, item), first)
            }
        }
    }

    /// Storage points that accept items they do not hold yet.
    pub(crate) fn refresh_store_node(&mut self, p: u32) {
        let pt = self.points[p as usize];
        if pt.mode != Mode::Storage as u8 {
            return;
        }
        let exact = pt.filter.is_some() && pt.filter.quality() != Key::any_quality(ItemId(0)).quality();
        let accepts = pt.net != NIL && if exact { self.room(p, pt.filter) > 0 } else { pt.free > pt.reserved };
        let list = accepts.then(|| {
            if pt.filter.is_some() {
                let row = self.need_row(pt.net, pt.filter);
                self.rows[row as usize].lists + FILTER
            } else {
                self.nets[pt.net as usize].lists + ANY_STORE
            }
        });
        let (node, first) = self.file(pt.node, list.map(|l| (l, Item { owner: p, tie: p, pos: pt.pos, reach: 0 })));
        self.points[p as usize].node = node;
        if first {
            let row = exact.then(|| self.need_row(pt.net, pt.filter));
            self.store_opened(pt.net, row);
        }
    }

    /// Brings everything derived from a slot up to date.
    pub(crate) fn refresh_slot(&mut self, s: u32) {
        let v = self.slots[s as usize];
        let pt = self.points[v.point as usize];
        let mode = self.mode(v.point);
        let requests = matches!(mode, Mode::Requester | Mode::Buffer);
        let avail = if mode != Mode::Requester { v.have.saturating_sub(v.out) } else { 0 };
        let need = if requests { v.want.saturating_sub(v.have + v.inc) } else { 0 };
        let joined = pt.net != NIL;

        if v.row != NIL {
            let count = if joined { [avail, need] } else { [0; 2] };
            let row = &mut self.rows[v.row as usize];
            if count[0] != v.counted[0] && !self.news.contains(&row.net) {
                self.news.push(row.net);
            }
            row.supply = row.supply + count[0] as u64 - v.counted[0] as u64;
            row.demand = row.demand + count[1] as u64 - v.counted[1] as u64;
            self.slots[s as usize].counted = count;
        }

        // Its order. Age survives anything but the need going away.
        let exists = need > 0 || (mode == Mode::Active && avail > 0);
        if exists && v.seq == 0 {
            self.slots[s as usize].seq = self.new_turn(mode);
        } else if !exists {
            if v.heap != NIL {
                self.unqueue(s);
            }
            self.slots[s as usize].seq = 0;
        }

        // What it supplies, and whether it takes more of the same.
        let supplies = joined && avail > 0;
        let item = Item { owner: s, tie: v.point, pos: pt.pos, reach: 0 };
        let list = supplies.then(|| (self.rows[v.row as usize].lists + mode as u32, item));
        let (node, first) = self.file(v.supply_node, list);
        self.slots[s as usize].supply_node = node;
        if first {
            self.supply_appeared(v.row);
        }
        if mode == Mode::Storage && !pt.filter.is_some() {
            let list =
                (supplies && self.room_of_slot(s) > 0).then(|| (self.rows[v.row as usize].lists + HAS, item));
            let (node, first) = self.file(v.has_node, list);
            self.slots[s as usize].has_node = node;
            if first {
                self.store_opened(pt.net, Some(v.row));
            }
        } else if v.has_node != NIL {
            self.near.remove(v.has_node);
            self.slots[s as usize].has_node = NIL;
        }

        let queued = self.slots[s as usize].heap != NIL;
        let possible = exists && joined && (!requests || self.room_of_slot(s) > 0);
        if queued && !possible {
            self.unqueue(s);
        } else if !queued && possible {
            self.enqueue(s);
        }
        if !joined {
            self.slots[s as usize].row = NIL;
        }
    }

    /// The place of an order at the end of its queue: behind every other one,
    /// and a buffer's behind all that ask for themselves.
    pub(crate) fn new_turn(&mut self, mode: Mode) -> u64 {
        self.next_seq += 1;
        self.next_seq | if mode == Mode::Buffer { AFTER_ALL } else { 0 }
    }

    pub(crate) fn need_row(&mut self, net: u32, key: Key) -> u32 {
        if let Some(r) = self.find_row(net, key) {
            return r;
        }
        let r = match self.free_rows.pop() {
            Some(r) => r,
            None => {
                let heaps = self.heaps.len() as u32;
                self.heaps.resize_with(self.heaps.len() + ROW_HEAPS, Vec::new);
                let lists = self.near.add_lists(ROW_LISTS);
                self.rows.push(Row { net, key, lists, heaps, supply: 0, demand: 0 });
                self.rows.len() as u32 - 1
            }
        };
        self.rows[r as usize].net = net;
        self.rows[r as usize].key = key;
        self.row_of.insert((net as u64) << 32 | key.0 as u64, r);
        self.net_rows[net as usize].push(r);
        r
    }
    pub(crate) fn find_row(&self, net: u32, key: Key) -> Option<u32> {
        self.row_of.get(&((net as u64) << 32 | key.0 as u64)).copied()
    }
}
