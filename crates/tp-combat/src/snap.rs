//! Snapshot and hash. Records list their saved fields once; indexes and
//! counters are derived and are rebuilt by [`Combat::rebuild`].

use crate::*;
use tp_base::{feed_columns, get_columns, put_columns, take_specs, Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

pub trait Field: Sized {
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

impl Field for u128 {
    fn put(&self, w: &mut Writer) {
        w.u64(*self as u64);
        w.u64((*self >> 64) as u64);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(r.u64()? as u128 | (r.u64()? as u128) << 64)
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u64(*self as u64);
        h.u64((*self >> 64) as u64);
    }
}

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

impl<T: Field> Field for Slab<T> {
    fn put(&self, w: &mut Writer) {
        self.items.put(w);
        self.live.put(w);
        self.free.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let s = Slab { items: Vec::get(r)?, live: Vec::get(r)?, free: Vec::<u32>::get(r)? };
        let dead = s.live.iter().filter(|l| !**l).count();
        let mut seen = s.live.clone();
        // Every dead slot is on the free list exactly once.
        let fresh = |&i: &u32| seen.get_mut(i as usize).is_some_and(|l| !std::mem::replace(l, true));
        if s.items.len() != s.live.len() || dead != s.free.len() || !s.free.iter().all(fresh) {
            return Err(SnapError::Invalid("slab"));
        }
        Ok(s)
    }
    fn feed(&self, h: &mut Hasher64) {
        for (i, x) in self.iter() {
            h.u32(i);
            x.feed(h);
        }
        self.free.feed(h);
    }
}

const VERSION: u8 = 5;

/// Every saved column of [`Combat`], in order.
macro_rules! columns {
    ($m:ident!($($to:tt)*)) => {
        $m!(
            ($($to)*)
            now, tuning, settings, body_specs, shot_specs, patch_specs, ammo_specs, turret_specs, creature_specs,
            nest_specs, forces, bodies, hurts, creatures, turrets, nests, gates, groups, shots, patches, chunks,
            produced, emitted, absorbed, taken
        )
    };
}

impl Snapshot for Combat {
    /// The outbox must have been drained and no timer be waiting for the next
    /// tick: pending wakes are part of the caller's own timing wheel.
    fn save(&self, w: &mut Writer) {
        assert!(self.out.effects.is_empty() && self.out.wakes.is_empty() && self.due.is_empty());
        w.u8(VERSION);
        columns!(put_columns!(self, w, Field));
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        if r.u8()? > VERSION {
            return Err(SnapError::Invalid("combat version"));
        }
        let mut s = Combat::default();
        columns!(get_columns!(s, r, Field));
        s.validate()?;
        s.rebuild();
        Ok(s)
    }
}

take_specs!(Combat, Field: tuning, settings, body_specs, shot_specs, patch_specs, ammo_specs, turret_specs, creature_specs, nest_specs);

impl StateHash for Combat {
    fn state_hash(&self, h: &mut Hasher64) {
        columns!(feed_columns!(self, h, Field));
    }
}

impl Combat {
    /// Every stored index is in range and every body and its part agree, so a
    /// damaged snapshot cannot panic later in an index expression.
    fn validate(&self) -> Result<(), SnapError> {
        let need = |ok: bool, what| if ok { Ok(()) } else { Err(SnapError::Invalid(what)) };
        let shot = |i: ShotSpecId| i.is_none() || i.idx() < self.shot_specs.len();
        let patch = |i: PatchSpecId| i.is_none() || i.idx() < self.patch_specs.len();
        let body = |i: BodySpecId| i.idx() < self.body_specs.len();
        let creature = |c: &Choice| (c.spec as usize) < self.creature_specs.len();
        let built = |c: &Choice| (c.spec as usize) < if c.turret { self.turret_specs.len() } else { self.nest_specs.len() };
        need(self.forces.len() == MAX_FORCES, "forces")?;
        need(self.tuning.look_ticks > 0 && self.tuning.path_radius > 0, "tuning")?;
        need(self.body_specs.iter().all(|s| s.health > 0 && s.class.is_power_of_two() && s.class <= class::BARRIER), "body spec")?;
        need(self.shot_specs.iter().all(|s| patch(s.patch) && patch(s.sticker)), "shot spec")?;
        need(self.patch_specs.iter().all(|s| s.interval > 0), "patch spec")?;
        need(self.ammo_specs.iter().all(|s| shot(s.shot)), "ammo spec")?;
        need(self.turret_specs.iter().all(|s| body(s.body) && shot(s.attack.shot) && s.supply < 3), "turret spec")?;
        need(self.creature_specs.iter().all(|s| body(s.body) && shot(s.attack.shot) && s.builds.iter().all(built)), "creature spec")?;
        need(self.nest_specs.iter().all(|s| body(s.body) && s.units.iter().all(creature)), "nest spec")?;

        let part = |id: u32, kind: Kind, p: u32| self.bodies.get(id).is_some_and(|b| b.kind == kind as u8 && b.part == p);
        for (_, b) in self.bodies.iter() {
            let ok = match Kind::from_u8(b.kind) {
                Some(Kind::Structure) => b.part == NIL || self.gates.get(b.part).is_some(),
                Some(Kind::Turret) => self.turrets.get(b.part).is_some(),
                Some(Kind::Creature) => self.creatures.get(b.part).is_some(),
                Some(Kind::Nest) => self.nests.get(b.part).is_some(),
                None => false,
            };
            let hurt = b.hurt == NIL || self.hurts.get(b.hurt).is_some();
            need(ok && hurt && body(b.spec) && (b.force as usize) < MAX_FORCES, "body")?;
        }
        for (i, c) in self.creatures.iter() {
            let state = State::from_u8(c.state).is_some() && c.spec.idx() < self.creature_specs.len();
            let nest = c.nest == NIL || self.nests.get(c.nest).is_some_and(|n| n.owned.contains(&i));
            let group = c.group == NIL || self.groups.get(c.group).is_some_and(|g| g.members.contains(&i));
            need(state && nest && group && part(c.body, Kind::Creature, i), "creature")?;
        }
        for (i, t) in self.turrets.iter() {
            let spec = t.spec.idx() < self.turret_specs.len() && (t.ammo.is_none() || t.ammo.idx() < self.ammo_specs.len());
            need(spec && part(t.body, Kind::Turret, i), "turret")?;
        }
        for (i, n) in self.nests.iter() {
            let owned = n.owned.iter().all(|&c| self.creatures.get(c).is_some_and(|c| c.nest == i));
            need(owned && n.spec.idx() < self.nest_specs.len() && part(n.body, Kind::Nest, i), "nest")?;
        }
        need(self.gates.iter().all(|(i, g)| part(g.body, Kind::Structure, i)), "gate")?;
        for (i, g) in self.groups.iter() {
            let members = g.members.iter().all(|&c| self.creatures.get(c).is_some_and(|c| c.group == i));
            let path = g.phase != Phase::Travel as u8 || (g.leg as usize) < g.path.len();
            need(members && path && g.phase < 3 && g.purpose < 3, "group")?;
        }
        need(self.shots.iter().all(|(_, s)| s.shot.idx() < self.shot_specs.len()), "shot")?;
        need(self.patches.iter().all(|(_, p)| p.spec.idx() < self.patch_specs.len()), "patch")?;
        Ok(())
    }
}
