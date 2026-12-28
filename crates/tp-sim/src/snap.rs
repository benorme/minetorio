//! Field-complete save, load and hash. Declaring a struct with
//! [`state_struct!`] or an enum with [`state_enum!`] derives all three from one
//! field list, so a new column cannot be left out of the snapshot or checksum.

use std::collections::BTreeMap;
use tp_base::*;
use tp_belt::LineId;
use tp_power::{MemberId, PoleId};
use tp_rail::{PieceId, SignalId, StopId, TrainId};

pub trait Snap: Sized {
    fn put(&self, w: &mut Writer);
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError>;
    fn feed(&self, h: &mut Hasher64);
}

macro_rules! prim {
    ($($t:ident),*) => {$(
        impl Snap for $t {
            #[inline]
            fn put(&self, w: &mut Writer) { w.$t(*self) }
            #[inline]
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> { r.$t() }
            #[inline]
            fn feed(&self, h: &mut Hasher64) { h.u64(*self as u64) }
        }
    )*};
}
prim!(u8, u16, u32, u64, i16, i32, i64, bool);

impl Snap for f64 {
    fn put(&self, w: &mut Writer) {
        w.f64(*self)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        r.f64()
    }
    fn feed(&self, h: &mut Hasher64) {
        h.f64(*self)
    }
}

macro_rules! ids {
    ($($t:ident),*) => {$(
        impl Snap for $t {
            #[inline]
            fn put(&self, w: &mut Writer) { self.0.put(w) }
            #[inline]
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> { Ok($t(Snap::get(r)?)) }
            #[inline]
            fn feed(&self, h: &mut Hasher64) { self.0.feed(h) }
        }
    )*};
}
ids!(
    EntityId, ItemId, FluidId, RecipeId, EntityProtoId, TileId, QualityId, SurfaceId, ForceId,
    PlayerId, Dir
);

impl Snap for Pos {
    fn put(&self, w: &mut Writer) {
        w.i32(self.x);
        w.i32(self.y);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Pos { x: r.i32()?, y: r.i32()? })
    }
    fn feed(&self, h: &mut Hasher64) {
        h.i32(self.x);
        h.i32(self.y);
    }
}

impl Snap for ItemStack {
    fn put(&self, w: &mut Writer) {
        self.item.put(w);
        self.quality.put(w);
        self.count.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(ItemStack { item: Snap::get(r)?, quality: Snap::get(r)?, count: Snap::get(r)? })
    }
    fn feed(&self, h: &mut Hasher64) {
        self.item.feed(h);
        self.quality.feed(h);
        self.count.feed(h);
    }
}

/// Adapts a type of another crate that has the `tp_base` traits.
macro_rules! foreign {
    ($($t:ty),*) => {$(
        impl Snap for $t {
            fn put(&self, w: &mut Writer) { Snapshot::save(self, w) }
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> { Snapshot::load(r) }
            fn feed(&self, h: &mut Hasher64) { StateHash::state_hash(self, h) }
        }
    )*};
}
foreign!(tp_belt::BeltNet, tp_belt::TileBuilder, tp_power::Power, tp_base::Rate);
// --- rail ---
foreign!(tp_rail::Rail);
ids!(PieceId, SignalId, StopId, TrainId);

ids!(LineId, MemberId, PoleId);

impl<T: Snap + Copy + Default, const N: usize> Snap for [T; N] {
    fn put(&self, w: &mut Writer) {
        self.iter().for_each(|x| x.put(w));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut a = [T::default(); N];
        for x in &mut a {
            *x = T::get(r)?;
        }
        Ok(a)
    }
    fn feed(&self, h: &mut Hasher64) {
        self.iter().for_each(|x| x.feed(h));
    }
}

impl Snap for String {
    fn put(&self, w: &mut Writer) {
        w.bytes(self.as_bytes())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        String::from_utf8(r.bytes()?.to_vec()).map_err(|_| SnapError::Invalid("utf8"))
    }
    fn feed(&self, h: &mut Hasher64) {
        h.bytes(self.as_bytes())
    }
}

impl<T: Snap> Snap for Vec<T> {
    fn put(&self, w: &mut Writer) {
        w.u32(self.len() as u32);
        self.iter().for_each(|x| x.put(w));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let n = r.u32()? as usize;
        // Never trust a length for a big reservation.
        let mut v = Vec::with_capacity(n.min(1 << 16));
        for _ in 0..n {
            v.push(T::get(r)?);
        }
        Ok(v)
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u64(self.len() as u64);
        self.iter().for_each(|x| x.feed(h));
    }
}

impl<A: Snap, B: Snap> Snap for (A, B) {
    fn put(&self, w: &mut Writer) {
        self.0.put(w);
        self.1.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok((A::get(r)?, B::get(r)?))
    }
    fn feed(&self, h: &mut Hasher64) {
        self.0.feed(h);
        self.1.feed(h);
    }
}

impl<K: Snap + Ord, V: Snap> Snap for BTreeMap<K, V> {
    fn put(&self, w: &mut Writer) {
        w.u32(self.len() as u32);
        for (k, v) in self {
            k.put(w);
            v.put(w);
        }
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let n = r.u32()?;
        let mut m = BTreeMap::new();
        for _ in 0..n {
            m.insert(K::get(r)?, V::get(r)?);
        }
        Ok(m)
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u64(self.len() as u64);
        for (k, v) in self {
            k.feed(h);
            v.feed(h);
        }
    }
}

/// Struct with [`Snap`] plus the `tp_base` traits derived from its fields.
#[macro_export]
macro_rules! state_struct {
    ($(#[$m:meta])* $v:vis struct $n:ident {
        $($(#[$fm:meta])* $fv:vis $f:ident : $t:ty),* $(,)?
    }) => {
        $(#[$m])* $v struct $n { $($(#[$fm])* $fv $f: $t),* }
        impl $crate::snap::Snap for $n {
            fn put(&self, w: &mut tp_base::Writer) { $($crate::snap::Snap::put(&self.$f, w);)* }
            fn get(r: &mut tp_base::Reader<'_>) -> Result<Self, tp_base::SnapError> {
                Ok($n { $($f: $crate::snap::Snap::get(r)?),* })
            }
            fn feed(&self, h: &mut tp_base::Hasher64) { $($crate::snap::Snap::feed(&self.$f, h);)* }
        }
        $crate::base_traits!($n);
    };
}

/// Enum with a `u8` tag per variant: `0 => Name { field: Type }`.
#[macro_export]
macro_rules! state_enum {
    ($(#[$m:meta])* $v:vis enum $n:ident {
        $($(#[$vm:meta])* $tag:literal => $var:ident { $($f:ident : $t:ty),* $(,)? }),* $(,)?
    }) => {
        $(#[$m])* $v enum $n { $($(#[$vm])* $var { $($f: $t),* }),* }
        impl $crate::snap::Snap for $n {
            fn put(&self, w: &mut tp_base::Writer) {
                match self { $($n::$var { $($f),* } => {
                    w.u8($tag);
                    $($crate::snap::Snap::put($f, w);)*
                })* }
            }
            fn get(r: &mut tp_base::Reader<'_>) -> Result<Self, tp_base::SnapError> {
                match r.u8()? {
                    $($tag => Ok($n::$var { $($f: $crate::snap::Snap::get(r)?),* }),)*
                    _ => Err(tp_base::SnapError::Invalid(stringify!($n))),
                }
            }
            fn feed(&self, h: &mut tp_base::Hasher64) {
                match self { $($n::$var { $($f),* } => {
                    h.u64($tag);
                    $($crate::snap::Snap::feed($f, h);)*
                })* }
            }
        }
        $crate::base_traits!($n);
    };
}

#[macro_export]
macro_rules! base_traits {
    ($n:ident) => {
        impl tp_base::Snapshot for $n {
            fn save(&self, w: &mut tp_base::Writer) {
                $crate::snap::Snap::put(self, w)
            }
            fn load(r: &mut tp_base::Reader<'_>) -> Result<Self, tp_base::SnapError> {
                $crate::snap::Snap::get(r)
            }
        }
        impl tp_base::StateHash for $n {
            fn state_hash(&self, h: &mut tp_base::Hasher64) {
                $crate::snap::Snap::feed(self, h)
            }
        }
    };
}
