//! Snapshot and hash. Both walk the same `emit`, so the hash covers exactly
//! what is saved. Everything else (offsets, routing nodes, block lists,
//! occupancy, claims, timers, signal states) is derived and rebuilt on load.

use crate::*;
use tp_base::{FluidId, Hasher64, ItemId, QualityId, Reader, SnapError, Snapshot, StateHash, Writer};

trait Sink {
    fn n8(&mut self, v: u8);
    fn n32(&mut self, v: u32);
    fn n64(&mut self, v: u64);
    fn flag(&mut self, v: bool) {
        self.n8(v as u8)
    }
    fn list(&mut self, v: &[u32]) {
        self.n32(v.len() as u32);
        v.iter().for_each(|&x| self.n32(x));
    }
    fn pos(&mut self, p: TrackPos) {
        self.n32(p.piece.0);
        self.n8(p.dir);
        self.n32(p.offset);
    }
}

impl Sink for Writer {
    fn n8(&mut self, v: u8) {
        self.u8(v)
    }
    fn n32(&mut self, v: u32) {
        self.u32(v)
    }
    fn n64(&mut self, v: u64) {
        self.u64(v)
    }
}

impl Sink for Hasher64 {
    fn n8(&mut self, v: u8) {
        self.u64(v as u64)
    }
    fn n32(&mut self, v: u32) {
        self.u64(v as u64)
    }
    fn n64(&mut self, v: u64) {
        self.u64(v)
    }
}

const VERSION: u8 = 2;
const CMPS: [Cmp; 6] = [Cmp::Lt, Cmp::Le, Cmp::Eq, Cmp::Ge, Cmp::Gt, Cmp::Ne];

/// A condition as a code and four numbers.
fn pack(c: &Cond) -> (u8, [u32; 4]) {
    let one = |a: u32| [a, 0, 0, 0];
    let item = |i: ItemId, q: QualityId, c: Cmp, n: i32| [i.0 as u32, q.0 as u32, c as u32, n as u32];
    match *c {
        Cond::Time(n) => (0, one(n)),
        Cond::Inactivity(n) => (1, one(n)),
        Cond::FullOrNoPath => (2, one(0)),
        Cond::StopFull(n) => (3, one(n.0)),
        Cond::StopNotFull(n) => (4, one(n.0)),
        Cond::AtStop(n) => (5, one(n.0)),
        Cond::NotAtStop(n) => (6, one(n.0)),
        Cond::Full => (7, one(0)),
        Cond::Empty => (8, one(0)),
        Cond::NotEmpty => (9, one(0)),
        Cond::Items { item: i, quality, cmp, count } => (10, item(i, quality, cmp, count)),
        Cond::Fluid { fluid, cmp, count } => (11, [fluid.0 as u32, 0, cmp as u32, count as u32]),
        Cond::FuelAll { item: i, quality, cmp, count } => (12, item(i, quality, cmp, count)),
        Cond::FuelAny { item: i, quality, cmp, count } => (13, item(i, quality, cmp, count)),
        Cond::FuelFull => (14, one(0)),
        Cond::Passenger => (15, one(0)),
        Cond::NoPassenger => (16, one(0)),
        Cond::RobotsIdle => (17, one(0)),
        Cond::Damage(n) => (18, one(n)),
        Cond::Circuit(n) => (19, one(n)),
    }
}

fn unpack(code: u8, v: [u32; 4]) -> Result<Cond, SnapError> {
    let (item, quality, count) = (ItemId(v[0] as u16), QualityId(v[1] as u8), v[3] as i32);
    let cmp = *CMPS.get(v[2] as usize).ok_or(SnapError::Invalid("comparison"))?;
    let name = NameId(v[0]);
    Ok(match code {
        0 => Cond::Time(v[0]),
        1 => Cond::Inactivity(v[0]),
        2 => Cond::FullOrNoPath,
        3 => Cond::StopFull(name),
        4 => Cond::StopNotFull(name),
        5 => Cond::AtStop(name),
        6 => Cond::NotAtStop(name),
        7 => Cond::Full,
        8 => Cond::Empty,
        9 => Cond::NotEmpty,
        10 => Cond::Items { item, quality, cmp, count },
        11 => Cond::Fluid { fluid: FluidId(v[0] as u16), cmp, count },
        12 => Cond::FuelAll { item, quality, cmp, count },
        13 => Cond::FuelAny { item, quality, cmp, count },
        14 => Cond::FuelFull,
        15 => Cond::Passenger,
        16 => Cond::NoPassenger,
        17 => Cond::RobotsIdle,
        18 => Cond::Damage(v[0]),
        19 => Cond::Circuit(v[0]),
        _ => return Err(SnapError::Invalid("condition")),
    })
}

fn emit_waits<S: Sink>(s: &mut S, list: &[Wait]) {
    s.n32(list.len() as u32);
    for w in list {
        s.flag(w.or);
        let (code, v) = pack(&w.cond);
        s.n8(code);
        v.iter().for_each(|&x| s.n32(x));
    }
}

fn emit_records<S: Sink>(s: &mut S, list: &[Record]) {
    s.n32(list.len() as u32);
    for r in list {
        match r.target {
            Target::Stop(n) => {
                s.n8(0);
                s.n32(n.0);
            }
            Target::Track { piece, dir } => {
                s.n8(1 + dir.map_or(2, |d| d & 1));
                s.n32(piece.0);
            }
        }
        s.flag(r.temporary);
        s.flag(r.by_interrupt);
        emit_waits(s, &r.wait);
    }
}

fn read_list(r: &mut Reader<'_>, bound: usize) -> Result<Vec<u32>, SnapError> {
    let n = r.u32()?;
    let mut v = Vec::new();
    for _ in 0..n {
        v.push(index(r.u32()?, bound)?);
    }
    Ok(v)
}

fn index(v: u32, bound: usize) -> Result<u32, SnapError> {
    if (v as usize) < bound {
        Ok(v)
    } else {
        Err(SnapError::Invalid("rail index"))
    }
}

fn ensure(ok: bool, what: &'static str) -> Result<(), SnapError> {
    if ok {
        Ok(())
    } else {
        Err(SnapError::Invalid(what))
    }
}

fn read_pos(r: &mut Reader<'_>) -> Result<TrackPos, SnapError> {
    let p = TrackPos { piece: PieceId(r.u32()?), dir: r.u8()?, offset: r.u32()? };
    ensure(p.dir < 2, "direction")?;
    Ok(p)
}

fn read_waits(r: &mut Reader<'_>) -> Result<Vec<Wait>, SnapError> {
    let mut v = Vec::new();
    for _ in 0..r.u32()? {
        let (or, code) = (r.bool()?, r.u8()?);
        let n = [r.u32()?, r.u32()?, r.u32()?, r.u32()?];
        v.push(Wait { or, cond: unpack(code, n)? });
    }
    Ok(v)
}

fn read_records(r: &mut Reader<'_>) -> Result<Vec<Record>, SnapError> {
    let mut v = Vec::new();
    for _ in 0..r.u32()? {
        let (kind, id) = (r.u8()?, r.u32()?);
        let target = match kind {
            0 => Target::Stop(NameId(id)),
            1 | 2 => Target::Track { piece: PieceId(id), dir: Some(kind - 1) },
            3 => Target::Track { piece: PieceId(id), dir: None },
            _ => return Err(SnapError::Invalid("target")),
        };
        v.push(Record { target, temporary: r.bool()?, by_interrupt: r.bool()?, wait: read_waits(r)? });
    }
    Ok(v)
}

impl Rail {
    fn emit<S: Sink>(&self, s: &mut S) {
        s.n8(VERSION);
        s.n64(self.now);
        self.tuning.fields().iter().for_each(|&v| s.n32(v));
        s.n64(self.next_ticket);

        s.n32(self.joints.len() as u32);
        for j in &self.joints {
            s.n64(j.key);
            s.n32(j.pos.x as u32);
            s.n32(j.pos.y as u32);
            j.sig.iter().for_each(|&v| s.n32(v));
        }
        s.n32(self.pieces.len() as u32);
        for p in &self.pieces {
            s.flag(p.alive);
            s.n32(p.len);
            for e in 0..2 {
                s.n32(p.joint[e]);
                s.n8(p.side[e]);
            }
            s.list(&p.cross);
        }
        s.n32(self.signals.len() as u32);
        for g in &self.signals {
            s.flag(g.alive);
            s.n32(g.joint);
            s.n8(g.side);
            s.n8(g.kind as u8);
            s.flag(g.closed);
        }
        s.n32(self.blocks.len() as u32);
        s.list(&self.free_blocks);
        s.n32(self.sections.len() as u32);
        for x in &self.sections {
            s.flag(x.alive);
            s.n32(x.gen);
            if x.alive {
                s.n32(x.block);
                s.flag(self.pieces[x.pieces[0] as usize].flip);
                s.list(&x.pieces);
            }
        }
        s.list(&self.free_sections);

        s.n32(self.stops.len() as u32);
        for x in &self.stops {
            s.flag(x.alive);
            s.pos(x.at);
            s.n32(x.name);
            s.n32(x.limit);
            s.n8(x.priority);
            s.flag(x.enabled);
            s.list(&x.inbound);
        }

        s.n32(self.trains.len() as u32);
        for (t, m) in self.trains.iter().zip(&self.motion) {
            s.flag(t.alive);
            if t.alive {
                emit_train(s, t, m);
            }
        }
        let waiting = self.names.iter().filter(|(_, n)| !n.waiters.is_empty());
        s.n32(waiting.clone().count() as u32);
        for (&name, n) in waiting {
            s.n32(name);
            s.list(&n.waiters);
        }
        for l in [&self.moving, &self.started, &self.todo, &self.no_path, &self.freed] {
            s.list(l);
        }
        s.n32(self.overlaps.len() as u32);
        for &(a, b) in &self.overlaps {
            s.n32(a);
            s.n32(b);
        }
    }
}

fn emit_train<S: Sink>(s: &mut S, t: &Train, m: &Motion) {
    s.n32(t.cars.len() as u32);
    for c in &t.cars {
        let v = [
            c.joint_distance,
            c.connection_distance,
            c.overhang,
            c.weight,
            c.friction_q16,
            c.braking_q16,
            c.air_q16,
            c.max_speed,
        ];
        v.iter().for_each(|&v| s.n32(v));
        s.flag(c.loco.is_some());
        if let Some(l) = c.loco {
            s.n32(l.traction_q16);
            s.flag(l.faces_front);
            s.n32(l.fuel.accel_q16);
            s.n32(l.fuel.top_speed_q16);
        }
    }
    s.n32(t.route.len() as u32);
    for h in &t.route {
        s.n32(h.dart);
        s.n32(h.gen);
    }
    [t.tail, t.front, t.auth, t.cur, t.wait_block].iter().for_each(|&v| s.n32(v));
    let flags = [t.flipped, t.complete, t.standing, t.manual, t.need_route, t.soft, t.fired, m.more, m.halt];
    flags.iter().for_each(|&v| s.flag(v));
    s.flag(t.goal.is_some());
    if let Some(g) = t.goal {
        s.pos(g.at);
        s.n32(g.stop);
    }
    s.n8(t.fail as u8);
    s.n8(m.state as u8);
    [t.ticket, t.since, t.activity, t.timer].iter().for_each(|&v| s.n64(v));
    t.traction.iter().chain(&t.refuel).for_each(|&v| s.n64(v));
    s.n32(t.launch);
    [t.tail_start, t.auth_end, m.head, m.enter, m.leave, m.limit].iter().for_each(|&v| s.n64(v as u64));
    s.n32(m.v);
    s.n32(m.frac);
    emit_records(s, &t.sched.records);
    s.n32(t.sched.interrupts.len() as u32);
    for i in &t.sched.interrupts {
        s.n32(i.name.0);
        s.flag(i.inside_interrupt);
        emit_waits(s, &i.when);
        emit_records(s, &i.targets);
    }
}

fn read_train(r: &mut Reader<'_>) -> Result<(Train, Motion), SnapError> {
    let mut cars = Vec::new();
    for _ in 0..r.u32()? {
        let mut c = Carriage {
            joint_distance: r.u32()?,
            connection_distance: r.u32()?,
            overhang: r.u32()?,
            weight: r.u32()?,
            friction_q16: r.u32()?,
            braking_q16: r.u32()?,
            air_q16: r.u32()?,
            max_speed: r.u32()?,
            loco: None,
        };
        ensure(c.weight > 0 && c.joint_distance > 0 && c.max_speed <= MAX_SPEED, "carriage")?;
        if r.bool()? {
            let (traction_q16, faces_front) = (r.u32()?, r.bool()?);
            let fuel = Fuel { accel_q16: r.u32()?, top_speed_q16: r.u32()? };
            c.loco = Some(Loco { traction_q16, faces_front, fuel });
        }
        cars.push(c);
    }
    ensure(!cars.is_empty(), "carriages")?;
    let len = sched::train_length(&cars);
    let (mut t, mut m) = (Train::new(cars, len), Motion::new());
    for _ in 0..r.u32()? {
        t.route.push(Hop { dart: r.u32()?, gen: r.u32()? });
    }
    for v in [&mut t.tail, &mut t.front, &mut t.auth, &mut t.cur, &mut t.wait_block] {
        *v = r.u32()?;
    }
    for v in [
        &mut t.flipped,
        &mut t.complete,
        &mut t.standing,
        &mut t.manual,
        &mut t.need_route,
        &mut t.soft,
        &mut t.fired,
        &mut m.more,
        &mut m.halt,
    ] {
        *v = r.bool()?;
    }
    if r.bool()? {
        t.goal = Some(Goal { at: read_pos(r)?, stop: r.u32()? });
    }
    for v in [&mut t.fail, &mut m.state] {
        *v = *TrainState::ALL.get(r.u8()? as usize).ok_or(SnapError::Invalid("train state"))?;
    }
    for v in [&mut t.ticket, &mut t.since, &mut t.activity, &mut t.timer] {
        *v = r.u64()?;
    }
    for v in t.traction.iter_mut().chain(&mut t.refuel) {
        *v = r.u64()?;
    }
    t.launch = r.u32()?;
    ensure(t.launch <= MAX_SPEED, "launch speed")?;
    for v in [&mut t.tail_start, &mut t.auth_end, &mut m.head, &mut m.enter, &mut m.leave, &mut m.limit] {
        *v = r.i64()?;
        ensure(*v >= 0 && *v < 1 << 46, "odometer")?;
    }
    m.v = r.u32()?;
    m.frac = r.u32()?;
    ensure(m.v <= MAX_SPEED && m.frac < 1 << 16 && m.limit >= m.head, "motion")?;
    t.sched.records = read_records(r)?;
    for _ in 0..r.u32()? {
        let (name, inside_interrupt) = (NameId(r.u32()?), r.bool()?);
        t.sched.interrupts.push(Interrupt { name, inside_interrupt, when: read_waits(r)?, targets: read_records(r)? });
    }
    ensure(t.cur == 0 || (t.cur as usize) < t.sched.records.len(), "record")?;
    Ok((t, m))
}

impl StateHash for Rail {
    fn state_hash(&self, h: &mut Hasher64) {
        self.emit(h);
        h.list(&self.dirty_joints);
        h.list(&self.dirty_sections);
    }
}

impl Snapshot for Rail {
    /// Track edits must have been applied, which they are after every tick;
    /// otherwise call [`Rail::commit`] first.
    fn save(&self, w: &mut Writer) {
        assert!(self.dirty_joints.is_empty(), "commit track edits before saving");
        self.emit(w);
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        ensure(r.u8()? <= VERSION, "rail version")?;
        let now = r.u64()?;
        let mut f = [0u32; 13];
        for v in &mut f {
            *v = r.u32()?;
        }
        let mut a = Rail::new(Tuning::from_fields(f));
        a.now = now;
        a.next_ticket = r.u64()?;
        for i in 0..r.u32()? {
            let key = r.u64()?;
            let pos = Pos::new(r.i32()?, r.i32()?);
            a.joints.push(Joint { key, pos, ends: [Vec::new(), Vec::new()], sig: [r.u32()?, r.u32()?] });
            ensure(a.joint_of.insert(key, i).is_none(), "joint key")?;
        }
        let count = r.u32()?;
        for i in 0..count {
            let (alive, len) = (r.bool()?, r.u32()?);
            ensure(len > 0 && len <= 1 << 24, "piece length")?;
            let (mut joint, mut side) = ([0; 2], [0; 2]);
            for e in 0..2 {
                joint[e] = index(r.u32()?, a.joints.len())?;
                side[e] = r.u8()?;
                ensure(side[e] < 2, "side")?;
                if alive {
                    a.joints[joint[e] as usize].ends[side[e] as usize].push((i, e as u8));
                }
            }
            let cross = read_list(r, count as usize)?;
            a.pieces.push(Piece { alive, len, joint, side, sec: NIL, idx: 0, off: 0, flip: false, cross, stops: Vec::new() });
        }
        for _ in 0..r.u32()? {
            let (alive, joint, side) = (r.bool()?, index(r.u32()?, a.joints.len())?, r.u8()?);
            let kind = match r.u8()? {
                0 => SignalKind::Normal,
                1 => SignalKind::Chain,
                _ => return Err(SnapError::Invalid("signal kind")),
            };
            ensure(side < 2, "side")?;
            let closed = r.bool()?;
            let (next, deps) = (Vec::new(), Vec::new());
            a.signals.push(Signal { alive, joint, side, kind, closed, state: SignalState::Open, next, deps });
        }
        ensure(a.joints.iter().all(|j| j.ends.iter().all(|e| e.len() < 256)), "crowded joint")?;
        a.in_closure = vec![false; a.signals.len()];
        for (i, j) in a.joints.iter().enumerate() {
            for (side, &s) in j.sig.iter().enumerate() {
                let fits = |g: &Signal| g.alive && g.joint as usize == i && g.side as usize == side;
                ensure(s == NIL || a.signals.get(s as usize).is_some_and(fits), "signal slot")?;
            }
        }
        a.load_sections(r)?;
        a.load_stops(r)?;
        a.load_trains(r)?;
        let all = (0..a.signals.len() as u32).collect();
        a.dirty_blocks.clear();
        a.blocks.iter_mut().for_each(|b| b.dirty = false);
        a.relink_signals(all);
        a.events.clear();
        a.counters = Counters::default();
        Ok(a)
    }
}

impl Rail {
    fn load_sections(&mut self, r: &mut Reader<'_>) -> Result<(), SnapError> {
        let blocks = r.u32()? as usize;
        self.free_blocks = read_list(r, blocks)?;
        // Every live block has a section with a piece.
        ensure(blocks <= self.pieces.len() + self.free_blocks.len(), "block count")?;
        self.blocks.resize_with(blocks, Block::new);
        for i in 0..r.u32()? {
            let mut s = Section { alive: r.bool()?, gen: r.u32()?, block: NIL, ..Section::default() };
            self.nodes.extend([NO_NODE; 2]);
            if s.alive {
                s.block = index(r.u32()?, blocks)?;
                let mut enter = r.bool()? as u8;
                s.pieces = read_list(r, self.pieces.len())?;
                ensure(!s.pieces.is_empty(), "empty section")?;
                let mut off = 0u32;
                for (k, &p) in s.pieces.iter().enumerate() {
                    let piece = &self.pieces[p as usize];
                    ensure(piece.alive && piece.sec == NIL, "section piece")?;
                    let e = enter;
                    let (j, side) = (piece.joint[e as usize ^ 1], piece.side[e as usize ^ 1]);
                    if let Some(&q) = s.pieces.get(k + 1) {
                        let on = &self.joints[j as usize].ends[side as usize ^ 1];
                        let next = on.iter().find(|x| x.0 == q).ok_or(SnapError::Invalid("section run"))?;
                        enter = next.1;
                    }
                    s.crossed |= !piece.cross.is_empty();
                    let piece = &mut self.pieces[p as usize];
                    (piece.sec, piece.idx, piece.off, piece.flip) = (i, k as u32, off, e == 1);
                    off = off.checked_add(piece.len).ok_or(SnapError::Invalid("section length"))?;
                }
                let b = &mut self.blocks[s.block as usize];
                b.alive = true;
                b.secs.push(i);
            }
            self.sections.push(s);
        }
        self.free_sections = read_list(r, self.sections.len())?;
        ensure(self.pieces.iter().all(|p| !p.alive || p.sec != NIL), "loose piece")?;
        ensure(self.free_sections.iter().all(|&s| !self.sections[s as usize].alive), "free section")?;
        ensure(self.free_blocks.iter().all(|&b| !self.blocks[b as usize].alive), "free block")?;
        ensure(self.pieces.iter().all(|p| p.cross.iter().all(|&q| self.pieces[q as usize].alive)), "crossing")?;
        for s in 0..self.sections.len() as u32 {
            if self.sections[s as usize].alive {
                self.build_nodes(s);
                for d in 0..2 {
                    let (j, side) = self.dart_end(s << 1 | d);
                    let sig = self.joints[j as usize].sig[side ^ 1];
                    let b = self.sections[s as usize].block as usize;
                    if sig != NIL {
                        self.blocks[b].entry.push(sig);
                    }
                }
            }
        }
        for b in &mut self.blocks {
            graph::sort_dedup(&mut b.entry);
        }
        Ok(())
    }

    fn load_stops(&mut self, r: &mut Reader<'_>) -> Result<(), SnapError> {
        for i in 0..r.u32()? {
            let (alive, at) = (r.bool()?, read_pos(r)?);
            let (name, limit, priority, enabled) = (r.u32()?, r.u32()?, r.u8()?, r.bool()?);
            let inbound = read_list(r, usize::MAX)?;
            self.stops.push(Stop { alive, at, name, limit, priority, enabled, inbound });
            if alive {
                self.names.entry(name).or_default().stops.push(i);
                if at.piece.is_some() {
                    let p = self.pieces.get_mut(at.piece.idx()).filter(|p| p.alive);
                    let p = p.ok_or(SnapError::Invalid("stop piece"))?;
                    ensure(at.offset > 0 && at.offset <= p.len, "stop offset")?;
                    p.stops.push(i);
                    self.refresh_stops(at.piece.0);
                }
            }
        }
        Ok(())
    }

    fn load_trains(&mut self, r: &mut Reader<'_>) -> Result<(), SnapError> {
        let count = r.u32()?;
        for t in 0..count {
            let alive = r.bool()?;
            let (mut tr, m) = if alive { read_train(r)? } else { (Train::new(Vec::new(), 0), Motion::new()) };
            tr.alive = alive;
            self.trains.push(tr);
            self.motion.push(m);
            if alive {
                self.load_train(t)?;
            }
        }
        let n = count as usize;
        ensure(self.stops.iter().all(|s| s.inbound.iter().all(|&t| (t as usize) < n)), "inbound")?;
        for (i, s) in self.stops.iter().enumerate() {
            for &t in &s.inbound {
                let tr = &mut self.trains[t as usize];
                if tr.goal.is_none_or(|g| g.stop != i as u32) {
                    tr.past = i as u32;
                }
            }
        }
        for _ in 0..r.u32()? {
            let (name, waiters) = (r.u32()?, read_list(r, n)?);
            for &t in &waiters {
                self.trains[t as usize].watching.push(name);
            }
            self.names.entry(name).or_default().waiters = waiters;
        }
        self.moving = read_list(r, n)?;
        self.started = read_list(r, n)?;
        self.todo = read_list(r, n)?;
        self.no_path = read_list(r, n)?;
        self.freed = read_list(r, self.blocks.len())?;
        for &t in self.moving.iter().chain(&self.started) {
            ensure(self.trains[t as usize].alive, "moving train")?;
            self.motion[t as usize].active = true;
        }
        for &t in &self.todo {
            ensure(self.trains[t as usize].alive, "queued train")?;
            self.trains[t as usize].queued = true;
        }
        for &b in &self.freed {
            self.blocks[b as usize].freed = true;
        }
        for _ in 0..r.u32()? {
            self.overlaps.push((index(r.u32()?, n)?, index(r.u32()?, n)?));
        }
        Ok(())
    }

    /// Checks a train against the track and restores what it holds.
    fn load_train(&mut self, t: u32) -> Result<(), SnapError> {
        let (tr, m) = (&self.trains[t as usize], &self.motion[t as usize]);
        ensure(tr.tail <= tr.front && tr.front <= tr.auth && (tr.auth as usize) < tr.route.len(), "route marks")?;
        let mut end = tr.tail_start;
        for (i, h) in tr.route.iter().enumerate() {
            let sec = self.sections.get((h.dart >> 1) as usize).ok_or(SnapError::Invalid("route section"))?;
            if i < tr.tail as usize || i > tr.auth as usize {
                continue;
            }
            ensure(sec.alive && sec.gen == h.gen, "stale authority")?;
            end += self.nodes[h.dart as usize].len as i64;
            if i == tr.tail as usize {
                ensure(m.leave == end + tr.len && m.head - tr.len >= tr.tail_start && m.head < m.leave, "tail")?;
            }
            if i == tr.front as usize {
                ensure(m.enter == end && m.head <= end, "head")?;
            }
        }
        ensure(tr.auth_end == end && m.limit <= end, "authority")?;
        if let Some(g) = tr.goal {
            ensure(g.stop == NIL || (g.stop as usize) < self.stops.len(), "goal")?;
        }
        if tr.timer != 0 {
            self.timers.insert((tr.timer, t));
        }
        if tr.wait_block != NIL {
            index(tr.wait_block, self.blocks.len())?;
            self.blocks[tr.wait_block as usize].waiters.push(t);
        }
        self.refresh_perf(t);
        self.board(t);
        for i in self.trains[t as usize].front..self.trains[t as usize].auth {
            let route = &self.trains[t as usize].route;
            let (from, to) = (route[i as usize].dart, route[i as usize + 1].dart);
            if self.nodes[from as usize].end_sig != NIL {
                let b = self.block_at(to);
                self.claim(t, b);
            }
        }
        Ok(())
    }
}
