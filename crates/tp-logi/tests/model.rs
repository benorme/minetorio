//! Random play against a naive reference: it moves every robot and drains its
//! battery every tick, counts every charge down tick by tick, and finds every
//! source, store, port, robot and order by looking at all of them. After every
//! tick each robot must be in the same place with the same energy, cargo and
//! state, and the same effects must have happened in the same order.
//!
//! The reference takes ids from the crate, including network ids; which ports
//! form a network is checked in `unit.rs`.

mod common;
use common::*;
use std::collections::{BTreeMap, VecDeque};
use tp_base::*;
use tp_logi::*;

type P = u32;

/// Buffers are served after all that ask for themselves.
const LATE: u64 = 1 << 40;

#[derive(Clone, Copy, Default)]
struct Item {
    have: u32,
    out: u32,
    inc: u32,
    want: u32,
    seq: u64,
}

#[derive(Clone)]
struct RPoint {
    spec: PointSpec,
    net: NetId,
    free: u32,
    items: BTreeMap<Key, Item>,
}

#[derive(Clone)]
struct RPort {
    pos: Pos,
    clock: usize,
    net: NetId,
    docked: [VecDeque<u32>; 2],
    queue: VecDeque<u32>,
    pads: Vec<Option<u32>>,
    /// Ticks the door still takes to open, those it then stays, and how far it
    /// has closed since.
    opens: u64,
    stays: u64,
    closed: u64,
}

#[derive(Clone, Copy)]
struct RJob {
    pos: Pos,
    key: Option<Key>,
    need: u32,
    inc: u32,
    done: u32,
    gives: Option<(Key, u32)>,
    work: u32,
    seq: u64,
    tag: u32,
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum To {
    Chest(P),
    Site(u32),
}

#[derive(Clone, Copy, PartialEq, Debug)]
struct RTask {
    src: Option<P>,
    dst: To,
    key: Option<Key>,
    n: u32,
}

#[derive(Clone)]
struct RRobot {
    kind: usize,
    net: NetId,
    state: State,
    port: u32,
    from: Pos,
    to: Pos,
    /// 1/65536 units flown of this leg, and ticks spent on it.
    flown: u64,
    ticks: u64,
    may_divert: bool,
    out: u64,
    /// Ticks still to spend at the door of a port.
    door: Option<u64>,
    energy: u64,
    /// Clock units of charge, or ticks of work, still to come.
    left: u64,
    carrying: bool,
    task: Option<RTask>,
    then: Option<RTask>,
    cargo: Option<(Key, u32)>,
}

struct Reference {
    now: Tick,
    outs: u64,
    seq: u64,
    bonus: Bonus,
    points: BTreeMap<P, RPoint>,
    ports: Vec<RPort>,
    robots: Vec<RRobot>,
    jobs: BTreeMap<u32, RJob>,
    log: Vec<Effect>,
}

fn d2(a: Pos, b: Pos) -> u64 {
    let (x, y) = ((a.x - b.x) as i64, (a.y - b.y) as i64);
    (x * x + y * y) as u64
}
fn length(a: Pos, b: Pos) -> u64 {
    let v = d2(a, b);
    let mut r = f2i((v as f64).sqrt()) as u64;
    while r * r > v {
        r -= 1;
    }
    while (r + 1) * (r + 1) <= v {
        r += 1;
    }
    r
}
fn part(a: Pos, b: Pos, q: u64) -> Pos {
    let whole = length(a, b) << 16;
    if q >= whole {
        return b;
    }
    let f = |a: i32, b: i32| a + ((b - a) as i128 * q as i128 / whole as i128) as i32;
    Pos::new(f(a.x, b.x), f(a.y, b.y))
}

impl Reference {
    fn speed(&self, kind: usize) -> u64 {
        (robot_specs()[kind].speed * (65536 + self.bonus.speed as u64)) >> 16
    }
    fn payload(&self, kind: usize) -> u32 {
        (robot_specs()[kind].payload + self.bonus.payload).min(robot_specs()[kind].max_payload)
    }
    fn drain(&self, kind: usize) -> u64 {
        let s = robot_specs()[kind];
        s.energy_per_tick + ((s.energy_per_tile * self.speed(kind)) >> 24)
    }
    fn low(kind: usize) -> u64 {
        let s = robot_specs()[kind];
        (s.max_energy * s.min_to_charge as u64) >> 16
    }
    fn flight_ticks(&self, kind: usize, a: Pos, b: Pos) -> u64 {
        (length(a, b) << 16).div_ceil(self.speed(kind)).max(1)
    }

    // Chests.
    fn item(&self, p: P, k: Key) -> Item {
        self.points[&p].items.get(&k).copied().unwrap_or_default()
    }
    fn avail(&self, p: P, k: Key) -> u32 {
        let i = self.item(p, k);
        if self.points[&p].spec.mode == Mode::Requester {
            0
        } else {
            i.have.saturating_sub(i.out)
        }
    }
    fn need(&self, p: P, k: Key) -> u32 {
        let i = self.item(p, k);
        i.want.saturating_sub(i.have + i.inc)
    }
    fn room(&self, p: P, k: Key) -> u32 {
        let pt = &self.points[&p];
        let reserved: u32 = pt.items.iter().map(|(&k, i)| stacks(k, i.have + i.inc) - stacks(k, i.have)).sum();
        let i = self.item(p, k);
        let size = STACKS[k.item().idx()];
        if pt.free < reserved {
            return 0;
        }
        stacks(k, i.have + i.inc) * size - (i.have + i.inc) + pt.free.saturating_sub(reserved) * size
    }
    /// Changes an item and gives its order an age if there is a new one.
    fn edit(&mut self, p: P, k: Key, moved: bool, f: impl FnOnce(&mut Item)) {
        let pt = self.points.get_mut(&p).unwrap();
        let i = pt.items.entry(k).or_default();
        let old = stacks(k, i.have);
        f(i);
        if moved {
            pt.free = pt.free + old - stacks(k, i.have);
        }
        let mode = pt.spec.mode;
        let push = mode == Mode::Active && self.avail(p, k) > 0;
        let order = push || self.need(p, k) > 0;
        let i = self.points.get_mut(&p).unwrap().items.get_mut(&k).unwrap();
        if order && i.seq == 0 {
            self.seq += 1;
            i.seq = self.seq + if mode == Mode::Buffer { LATE } else { 0 };
        } else if !order {
            i.seq = 0;
        }
    }

    // Choices.
    fn source(&self, net: NetId, k: Key, from: Pos, buffers: bool) -> Option<P> {
        let class = |m: Mode| match m {
            Mode::Active => 0,
            Mode::Storage => 1,
            Mode::Buffer => 2,
            Mode::Passive => 3,
            Mode::Requester => 9,
        };
        self.points
            .iter()
            .filter(|(&p, pt)| pt.net == net && self.avail(p, k) > 0 && (buffers || pt.spec.mode != Mode::Buffer))
            .map(|(&p, pt)| (class(pt.spec.mode), d2(pt.spec.pos, from), p))
            .min()
            .map(|c| c.2)
    }
    fn store(&self, net: NetId, k: Key, from: Pos) -> Option<P> {
        let rank = |p: P, pt: &RPoint| {
            let f = pt.spec.filter;
            if pt.net != net || pt.spec.mode != Mode::Storage || self.room(p, k) == 0 {
                None
            } else if f == k {
                Some(0)
            } else if f.is_some() {
                // An any-quality filter needs an empty stack.
                let reserved: u32 = pt.items.iter().map(|(&k, i)| stacks(k, i.have + i.inc) - stacks(k, i.have)).sum();
                (f == Key::any_quality(k.item()) && pt.free > reserved).then_some(1)
            } else if self.avail(p, k) > 0 {
                Some(2)
            } else {
                let reserved: u32 = pt.items.iter().map(|(&k, i)| stacks(k, i.have + i.inc) - stacks(k, i.have)).sum();
                (pt.free > reserved).then_some(3)
            }
        };
        let all = self.points.iter().filter_map(|(&p, pt)| Some((rank(p, pt)?, d2(pt.spec.pos, from), p)));
        all.min().map(|c| c.2)
    }
    fn robot_for(&self, net: NetId, kind: usize, at: Pos) -> Option<u32> {
        let docks = self.ports.iter().enumerate().filter(|(_, p)| p.net == net);
        let home = docks.filter_map(|(i, p)| Some((d2(p.pos, at), i, *p.docked[kind].front()?))).min();
        // In the air without work: where, who, and whether it charges first.
        let free = self.robots.iter().enumerate().filter_map(|(i, r)| {
            let idle = r.net == net && r.kind == kind && r.task.is_none() && r.then.is_none() && r.cargo.is_none();
            let pads = matches!(r.state, State::Waiting | State::ToPad | State::Charging);
            let flies = matches!(r.state, State::Hover | State::ToDock | State::ToCharge);
            (idle && (pads || flies)).then(|| (part(r.from, r.to, r.flown), r, i as u32, pads))
        });
        if let Some((near, _, first)) = home {
            let near = free.filter(|f| d2(f.0, at) < near && (f.3 || f.1.energy >= Self::low(kind)));
            return Some(near.map(|f| (f.1.out, f.2)).min().map_or(first, |f| f.1));
        }
        let ways = free.map(|(pos, r, i, pads)| {
            let mut way = length(pos, at);
            if pads {
                way += (300 * self.speed(kind)) >> 16;
            } else if r.energy < Self::low(kind) {
                way = way * 150 / 100;
            }
            (way / 256, r.out, i)
        });
        ways.min().map(|w| w.2)
    }
    fn advance(&self, kind: usize, q: u64, e: u64) -> (u64, u64) {
        if e > 0 {
            (q + self.speed(kind), e.saturating_sub(self.drain(kind)))
        } else {
            (q + ((self.speed(kind) * robot_specs()[kind].slow_ratio as u64) >> 16), 0)
        }
    }

    // Robots.
    fn land(&mut self, r: u32) {
        let v = &mut self.robots[r as usize];
        v.from = part(v.from, v.to, v.flown);
        (v.to, v.flown, v.ticks, v.door) = (v.from, 0, 0, None);
    }
    /// Through the door of a port, which opens for whoever asks.
    fn pass_door(&mut self, r: u32, p: u32, state: State) {
        let port = &mut self.ports[p as usize];
        if port.opens == 0 && port.stays == 0 {
            port.opens = port.closed;
        }
        (port.stays, port.closed) = (15, 0);
        let opens = port.opens;
        let v = &mut self.robots[r as usize];
        (v.to, v.flown, v.ticks, v.may_divert) = (v.from, 0, 0, false);
        (v.state, v.door) = (state, Some(opens + 17));
    }
    fn fly(&mut self, r: u32, to: Pos, state: State, may_divert: bool) {
        let v = &self.robots[r as usize];
        let may_divert = may_divert && state == State::Flying;
        let already_low = v.energy < Self::low(v.kind);
        if may_divert && already_low && self.divert(r) {
            return;
        }
        let v = &mut self.robots[r as usize];
        (v.to, v.flown, v.ticks, v.state) = (to, 0, 0, state);
        v.may_divert = may_divert && !already_low;
    }
    fn charge_port(&self, r: u32) -> Option<u32> {
        let v = &self.robots[r as usize];
        let claims = |p: u32| {
            let at = |s| matches!(s, State::ToCharge | State::Waiting | State::ToPad | State::Charging);
            self.robots.iter().filter(|q| q.port == p && at(q.state)).count() as u64
        };
        let ports = self.ports.iter().enumerate().filter(|(_, p)| p.net == v.net);
        let cost = ports.map(|(i, p)| {
            (self.flight_ticks(v.kind, v.from, p.pos) + claims(i as u32) / p.pads.len() as u64 * 300, i as u32)
        });
        cost.min().map(|c| c.1)
    }
    fn divert(&mut self, r: u32) -> bool {
        match self.charge_port(r) {
            Some(p) => {
                self.go_charge(r, p);
                true
            }
            _ => false,
        }
    }
    fn go_charge(&mut self, r: u32, p: u32) {
        self.robots[r as usize].port = p;
        let (from, port) = (self.robots[r as usize].from, self.ports[p as usize].pos);
        let near = port_spec().approach as u64;
        if length(from, port) <= near {
            self.queue(r, p);
        } else {
            self.fly(r, part(port, from, near << 16), State::ToCharge, false);
        }
    }
    fn queue(&mut self, r: u32, p: u32) {
        match self.ports[p as usize].pads.iter().position(|o| o.is_none()) {
            Some(i) => self.send_to_pad(r, p, i),
            None => {
                self.ports[p as usize].queue.push_back(r);
                self.robots[r as usize].state = State::Waiting;
            }
        }
    }
    fn send_to_pad(&mut self, r: u32, p: u32, i: usize) {
        self.ports[p as usize].pads[i] = Some(r);
        let (c, o) = (self.ports[p as usize].pos, port_spec().pads[i]);
        self.fly(r, Pos::new(c.x + o.x, c.y + o.y), State::ToPad, false);
    }
    fn draw(&mut self, p: u32) {
        let on = |r: &RRobot| r.port == p && r.state == State::Charging;
        let rate = self.robots.iter().filter(|r| on(r)).count() as u64 * port_spec().charge_rate;
        self.log.push(Effect::Draw { port: PortId(p), rate });
    }
    fn target(&self, r: u32) -> Option<Pos> {
        let v = &self.robots[r as usize];
        let t = v.task?;
        Some(match (v.carrying, t.dst) {
            (false, _) => self.points[&t.src?].spec.pos,
            (_, To::Chest(p)) => self.points[&p].spec.pos,
            (_, To::Site(j)) => self.jobs[&j].pos,
        })
    }
    fn think(&mut self, r: u32) {
        let v = &mut self.robots[r as usize];
        if !v.carrying && v.task.is_none() {
            v.task = v.then.take();
            v.carrying = v.task.is_some_and(|t| t.src.is_none());
        }
        if let Some(to) = self.target(r) {
            return self.fly(r, to, State::Flying, true);
        }
        let v = self.robots[r as usize].clone();
        let Some((k, n)) = v.cargo else { return self.go_home(r) };
        match self.store(v.net, k, v.from) {
            Some(p) => {
                let n = n.min(self.room(p, k));
                self.edit(p, k, false, |i| i.inc += n);
                self.robots[r as usize].task = Some(RTask { src: None, dst: To::Chest(p), key: Some(k), n });
                self.fly(r, self.points[&p].spec.pos, State::Flying, true);
            }
            None => {
                if self.robots[r as usize].then.is_some() {
                    self.release(r, true);
                }
                self.robots[r as usize].state = State::Stuck;
            }
        }
    }
    fn go_home(&mut self, r: u32) {
        let v = self.robots[r as usize].clone();
        let s = robot_specs()[v.kind];
        if v.energy <= (s.max_energy * s.max_to_charge as u64) >> 16 {
            if let Some(p) = self.charge_port(r) {
                return self.go_charge(r, p);
            }
        }
        let taken = |i: usize| {
            let p = &self.ports[i];
            let coming = self.robots.iter().filter(|q| q.port == i as u32 && q.state == State::ToDock).count();
            (p.docked[0].len() + p.docked[1].len() + coming) as u32
        };
        let open = (0..self.ports.len()).filter(|&i| self.ports[i].net == v.net && taken(i) < port_spec().robot_slots);
        match open.map(|i| (d2(v.from, self.ports[i].pos), i)).min() {
            Some((_, i)) => {
                self.robots[r as usize].port = i as u32;
                self.fly(r, self.ports[i].pos, State::ToDock, false);
            }
            None => self.robots[r as usize].state = State::Hover,
        }
    }
    fn assign(&mut self, r: u32, t: RTask) {
        let v = &mut self.robots[r as usize];
        v.then = Some(t);
        match v.state {
            State::Charging | State::Waiting | State::ToPad => return,
            State::Docked => {
                let (p, kind) = (v.port, v.kind);
                (v.task, v.then, v.port) = (Some(t), None, u32::MAX);
                self.outs += 1;
                v.out = self.outs;
                v.carrying = t.src.is_none();
                self.ports[p as usize].docked[kind].pop_front();
                return self.pass_door(r, p, State::Flying);
            }
            _ => self.land(r),
        }
        self.robots[r as usize].port = u32::MAX;
        self.think(r);
    }
    fn release(&mut self, r: u32, second: bool) {
        let v = &mut self.robots[r as usize];
        let t = if second { v.then.take() } else { v.task.take() }.unwrap();
        let fetched = !second && v.carrying;
        if !second && v.cargo.is_none() {
            v.carrying = false;
        }
        if let (Some(p), false) = (t.src, fetched) {
            self.edit(p, t.key.unwrap(), false, |i| i.out -= t.n);
        }
        match t.dst {
            To::Chest(p) => self.edit(p, t.key.unwrap(), false, |i| i.inc -= t.n),
            To::Site(j) => {
                if let Some(j) = self.jobs.get_mut(&j) {
                    j.inc -= t.n;
                }
            }
        }
    }
    fn cancel_where(&mut self, hit: impl Fn(&RTask) -> bool) {
        for r in 0..self.robots.len() as u32 {
            if self.robots[r as usize].then.as_ref().is_some_and(&hit) {
                self.release(r, true);
            }
            if self.robots[r as usize].task.as_ref().is_some_and(&hit) {
                self.release(r, false);
                if matches!(self.robots[r as usize].state, State::Flying | State::Working) {
                    self.land(r);
                    self.think(r);
                }
            }
        }
    }

    fn pick_up(&mut self, r: u32) {
        let t = self.robots[r as usize].task.unwrap();
        let (p, k) = (t.src.unwrap(), t.key.unwrap());
        let n = t.n.min(self.item(p, k).have);
        self.edit(p, k, true, |i| {
            i.have -= n;
            i.out -= t.n;
        });
        match t.dst {
            To::Chest(d) if n < t.n => self.edit(d, k, false, |i| i.inc -= t.n - n),
            To::Site(j) => self.jobs.get_mut(&j).unwrap().inc -= t.n - n,
            _ => {}
        }
        let v = &mut self.robots[r as usize];
        if n == 0 {
            v.task = None;
        } else {
            v.task = Some(RTask { n, src: None, ..t });
            (v.cargo, v.carrying) = (Some((k, n)), true);
            self.log.push(Effect::Take { robot: RobotId(r), point: PointId(p), key: k, count: n });
        }
        self.think(r);
    }
    fn drop_off(&mut self, r: u32) {
        let t = self.robots[r as usize].task.take().unwrap();
        let cargo = self.robots[r as usize].cargo.take();
        match t.dst {
            To::Chest(p) => {
                let (k, all) = cargo.unwrap();
                let (have, size) = (self.item(p, k).have, STACKS[k.item().idx()]);
                let n = all.min(stacks(k, have) * size - have + self.points[&p].free * size);
                self.edit(p, k, true, |i| {
                    i.inc -= t.n;
                    i.have += n;
                });
                if n > 0 {
                    self.log.push(Effect::Put { robot: RobotId(r), point: PointId(p), key: k, count: n });
                }
                if n < all {
                    self.robots[r as usize].cargo = Some((k, all - n));
                }
            }
            To::Site(id) => {
                let j = self.jobs.get_mut(&id).unwrap();
                j.inc -= t.n;
                j.done += t.n;
                let j = *j;
                if let Some((key, count)) = cargo {
                    self.log.push(Effect::Delivered { job: JobId(id), tag: j.tag, key, count });
                }
                if j.done == j.need {
                    let v = &mut self.robots[r as usize];
                    v.task = Some(RTask { n: 0, ..t });
                    if j.work > 0 {
                        (v.state, v.left) = (State::Working, j.work as u64);
                        return;
                    }
                    return self.finish(r);
                }
            }
        }
        let v = &mut self.robots[r as usize];
        v.carrying = v.cargo.is_some();
        self.think(r);
    }
    fn finish(&mut self, r: u32) {
        let v = &mut self.robots[r as usize];
        let Some(RTask { dst: To::Site(id), .. }) = v.task.take() else { panic!() };
        let j = self.jobs.remove(&id).unwrap();
        (v.cargo, v.carrying) = (j.gives, j.gives.is_some());
        self.log.push(Effect::JobDone { job: JobId(id), tag: j.tag, robot: RobotId(r) });
        self.think(r);
    }

    fn covered_by(&self, j: &RJob, net: NetId) -> bool {
        let r = port_spec().construction_radius;
        let inside = |c: i32, v: i32| v >= c - r && v < c + r;
        self.ports.iter().any(|p| p.net == net && inside(p.pos.x, j.pos.x) && inside(p.pos.y, j.pos.y))
    }

    /// The oldest order that can be served now.
    fn oldest(&self, net: NetId, kind: usize) -> Option<(u64, To, Key)> {
        if kind == 1 {
            let open = self.jobs.iter().filter(|(_, j)| j.need > j.done + j.inc && self.covered_by(j, net));
            let ok = open.filter(|(_, j)| {
                j.key.is_none_or(|k| self.source(net, k, j.pos, true).is_some())
                    && j.gives.is_none_or(|(k, _)| self.store(net, k, j.pos).is_some())
            });
            return ok.map(|(&i, j)| (j.seq, To::Site(i), Key::NONE)).min_by_key(|o| o.0);
        }
        let all = self.points.iter().filter(|(_, p)| p.net == net);
        let all = all.flat_map(|(&p, pt)| pt.items.iter().map(move |(&k, i)| (i.seq, p, k, pt)));
        let ok = all.filter(|&(seq, p, k, pt)| {
            let pos = pt.spec.pos;
            seq > 0
                && if pt.spec.mode == Mode::Active {
                    self.store(net, k, pos).is_some()
                } else {
                    let buffers = pt.spec.from_buffers && pt.spec.mode == Mode::Requester;
                    self.room(p, k) > 0 && self.source(net, k, pos, buffers).is_some()
                }
        });
        ok.map(|(seq, p, k, _)| (seq, To::Chest(p), k)).min_by_key(|o| o.0)
    }

    fn dispatch(&mut self, net: NetId, kind: usize) {
        for _ in 0..[8, 4][kind] {
            let Some((_, to, k)) = self.oldest(net, kind) else { return };
            if self.robot_for(net, kind, at(0, 0)).is_none() {
                return;
            }
            match to {
                To::Site(id) => {
                    let j = self.jobs[&id];
                    let src = j.key.map(|k| self.source(net, k, j.pos, true).unwrap());
                    let r = self.robot_for(net, kind, src.map_or(j.pos, |p| self.points[&p].spec.pos)).unwrap();
                    let mut n = j.need - j.done - j.inc;
                    if let (Some(p), Some(k)) = (src, j.key) {
                        n = n.min(self.avail(p, k)).min(self.payload(kind));
                        self.edit(p, k, false, |i| i.out += n);
                    }
                    self.jobs.get_mut(&id).unwrap().inc += n;
                    self.assign(r, RTask { src, dst: to, key: j.key, n });
                }
                To::Chest(p) => {
                    let pt = &self.points[&p];
                    let pos = pt.spec.pos;
                    let (src, dst, most) = if pt.spec.mode == Mode::Active {
                        (p, self.store(net, k, pos).unwrap(), u32::MAX)
                    } else {
                        let buffers = pt.spec.from_buffers && pt.spec.mode == Mode::Requester;
                        let most = if pt.spec.exact { self.need(p, k) } else { u32::MAX };
                        (self.source(net, k, pos, buffers).unwrap(), p, most)
                    };
                    let r = self.robot_for(net, kind, self.points[&src].spec.pos).unwrap();
                    let n = most.min(self.payload(kind)).min(self.room(dst, k));
                    self.edit(src, k, false, |i| i.out += n);
                    self.edit(dst, k, false, |i| i.inc += n);
                    // Chests take turns.
                    if self.item(p, k).seq > 0 {
                        self.points.get_mut(&p).unwrap().items.get_mut(&k).unwrap().seq = 0;
                        self.edit(p, k, false, |_| ());
                    }
                    self.assign(r, RTask { src: Some(src), dst: To::Chest(dst), key: Some(k), n });
                }
            }
        }
    }

    fn tick(&mut self, steps: &[u64]) {
        self.now += 1;
        for p in &mut self.ports {
            match (p.opens, p.stays) {
                (0, 0) => p.closed = (p.closed + 1).min(17),
                (0, _) => p.stays -= 1,
                _ => p.opens -= 1,
            }
        }
        for r in 0..self.robots.len() {
            let v = &self.robots[r];
            let idle = v.energy.saturating_sub(robot_specs()[v.kind].energy_per_tick);
            match v.state {
                State::Waiting => self.robots[r].energy = idle,
                State::Flying | State::ToCharge | State::ToPad | State::ToDock if v.from == v.to => {
                    let v = &mut self.robots[r];
                    (v.door, v.energy, v.ticks) = (v.door.map(|n| n - 1), idle, v.ticks + 1);
                }
                State::Flying | State::ToCharge | State::ToPad | State::ToDock => {
                    let (q, e) = self.advance(v.kind, v.flown, v.energy);
                    let v = &mut self.robots[r];
                    (v.flown, v.energy, v.ticks) = (q, e, v.ticks + 1);
                }
                State::Charging => {
                    let step = steps[self.ports[v.port as usize].clock];
                    self.robots[r].left = self.robots[r].left.saturating_sub(step);
                }
                State::Working => self.robots[r].left -= 1,
                _ => {}
            }
        }
        for r in 0..self.robots.len() as u32 {
            let v = self.robots[r as usize].clone();
            match v.state {
                State::Charging if v.left == 0 => {
                    let p = v.port;
                    let v = &mut self.robots[r as usize];
                    (v.energy, v.state, v.port) = (robot_specs()[v.kind].max_energy, State::Hover, u32::MAX);
                    self.draw(p);
                    let i = self.ports[p as usize].pads.iter().position(|&o| o == Some(r)).unwrap();
                    self.ports[p as usize].pads[i] = None;
                    if let Some(next) = self.ports[p as usize].queue.pop_front() {
                        self.send_to_pad(next, p, i);
                    }
                    self.think(r);
                }
                State::Working if v.left == 0 => self.finish(r),
                State::Flying | State::ToCharge | State::ToPad | State::ToDock if v.ticks > 0 => {
                    let there = v.flown >= length(v.from, v.to) << 16;
                    if !there {
                        if v.may_divert && v.energy < Self::low(v.kind) {
                            self.land(r);
                            if !self.divert(r) {
                                self.fly(r, v.to, State::Flying, false);
                            }
                        }
                        continue;
                    }
                    if v.door.is_some_and(|n| n > 0) {
                        continue;
                    }
                    self.land(r);
                    match v.state {
                        State::ToDock if length(v.from, v.to) > 0 => self.pass_door(r, v.port, State::ToDock),
                        State::Flying if v.door.is_some() && length(v.from, self.target(r).unwrap()) > 256 => {
                            self.fly(r, self.target(r).unwrap(), State::Flying, true)
                        }
                        State::ToCharge => self.queue(r, v.port),
                        State::ToPad => {
                            let missing = robot_specs()[v.kind].max_energy - self.robots[r as usize].energy;
                            let v = &mut self.robots[r as usize];
                            v.left = (missing as u128 * CLOCK_ONE as u128).div_ceil(port_spec().charge_rate as u128) as u64;
                            v.state = State::Charging;
                            let p = v.port;
                            self.draw(p);
                        }
                        State::ToDock => {
                            self.robots[r as usize].state = State::Docked;
                            self.ports[v.port as usize].docked[v.kind].push_back(r);
                            self.log.push(Effect::Docked { robot: RobotId(r), port: PortId(v.port) });
                        }
                        _ if v.carrying => self.drop_off(r),
                        _ => self.pick_up(r),
                    }
                }
                _ => {}
            }
        }
        let mut nets: Vec<NetId> = self.ports.iter().map(|p| p.net).collect();
        nets.sort_unstable();
        nets.dedup();
        for net in nets {
            for r in 0..self.robots.len() as u32 {
                let v = &self.robots[r as usize];
                if v.net == net && matches!(v.state, State::Hover | State::Stuck) {
                    self.think(r);
                }
            }
            (0..2).for_each(|kind| self.dispatch(net, kind));
        }
    }
}

struct Totals {
    effects: usize,
    waited: usize,
    diverted: usize,
    hovered: usize,
    stuck: usize,
    working: usize,
    crawled: usize,
    follow_ups: usize,
}

fn play(seed: u64, ticks: u64, sum: &mut Totals) {
    let mut rng = Rng::new(seed);
    let mut w = World::new(2);
    let mut m = Reference {
        now: 0,
        outs: 0,
        seq: 0,
        bonus: Bonus::default(),
        points: BTreeMap::new(),
        ports: vec![],
        robots: vec![],
        jobs: BTreeMap::new(),
        log: vec![],
    };
    let span = [40, 90, 150][seed as usize % 3];
    let anywhere = |rng: &mut Rng| Pos::new(rng.below(span * 256) as i32 - 5000, rng.below(span * 256) as i32 - 5000);
    for _ in 0..2 + rng.below(9) {
        let (pos, clock) = (anywhere(&mut rng), rng.below(2));
        w.port(pos, clock);
        m.ports.push(RPort {
            pos,
            clock: clock as usize,
            net: NetId::NONE,
            docked: Default::default(),
            queue: VecDeque::new(),
            pads: vec![None; 2],
            opens: 0,
            stays: 0,
            closed: 17,
        });
    }
    for (i, p) in m.ports.iter_mut().enumerate() {
        p.net = w.logi.port_network(PortId(i as u32));
    }
    for _ in 0..rng.below(40) {
        let (p, kind) = (rng.below(m.ports.len() as u32), rng.below(3) as usize / 2);
        let energy = robot_specs()[kind].max_energy * (1 + rng.below(100) as u64) / 100;
        if let Some(r) = w.logi.add_robot(PortId(p), RobotSpecId(kind as u16), 0, energy) {
            let port = &mut m.ports[p as usize];
            assert_eq!(r.0 as usize, m.robots.len());
            port.docked[kind].push_back(r.0);
            m.robots.push(RRobot {
                kind,
                net: port.net,
                state: State::Docked,
                port: p,
                from: port.pos,
                to: port.pos,
                flown: 0,
                ticks: 0,
                may_divert: false,
                out: 0,
                energy,
                left: 0,
                carrying: false,
                task: None,
                then: None,
                door: None,
                cargo: None,
            });
        }
    }
    let items = [3, 6, 9][rng.below(3) as usize];
    let modes = [Mode::Active, Mode::Storage, Mode::Buffer, Mode::Passive, Mode::Requester];
    let add_chest = |w: &mut World, m: &mut Reference, rng: &mut Rng| {
        let mode = modes[rng.below(5) as usize];
        let spec = PointSpec {
            free_stacks: 1 + rng.below(6),
            filter: match rng.below(8) {
                0 | 1 if mode == Mode::Storage => key(rng.below(items)),
                2 if mode == Mode::Storage => Key::any_quality(key(rng.below(items)).item()),
                _ => Key::NONE,
            },
            exact: rng.below(2) == 0,
            from_buffers: rng.below(2) == 0,
            ..point(anywhere(rng), mode)
        };
        let id = w.chest(spec);
        let net = w.logi.point_network(id);
        m.points.insert(id.0, RPoint { spec, net, free: spec.free_stacks, items: BTreeMap::new() });
    };
    for _ in 0..5 + rng.below(40) {
        add_chest(&mut w, &mut m, &mut rng);
    }

    let mut satisfaction = [CLOCK_ONE; 2];
    let busy = 2 + rng.below(20);
    for t in 0..ticks {
        for _ in 0..rng.below(4) {
            if rng.below(busy) != 0 || m.points.is_empty() {
                continue;
            }
            let ids: Vec<P> = m.points.keys().copied().collect();
            let p = ids[rng.below(ids.len() as u32) as usize];
            let k = key(rng.below(items));
            match rng.below(40) {
                0 => {
                    w.logi.remove_point(PointId(p));
                    w.out.chests.remove(&PointId(p));
                    w.drain();
                    m.points.get_mut(&p).unwrap().net = NetId::NONE;
                    m.cancel_where(|t| t.src == Some(p) || t.dst == To::Chest(p));
                    m.points.remove(&p);
                }
                1 => add_chest(&mut w, &mut m, &mut rng),
                21 | 22 if m.robots.len() < 160 => {
                    // Robots arrive from elsewhere, more than can dock.
                    for _ in 0..12 {
                        let (pos, kind) = (anywhere(&mut rng), rng.below(2) as usize);
                        let cargo = (rng.below(3) == 0).then(|| (key(rng.below(items)), 1 + rng.below(3)));
                        let energy = 1 + rng.below(9_000_000) as u64;
                        let id = w.logi.add_flying_robot(SURFACE, FORCE, pos, RobotSpecId(kind as u16), 0, energy, cargo);
                        w.drain();
                        let net = m.ports.iter().map(|p| (d2(p.pos, pos), p.net)).min().unwrap().1;
                        m.robots.push(RRobot {
                            kind,
                            net,
                            state: State::Hover,
                            port: u32::MAX,
                            from: pos,
                            to: pos,
                            flown: 0,
                            ticks: 0,
                            may_divert: false,
                            out: { m.outs += 1; m.outs },
                            energy,
                            left: 0,
                            carrying: cargo.is_some(),
                            task: None,
                            then: None,
                            door: None,
                            cargo,
                        });
                        m.think(id.0);
                    }
                }
                2 => {
                    let b = Bonus { speed: rng.below(4) * 20_000, payload: rng.below(5) };
                    // Same payload rules at once; legs restart where they are.
                    w.logi.set_bonus(FORCE, b);
                    w.drain();
                    if b != m.bonus {
                        let moving = |s| matches!(s, State::Flying | State::ToCharge | State::ToPad | State::ToDock);
                        let r: Vec<u32> = (0..m.robots.len() as u32).filter(|&r| moving(m.robots[r as usize].state) && m.robots[r as usize].from != m.robots[r as usize].to).collect();
                        r.iter().for_each(|&r| m.land(r));
                        m.bonus = b;
                        for r in r {
                            let v = m.robots[r as usize].clone();
                            match v.state {
                                State::Flying => m.think(r),
                                State::ToDock => m.fly(r, m.ports[v.port as usize].pos, State::ToDock, false),
                                State::ToCharge => m.go_charge(r, v.port),
                                _ => {
                                    let i = m.ports[v.port as usize].pads.iter().position(|&o| o == Some(r)).unwrap();
                                    m.send_to_pad(r, v.port, i);
                                }
                            }
                        }
                    }
                }
                3..=9 => {
                    let some = |rng: &mut Rng, n: u32| (key(rng.below(items)), 1 + rng.below(n));
                    let needs = (rng.below(3) > 0).then(|| some(&mut rng, 3));
                    let gives = (rng.below(3) == 0).then(|| some(&mut rng, 2));
                    let spec = JobSpec {
                        surface: SURFACE,
                        force: FORCE,
                        pos: anywhere(&mut rng),
                        needs,
                        gives,
                        work: [0, 0, 25][rng.below(3) as usize],
                        tag: t as u32,
                    };
                    let j = w.logi.add_job(spec);
                    m.seq += 1;
                    let job = RJob {
                        pos: spec.pos,
                        key: needs.map(|n| n.0),
                        need: needs.map_or(1, |n| n.1),
                        inc: 0,
                        done: 0,
                        gives,
                        work: spec.work,
                        seq: m.seq,
                        tag: spec.tag,
                    };
                    assert!(m.jobs.insert(j.0, job).is_none());
                }
                10 | 11 if !m.jobs.is_empty() => {
                    let j = *m.jobs.keys().nth(rng.below(m.jobs.len() as u32) as usize).unwrap();
                    w.logi.cancel_job(JobId(j));
                    w.drain();
                    m.jobs.remove(&j);
                    m.cancel_where(|t| t.dst == To::Site(j));
                }
                12..=20 if matches!(m.points[&p].spec.mode, Mode::Requester | Mode::Buffer) => {
                    let n = rng.below(3 * STACKS[k.item().idx()].min(12));
                    w.logi.set_request(PointId(p), k, n);
                    m.edit(p, k, false, |i| i.want = n);
                }
                _ => {
                    // Someone adds or removes items by hand.
                    let c = &w.out.chests[&PointId(p)];
                    let full = c.get(k) + c.free() * STACKS[k.item().idx()];
                    let n = if rng.below(3) == 0 { rng.below(c.get(k) + 1) } else { rng.below(full.min(40) + 1) };
                    w.put(PointId(p), k, n);
                    m.points.get_mut(&p).unwrap().free = w.out.chests[&PointId(p)].free();
                    m.edit(p, k, false, |i| i.have = n);
                }
            }
        }
        if rng.below(60) == 0 {
            satisfaction = [0, 1].map(|_| [CLOCK_ONE, CLOCK_ONE, CLOCK_ONE / 3, 0][rng.below(4) as usize]);
        }
        w.tick(&satisfaction);
        m.tick(&satisfaction);
        // A hint to whoever waits for room at a port, not something robots do.
        w.out.log.retain(|e| !matches!(e, Effect::Room { .. }));
        assert_eq!(w.out.log, m.log, "seed {seed} tick {t}");
        sum.effects += m.log.len();
        w.out.log.clear();
        m.log.clear();
        for (r, v) in m.robots.iter().enumerate() {
            let got = w.logi.robot(RobotId(r as u32)).unwrap();
            let want = (v.state, part(v.from, v.to, v.flown), v.energy, v.cargo);
            let got = (got.state, got.pos, got.energy, got.key.is_some().then_some((got.key, got.count)));
            assert_eq!(got, want, "seed {seed} tick {t} robot {r}");
            sum.waited += (v.state == State::Waiting) as usize;
            sum.diverted += (v.state == State::ToCharge && v.task.is_some()) as usize;
            sum.hovered += (v.state == State::Hover) as usize;
            sum.stuck += (v.state == State::Stuck) as usize;
            sum.working += (v.state == State::Working) as usize;
            sum.crawled += (v.energy == 0) as usize;
            sum.follow_ups += v.then.is_some() as usize;
        }
        if t % 16 == 0 {
            w.logi.audit();
        }
        if t % 97 == 0 {
            // The crate carries on from its own snapshot.
            let bytes = w.save();
            let hash = w.hash();
            w = World::load(&bytes, w.out);
            assert_eq!((w.hash(), w.save() == bytes), (hash, true));
            w.logi.audit();
        }
    }
}

#[test]
fn matches_the_tick_by_tick_reference() {
    let mut s =
        Totals { effects: 0, waited: 0, diverted: 0, hovered: 0, stuck: 0, working: 0, crawled: 0, follow_ups: 0 };
    let seeds = std::env::var("SEEDS").ok().and_then(|s| s.parse().ok()).unwrap_or(150);
    for seed in 0..seeds {
        play(seed, 2500, &mut s);
    }
    println!(
        "effects {}, robot-ticks: waiting {}, diverted {}, hovering {}, stuck {}, working {}, empty {}, booked ahead {}",
        s.effects, s.waited, s.diverted, s.hovered, s.stuck, s.working, s.crawled, s.follow_ups
    );
    for n in [s.effects, s.waited, s.diverted, s.hovered, s.stuck, s.working, s.crawled, s.follow_ups] {
        assert!(n > 0, "the test no longer covers everything");
    }
}
