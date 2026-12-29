//! What a robot does next, and when.
//!
//! `think` starts the next activity of a robot that has just ended one. An
//! activity is ended by its wake-up (`fire`) or from outside (`settle`, which
//! works out where the robot is now, and `leave`, which gives up its place at a
//! port).

use crate::math::{along, dist, dist2};
use crate::near::Item;
use crate::*;

/// FIFOs of a port. The first two hold docked robots per kind.
const PAD_QUEUE: usize = 2;

pub(crate) fn port_item(p: u32, pos: Pos) -> Item {
    Item { owner: p, tie: p, pos, reach: 0 }
}

impl Logi {
    // ----- adding and removing -----

    /// Docks a new robot, unless the port is full.
    pub fn add_robot(&mut self, port: PortId, spec: RobotSpecId, tag: u32, energy: u64) -> Option<RobotId> {
        let p = &self.ports[port.idx()];
        if self.dock_room(port.0) == 0 {
            return None;
        }
        let (surface, force, pos, net) = (SurfaceId(p.surface), ForceId(p.force), p.pos, p.net);
        let r = self.new_robot(surface, force, pos, spec, tag, energy, net);
        self.dock(r, port.0);
        Some(RobotId(r))
    }

    /// Adds a robot in mid-air, for imports. It joins the network of the port
    /// nearest to it, stores its cargo and docks.
    #[allow(clippy::too_many_arguments)]
    pub fn add_flying_robot(
        &mut self,
        surface: SurfaceId,
        force: ForceId,
        pos: Pos,
        spec: RobotSpecId,
        tag: u32,
        energy: u64,
        cargo: Option<(Key, u32)>,
    ) -> RobotId {
        let r = self.new_robot(surface, force, pos, spec, tag, energy, NIL);
        self.comes_out(r);
        let net = self.nearest_net(surface.0, force.0, pos);
        self.move_robot(r, net);
        if let Some((key, n)) = cargo.filter(|c| c.1 > 0) {
            let rob = &mut self.robots[r as usize];
            (rob.key, rob.n, rob.phase) = (key, n, Phase::Carry as u8);
        }
        self.think(r);
        RobotId(r)
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_robot(&mut self, surface: SurfaceId, force: ForceId, pos: Pos, spec: RobotSpecId, tag: u32, energy: u64, net: u32) -> u32 {
        self.need_force(force);
        let rob = Robot {
            state: State::Hover as u8,
            phase: Phase::Idle as u8,
            divert: false,
            spec: spec.0,
            force: force.0,
            surface: surface.0,
            net,
            port: NIL,
            next: NIL,
            tag,
            from: pos,
            to: pos,
            dist: 0,
            depart: self.now,
            end: u64::MAX,
            wake: u64::MAX,
            energy: energy.min(self.robot_specs[spec.idx()].max_energy),
            key: Key::NONE,
            n: 0,
            out: 0,
            free_node: NIL,
            in_stuck: false,
        };
        let r = alloc(&mut self.robots, &mut self.free_robots, rob);
        assert!(r < CLOCK_BIT);
        self.tasks.resize(self.robots.len(), [Task::NONE; 2]);
        self.count(r, 1);
        r
    }

    /// Takes a docked robot out of its port, longest docked first.
    pub fn take_docked(&mut self, port: PortId, kind: RobotKind) -> Option<RobotId> {
        let r = self.ports[port.idx()].first[kind as usize];
        (r != NIL).then(|| {
            self.remove_robot(RobotId(r));
            RobotId(r)
        })
    }

    /// The robot is gone; what it carried is returned to the caller.
    pub fn remove_robot(&mut self, id: RobotId) -> Option<(Key, u32)> {
        let r = id.0;
        self.settle(r);
        self.forget_tasks(r);
        if self.robots[r as usize].state == State::Docked as u8 {
            self.undock(r);
        }
        self.leave(r);
        if self.robots[r as usize].free_node != NIL {
            self.near.remove(self.robots[r as usize].free_node);
            self.robots[r as usize].free_node = NIL;
        }
        self.legs.remove(r);
        self.count(r, -1);
        let rob = &mut self.robots[r as usize];
        rob.state = State::Dead as u8;
        rob.in_stuck = false;
        self.free_robots.push(r);
        (rob.n > 0).then_some((rob.key, rob.n))
    }

    fn lose(&mut self, r: u32) {
        let tag = self.robots[r as usize].tag;
        let (key, count) = self.remove_robot(RobotId(r)).unwrap_or((Key::NONE, 0));
        self.out.effects.push(Effect::Lost { robot: RobotId(r), tag, key, count });
    }

    // ----- bookkeeping -----

    #[inline]
    pub(crate) fn state(&self, r: u32) -> State {
        State::from_u8(self.robots[r as usize].state).expect("valid state")
    }
    #[inline]
    pub(crate) fn in_motion(&self, r: u32) -> bool {
        matches!(self.state(r), State::Flying | State::ToCharge | State::ToPad | State::ToDock)
    }
    pub(crate) fn count(&mut self, r: u32, by: i32) {
        let kind = self.kind(r);
        let rob = &self.robots[r as usize];
        if rob.net != NIL {
            let c = &mut self.nets[rob.net as usize].count[kind][rob.state as usize];
            *c = c.wrapping_add_signed(by);
        }
    }
    fn set_state(&mut self, r: u32, s: State) {
        self.count(r, -1);
        self.robots[r as usize].state = s as u8;
        self.count(r, 1);
    }
    pub(crate) fn move_robot(&mut self, r: u32, net: u32) {
        self.count(r, -1);
        self.robots[r as usize].net = net;
        self.count(r, 1);
        let rob = &mut self.robots[r as usize];
        let surface = if net == NIL { rob.surface } else { self.nets[net as usize].surface };
        if std::mem::replace(&mut rob.surface, surface) != surface {
            // At another height from now on.
            let (from, to) = (rob.from, rob.to);
            self.legs.insert(r, surface, from, to);
        }
        self.refresh_free(r);
    }

    /// Lists the robot as free for work, if it is.
    pub(crate) fn refresh_free(&mut self, r: u32) {
        let rob = &self.robots[r as usize];
        let [task, follow_up] = self.tasks[r as usize];
        let free = rob.net != NIL
            && rob.phase == Phase::Idle as u8
            && !task.is_some()
            && !follow_up.is_some()
            && matches!(
                self.state(r),
                State::Hover | State::ToDock | State::ToCharge | State::Waiting | State::ToPad | State::Charging
            );
        let kind = self.kind(r) as u32;
        let rob = &self.robots[r as usize];
        let (node, net) = (rob.free_node, rob.net);
        let item = Item { owner: r, tie: r, pos: rob.to, reach: rob.dist };
        let list = free.then(|| (self.nets[net as usize].lists + FREE + kind, item));
        let (node, _) = self.file(node, list);
        self.robots[r as usize].free_node = node;
        if free {
            self.mark_hot(net);
        }
    }

    fn fifo_push(&mut self, p: u32, q: usize, r: u32) {
        self.robots[r as usize].next = NIL;
        let port = &mut self.ports[p as usize];
        match std::mem::replace(&mut port.last[q], r) {
            NIL => port.first[q] = r,
            last => self.robots[last as usize].next = r,
        }
    }
    fn fifo_remove(&mut self, p: u32, q: usize, r: u32) {
        let next = std::mem::replace(&mut self.robots[r as usize].next, NIL);
        let mut before = NIL;
        let mut i = self.ports[p as usize].first[q];
        while i != r {
            before = i;
            i = self.robots[i as usize].next;
        }
        if before == NIL {
            self.ports[p as usize].first[q] = next;
        } else {
            self.robots[before as usize].next = next;
        }
        if next == NIL {
            self.ports[p as usize].last[q] = before;
        }
    }

    pub(crate) fn dock_room(&self, p: u32) -> u32 {
        let port = &self.ports[p as usize];
        let taken = port.docked[0] + port.docked[1] + port.inbound;
        self.port_specs[port.spec as usize].robot_slots.saturating_sub(taken)
    }

    fn dock(&mut self, r: u32, p: u32) {
        let kind = self.kind(r);
        self.set_state(r, State::Docked);
        self.legs.remove(r);
        let pos = self.ports[p as usize].pos;
        let rob = &mut self.robots[r as usize];
        (rob.port, rob.from, rob.to, rob.dist, rob.end, rob.wake) = (p, pos, pos, 0, u64::MAX, u64::MAX);
        rob.out = 0;
        self.ports[p as usize].docked[kind] += 1;
        self.fifo_push(p, kind, r);
        self.refresh_dock(p);
        self.refresh_free(r);
    }
    /// Notes that it is in the air from now on.
    pub(crate) fn comes_out(&mut self, r: u32) {
        self.next_seq += 1;
        self.robots[r as usize].out = self.next_seq;
    }
    /// Out of the port; the robot hovers above it.
    fn undock(&mut self, r: u32) {
        let (p, kind) = (self.robots[r as usize].port, self.kind(r));
        self.ports[p as usize].docked[kind] -= 1;
        self.fifo_remove(p, kind, r);
        self.robots[r as usize].port = NIL;
        self.comes_out(r);
        self.set_state(r, State::Hover);
        self.refresh_dock(p);
        self.room_to_dock(p);
    }
    /// Files the port under those with a robot to send.
    pub(crate) fn refresh_dock(&mut self, p: u32) {
        for kind in 0..2 {
            let port = &self.ports[p as usize];
            let (node, net) = (port.dock_node[kind], port.net);
            let list = (net != NIL && port.docked[kind] > 0)
                .then(|| (self.nets[net as usize].lists + DOCKS + kind as u32, port_item(p, port.pos)));
            let (node, first) = self.file(node, list);
            self.ports[p as usize].dock_node[kind] = node;
            if first {
                self.mark_hot(net);
            }
        }
    }
    fn room_to_dock(&mut self, p: u32) {
        // Called after each robot less.
        if self.dock_room(p) == 1 {
            self.out.effects.push(Effect::Room { port: PortId(p) });
        }
        let net = self.ports[p as usize].net;
        if net != NIL {
            self.mark_retry(net);
        }
    }

    // ----- flight -----

    /// Ends the current movement where the robot is now.
    pub(crate) fn settle(&mut self, r: u32) {
        if !self.in_motion(r) {
            return;
        }
        let (f, now, left) = (self.flight(r), self.now, self.charge_at(r, self.now));
        let rob = &mut self.robots[r as usize];
        if rob.dist > 0 {
            rob.from = along(rob.from, rob.to, rob.dist, f.covered(rob.energy, now - rob.depart));
        }
        rob.energy = left;
        (rob.to, rob.dist, rob.depart) = (rob.from, 0, now);
    }

    /// Its battery at a tick, now or later, if it goes on as it does. At a door
    /// and in the queue for a pad it uses what it needs to stay up.
    pub(crate) fn charge_at(&self, r: u32, at: u64) -> u64 {
        let rob = &self.robots[r as usize];
        let moves = self.in_motion(r);
        if moves && rob.dist > 0 {
            self.flight(r).energy_after(rob.energy, at - rob.depart)
        } else if moves || self.state(r) == State::Waiting {
            let idle = self.robot_specs[rob.spec as usize].energy_per_tick;
            rob.energy.saturating_sub(idle.saturating_mul(at - rob.depart))
        } else {
            rob.energy
        }
    }
    /// Whether it is on a leg that leads nowhere: at the door of a port.
    pub(crate) fn lingers(&self, r: u32) -> bool {
        self.robots[r as usize].dist == 0
    }
    /// A leg of no length that takes until `end`.
    fn linger(&mut self, r: u32, state: State, end: u64) {
        self.set_state(r, state);
        let rob = &mut self.robots[r as usize];
        (rob.to, rob.dist, rob.depart, rob.divert, rob.end, rob.wake) = (rob.from, 0, self.now, false, end, end);
        let (surface, at) = (rob.surface, rob.from);
        self.legs.insert(r, surface, at, at);
        self.out.wakes.push(Wake::At { at: end, token: r });
    }
    /// A robot asks for the door of a port: when it will be through.
    fn pass_door(&mut self, p: u32) -> u64 {
        let (t, now) = (self.tuning, self.now);
        let port = &mut self.ports[p as usize];
        let closed = if port.door_shut == 0 { u64::MAX } else { now.saturating_sub(port.door_shut) };
        // One that has begun to close opens from where it is.
        port.door_open = port.door_open.max(now + closed.min(t.door_ticks as u64));
        port.door_shut = port.door_open + t.door_stays as u64;
        port.door_open + t.rise_ticks as u64
    }

    /// Starts a leg from where the robot is.
    fn fly(&mut self, r: u32, to: Pos, state: State, may_divert: bool) {
        let (f, now) = (self.flight(r), self.now);
        let Robot { from, energy, .. } = self.robots[r as usize];
        let low = if state == State::Flying && may_divert { f.low_after(energy) } else { u64::MAX };
        if low == 0 && self.divert(r, to) {
            return;
        }
        let d = dist(from, to);
        let n = f.leg(energy, d).unwrap_or_else(|lost_after| lost_after.max(1));
        let divert = low > 0 && low < n;
        let end = now + if divert { low } else { n };
        let chasing = state == State::Flying && self.target_moves(r);
        let wake = if chasing { end.min(now + self.tuning.reaim_ticks.max(1) as u64) } else { end };
        self.set_state(r, state);
        let rob = &mut self.robots[r as usize];
        (rob.to, rob.dist, rob.depart, rob.divert, rob.end, rob.wake) = (to, d, now, divert, end, wake);
        let surface = rob.surface;
        self.legs.insert(r, surface, from, to);
        self.out.wakes.push(Wake::At { at: wake, token: r });
    }

    /// Continues a leg interrupted by `settle`, to the same place at a port or
    /// to wherever the task leads.
    pub(crate) fn resume(&mut self, r: u32) {
        let port = self.robots[r as usize].port;
        match self.state(r) {
            State::ToDock => self.fly(r, self.ports[port as usize].pos, State::ToDock, false),
            State::ToPad => self.fly_to_pad(r, port),
            State::ToCharge => self.approach(r, port),
            _ => return self.think(r),
        }
        self.refresh_free(r);
    }

    fn target(&self, r: u32) -> Option<Pos> {
        let t = self.tasks[r as usize][0];
        let slot = |s: u32| self.points[self.slots[s as usize].point as usize].pos;
        match (Phase::from_u8(self.robots[r as usize].phase)?, t.kind) {
            (Phase::Fetch, _) => Some(slot(t.src)),
            (Phase::Carry, 1) => Some(slot(t.dst)),
            (Phase::Carry, 2) => Some(self.jobs[t.job as usize].pos),
            _ => None,
        }
    }
    fn target_moves(&self, r: u32) -> bool {
        let t = self.tasks[r as usize][0];
        let fetch = self.robots[r as usize].phase == Phase::Fetch as u8;
        let s = if fetch { t.src } else { t.dst };
        s != NIL && self.points[self.slots[s as usize].point as usize].moving
    }

    /// Goes to charge on the way to `to`. False if it should carry on instead.
    fn divert(&mut self, r: u32, to: Pos) -> bool {
        let from = self.robots[r as usize].from;
        let Some(p) = self.charge_port(r) else { return false };
        if self.tuning.finish_if_nearer && dist2(from, to) < dist2(from, self.ports[p as usize].pos) {
            return false;
        }
        self.go_charge(r, p);
        true
    }

    // ----- charging -----

    /// The port where this robot expects to charge soonest.
    fn charge_port(&self, r: u32) -> Option<u32> {
        let (rob, f) = (&self.robots[r as usize], self.flight(r));
        if rob.net == NIL {
            return None;
        }
        let list = self.nets[rob.net as usize].lists + PORTS;
        let floor = |d: u64| ((d << 16) / f.speed, 0);
        let best = self.near.best(list, rob.from, None, floor, |i, _| {
            let (p, port) = (i.owner, &self.ports[i.owner as usize]);
            let rounds = port.claims.checked_div(port.pads.len() as u32)?;
            Some((f.ticks(dist(rob.from, i.pos)) + rounds as u64 * self.tuning.charge_round_ticks as u64, p))
        });
        best.map(|b| b.1)
    }
    fn go_charge(&mut self, r: u32, p: u32) {
        self.ports[p as usize].claims += 1;
        self.robots[r as usize].port = p;
        self.approach(r, p);
    }
    /// Flies to the edge of the port's waiting circle, if not inside already.
    fn approach(&mut self, r: u32, p: u32) {
        let (from, port) = (self.robots[r as usize].from, &self.ports[p as usize]);
        let (d, near) = (dist(from, port.pos), self.port_specs[port.spec as usize].approach);
        if d <= near {
            self.queue_for_pad(r, p);
        } else {
            self.fly(r, along(port.pos, from, d, (near as u64) << 16), State::ToCharge, false);
        }
    }
    fn queue_for_pad(&mut self, r: u32, p: u32) {
        match self.ports[p as usize].pads.iter().position(|&o| o == NIL) {
            Some(i) => {
                self.ports[p as usize].pads[i] = r;
                self.fly_to_pad(r, p);
            }
            None => {
                self.rest(r, State::Waiting);
                self.fifo_push(p, PAD_QUEUE, r);
            }
        }
    }
    fn fly_to_pad(&mut self, r: u32, p: u32) {
        let port = &self.ports[p as usize];
        let i = port.pads.iter().position(|&o| o == r).expect("a pad is reserved");
        let off = self.port_specs[port.spec as usize].pads[i];
        self.fly(r, Pos::new(port.pos.x + off.x, port.pos.y + off.y), State::ToPad, false);
    }
    /// Stays where it is, without a wake-up.
    fn rest(&mut self, r: u32, state: State) {
        self.set_state(r, state);
        let rob = &mut self.robots[r as usize];
        // No time of arrival, so that resting again changes nothing. Only waiting for a pad costs.
        let since = if state == State::Waiting { self.now } else { 0 };
        (rob.to, rob.dist, rob.depart, rob.divert) = (rob.from, 0, since, false);
        (rob.end, rob.wake) = (u64::MAX, u64::MAX);
        let (surface, at) = (rob.surface, rob.from);
        self.legs.insert(r, surface, at, at);
    }
    fn begin_charge(&mut self, r: u32, clocks: &[u64]) {
        self.rest(r, State::Charging);
        let max = self.flight(r).max;
        let rob = &mut self.robots[r as usize];
        let port = &self.ports[rob.port as usize];
        let rate = self.port_specs[port.spec as usize].charge_rate;
        let len = ((max - rob.energy) as u128 * CLOCK_ONE as u128).div_ceil(rate as u128) as u64;
        rob.end = clocks[port.clock as usize] + len.max(1);
        let (p, end) = (rob.port, rob.end);
        self.out.wakes.push(Wake::Clock { clock: port.clock, end, token: r | CLOCK_BIT });
        self.report_draw(p);
    }
    /// Microjoules per tick drawn by the pads of a port at full satisfaction.
    pub fn port_draw(&self, id: PortId) -> u64 {
        let p = &self.ports[id.idx()];
        let on = p.pads.iter().filter(|&&r| r != NIL && self.state(r) == State::Charging).count();
        on as u64 * self.port_specs[p.spec as usize].charge_rate
    }
    fn report_draw(&mut self, p: u32) {
        self.out.effects.push(Effect::Draw { port: PortId(p), rate: self.port_draw(PortId(p)) });
    }

    /// Credits a charging robot with what it got so far, before its port goes.
    pub(crate) fn stop_charge(&mut self, r: u32, clock: u64) {
        let max = self.flight(r).max;
        let rob = &mut self.robots[r as usize];
        let rate = self.port_specs[self.ports[rob.port as usize].spec as usize].charge_rate;
        let left = (rob.end.saturating_sub(clock) as u128 * rate as u128).div_ceil(CLOCK_ONE as u128) as u64;
        rob.energy = rob.energy.max(max.saturating_sub(left));
    }

    /// Gives up the robot's place at a port, or its work. It hovers.
    pub(crate) fn leave(&mut self, r: u32) {
        let (state, p) = (self.state(r), self.robots[r as usize].port);
        if state == State::Waiting {
            self.has_waited(r);
        }
        if !matches!(state, State::Hover) {
            self.set_state(r, State::Hover);
        }
        self.robots[r as usize].port = NIL;
        match state {
            State::ToDock => {
                self.ports[p as usize].inbound -= 1;
                self.room_to_dock(p);
            }
            State::ToCharge => self.ports[p as usize].claims -= 1,
            State::Waiting => {
                self.ports[p as usize].claims -= 1;
                self.fifo_remove(p, PAD_QUEUE, r);
            }
            State::ToPad | State::Charging => {
                self.ports[p as usize].claims -= 1;
                let i = self.ports[p as usize].pads.iter().position(|&o| o == r).expect("a pad is reserved");
                self.ports[p as usize].pads[i] = NIL;
                if state == State::Charging {
                    self.report_draw(p);
                }
                let next = self.ports[p as usize].first[PAD_QUEUE];
                if next != NIL {
                    self.fifo_remove(p, PAD_QUEUE, next);
                    self.ports[p as usize].pads[i] = next;
                    self.has_waited(next);
                    self.fly_to_pad(next, p);
                    self.refresh_free(next);
                }
            }
            _ => {}
        }
    }
    /// Takes what waiting for a pad cost from the battery.
    fn has_waited(&mut self, r: u32) {
        let (left, now) = (self.charge_at(r, self.now), self.now);
        let rob = &mut self.robots[r as usize];
        (rob.energy, rob.depart) = (left, now);
    }

    // ----- decisions -----

    /// Starts the next activity. The robot is settled and claims nothing.
    pub(crate) fn think(&mut self, r: u32) {
        self.take_up(r);
        match self.target(r) {
            Some(to) => self.fly(r, to, State::Flying, true),
            None if self.robots[r as usize].phase == Phase::Idle as u8 => self.go_home(r),
            None => self.stow(r),
        }
        self.refresh_free(r);
    }

    /// Turns to the task it was given last, if it has no other.
    fn take_up(&mut self, r: u32) {
        if self.robots[r as usize].phase == Phase::Idle as u8 && self.tasks[r as usize][1].is_some() {
            let next = self.tasks[r as usize][1];
            self.tasks[r as usize] = [next, Task::NONE];
            let phase = if next.src != NIL { Phase::Fetch } else { Phase::Carry };
            self.robots[r as usize].phase = phase as u8;
        }
    }

    fn go_home(&mut self, r: u32) {
        let f = self.flight(r);
        let Robot { net, energy, from, .. } = self.robots[r as usize];
        if net != NIL {
            if energy <= f.high && energy < f.max {
                if let Some(p) = self.charge_port(r) {
                    return self.go_charge(r, p);
                }
            }
            let list = self.nets[net as usize].lists + PORTS;
            let home = self.near.best(list, from, None, |d| (d * d, 0), |i, _| {
                (self.dock_room(i.owner) > 0).then(|| (dist2(from, i.pos), i.owner))
            });
            if let Some((_, p)) = home {
                self.ports[p as usize].inbound += 1;
                self.robots[r as usize].port = p;
                return self.fly(r, self.ports[p as usize].pos, State::ToDock, false);
            }
        }
        self.hover(r, State::Hover);
    }

    /// Finds storage for cargo that has no destination.
    fn stow(&mut self, r: u32) {
        let Robot { net, key, n, from, .. } = self.robots[r as usize];
        debug_assert!(n > 0);
        let store = if net == NIL { None } else { self.best_store(net, key, from) };
        let Some(p) = store else {
            self.hover(r, State::Stuck);
            // It may be here for long: let someone else do what it had booked.
            // Only now, because that may free the very room it needs.
            if self.tasks[r as usize][1].is_some() {
                self.release_task(r, 1);
            }
            return;
        };
        let dst = self.need_slot(p, key);
        let n = n.min(self.room_of_slot(dst));
        self.edit(dst, false, |v| v.inc += n);
        self.tasks[r as usize][0] = Task { kind: 1, src: NIL, dst, job: NIL, n };
        let to = self.points[p as usize].pos;
        self.fly(r, to, State::Flying, true);
    }

    fn hover(&mut self, r: u32, state: State) {
        self.rest(r, state);
        if !std::mem::replace(&mut self.robots[r as usize].in_stuck, true) {
            self.stuck.push(r);
        }
    }
    /// Somewhere to dock or to store something may have appeared.
    pub(crate) fn retry_stuck(&mut self, net: u32) {
        let mut all = std::mem::take(&mut self.stuck);
        all.sort_unstable();
        for r in all {
            let here = self.robots[r as usize].net == net;
            let rob = &mut self.robots[r as usize];
            // The entry may be left over from an earlier use of this id.
            if !std::mem::replace(&mut rob.in_stuck, false) || !matches!(self.state(r), State::Hover | State::Stuck) {
                continue;
            }
            if here {
                self.think(r);
            } else {
                self.robots[r as usize].in_stuck = true;
                self.stuck.push(r);
            }
        }
    }

    /// Gives a task to a robot chosen by `best_robot`.
    pub(crate) fn assign(&mut self, r: u32, t: Task) {
        debug_assert!(!self.tasks[r as usize][1].is_some());
        self.tasks[r as usize][1] = t;
        match self.state(r) {
            // One that has a pad or waits for one fills up first.
            State::Waiting | State::ToPad | State::Charging => return self.refresh_free(r),
            State::Docked => {
                let p = self.robots[r as usize].port;
                self.undock(r);
                self.take_up(r);
                let out = self.pass_door(p);
                self.linger(r, State::Flying, out);
                return self.refresh_free(r);
            }
            _ => {
                self.settle(r);
                self.leave(r);
            }
        }
        self.think(r);
    }

    // ----- cancelling -----

    /// Undoes the reservations of a task. The robot does not react yet.
    fn release_task(&mut self, r: u32, i: usize) {
        let t = std::mem::replace(&mut self.tasks[r as usize][i], Task::NONE);
        let picked_up = i == 0 && self.robots[r as usize].phase == Phase::Carry as u8;
        if t.src != NIL && !picked_up {
            self.edit(t.src, false, |v| v.out -= t.n);
            self.release_slot(t.src);
        }
        if t.dst != NIL {
            self.edit(t.dst, false, |v| v.inc -= t.n);
            self.release_slot(t.dst);
        }
        if t.job != NIL {
            let j = &mut self.jobs[t.job as usize];
            j.inc -= t.n;
            if j.done == j.need {
                // The site has everything, but its worker leaves: another robot
                // has to come, with empty hands.
                (j.key, j.need, j.done) = (Key::NONE, 1, 0);
            }
            self.refresh_job(t.job);
        }
        let rob = &mut self.robots[r as usize];
        if i == 0 && rob.n == 0 {
            rob.phase = Phase::Idle as u8;
        }
    }
    fn forget_tasks(&mut self, r: u32) {
        for i in [1, 0] {
            if self.tasks[r as usize][i].is_some() {
                self.release_task(r, i);
            }
        }
    }
    /// Drops a task and sends the robot elsewhere, now or once it has charged.
    pub(crate) fn cancel_task(&mut self, r: u32, i: usize) {
        self.release_task(r, i);
        if i == 0 && matches!(self.state(r), State::Flying | State::Working) {
            self.settle(r);
            self.think(r);
        } else {
            self.refresh_free(r);
        }
    }

    // ----- wake-ups -----

    pub(crate) fn fire(&mut self, r: u32, by_clock: bool, clocks: &[u64]) {
        let Some(&rob) = self.robots.get(r as usize) else { return };
        let state = self.state(r);
        let due = match state {
            State::Charging => by_clock && clocks[self.ports[rob.port as usize].clock as usize] >= rob.end,
            State::Working => !by_clock && rob.wake <= self.now,
            _ => !by_clock && rob.wake <= self.now && self.in_motion(r),
        };
        if !due {
            return;
        }
        self.work.robots_visited += 1;
        let f = self.flight(r);
        match state {
            State::Charging => {
                self.robots[r as usize].energy = f.max;
                self.leave(r);
                return self.think(r);
            }
            State::Working => return self.finish_job(r),
            _ => {}
        }
        if self.now < rob.end {
            return self.correct_course(r);
        }
        let short = f.covered(rob.energy, self.now - rob.depart) < (rob.dist as u64) << 16;
        self.settle(r);
        if rob.divert {
            self.robots[r as usize].divert = false;
            if !self.divert(r, rob.to) {
                self.fly(r, rob.to, State::Flying, false);
            }
            return self.refresh_free(r);
        }
        if short {
            return self.lose(r);
        }
        match state {
            State::ToCharge => {
                self.queue_for_pad(r, rob.port);
                self.refresh_free(r);
            }
            State::ToPad => {
                self.begin_charge(r, clocks);
                self.refresh_free(r);
            }
            // At the door first, then in.
            State::ToDock if rob.dist > 0 => {
                let inside = self.pass_door(rob.port);
                self.linger(r, State::ToDock, inside);
                self.refresh_free(r);
            }
            State::ToDock => {
                self.ports[rob.port as usize].inbound -= 1;
                self.dock(r, rob.port);
                self.out.effects.push(Effect::Docked { robot: RobotId(r), port: PortId(rob.port) });
            }
            _ => {
                let to = self.target(r).expect("flying robots have a target");
                if to != rob.to && dist(rob.to, to) > self.tuning.catch_distance {
                    self.fly(r, to, State::Flying, true);
                } else if rob.phase == Phase::Fetch as u8 {
                    self.pick_up(r);
                } else {
                    self.drop_off(r);
                }
            }
        }
    }

    fn correct_course(&mut self, r: u32) {
        let rob = self.robots[r as usize];
        if self.target(r).is_some_and(|t| t != rob.to) {
            self.settle(r);
            return self.think(r);
        }
        let wake = rob.end.min(self.now + self.tuning.reaim_ticks.max(1) as u64);
        self.robots[r as usize].wake = wake;
        self.out.wakes.push(Wake::At { at: wake, token: r });
    }

    fn pick_up(&mut self, r: u32) {
        let t = self.tasks[r as usize][0];
        let Slot { point, key, have, .. } = self.slots[t.src as usize];
        // Someone else may have emptied the chest meanwhile.
        let n = t.n.min(have);
        self.edit(t.src, true, |v| {
            v.have -= n;
            v.out -= t.n;
        });
        self.release_slot(t.src);
        let short = t.n - n;
        if short > 0 && t.dst != NIL {
            self.edit(t.dst, false, |v| v.inc -= short);
            self.release_slot(t.dst);
        } else if short > 0 {
            self.jobs[t.job as usize].inc -= short;
            self.refresh_job(t.job);
        }
        if n == 0 {
            self.tasks[r as usize][0] = Task::NONE;
            self.robots[r as usize].phase = Phase::Idle as u8;
        } else {
            self.tasks[r as usize][0].n = n;
            self.tasks[r as usize][0].src = NIL;
            let rob = &mut self.robots[r as usize];
            (rob.key, rob.n, rob.phase) = (key, n, Phase::Carry as u8);
            self.out.effects.push(Effect::Take { robot: RobotId(r), point: PointId(point), key, count: n });
        }
        self.think(r);
    }

    fn drop_off(&mut self, r: u32) {
        let t = std::mem::replace(&mut self.tasks[r as usize][0], Task::NONE);
        let Robot { key, n: cargo, tag: _, .. } = self.robots[r as usize];
        let mut left = 0;
        if t.kind == 1 {
            let point = self.slots[t.dst as usize].point;
            let n = cargo.min(self.space_of_slot(t.dst));
            self.edit(t.dst, true, |v| {
                v.inc -= t.n;
                v.have += n;
            });
            self.release_slot(t.dst);
            if n > 0 {
                self.out.effects.push(Effect::Put { robot: RobotId(r), point: PointId(point), key, count: n });
            }
            left = cargo - n;
        } else {
            let j = &mut self.jobs[t.job as usize];
            j.inc -= t.n;
            j.done += t.n;
            let (tag, job, complete) = (j.tag, JobId(t.job), j.done == j.need);
            if cargo > 0 {
                self.out.effects.push(Effect::Delivered { job, tag, key, count: cargo });
            }
            if complete {
                self.robots[r as usize].n = 0;
                self.tasks[r as usize][0] = Task { n: 0, ..t };
                let work = self.jobs[t.job as usize].work;
                if work > 0 {
                    self.rest(r, State::Working);
                    let at = self.now + work as u64;
                    let rob = &mut self.robots[r as usize];
                    (rob.end, rob.wake) = (at, at);
                    self.out.wakes.push(Wake::At { at, token: r });
                    return self.refresh_free(r);
                }
                return self.finish_job(r);
            }
        }
        let rob = &mut self.robots[r as usize];
        rob.n = left;
        if left == 0 {
            rob.phase = Phase::Idle as u8;
        }
        self.think(r);
    }

    fn finish_job(&mut self, r: u32) {
        let t = std::mem::replace(&mut self.tasks[r as usize][0], Task::NONE);
        let j = self.jobs[t.job as usize];
        self.jobs[t.job as usize].alive = false;
        self.drop_job_orders(t.job);
        self.free_jobs.push(t.job);
        self.out.effects.push(Effect::JobDone { job: JobId(t.job), tag: j.tag, robot: RobotId(r) });
        let rob = &mut self.robots[r as usize];
        (rob.key, rob.n) = (j.gives, j.gives_n);
        rob.phase = if j.gives_n > 0 { Phase::Carry } else { Phase::Idle } as u8;
        self.think(r);
    }
}
