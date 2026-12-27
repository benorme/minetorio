//! Orders and who does them.
//!
//! **What it computes.** Each tick, each network goes through its orders from
//! the oldest on, skips those that cannot be served, and makes a bounded number
//! of assignments; an order that needs several robots gets them all before a
//! younger one gets any.
//!
//! **How.** Looking at orders that cannot be served would be polling, so they
//! wait in a heap for the thing they lack: a source of their item, or storage
//! for it. The rule that keeps this equal to the definition above: *whenever
//! the thing a heap waits for exists, the oldest order of that heap is in the
//! ready heap instead.* So the oldest order that can be served is always the
//! oldest of the ready ones. The rule is restored when the thing appears and
//! whenever an order leaves the ready heap, one order at a time, so a hundred
//! chests waiting for one item do not all wake up for each unit of it.

use crate::math::{dist, dist2};
use crate::near::Item;
use crate::rules::PICK_ORDER;
use crate::*;

/// Marks an index into `Logi::job_orders`; without it, a slot.
pub(crate) const JOB: u32 = 1 << 31;

impl Logi {
    // ----- heaps, with positions known so that any order can be removed -----

    #[inline]
    fn set_at(&mut self, order: u32, heap: u32, at: usize) {
        if order & JOB != 0 {
            let o = &mut self.job_orders[(order & !JOB) as usize];
            (o.heap, o.at) = (heap, at as u32);
        } else {
            let s = &mut self.slots[order as usize];
            (s.heap, s.at) = (heap, at as u32);
        }
    }
    fn sift(&mut self, heap: u32, mut i: usize) {
        let h = heap as usize;
        let e = self.heaps[h][i];
        while i > 0 && self.heaps[h][(i - 1) / 2] > e {
            let up = self.heaps[h][(i - 1) / 2];
            self.heaps[h][i] = up;
            self.set_at(up.1, heap, i);
            i = (i - 1) / 2;
        }
        loop {
            let v = &self.heaps[h];
            let mut c = 2 * i + 1;
            if c + 1 < v.len() && v[c + 1] < v[c] {
                c += 1;
            }
            if c >= v.len() || v[c] > e {
                break;
            }
            let down = v[c];
            self.heaps[h][i] = down;
            self.set_at(down.1, heap, i);
            i = c;
        }
        self.heaps[h][i] = e;
        self.set_at(e.1, heap, i);
    }
    fn heap_push(&mut self, heap: u32, seq: u64, order: u32) {
        self.heaps[heap as usize].push((seq, order));
        self.sift(heap, self.heaps[heap as usize].len() - 1);
    }
    /// Takes the order out of its heap and returns that heap.
    fn heap_take(&mut self, order: u32) -> u32 {
        let (heap, at) = if order & JOB != 0 {
            let o = &self.job_orders[(order & !JOB) as usize];
            (o.heap, o.at as usize)
        } else {
            (self.slots[order as usize].heap, self.slots[order as usize].at as usize)
        };
        self.heaps[heap as usize].swap_remove(at);
        if at < self.heaps[heap as usize].len() {
            self.sift(heap, at);
        }
        self.set_at(order, NIL, 0);
        heap
    }

    // ----- what orders wait for -----

    #[inline]
    fn has_supply(&self, row: u32, wait: u32) -> bool {
        let l = self.rows[row as usize].lists;
        let any = |m: Mode| self.near.len(l + m as u32) > 0;
        PICK_ORDER.iter().any(|&m| any(m) && (m != Mode::Buffer || wait != WAIT_NO_BUFFER))
    }
    #[inline]
    fn has_store(&self, row: u32) -> bool {
        let Row { net, key, lists, .. } = self.rows[row as usize];
        self.near.len(self.nets[net as usize].lists + ANY_STORE) > 0
            || self.near.len(lists + HAS) > 0
            || self.near.len(lists + FILTER) > 0
            || self
                .find_row(net, Key::any_quality(key.item()))
                .is_some_and(|r| self.near.len(self.rows[r as usize].lists + FILTER) > 0)
    }
    /// The heaps an order can wait in, as `(row, heap of that row)`.
    fn waits(&mut self, order: u32) -> [Option<(u32, u32)>; 2] {
        if order & JOB != 0 {
            let o = self.job_orders[(order & !JOB) as usize];
            let j = self.jobs[o.job as usize];
            let mut row = |k: Key, wait| k.is_some().then(|| (self.need_row(o.net, k), wait));
            [row(j.key, WAIT_JOB), row(j.gives, WAIT_STORE_JOB)]
        } else {
            let s = &self.slots[order as usize];
            let p = &self.points[s.point as usize];
            let wait = match self.mode(s.point) {
                Mode::Active => WAIT_STORE_PUSH,
                Mode::Requester if p.from_buffers => WAIT_BUFFER,
                _ => WAIT_NO_BUFFER,
            };
            [Some((s.row, wait)), None]
        }
    }
    fn is_met(&self, (row, wait): (u32, u32)) -> bool {
        if wait <= WAIT_JOB {
            self.has_supply(row, wait)
        } else {
            self.has_store(row)
        }
    }
    /// Files an order where it belongs now. True if it is ready.
    pub(crate) fn enqueue(&mut self, order: u32) -> bool {
        let waits = self.waits(order);
        let (net, seq, kind) = if order & JOB != 0 {
            let o = self.job_orders[(order & !JOB) as usize];
            (o.net, self.jobs[o.job as usize].seq, 1)
        } else {
            let s = &self.slots[order as usize];
            (self.points[s.point as usize].net, s.seq, 0)
        };
        match waits.into_iter().flatten().find(|&w| !self.is_met(w)) {
            Some((row, wait)) => {
                self.heap_push(self.rows[row as usize].heaps + wait, seq, order);
                false
            }
            None => {
                self.heap_push(self.nets[net as usize].ready + kind, seq, order);
                self.mark_hot(net);
                true
            }
        }
    }
    /// Takes an order out of the queues and lets the next one step up.
    pub(crate) fn unqueue(&mut self, order: u32) {
        let waits = self.waits(order);
        self.heap_take(order);
        for (row, wait) in waits.into_iter().flatten() {
            self.wake(row, wait);
        }
    }
    /// Restores the rule at the top of this file for one heap.
    fn wake(&mut self, row: u32, wait: u32) {
        let heap = self.rows[row as usize].heaps + wait;
        while let Some(&(_, order)) = self.heaps[heap as usize].first() {
            if !self.is_met((row, wait)) {
                break;
            }
            self.heap_take(order);
            if self.enqueue(order) {
                break;
            }
        }
    }
    pub(crate) fn supply_appeared(&mut self, row: u32) {
        (WAIT_NO_BUFFER..=WAIT_JOB).for_each(|w| self.wake(row, w));
    }
    /// Storage became possible for one item, or for any.
    pub(crate) fn store_opened(&mut self, net: u32, row: Option<u32>) {
        match row {
            Some(r) => [WAIT_STORE_PUSH, WAIT_STORE_JOB].into_iter().for_each(|w| self.wake(r, w)),
            None => {
                for i in 0..self.net_rows[net as usize].len() {
                    let r = self.net_rows[net as usize][i];
                    [WAIT_STORE_PUSH, WAIT_STORE_JOB].into_iter().for_each(|w| self.wake(r, w));
                }
            }
        }
        self.mark_retry(net);
    }
    pub(crate) fn mark_retry(&mut self, net: u32) {
        if !self.stuck.is_empty() {
            self.nets[net as usize].retry = true;
            self.mark_hot(net);
        }
    }
    pub(crate) fn mark_hot(&mut self, net: u32) {
        if !std::mem::replace(&mut self.nets[net as usize].hot, true) {
            self.hot.push(net);
        }
    }

    // ----- choices -----

    fn best_source(&self, row: u32, wait: u32, from: Pos) -> u32 {
        let l = self.rows[row as usize].lists;
        PICK_ORDER
            .iter()
            .filter(|&&m| m != Mode::Buffer || wait != WAIT_NO_BUFFER)
            .find_map(|&m| {
                let list = l + m as u32;
                self.near.best(list, from, None, |d| (d * d, 0), |i, _| Some((dist2(from, i.pos), i.tie)))
            })
            .expect("a ready order has a source")
            .1
    }

    /// The storage point for `key`, or none.
    pub(crate) fn best_store(&self, net: u32, key: Key, from: Pos) -> Option<u32> {
        let nearest = |list: u32| {
            self.near.best(list, from, None, |d| (d * d, 0), |i, _| Some((dist2(from, i.pos), i.tie))).map(|b| b.0 .1)
        };
        let row = |k: Key| self.find_row(net, k).map(|r| self.rows[r as usize].lists);
        let own = row(key);
        own.and_then(|l| nearest(l + FILTER))
            .or_else(|| row(Key::any_quality(key.item())).and_then(|l| nearest(l + FILTER)))
            .or_else(|| own.and_then(|l| nearest(l + HAS)))
            .or_else(|| nearest(self.nets[net as usize].lists + ANY_STORE))
    }

    fn candidates(&self, net: u32, kind: u32) -> usize {
        let l = self.nets[net as usize].lists;
        self.near.len(l + DOCKS + kind) + self.near.len(l + FREE + kind)
    }

    /// The robot that can be at `at` first: the longest docked robot of a port,
    /// or one that is about to be free. Ties go to ports, then lower ids.
    fn best_robot(&self, net: u32, kind: u32, at: Pos) -> u32 {
        let Net { lists, force, .. } = self.nets[net as usize];
        let fast = self.fast[force as usize][kind as usize];
        let floor = |d: u64| (self.now + (d << 16) / fast, 0, 0);
        // Too far away to beat `limit` even at top speed. Settles most cases
        // without a square root or a look at the robot.
        let hopeless = |i: &Item, limit: Option<(u64, u8, u32)>| {
            limit.is_some_and(|l| {
                l.0 < i.ready || {
                    let reach = (((l.0 - i.ready) * fast) >> 16) + 1;
                    reach < 1 << 31 && dist2(i.pos, at) >= (reach + 1) * (reach + 1)
                }
            })
        };
        let docked = self.near.best(lists + DOCKS + kind, at, None, floor, |i, limit| {
            if hopeless(i, limit) {
                return None;
            }
            let r = self.ports[i.owner as usize].first[kind as usize];
            Some((self.now + self.flight(r).ticks(dist(i.pos, at)), 0, i.owner))
        });
        let busy = self.near.best(lists + FREE + kind, at, docked.map(|d| d.0), floor, |i, limit| {
            let i = Item { ready: i.ready.max(self.now), ..*i };
            if hopeless(&i, limit) {
                return None;
            }
            let (rob, f) = (&self.robots[i.owner as usize], self.flight(i.owner));
            let flown = if self.in_motion(i.owner) { i.ready - rob.depart } else { 0 };
            let mut fly = f.ticks(dist(i.pos, at));
            if f.energy_after(rob.energy, flown) < f.low {
                fly = fly * self.tuning.low_energy_estimate as u64 / 100;
            }
            Some((i.ready + fly, 1, i.owner))
        });
        match (busy, docked) {
            (Some(b), _) => b.1,
            (_, Some(d)) => self.ports[d.1 as usize].first[kind as usize],
            _ => unreachable!("there are candidates"),
        }
    }

    // ----- the stage -----

    pub(crate) fn run_hot(&mut self) {
        let mut hot = std::mem::replace(&mut self.hot, std::mem::take(&mut self.scratch));
        hot.sort_unstable();
        for &n in &hot {
            self.work.networks_visited += 1;
            let net = &mut self.nets[n as usize];
            net.hot = false;
            if !net.alive {
                continue;
            }
            if std::mem::take(&mut net.retry) {
                self.retry_stuck(n);
            }
            for kind in 0..2 {
                self.dispatch(n, kind);
            }
        }
        hot.clear();
        self.scratch = hot;
    }

    fn dispatch(&mut self, net: u32, kind: u32) {
        let ready = self.nets[net as usize].ready + kind;
        let mut left = self.tuning.dispatch_per_tick[kind as usize];
        while self.candidates(net, kind) > 0 {
            let Some(&(_, order)) = self.heaps[ready as usize].first() else { return };
            if left == 0 {
                self.mark_hot(net);
                return;
            }
            self.work.attempts += 1;
            let waits = self.waits(order);
            if waits.into_iter().flatten().any(|w| !self.is_met(w)) {
                self.unqueue(order);
                self.enqueue(order);
                continue;
            }
            if order & JOB != 0 {
                self.assign_job(self.job_orders[(order & !JOB) as usize].job, net, waits[0]);
            } else {
                self.assign_slot(order, net, waits[0].expect("slots wait for something"));
            }
            self.work.assignments += 1;
            left -= 1;
        }
    }

    fn avail(&self, s: u32) -> u32 {
        self.slots[s as usize].have - self.slots[s as usize].out
    }

    fn assign_slot(&mut self, s: u32, net: u32, (row, wait): (u32, u32)) {
        let v = self.slots[s as usize];
        let pt = self.points[v.point as usize];
        let (src, dst, cap) = if wait == WAIT_STORE_PUSH {
            let store = self.best_store(net, v.key, pt.pos).expect("a ready push has storage");
            (s, self.need_slot(store, v.key), u32::MAX)
        } else {
            let need = v.want - v.have - v.inc;
            (self.best_source(row, wait, pt.pos), s, if pt.exact { need } else { u32::MAX })
        };
        let r = self.best_robot(net, 0, self.points[self.slots[src as usize].point as usize].pos);
        let n = cap.min(self.flight(r).payload).min(self.avail(src)).min(self.room_of_slot(dst));
        debug_assert!(n > 0);
        self.edit(src, false, |v| v.out += n);
        self.edit(dst, false, |v| v.inc += n);
        self.assign(r, Task { kind: 1, src, dst, job: NIL, n });
    }

    fn assign_job(&mut self, j: u32, net: u32, supply: Option<(u32, u32)>) {
        let job = self.jobs[j as usize];
        let mut n = job.need - job.done - job.inc;
        let (mut src, mut at) = (NIL, job.pos);
        if let Some((row, wait)) = supply {
            src = self.best_source(row, wait, job.pos);
            at = self.points[self.slots[src as usize].point as usize].pos;
            n = n.min(self.avail(src));
        }
        let r = self.best_robot(net, 1, at);
        if src != NIL {
            n = n.min(self.flight(r).payload);
            self.edit(src, false, |v| v.out += n);
        }
        self.jobs[j as usize].inc += n;
        self.refresh_job(j);
        self.assign(r, Task { kind: 2, src, dst: NIL, job: j, n });
    }

    // ----- construction orders -----

    pub fn add_job(&mut self, s: JobSpec) -> JobId {
        self.need_force(s.force);
        self.next_seq += 1;
        let (key, need) = s.needs.unwrap_or((Key::NONE, 1));
        let (gives, gives_n) = s.gives.unwrap_or((Key::NONE, 0));
        assert!(need > 0 && gives.is_some() == (gives_n > 0));
        let job = Job {
            alive: true,
            surface: s.surface.0,
            force: s.force.0,
            pos: s.pos,
            tag: s.tag,
            key,
            need,
            inc: 0,
            done: 0,
            gives,
            gives_n,
            work: s.work,
            seq: self.next_seq,
            orders: NIL,
        };
        let j = alloc(&mut self.jobs, &mut self.free_jobs, job);
        self.refresh_job(j);
        JobId(j)
    }

    /// Whether no robot has taken a job on yet.
    pub fn job_waits(&self, id: JobId) -> bool {
        self.jobs.get(id.idx()).is_some_and(|j| j.alive && j.inc + j.done == 0)
    }
    /// Withdraws a job. Items already delivered to the site are the caller's.
    pub fn cancel_job(&mut self, id: JobId) {
        let j = id.0;
        self.drop_job_orders(j);
        self.jobs[id.idx()].alive = false;
        // Nobody is on it: spare the search.
        let Job { inc, done, .. } = self.jobs[id.idx()];
        let robots = if inc + done > 0 { self.robots.len() } else { 0 };
        for r in 0..robots as u32 {
            for i in [1, 0] {
                if self.tasks[r as usize][i].job == j {
                    self.cancel_task(r, i);
                }
            }
        }
        self.free_jobs.push(j);
    }

    pub(crate) fn drop_job_orders(&mut self, j: u32) {
        while self.jobs[j as usize].orders != NIL {
            let i = self.jobs[j as usize].orders;
            self.unqueue(JOB | i);
            self.jobs[j as usize].orders = self.job_orders[i as usize].next;
            self.free_job_orders.push(i);
        }
    }

    /// Queues a job in every network covering its site while it needs robots.
    pub(crate) fn refresh_job(&mut self, j: u32) {
        let job = self.jobs[j as usize];
        if !job.alive || job.need == job.done + job.inc {
            self.drop_job_orders(j);
        } else if job.orders == NIL {
            let mut nets = [NIL; 8];
            let n = self.construction_nets(&job, &mut nets);
            for &net in &nets[..n] {
                let next = self.jobs[j as usize].orders;
                let o = JobOrder { job: j, net, next, heap: NIL, at: 0 };
                let i = alloc(&mut self.job_orders, &mut self.free_job_orders, o);
                self.jobs[j as usize].orders = i;
                self.enqueue(JOB | i);
            }
        }
    }
}
