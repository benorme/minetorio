//! Ports and the networks they form.

use crate::near::{cell_key, CELL};
use crate::robot::port_item;
use crate::*;

pub(crate) fn grid_key(surface: u16, pos: Pos) -> u64 {
    cell_key(surface as u64, pos.x.div_euclid(CELL), pos.y.div_euclid(CELL))
}

fn within(center: Pos, radius: i32, p: Pos) -> bool {
    let inside = |c: i32, v: i32| v >= c - radius && v < c + radius;
    inside(center.x, p.x) && inside(center.y, p.y)
}

/// Visits the grid cells that a square touches.
fn cells(center: Pos, radius: i32, mut f: impl FnMut(i32, i32)) {
    let c = |v: i32| v.div_euclid(CELL);
    for y in c(center.y - radius)..=c(center.y + radius) {
        for x in c(center.x - radius)..=c(center.x + radius) {
            f(x, y);
        }
    }
}

impl Logi {
    /// Builds a port. `clock` is the index of its power clock in the slice
    /// given to [`Logi::tick`]. `active`: it has power.
    #[allow(clippy::too_many_arguments)]
    pub fn add_port(&mut self, surface: SurfaceId, force: ForceId, pos: Pos, spec: PortSpecId, clock: u32, active: bool, tag: u32) -> PortId {
        self.need_force(force);
        let port = Port {
            alive: true,
            active: false,
            surface: surface.0,
            force: force.0,
            spec: spec.0,
            pos,
            tag,
            clock,
            net: NIL,
            docked: [0; 2],
            inbound: 0,
            claims: 0,
            first: [NIL; 3],
            last: [NIL; 3],
            pads: vec![NIL; self.port_specs[spec.idx()].pads.len()],
            door_open: 0,
            door_shut: 0,
            dock_node: [NIL; 2],
            port_node: NIL,
        };
        let p = alloc(&mut self.ports, &mut self.free_ports, port);
        if active {
            self.activate(p);
        }
        PortId(p)
    }

    /// Removes a port. Robots on their way to it or charging at it go
    /// elsewhere; docked ones come out as [`Effect::Lost`]. `clock` is the
    /// present value of its power clock.
    pub fn remove_port(&mut self, id: PortId, clock: u64) {
        self.deactivate(id.0, clock);
        for kind in 0..2 {
            while self.ports[id.idx()].first[kind] != NIL {
                let r = self.ports[id.idx()].first[kind];
                let tag = self.robots[r as usize].tag;
                self.remove_robot(RobotId(r));
                self.out.effects.push(Effect::Lost { robot: RobotId(r), tag, key: Key::NONE, count: 0 });
            }
        }
        self.ports[id.idx()].alive = false;
        self.free_ports.push(id.0);
    }

    /// Joins or leaves the network, as when power comes or goes. Docked robots
    /// stay inside.
    pub fn set_port_active(&mut self, id: PortId, active: bool, clock: u64) {
        match (self.ports[id.idx()].active, active) {
            (false, true) => self.activate(id.0),
            (true, false) => self.deactivate(id.0, clock),
            _ => {}
        }
    }

    /// The port moved to another power clock that reads `delta` more than its
    /// old one. Charges in progress keep the time they have left.
    pub fn set_port_clock(&mut self, id: PortId, clock: u32, delta: i64) {
        self.ports[id.idx()].clock = clock;
        for i in 0..self.ports[id.idx()].pads.len() {
            let r = self.ports[id.idx()].pads[i];
            if r != NIL && self.state(r) == State::Charging {
                let rob = &mut self.robots[r as usize];
                rob.end = rob.end.saturating_add_signed(delta);
                self.out.wakes.push(Wake::Clock { clock, end: rob.end, token: r | CLOCK_BIT });
            }
        }
    }

    fn port_radii(&self, p: u32) -> (i32, i32) {
        let s = &self.port_specs[self.ports[p as usize].spec as usize];
        (s.logistic_radius, s.construction_radius)
    }
    fn ports_near(&self, surface: u16, force: u8, center: Pos, radius: i32, mut f: impl FnMut(u32)) {
        cells(center, radius, |x, y| {
            self.port_grid.for_each(cell_key(surface as u64, x, y), |p| {
                let q = &self.ports[p as usize];
                if q.surface == surface && q.force == force {
                    f(p);
                }
            });
        });
    }
    fn neighbours(&self, p: u32) -> Vec<u32> {
        let port = &self.ports[p as usize];
        let conn = |q: u32| self.port_specs[self.ports[q as usize].spec as usize].connection_radius as i64;
        let own = conn(p);
        let mut v = vec![];
        self.ports_near(port.surface, port.force, port.pos, own as i32 + self.reach[0], |q| {
            let o = self.ports[q as usize].pos;
            let d = (o.x as i64 - port.pos.x as i64).abs().max((o.y as i64 - port.pos.y as i64).abs());
            if q != p && d <= own + conn(q) {
                v.push(q);
            }
        });
        v.sort_unstable();
        v.dedup();
        v
    }

    /// The network whose logistic area contains `pos`, or `NIL`. Areas that
    /// overlap are connected, so there is at most one.
    pub(crate) fn net_at(&self, surface: u16, force: u8, pos: Pos) -> u32 {
        let mut net = NIL;
        self.ports_near(surface, force, pos, self.reach[0], |p| {
            if within(self.ports[p as usize].pos, self.port_radii(p).0, pos) {
                net = net.min(self.ports[p as usize].net);
            }
        });
        net
    }
    /// The networks whose construction area contains the site, at most eight,
    /// lowest ids first.
    pub(crate) fn construction_nets(&self, j: &Job, out: &mut [u32; 8]) -> usize {
        let mut n = 0;
        self.ports_near(j.surface, j.force, j.pos, self.reach[1], |p| {
            let net = self.ports[p as usize].net;
            if within(self.ports[p as usize].pos, self.port_radii(p).1, j.pos) && !out[..n].contains(&net) {
                let at = out[..n].partition_point(|&m| m < net);
                if at < 8 {
                    n = (n + 1).min(8);
                    out.copy_within(at..n - 1, at + 1);
                    out[at] = net;
                }
            }
        });
        n
    }
    /// Surfaces that are the same land at other heights, each by the first of them. A robot without
    /// a network joins one at any height; everything else stays apart. Not saved: set it after loading.
    pub fn set_kin(&mut self, kin: Vec<u16>) {
        self.kin = kin;
    }
    fn kin(&self, surface: u16) -> u16 {
        self.kin.get(surface as usize).copied().unwrap_or(surface)
    }

    pub(crate) fn nearest_net(&self, surface: u16, force: u8, pos: Pos) -> u32 {
        let kin = self.kin(surface);
        let of = |p: &&Port| p.alive && p.active && self.kin(p.surface) == kin && p.force == force;
        let near = self.ports.iter().filter(of).map(|p| (math::dist2(p.pos, pos), p.net)).min();
        near.map_or(NIL, |n| n.1)
    }

    fn new_net(&mut self, surface: u16, force: u8) -> u32 {
        let n = match self.nets.iter().position(|n| !n.alive) {
            Some(n) => n as u32,
            None => {
                self.nets.push(Net {
                    alive: false,
                    surface: 0,
                    force: 0,
                    ports: 0,
                    lists: NIL,
                    ready: NIL,
                    hot: false,
                    retry: false,
                    count: [[0; 11]; 2],
                });
                self.nets.len() as u32 - 1
            }
        };
        let net = &mut self.nets[n as usize];
        (net.alive, net.surface, net.force) = (true, surface, force);
        self.equip_net(n);
        n
    }
    /// Gives a network its lists and heaps, which outlive it for the next one.
    fn equip_net(&mut self, n: u32) {
        if self.net_rows.len() <= n as usize {
            self.net_rows.resize_with(n as usize + 1, Vec::new);
        }
        if self.nets[n as usize].lists == NIL {
            self.nets[n as usize].lists = self.near.add_lists(NET_LISTS);
            self.nets[n as usize].ready = self.heaps.len() as u32;
            self.heaps.resize_with(self.heaps.len() + 2, Vec::new);
        }
    }
    fn drop_net(&mut self, n: u32) {
        for r in std::mem::take(&mut self.net_rows[n as usize]) {
            let Row { net, key, .. } = self.rows[r as usize];
            self.row_of.remove(&((net as u64) << 32 | key.0 as u64));
            self.free_rows.push(r);
        }
        self.nets[n as usize].alive = false;
        self.nets[n as usize].retry = false;
    }

    /// Moves a port's index entries to network `net`.
    fn move_port(&mut self, p: u32, net: u32) {
        let old = std::mem::replace(&mut self.ports[p as usize].net, net);
        self.regrouped |= old != net;
        if old != NIL {
            self.nets[old as usize].ports -= 1;
        }
        if net != NIL {
            self.nets[net as usize].ports += 1;
        }
        let port = &self.ports[p as usize];
        let (node, pos) = (port.port_node, port.pos);
        let list = (net != NIL).then(|| (self.nets[net as usize].lists + PORTS, port_item(p, pos)));
        self.ports[p as usize].port_node = self.file(node, list).0;
        self.refresh_dock(p);
        for kind in 0..2 {
            let mut r = self.ports[p as usize].first[kind];
            while r != NIL {
                self.move_robot(r, net);
                r = self.robots[r as usize].next;
            }
        }
    }

    fn file_port(&mut self, p: u32) {
        let port = &self.ports[p as usize];
        self.port_grid.insert(p, grid_key(port.surface, port.pos));
        let s = &self.port_specs[port.spec as usize];
        self.reach[0] = self.reach[0].max(s.logistic_radius).max(s.connection_radius);
        self.reach[1] = self.reach[1].max(s.construction_radius);
    }

    fn activate(&mut self, p: u32) {
        self.ports[p as usize].active = true;
        self.file_port(p);
        let Port { surface, force, pos, .. } = self.ports[p as usize];
        let mut nets: Vec<u32> = self.neighbours(p).iter().map(|&q| self.ports[q as usize].net).collect();
        nets.sort_unstable();
        nets.dedup();
        // The largest network keeps its id; the lowest id among equals.
        let keep = nets.iter().copied().min_by_key(|&n| (std::cmp::Reverse(self.nets[n as usize].ports), n));
        let net = keep.unwrap_or_else(|| self.new_net(surface, force));
        let gone: Vec<u32> = nets.into_iter().filter(|&n| n != net).collect();
        if !gone.is_empty() {
            let absorbed = |n: u32| n != NIL && gone.contains(&n);
            self.release_jobs_of(&gone);
            for q in 0..self.points.len() as u32 {
                if self.points[q as usize].alive && absorbed(self.points[q as usize].net) {
                    self.attach_point(q, net);
                }
            }
            for q in 0..self.ports.len() as u32 {
                if self.ports[q as usize].alive && absorbed(self.ports[q as usize].net) {
                    self.move_port(q, net);
                }
            }
            for r in 0..self.robots.len() as u32 {
                if self.state(r) != State::Dead && absorbed(self.robots[r as usize].net) {
                    self.move_robot(r, net);
                }
            }
            gone.iter().for_each(|&n| self.drop_net(n));
        }
        self.move_port(p, net);

        // What the new areas cover.
        let (logistic, construction) = self.port_radii(p);
        let mut found = vec![];
        cells(pos, logistic, |x, y| self.point_grid.for_each(cell_key(surface as u64, x, y), |q| found.push(q)));
        found.sort_unstable();
        for q in found {
            let pt = &self.points[q as usize];
            if pt.net == NIL && pt.surface == surface && pt.force == force && within(pos, logistic, pt.pos) {
                self.attach_point(q, net);
            }
        }
        for j in 0..self.jobs.len() as u32 {
            let job = &self.jobs[j as usize];
            let lost = job.alive && job.orders == NIL;
            if job.alive && job.surface == surface && job.force == force && (lost || within(pos, construction, job.pos)) {
                self.drop_job_orders(j);
                self.refresh_job(j);
            }
        }
        // Robots that had no network join; the rest may dock or charge here.
        let kin = self.kin(surface);
        for r in 0..self.robots.len() as u32 {
            let rob = &self.robots[r as usize];
            if rob.net == NIL && rob.force == force && self.kin(rob.surface) == kin {
                let home = matches!(self.state(r), State::Hover | State::Stuck | State::Flying);
                if home {
                    self.settle(r);
                    self.move_robot(r, net);
                    self.think(r);
                }
            }
        }
        self.mark_retry(net);
        self.mark_hot(net);
    }

    /// Unqueues the jobs seen by any of `nets`; `refresh_job` queues them again.
    fn release_jobs_of(&mut self, nets: &[u32]) {
        for j in 0..self.jobs.len() as u32 {
            let mut o = self.jobs[j as usize].orders;
            while o != NIL && !nets.contains(&self.job_orders[o as usize].net) {
                o = self.job_orders[o as usize].next;
            }
            if o != NIL {
                self.drop_job_orders(j);
            }
        }
    }

    fn deactivate(&mut self, p: u32, clock: u64) {
        if !std::mem::replace(&mut self.ports[p as usize].active, false) {
            return;
        }
        let old = self.ports[p as usize].net;
        let Port { surface, force, .. } = self.ports[p as usize];
        let around = self.neighbours(p);
        self.port_grid.remove(p);
        self.release_jobs_of(&[old]);
        self.move_port(p, NIL);

        // The pieces that are left, each in the order it was walked.
        let mut pieces: Vec<Vec<u32>> = vec![];
        for q in around {
            if pieces.iter().any(|c| c.contains(&q)) {
                continue;
            }
            let mut piece = vec![q];
            let mut seen = vec![false; self.ports.len()];
            seen[q as usize] = true;
            let mut i = 0;
            while i < piece.len() {
                for n in self.neighbours(piece[i]) {
                    if !std::mem::replace(&mut seen[n as usize], true) {
                        piece.push(n);
                    }
                }
                i += 1;
            }
            piece.sort_unstable();
            pieces.push(piece);
        }
        // The largest keeps the id, the lowest port among equals.
        pieces.sort_unstable_by_key(|c| (std::cmp::Reverse(c.len()), c[0]));
        let mut nets = vec![];
        for (i, piece) in pieces.iter().enumerate() {
            let net = if i == 0 { old } else { self.new_net(surface, force) };
            nets.push(net);
            if i > 0 {
                piece.iter().for_each(|&q| self.move_port(q, net));
            }
        }

        for q in 0..self.points.len() as u32 {
            let pt = self.points[q as usize];
            if pt.alive && pt.net == old {
                let net = self.net_at(surface, force, pt.pos);
                if net != old {
                    self.attach_point(q, net);
                }
            }
        }
        let crew: Vec<u32> = (0..self.robots.len() as u32)
            .filter(|&r| self.robots[r as usize].net == old || self.robots[r as usize].port == p)
            .filter(|&r| !matches!(self.state(r), State::Dead | State::Docked))
            .collect();
        for &r in &crew {
            let rob = &self.robots[r as usize];
            // Where its port is, else where its task leads, else the nearest.
            let of_slot = |s: u32| if s == NIL { NIL } else { self.points[self.slots[s as usize].point as usize].net };
            let t = self.tasks[r as usize][0];
            let end = if rob.phase == Phase::Fetch as u8 { t.src } else { t.dst };
            let mut net = if rob.port != NIL && rob.port != p { self.ports[rob.port as usize].net } else { of_slot(end) };
            if net == NIL && nets.len() > 1 {
                let pos = self.position(r);
                let nearest = |c: &Vec<u32>| c.iter().map(|&q| (math::dist2(self.ports[q as usize].pos, pos), q)).min();
                let (i, _) = pieces.iter().enumerate().min_by_key(|(_, c)| nearest(c)).expect("two pieces or more");
                net = nets[i];
            }
            if net == NIL {
                net = nets.first().copied().unwrap_or(NIL);
            }
            self.move_robot(r, net);
        }
        // Everyone at or heading for the port moves on.
        for &r in &crew {
            if self.robots[r as usize].port == p {
                if self.state(r) == State::Charging {
                    self.stop_charge(r, clock);
                }
                self.settle(r);
                // With its place goes any reason to call up the next in line.
                self.evict(r);
            }
        }
        for &r in &crew {
            for i in [1, 0] {
                let t = self.tasks[r as usize][i];
                let net = self.robots[r as usize].net;
                let lost = |s: u32| s != NIL && self.points[self.slots[s as usize].point as usize].net != net;
                if t.is_some() && (lost(t.src) || lost(t.dst) || net == NIL) {
                    self.cancel_task(r, i);
                }
            }
        }
        for &r in &crew {
            if self.state(r) == State::Hover {
                self.think(r);
            }
        }
        for j in 0..self.jobs.len() as u32 {
            self.refresh_job(j);
        }
        if pieces.is_empty() {
            self.drop_net(old);
        }
        for n in nets {
            self.mark_retry(n);
            self.mark_hot(n);
        }
    }

    /// Like `leave`, for a port that takes nobody in any more.
    fn evict(&mut self, r: u32) {
        let p = self.robots[r as usize].port;
        // Empty the queue first so that a freed pad finds nobody waiting.
        while self.ports[p as usize].first[2] != NIL {
            let w = self.ports[p as usize].first[2];
            self.leave(w);
        }
        if self.robots[r as usize].port == p {
            self.leave(r);
        }
    }

    // ----- loading -----

    /// Rebuilds everything that is not saved.
    pub(crate) fn rebuild(&mut self) {
        self.refresh_flights();
        for n in 0..self.nets.len() as u32 {
            let net = &mut self.nets[n as usize];
            (net.lists, net.ready) = (NIL, NIL);
            self.equip_net(n);
        }
        self.points.iter_mut().for_each(|p| p.node = NIL);
        for s in &mut self.slots {
            (s.row, s.supply_node, s.has_node, s.heap) = (NIL, NIL, NIL, NIL);
        }
        for s in 0..self.slots.len() as u32 {
            let v = self.slots[s as usize];
            if v.point != NIL {
                let stack = self.stack(v.key);
                self.points[v.point as usize].reserved += (v.have + v.inc).div_ceil(stack) - v.have.div_ceil(stack);
            }
        }
        for r in 0..self.robots.len() as u32 {
            self.robots[r as usize].free_node = NIL;
            if self.state(r) == State::Dead {
                continue;
            }
            self.count(r, 1);
            let Robot { surface, from, to, .. } = self.robots[r as usize];
            match self.state(r) {
                State::Docked => continue,
                State::Hover | State::Stuck => {
                    self.robots[r as usize].in_stuck = true;
                    self.stuck.push(r);
                }
                _ => {}
            }
            self.legs.insert(r, surface, from, to);
            self.refresh_free(r);
        }
        for p in 0..self.ports.len() as u32 {
            let port = &mut self.ports[p as usize];
            (port.dock_node, port.port_node) = ([NIL; 2], NIL);
            if port.alive && port.active {
                self.file_port(p);
                let net = self.ports[p as usize].net;
                self.nets[net as usize].ports += 1;
                let list = Some((self.nets[net as usize].lists + PORTS, port_item(p, self.ports[p as usize].pos)));
                self.ports[p as usize].port_node = self.file(NIL, list).0;
                self.refresh_dock(p);
            }
        }
        for p in 0..self.points.len() as u32 {
            let pt = self.points[p as usize];
            if pt.alive {
                self.point_grid.insert(p, grid_key(pt.surface, pt.pos));
                self.points[p as usize].net = NIL;
                self.attach_point(p, pt.net);
            }
        }
        for j in 0..self.jobs.len() as u32 {
            self.jobs[j as usize].orders = NIL;
            self.refresh_job(j);
        }
        for n in 0..self.nets.len() as u32 {
            if self.nets[n as usize].alive {
                self.mark_retry(n);
                self.mark_hot(n);
            }
        }
    }
}
