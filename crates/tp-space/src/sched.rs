//! Schedules, wait conditions, interrupts and pausing.

use crate::*;

impl Space {
    // ---- orders ----

    /// Replaces the schedule and makes record `current` the active one. A
    /// platform waiting where that record leads goes on waiting there.
    pub fn set_schedule(&mut self, p: PlatformId, schedule: Schedule, current: u32) -> Result<(), SpaceError> {
        self.check(p)?;
        let n = self.map.locations.len();
        let known = |c: &Cond| match *c {
            Cond::AnyImportZero(l) => l.is_none() || l.idx() < n,
            Cond::At(l) | Cond::NotAt(l) => l.idx() < n,
            _ => true,
        };
        let mut waits = schedule.records.iter().flat_map(|r| &r.wait).chain(schedule.interrupts.iter().flat_map(|i| {
            i.when.iter().chain(i.targets.iter().flat_map(|r| &r.wait))
        }));
        let mut records = schedule.records.iter().chain(schedule.interrupts.iter().flat_map(|i| &i.targets));
        if (current != 0 && current as usize >= schedule.records.len()) || !records.all(|r| r.to.idx() < n) || !waits.all(|w| known(&w.cond)) {
            return Err(SpaceError::Invalid);
        }
        let pl = &mut self.platforms[p.idx()];
        pl.sched = schedule;
        pl.cur = current;
        let same = pl.standing && pl.sched.records.get(current as usize).is_some_and(|r| r.to == pl.at);
        pl.standing = same;
        pl.need_route = !same;
        pl.fired = false;
        self.enqueue(p.0);
        Ok(())
    }

    /// Makes `record` the active one and leaves for it.
    pub fn go_to(&mut self, p: PlatformId, record: u32) -> Result<(), SpaceError> {
        self.check(p)?;
        let pl = &mut self.platforms[p.idx()];
        if record as usize >= pl.sched.records.len() {
            return Err(SpaceError::Invalid);
        }
        pl.cur = record;
        pl.standing = false;
        pl.need_route = true;
        pl.fired = false;
        self.enqueue(p.0);
        Ok(())
    }

    /// A paused platform stops its thrusters and its schedule.
    pub fn set_paused(&mut self, p: PlatformId, paused: bool) -> Result<(), SpaceError> {
        self.check(p)?;
        if self.platforms[p.idx()].paused != paused {
            self.platforms[p.idx()].paused = paused;
            self.enqueue(p.0);
        }
        Ok(())
    }

    /// Something a wait condition may look at changed, or thrusters can run
    /// again. `activity` restarts inactivity conditions.
    pub fn touch(&mut self, p: PlatformId, activity: bool) -> Result<(), SpaceError> {
        self.check(p)?;
        self.stir(p.0, activity);
        Ok(())
    }

    /// Damage to the platform, for the condition that counts it.
    pub fn damaged(&mut self, p: PlatformId, amount: u32) -> Result<(), SpaceError> {
        self.check(p)?;
        self.platforms[p.idx()].damage += amount as u64;
        self.stir(p.0, false);
        Ok(())
    }

    pub(crate) fn stir(&mut self, p: u32, activity: bool) {
        let pl = &mut self.platforms[p as usize];
        if activity {
            pl.activity = self.now;
        }
        // On the way there is nothing to decide, except with conditions that
        // apply there.
        if pl.route.is_none() || self.flies_until(p) {
            self.enqueue(p);
        }
    }

    pub(crate) fn enqueue(&mut self, p: u32) {
        let pl = &mut self.platforms[p as usize];
        if !pl.queued {
            pl.queued = true;
            self.todo.push(p);
        }
    }

    // ---- timers ----

    fn arm(&mut self, p: u32, due: Tick) {
        let pl = &mut self.platforms[p as usize];
        pl.due = due;
        if due < pl.armed {
            pl.armed = due;
            self.out.wakes.push(Wake { at: due, token: token(PLATFORM, p) });
        }
    }

    pub(crate) fn platform_timer(&mut self, p: u32) {
        let Some(pl) = self.platforms.get_mut(p as usize) else { return };
        if !pl.alive || pl.armed != self.now {
            return;
        }
        pl.armed = Tick::MAX;
        let due = pl.due;
        if due == self.now {
            pl.due = Tick::MAX;
            self.enqueue(p);
        } else if due != Tick::MAX {
            self.arm(p, due);
        }
    }

    // ---- decisions ----

    fn flies_until(&self, p: u32) -> bool {
        let pl = &self.platforms[p as usize];
        let rec = pl.sched.records.get(pl.cur as usize);
        pl.route.is_some() && !pl.paused && rec.is_some_and(|r| self.map.locations[r.to.idx()].fly)
    }

    pub(crate) fn set_state(&mut self, p: u32, state: State) {
        let pl = &mut self.platforms[p as usize];
        if pl.state != state as u8 {
            pl.state = state as u8;
            self.out.effects.push(Effect::State { platform: PlatformId(p), state });
        }
        let pl = &self.platforms[p as usize];
        // A place that asks for unloading does so only while it is waited at.
        let gives = !pl.standing || pl.sched.records.get(pl.cur as usize).is_none_or(|r| r.unload);
        let open = pl.at.is_some() && pl.stage == Stage::Built as u8 && state != State::Leaving;
        self.set_gates(pl.node, open, gives);
    }

    pub(crate) fn decide(&mut self, p: u32, query: &impl Query) {
        self.work.decisions += 1;
        self.arm(p, Tick::MAX);
        let pl = &mut self.platforms[p as usize];
        pl.queued = false;
        if pl.stage != Stage::Built as u8 {
            let state = [State::StarterWanted, State::StarterRequested, State::StarterOnWay][pl.stage as usize];
            return self.set_state(p, state);
        }
        pl.thrusting = false;
        if pl.paused {
            return self.set_state(p, State::Paused);
        }
        if pl.sched.records.is_empty() {
            pl.standing = false;
            return self.set_state(p, State::NoSchedule);
        }
        if !pl.need_route && (pl.standing || self.flies_until(p)) {
            let pl = &self.platforms[p as usize];
            let wait = &pl.sched.records[pl.cur as usize].wait;
            if !self.holds(p, wait, false, query) || !self.advance(p, query) {
                let flying = self.platforms[p as usize].route.is_some();
                self.platforms[p as usize].thrusting = flying;
                self.set_state(p, if flying { State::OnPath } else { State::Waiting });
                self.wait_on(p);
                return;
            }
        }
        let pl = &mut self.platforms[p as usize];
        if pl.sched.records.is_empty() {
            pl.standing = false;
            return self.set_state(p, State::NoSchedule);
        }
        let (goal, force) = (pl.sched.records[pl.cur as usize].to, ForceId(pl.force));
        if pl.route.is_some() {
            if pl.need_route {
                let Some(forward) = self.map.heading(pl.route, pl.pos, pl.forward, goal, force) else {
                    return self.no_path(p, query);
                };
                if forward != pl.forward {
                    pl.forward = forward;
                    pl.speed = 0;
                }
                pl.need_route = false;
                pl.fired = false;
                self.start_clocks(p);
            }
            self.platforms[p as usize].thrusting = true;
            self.set_state(p, State::OnPath);
            return self.watch_flight(p);
        }
        pl.need_route = true;
        if goal == pl.at {
            pl.standing = true;
            pl.need_route = false;
            pl.fired = false;
            self.start_clocks(p);
            self.set_state(p, State::Waiting);
            return self.enqueue(p);
        }
        pl.standing = false;
        let at = pl.at;
        let node = pl.node;
        let Some(route) = self.map.next_route(at, goal, force) else { return self.no_path(p, query) };
        if self.nodes[node as usize].inbound > 0 {
            return self.set_state(p, State::Leaving);
        }
        if query.thrust(PlatformId(p)) == 0 {
            return self.set_state(p, State::NoThrust);
        }
        self.depart(p, route);
    }

    fn no_path(&mut self, p: u32, query: &impl Query) {
        self.set_state(p, State::NoPath);
        if !self.platforms[p as usize].fired && self.interrupt(p, true, query) {
            self.platforms[p as usize].fired = true;
            self.platforms[p as usize].need_route = true;
            self.enqueue(p);
        }
    }

    fn start_clocks(&mut self, p: u32) {
        let pl = &mut self.platforms[p as usize];
        (pl.since, pl.activity, pl.damage) = (self.now, self.now, 0);
    }

    fn depart(&mut self, p: u32, route: RouteId) {
        // The field was at rest up to the last tick.
        self.fields[p as usize].settle(self.now - 1);
        self.fields[p as usize].due = Tick::MAX;
        let from = self.platforms[p as usize].at;
        self.move_node(self.platforms[p as usize].node, LocationId::NONE);
        self.platforms[p as usize].at = LocationId::NONE;
        self.enter(p, route, from, 0);
        let pl = &mut self.platforms[p as usize];
        pl.speed = 0;
        pl.need_route = false;
        pl.fired = false;
        pl.thrusting = true;
        self.start_clocks(p);
        if let Err(i) = self.flying.binary_search(&p) {
            self.flying.insert(i, p);
        }
        self.out.effects.push(Effect::Departed { platform: PlatformId(p), from, route });
        self.set_state(p, State::OnPath);
        self.watch_flight(p);
    }

    /// Conditions that apply on the way are looked at from the next tick on.
    fn watch_flight(&mut self, p: u32) {
        if self.flies_until(p) {
            self.enqueue(p);
        }
    }

    /// Puts a platform on `route`, `over` past its end at `from`.
    fn enter(&mut self, p: u32, route: RouteId, from: LocationId, over: i64) {
        let r = &self.map.routes[route.idx()];
        let pl = &mut self.platforms[p as usize];
        pl.route = route;
        pl.forward = r.from == from;
        pl.last = from;
        let over = over.min(r.end());
        pl.pos = if pl.forward { over } else { r.end() - over };
        pl.property_step = if pl.forward { 0 } else { self.tuning.property_steps };
    }

    /// A platform reached `end`: goes on, or stops there.
    pub(crate) fn reach_end(&mut self, p: u32, end: LocationId, over: i64) {
        let pl = &self.platforms[p as usize];
        let came_from = if pl.forward { self.map.routes[pl.route.idx()].from } else { self.map.routes[pl.route.idx()].to };
        let goal = pl.sched.records.get(pl.cur as usize).filter(|_| pl.thrusting).map(|r| r.to);
        if let Some(goal) = goal.filter(|&g| g != end && end != came_from) {
            if let Some(route) = self.map.next_route(end, goal, ForceId(pl.force)) {
                self.platforms[p as usize].trips += 1;
                self.out.effects.push(Effect::Passed { platform: PlatformId(p), location: end });
                self.report_local(p, end);
                self.enter(p, route, end, over);
                return;
            }
        }
        let pl = &mut self.platforms[p as usize];
        pl.trips += (end != came_from) as u32;
        (pl.route, pl.pos, pl.speed) = (RouteId::NONE, 0, 0);
        (pl.at, pl.last) = (end, end);
        pl.thrusting = false;
        pl.standing = goal == Some(end) && !pl.need_route;
        pl.need_route = !pl.standing;
        self.start_clocks(p);
        let i = self.flying.binary_search(&p).expect("it was flying");
        self.flying.remove(i);
        self.out.effects.push(Effect::Arrived { platform: PlatformId(p), location: end });
        self.report_local(p, end);
        let state = match self.platforms[p as usize].paused {
            true => State::Paused,
            false => State::Waiting,
        };
        self.move_node(self.platforms[p as usize].node, end);
        self.set_state(p, state);
        self.enqueue(p);
    }

    // ---- conditions ----

    /// Evaluates an "or" of "and" groups. An empty list holds.
    fn holds(&self, p: u32, list: &[Wait], failed: bool, query: &impl Query) -> bool {
        let mut group = true;
        for (i, w) in list.iter().enumerate() {
            if w.or && i > 0 {
                if group {
                    return true;
                }
                group = true;
            }
            group = group && self.cond(p, &w.cond, failed, query);
        }
        group
    }

    fn cond(&self, p: u32, cond: &Cond, failed: bool, query: &impl Query) -> bool {
        let pl = &self.platforms[p as usize];
        let hub = &self.nodes[pl.node as usize];
        let here = |w: &&Request| w.from.is_none() || w.from == pl.at;
        match *cond {
            Cond::Time(n) => self.now - pl.since >= n as u64,
            Cond::Inactivity(n) => self.now - pl.activity >= n as u64,
            Cond::Damage(n) => pl.damage >= n as u64,
            Cond::NoPath => failed,
            Cond::At(l) => pl.at == l,
            Cond::NotAt(l) => pl.at != l,
            Cond::Request(k) => hub.wants.iter().filter(|w| w.key == k).all(|w| hub.have(k) >= w.count),
            Cond::NoRequest(k) => hub.wants.iter().any(|w| w.key == k && hub.have(k) < w.count),
            Cond::AllRequests => hub.wants.iter().filter(here).all(|w| hub.have(w.key) >= w.count),
            Cond::AnyRequestShort => hub.wants.iter().filter(here).any(|w| hub.have(w.key) < w.count),
            Cond::AnyRequestZero => hub.wants.iter().filter(here).any(|w| w.count > 0 && hub.have(w.key) == 0),
            Cond::AnyImportZero(l) => {
                let l = if l.is_none() { pl.at } else { l };
                hub.wants.iter().any(|w| w.from == l && w.count > 0 && hub.have(w.key) == 0)
            }
            _ => query.check(PlatformId(p), cond),
        }
    }

    /// Sleeps until a timer of the current conditions runs out or the platform
    /// is touched.
    fn wait_on(&mut self, p: u32) {
        let pl = &self.platforms[p as usize];
        let at = pl.sched.records[pl.cur as usize].wait.iter().filter_map(|w| match w.cond {
            Cond::Time(n) => Some(pl.since + n as u64),
            Cond::Inactivity(n) => Some(pl.activity + n as u64),
            _ => None,
        });
        let due = at.filter(|&t| t > self.now).min().unwrap_or(Tick::MAX);
        self.arm(p, due);
    }

    /// Moves on to the next record. False if there is nowhere else to go.
    fn advance(&mut self, p: u32, query: &impl Query) -> bool {
        let pl = &mut self.platforms[p as usize];
        let i = pl.cur as usize;
        let temporary = pl.sched.records[i].temporary;
        if temporary {
            pl.sched.records.remove(i);
        } else {
            pl.cur += 1;
        }
        let n = pl.sched.records.len();
        if pl.cur as usize >= n {
            pl.cur = 0;
        }
        if !self.interrupt(p, false, query) && n == 1 && !temporary {
            return false;
        }
        self.platforms[p as usize].need_route = true;
        true
    }

    /// Inserts the records of the first interrupt whose conditions hold.
    fn interrupt(&mut self, p: u32, failed: bool, query: &impl Query) -> bool {
        let pl = &self.platforms[p as usize];
        let inside = pl.sched.records.get(pl.cur as usize).is_some_and(|r| r.by_interrupt);
        let hit = pl.sched.interrupts.iter().position(|i| {
            (!inside || i.inside_interrupt) && !i.when.is_empty() && !i.targets.is_empty() && self.holds(p, &i.when, failed, query)
        });
        let Some(hit) = hit else { return false };
        let pl = &mut self.platforms[p as usize];
        if inside {
            // The records of the interrupt it was in are given up.
            let before = pl.sched.records[..pl.cur as usize].iter().filter(|r| r.by_interrupt).count();
            pl.cur -= before as u32;
            pl.sched.records.retain(|r| !r.by_interrupt);
        }
        let at = pl.cur as usize;
        let new = pl.sched.interrupts[hit].targets.clone().into_iter();
        pl.sched.records.splice(at..at, new.map(|r| Record { temporary: true, by_interrupt: true, ..r }));
        true
    }
}
