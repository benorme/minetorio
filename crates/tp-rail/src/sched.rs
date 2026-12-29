//! Schedules, wait conditions, interrupts and manual mode.

use crate::route::Source;
use crate::*;

/// Joint-to-joint distance of a coupling.
pub(crate) fn coupling(a: &Carriage, b: &Carriage) -> i64 {
    (a.connection_distance as i64 + b.connection_distance as i64) / 2
}

pub(crate) fn train_length(cars: &[Carriage]) -> i64 {
    let mut len = cars[0].overhang as i64 + cars[cars.len() - 1].overhang as i64;
    len += cars.iter().map(|c| c.joint_distance as i64).sum::<i64>();
    len + cars.windows(2).map(|w| coupling(&w[0], &w[1])).sum::<i64>()
}

enum Outcome {
    Found(Found),
    Full,
    NoPath,
    /// No search left this tick.
    Later,
}

impl Rail {
    // ---- orders ----

    /// Replaces the schedule and makes record `current` the active one. A
    /// train standing at a stop that the record names goes on waiting there.
    pub fn set_schedule(&mut self, train: TrainId, schedule: Schedule, current: u32) -> Result<(), RailError> {
        self.train_ref(train)?;
        if current != 0 && current as usize >= schedule.records.len() {
            return Err(RailError::Invalid);
        }
        let tr = &mut self.trains[train.idx()];
        tr.sched = schedule;
        tr.cur = current;
        let here = tr.goal.filter(|g| tr.standing && g.stop != NIL).map(|g| self.stops[g.stop as usize].name);
        let same = here.is_some_and(|n| tr.sched.records.get(tr.cur as usize).is_some_and(|r| r.target == Target::Stop(NameId(n))));
        self.new_orders(train.0, same);
        Ok(())
    }

    /// Makes `record` the active one and leaves for it.
    pub fn go_to(&mut self, train: TrainId, record: u32) -> Result<(), RailError> {
        self.train_ref(train)?;
        let tr = &mut self.trains[train.idx()];
        if record as usize >= tr.sched.records.len() {
            return Err(RailError::Invalid);
        }
        tr.cur = record;
        self.new_orders(train.0, false);
        Ok(())
    }

    /// Puts a train at rest at `stop`, whose head must be there, as if it had
    /// arrived `waited` ticks ago and been left alone for `idle`. For
    /// restoring; give it its schedule first.
    pub fn dock(&mut self, train: TrainId, stop: StopId, waited: Tick, idle: Tick) -> Result<(), RailError> {
        self.train_ref(train)?;
        let at = self.stop_ref(stop)?.at;
        let t = train.0;
        if at.piece.is_none() || self.motion[t as usize].v > 0 {
            return Err(RailError::Invalid);
        }
        self.stop_waiting(t);
        self.unwatch(t);
        self.disarm(t);
        self.take_goal(t, Goal { at, stop: stop.0 });
        let tr = &mut self.trains[t as usize];
        tr.standing = true;
        tr.need_route = false;
        tr.since = self.now.saturating_sub(waited);
        tr.activity = self.now.saturating_sub(idle);
        if !tr.manual {
            self.motion[t as usize].state = TrainState::WaitStop;
            self.enqueue(t);
        }
        Ok(())
    }

    /// Says of a train just put at its stop that its wait was over already.
    /// For restoring.
    pub fn set_through(&mut self, train: TrainId) -> Result<(), RailError> {
        self.train_ref(train)?;
        let m = &mut self.motion[train.idx()];
        if m.state == TrainState::WaitStop {
            m.state = TrainState::DestinationFull;
        }
        Ok(())
    }

    /// Books a place at a stop for a train that will look for a way to it, so
    /// that others do not take it first. For restoring.
    pub fn book(&mut self, train: TrainId, stop: StopId) -> Result<(), RailError> {
        self.train_ref(train)?;
        let at = self.stop_ref(stop)?.at;
        self.take_goal(train.0, Goal { at, stop: stop.0 });
        Ok(())
    }

    /// Lets a train at rest set off at this speed when it next departs without
    /// turning round. For restoring moving trains.
    pub fn set_launch_speed(&mut self, train: TrainId, speed: u32) -> Result<(), RailError> {
        self.train_ref(train)?;
        self.trains[train.idx()].launch = speed.min(MAX_SPEED);
        Ok(())
    }

    fn new_orders(&mut self, t: u32, stay: bool) {
        let tr = &mut self.trains[t as usize];
        tr.fired = false;
        if tr.manual {
            return;
        }
        if tr.standing {
            tr.need_route = !stay;
            self.enqueue(t);
        } else {
            self.drop_goal(t);
            self.reroute(t);
        }
    }

    pub fn schedule(&self, train: TrainId) -> Option<(&Schedule, u32)> {
        self.train_ref(train).ok().map(|t| (&t.sched, t.cur))
    }

    /// Manual mode stops the train and holds it; leaving it resumes the
    /// active record.
    pub fn set_manual(&mut self, train: TrainId, manual: bool) -> Result<(), RailError> {
        self.train_ref(train)?;
        let t = train.0;
        if core::mem::replace(&mut self.trains[t as usize].manual, manual) == manual {
            return Ok(());
        }
        if manual {
            self.hold(t, TrainState::ManualStop, TrainState::Manual);
        } else {
            self.reroute(t);
        }
        self.refresh_signals();
        Ok(())
    }

    pub fn is_manual(&self, train: TrainId) -> bool {
        self.train_ref(train).is_ok_and(|t| t.manual)
    }

    /// Whether the train is at rest at its destination, waiting or unable to
    /// leave. While it is, [`Rail::carriage_spots`] does not change.
    pub fn is_standing(&self, train: TrainId) -> bool {
        self.train_ref(train).is_ok_and(|t| t.standing)
    }

    /// Tells a train that something its conditions depend on changed. With
    /// `activity`, its cargo moved, which restarts the inactivity timer.
    pub fn touch(&mut self, train: TrainId, activity: bool) {
        if self.train_ref(train).is_err() {
            return;
        }
        let tr = &mut self.trains[train.idx()];
        if activity {
            tr.activity = self.now;
        }
        if tr.standing && !tr.need_route {
            self.enqueue(train.0);
        }
    }

    /// Brings a train to rest and gives up what it was doing.
    fn hold(&mut self, t: u32, braking: TrainState, state: TrainState) {
        self.stop_waiting(t);
        self.unwatch(t);
        self.disarm(t);
        if !self.trains[t as usize].standing {
            self.drop_goal(t);
        }
        let tr = &mut self.trains[t as usize];
        tr.need_route = false;
        tr.soft = false;
        tr.complete = false;
        let m = &mut self.motion[t as usize];
        if m.active {
            m.halt = true;
            m.state = braking;
        } else {
            m.state = state;
            self.lift_claims(t);
        }
    }

    // ---- queues ----

    pub(crate) fn enqueue(&mut self, t: u32) {
        if !core::mem::replace(&mut self.trains[t as usize].queued, true) {
            self.todo.push(t);
        }
    }

    /// Cuts the route after the authority and asks for a new one.
    pub(crate) fn reroute(&mut self, t: u32) {
        self.stop_waiting(t);
        self.disarm(t);
        let tr = &mut self.trains[t as usize];
        tr.route.truncate(tr.auth as usize + 1);
        tr.complete = false;
        tr.need_route = !tr.manual;
        tr.soft = false;
        self.motion[t as usize].halt &= tr.manual;
        self.set_limit(t);
        self.enqueue(t);
    }

    /// Gives up the place at the destination.
    pub(crate) fn drop_goal(&mut self, t: u32) {
        self.trains[t as usize].complete = false;
        if let Some(g) = self.trains[t as usize].goal.take().filter(|g| g.stop != NIL) {
            self.free_place(t, g.stop);
        }
    }

    /// Gives up the place at the stop it has left.
    pub(crate) fn give_back(&mut self, t: u32) {
        let stop = core::mem::replace(&mut self.trains[t as usize].past, NIL);
        if stop != NIL {
            self.free_place(t, stop);
        }
    }

    fn free_place(&mut self, t: u32, stop: u32) {
        let s = &mut self.stops[stop as usize];
        let was_full = s.inbound.len() as u64 >= s.limit as u64;
        s.inbound.retain(|&x| x != t);
        if was_full {
            let name = s.name;
            self.wake_name(name);
        }
    }

    /// The track under a train is another: is it still at the stop it left?
    pub(crate) fn check_past(&mut self, t: u32) {
        let tr = &self.trains[t as usize];
        if tr.past != NIL {
            let at = self.stops[tr.past as usize].at.piece;
            let under = &tr.route[tr.tail as usize..=tr.front as usize];
            if at.is_none() || !under.iter().any(|h| h.dart >> 1 == self.pieces[at.idx()].sec) {
                self.give_back(t);
            }
        }
    }

    /// The end of a train has left this track. Recorded: only then is its place
    /// at the stop there free, 316 to 318 ticks after it set off (six stops).
    #[inline]
    pub(crate) fn end_left(&mut self, t: u32, section: u32) {
        let stop = self.trains[t as usize].past;
        if stop != NIL {
            let at = self.stops[stop as usize].at.piece;
            if at.is_none() || self.pieces[at.idx()].sec == section {
                self.give_back(t);
            }
        }
    }

    fn take_goal(&mut self, t: u32, goal: Goal) {
        if self.trains[t as usize].goal.map(|g| g.stop) == Some(goal.stop) {
            self.trains[t as usize].goal = Some(goal);
            return;
        }
        self.drop_goal(t);
        self.trains[t as usize].goal = Some(goal);
        if goal.stop != NIL && self.trains[t as usize].past == goal.stop {
            // Back to where its end still is: it has that place.
            self.trains[t as usize].past = NIL;
        } else if goal.stop != NIL {
            let s = &mut self.stops[goal.stop as usize];
            s.inbound.push(t);
            let name = s.name;
            if !self.has_room(name) {
                self.wake_name(name);
            }
        }
    }

    fn has_room(&self, name: u32) -> bool {
        self.names.get(&name).is_some_and(|n| n.stops.iter().any(|&s| self.is_open(s, NIL)))
    }

    fn is_open(&self, stop: u32, me: u32) -> bool {
        let s = &self.stops[stop as usize];
        let mine = me != NIL && (self.trains[me as usize].past == stop || self.trains[me as usize].goal.is_some_and(|g| g.stop == stop));
        s.enabled && s.at.piece.is_some() && (mine || (s.inbound.len() as u64) < s.limit as u64)
    }

    pub(crate) fn wake_name(&mut self, name: u32) {
        let Some(n) = self.names.get_mut(&name) else { return };
        for t in core::mem::take(&mut n.waiters) {
            self.trains[t as usize].watching.retain(|&x| x != name);
            self.enqueue(t);
        }
    }

    pub(crate) fn wake_no_path(&mut self) {
        for t in core::mem::take(&mut self.no_path) {
            self.enqueue(t);
        }
    }

    fn watch(&mut self, t: u32, name: u32) {
        let w = &mut self.trains[t as usize].watching;
        if !w.contains(&name) {
            w.push(name);
            self.names.entry(name).or_default().waiters.push(t);
        }
    }

    pub(crate) fn unwatch(&mut self, t: u32) {
        while let Some(name) = self.trains[t as usize].watching.pop() {
            if let Some(n) = self.names.get_mut(&name) {
                n.waiters.retain(|&x| x != t);
            }
        }
        self.no_path.retain(|&x| x != t);
    }

    pub(crate) fn arm(&mut self, t: u32, at: Tick) {
        self.disarm(t);
        self.trains[t as usize].timer = at;
        self.timers.insert((at, t));
    }

    pub(crate) fn disarm(&mut self, t: u32) {
        let at = core::mem::take(&mut self.trains[t as usize].timer);
        if at != 0 {
            self.timers.remove(&(at, t));
        }
    }

    pub(crate) fn fire_timers(&mut self) {
        while let Some(&(at, t)) = self.timers.first() {
            if at > self.now {
                break;
            }
            self.timers.pop_first();
            let tr = &mut self.trains[t as usize];
            tr.timer = 0;
            if self.motion[t as usize].state == TrainState::WaitSignal {
                tr.need_route = true;
                tr.soft = true;
            }
            self.enqueue(t);
        }
    }

    pub(crate) fn arrive(&mut self, t: u32) {
        let tr = &mut self.trains[t as usize];
        tr.standing = true;
        tr.complete = false;
        tr.since = self.now;
        tr.activity = self.now;
        let stop = StopId(tr.goal.map_or(NIL, |g| g.stop));
        self.motion[t as usize].state = TrainState::WaitStop;
        self.events.push(Event::Arrived { train: TrainId(t), stop });
        self.enqueue(t);
    }

    // ---- decisions ----

    pub(crate) fn run_todo(&mut self, query: &impl Query) {
        if self.todo.is_empty() {
            return;
        }
        let stop_at = self.counters.expanded + self.tuning.nodes_per_tick.max(1) as u64;
        let mut todo = core::mem::take(&mut self.todo);
        if todo.len() > 1 {
            self.nearest_first(&mut todo);
        }
        for t in todo {
            self.trains[t as usize].queued = false;
            self.decide(t, query, stop_at);
        }
    }

    /// Recorded: when a place at a stop becomes free, the train that gets it is
    /// the one nearest to it in a straight line, however long its way and
    /// however long it has waited. Runs only when several trains are up at once.
    fn nearest_first(&self, todo: &mut [u32]) {
        let far = |t: u32| self.wants_place(t).unwrap_or(u64::MAX);
        if todo.iter().filter(|&&t| far(t) != u64::MAX).count() > 1 {
            todo.sort_by_cached_key(|&t| match far(t) {
                u64::MAX => (u64::MAX, 0),
                d => (d, t),
            });
        }
    }

    /// For a train held for want of a place at its next stop: how far the
    /// nearest one with room is, squared.
    fn wants_place(&self, t: u32) -> Option<u64> {
        let (tr, m) = (&self.trains[t as usize], &self.motion[t as usize]);
        if m.state != TrainState::DestinationFull || !tr.need_route || tr.manual {
            return None;
        }
        let Target::Stop(name) = tr.sched.records.get(tr.cur as usize)?.target else { return None };
        let from = self.place(self.behind(t, 0));
        let stops = self.names.get(&name.0)?.stops.iter().filter(|&&s| self.is_open(s, t));
        stops.map(|&s| dist2(from, self.place(self.stops[s as usize].at))).min()
    }

    /// Where a track position is, on the line between the ends of its piece.
    fn place(&self, at: TrackPos) -> Pos {
        let p = &self.pieces[at.piece.idx()];
        let end = |d: u8| self.joints[p.joint[d as usize] as usize].pos;
        let (a, b) = (end(at.dir), end(at.dir ^ 1));
        let on = |a: i32, b: i32| a + ((b as i64 - a as i64) * at.offset as i64 / p.len.max(1) as i64) as i32;
        Pos::new(on(a.x, b.x), on(a.y, b.y))
    }

    fn decide(&mut self, t: u32, query: &impl Query, stop_at: u64) {
        self.counters.decisions += 1;
        let tr = &self.trains[t as usize];
        if tr.manual {
            return;
        }
        if tr.sched.records.is_empty() {
            self.trains[t as usize].standing = false;
            self.hold(t, TrainState::NoSchedule, TrainState::NoSchedule);
            return;
        }
        if tr.standing && !tr.need_route {
            self.unwatch(t);
            let tr = &self.trains[t as usize];
            let rec = &tr.sched.records[tr.cur as usize];
            if !self.holds(t, &rec.wait, false, query) {
                if self.motion[t as usize].state != TrainState::WaitStop {
                    self.motion[t as usize].state = TrainState::WaitStop;
                    self.events.push(Event::Resumed { train: TrainId(t) });
                }
                self.wait_on(t);
                return;
            }
            if !self.advance(t, query) {
                return;
            }
        }
        let tr = &mut self.trains[t as usize];
        if tr.soft && tr.wait_block == NIL {
            // It got through in the meantime.
            tr.soft = false;
            tr.need_route = false;
        }
        if !tr.need_route {
            return;
        }
        let outcome = self.look_for_way(t, stop_at);
        let soft = core::mem::take(&mut self.trains[t as usize].soft);
        let fail = match outcome {
            Outcome::Later => {
                self.trains[t as usize].soft = soft;
                self.enqueue(t);
                return;
            }
            Outcome::Found(f) => {
                if !(soft && self.is_same_way(t, &f)) {
                    self.depart(t, f);
                    return;
                }
                TrainState::WaitSignal
            }
            Outcome::Full => TrainState::DestinationFull,
            Outcome::NoPath => TrainState::NoPath,
        };
        if soft {
            // The present way is still the best one, or the only one.
            self.trains[t as usize].need_route = false;
            self.arm(t, self.now + self.tuning.signal_repath_ticks.max(1) as u64);
            return;
        }
        self.unwatch(t);
        let tr = &mut self.trains[t as usize];
        tr.fail = fail;
        let (target, fired) = (tr.sched.records[tr.cur as usize].target, tr.fired);
        let standing = tr.standing;
        if !self.motion[t as usize].active && core::mem::replace(&mut self.motion[t as usize].state, fail) != fail && standing {
            self.events.push(Event::Through { train: TrainId(t) });
        }
        if let Target::Stop(name) = target {
            self.watch(t, name.0);
        }
        if fail == TrainState::NoPath {
            self.no_path.push(t);
        }
        if !fired && self.interrupt(t, true, query) {
            self.trains[t as usize].fired = true;
            self.enqueue(t);
        }
    }

    fn look_for_way(&mut self, t: u32, stop_at: u64) -> Outcome {
        self.clear_goals();
        let tr = &self.trains[t as usize];
        let mut full = false;
        match tr.sched.records[tr.cur as usize].target {
            Target::Stop(name) => {
                let count = self.names.get(&name.0).map_or(0, |n| n.stops.len());
                for i in 0..count {
                    let id = self.names[&name.0].stops[i];
                    if self.is_open(id, t) {
                        let s = &self.stops[id as usize];
                        let (goal, priority) = (Goal { at: s.at, stop: id }, s.priority);
                        self.push_goal(goal, priority);
                    } else {
                        let s = &self.stops[id as usize];
                        full |= s.enabled && s.at.piece.is_some();
                    }
                }
            }
            Target::Track { piece, dir } => {
                if let Some(p) = self.pieces.get(piece.idx()).filter(|p| p.alive) {
                    let offset = p.len;
                    for d in 0..2 {
                        if dir.is_none_or(|x| x == d) {
                            self.push_goal(Goal { at: TrackPos { piece, dir: d, offset }, stop: NIL }, 0);
                        }
                    }
                }
            }
        }
        if !self.has_goals() {
            return if full { Outcome::Full } else { Outcome::NoPath };
        }
        if self.counters.expanded >= stop_at {
            return Outcome::Later;
        }
        let (tr, m) = (&self.trains[t as usize], &self.motion[t as usize]);
        let sources = if m.v > 0 {
            // Committed as far as the authority goes.
            let dart = tr.route[tr.auth as usize].dart;
            [Some(Source { dart, pos: self.nodes[dart as usize].len }), None]
        } else {
            let (front, tail) = (tr.route[tr.front as usize].dart, tr.route[tr.tail as usize].dart);
            let ahead = Source { dart: front, pos: self.nodes[front as usize].len - (m.enter - m.head) as u32 };
            let back = Source { dart: tail ^ 1, pos: self.nodes[tail as usize].len - (m.head - tr.len - tr.tail_start) as u32 };
            [Some(ahead).filter(|_| m.perf.able), Some(back).filter(|_| tr.perf[!tr.flipped as usize].able)]
        };
        match self.search_from(sources, t) {
            Some(f) => Outcome::Found(f),
            // A closed stop may open the way to one that can be reached.
            None if full => Outcome::Full,
            None => Outcome::NoPath,
        }
    }

    fn is_same_way(&self, t: u32, f: &Found) -> bool {
        let tr = &self.trains[t as usize];
        let ahead = &tr.route[tr.front as usize + 1..];
        !f.reverse
            && tr.goal == Some(Goal { at: f.at, stop: f.stop.0 })
            && ahead.iter().map(|h| h.dart).eq(self.search.path.iter().copied())
            && ahead.iter().all(|h| self.sections[(h.dart >> 1) as usize].gen == h.gen)
    }

    /// Sets off on the way the last search found.
    fn depart(&mut self, t: u32, f: Found) {
        self.unwatch(t);
        self.disarm(t);
        let waited = self.trains[t as usize].wait_block != NIL;
        self.stop_waiting(t);
        let rolling = self.motion[t as usize].v > 0;
        if !rolling {
            self.lift_claims(t);
        }
        let old = self.trains[t as usize].goal.map_or(NIL, |g| g.stop);
        if core::mem::take(&mut self.trains[t as usize].standing) {
            self.events.push(Event::Departed { train: TrainId(t), stop: StopId(old) });
            if old != NIL && old != f.stop.0 {
                self.give_back(t);
                self.trains[t as usize].goal = None;
                self.trains[t as usize].past = old;
            }
        }
        self.take_goal(t, Goal { at: f.at, stop: f.stop.0 });
        if f.reverse {
            self.turn(t);
        }
        let tr = &mut self.trains[t as usize];
        let keep = if rolling { tr.auth } else { tr.front };
        tr.route.truncate(keep as usize + 1);
        tr.route.drain(..tr.tail as usize);
        for i in 0..self.search.path.len() {
            let hop = self.hop(self.search.path[i]);
            self.trains[t as usize].route.push(hop);
        }
        let (tr, m) = (&mut self.trains[t as usize], &mut self.motion[t as usize]);
        let shift = core::mem::take(&mut tr.tail_start);
        m.head -= shift;
        m.enter -= shift;
        m.leave -= shift;
        m.limit -= shift;
        tr.auth_end -= shift;
        tr.front -= tr.tail;
        tr.auth -= tr.tail;
        tr.tail = 0;
        tr.complete = true;
        tr.need_route = false;
        tr.fired = false;
        if !(rolling && matches!(m.state, TrainState::ArriveStop | TrainState::ArriveSignal)) {
            m.state = TrainState::OnPath;
        }
        if rolling {
            self.set_limit(t);
        } else {
            self.reset_auth(t);
            self.launch(t, f.reverse);
        }
        if waited || self.motion[t as usize].v > 0 {
            self.activate(t);
        } else {
            self.set_off(t);
        }
    }

    /// Resumes a saved speed as far as the way ahead is free.
    fn launch(&mut self, t: u32, turned: bool) {
        let v = core::mem::take(&mut self.trains[t as usize].launch);
        if v > 0 && !turned {
            self.motion[t as usize].v = v;
            self.reclaim(t);
            self.motion[t as usize].v = self.speed_within_limit(t);
        }
    }

    /// Makes the tail of a train at rest its head.
    fn turn(&mut self, t: u32) {
        let (tr, m) = (&mut self.trains[t as usize], &mut self.motion[t as usize]);
        tr.route.truncate(tr.front as usize + 1);
        tr.route.drain(..tr.tail as usize);
        tr.route.reverse();
        tr.route.iter_mut().for_each(|h| h.dart ^= 1);
        m.head = m.enter - (m.head - tr.len);
        tr.tail = 0;
        tr.tail_start = 0;
        tr.flipped = !tr.flipped;
        self.find_front(t);
        self.load_perf(t);
    }

    // ---- conditions ----

    /// Evaluates an "or" of "and" groups. An empty list holds.
    fn holds(&self, t: u32, list: &[Wait], failed: bool, query: &impl Query) -> bool {
        let mut group = true;
        for (i, w) in list.iter().enumerate() {
            if w.or && i > 0 {
                if group {
                    return true;
                }
                group = true;
            }
            group = group && self.check(t, &w.cond, failed, query);
        }
        group
    }

    fn check(&self, t: u32, cond: &Cond, failed: bool, query: &impl Query) -> bool {
        let tr = &self.trains[t as usize];
        let here = || tr.goal.filter(|g| tr.standing && g.stop != NIL).map(|g| self.stops[g.stop as usize].name);
        match *cond {
            Cond::Time(n) => tr.standing && self.now - tr.since >= n as u64,
            Cond::Inactivity(n) => tr.standing && self.now - tr.activity >= n as u64,
            Cond::FullOrNoPath => failed,
            Cond::StopFull(name) => !self.has_room(name.0),
            Cond::StopNotFull(name) => self.has_room(name.0),
            Cond::AtStop(name) => here() == Some(name.0),
            Cond::NotAtStop(name) => here() != Some(name.0),
            _ => query.check(TrainId(t), cond),
        }
    }

    /// Sleeps until a timer of the current conditions runs out, a stop they
    /// name changes, or the train is touched.
    fn wait_on(&mut self, t: u32) {
        let tr = &self.trains[t as usize];
        let mut wake = Tick::MAX;
        let count = tr.sched.records[tr.cur as usize].wait.len();
        for i in 0..count {
            let tr = &self.trains[t as usize];
            let at = match tr.sched.records[tr.cur as usize].wait[i].cond {
                Cond::Time(n) => tr.since + n as u64,
                Cond::Inactivity(n) => tr.activity + n as u64,
                Cond::StopFull(name) | Cond::StopNotFull(name) => {
                    self.watch(t, name.0);
                    continue;
                }
                _ => continue,
            };
            if at > self.now {
                wake = wake.min(at);
            }
        }
        if wake != Tick::MAX {
            self.arm(t, wake);
        } else {
            self.disarm(t);
        }
    }

    /// Moves on to the next record. False if there is nowhere else to go.
    fn advance(&mut self, t: u32, query: &impl Query) -> bool {
        let tr = &mut self.trains[t as usize];
        let i = tr.cur as usize;
        if tr.sched.records[i].temporary {
            tr.sched.records.remove(i);
        } else {
            tr.cur += 1;
        }
        let n = tr.sched.records.len();
        if tr.cur as usize >= n {
            tr.cur = 0;
        }
        let alone = n == 1 && !self.trains[t as usize].sched.records[0].temporary && i == 0;
        if !self.interrupt(t, false, query) {
            if n == 0 {
                self.trains[t as usize].standing = false;
                self.drop_goal(t);
                self.hold(t, TrainState::NoSchedule, TrainState::NoSchedule);
                return false;
            }
            if alone {
                return false;
            }
        }
        self.trains[t as usize].need_route = true;
        true
    }

    /// Inserts the records of the first interrupt whose conditions hold.
    fn interrupt(&mut self, t: u32, failed: bool, query: &impl Query) -> bool {
        let tr = &self.trains[t as usize];
        let inside = tr.sched.records.get(tr.cur as usize).is_some_and(|r| r.by_interrupt);
        let hit = tr.sched.interrupts.iter().position(|i| {
            (!inside || i.inside_interrupt)
                && !i.when.is_empty()
                && !i.targets.is_empty()
                && self.holds(t, &i.when, failed, query)
        });
        let Some(hit) = hit else { return false };
        let tr = &mut self.trains[t as usize];
        if inside {
            // The records of the interrupt it was in are given up.
            let before = tr.sched.records[..tr.cur as usize].iter().filter(|r| r.by_interrupt).count();
            tr.cur -= before as u32;
            tr.sched.records.retain(|r| !r.by_interrupt);
        }
        let at = tr.cur as usize;
        let new = tr.sched.interrupts[hit].targets.clone().into_iter();
        tr.sched.records.splice(at..at, new.map(|r| Record { temporary: true, by_interrupt: true, ..r }));
        true
    }
}

fn dist2(a: Pos, b: Pos) -> u64 {
    let (x, y) = (a.x as i64 - b.x as i64, a.y as i64 - b.y as i64);
    (x * x + y * y) as u64
}
