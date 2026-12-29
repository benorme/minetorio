//! Snapshot and hash. Records list their saved fields once; indexes, heaps and
//! totals are derived and are rebuilt by [`Logi::rebuild`].

use crate::*;
use tp_base::{feed_columns, get_columns, put_columns, take_specs, Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

pub(crate) trait Field: Sized {
    fn put(&self, w: &mut Writer);
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError>;
    fn feed(&self, h: &mut Hasher64);
}

macro_rules! int_field {
    ($($t:ident)*) => {$(
        impl Field for $t {
            fn put(&self, w: &mut Writer) {
                w.$t(*self)
            }
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
                r.$t()
            }
            fn feed(&self, h: &mut Hasher64) {
                h.u64(*self as u64)
            }
        }
    )*};
}
int_field!(u8 u16 u32 u64 i32 bool);

impl Field for Pos {
    fn put(&self, w: &mut Writer) {
        w.i32(self.x);
        w.i32(self.y);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Pos::new(r.i32()?, r.i32()?))
    }
    fn feed(&self, h: &mut Hasher64) {
        h.i32(self.x);
        h.i32(self.y);
    }
}

impl Field for Key {
    fn put(&self, w: &mut Writer) {
        w.u32(self.0)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Key(r.u32()?))
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u32(self.0)
    }
}

impl<T: Field> Field for Vec<T> {
    fn put(&self, w: &mut Writer) {
        w.u32(self.len() as u32);
        self.iter().for_each(|v| v.put(w));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        // Not pre-sized: the count is not trusted.
        (0..r.u32()?).map(|_| T::get(r)).collect()
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u64(self.len() as u64);
        self.iter().for_each(|v| v.feed(h));
    }
}

impl<T: Field + Copy + Default, const N: usize> Field for [T; N] {
    fn put(&self, w: &mut Writer) {
        self.iter().for_each(|v| v.put(w));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut a = [T::default(); N];
        for v in &mut a {
            *v = T::get(r)?;
        }
        Ok(a)
    }
    fn feed(&self, h: &mut Hasher64) {
        self.iter().for_each(|v| v.feed(h));
    }
}

const VERSION: u8 = 1;

/// Every saved column of [`Logi`], in order.
macro_rules! columns {
    ($m:ident!($($to:tt)*)) => {
        $m!(
            ($($to)*)
            now, next_seq, tuning, robot_specs, port_specs, forces, stacks, ports, free_ports, nets, points,
            free_points, slots, free_slots, jobs, free_jobs, robots, tasks, free_robots
        )
    };
}

impl Snapshot for Logi {
    /// The outbox must have been drained: effects and wakes belong to the
    /// caller, and its pending wakes are part of its own timing wheel.
    fn save(&self, w: &mut Writer) {
        assert!(self.out.effects.is_empty() && self.out.wakes.is_empty() && self.due.is_empty());
        w.u8(VERSION);
        columns!(put_columns!(self, w, Field));
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        if r.u8()? > VERSION {
            return Err(SnapError::Invalid("logi version"));
        }
        let mut s = Logi::default();
        columns!(get_columns!(s, r, Field));
        if r.form() < form::DOORS {
            // Waiting for a pad cost nothing, so nobody noted since when.
            let waiting = |rob: &&mut Robot| rob.state == State::Waiting as u8;
            s.robots.iter_mut().filter(waiting).for_each(|rob| rob.depart = s.now);
        }
        s.validate()?;
        s.rebuild();
        Ok(s)
    }
}

take_specs!(Logi, Field: tuning, robot_specs, port_specs);

impl StateHash for Logi {
    fn state_hash(&self, h: &mut Hasher64) {
        columns!(feed_columns!(self, h, Field));
    }
}

impl Logi {
    /// Every stored index is in range, so a damaged snapshot cannot panic later
    /// in an index expression.
    fn validate(&self) -> Result<(), SnapError> {
        let ok = |i: u32, n: usize| i == NIL || (i as usize) < n;
        let bad = |what| Err(SnapError::Invalid(what));
        let (np, nq, ns, nr, nj, nn) =
            (self.ports.len(), self.points.len(), self.slots.len(), self.robots.len(), self.jobs.len(), self.nets.len());
        if self.tasks.len() != nr {
            return bad("robot columns");
        }
        if self.robot_specs.iter().any(|s| s.speed == 0 || s.kind > 1) || self.stacks.contains(&0) {
            return bad("robot spec");
        }
        for p in self.ports.iter().filter(|p| p.alive) {
            let links = [p.first, p.last].concat();
            if p.spec as usize >= self.port_specs.len()
                || p.pads.len() != self.port_specs[p.spec as usize].pads.len()
                || !ok(p.net, nn)
                || links.iter().chain(&p.pads).any(|&i| !ok(i, nr))
            {
                return bad("port");
            }
        }
        if self.points.iter().any(|p| p.alive && (!ok(p.net, nn) || !ok(p.head, ns) || Mode::from_u8(p.mode).is_none())) {
            return bad("point");
        }
        if self.slots.iter().any(|s| s.point != NIL && (s.point as usize >= nq || !ok(s.next, ns))) {
            return bad("slot");
        }
        for (r, t) in self.robots.iter().zip(&self.tasks).filter(|(r, _)| r.state != State::Dead as u8) {
            if State::from_u8(r.state).is_none()
                || Phase::from_u8(r.phase).is_none()
                || r.spec as usize >= self.robot_specs.len()
                || r.force as usize >= self.forces.len()
                || !ok(r.net, nn)
                || !ok(r.port, np)
                || !ok(r.next, nr)
                || t.iter().any(|t| !ok(t.src, ns) || !ok(t.dst, ns) || !ok(t.job, nj))
            {
                return bad("robot");
            }
        }
        let frees = [(&self.free_ports, np), (&self.free_points, nq), (&self.free_slots, ns)];
        let frees = frees.into_iter().chain([(&self.free_jobs, nj), (&self.free_robots, nr)]);
        for (f, n) in frees {
            if f.iter().any(|&i| i as usize >= n) {
                return bad("free list");
            }
        }
        Ok(())
    }
}
