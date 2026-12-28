//! Snapshot and hash. Records list their saved fields once; the market, the
//! boxes of a field and the like are derived and rebuilt.

use crate::*;
use tp_base::{Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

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
int_field!(u8 u16 u32 u64 i32 i64 bool);

macro_rules! id_field {
    ($($t:ident)*) => {$(
        impl Field for $t {
            fn put(&self, w: &mut Writer) {
                self.0.put(w)
            }
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
                Field::get(r).map($t)
            }
            fn feed(&self, h: &mut Hasher64) {
                self.0.feed(h)
            }
        }
    )*};
}
id_field!(Key KindId LocationId RouteId SiloId PlatformId PadId FluidId);

macro_rules! tuple_field {
    ($($t:ident $i:tt),*) => {
        impl<$($t: Field),*> Field for ($($t,)*) {
            fn put(&self, w: &mut Writer) {
                $(self.$i.put(w);)*
            }
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
                Ok(($($t::get(r)?,)*))
            }
            fn feed(&self, h: &mut Hasher64) {
                $(self.$i.feed(h);)*
            }
        }
    };
}
tuple_field!(A 0, B 1);
tuple_field!(A 0, B 1, C 2);

impl Field for Pos {
    fn put(&self, w: &mut Writer) {
        (self.x, self.y).put(w)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Pos::new(r.i32()?, r.i32()?))
    }
    fn feed(&self, h: &mut Hasher64) {
        (self.x, self.y).feed(h)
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

impl Field for [u32; 2] {
    fn put(&self, w: &mut Writer) {
        (self[0], self[1]).put(w)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok([r.u32()?, r.u32()?])
    }
    fn feed(&self, h: &mut Hasher64) {
        (self[0], self[1]).feed(h)
    }
}

/// An enum as a number and up to three values.
macro_rules! enum_field {
    ($name:ident { $($n:literal => $v:ident $( ( $($a:ident),* ) )? $( { $($f:ident),* } )?,)* }) => {
        impl Field for $name {
            fn put(&self, w: &mut Writer) {
                match self { $($name::$v $( ( $($a),* ) )? $( { $($f),* } )? => {
                    w.u8($n);
                    $($($a.put(w);)*)?
                    $($($f.put(w);)*)?
                })* }
            }
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
                Ok(match r.u8()? {
                    $($n => {
                        $($(let $a = Field::get(r)?;)*)?
                        $($(let $f = Field::get(r)?;)*)?
                        $name::$v $( ( $($a),* ) )? $( { $($f),* } )?
                    })*
                    _ => return Err(SnapError::Invalid(stringify!($name))),
                })
            }
            fn feed(&self, h: &mut Hasher64) {
                match self { $($name::$v $( ( $($a),* ) )? $( { $($f),* } )? => {
                    h.u64($n);
                    $($($a.feed(h);)*)?
                    $($($f.feed(h);)*)?
                })* }
            }
        }
    };
}

enum_field!(Cmp { 0 => Lt, 1 => Le, 2 => Eq, 3 => Ge, 4 => Gt, 5 => Ne, });
enum_field!(End { 0 => Silo(a), 1 => Hub(a), 2 => Pad(a), 3 => Ground { location, pos }, });
enum_field!(Cond {
    0 => Time(a),
    1 => Inactivity(a),
    2 => Damage(a),
    3 => NoPath,
    4 => At(a),
    5 => NotAt(a),
    6 => Request(a),
    7 => NoRequest(a),
    8 => AllRequests,
    9 => AnyRequestShort,
    10 => AnyRequestZero,
    11 => AnyImportZero(a),
    12 => Full,
    13 => Empty,
    14 => NotEmpty,
    15 => Items { key, cmp, count },
    16 => Fluid { fluid, cmp, count },
    17 => Passenger,
    18 => NoPassenger,
    19 => RobotsIdle,
    20 => Circuit(a),
});

impl Field for Wait {
    fn put(&self, w: &mut Writer) {
        self.or.put(w);
        self.cond.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Wait { or: r.bool()?, cond: Field::get(r)? })
    }
    fn feed(&self, h: &mut Hasher64) {
        self.or.feed(h);
        self.cond.feed(h);
    }
}

/// The parts callers keep or send themselves.
macro_rules! shared {
    ($($t:ident)*) => {$(
        impl Snapshot for $t {
            fn save(&self, w: &mut Writer) {
                self.put(w)
            }
            fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
                Field::get(r)
            }
        }
        impl StateHash for $t {
            fn state_hash(&self, h: &mut Hasher64) {
                self.feed(h)
            }
        }
    )*};
}
shared!(Tuning Kind LocationSpec RouteSpec Schedule Request);

const VERSION: u8 = 1;

/// Every saved column of [`Space`], in order.
macro_rules! columns {
    ($m:ident) => {
        $m!(now, tuning, kinds, map, loads, platforms, fields, nodes, free_nodes, pods, free_pods, todo, stirred, trades)
    };
}

impl Space {
    fn told(&self) -> Vec<(Trade, u32)> {
        self.market.iter().filter(|(_, e)| e.told != 0).map(|(&t, e)| (t, e.told)).collect()
    }
}

impl Snapshot for Space {
    /// The outbox must have been drained: effects and wakes belong to the
    /// caller, and its pending wakes are part of its own timing wheel.
    fn save(&self, w: &mut Writer) {
        assert!(self.out.effects.is_empty() && self.out.wakes.is_empty() && self.due.is_empty());
        w.u8(VERSION);
        macro_rules! put { ($($f:ident),*) => { $(self.$f.put(w);)* } }
        columns!(put);
        self.told().put(w);
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        if r.u8()? != VERSION {
            return Err(SnapError::Invalid("space version"));
        }
        let mut s = Space::default();
        macro_rules! get { ($($f:ident),*) => { $(s.$f = Field::get(r)?;)* } }
        columns!(get);
        let told: Vec<(Trade, u32)> = Field::get(r)?;
        s.validate()?;
        s.half = s.kinds.iter().map(|k| (k.half as i64) << 16).max().unwrap_or(0);
        for (p, pl) in s.platforms.iter_mut().enumerate().filter(|(_, p)| p.alive) {
            pl.drag = Space::drag_factor(&s.tuning, pl.mass);
            s.fields[p].after_load(&s.tuning, s.half);
            if pl.route.is_some() {
                s.flying.push(p as u32);
            }
        }
        let trades = std::mem::take(&mut s.trades);
        s.rebuild_market(told, trades);
        Ok(s)
    }
}

impl StateHash for Space {
    fn state_hash(&self, h: &mut Hasher64) {
        macro_rules! feed { ($($f:ident),*) => { $(self.$f.feed(h);)* } }
        columns!(feed);
        self.told().feed(h);
    }
}

impl Space {
    /// Every stored index is in range, so a damaged snapshot cannot panic later
    /// in an index expression.
    fn validate(&self) -> Result<(), SnapError> {
        let bad = |what| Err(SnapError::Invalid(what));
        let (np, nn, nl, nk) = (self.platforms.len(), self.nodes.len(), self.map.locations.len(), self.kinds.len());
        let place = |l: LocationId| l.is_none() || l.idx() < nl;
        if nk > 64 || self.kinds.iter().any(|k| k.half > 32 * FX as u32 || k.pieces.iter().any(|p| p.kind.idx() >= nk)) {
            return bad("asteroid kind");
        }
        if !map::map_is_sound(&self.map, nk) {
            return bad("map");
        }
        if self.fields.len() != np {
            return bad("platform columns");
        }
        for (i, (p, f)) in self.platforms.iter().zip(&self.fields).enumerate() {
            if p.node as usize >= nn {
                return bad("hub");
            }
            if !p.alive {
                continue;
            }
            let hub = &self.nodes[p.node as usize];
            let place_ok = match p.at.is_some() {
                true => p.at.idx() < nl && p.route.is_none(),
                false => self.map.routes.get(p.route.idx()).is_some_and(|r| (0..=r.end()).contains(&p.pos)),
            };
            let records = p.sched.records.iter().chain(p.sched.interrupts.iter().flat_map(|i| &i.targets));
            if !place_ok
                || !hub.alive
                || (hub.kind, hub.owner, hub.at) != (NodeKind::Hub as u8, i as u32, p.at)
                || !place(p.last)
                || Stage::from_u8(p.stage).is_none()
                || State::from_u8(p.state).is_none()
                || !(0..1 << 48).contains(&p.speed)
                || (p.cur != 0 && p.cur as usize >= p.sched.records.len())
                || (p.standing && p.sched.records.is_empty())
                || p.since > self.now
                || p.activity > self.now
                || records.into_iter().any(|r| r.to.idx() >= nl)
            {
                return bad("platform");
            }
            if !f.is_sound(nk, self.now) {
                return bad("field");
            }
        }
        if self.nodes.iter().any(|n| !place(n.at) || NodeKind::from_u8(n.kind).is_none()) {
            return bad("node");
        }
        let end = |e: End| match e {
            End::Silo(SiloId(n)) | End::Pad(PadId(n)) => (n as usize) < nn,
            End::Hub(p) => p.idx() < np,
            End::Ground { location, .. } => location.idx() < nl,
        };
        if self.pods.iter().any(|p| !end(p.from) || !end(p.to)) || !self.cargo_adds_up() {
            return bad("pod");
        }
        let lists = [(&self.free_nodes, nn), (&self.free_pods, self.pods.len()), (&self.todo, np), (&self.stirred, np)];
        if lists.iter().any(|(l, n)| l.iter().any(|&i| i as usize >= *n)) || self.todo.iter().any(|&p| !self.platforms[p as usize].alive) {
            return bad("list");
        }
        Ok(())
    }
}
